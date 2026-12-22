"""Offline tests for tools/openai_research_agent.py (no network or credentials)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace as NS

import pytest

from tools import claude_research_agent as claude_runner
from tools import openai_research_agent as runner


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    monkeypatch.setattr(claude_runner, "REPO_ROOT", root)
    monkeypatch.setattr(runner, "REPO_ROOT", root)
    return root


def _install_fake_openai(monkeypatch: pytest.MonkeyPatch, events, *, raise_exc=None) -> list[dict]:
    recorded: list[dict] = []

    class FakeStream:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def __iter__(self):
            if raise_exc is not None:
                raise raise_exc
            yield from events

    class FakeResponses:
        def create(self, **kwargs):
            recorded.append(kwargs)
            return FakeStream()

    class FakeOpenAI:
        def __init__(self, **kwargs):
            assert kwargs.get("max_retries") == 0
            self.responses = FakeResponses()

    mod = ModuleType("openai")
    mod.OpenAI = FakeOpenAI
    monkeypatch.setitem(sys.modules, "openai", mod)
    return recorded


def test_dry_run_writes_bundle_and_preflight_estimate(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    prompt = repo / "prompt.md"
    ctx = repo / "ctx.md"
    prompt.write_text("Verify bound.\n", encoding="utf-8")
    ctx.write_text("Lemma 1.\n", encoding="utf-8")
    out = repo / "out_dry"

    rc = runner.main([
        "--prompt-file", "prompt.md",
        "--context", "ctx.md",
        "--output-dir", str(out),
        "--model", "gpt-6.3-astra",
        "--max-tokens", "1000",
        "--max-budget-usd", "5",
        "--dry-run",
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "dry_run"
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "dry_run"
    assert result["billing_status"] == "not_started"
    assert result["rates_usd_per_million"] == {"input": 8, "cached_input": 0.4, "output": 40}
    assert (out / "request.json").is_file()
    assert (out / "context-00.txt").read_text(encoding="utf-8") == "Verify bound.\n"
    assert (out / "context-01.txt").read_text(encoding="utf-8") == "Lemma 1.\n"


def test_budget_exceeded_aborts_before_creating_bundle(repo: Path) -> None:
    (repo / "p.md").write_text("short prompt", encoding="utf-8")
    out = repo / "too_expensive"
    with pytest.raises(SystemExit) as exc:
        runner.main([
            "--prompt-file", "p.md",
            "--output-dir", str(out),
            "--model", "gpt-6-astra",
            "--max-tokens", "48000",
            "--max-budget-usd", "0.50",
            "--dry-run",
        ])
    assert exc.value.code == 2
    assert not out.exists()


@pytest.mark.parametrize(
    "input_tokens,cached_tokens,expected_rates,expected_cost",
    [
        (1000, 200, {"input": 8, "cached_input": 0.4, "output": 40}, "0.02648"),
        (300000, 100000, {"input": 16, "cached_input": 0.8, "output": 60}, "3.31"),
    ],
)
def test_streaming_completion_and_tier_pricing(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    input_tokens: int,
    cached_tokens: int,
    expected_rates: dict,
    expected_cost: str,
) -> None:
    (repo / "p.md").write_text("Check proof.", encoding="utf-8")
    out = repo / f"run_{input_tokens}"
    raw_resp = {
        "id": "resp_test_1",
        "status": "completed",
        "usage": {
            "input_tokens": input_tokens,
            "output_tokens": 500,
            "input_tokens_details": {"cached_tokens": cached_tokens},
        },
        "incomplete_details": None,
        "error": None,
    }
    resp_obj = NS(id="resp_test_1", model_dump=lambda mode="json": raw_resp)
    events = [
        NS(type="response.created", response=NS(id="resp_test_1")),
        NS(type="response.output_text.delta", delta="Part 1. "),
        NS(type="response.output_text.delta", delta="Part 2."),
        NS(type="response.completed", response=resp_obj),
    ]
    recorded = _install_fake_openai(monkeypatch, events)

    rc = runner.main([
        "--prompt-file", "p.md",
        "--output-dir", str(out),
        "--model", "gpt-6.3-astra",
        "--max-tokens", "1000",
        "--max-budget-usd", "10",
    ])
    assert rc == 0
    assert len(recorded) == 1 and recorded[0]["store"] is False
    assert (out / "response.md").read_text(encoding="utf-8") == "Part 1. Part 2."
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "completed"
    assert result["billing_status"] == "usage_reported"
    assert result["rates_usd_per_million"] == expected_rates
    assert result["usage_cost_estimate_usd"] == expected_cost
    stdout = json.loads(capsys.readouterr().out)
    assert stdout["status"] == "completed"


def test_stream_failure_sanitizes_exception_body(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (repo / "p.md").write_text("Check proof.", encoding="utf-8")
    out = repo / "run_err"
    _install_fake_openai(monkeypatch, [], raise_exc=RuntimeError("SECRET_API_KEY_LEAK"))

    rc = runner.main([
        "--prompt-file", "p.md",
        "--output-dir", str(out),
        "--max-tokens", "1000",
        "--max-budget-usd", "5",
    ])
    assert rc == 1
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "failed"
    assert result["failure_type"] == "RuntimeError"
    assert result["billing_status"] == "unknown"
    assert "SECRET_API_KEY_LEAK" not in (out / "result.json").read_text(encoding="utf-8")
    assert "SECRET_API_KEY_LEAK" not in capsys.readouterr().out


def test_invalid_decimal_budget_rejected_cleanly(repo: Path) -> None:
    (repo / "p.md").write_text("short", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        runner.main(["--prompt-file", "p.md", "--output-dir", str(repo / "bad_dec"),
                     "--max-budget-usd", "not-a-number", "--dry-run"])
    assert exc.value.code == 2


def test_null_cached_tokens_and_keyboard_interrupt(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (repo / "p.md").write_text("Check proof.", encoding="utf-8")
    out_null = repo / "run_null_cached"
    raw_resp = {
        "id": "resp_null_1",
        "status": "completed",
        "usage": {
            "input_tokens": 1000,
            "output_tokens": 100,
            "input_tokens_details": {"cached_tokens": None},
        },
        "incomplete_details": None,
        "error": None,
    }
    events = [
        NS(type="response.output_text.delta", delta="ok"),
        NS(type="response.completed", response=NS(id="resp_null_1", model_dump=lambda mode="json": raw_resp)),
    ]
    _install_fake_openai(monkeypatch, events)
    assert runner.main(["--prompt-file", "p.md", "--output-dir", str(out_null),
                        "--model", "gpt-6.3-astra", "--max-tokens", "1000", "--max-budget-usd", "5"]) == 0
    res = json.loads((out_null / "result.json").read_text(encoding="utf-8"))
    assert res["status"] == "completed" and res["billing_status"] == "usage_reported"

    out_int = repo / "run_interrupt"
    _install_fake_openai(monkeypatch, [], raise_exc=KeyboardInterrupt())
    assert runner.main(["--prompt-file", "p.md", "--output-dir", str(out_int),
                        "--max-tokens", "1000", "--max-budget-usd", "5"]) == 130
    res_int = json.loads((out_int / "result.json").read_text(encoding="utf-8"))
    assert res_int["status"] == "interrupted" and "finished_at" in res_int
