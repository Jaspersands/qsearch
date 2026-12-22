"""Tests for newly wired CLI subcommands, orphan functions, hooks, cert flags, and EXP-HYP-COSET-TENSOR."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import qsearch
from core.experiment_runner import run_experiment, supported_experiment_ids
from core.research_registry import (
    ExperimentRecord,
    initialize_seed_registry,
    load_experiment_results,
    load_experiments,
    upsert_experiment,
    validate_registry,
)
from qsearch_cli.registry import DISPATCH, FUNCTIONS, ORDER

REPO = Path(__file__).resolve().parents[1]


def _run_cli(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "qsearch.py", *argv],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_zero_orphan_functions_and_all_subsystem_hooks_wired() -> None:
    manifest = json.loads((REPO / "research/audits/cli_manifest.json").read_text(encoding="utf-8"))
    order_names = {name for name, _mod, _adder in ORDER}

    # All 33 formerly orphan self_dual_wreath functions now have subcommands.
    for fn_name in manifest["orphan_functions"]:
        suffix = fn_name.removeprefix("command_sdw_").replace("_", "-")
        expected_cmd = f"code-self-dual-wreath-{suffix}"
        assert expected_cmd in order_names, f"Orphan function still unwired: {fn_name}"

    # All # Subsystem CLI hooks in qsearch.py are wired into ORDER.
    qpy = (REPO / "qsearch.py").read_text(encoding="utf-8")
    hooks = re.findall(r"# Subsystem CLI hook:\s*(\S+)\s*->\s*(\S+)", qpy)
    assert len(hooks) >= 100
    for cmd_name, _mod in hooks:
        assert cmd_name in order_names, f"Subsystem hook not in ORDER: {cmd_name}"

    # All DISPATCH certificate flags are also exposed as subcommands.
    for dest, _mod, _fn in DISPATCH:
        assert dest.replace("_", "-") in order_names, f"DISPATCH flag missing subcommand: {dest}"

    # Dead undefined-function branch removed from iceberg bridge command.
    dcp_src = (REPO / "qsearch_cli/commands/dcp.py").read_text(encoding="utf-8")
    assert "if False else generate_dcp_quantum_z_error_detection_stabilizer_iceberg_code_certificate()" not in dcp_src


def test_standalone_certificate_flag_and_subcommand_agree() -> None:
    flag_run = _run_cli("--dcp-even-sublattice-parity-blindness-and-rescaling-bridge")
    assert flag_run.returncode == 0, flag_run.stderr
    sub_run = _run_cli("dcp-even-sublattice-parity-blindness-and-rescaling-bridge")
    assert sub_run.returncode == 0, sub_run.stderr
    both_run = _run_cli("--dcp-even-sublattice-parity-blindness-and-rescaling-bridge", "validate")
    assert both_run.returncode == 0, both_run.stderr

    flag_data = json.loads(flag_run.stdout)
    assert flag_data == json.loads(sub_run.stdout)
    assert flag_data == json.loads(both_run.stdout)
    assert flag_data.get("all_checks_passed") is True


def test_wired_hook_and_report_subcommands_execute_cleanly() -> None:
    hook_run = _run_cli("dcp-coherent-multi-representative-amplitude-equalization-bridge")
    assert hook_run.returncode == 0, hook_run.stderr
    hook_data = json.loads(hook_run.stdout)
    assert hook_data.get("all_checks_passed") is True

    rep_run = _run_cli("moore-gradient-filter")
    assert rep_run.returncode == 0, rep_run.stderr
    rep_data = json.loads(rep_run.stdout)
    assert "examples" in rep_data

    # Forwarded --help to a wired standalone main() theorem module.
    help_run = _run_cli("abelian-quotient-torsion", "--help")
    assert help_run.returncode == 0, help_run.stderr
    assert "usage:" in help_run.stdout.lower()


def test_all_registry_experiments_are_supported_and_coset_tensor_dispatches() -> None:
    experiments = load_experiments()
    exp_ids = {e["id"] for e in experiments}
    supported = set(supported_experiment_ids())
    assert exp_ids <= supported, f"Unsupported registry experiments: {sorted(exp_ids - supported)}"
    assert "EXP-HYP-COSET-TENSOR" in supported

    old_cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            initialize_seed_registry(overwrite=True)
            upsert_experiment(
                ExperimentRecord(
                    id="EXP-HYP-COSET-TENSOR",
                    candidate_id="CODE-COSET-COLLECTIVE",
                    title="Tensor-network search for collective coset observables",
                    status="planned",
                    hypothesis="Audit graphlet tensor observables for collective coset distinguishability.",
                    protocol="Evaluate graphlet tensor observables and compare to classical pattern counts.",
                    positive_signal="Separating tensor observables survive classical baseline checks.",
                    falsifiers=["Classical pattern counts collapse the observable."],
                    metrics=["speedup_claim_allowed"],
                    dependencies=["graphlet_tensor_observables.py"],
                    next_actions=["Run qsearch.py run EXP-HYP-COSET-TENSOR."],
                )
            )
            res = run_experiment("EXP-HYP-COSET-TENSOR")
            records = load_experiment_results()
            validation = validate_registry()
        finally:
            os.chdir(old_cwd)

    assert res.status == "completed"
    assert res.result_id == "RESULT-EXP-HYP-COSET-TENSOR-GRAPHLET-TENSOR"
    rec = next(r for r in records if r["id"] == res.result_id)
    assert rec["experiment_id"] == "EXP-HYP-COSET-TENSOR"
    assert validation["valid"], validation["issues"]


def test_all_runnable_theorem_modules_wired_into_cli() -> None:
    parser = qsearch.build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    # Original 863+ plus 498 newly wired subcommands
    assert len(sub.choices) >= 1350
    assert len(FUNCTIONS) >= 1350


def test_remainder_flag_forwarding_and_unknown_flag_rejection(tmp_path: Path) -> None:
    out_file = tmp_path / "mersenne_out.json"
    fwd = _run_cli("mersenne-reciprocal-access", "--output", str(out_file))
    assert fwd.returncode == 0, fwd.stderr
    assert out_file.is_file()
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["status"] == "LOCAL_ACCESS_CONSTRUCTED_NATIVE_COMPLETION_UNRESOLVED"

    bad = _run_cli("validate", "--definitely-not-a-real-flag")
    assert bad.returncode == 2
    assert "unrecognized arguments" in bad.stderr

    irc = _run_cli("induced-resource-certificate")
    assert irc.returncode == 0, irc.stderr
    irc_payload = json.loads(irc.stdout)
    assert len(irc_payload["reports"]) == 4

    icf = _run_cli("induced-cocycle-formula")
    assert icf.returncode == 0, icf.stderr
    icf_rows = [json.loads(line) for line in icf.stdout.strip().splitlines()]
    assert len(icf_rows) == 7

    nsc = _run_cli("norm-sampler-clock", "--check")
    assert nsc.returncode == 0, nsc.stderr
    assert json.loads(nsc.stdout)["status"] == "PASS"

    for extra_cmd in ("cubic-degree-reduction", "cubic-flat-polarization", "cubic-rs-affine-flats", "metabelian-induced-phase"):
        h = _run_cli(extra_cmd, "--help")
        assert h.returncode == 0, f"{extra_cmd} --help failed: {h.stderr}"
