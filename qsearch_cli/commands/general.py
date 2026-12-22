"""General and smaller-track subcommands, moved out of qsearch.py by tools/split_cli/migrate.py.

Each ``add_*`` function registers one subcommand and each ``command_*`` function runs one.
A command imports what it needs from ``qsearch`` when it runs, so loading this module stays
cheap and ``monkeypatch.setattr(qsearch, name, ...)`` still reaches the command.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def add_holdout_jets(subparsers):
    parser = subparsers.add_parser("holdout-jets", help="Verify exact binary Hasse-jet holdout certificates; not a quantum attack")
    parser.add_argument("--input", type=Path, help="JSON public generator, degree, multiplicity and holdout")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rational", action="store_true", help="Compare the same matrix over the rationals, within a small exact cap")
    mode.add_argument("--reduced", action="store_true", help="Remove characteristic-two redundant derivative orders")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.set_defaults(func=command_holdout_jets)


def command_holdout_jets(args):
    import hashlib
    from theorems.holdout_jet_audit import analyze, report

    if args.output and not args.write:
        raise ValueError("--output requires --write")
    if args.input and args.write and not args.output:
        raise ValueError("writing a supplied input requires --output")
    if not args.input and (args.rational or args.reduced):
        raise ValueError("--rational and --reduced require --input")
    if args.input:
        consumed = args.input.read_bytes()
        specification = json.loads(consumed)
        required = {"generator", "degree", "multiplicity", "holdout"}
        if not isinstance(specification, dict) or set(specification) != required:
            raise ValueError("input must contain exactly generator, degree, multiplicity and holdout")
        data = analyze(**specification, rational=args.rational, reduced=args.reduced)
        data["input_file_sha256"] = hashlib.sha256(consumed).hexdigest()
    else:
        data = report()
    data["proof_note"] = "research/GOPPA_HOLDOUT_QUANTUM_ACCESS.md"
    payload = json.dumps(data, indent=2) + "\n"
    if args.write:
        destination = args.output or args.root / "research/code_equivalence/holdout_jet_audit.json"
        if args.input and destination.resolve() == args.input.resolve():
            raise ValueError("output must not overwrite the supplied input")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(payload)
    print(payload, end="")
    return 0


def add_iterated_stabilizer(subparsers):
    parser = subparsers.add_parser("iterated-stabilizer", help="Test exact low-jet classical certificates for iterated polynomial symmetries")
    parser.add_argument("--input", type=Path, help="Public quadratic-map specification, optionally wrapped with input and fixed anchors")
    parser.add_argument("--output", type=Path, help="Output path with --write; required when writing an --input result")
    parser.add_argument("--write", action="store_true")
    parser.set_defaults(func=command_iterated_stabilizer)


def command_iterated_stabilizer(args):
    import hashlib
    from theorems.iterated_quadratic_jet import QuadraticIteration, analyze, report
    if args.output and not args.write:
        raise ValueError("--output requires --write")
    if args.input and args.write and not args.output:
        raise ValueError("writing an --input result requires --output to preserve the calibration report")
    if args.input:
        consumed = args.input.read_bytes()
        supplied = json.loads(consumed)
        if not isinstance(supplied, dict):
            raise ValueError("--input must contain a public specification object")
        if "input" in supplied:
            specification, anchors = supplied["input"], supplied.get("anchors")
        else:
            specification, anchors = supplied, None
        if not isinstance(specification, dict):
            raise ValueError("public quadratic-map specification must be an object")
        data = analyze(QuadraticIteration(**specification), anchors=anchors)
        data["input_file_sha256"] = hashlib.sha256(consumed).hexdigest()
        data["proof_note"] = "research/ITERATED_QUADRATIC_JET_FILTER.md"
    else:
        data = report()
    payload = json.dumps(data, indent=2)+"\n"
    if args.write:
        destination = args.output or args.root/"research/classical_baselines/iterated_quadratic_jet.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(payload)
    print(payload, end="")
    return 0


def add_inverse_trace_sampling(subparsers):
    parser = subparsers.add_parser("inverse-trace-sampling", help="Audit native sampling laws or probe complete binary-hash cells")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--hash-cells", action="store_true")
    mode.add_argument("--quadratic-cells", action="store_true", help="Check quadratic contradictions on the exact cells of a saved hash-cell report")
    parser.add_argument("--max-monomials", type=int, default=300000)
    parser.add_argument("--input", type=Path, help="Original instance or saved report containing its instance")
    parser.add_argument("--anchor-report", type=Path, help="Separate witness-conditioned diagnostic, NOT unplanted initialization")
    parser.add_argument("--supply-anchor", action="store_true", help="Verify and preblock the supplied anchor before enumerating the rest of its cell")
    parser.add_argument("--bits", type=int, default=5)
    parser.add_argument("--seed", type=int, default=1028)
    parser.add_argument("--target-mode", choices=("ones", "random"), default="ones")
    parser.add_argument("--prefix-seed", type=int, default=1029)
    parser.add_argument("--hash-seed", type=int, default=1030)
    parser.add_argument("--cells", type=int, default=3)
    parser.add_argument("--surplus", type=int)
    parser.add_argument("--timeout-ms", type=int, default=10000)
    parser.add_argument("--resource-limit", type=int, default=50000000)
    parser.add_argument("--max-models", type=int, default=16)
    parser.add_argument("--prange-trials", type=int, default=256)
    parser.add_argument("--reference-bits", type=int, default=16)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.set_defaults(func=command_inverse_trace_sampling)


def command_inverse_trace_sampling(args):
    from theorems.inverse_trace_menu_refresh import json_value, report
    if args.quadratic_cells:
        data = _quadratic_saved_cells(args)
        default = "research/classical_baselines/inverse_trace_hash_quadratic.json"
    elif args.hash_cells:
        import hashlib
        from theorems.inverse_trace_hash_probe import run_probe
        from theorems.inverse_trace_smt import native_instance
        if args.supply_anchor and not args.anchor_report:
            raise ValueError("--supply-anchor requires --anchor-report")
        supplied = json.loads(args.input.read_text()) if args.input else None
        instance = (supplied.get("instance", supplied) if supplied is not None else
                    native_instance(args.bits, args.seed, args.target_mode))
        anchor = None
        anchor_bytes = None
        if args.anchor_report:
            anchor_bytes = args.anchor_report.read_bytes()
            anchor = json.loads(anchor_bytes)
            if anchor.get("instance") != instance or not anchor.get("witness"):
                raise ValueError("anchor report must contain a witness for the exact supplied original instance")
        data = run_probe(instance, prefix_seed=args.prefix_seed, hash_seed=args.hash_seed,
                         cells=args.cells, surplus=args.surplus, timeout_ms=args.timeout_ms,
                         resource_limit=args.resource_limit, max_models=args.max_models,
                         prange_trials=args.prange_trials, reference_bits=args.reference_bits,
                         anchor_word=None if anchor is None else anchor["witness"],
                         supply_anchor=args.supply_anchor)
        if args.anchor_report:
            data["anchor_report_sha256"] = hashlib.sha256(anchor_bytes).hexdigest()
        default = "research/classical_baselines/inverse_trace_hash_cells.json"
    else:
        if args.input or args.anchor_report or args.supply_anchor:
            raise ValueError("instance/anchor inputs require --hash-cells")
        data = report()
        default = "research/classical_baselines/inverse_trace_menu_refresh.json"
    payload = json.dumps(data, default=json_value, indent=2)+"\n"
    if args.write:
        path = args.output or Path(default)
        if not path.is_absolute():
            path = args.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload)
    print(payload, end="")
    return 0


def _quadratic_saved_cells(args):
    import hashlib
    from time import perf_counter
    import theorems.inverse_trace_algebraic_audit as algebraic
    import theorems.inverse_trace_hash_probe as probe
    import theorems.inverse_trace_hash_quadratic as quadratic
    import theorems.inverse_trace_local_quadratic_span as local_span

    start = perf_counter()
    if not args.input or args.anchor_report or args.supply_anchor:
        raise ValueError("--quadratic-cells requires --input of a saved hash-cell report; anchors come from that report")
    consumed = args.input.read_bytes()
    prior = json.loads(consumed)
    instance, saved = prior["instance"], prior["residual"]
    digest = hashlib.sha256(json.dumps(instance, sort_keys=True).encode()).hexdigest()
    if digest != prior["instance_sha256"]:
        raise ValueError("saved original instance digest disagrees")
    sources = (Path(__file__), Path(quadratic.__file__), Path(probe.__file__),
               Path(algebraic.__file__), Path(local_span.__file__))
    root = Path(__file__).resolve().parents[2]
    before = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    descriptor, decode, valid = probe.prepare_probe(
        instance, prefix_seed=saved["prefix_seed"], surplus=saved["free_field_variables"],
        anchor_word=saved["supplied_anchor_full_word"])
    for key in ("residual_indices", "accepted_prefix", "residual_syndrome", "anchor_u",
                "trace_kernel_basis", "binary_coordinates", "hash_rows_count", "source"):
        if descriptor[key] != saved[key]:
            raise ValueError(f"saved residual disagrees with its exact reconstruction: {key}")
    cells = prior["cells"]
    if not isinstance(cells, list) or not 1 <= len(cells) <= 32:
        raise ValueError("saved report must contain 1..32 declared cells")
    local_certificates = []
    for target in sorted({instance["targets"][i] for i in descriptor["residual_indices"]}):
        certificate = local_span.span_certificate(instance["bits"], target)
        verified = local_span.verify_span_certificate(certificate)
        if certificate["complete_local_quadratic_span"] and not verified:
            raise ArithmeticError("local quadratic completeness certificate failed replay")
        local_certificates.append({"certificate": certificate, "verified": verified})
    preparation_seconds = perf_counter()-start
    results = []
    for cell in cells:
        rows, rhs = cell["hash_rows"], cell["hash_rhs"]
        if len(rows) != descriptor["hash_rows_count"]:
            raise ValueError("saved cell has a different hash width")
        anchor = descriptor["anchor_u"]
        if anchor is not None:
            if not valid(decode(anchor)) or any(
                    ((row & anchor).bit_count() & 1) != ((rhs >> j) & 1)
                    for j, row in enumerate(rows)):
                raise ValueError("saved anchor does not belong to this native hash cell")
        result = quadratic.analyze_cell(
            instance, descriptor["residual_indices"], descriptor["residual_syndrome"],
            rows, rhs, timeout_ms=args.timeout_ms, max_monomials=args.max_monomials)
        if anchor is not None and result["native_cell_empty_certified"]:
            raise ArithmeticError("quadratic contradiction rejected an independently verified native anchor")
        results.append({"cell_index": cell["cell_index"], "hash_rows": rows, "hash_rhs": rhs,
                        "known_anchor_verified": anchor is not None, "analysis": result})
    after = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    if after != before:
        raise RuntimeError("source files changed during quadratic campaign")
    if hashlib.sha256(json.dumps(instance, sort_keys=True).encode()).hexdigest() != digest:
        raise ArithmeticError("quadratic campaign mutated the original instance")
    return {"status": "BOUNDED_NATIVE_QUADRATIC_SPAN_PROBE", "instance": instance,
            "instance_sha256": digest, "residual": saved, "cells": results,
            "input_report_sha256": hashlib.sha256(consumed).hexdigest(),
            "input_report_path": str(args.input), "source_hashes": before,
            "local_quadratic_span_certificates": local_certificates,
            "all_local_quadratic_relations_covered": all(c["verified"] for c in local_certificates),
            "higher_degree_closure_covered": False,
            "preparation_seconds": preparation_seconds, "total_seconds": perf_counter()-start,
            "whole_workflow_wall_clock_cap_enforced": False,
            "source_fingerprint_scope": "selected_disk_sources_before_and_after_not_bytecode_attestation",
            "new_hashes_generated": False, "uniform_sampler": False,
            "full_algebraic_solver": False, "hardness_evidence": False,
            "speedup_established": False}


def add_inverse_trace_norm(subparsers):
    parser = subparsers.add_parser("inverse-trace-norm", help="Test a polynomial-norm attack on the original inverse-trace relation")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--bits", type=int, default=17)
    parser.add_argument("--seed", type=int, default=1028)
    parser.add_argument("--polynomial-seed", type=int, default=1029)
    parser.add_argument("--target-mode", choices=("ones", "random"), default="ones")
    parser.add_argument("--max-trials", type=int, default=64)
    parser.add_argument("--compare-flat-dimension", type=int,
                        help="Run the existing flat attack on the same all-one input and test whole norm-family membership")
    parser.add_argument("--flat-seed", type=int, default=1030)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("research/classical_baselines/inverse_trace_norm.json"))
    parser.set_defaults(func=command_inverse_trace_norm)


def command_inverse_trace_norm(args):
    from theorems.inverse_trace_norm import run_experiment
    from theorems.inverse_trace_smt import native_instance
    instance = json.loads(args.input.read_text()) if args.input else native_instance(args.bits, args.seed, args.target_mode)
    result = run_experiment(instance, seed=args.polynomial_seed, max_trials=args.max_trials,
                            compare_flat_dimension=args.compare_flat_dimension, flat_seed=args.flat_seed)
    payload = json.dumps(result, indent=2)+"\n"
    if args.write:
        path = args.output if args.output.is_absolute() else args.root/args.output
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload)
    print(payload, end="")
    return 0


def add_inverse_trace_smt(subparsers):
    parser = subparsers.add_parser("inverse-trace-smt", help="Attack the original inverse-trace relation with capped exact SAT")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--bits", type=int, default=17)
    parser.add_argument("--seed", type=int, default=1028)
    parser.add_argument("--target-mode", choices=("ones", "random"), default="ones")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--pipeline", choices=("direct", "qfbv"), default="direct")
    parser.add_argument("--timeout-ms", type=int, default=30000)
    parser.add_argument("--resource-limit", type=int, default=50_000_000)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("research/classical_baselines/inverse_trace_smt.json"))
    parser.set_defaults(func=command_inverse_trace_smt)


def command_inverse_trace_smt(args):
    from theorems.inverse_trace_smt import native_instance, run_experiment
    instance = json.loads(args.input.read_text()) if args.input else native_instance(args.bits, args.seed, args.target_mode)
    result = run_experiment(instance, prefix_seed=args.seed ^ 0x9e3779b9, full=args.full,
                            timeout_ms=args.timeout_ms, resource_limit=args.resource_limit,
                            pipeline=args.pipeline)
    payload = json.dumps(result, indent=2)+"\n"
    if args.write:
        path = args.output if args.output.is_absolute() else args.root/args.output
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload)
    print(payload, end="")
    return 0


def add_inverse_trace_genus_zero(subparsers):
    parser = subparsers.add_parser("inverse-trace-genus-zero", help="Expected-polynomial genus-zero norm search for trace-affine targets")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--bits", type=int, default=17)
    parser.add_argument("--bit", type=int, default=8)
    parser.add_argument("--c", type=int, help="Nonzero trace slope")
    parser.add_argument("--d0", type=int, default=0, help="Trace offset")
    parser.add_argument("--seed", type=int, default=1030)
    parser.add_argument("--allocation-seed", type=int, default=1031)
    parser.add_argument("--max-trials", type=int, default=32)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("research/classical_baselines/inverse_trace_genus_zero.json"))
    parser.set_defaults(func=command_inverse_trace_genus_zero)


def command_inverse_trace_genus_zero(args):
    from theorems.inverse_trace_genus_zero import run_experiment, trace_bit_instance
    if args.input:
        instance = json.loads(args.input.read_text())
        if args.c is None:
            raise ValueError("--c (nonzero trace slope) required when supplying custom --input")
        c = args.c
        d0 = args.d0
    else:
        instance, default_c, default_d0 = trace_bit_instance(args.bits, args.bit)
        c = args.c if args.c is not None else default_c
        d0 = args.d0 if args.d0 != 0 else default_d0
    result = run_experiment(instance, c=c, d0=d0, seed=args.seed,
                            allocation_seed=args.allocation_seed, max_trials=args.max_trials)
    payload = json.dumps(result, indent=2) + "\n"
    if args.write:
        path = args.output if args.output.is_absolute() else args.root / args.output
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload)
    print(payload, end="")
    return 0



def add_audit(subparsers) -> None:
    audit = subparsers.add_parser("audit", help="Regenerate research artifacts and validate the registry.")
    audit.add_argument("--output-dir", type=Path, default=Path("research"))
    audit.add_argument("--refresh-arxiv", action="store_true")
    audit.add_argument("--overwrite-registry", action="store_true")
    audit.set_defaults(func=command_audit)


def command_audit(args: argparse.Namespace) -> int:
    from qsearch import (
        CANDIDATES_PATH,
        EXPERIMENTS_PATH,
        NEGATIVE_RESULTS_PATH,
        build_agenda,
        import_legacy_negative_results,
        initialize_seed_registry,
        validate_registry,
        write_literature_index,
        write_outputs,
        write_problem_ontology,
        write_research_audit,
    )
    root = args.root.resolve()
    output_dir = args.output_dir
    agenda = build_agenda(root)
    write_outputs(agenda, output_dir)
    write_research_audit(agenda, root, output_dir)
    write_literature_index(output_dir / "literature_index.json", refresh_arxiv=args.refresh_arxiv)
    write_problem_ontology(output_dir / "problem_ontology.json")
    initialize_seed_registry(overwrite=args.overwrite_registry)
    imported = import_legacy_negative_results(root)
    validation = validate_registry()

    print("Q-Search audit complete")
    print(f"Agenda: {output_dir / 'agenda.json'}")
    print(f"Registry candidates: {CANDIDATES_PATH}")
    print(f"Registry experiments: {EXPERIMENTS_PATH}")
    print(f"Negative results: {NEGATIVE_RESULTS_PATH}")
    print(f"Imported legacy negative results: {imported}")
    print(f"Registry valid: {validation['valid']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_propose(subparsers) -> None:
    propose = subparsers.add_parser("propose", help="Register proof-gated seed candidates or a candidate JSON file.")
    propose.add_argument("--file", type=Path)
    propose.set_defaults(func=command_propose)


def command_propose(args: argparse.Namespace) -> int:
    from qsearch import (
        CandidateRecord,
        initialize_seed_registry,
        registry_summary,
        upsert_candidate,
    )
    initialize_seed_registry(overwrite=False)
    if args.file:
        payload = json.loads(args.file.read_text())
        candidate = CandidateRecord(**payload)
        upsert_candidate(candidate)
        print(f"Accepted candidate: {candidate.id}")
    else:
        print("Seed proof-gated candidates are registered.")
    print(registry_summary())
    return 0


def add_literature(subparsers) -> None:
    literature = subparsers.add_parser("literature", help="Extract structured mechanism records from seed and optional arXiv literature.")
    literature.add_argument("--output-dir", type=Path, default=Path("research"))
    literature.add_argument("--refresh-arxiv", action="store_true")
    literature.add_argument("--max-arxiv-results", type=int, default=20)
    literature.add_argument("--verbose", action="store_true")
    literature.set_defaults(func=command_literature)


def command_literature(args: argparse.Namespace) -> int:
    from qsearch import write_literature_index, write_literature_records
    write_literature_index(args.output_dir / "literature_index.json", refresh_arxiv=args.refresh_arxiv)
    records = write_literature_records(
        args.output_dir / "literature_records.json",
        refresh_arxiv=args.refresh_arxiv,
        max_arxiv_results=args.max_arxiv_results,
    )
    print(f"Structured literature records: {len(records)}")
    print(f"Literature records: {args.output_dir / 'literature_records.json'}")
    if args.verbose:
        for record in records:
            print(f"- {record['id']} | {record['mechanism']}")
    return 0


def add_hypothesize(subparsers) -> None:
    hypothesize = subparsers.add_parser("hypothesize", help="Generate proof-gated hypotheses from literature and ontology records.")
    hypothesize.add_argument("--refresh-arxiv", action="store_true")
    hypothesize.add_argument("--max-arxiv-results", type=int, default=20)
    hypothesize.set_defaults(func=command_hypothesize)


def command_hypothesize(args: argparse.Namespace) -> int:
    from qsearch import (
        CANDIDATES_PATH,
        REJECTED_CANDIDATES_PATH,
        hypothesize_from_literature,
        initialize_seed_registry,
        validate_registry,
        write_literature_records,
    )
    initialize_seed_registry(overwrite=False)
    write_literature_records(
        Path("research/literature_records.json"),
        refresh_arxiv=args.refresh_arxiv,
        max_arxiv_results=args.max_arxiv_results,
    )
    result = hypothesize_from_literature(refresh_arxiv=args.refresh_arxiv, max_arxiv_results=args.max_arxiv_results)
    validation = validate_registry()
    print("Literature hypothesis generation complete")
    print(f"Accepted candidates: {', '.join(result.accepted) if result.accepted else 'none'}")
    print(f"Rejected candidates: {', '.join(result.rejected) if result.rejected else 'none'}")
    print(f"Generated experiments: {', '.join(result.experiments) if result.experiments else 'none'}")
    print(f"Candidate registry: {CANDIDATES_PATH}")
    print(f"Rejected registry: {REJECTED_CANDIDATES_PATH}")
    print(f"Registry valid: {validation['valid']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_hidden_shift(subparsers) -> None:
    hidden_shift = subparsers.add_parser("hidden-shift", help="Run hidden-shift/DHSP phase-family audits and sieve baselines.")
    hidden_shift.add_argument(
        "--families",
        default="quadratic_chirp,cubic_chirp,kloosterman_trace,legendre_symbol,quartic_character,fp2_quadratic_form,mm_majority_bent_f2,bent_quadratic_f2,masked_quadratic_f2,noisy_cubic_chirp",
    )
    hidden_shift.add_argument("--min-bits", type=int, default=5)
    hidden_shift.add_argument("--max-bits", type=int, default=8)
    hidden_shift.add_argument("--shift", type=int, default=7)
    hidden_shift.add_argument("--sieve-samples", type=int, default=2048)
    hidden_shift.add_argument("--sample-count", type=int)
    hidden_shift.add_argument("--seed", type=int, default=0)
    hidden_shift.add_argument("--no-registry", action="store_true")
    hidden_shift.set_defaults(func=command_hidden_shift)


def command_hidden_shift(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_dcp_sample_workbench,
        write_hidden_shift_workbench,
        write_recursive_decoder_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_hidden_shift_workbench(
        families=families,
        min_bits=args.min_bits,
        max_bits=args.max_bits,
        shift=args.shift,
        sieve_samples=args.sieve_samples,
        seed=args.seed,
        sample_count=args.sample_count,
        write_registry=not args.no_registry,
    )
    dcp_payload = write_dcp_sample_workbench(
        sample_count=args.sieve_samples,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    decoder_payload = write_recursive_decoder_report(
        n_values=(max(4, args.max_bits),),
        trials_per_size=3,
        samples_per_stage=args.sieve_samples,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Hidden-shift/DHSP workbench complete")
    print("Artifact: research/phase_workbench/hidden_shift_audit.json")
    print(f"Family audits: {len(payload['family_audits'])}")
    print(f"Table-free exact value-query controls: {len(payload['value_query_controls'])}; no phase-state access is assumed")
    print(f"Summary: {payload['summary']}")
    print(
        "Legacy idealized phase-label trace: "
        f"v2={payload['sieve_baseline']['best_two_adic_valuation']}/"
        f"{payload['sieve_baseline']['target_two_adic_valuation']} "
        f"from {payload['sieve_baseline']['initial_states']} labels"
    )
    print(
        "DCP state-sample baseline: "
        f"trials={dcp_payload['headline_metrics']['trial_count']} "
        f"evaluator_queries={dcp_payload['headline_metrics']['evaluator_query_count']} "
        f"postselection_gap={dcp_payload['headline_metrics']['postselection_optimism_gap']} "
        f"full_decodes={dcp_payload['headline_metrics']['full_hidden_reflection_decode_count']}"
    )
    print("DCP artifact: research/phase_workbench/dcp_sample_native_sieve.json")
    print(
        "Recursive DCP decoder: "
        f"full_recoveries={decoder_payload['headline_metrics']['empirical_full_recovery_count']}/"
        f"{decoder_payload['headline_metrics']['recursive_trial_count']} "
        f"proved_failure_bounds={decoder_payload['headline_metrics']['proved_full_failure_bound_count']}"
    )
    print("Decoder artifact: research/phase_workbench/dcp_recursive_decoder.json")
    print(
        "Phase-state trace: "
        f"strategy={payload['phase_state_trace']['strategy']} "
        f"v2={payload['phase_state_trace']['best_two_adic_valuation']}/"
        f"{payload['phase_state_trace']['target_two_adic_valuation']} "
        f"survivors={payload['phase_state_trace']['final_state_count']}"
    )
    print(f"Falsifiers triggered: {len(payload['falsifiers_triggered'])}")
    print(f"Registry valid: {validation['valid']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_collective_observables(subparsers) -> None:
    collective_observables = subparsers.add_parser(
        "collective-observables",
        help="Run adversarial collective-observable search on coset/nonabelian graph-pair frontiers.",
    )
    collective_observables.add_argument("--pairs", default="shrikhande-vs-rook,cfi-k4-parity-twist,cfi-k5-parity-twist,cycle-vs-chorded-cycle")
    collective_observables.add_argument("--tuple-cap", type=int, default=120_000)
    collective_observables.add_argument("--no-registry", action="store_true")
    collective_observables.add_argument("--verbose", action="store_true")
    collective_observables.set_defaults(func=command_collective_observables)


def command_collective_observables(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_collective_observable_search,
    )
    initialize_seed_registry(overwrite=False)
    pair_ids = [item.strip() for item in args.pairs.split(",") if item.strip()]
    payload = write_collective_observable_search(
        pair_ids=pair_ids,
        tuple_cap=args.tuple_cap,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Collective-observable search complete")
    print("Artifact: research/coset_workbench/collective_observable_search.json")
    print(f"Pairs: {payload['headline_metrics']['pair_count']}")
    print(f"Observables: {payload['headline_metrics']['observable_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for audit in payload["pair_audits"]:
            print(f"- {audit['pair']['id']} | {audit['boundary_status']}")
            for record in audit["observable_records"]:
                print(
                    f"  {record['observable_name']} | {record['status']} | "
                    f"registers={record['register_count']} shadow={record['classical_shadow']}"
                )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_tensor_observables(subparsers) -> None:
    tensor_observables = subparsers.add_parser(
        "tensor-observables",
        help="Audit graphlet/homomorphism tensor observables against classical small-pattern-count shadows.",
    )
    tensor_observables.add_argument("--pairs", default="shrikhande-vs-rook,cfi-k4-parity-twist,cfi-k5-parity-twist,cfi-k6-parity-twist,cycle-vs-chorded-cycle")
    tensor_observables.add_argument("--tuple-cap", type=int, default=1_000_000)
    tensor_observables.add_argument("--no-registry", action="store_true")
    tensor_observables.add_argument("--verbose", action="store_true")
    tensor_observables.set_defaults(func=command_tensor_observables)


def command_tensor_observables(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_graphlet_tensor_observables,
    )
    initialize_seed_registry(overwrite=False)
    pair_ids = [item.strip() for item in args.pairs.split(",") if item.strip()]
    payload = write_graphlet_tensor_observables(
        pair_ids=pair_ids,
        tuple_cap=args.tuple_cap,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Graphlet tensor observable audit complete")
    print("Artifact: research/coset_workbench/graphlet_tensor_observables.json")
    print(f"Pairs: {payload['headline_metrics']['pair_count']}")
    print(f"Observables: {payload['headline_metrics']['observable_count']}")
    print(f"Classical-shadow collapses: {payload['headline_metrics']['classical_shadow_collapse_count']}")
    print(f"Boundary pairs: {payload['headline_metrics']['boundary_pair_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for audit in payload["pair_audits"]:
            print(f"- {audit['pair']['id']} | {audit['status']}")
            for record in audit["records"]:
                print(
                    f"  {record['observable_name']} | {record['status']} | "
                    f"bond={record['bond_dimension']} shadow={record['classical_shadow']}"
                )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_gm_switching(subparsers) -> None:
    gm_switching = subparsers.add_parser(
        "gm-switching",
        aliases=["godsil-mckay"],
        help="Search Godsil-McKay switched cospectral graph rows and attack them with classical baselines.",
    )
    gm_switching.add_argument("--no-registry", action="store_true")
    gm_switching.add_argument("--verbose", action="store_true")
    gm_switching.set_defaults(func=command_gm_switching)


def command_gm_switching(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry, write_godsil_mckay_search
    initialize_seed_registry(overwrite=False)
    payload = write_godsil_mckay_search(write_registry=not args.no_registry)
    validation = validate_registry()
    print("Godsil-McKay switching search complete")
    print("Artifact: research/coset_workbench/godsil_mckay_switching_search.json")
    print(f"Families: {payload['headline_metrics']['family_count']}")
    print(f"Rows: {payload['headline_metrics']['row_count']}")
    print(f"Non-isomorphic cospectral rows: {payload['headline_metrics']['nonisomorphic_cospectral_count']}")
    print(f"Dequantized rows: {payload['headline_metrics']['dequantized_row_count']}")
    print(f"Survivor rows: {payload['headline_metrics']['survivor_row_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for family in payload["family_records"]:
            print(f"- {family['spec']['id']} | {family['status']} | checked={family['subsets_checked']}")
            for record in family["records"]:
                distinguishing = [item["name"] for item in record["baselines"] if item["distinguishes"]]
                print(f"  {record['id']} | {record['status']} | distinguishes={','.join(distinguishing) or 'none'}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_cfi_scaling(subparsers) -> None:
    cfi_scaling = subparsers.add_parser(
        "cfi-scaling",
        help="Probe CFI parity scaling boundaries for coset-state collective-measurement experiments.",
    )
    cfi_scaling.add_argument("--base-sizes", default="4,5,6,7")
    cfi_scaling.add_argument("--wl2-pair-cap", type=int, default=10_000)
    cfi_scaling.add_argument("--wl-tuple-cap", type=int, default=100_000)
    cfi_scaling.add_argument("--graphlet-tuple-cap", type=int, default=1_000_000)
    cfi_scaling.add_argument("--no-registry", action="store_true")
    cfi_scaling.add_argument("--verbose", action="store_true")
    cfi_scaling.set_defaults(func=command_cfi_scaling)


def command_cfi_scaling(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_cfi_scaling_probe,
    )
    initialize_seed_registry(overwrite=False)
    base_sizes = parse_int_csv(args.base_sizes)
    payload = write_cfi_scaling_probe(
        base_sizes=base_sizes,
        wl2_pair_cap=args.wl2_pair_cap,
        wl_tuple_cap=args.wl_tuple_cap,
        graphlet_tuple_cap=args.graphlet_tuple_cap,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("CFI scaling probe complete")
    print("Artifact: research/coset_workbench/cfi_scaling_probe.json")
    print(f"Base sizes: {payload['base_sizes']}")
    print(f"Boundary rows: {payload['headline_metrics']['boundary_record_count']}")
    print(f"3-WL skips: {payload['headline_metrics']['wl3_skipped_count']}")
    print(f"Graphlet skips: {payload['headline_metrics']['graphlet4_skipped_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- K{record['base_size']} n={record['vertex_count']} | {record['status']} | "
                f"wl3={'eval' if record['wl3_evaluated'] else 'skip'} "
                f"graphlet4={'eval' if record['graphlet4_evaluated'] else 'skip'}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_cfi_base_search(subparsers) -> None:
    cfi_base_search = subparsers.add_parser(
        "cfi-base-search",
        help="Search non-complete CFI base families and attack them with individualized-WL baselines.",
    )
    cfi_base_search.add_argument("--base-ids", default="complete-k5,triangular-prism,cube-q3,mobius-ladder-8,petersen,heawood-like-14")
    cfi_base_search.add_argument("--max-individualization", type=int, default=3)
    cfi_base_search.add_argument("--tuple-cap", type=int, default=40_000)
    cfi_base_search.add_argument("--exact-vertex-cap", type=int, default=50)
    cfi_base_search.add_argument("--no-registry", action="store_true")
    cfi_base_search.add_argument("--verbose", action="store_true")
    cfi_base_search.set_defaults(func=command_cfi_base_search)


def command_cfi_base_search(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry, write_cfi_base_family_search
    initialize_seed_registry(overwrite=False)
    base_ids = [item.strip() for item in args.base_ids.split(",") if item.strip()]
    payload = write_cfi_base_family_search(
        base_ids=base_ids,
        max_individualization=args.max_individualization,
        tuple_cap=args.tuple_cap,
        exact_vertex_cap=args.exact_vertex_cap,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("CFI base-family search complete")
    print("Artifact: research/coset_workbench/cfi_base_family_search.json")
    print(f"Bases: {payload['headline_metrics']['base_count']}")
    print(f"Individualized-WL dequantized: {payload['headline_metrics']['individualized_wl_dequantized_count']}")
    print(f"Proof-debt survivors: {payload['headline_metrics']['proof_debt_survivor_count']}")
    print(f"Finite survivors: {payload['headline_metrics']['finite_survivor_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- {record['base']['id']} cfi_n={record['cfi_vertex_count']} | {record['status']} | "
                f"first_indiv={record['first_individualized_separator']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_cfi_parity_solver(subparsers) -> None:
    cfi_parity_solver = subparsers.add_parser(
        "cfi-parity-solver",
        help="Run the promised complete-CFI gadget parity decoder as a structural dequantization baseline.",
    )
    cfi_parity_solver.add_argument("--base-sizes", default="4,5,6,7,8")
    cfi_parity_solver.add_argument("--seed", type=int, default=2718)
    cfi_parity_solver.add_argument("--no-shuffle", action="store_true")
    cfi_parity_solver.add_argument("--no-registry", action="store_true")
    cfi_parity_solver.add_argument("--verbose", action="store_true")
    cfi_parity_solver.set_defaults(func=command_cfi_parity_solver)


def command_cfi_parity_solver(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_cfi_parity_solver_report,
    )
    initialize_seed_registry(overwrite=False)
    base_sizes = parse_int_csv(args.base_sizes)
    payload = write_cfi_parity_solver_report(
        base_sizes=base_sizes,
        shuffle=not args.no_shuffle,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("CFI parity solver complete")
    print("Artifact: research/coset_workbench/cfi_parity_solver.json")
    print(f"Base sizes: {payload['base_sizes']}")
    print(f"Decoded rows: {payload['headline_metrics']['decoded_count']}")
    print(f"Dequantized rows: {payload['headline_metrics']['dequantized_count']}")
    print(f"Ambiguous controls: {payload['headline_metrics']['ambiguous_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- K{record['base_size']} n={record['vertex_count']} | {record['status']} | "
                f"untwisted={record['untwisted_decode']['global_twist_parity']} "
                f"twisted={record['twisted_decode']['global_twist_parity']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_cfi_structural_decoder(subparsers) -> None:
    cfi_structural_decoder = subparsers.add_parser(
        "cfi-structural-decoder",
        help="Run the promised regular-CFI gadget parity decoder across non-complete base families.",
    )
    cfi_structural_decoder.add_argument("--base-ids", default="complete-k5,triangular-prism,cube-q3,mobius-ladder-8,petersen,heawood-like-14")
    cfi_structural_decoder.add_argument("--seed", type=int, default=9041)
    cfi_structural_decoder.add_argument("--no-shuffle", action="store_true")
    cfi_structural_decoder.add_argument("--no-registry", action="store_true")
    cfi_structural_decoder.add_argument("--verbose", action="store_true")
    cfi_structural_decoder.set_defaults(func=command_cfi_structural_decoder)


def command_cfi_structural_decoder(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_cfi_structural_decoder_report,
    )
    initialize_seed_registry(overwrite=False)
    base_ids = [item.strip() for item in args.base_ids.split(",") if item.strip()]
    payload = write_cfi_structural_decoder_report(
        base_ids=base_ids,
        shuffle=not args.no_shuffle,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("CFI structural decoder complete")
    print("Artifact: research/coset_workbench/cfi_structural_decoder.json")
    print(f"Bases: {payload['base_ids']}")
    print(f"Decoded rows: {payload['headline_metrics']['decoded_count']}")
    print(f"Dequantized rows: {payload['headline_metrics']['dequantized_count']}")
    print(f"Ambiguous rows: {payload['headline_metrics']['ambiguous_count']}")
    print(f"Failed rows: {payload['headline_metrics']['failed_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- {record['base_id']} n={record['cfi_vertex_count']} | {record['status']} | "
                f"untwisted={record['untwisted_decode']['global_twist_parity']} "
                f"twisted={record['twisted_decode']['global_twist_parity']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_cfi_irregular_decoder(subparsers) -> None:
    cfi_irregular_decoder = subparsers.add_parser(
        "cfi-irregular-decoder",
        help="Run the degree-separated irregular-CFI structural parity decoder.",
    )
    cfi_irregular_decoder.add_argument("--base-ids", default="complete-bipartite-3-5,complete-bipartite-4-5,complete-tripartite-2-3-4")
    cfi_irregular_decoder.add_argument("--seed", type=int, default=13001)
    cfi_irregular_decoder.add_argument("--no-shuffle", action="store_true")
    cfi_irregular_decoder.add_argument("--no-registry", action="store_true")
    cfi_irregular_decoder.add_argument("--verbose", action="store_true")
    cfi_irregular_decoder.set_defaults(func=command_cfi_irregular_decoder)


def command_cfi_irregular_decoder(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_irregular_cfi_structural_decoder_report,
    )
    initialize_seed_registry(overwrite=False)
    base_ids = [item.strip() for item in args.base_ids.split(",") if item.strip()]
    payload = write_irregular_cfi_structural_decoder_report(
        base_ids=base_ids,
        shuffle=not args.no_shuffle,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Irregular CFI structural decoder complete")
    print("Artifact: research/coset_workbench/cfi_irregular_structural_decoder.json")
    print(f"Bases: {payload['base_ids']}")
    print(f"Decoded rows: {payload['headline_metrics']['decoded_count']}")
    print(f"Dequantized rows: {payload['headline_metrics']['dequantized_count']}")
    print(f"Proof debt rows: {payload['headline_metrics']['proof_debt_count']}")
    print(f"Degree-separated rows: {payload['headline_metrics']['degree_separated_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- {record['base']['id']} n={record['cfi_vertex_count']} | {record['status']} | "
                f"untwisted={record['untwisted_decode']['global_twist_parity']} "
                f"twisted={record['twisted_decode']['global_twist_parity']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_cfi_bipartite_decoder(subparsers) -> None:
    cfi_bipartite_decoder = subparsers.add_parser(
        "cfi-bipartite-decoder",
        help="Run the bipartition-based CFI structural decoder, including non-degree-separated stress rows.",
    )
    cfi_bipartite_decoder.add_argument("--base-ids", default="complete-k4,mobius-ladder-8,complete-bipartite-3-5,prism-degree4-hub")
    cfi_bipartite_decoder.add_argument("--seed", type=int, default=17011)
    cfi_bipartite_decoder.add_argument("--no-shuffle", action="store_true")
    cfi_bipartite_decoder.add_argument("--no-registry", action="store_true")
    cfi_bipartite_decoder.add_argument("--verbose", action="store_true")
    cfi_bipartite_decoder.set_defaults(func=command_cfi_bipartite_decoder)


def command_cfi_bipartite_decoder(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_bipartite_cfi_structural_decoder_report,
    )
    initialize_seed_registry(overwrite=False)
    base_ids = [item.strip() for item in args.base_ids.split(",") if item.strip()]
    payload = write_bipartite_cfi_structural_decoder_report(
        base_ids=base_ids,
        shuffle=not args.no_shuffle,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Bipartite CFI structural decoder complete")
    print("Artifact: research/coset_workbench/cfi_bipartite_structural_decoder.json")
    print(f"Bases: {payload['base_ids']}")
    print(f"Decoded rows: {payload['headline_metrics']['decoded_count']}")
    print(f"Dequantized rows: {payload['headline_metrics']['dequantized_count']}")
    print(f"Proof debt rows: {payload['headline_metrics']['proof_debt_count']}")
    print(f"Non-degree-separated rows: {payload['headline_metrics']['non_degree_separated_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- {record['base']['id']} n={record['cfi_vertex_count']} | {record['status']} | "
                f"untwisted={record['untwisted_decode']['global_twist_parity']} "
                f"twisted={record['twisted_decode']['global_twist_parity']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_individualized_wl(subparsers) -> None:
    individualized_wl = subparsers.add_parser(
        "individualized-wl",
        help="Run individualization-refinement WL baselines for graph/coset rows.",
    )
    individualized_wl.add_argument("--pairs", default="shrikhande-vs-rook,cfi-k4-parity-twist,cfi-k5-parity-twist,cycle-vs-chorded-cycle")
    individualized_wl.add_argument("--max-individualization", type=int, default=3)
    individualized_wl.add_argument("--tuple-cap", type=int, default=40_000)
    individualized_wl.add_argument("--no-registry", action="store_true")
    individualized_wl.add_argument("--verbose", action="store_true")
    individualized_wl.set_defaults(func=command_individualized_wl)


def command_individualized_wl(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_individualized_wl_baseline,
    )
    initialize_seed_registry(overwrite=False)
    pair_ids = [item.strip() for item in args.pairs.split(",") if item.strip()]
    payload = write_individualized_wl_baseline(
        pair_ids=pair_ids,
        max_individualization=args.max_individualization,
        tuple_cap=args.tuple_cap,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Individualized-WL baseline complete")
    print("Artifact: research/coset_workbench/individualized_wl_baseline.json")
    print(f"Pairs: {payload['headline_metrics']['pair_count']}")
    print(f"Dequantized pairs: {payload['headline_metrics']['dequantized_pair_count']}")
    print(f"Survivor pairs: {payload['headline_metrics']['survivor_pair_count']}")
    print(f"Proof-debt pairs: {payload['headline_metrics']['proof_debt_pair_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for audit in payload["pair_audits"]:
            print(f"- {audit['pair']['id']} | {audit['status']}")
            for record in audit["records"]:
                print(
                    f"  t={record['individualization_size']} | {record['status']} | "
                    f"count={record['tuple_count']}"
                )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_individualized_tensors(subparsers) -> None:
    individualized_tensors = subparsers.add_parser(
        "individualized-tensors",
        help="Run individualized rooted tensor/graphlet baselines for graph/coset rows.",
    )
    individualized_tensors.add_argument(
        "--pairs",
        default="shrikhande-vs-rook,cfi-k4-parity-twist,cfi-k5-parity-twist,cfi-k6-parity-twist,cycle-vs-chorded-cycle",
    )
    individualized_tensors.add_argument("--max-root-size", type=int, default=2)
    individualized_tensors.add_argument("--tuple-cap", type=int, default=3_000_000)
    individualized_tensors.add_argument("--no-registry", action="store_true")
    individualized_tensors.add_argument("--verbose", action="store_true")
    individualized_tensors.set_defaults(func=command_individualized_tensors)


def command_individualized_tensors(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_individualized_tensor_observables,
    )
    initialize_seed_registry(overwrite=False)
    pair_ids = [item.strip() for item in args.pairs.split(",") if item.strip()]
    payload = write_individualized_tensor_observables(
        pair_ids=pair_ids,
        max_root_size=args.max_root_size,
        tuple_cap=args.tuple_cap,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Individualized rooted tensor baseline complete")
    print("Artifact: research/coset_workbench/individualized_tensor_observables.json")
    print(f"Pairs: {payload['headline_metrics']['pair_count']}")
    print(f"Dequantized pairs: {payload['headline_metrics']['dequantized_pair_count']}")
    print(f"Survivor pairs: {payload['headline_metrics']['survivor_pair_count']}")
    print(f"Proof-debt pairs: {payload['headline_metrics']['proof_debt_pair_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for audit in payload["pair_audits"]:
            print(f"- {audit['pair']['id']} | {audit['status']}")
            for record in audit["records"]:
                print(
                    f"  roots={record['root_size']} | {record['status']} | "
                    f"extensions={record['extension_tuple_count']}"
                )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_representation_obstructions(subparsers) -> None:
    representation_obstructions = subparsers.add_parser(
        "representation-obstructions",
        help="Audit symmetric-group irrep growth and strong-Fourier no-go pressure.",
    )
    representation_obstructions.add_argument("--n-values", default="4,5,6,8,10,12,14,16")
    representation_obstructions.add_argument("--no-registry", action="store_true")
    representation_obstructions.add_argument("--verbose", action="store_true")
    representation_obstructions.set_defaults(func=command_representation_obstructions)


def command_representation_obstructions(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_representation_obstruction_report,
    )
    initialize_seed_registry(overwrite=False)
    n_values = parse_int_csv(args.n_values)
    payload = write_representation_obstruction_report(
        n_values=n_values,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Representation obstruction report complete")
    print("Artifact: research/representation/symmetric_group_obstructions.json")
    print(f"n values: {payload['n_values']}")
    print(f"No-go pressure rows: {payload['headline_metrics']['no_go_pressure_count']}")
    print(f"Min low-dimensional mass: {payload['headline_metrics']['min_low_dimension_mass']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- S_{record['n']} partitions={record['partition_count']} | {record['status']} | "
                f"low-dim-mass={record['low_dimension_mass']:.4g} balanced={record['balanced_shape_mass']:.4g}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_weak_fourier(subparsers) -> None:
    weak_fourier = subparsers.add_parser(
        "weak-fourier",
        help="Audit weak Fourier irrep-label signal for symmetric-group involution hidden subgroups.",
    )
    weak_fourier.add_argument("--n-values", default="6,8,10,12,14,16")
    weak_fourier.add_argument("--no-registry", action="store_true")
    weak_fourier.add_argument("--verbose", action="store_true")
    weak_fourier.set_defaults(func=command_weak_fourier)


def command_weak_fourier(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_weak_fourier_signal_report,
    )
    initialize_seed_registry(overwrite=False)
    n_values = parse_int_csv(args.n_values)
    payload = write_weak_fourier_signal_report(
        n_values=n_values,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Weak Fourier signal audit complete")
    print("Artifact: research/representation/weak_fourier_involution_signal.json")
    print(f"Records: {payload['headline_metrics']['record_count']}")
    print(f"Nearly Plancherel: {payload['headline_metrics']['near_plancherel_count']}")
    print(f"Small signal: {payload['headline_metrics']['small_signal_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- S_{record['n']} {record['involution_type']} r={record['transposition_count']} | "
                f"{record['status']} | tv={record['total_variation_from_plancherel']:.4g} "
                f"low-frac={record['low_dimension_signal_fraction']:.4g}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_diagram_hidden_subalgebra_coset_no_go(subparsers) -> None:
    diagram_hidden_subalgebra_coset_no_go = subparsers.add_parser(
        "diagram-hidden-subalgebra-coset-no-go",
        help="Exp Diagram Hidden Subalgebra Coset No Go",
    )
    diagram_hidden_subalgebra_coset_no_go.set_defaults(func=command_diagram_hidden_subalgebra_coset_no_go)


def command_diagram_hidden_subalgebra_coset_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_diagram_hidden_subalgebra_coset_no_go
    report = write_diagram_hidden_subalgebra_coset_no_go()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_diagram_multiplicity_source_mass_gate(subparsers) -> None:
    diagram_multiplicity_source_mass_gate = subparsers.add_parser(
        "diagram-multiplicity-source-mass-gate",
        help="Exp Diagram Multiplicity Source Mass Gate",
    )
    diagram_multiplicity_source_mass_gate.set_defaults(func=command_diagram_multiplicity_source_mass_gate)


def command_diagram_multiplicity_source_mass_gate(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_diagram_multiplicity_source_mass_gate
    report = write_diagram_multiplicity_source_mass_gate()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_all_codimension_baba_no_go(subparsers) -> None:
    all_codimension_baba_no_go = subparsers.add_parser(
        "all-codimension-baba-no-go",
        help="Exp Code Self Dual Wreath All Codimension Baba No Go",
    )
    all_codimension_baba_no_go.set_defaults(func=command_all_codimension_baba_no_go)


def command_all_codimension_baba_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_all_codimension_baba_no_go_report
    report = write_all_codimension_baba_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_class_uniform_commutator_moment(subparsers) -> None:
    class_uniform_commutator_moment = subparsers.add_parser(
        "class-uniform-commutator-moment",
        help="Exp Code Self Dual Wreath Class Uniform Commutator Moment",
    )
    class_uniform_commutator_moment.set_defaults(func=command_class_uniform_commutator_moment)


def command_class_uniform_commutator_moment(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_class_uniform_commutator_moment_report
    report = write_class_uniform_commutator_moment_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_codimension_one_commuting_compression_no_go(subparsers) -> None:
    codimension_one_commuting_compression_no_go = subparsers.add_parser(
        "codimension-one-commuting-compression-no-go",
        help="Exp Code Self Dual Wreath Codimension One Commuting Compression No Go",
    )
    codimension_one_commuting_compression_no_go.set_defaults(func=command_codimension_one_commuting_compression_no_go)


def command_codimension_one_commuting_compression_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_codimension_one_commuting_compression_no_go_report
    report = write_codimension_one_commuting_compression_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_codimension_two_universal_no_go(subparsers) -> None:
    codimension_two_universal_no_go = subparsers.add_parser(
        "codimension-two-universal-no-go",
        help="Exp Code Self Dual Wreath Codimension Two Universal No Go",
    )
    codimension_two_universal_no_go.set_defaults(func=command_codimension_two_universal_no_go)


def command_codimension_two_universal_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_codimension_two_universal_no_go_report
    report = write_codimension_two_universal_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_commutator_sector_filter_no_go(subparsers) -> None:
    commutator_sector_filter_no_go = subparsers.add_parser(
        "commutator-sector-filter-no-go",
        help="Exp Code Self Dual Wreath Commutator Sector Filter No Go",
    )
    commutator_sector_filter_no_go.set_defaults(func=command_commutator_sector_filter_no_go)


def command_commutator_sector_filter_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_commutator_sector_filter_no_go_report
    report = write_commutator_sector_filter_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_component_block_coherence_boundary(subparsers) -> None:
    component_block_coherence_boundary = subparsers.add_parser(
        "component-block-coherence-boundary",
        help="Exp Code Self Dual Wreath Component Block Coherence Boundary",
    )
    component_block_coherence_boundary.set_defaults(func=command_component_block_coherence_boundary)


def command_component_block_coherence_boundary(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_component_block_coherence_boundary_report
    report = write_component_block_coherence_boundary_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_component_coefficient_projection_normal_form(subparsers) -> None:
    component_coefficient_projection_normal_form = subparsers.add_parser(
        "component-coefficient-projection-normal-form",
        help="Exp Code Self Dual Wreath Component Coefficient Projection Normal Form",
    )
    component_coefficient_projection_normal_form.set_defaults(func=command_component_coefficient_projection_normal_form)


def command_component_coefficient_projection_normal_form(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_component_coefficient_projection_normal_form_report
    report = write_component_coefficient_projection_normal_form_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_component_noncrossing_lower_bound(subparsers) -> None:
    component_noncrossing_lower_bound = subparsers.add_parser(
        "component-noncrossing-lower-bound",
        help="Exp Code Self Dual Wreath Component Noncrossing Lower Bound",
    )
    component_noncrossing_lower_bound.set_defaults(func=command_component_noncrossing_lower_bound)


def command_component_noncrossing_lower_bound(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_component_noncrossing_lower_bound_report
    report = write_component_noncrossing_lower_bound_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_full_support_pair_budget_no_go(subparsers) -> None:
    full_support_pair_budget_no_go = subparsers.add_parser(
        "full-support-pair-budget-no-go",
        help="Exp Code Self Dual Wreath Full Support Pair Budget No Go",
    )
    full_support_pair_budget_no_go.set_defaults(func=command_full_support_pair_budget_no_go)


def command_full_support_pair_budget_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_full_support_pair_budget_no_go_report
    report = write_full_support_pair_budget_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_information_set_universal_no_go(subparsers) -> None:
    information_set_universal_no_go = subparsers.add_parser(
        "information-set-universal-no-go",
        help="Exp Code Self Dual Wreath Information Set Universal No Go",
    )
    information_set_universal_no_go.set_defaults(func=command_information_set_universal_no_go)


def command_information_set_universal_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_information_set_universal_no_go_report
    report = write_information_set_universal_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_interleaved_even_parity_no_go(subparsers) -> None:
    interleaved_even_parity_no_go = subparsers.add_parser(
        "interleaved-even-parity-no-go",
        help="Exp Code Self Dual Wreath Interleaved Even Parity No Go",
    )
    interleaved_even_parity_no_go.set_defaults(func=command_interleaved_even_parity_no_go)


def command_interleaved_even_parity_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_interleaved_even_parity_no_go_report
    report = write_interleaved_even_parity_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_interleaved_leaf_pressure_no_go(subparsers) -> None:
    interleaved_leaf_pressure_no_go = subparsers.add_parser(
        "interleaved-leaf-pressure-no-go",
        help="Exp Code Self Dual Wreath Interleaved Leaf Pressure No Go",
    )
    interleaved_leaf_pressure_no_go.set_defaults(func=command_interleaved_leaf_pressure_no_go)


def command_interleaved_leaf_pressure_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_interleaved_leaf_pressure_no_go_report
    report = write_interleaved_leaf_pressure_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_interleaved_product_lift_no_go(subparsers) -> None:
    interleaved_product_lift_no_go = subparsers.add_parser(
        "interleaved-product-lift-no-go",
        help="Exp Code Self Dual Wreath Interleaved Product Lift No Go",
    )
    interleaved_product_lift_no_go.set_defaults(func=command_interleaved_product_lift_no_go)


def command_interleaved_product_lift_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_interleaved_product_lift_no_go_report
    report = write_interleaved_product_lift_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_nonsystematic_incidence_lattice_bound(subparsers) -> None:
    nonsystematic_incidence_lattice_bound = subparsers.add_parser(
        "nonsystematic-incidence-lattice-bound",
        help="Exp Code Self Dual Wreath Nonsystematic Incidence Lattice Bound",
    )
    nonsystematic_incidence_lattice_bound.set_defaults(func=command_nonsystematic_incidence_lattice_bound)


def command_nonsystematic_incidence_lattice_bound(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_nonsystematic_incidence_lattice_bound_report
    report = write_nonsystematic_incidence_lattice_bound_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_nonsystematic_mod_four_no_go(subparsers) -> None:
    nonsystematic_mod_four_no_go = subparsers.add_parser(
        "nonsystematic-mod-four-no-go",
        help="Exp Code Self Dual Wreath Nonsystematic Mod Four No Go",
    )
    nonsystematic_mod_four_no_go.set_defaults(func=command_nonsystematic_mod_four_no_go)


def command_nonsystematic_mod_four_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_nonsystematic_mod_four_no_go_report
    report = write_nonsystematic_mod_four_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_nonsystematic_pair_witness_collapse(subparsers) -> None:
    nonsystematic_pair_witness_collapse = subparsers.add_parser(
        "nonsystematic-pair-witness-collapse",
        help="Exp Code Self Dual Wreath Nonsystematic Pair Witness Collapse",
    )
    nonsystematic_pair_witness_collapse.set_defaults(func=command_nonsystematic_pair_witness_collapse)


def command_nonsystematic_pair_witness_collapse(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_nonsystematic_pair_witness_collapse_report
    report = write_nonsystematic_pair_witness_collapse_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_nonsystematic_twisted_star_no_go(subparsers) -> None:
    nonsystematic_twisted_star_no_go = subparsers.add_parser(
        "nonsystematic-twisted-star-no-go",
        help="Exp Code Self Dual Wreath Nonsystematic Twisted Star No Go",
    )
    nonsystematic_twisted_star_no_go.set_defaults(func=command_nonsystematic_twisted_star_no_go)


def command_nonsystematic_twisted_star_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_nonsystematic_twisted_star_no_go_report
    report = write_nonsystematic_twisted_star_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_plancherel_target_word_collapse(subparsers) -> None:
    plancherel_target_word_collapse = subparsers.add_parser(
        "plancherel-target-word-collapse",
        help="Exp Code Self Dual Wreath Plancherel Target Word Collapse",
    )
    plancherel_target_word_collapse.set_defaults(func=command_plancherel_target_word_collapse)


def command_plancherel_target_word_collapse(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_plancherel_target_word_collapse_report
    report = write_plancherel_target_word_collapse_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_poisson_ridge_word_mixture(subparsers) -> None:
    poisson_ridge_word_mixture = subparsers.add_parser(
        "poisson-ridge-word-mixture",
        help="Exp Code Self Dual Wreath Poisson Ridge Word Mixture",
    )
    poisson_ridge_word_mixture.set_defaults(func=command_poisson_ridge_word_mixture)


def command_poisson_ridge_word_mixture(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_poisson_ridge_word_mixture_report
    report = write_poisson_ridge_word_mixture_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_same_support_triangle_target_no_go(subparsers) -> None:
    same_support_triangle_target_no_go = subparsers.add_parser(
        "same-support-triangle-target-no-go",
        help="Exp Code Self Dual Wreath Same Support Triangle Target No Go",
    )
    same_support_triangle_target_no_go.set_defaults(func=command_same_support_triangle_target_no_go)


def command_same_support_triangle_target_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_same_support_triangle_target_no_go_report
    report = write_same_support_triangle_target_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_separator_defect_frontier(subparsers) -> None:
    separator_defect_frontier = subparsers.add_parser(
        "separator-defect-frontier",
        help="Exp Code Self Dual Wreath Separator Defect Frontier",
    )
    separator_defect_frontier.set_defaults(func=command_separator_defect_frontier)


def command_separator_defect_frontier(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_separator_defect_frontier_report
    report = write_separator_defect_frontier_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_systematic_stopping_core_no_go(subparsers) -> None:
    systematic_stopping_core_no_go = subparsers.add_parser(
        "systematic-stopping-core-no-go",
        help="Exp Code Self Dual Wreath Systematic Stopping Core No Go",
    )
    systematic_stopping_core_no_go.set_defaults(func=command_systematic_stopping_core_no_go)


def command_systematic_stopping_core_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_systematic_stopping_core_no_go_report
    report = write_systematic_stopping_core_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_translated_parity_commutator_no_go(subparsers) -> None:
    translated_parity_commutator_no_go = subparsers.add_parser(
        "translated-parity-commutator-no-go",
        help="Exp Code Self Dual Wreath Translated Parity Commutator No Go",
    )
    translated_parity_commutator_no_go.set_defaults(func=command_translated_parity_commutator_no_go)


def command_translated_parity_commutator_no_go(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_translated_parity_commutator_no_go_report
    report = write_translated_parity_commutator_no_go_report()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_semidirect_hms_transfer_boundary(subparsers) -> None:
    semidirect_hms_transfer_boundary = subparsers.add_parser(
        "semidirect-hms-transfer-boundary",
        help="Exp Semidirect Hms Transfer Boundary",
    )
    semidirect_hms_transfer_boundary.set_defaults(func=command_semidirect_hms_transfer_boundary)


def command_semidirect_hms_transfer_boundary(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_semidirect_hms_transfer_boundary
    report = write_semidirect_hms_transfer_boundary()
    print(f"Analysis complete: {args.command}")
    print(f"Status: {report.get('status')}")
    print(f"Registry valid: {validate_registry()['valid']}")
    return 0


def add_cfi_code_reduction(subparsers) -> None:
    cfi_code_reduction = subparsers.add_parser(
        "cfi-code-reduction",
        help="Certify the faithful CFI graph-to-code reduction and run legal graph-side dequantization attacks.",
    )
    cfi_code_reduction.add_argument(
        "--bases",
        default="complete-k5,triangular-prism,cube-q3,mobius-ladder-8,petersen,heawood-like-14",
    )
    cfi_code_reduction.add_argument("--seed", type=int, default=14_071)
    cfi_code_reduction.add_argument("--no-registry", action="store_true")
    cfi_code_reduction.add_argument("--verbose", action="store_true")
    cfi_code_reduction.set_defaults(func=command_cfi_code_reduction)


def command_cfi_code_reduction(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry, write_cfi_graph_code_reduction
    initialize_seed_registry(overwrite=False)
    base_ids = [item.strip() for item in args.bases.split(",") if item.strip()]
    payload = write_cfi_graph_code_reduction(
        base_ids=base_ids or None,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    metrics = payload["headline_metrics"]
    print("Faithful CFI graph-to-code reduction audit complete")
    print("Artifact: research/code_equivalence/cfi_code_reduction.json")
    print(f"Theorem directions certified: {metrics['theorem_direction_count']}")
    print(f"Graph recoveries verified: {metrics['recovery_verified_count']}")
    print(f"Equivalent controls verified: {metrics['equivalent_control_verified_count']}")
    print(f"Promised-family dequantizations: {metrics['promised_decoder_dequantized_count']}")
    print(f"Transferred GI proof debt: {metrics['transferred_gi_proof_debt_count']}")
    print(f"Positive quantum evidence: {metrics['positive_quantum_evidence_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- {record['base_id']} | [{record['code_dimension']},{record['code_length']}] | "
                f"{record['status']} | decoder={record['promised_decoder_recovers_parity']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_dequantize(subparsers) -> None:
    dequantize = subparsers.add_parser("dequantize", help="Scan candidates/results for classical dequantization risks.")
    dequantize.add_argument("--verbose", action="store_true")
    dequantize.set_defaults(func=command_dequantize)


def command_dequantize(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry, write_dequantization_report
    initialize_seed_registry(overwrite=False)
    report = write_dequantization_report()
    validation = validate_registry()
    print("Dequantization report complete")
    print("Report: research/dequantization_report.json")
    print("Attack matrix: research/dequantization_attack_matrix.json")
    print("Registry: research/registry/dequantization_checks.json")
    print(f"Findings: {report['finding_count']}")
    print(f"Blocking findings: {report['blocking_finding_count']}")
    matrix_summary = report.get("attack_legality_matrix", {}).get("summary", {})
    if matrix_summary:
        print(
            "Attack matrix: "
            f"{matrix_summary.get('attack_row_count', 0)} attack rows, "
            f"{matrix_summary.get('query_model_row_count', 0)} query-model rows, "
            f"{matrix_summary.get('random_sample_undersampled_gap_count', 0)} undersampled sampled-access gaps"
        )
    print(f"Status: {report['status']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for finding in report["findings"]:
            print(f"- {finding['severity']} | {finding['target_id']} | {finding['evidence']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_baselines(subparsers) -> None:
    baselines = subparsers.add_parser("baselines", help="Run classical baseline sweeps across hidden-shift query/sample budgets.")
    baselines.add_argument("--families", default="bent_quadratic_f2,masked_quadratic_f2,quartic_character,kloosterman_trace,noisy_cubic_chirp,fp2_quadratic_form,mm_majority_bent_f2")
    baselines.add_argument("--n-values", default="5,6,7,8")
    baselines.add_argument("--sample-counts", default="4,8,16,32,64,128")
    baselines.add_argument("--shift", type=int, default=7)
    baselines.add_argument("--seed", type=int, default=0)
    baselines.add_argument("--no-registry", action="store_true")
    baselines.add_argument("--verbose", action="store_true")
    baselines.set_defaults(func=command_baselines)


def command_baselines(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_hidden_shift_baselines,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_hidden_shift_baselines(
        families=families,
        n_values=parse_int_csv(args.n_values),
        sample_counts=parse_int_csv(args.sample_counts),
        shift=args.shift,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Classical baseline sweep complete")
    print("Artifact: research/classical_baselines/hidden_shift_baselines.json")
    print(f"Rows: {payload['row_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_verdict']} | "
                f"random={summary['random_sample_recovery_count']} "
                f"evaluator={summary['low_complexity_evaluator_recovery_count']} "
                f"collision_survival={summary['collision_scale_survival_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_query_lower_bounds(subparsers) -> None:
    query_lower_bounds = subparsers.add_parser(
        "query-lower-bounds",
        aliases=["hidden-shift-lower-bounds"],
        help="Probe hidden-shift query/time lower-bound gaps with exhaustive candidate fingerprints.",
    )
    query_lower_bounds.add_argument(
        "--families",
        default="quadratic_chirp,cubic_chirp,kloosterman_trace,legendre_symbol,quartic_character,fp2_quadratic_form,mm_majority_bent_f2,bent_quadratic_f2,masked_quadratic_f2,noisy_cubic_chirp",
    )
    query_lower_bounds.add_argument("--n-values", default="5,6,7,8")
    query_lower_bounds.add_argument("--sample-counts", default="2,4,8,16,32,64")
    query_lower_bounds.add_argument("--shift", type=int, default=7)
    query_lower_bounds.add_argument("--seed", type=int, default=0)
    query_lower_bounds.add_argument("--trials", type=int, default=5)
    query_lower_bounds.add_argument("--no-registry", action="store_true")
    query_lower_bounds.add_argument("--verbose", action="store_true")
    query_lower_bounds.set_defaults(func=command_query_lower_bounds)


def command_query_lower_bounds(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_hidden_shift_query_lower_bounds,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_hidden_shift_query_lower_bounds(
        families=families,
        n_values=parse_int_csv(args.n_values),
        sample_counts=parse_int_csv(args.sample_counts),
        shift=args.shift,
        seed=args.seed,
        trials=args.trials,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Hidden-shift query lower-bound probe complete")
    print("Artifact: research/classical_baselines/hidden_shift_query_lower_bounds.json")
    print(f"Rows: {payload['row_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_verdict']} | "
                f"poly-fingerprints={summary['poly_sample_unique_count']} "
                f"chosen-poly={summary.get('chosen_query_poly_unique_count', 0)} "
                f"agreement-ceilings={summary.get('agreement_query_ceiling_count', 0)} "
                f"overlap-collisions={summary['overlap_scale_collision_count']} "
                f"undersampled={summary['undersampled_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_learnability(subparsers) -> None:
    learnability = subparsers.add_parser("learnability", help="Run low-degree and sparse-structure learnability baselines.")
    learnability.add_argument(
        "--families",
        default="quadratic_chirp,cubic_chirp,noisy_cubic_chirp,kloosterman_trace,quartic_character,fp2_quadratic_form,mm_majority_bent_f2,bent_quadratic_f2,masked_quadratic_f2",
    )
    learnability.add_argument("--n-values", default="5,6,7,8")
    learnability.add_argument("--samples", type=int, default=128)
    learnability.add_argument("--seed", type=int, default=0)
    learnability.add_argument("--no-registry", action="store_true")
    learnability.add_argument("--verbose", action="store_true")
    learnability.set_defaults(func=command_learnability)


def command_learnability(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_learnability_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_learnability_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        samples=args.samples,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Learnability baseline report complete")
    print("Artifact: research/classical_baselines/learnability_baselines.json")
    print(f"Records: {payload['record_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_verdict']} | "
                f"dequantized={summary['dequantized_low_degree_count']} "
                f"unresolved={summary['high_degree_or_unresolved_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_fourier_learnability(subparsers) -> None:
    fourier_learnability = subparsers.add_parser(
        "fourier-learnability",
        aliases=["compressibility"],
        help="Run sparse Fourier and derivative-spectrum compressibility baselines.",
    )
    fourier_learnability.add_argument(
        "--families",
        default="quadratic_chirp,cubic_chirp,noisy_cubic_chirp,kloosterman_trace,quartic_character,fp2_quadratic_form,mm_majority_bent_f2,bent_quadratic_f2,masked_quadratic_f2",
    )
    fourier_learnability.add_argument("--n-values", default="5,6,7,8")
    fourier_learnability.add_argument("--sample-counts", default="4,8,16,32,64,128")
    fourier_learnability.add_argument("--no-registry", action="store_true")
    fourier_learnability.add_argument("--verbose", action="store_true")
    fourier_learnability.set_defaults(func=command_fourier_learnability)


def command_fourier_learnability(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_fourier_compressibility_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_fourier_compressibility_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        sample_counts=parse_int_csv(args.sample_counts),
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Fourier compressibility baseline report complete")
    print("Artifact: research/classical_baselines/fourier_compressibility_baselines.json")
    print(f"Rows: {payload['row_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_verdict']} | "
                f"evaluator={summary['explicit_evaluator_sparse_recovery_count']} "
                f"sample={summary['random_sample_sparse_recovery_count']} "
                f"derivative={summary['derivative_sparse_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_character_shift(subparsers) -> None:
    character_shift = subparsers.add_parser(
        "character-shift",
        help="Run multiplicative-character hidden-shift sample/elimination baselines.",
    )
    character_shift.add_argument("--families", default="legendre_symbol,quartic_character")
    character_shift.add_argument("--n-values", default="5,6,7,8")
    character_shift.add_argument("--sample-counts", default="2,4,8,16,32")
    character_shift.add_argument("--shift", type=int, default=7)
    character_shift.add_argument("--seed", type=int, default=0)
    character_shift.add_argument("--no-registry", action="store_true")
    character_shift.add_argument("--verbose", action="store_true")
    character_shift.set_defaults(func=command_character_shift)


def command_character_shift(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_character_shift_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_character_shift_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        sample_counts=parse_int_csv(args.sample_counts),
        shift=args.shift,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Multiplicative-character shift baseline report complete")
    print("Artifact: research/classical_baselines/character_shift_baselines.json")
    print(f"Rows: {payload['row_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_verdict']} | "
                f"poly-sample={summary['unique_by_poly_samples_count']} "
                f"exhaustive={summary['exhaustive_time_only_count']} "
                f"insufficient={summary['insufficient_sample_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_character_decoders(subparsers) -> None:
    character_decoders = subparsers.add_parser(
        "character-decoders",
        help="Search non-exhaustive decoders for multiplicative-character hidden shifts.",
    )
    character_decoders.add_argument("--families", default="legendre_symbol,quartic_character")
    character_decoders.add_argument("--n-values", default="5,6,7,8")
    character_decoders.add_argument("--sample-counts", default="4,8,16,32")
    character_decoders.add_argument("--shift", type=int, default=7)
    character_decoders.add_argument("--seed", type=int, default=0)
    character_decoders.add_argument("--no-registry", action="store_true")
    character_decoders.add_argument("--verbose", action="store_true")
    character_decoders.set_defaults(func=command_character_decoders)


def command_character_decoders(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_character_decoder_search_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_character_decoder_search_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        sample_counts=parse_int_csv(args.sample_counts),
        shift=args.shift,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Multiplicative-character decoder search complete")
    print("Artifact: research/classical_baselines/character_decoder_search.json")
    print(f"Attempts: {payload['attempt_count']}")
    print(f"Probes: {payload['probe_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_verdict']} | "
                f"poly-style={summary['non_exhaustive_success_count']} "
                f"pair-ratio={summary.get('pair_ratio_filter_success_count', 0)} "
                f"algebraic-degree={summary.get('algebraic_degree_exponential_success_count', 0)} "
                f"exhaustive={summary['exhaustive_success_count']} "
                f"invariant={summary['shift_invariant_probe_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_character_lower_bound(subparsers) -> None:
    character_lower_bound = subparsers.add_parser(
        "character-lower-bound",
        aliases=["character-decoding-lower-bound"],
        help="Build the multiplicative-character sample/decode lower-bound ledger.",
    )
    character_lower_bound.add_argument("--families", default="legendre_symbol,quartic_character")
    character_lower_bound.add_argument("--n-values", default="5,6,7,8")
    character_lower_bound.add_argument("--sample-counts", default="4,8,16,32")
    character_lower_bound.add_argument("--shift", type=int, default=7)
    character_lower_bound.add_argument("--seed", type=int, default=0)
    character_lower_bound.add_argument("--trials", type=int, default=5)
    character_lower_bound.add_argument("--no-registry", action="store_true")
    character_lower_bound.add_argument("--verbose", action="store_true")
    character_lower_bound.set_defaults(func=command_character_lower_bound)


def command_character_lower_bound(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_character_shift_lower_bound_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_character_shift_lower_bound_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        sample_counts=parse_int_csv(args.sample_counts),
        shift=args.shift,
        seed=args.seed,
        trials=args.trials,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Multiplicative-character lower-bound ledger complete")
    print("Artifact: research/classical_baselines/character_shift_lower_bound.json")
    print(f"Rows: {payload['row_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_status']} | "
                f"sample={summary['sample_fingerprint_count']} "
                f"chosen={summary['chosen_query_fingerprint_count']} "
                f"pair-ratio={summary.get('pair_ratio_filter_success_count', 0)} "
                f"max-pair-exp={summary.get('max_pair_ratio_operation_exponent_per_bit', 0.0):.2f} "
                f"gcd={summary['full_degree_gcd_success_count']} "
                f"max-gcd-exp={summary['max_gcd_operation_exponent_per_bit']:.2f}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_character_moments(subparsers) -> None:
    character_moments = subparsers.add_parser(
        "character-moments",
        aliases=["character-moment-obstruction"],
        help="Check exact low-degree moment obstructions for multiplicative-character shifts.",
    )
    character_moments.add_argument("--families", default="legendre_symbol,quartic_character")
    character_moments.add_argument("--n-values", default="5,6,7,8")
    character_moments.add_argument("--no-registry", action="store_true")
    character_moments.add_argument("--verbose", action="store_true")
    character_moments.set_defaults(func=command_character_moments)


def command_character_moments(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_character_moment_obstruction_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_character_moment_obstruction_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Multiplicative-character moment obstruction complete")
    print("Artifact: research/classical_baselines/character_moment_obstruction.json")
    print(f"Rows: {payload['row_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_status']} | "
                f"min-first-nonzero={summary['minimum_first_nonzero_degree']} "
                f"blocked={summary['all_rows_block_low_degree_moments']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_character_query_info(subparsers) -> None:
    character_query_info = subparsers.add_parser(
        "character-query-info",
        aliases=["character-query-information"],
        help="Audit information-theoretic query ceilings for multiplicative-character shifts.",
    )
    character_query_info.add_argument("--families", default="legendre_symbol,quartic_character")
    character_query_info.add_argument("--n-values", default="5,6,7,8")
    character_query_info.add_argument("--failure-probability", type=float, default=0.01)
    character_query_info.add_argument("--no-registry", action="store_true")
    character_query_info.add_argument("--verbose", action="store_true")
    character_query_info.set_defaults(func=command_character_query_info)


def command_character_query_info(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_character_query_information_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_character_query_information_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        failure_probability=args.failure_probability,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Multiplicative-character query information ceiling complete")
    print("Artifact: research/classical_baselines/character_query_information.json")
    print(f"Rows: {payload['row_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_status']} | "
                f"max-union-bound-q={summary['max_union_bound_queries']} "
                f"max-q/logp={summary['max_query_ceiling_over_log2_prime']:.2f} "
                f"killed={summary['query_lower_bound_killed_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_character_complexity(subparsers) -> None:
    character_complexity = subparsers.add_parser(
        "character-complexity",
        help="Audit shifted-character classical upper bounds, preprocessing, advice, and reduction debt.",
    )
    character_complexity.add_argument("--families", default="legendre_symbol,quartic_character")
    character_complexity.add_argument("--n-values", default="5,6,7,8,9,10")
    character_complexity.add_argument("--shift", type=int, default=7)
    character_complexity.add_argument("--max-prefix-factor", type=int, default=8)
    character_complexity.add_argument("--no-registry", action="store_true")
    character_complexity.add_argument("--verbose", action="store_true")
    character_complexity.set_defaults(func=command_character_complexity)


def command_character_complexity(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_character_shift_complexity_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_character_shift_complexity_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        shift=args.shift,
        max_prefix_factor=args.max_prefix_factor,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    metrics = payload["headline_metrics"]
    print("Multiplicative-character complexity/preprocessing audit complete")
    print("Artifact: research/classical_baselines/character_shift_complexity.json")
    print(f"Rows: {metrics['preprocessing_row_count']}")
    print(f"Fixed-prefix online decodes: {metrics['fixed_prefix_decode_success_count']}")
    print(f"Uniform polylog decoders: {metrics['uniform_polylog_classical_decoder_count']}")
    print(f"Natural reductions: {metrics['natural_problem_reduction_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for row in payload["preprocessing_records"]:
            print(
                f"- {row['family_id']} n={row['n_bits']} p={row['prime']} | {row['status']} | "
                f"prefix={row['first_globally_unique_prefix']} | prefix/n={row['prefix_over_n_bits']} | "
                f"preprocess={row['preprocessing_operations']} | online={row['online_lookup_operations']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_family_triage(subparsers) -> None:
    family_triage = subparsers.add_parser("family-triage", help="Triage hidden-shift phase families across baseline artifacts.")
    family_triage.add_argument("--no-registry", action="store_true")
    family_triage.add_argument("--verbose", action="store_true")
    family_triage.set_defaults(func=command_family_triage)


def command_family_triage(args: argparse.Namespace) -> int:
    from qsearch import validate_registry, write_phase_family_triage
    payload = write_phase_family_triage(write_registry=not args.no_registry)
    validation = validate_registry()
    print("Phase-family triage complete")
    print("Artifact: research/phase_workbench/phase_family_triage.json")
    print(f"Families: {payload['family_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in payload["records"]:
            print(
                f"- {record['family_id']} | {record['status']} | "
                f"blocker={record['primary_blocker']} | action={record['next_action']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_phase_naturalness(subparsers) -> None:
    phase_naturalness = subparsers.add_parser(
        "phase-naturalness",
        help="Audit hidden-shift phase families for artificial masks and unsupported descriptions.",
    )
    phase_naturalness.add_argument(
        "--families",
        default="quadratic_chirp,cubic_chirp,noisy_cubic_chirp,kloosterman_trace,quartic_character,legendre_symbol,fp2_quadratic_form,mm_majority_bent_f2,bent_quadratic_f2,masked_quadratic_f2",
    )
    phase_naturalness.add_argument("--n-values", default="5,6,7,8")
    phase_naturalness.add_argument("--no-registry", action="store_true")
    phase_naturalness.add_argument("--verbose", action="store_true")
    phase_naturalness.set_defaults(func=command_phase_naturalness)


def command_phase_naturalness(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_phase_family_naturalness_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_phase_family_naturalness_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Phase-family naturalness audit complete")
    print("Artifact: research/phase_workbench/phase_family_naturalness.json")
    print(f"Records: {payload['record_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_status']} | "
                f"artificial={summary['artificial_record_count']} natural={summary['natural_record_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_trace_functions(subparsers) -> None:
    trace_functions = subparsers.add_parser(
        "trace-functions",
        help="Search natural finite-field rational trace-function hidden-shift families.",
    )
    trace_functions.add_argument(
        "--families",
        default="trace_kloosterman_x_plus_inv,trace_quadratic_plus_inv,trace_cubic_plus_inv,trace_two_pole,trace_cubic_two_pole",
    )
    trace_functions.add_argument("--n-values", default="5,6,7,8")
    trace_functions.add_argument("--sample-counts", default="8,16,32,64")
    trace_functions.add_argument("--shift", type=int, default=7)
    trace_functions.add_argument("--seed", type=int, default=0)
    trace_functions.add_argument("--no-registry", action="store_true")
    trace_functions.add_argument("--verbose", action="store_true")
    trace_functions.set_defaults(func=command_trace_functions)


def command_trace_functions(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_trace_function_search_report,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_trace_function_search_report(
        families=families,
        n_values=parse_int_csv(args.n_values),
        sample_counts=parse_int_csv(args.sample_counts),
        shift=args.shift,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Trace-function hidden-shift search complete")
    print("Artifact: research/phase_workbench/trace_function_search.json")
    print(f"Records: {payload['record_count']}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for summary in payload["family_summaries"]:
            print(
                f"- {summary['family_id']} | {summary['best_status']} | "
                f"algebraic={summary.get('algebraic_decoder_count', 0)} "
                f"sample={summary['sample_dequantized_count']} sparse={summary['sparse_spectrum_count']} "
                f"low_degree={summary['low_degree_count']} unresolved={summary['unresolved_count']}"
            )
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_run(subparsers) -> None:
    run = subparsers.add_parser("run", help="Run a registry experiment by id.")
    run.add_argument("experiment_id", nargs="?")
    run.add_argument("--all-supported", action="store_true")
    run.add_argument("--list-supported", action="store_true")
    run.add_argument("--verbose", action="store_true")
    run.set_defaults(func=command_run)


def command_run(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        run_experiment,
        run_supported_experiments,
        supported_experiment_ids,
        validate_registry,
    )
    initialize_seed_registry(overwrite=False)
    if args.list_supported:
        print("Supported experiment IDs")
        print("========================")
        for experiment_id in supported_experiment_ids():
            print(experiment_id)
        return 0
    if args.all_supported:
        results = run_supported_experiments()
    else:
        if not args.experiment_id:
            raise SystemExit("run requires EXPERIMENT_ID unless --all-supported is set")
        results = [run_experiment(args.experiment_id)]
    validation = validate_registry()
    print("Experiment runner complete")
    for result in results:
        print(f"{result.experiment_id} -> {result.result_id} [{result.status}]")
        if args.verbose:
            print(f"  {result.summary}")
    print(f"Registry valid: {validation['valid']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_run_next(subparsers) -> None:
    run_next = subparsers.add_parser("run-next", help="Select and run the next highest-priority registry experiment.")
    run_next.add_argument("--dry-run", action="store_true")
    run_next.set_defaults(func=command_run_next)


def command_run_next(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        run_next_experiment,
        select_next_experiment,
        validate_registry,
    )
    initialize_seed_registry(overwrite=False)
    if args.dry_run:
        selection = select_next_experiment()
        print("Next experiment selection")
        print("=========================")
        print(f"Experiment: {selection.experiment_id}")
        print(f"Score: {selection.score}")
        print(f"Supported: {selection.supported}")
        print(f"Reason: {selection.reason}")
        return 0
    selection, result = run_next_experiment()
    validation = validate_registry()
    print("Next experiment run complete")
    print(f"Selected: {selection.experiment_id} (score={selection.score})")
    print(f"Reason: {selection.reason}")
    print(f"Result: {result.result_id} [{result.status}]")
    print("Run history: research/experiment_run_history.json")
    print("Trends: research/experiment_trends.json")
    print(f"Registry valid: {validation['valid']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_trends(subparsers) -> None:
    trends = subparsers.add_parser("trends", help="Build append-only experiment trend summaries.")
    trends.add_argument("--verbose", action="store_true")
    trends.set_defaults(func=command_trends)


def command_trends(args: argparse.Namespace) -> int:
    from qsearch import write_experiment_trends
    report = write_experiment_trends()
    print("Experiment trends complete")
    print("Artifact: research/experiment_trends.json")
    print(f"History records: {report['history_count']}")
    print(f"Trend records: {report['trend_count']}")
    if args.verbose:
        for trend in report["trends"]:
            print(
                f"- {trend['experiment_id']} runs={trend['run_count']} "
                f"latest={trend['latest_status']} blockers={trend['blocking_run_count']}"
            )
    return 0


def add_proof_routes(subparsers) -> None:
    proof_routes = subparsers.add_parser("proof-routes", help="Audit scoped proof dependencies and pinned evidence; not mathematical proof checking.")
    proof_routes.add_argument("--initialize", action="store_true", help="Create the curated initial manifest once; never overwrite existing evidence pins.")
    proof_routes.set_defaults(func=command_proof_routes)


def command_proof_routes(args: argparse.Namespace) -> int:
    from qsearch import initialize_proof_routes, write_proof_route_audit
    if args.initialize:
        initialize_proof_routes()
    report = write_proof_route_audit()
    print(f"Proof-route contracts: {report['claim_count']}")
    print(f"Unsupported assertions: {report['unsupported_assertion_count']}")
    print(f"Unresolved claims: {report['unresolved_claim_count']}")
    print("Contract audit only; mathematical truth and speedup claims are not certified.")
    return int(report["unsupported_assertion_count"] > 0)


def add_proofs(subparsers) -> None:
    proofs = subparsers.add_parser("proofs", help="Build per-candidate proof-obligation status records.")
    proofs.add_argument("--verbose", action="store_true")
    proofs.set_defaults(func=command_proofs)


def command_proofs(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry, write_proof_status_report
    initialize_seed_registry(overwrite=False)
    report = write_proof_status_report()
    validation = validate_registry()
    print("Proof status report complete")
    print("Report: research/proof_status_report.json")
    print("Proof debt: research/proof_debt_report.json")
    print("Registry: research/registry/proof_status.json")
    print(f"Proof statuses: {report['proof_status_count']}")
    print(f"Blocking statuses: {report['blocking_status_count']}")
    print(f"Needs evidence: {report['needs_evidence_count']}")
    print(
        "Proof debt: "
        f"{report.get('proof_debt_count', 0)} debts, "
        f"{report.get('lemma_count', 0)} lemmas, "
        f"{report.get('reduction_edge_count', 0)} reduction edges, "
        f"{report.get('counterexample_search_count', 0)} counterexample searches"
    )
    print(f"Status: {report['status']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for record in report["records"]:
            if record["status"] != "text-present":
                print(f"- {record['candidate_id']} {record['obligation_id']} {record['status']}: {record['evidence']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_reductions(subparsers) -> None:
    reductions = subparsers.add_parser(
        "reductions",
        help="Build typed reduction edges and reject routes with unproved model, complexity, or family coverage.",
    )
    reductions.add_argument("--max-verbose-issues", type=int, default=4)
    reductions.add_argument("--verbose", action="store_true")
    reductions.set_defaults(func=command_reductions)


def command_reductions(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        validate_registry,
        write_reduction_contract_audit,
        write_reduction_ledger,
    )
    initialize_seed_registry(overwrite=False)
    report = write_reduction_ledger()
    contract_audit = write_reduction_contract_audit()
    validation = validate_registry()
    print("Certificate-gated reduction ledger complete")
    print("Artifact: research/reductions/reduction_ledger.json")
    print("Registry: research/registry/reductions.json")
    print(f"Edges: {report['edge_count']} ({report['accepted_edge_count']} accepted, {report['blocked_edge_count']} blocked)")
    print(f"Routes: {report['route_count']} ({report['complete_route_count']} complete, {report['blocked_route_count']} blocked)")
    print(f"Blocked candidates: {report['blocked_candidate_count']}")
    print(
        f"Exact interface audits: {contract_audit['route_audit_count']} "
        f"({contract_audit['blocked_interface_count']} blocked)"
    )
    print(f"Status: {report['status']}")
    print(f"Summary: {report['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for route in report["routes"]:
            print(
                f"- {route['candidate_id']} | {route['id']} | {route['status']} | "
                f"blocking={len(route['blocking_edge_ids'])}"
            )
        for edge in report["edges"]:
            if edge["accepted"]:
                continue
            certificate = edge["certificate"]
            print(f"  {certificate['id']} | issues={len(edge['issues'])}")
            for issue in edge["issues"][: args.max_verbose_issues]:
                print(f"    {issue['field']}: {issue['message']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_reduction_contracts(subparsers) -> None:
    reduction_contracts = subparsers.add_parser(
        "reduction-contracts",
        help="Audit candidate interfaces against exact primary-source reduction theorem contracts.",
    )
    reduction_contracts.add_argument("--max-verbose-checks", type=int, default=5)
    reduction_contracts.add_argument("--verbose", action="store_true")
    reduction_contracts.set_defaults(func=command_reduction_contracts)


def command_reduction_contracts(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        write_reduction_contract_audit,
        write_theorem_catalog,
    )
    initialize_seed_registry(overwrite=False)
    catalog = write_theorem_catalog()
    report = write_reduction_contract_audit()
    print("Exact reduction theorem-contract audit complete")
    print("Catalog: research/reductions/theorem_contracts.json")
    print("Audit: research/reductions/interface_audit.json")
    print(f"Theorem contracts: {catalog['contract_count']}")
    print(f"Route interfaces: {report['route_audit_count']}")
    print(f"Blocked interfaces: {report['blocked_interface_count']}")
    print(f"Access mismatches: {report['access_mismatch_count']}")
    print(f"Family-coverage mismatches: {report['family_coverage_mismatch_count']}")
    print(f"Status: {report['status']}")
    print(f"Summary: {report['summary']}")
    if args.verbose:
        for audit in report["audits"]:
            failed = [check for check in audit["checks"] if not check["passed"]]
            print(
                f"- {audit['candidate_id']} | {audit['route_id']} | {audit['status']} | "
                f"failed={len(failed)} debt={audit['proof_debt_score']}"
            )
            for check in failed[: args.max_verbose_checks]:
                print(f"  {check['axis']}: {check['burden']}")
    return 0


def add_proof_queue(subparsers) -> None:
    proof_queue = subparsers.add_parser("proof-queue", help="Build a prioritized proof-debt work queue with commands and kill criteria.")
    proof_queue.add_argument("--max-items", type=int, default=30)
    proof_queue.add_argument("--verbose", action="store_true")
    proof_queue.set_defaults(func=command_proof_queue)


def command_proof_queue(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, write_proof_status_report, write_proof_work_queue
    initialize_seed_registry(overwrite=False)
    write_proof_status_report()
    report = write_proof_work_queue(max_items=args.max_items)
    print("Proof work queue complete")
    print("Artifact: research/proof_work_queue.json")
    print(f"Items: {report['work_item_count']}")
    print(f"Action clusters: {report['action_cluster_count']}")
    print(f"Ready to run: {report['ready_to_run_count']}")
    print(f"Theory/mixed: {report['theory_or_mixed_count']}")
    print(f"Status: {report['status']}")
    top = report.get("top_action_cluster") or report.get("top_work_item")
    if top:
        top_id = top.get("id", "cluster")
        print(f"Top: {top_id} | {top['work_type']} | score={top['priority_score']}")
        print(f"Command: {top['recommended_command']}")
    if args.verbose:
        for cluster in report["action_clusters"]:
            print(
                f"* cluster {cluster['work_type']} | score={cluster['priority_score']} | "
                f"candidates={cluster['affected_candidate_count']}"
            )
            print(f"  command: {cluster['recommended_command']}")
        for item in report["items"]:
            print(f"- {item['id']} | {item['work_type']} | score={item['priority_score']} | {item['status']}")
            print(f"  action: {item['recommended_action']}")
            print(f"  command: {item['recommended_command']}")
    return 0


def add_sweep(subparsers) -> None:
    sweep = subparsers.add_parser("sweep", help="Run parameter sweeps for executable workbenches.")
    sweep.add_argument("--kind", choices=["hidden-shift"], default="hidden-shift")
    sweep.add_argument("--n-values", default="5,6,7,8")
    sweep.add_argument("--sample-counts", default="256,512,1024,2048")
    sweep.add_argument("--families", default="bent_quadratic_f2,masked_quadratic_f2,quartic_character,kloosterman_trace,noisy_cubic_chirp")
    sweep.add_argument("--shift", type=int, default=7)
    sweep.add_argument("--seed", type=int, default=0)
    sweep.add_argument("--no-registry", action="store_true")
    sweep.set_defaults(func=command_sweep)


def command_sweep(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        parse_int_csv,
        validate_registry,
        write_hidden_shift_sweep,
    )
    initialize_seed_registry(overwrite=False)
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    payload = write_hidden_shift_sweep(
        n_values=parse_int_csv(args.n_values),
        sample_counts=parse_int_csv(args.sample_counts),
        families=families,
        shift=args.shift,
        seed=args.seed,
        write_registry=not args.no_registry,
    )
    validation = validate_registry()
    print("Scaling sweep complete")
    print("Artifact: research/scaling/hidden_shift_sweep.json")
    print(f"Rows: {len(payload['rows'])}")
    print(f"Status: {payload['status']}")
    print(f"Summary: {payload['summary']}")
    print(f"Registry valid: {validation['valid']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_conjectures(subparsers) -> None:
    conjectures = subparsers.add_parser("conjectures", help="Build candidate conjecture, assumption, reduction, and blocker records.")
    conjectures.add_argument("--verbose", action="store_true")
    conjectures.set_defaults(func=command_conjectures)


def command_conjectures(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry, write_conjecture_report
    initialize_seed_registry(overwrite=False)
    report = write_conjecture_report()
    validation = validate_registry()
    print("Conjecture report complete")
    print("Report: research/conjecture_report.json")
    print("Registry: research/registry/conjectures.json")
    print(f"Conjectures: {report['conjecture_count']}")
    print(f"Blocked: {report['blocked_count']}")
    print(f"Needs evidence: {report['needs_evidence_count']}")
    print(f"Active: {report['active_count']}")
    print(f"Status: {report['status']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for conjecture in report["conjectures"]:
            print(f"- {conjecture['id']} | {conjecture['status']} | blockers={len(conjecture['blocking_evidence'])}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_mutate(subparsers) -> None:
    mutate = subparsers.add_parser("mutate", help="Generate blocker-driven mutation proposals without accepting them as candidates.")
    mutate.add_argument("--verbose", action="store_true")
    mutate.set_defaults(func=command_mutate)


def command_mutate(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry, write_mutation_report
    initialize_seed_registry(overwrite=False)
    report = write_mutation_report()
    validation = validate_registry()
    print("Mutation report complete")
    print("Report: research/mutation_report.json")
    print("Registry: research/registry/mutation_proposals.json")
    print(f"Proposals: {report['proposal_count']}")
    print(f"Reduction-interface repairs: {report.get('interface_repair_proposal_count', 0)}")
    print(f"Proposal-only (not proof-gate eligible): {report.get('proposal_only_count', 0)}")
    print(
        "Proof-gate preflights: "
        f"{report.get('accepted_preflight_count', 0)} accepted, "
        f"{report.get('rejected_preflight_count', 0)} rejected, "
        f"{report.get('not_generated_preflight_count', 0)} proposal-only"
    )
    print(f"Status: {report['status']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for proposal in report["proposals"]:
            print(f"- {proposal['id']} | {proposal['mutation_type']} | {proposal['rationale']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_quarantine_invalid(subparsers) -> None:
    quarantine_invalid = subparsers.add_parser(
        "quarantine-invalid",
        help="Move mutation candidates with failed exact access contracts out of the accepted registry.",
    )
    quarantine_invalid.add_argument("--verbose", action="store_true")
    quarantine_invalid.set_defaults(func=command_quarantine_invalid)


def command_quarantine_invalid(args: argparse.Namespace) -> int:
    from qsearch import (
        initialize_seed_registry,
        quarantine_exact_access_invalid_mutations,
        validate_registry,
        write_reduction_contract_audit,
        write_reduction_ledger,
    )
    initialize_seed_registry(overwrite=False)
    report = quarantine_exact_access_invalid_mutations()
    write_reduction_ledger()
    write_reduction_contract_audit()
    validation = validate_registry()
    print("Exact-interface quarantine complete")
    print("Report: research/quarantine_report.json")
    print(f"Quarantined candidates: {report['quarantined_candidate_count']}")
    print(f"Removed experiments: {report['removed_experiment_count']}")
    print(f"Status: {report['status']}")
    print(f"Registry valid: {validation['valid']}")
    if args.verbose:
        for candidate_id in report["quarantined_candidate_ids"]:
            print(f"- {candidate_id}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_blockers(subparsers) -> None:
    blockers = subparsers.add_parser("blockers", help="Cluster dequantization, proof-debt, and negative-result blockers.")
    blockers.add_argument("--verbose", action="store_true")
    blockers.set_defaults(func=command_blockers)


def command_blockers(args: argparse.Namespace) -> int:
    from qsearch import write_blocker_taxonomy
    report = write_blocker_taxonomy()
    print("Blocker taxonomy complete")
    print("Artifact: research/blocker_taxonomy.json")
    print(f"Evidence rows: {report['evidence_count']}")
    print(f"Blocker classes: {report['blocker_class_count']}")
    print(f"Top blocker: {report['top_blocker_class']}")
    print(f"Top actionable blocker: {report['top_actionable_blocker_class']}")
    print(f"Status: {report['status']}")
    if args.verbose:
        for item in report["classes"]:
            print(
                f"- {item['blocker_class']} score={item['priority_score']} "
                f"evidence={item['evidence_count']} action={item['required_action']}"
            )
    return 0


def add_frontiers(subparsers) -> None:
    frontiers = subparsers.add_parser("frontiers", help="Rank research frontiers from current blockers and artifacts.")
    frontiers.add_argument("--verbose", action="store_true")
    frontiers.set_defaults(func=command_frontiers)


def command_frontiers(args: argparse.Namespace) -> int:
    from qsearch import write_frontier_map
    report = write_frontier_map()
    print("Research frontier map complete")
    print("Artifact: research/frontier_map.json")
    print(f"Frontiers: {report['frontier_count']}")
    print(f"Top frontier: {report['top_frontier']}")
    print(f"Status: {report['status']}")
    if args.verbose:
        for frontier in report["frontiers"]:
            print(
                f"- {frontier['frontier_id']} score={frontier['priority_score']} "
                f"status={frontier['status']} next={frontier['next_experiment']}"
            )
    return 0


def add_query_models(subparsers) -> None:
    query_models = subparsers.add_parser("query-models", help="Build candidate-level query-model and lower-bound obligation records.")
    query_models.add_argument("--verbose", action="store_true")
    query_models.set_defaults(func=command_query_models)


def command_query_models(args: argparse.Namespace) -> int:
    from qsearch import write_query_model_ledger
    report = write_query_model_ledger()
    print("Query-model ledger complete")
    print("Artifact: research/query_model_ledger.json")
    print(f"Candidates: {report['candidate_count']}")
    print(f"Blocking records: {report['blocking_record_count']}")
    print(f"Status: {report['status']}")
    if args.verbose:
        for record in report["records"]:
            print(
                f"- {record['candidate_id']} | {record['candidate_kind']} | {record['status']} | "
                f"attacks={len(record['attacks_that_must_be_excluded'])} obligations={len(record['lower_bound_obligations'])}"
            )
    return 0


def add_ingest_papers(subparsers) -> None:
    ingest_papers = subparsers.add_parser("ingest-papers", help="Extract mechanism records from local .tex/.txt/.md/.pdf papers.")
    ingest_papers.add_argument("paths", nargs="*", type=Path)
    ingest_papers.add_argument("--arxiv-id", action="append", default=[])
    ingest_papers.add_argument("--verbose", action="store_true")
    ingest_papers.set_defaults(func=command_ingest_papers)


def command_ingest_papers(args: argparse.Namespace) -> int:
    from qsearch import write_paper_ingestion, write_paper_ingestion_with_arxiv
    records = (
        write_paper_ingestion_with_arxiv(args.paths, args.arxiv_id)
        if args.arxiv_id
        else write_paper_ingestion(args.paths)
    )
    print("Paper ingestion complete")
    print("Artifact: research/paper_ingestion.json")
    print("No-go index: research/literature_no_go_index.json")
    print(f"Records: {len(records)}")
    if args.verbose:
        for record in records:
            print(f"- {record['id']} | {record['mechanism']} | {record['problem_family']}")
    return 0


def add_planted_qary_cube_basis_coordinate_bridge(subparsers) -> None:
    planted_qary_cube_basis_coordinate_bridge = subparsers.add_parser(
        "planted-qary-cube-basis-coordinate-bridge",
        help="Audit planted q-ary centered-RREF basis coordinate bounds, q-independent cube shifts, and deterministic prime/residue selection.",
    )
    planted_qary_cube_basis_coordinate_bridge.add_argument("--no-write", action="store_true")
    planted_qary_cube_basis_coordinate_bridge.set_defaults(func=command_planted_qary_cube_basis_coordinate_bridge)


def command_planted_qary_cube_basis_coordinate_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_cube_basis_coordinate_bridge import (
        build_planted_qary_cube_basis_coordinate_bridge_report,
        write_planted_qary_cube_basis_coordinate_bridge_report,
    )

    payload = (
        build_planted_qary_cube_basis_coordinate_bridge_report()
        if args.no_write
        else write_planted_qary_cube_basis_coordinate_bridge_report()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_lattice_qft_cutoff_phase_fidelity_bridge(subparsers) -> None:
    lattice_qft_cutoff_phase_fidelity_bridge = subparsers.add_parser(
        "lattice-qft-cutoff-phase-fidelity-bridge",
        help="Audit exact banded dyadic QFT cutoff kernels, universal label uniformity, and joint-channel quadrature visibility bounds.",
    )
    lattice_qft_cutoff_phase_fidelity_bridge.add_argument("--no-write", action="store_true")
    lattice_qft_cutoff_phase_fidelity_bridge.set_defaults(func=command_lattice_qft_cutoff_phase_fidelity_bridge)


def command_lattice_qft_cutoff_phase_fidelity_bridge(args: argparse.Namespace) -> int:
    from theorems.lattice_qft_cutoff_phase_fidelity_bridge import (
        build_lattice_qft_cutoff_phase_fidelity_bridge_report,
        write_lattice_qft_cutoff_phase_fidelity_bridge_report,
    )

    payload = (
        build_lattice_qft_cutoff_phase_fidelity_bridge_report()
        if args.no_write
        else write_lattice_qft_cutoff_phase_fidelity_bridge_report()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_cdkm_adder_sparsity_bridge(subparsers) -> None:
    planted_qary_cdkm_adder_sparsity_bridge = subparsers.add_parser(
        "planted-qary-cdkm-adder-sparsity-bridge",
        help="Audit planted q-ary centered-RREF CDKM adder sparsity, modulus-independent free-column cell widths, and gate compression.",
    )
    planted_qary_cdkm_adder_sparsity_bridge.add_argument("--no-write", action="store_true")
    planted_qary_cdkm_adder_sparsity_bridge.set_defaults(func=command_planted_qary_cdkm_adder_sparsity_bridge)


def command_planted_qary_cdkm_adder_sparsity_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_cdkm_adder_sparsity_bridge import (
        build_planted_qary_cdkm_adder_sparsity_bridge_report,
        write_planted_qary_cdkm_adder_sparsity_bridge_report,
    )

    payload = (
        build_planted_qary_cdkm_adder_sparsity_bridge_report()
        if args.no_write
        else write_planted_qary_cdkm_adder_sparsity_bridge_report()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_offset_pair_mass_frontier_audit(subparsers) -> None:
    planted_qary_offset_pair_mass_frontier_audit = subparsers.add_parser(
        "planted-qary-offset-pair-mass-frontier-audit",
        help="Audit planted q-ary offset-average pair-mass product bounds and q-independent dyadic (M_box, W) schedules for the 1/ell budget.",
    )
    planted_qary_offset_pair_mass_frontier_audit.add_argument("--no-write", action="store_true")
    planted_qary_offset_pair_mass_frontier_audit.set_defaults(func=command_planted_qary_offset_pair_mass_frontier_audit)


def command_planted_qary_offset_pair_mass_frontier_audit(args: argparse.Namespace) -> int:
    from theorems.planted_qary_offset_pair_mass_frontier_audit import (
        build_planted_qary_offset_pair_mass_frontier_audit_report,
        write_planted_qary_offset_pair_mass_frontier_audit_report,
    )

    payload = (
        build_planted_qary_offset_pair_mass_frontier_audit_report()
        if args.no_write
        else write_planted_qary_offset_pair_mass_frontier_audit_report()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_classical_attack_threshold_bridge(subparsers) -> None:
    planted_qary_classical_attack_threshold_bridge = subparsers.add_parser(
        "planted-qary-classical-attack-threshold-bridge",
        help="Replay public classical attacks, exact LLL reducedness, polynomial-space RREF and determinant-gap counterexamples.",
    )
    planted_qary_classical_attack_threshold_bridge.add_argument("--no-write", action="store_true")
    planted_qary_classical_attack_threshold_bridge.set_defaults(func=command_planted_qary_classical_attack_threshold_bridge)


def command_planted_qary_classical_attack_threshold_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_classical_attack_threshold_bridge import (
        build_planted_qary_classical_attack_threshold_bridge_report,
        write_planted_qary_classical_attack_threshold_bridge_report,
    )

    payload = (
        build_planted_qary_classical_attack_threshold_bridge_report()
        if args.no_write
        else write_planted_qary_classical_attack_threshold_bridge_report()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_multiprobe_gl_rank_saturation_bridge(subparsers) -> None:
    planted_qary_multiprobe_gl_rank_saturation_bridge = subparsers.add_parser(
        "planted-qary-multiprobe-gl-rank-saturation-bridge",
        help="Audit planted q-ary multiprobe GL_d(F_q) rank-saturation laws, first-moment indistinguishability, and q-Gaussian rank stratification.",
    )
    planted_qary_multiprobe_gl_rank_saturation_bridge.add_argument("--no-write", action="store_true")
    planted_qary_multiprobe_gl_rank_saturation_bridge.set_defaults(func=command_planted_qary_multiprobe_gl_rank_saturation_bridge)


def command_planted_qary_multiprobe_gl_rank_saturation_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_multiprobe_gl_rank_saturation_bridge import (
        build_planted_qary_multiprobe_gl_rank_saturation_bridge,
        write_planted_qary_multiprobe_gl_rank_saturation_bridge,
    )

    payload = (
        build_planted_qary_multiprobe_gl_rank_saturation_bridge()
        if args.no_write
        else write_planted_qary_multiprobe_gl_rank_saturation_bridge()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_coset_shift_fourier_bias_bridge(subparsers) -> None:
    planted_qary_coset_shift_fourier_bias_bridge = subparsers.add_parser(
        "planted-qary-coset-shift-fourier-bias-bridge",
        help="Audit planted q-ary coset-shift QFT phase erasure, off-dual shift invariance, and first-moment equalization on B + a.",
    )
    planted_qary_coset_shift_fourier_bias_bridge.add_argument("--no-write", action="store_true")
    planted_qary_coset_shift_fourier_bias_bridge.set_defaults(func=command_planted_qary_coset_shift_fourier_bias_bridge)


def command_planted_qary_coset_shift_fourier_bias_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_coset_shift_fourier_bias_bridge import (
        build_planted_qary_coset_shift_fourier_bias_bridge,
        write_planted_qary_coset_shift_fourier_bias_bridge,
    )

    payload = (
        build_planted_qary_coset_shift_fourier_bias_bridge()
        if args.no_write
        else write_planted_qary_coset_shift_fourier_bias_bridge()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_second_moment_probe_variance_bridge(subparsers) -> None:
    planted_qary_second_moment_probe_variance_bridge = subparsers.add_parser(
        "planted-qary-second-moment-probe-variance-bridge",
        help="Audit planted q-ary second-moment probe variance law, projective-ray covariance localization, and dual-spike concentration.",
    )
    planted_qary_second_moment_probe_variance_bridge.add_argument("--no-write", action="store_true")
    planted_qary_second_moment_probe_variance_bridge.set_defaults(func=command_planted_qary_second_moment_probe_variance_bridge)


def command_planted_qary_second_moment_probe_variance_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_second_moment_probe_variance_bridge import (
        build_planted_qary_second_moment_probe_variance_bridge,
        write_planted_qary_second_moment_probe_variance_bridge,
    )

    payload = (
        build_planted_qary_second_moment_probe_variance_bridge()
        if args.no_write
        else write_planted_qary_second_moment_probe_variance_bridge()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_noisy_parity_check_likelihood_bridge(subparsers) -> None:
    planted_qary_noisy_parity_check_likelihood_bridge = subparsers.add_parser(
        "planted-qary-noisy-parity-check-likelihood-bridge",
        help="Audit planted q-ary noisy parity-check weight-power Fourier damping, off-dual noise invariance, and dual minimum-distance scaling.",
    )
    planted_qary_noisy_parity_check_likelihood_bridge.add_argument("--no-write", action="store_true")
    planted_qary_noisy_parity_check_likelihood_bridge.set_defaults(func=command_planted_qary_noisy_parity_check_likelihood_bridge)


def command_planted_qary_noisy_parity_check_likelihood_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_noisy_parity_check_likelihood_bridge import (
        build_planted_qary_noisy_parity_check_likelihood_bridge,
        write_planted_qary_noisy_parity_check_likelihood_bridge,
    )

    payload = (
        build_planted_qary_noisy_parity_check_likelihood_bridge()
        if args.no_write
        else write_planted_qary_noisy_parity_check_likelihood_bridge()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_dual_intersection_cascade_bridge(subparsers) -> None:
    planted_qary_dual_intersection_cascade_bridge = subparsers.add_parser(
        "planted-qary-dual-intersection-cascade-bridge",
        help="Audit planted q-ary dual-intersection cascade candidate subspace size law, spurious survivor decay, and oversampling recovery probability.",
    )
    planted_qary_dual_intersection_cascade_bridge.add_argument("--no-write", action="store_true")
    planted_qary_dual_intersection_cascade_bridge.set_defaults(func=command_planted_qary_dual_intersection_cascade_bridge)


def command_planted_qary_dual_intersection_cascade_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_dual_intersection_cascade_bridge import (
        build_planted_qary_dual_intersection_cascade_bridge,
        write_planted_qary_dual_intersection_cascade_bridge,
    )

    payload = (
        build_planted_qary_dual_intersection_cascade_bridge()
        if args.no_write
        else write_planted_qary_dual_intersection_cascade_bridge()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_noisy_dual_intersection_false_negative_bridge(subparsers) -> None:
    planted_qary_noisy_dual_intersection_false_negative_bridge = subparsers.add_parser(
        "planted-qary-noisy-dual-intersection-false-negative-bridge",
        help="Audit noisy QFT dual-intersection weight-stratified true-codeword survival, spurious noise-invariance, and primal distance scaling.",
    )
    planted_qary_noisy_dual_intersection_false_negative_bridge.add_argument("--no-write", action="store_true")
    planted_qary_noisy_dual_intersection_false_negative_bridge.set_defaults(func=command_planted_qary_noisy_dual_intersection_false_negative_bridge)


def command_planted_qary_noisy_dual_intersection_false_negative_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_noisy_dual_intersection_false_negative_bridge import (
        build_planted_qary_noisy_dual_intersection_false_negative_bridge,
        write_planted_qary_noisy_dual_intersection_false_negative_bridge,
    )

    payload = (
        build_planted_qary_noisy_dual_intersection_false_negative_bridge()
        if args.no_write
        else write_planted_qary_noisy_dual_intersection_false_negative_bridge()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_multiproduct_k_copy_dual_tensor_bridge(subparsers) -> None:
    planted_qary_multiproduct_k_copy_dual_tensor_bridge = subparsers.add_parser(
        "planted-qary-multiproduct-k-copy-dual-tensor-bridge",
        help="Audit planted q-ary K-copy primal-difference shift cancellation, constant-sum dual fiber spectral decomposition, and K-invariant coset purity.",
    )
    planted_qary_multiproduct_k_copy_dual_tensor_bridge.add_argument("--no-write", action="store_true")
    planted_qary_multiproduct_k_copy_dual_tensor_bridge.set_defaults(func=command_planted_qary_multiproduct_k_copy_dual_tensor_bridge)


def command_planted_qary_multiproduct_k_copy_dual_tensor_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_multiproduct_k_copy_dual_tensor_bridge import (
        build_planted_qary_multiproduct_k_copy_dual_tensor_bridge,
        write_planted_qary_multiproduct_k_copy_dual_tensor_bridge,
    )

    payload = (
        build_planted_qary_multiproduct_k_copy_dual_tensor_bridge()
        if args.no_write
        else write_planted_qary_multiproduct_k_copy_dual_tensor_bridge()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_planted_qary_punctured_coordinate_projection_bridge(subparsers) -> None:
    planted_qary_punctured_coordinate_projection_bridge = subparsers.add_parser(
        "planted-qary-punctured-coordinate-projection-bridge",
        help="Audit planted q-ary coordinate puncturing bipartite Schmidt spectrum, puncturing-shortening QFT duality, and d_min rank-locking.",
    )
    planted_qary_punctured_coordinate_projection_bridge.add_argument("--no-write", action="store_true")
    planted_qary_punctured_coordinate_projection_bridge.set_defaults(func=command_planted_qary_punctured_coordinate_projection_bridge)


def command_planted_qary_punctured_coordinate_projection_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_punctured_coordinate_projection_bridge import (
        build_planted_qary_punctured_coordinate_projection_bridge,
        write_planted_qary_punctured_coordinate_projection_bridge,
    )

    payload = (
        build_planted_qary_punctured_coordinate_projection_bridge()
        if args.no_write
        else write_planted_qary_punctured_coordinate_projection_bridge()
    )
    print(json.dumps(payload, indent=2))
    return 0


def add_ternary_cubic_syndrome_twirl_reflection_collapse(subparsers) -> None:
    ternary_cubic_syndrome_twirl_reflection_collapse = subparsers.add_parser(
        "ternary-cubic-syndrome-twirl-reflection-collapse",
        help="Run the ternary cubic/mixed syndrome correction block-convolution and twirl-pinching audit.",
    )
    ternary_cubic_syndrome_twirl_reflection_collapse.add_argument("--no-write", action="store_true")
    ternary_cubic_syndrome_twirl_reflection_collapse.set_defaults(func=command_ternary_cubic_syndrome_twirl_reflection_collapse)


def command_ternary_cubic_syndrome_twirl_reflection_collapse(args: argparse.Namespace) -> int:
    from theorems.ternary_cubic_syndrome_twirl_reflection_collapse import (
        build_ternary_cubic_syndrome_twirl_reflection_collapse_report,
        write_ternary_cubic_syndrome_twirl_reflection_collapse_report,
    )

    payload = (
        build_ternary_cubic_syndrome_twirl_reflection_collapse_report()
        if getattr(args, "no_write", False)
        else write_ternary_cubic_syndrome_twirl_reflection_collapse_report()
    )
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2))
    else:
        print(json.dumps(payload["summary"], indent=2))
    return 0


def add_prime_character_capacity_source(subparsers) -> None:
    prime_character_capacity_source = subparsers.add_parser(
        "prime-character-capacity-source",
        help="Run the prime character capacity source ambiguity accounting and native Fourier filter audit.",
    )
    prime_character_capacity_source.add_argument("--no-write", action="store_true")
    prime_character_capacity_source.add_argument("--json", action="store_true")
    prime_character_capacity_source.set_defaults(func=command_prime_character_capacity_source)


def command_prime_character_capacity_source(args: argparse.Namespace) -> int:
    from theorems.prime_character_capacity_source import run_controls, REPORT
    report = run_controls()
    if not getattr(args, "no_write", False):
        REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if getattr(args, "json", False):
        print(json.dumps(report, indent=2))
    else:
        print(json.dumps({"controls": len(report["bounded_physical_controls"]),
                          "large_profiles": len(report["analytic_large_profiles"])}, indent=2))
    return 0


def add_prime_character_finite_readout(subparsers) -> None:
    prime_character_finite_readout = subparsers.add_parser(
        "prime-character-finite-readout",
        help="Run the prime character finite readout radial near-isometry means and tails audit.",
    )
    prime_character_finite_readout.add_argument("--no-write", action="store_true")
    prime_character_finite_readout.add_argument("--json", action="store_true")
    prime_character_finite_readout.set_defaults(func=command_prime_character_finite_readout)


def command_prime_character_finite_readout(args: argparse.Namespace) -> int:
    from theorems.prime_character_finite_readout import run_controls, REPORT
    report = run_controls()
    if not getattr(args, "no_write", False):
        REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if getattr(args, "json", False):
        print(json.dumps(report, indent=2))
    else:
        print(json.dumps({"profiles": len(report["fixed_input_profiles"]),
                          "unlicensed_degree_controls": len(report["unlicensed_degree_controls"])}, indent=2))
    return 0


def add_validate(subparsers) -> None:
    validate = subparsers.add_parser("validate", help="Validate candidates and experiments against proof obligations.")
    validate.set_defaults(func=command_validate)


def command_validate(args: argparse.Namespace) -> int:
    from qsearch import validate_registry
    validation = validate_registry()
    print(json.dumps(validation, indent=2, sort_keys=True))
    return 0 if validation["valid"] else 1


def add_list(subparsers) -> None:
    list_cmd = subparsers.add_parser("list", help="List registry records.")
    list_cmd.add_argument(
        "--kind",
        choices=[
            "all",
            "candidates",
            "experiments",
            "results",
            "dequantization",
            "proofs",
            "reductions",
            "reduction-contracts",
            "scaling",
            "conjectures",
            "mutations",
            "negative",
            "rejected",
        ],
        default="all",
    )
    list_cmd.add_argument("--limit", type=int, default=20)
    list_cmd.add_argument("--verbose", action="store_true")
    list_cmd.set_defaults(func=command_list)


def command_list(args: argparse.Namespace) -> int:
    from qsearch import (
        CONTRACT_AUDIT_PATH,
        initialize_seed_registry,
        load_candidates,
        load_conjectures,
        load_dequantization_checks,
        load_experiment_results,
        load_experiments,
        load_mutation_proposals,
        load_negative_results,
        load_proof_status,
        load_reduction_ledger,
        load_rejected_candidates,
        load_scaling_runs,
    )
    initialize_seed_registry(overwrite=False)
    if args.kind in {"all", "candidates"}:
        print("Candidates")
        print("==========")
        for candidate in load_candidates():
            print(f"{candidate['id']} | {candidate['status']} | {candidate['title']}")
            if args.verbose:
                print(f"  mechanism: {candidate['quantum_mechanism']}")
                print(f"  literature: {', '.join(candidate['literature_ids'])}")
    if args.kind in {"all", "experiments"}:
        print("\nExperiments")
        print("===========")
        for experiment in load_experiments():
            print(f"{experiment['id']} | {experiment['candidate_id']} | {experiment['status']} | {experiment['title']}")
            if args.verbose:
                print(f"  falsifiers: {'; '.join(experiment['falsifiers'])}")
    if args.kind in {"all", "results"}:
        print("\nExperiment Results")
        print("==================")
        for result in load_experiment_results()[: args.limit]:
            print(f"{result['id']} | {result['experiment_id']} | {result['status']} | {result['summary']}")
            if args.verbose:
                print(f"  metrics: {json.dumps(result.get('metrics', {}), sort_keys=True)}")
                print(f"  falsifiers: {'; '.join(result.get('falsifiers_triggered', []))}")
    if args.kind in {"all", "dequantization"}:
        print("\nDequantization Checks")
        print("=====================")
        for finding in load_dequantization_checks()[: args.limit]:
            print(f"{finding['id']} | {finding['severity']} | {finding['target_id']} | {finding['claim_under_test']}")
            if args.verbose:
                print(f"  evidence: {finding['evidence']}")
                print(f"  action: {finding['required_action']}")
    if args.kind in {"all", "proofs"}:
        print("\nProof Status")
        print("============")
        for record in load_proof_status()[: args.limit]:
            print(f"{record['candidate_id']} | {record['obligation_id']} | {record['status']}")
            if args.verbose:
                print(f"  evidence: {record['evidence']}")
                print(f"  next: {record['next_action']}")
    if args.kind in {"all", "reductions"}:
        print("\nReduction Routes")
        print("================")
        ledger = load_reduction_ledger()
        for route in ledger.get("routes", [])[: args.limit]:
            print(f"{route['id']} | {route['candidate_id']} | {route['status']}")
            if args.verbose:
                print(f"  source: {route['natural_source_problem']}")
                print(f"  target: {route['candidate_target']}")
                print(f"  blocking edges: {', '.join(route['blocking_edge_ids'])}")
    if args.kind in {"all", "reduction-contracts"}:
        print("\nReduction Contract Interfaces")
        print("=============================")
        contract_audit = json.loads(CONTRACT_AUDIT_PATH.read_text()) if CONTRACT_AUDIT_PATH.exists() else {}
        for audit in contract_audit.get("audits", [])[: args.limit]:
            print(f"{audit['route_id']} | {audit['candidate_id']} | {audit['status']}")
            if args.verbose:
                failed = [check for check in audit.get("checks", []) if not check.get("passed")]
                print(f"  theorem: {audit.get('theorem_contract_id', '')}")
                print(f"  failed axes: {', '.join(check['axis'] for check in failed)}")
    if args.kind in {"all", "scaling"}:
        print("\nScaling Runs")
        print("============")
        for run in load_scaling_runs()[: args.limit]:
            print(f"{run['id']} | {run['status']} | {run['summary']}")
            if args.verbose:
                print(f"  metrics: {json.dumps(run.get('headline_metrics', {}), sort_keys=True)}")
    if args.kind in {"all", "conjectures"}:
        print("\nConjectures")
        print("===========")
        for conjecture in load_conjectures()[: args.limit]:
            print(f"{conjecture['id']} | {conjecture['status']} | {conjecture['statement']}")
            if args.verbose:
                print(f"  reductions: {'; '.join(conjecture.get('reduction_links', []))}")
                print(f"  blockers: {len(conjecture.get('blocking_evidence', []))}")
    if args.kind in {"all", "mutations"}:
        print("\nMutation Proposals")
        print("==================")
        for proposal in load_mutation_proposals()[: args.limit]:
            print(f"{proposal['id']} | {proposal['mutation_type']} | {proposal['status']}")
            if args.verbose:
                print(f"  rationale: {proposal['rationale']}")
                print(f"  required: {'; '.join(proposal.get('required_modules', []))}")
    if args.kind in {"all", "negative"}:
        print("\nNegative Results")
        print("================")
        for item in load_negative_results()[: args.limit]:
            print(f"{item['id']} | {item['claim']}")
            if args.verbose:
                print(f"  invalid: {item['reason_invalid']}")
                print(f"  lesson: {item['lesson']}")
    if args.kind in {"all", "rejected"}:
        print("\nRejected Candidates")
        print("===================")
        for item in load_rejected_candidates()[: args.limit]:
            print(f"{item['id']} | {item['title']} | issues={len(item.get('issues', []))}")
            if args.verbose:
                for issue in item.get("issues", []):
                    print(f"  {issue['obligation_id']}:{issue['field']}: {issue['message']}")
    return 0


def add_ternary_pair_lattice(subparsers) -> None:
    ternary_pair_lattice = subparsers.add_parser(
        "ternary-pair-lattice",
        help="Run exact A2 ternary congruence geometry and ordinary pair-finder falsifiers.",
    )
    ternary_pair_lattice.add_argument("--no-registry", action="store_true")
    ternary_pair_lattice.set_defaults(func=command_ternary_pair_lattice)


def command_ternary_pair_lattice(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.ternary_pair_lattice import REPORT, build_report
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    validation = validate_registry()
    print("ternary_pair_lattice complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_ternary_pair_collimation(subparsers) -> None:
    ternary_pair_collimation = subparsers.add_parser(
        "ternary-pair-collimation",
        help="Run exact native least-trit pair receiver and arithmetic target audit.",
    )
    ternary_pair_collimation.add_argument("--no-registry", action="store_true")
    ternary_pair_collimation.set_defaults(func=command_ternary_pair_collimation)


def command_ternary_pair_collimation(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.ternary_pair_collimation import REPORT, build_report
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    validation = validate_registry()
    print("ternary_pair_collimation complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_ternary_pair_cell_coverage(subparsers) -> None:
    ternary_pair_cell_coverage = subparsers.add_parser(
        "ternary-pair-cell-coverage",
        help="Run exact native-word recovery predicates for public Babai repair lists.",
    )
    ternary_pair_cell_coverage.add_argument("--no-registry", action="store_true")
    ternary_pair_cell_coverage.set_defaults(func=command_ternary_pair_cell_coverage)


def command_ternary_pair_cell_coverage(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.ternary_pair_cell_coverage import REPORT, build_report
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    validation = validate_registry()
    print("ternary_pair_cell_coverage complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_ternary_curvature_frontier(subparsers) -> None:
    ternary_curvature_frontier = subparsers.add_parser(
        "ternary-curvature-frontier",
        help="Run sharp scalar curvature geometry and exact joint full-root source replay.",
    )
    ternary_curvature_frontier.add_argument("--no-registry", action="store_true")
    ternary_curvature_frontier.set_defaults(func=command_ternary_curvature_frontier)


def command_ternary_curvature_frontier(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.ternary_curvature_frontier import REPORT, write_ternary_curvature_frontier_report
    write_ternary_curvature_frontier_report(write_registry=not args.no_registry)
    validation = validate_registry()
    print("ternary_curvature_frontier complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_ternary_cyclic_extractor(subparsers) -> None:
    ternary_cyclic_extractor = subparsers.add_parser(
        "ternary-cyclic-extractor",
        help="Run exact native curvature cycle extractor and partition audit.",
    )
    ternary_cyclic_extractor.add_argument("--no-registry", action="store_true")
    ternary_cyclic_extractor.set_defaults(func=command_ternary_cyclic_extractor)


def command_ternary_cyclic_extractor(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.ternary_cyclic_extractor import REPORT, build_report
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    validation = validate_registry()
    print("ternary_cyclic_extractor complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_ternary_posterior_dual(subparsers) -> None:
    ternary_posterior_dual = subparsers.add_parser(
        "ternary-posterior-dual",
        help="Run exact joint paired posterior and final-effect support frontier audit.",
    )
    ternary_posterior_dual.add_argument("--no-registry", action="store_true")
    ternary_posterior_dual.set_defaults(func=command_ternary_posterior_dual)


def command_ternary_posterior_dual(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.ternary_posterior_dual import REPORT, build_report
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    validation = validate_registry()
    print("ternary_posterior_dual complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_ternary_least_trit_bootstrap(subparsers) -> None:
    ternary_least_trit_bootstrap = subparsers.add_parser(
        "ternary-least-trit-bootstrap",
        help="Run native weak least-trit bootstrap and full-label copy gate audit.",
    )
    ternary_least_trit_bootstrap.add_argument("--no-registry", action="store_true")
    ternary_least_trit_bootstrap.set_defaults(func=command_ternary_least_trit_bootstrap)


def command_ternary_least_trit_bootstrap(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.ternary_least_trit_bootstrap import REPORT, build_report
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    validation = validate_registry()
    print("ternary_least_trit_bootstrap complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_ternary_covariant_noise(subparsers) -> None:
    ternary_covariant_noise = subparsers.add_parser(
        "ternary-covariant-noise",
        help="Run native covariant receiver and exact classical signal ledger audit.",
    )
    ternary_covariant_noise.add_argument("--no-registry", action="store_true")
    ternary_covariant_noise.set_defaults(func=command_ternary_covariant_noise)


def command_ternary_covariant_noise(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.ternary_covariant_noise import REPORT, build_report
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    validation = validate_registry()
    print("ternary_covariant_noise complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_parity_block_usd_prange(subparsers) -> None:
    parity_block_usd_prange = subparsers.add_parser(
        "parity-block-usd-prange",
        help="Run constructive parity block USD and matched classical block-Prange sampler audit.",
    )
    parity_block_usd_prange.add_argument("--no-registry", action="store_true")
    parity_block_usd_prange.set_defaults(func=command_parity_block_usd_prange)


def command_parity_block_usd_prange(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.parity_block_usd_prange import REPORT, write_report
    write_report(write_registry=not args.no_registry)
    validation = validate_registry()
    print("parity_block_usd_prange complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_linear_erasure_prange_duality(subparsers) -> None:
    linear_erasure_prange_duality = subparsers.add_parser(
        "linear-erasure-prange-duality",
        help="Run positive affine-subspace instrument duality and matched affine Gibbs sampler audit.",
    )
    linear_erasure_prange_duality.add_argument("--no-registry", action="store_true")
    linear_erasure_prange_duality.set_defaults(func=command_linear_erasure_prange_duality)


def command_linear_erasure_prange_duality(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.linear_erasure_prange_duality import REPORT, write_report
    write_report(write_registry=not args.no_registry)
    validation = validate_registry()
    print("linear_erasure_prange_duality complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_parity_block_med_lpn_barrier(subparsers) -> None:
    parity_block_med_lpn_barrier = subparsers.add_parser(
        "parity-block-med-lpn-barrier",
        help="Run parity block minimum-error discrimination, Helstrom optimality, and LPN reduction audit.",
    )
    parity_block_med_lpn_barrier.add_argument("--no-registry", action="store_true")
    parity_block_med_lpn_barrier.set_defaults(func=command_parity_block_med_lpn_barrier)


def command_parity_block_med_lpn_barrier(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.parity_block_med_lpn_barrier import REPORT, write_report
    write_report(write_registry=not args.no_registry)
    validation = validate_registry()
    print("parity_block_med_lpn_barrier complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_nil3_state_hsp_descent_receiver(subparsers) -> None:
    nil3_state_hsp_descent_receiver = subparsers.add_parser(
        "nil3-state-hsp-descent-receiver",
        help="Audit the conditional native level3 phase lift; complete quotient recovery remains open.",
    )
    nil3_state_hsp_descent_receiver.add_argument("--no-registry", action="store_true")
    nil3_state_hsp_descent_receiver.set_defaults(func=command_nil3_state_hsp_descent_receiver)


def command_nil3_state_hsp_descent_receiver(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.nil3_state_hsp_descent_receiver import REPORT, write_report
    report = write_report(write_registry=not args.no_registry)
    validation = validate_registry()
    print(report["status"])
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_wreath_orientation_gram_norm(subparsers) -> None:
    wreath_orientation_gram_norm = subparsers.add_parser(
        "wreath-orientation-gram-norm",
        help="Run wreath orientation projector Gram norm, complementary pairing duality, and sub-POVM audit.",
    )
    wreath_orientation_gram_norm.add_argument("--no-registry", action="store_true")
    wreath_orientation_gram_norm.set_defaults(func=command_wreath_orientation_gram_norm)


def command_wreath_orientation_gram_norm(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.self_dual_wreath_orientation_gram_norm import REPORT_PATH, write_report
    write_report(write_registry=not args.no_registry)
    validation = validate_registry()
    print("wreath_orientation_gram_norm complete")
    print(f"Artifact: {REPORT_PATH}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_wreath_coset_permutation_holevo_collapse(subparsers) -> None:
    wreath_coset_permutation_holevo_collapse = subparsers.add_parser(
        "wreath-coset-permutation-holevo-collapse",
        help="Check a valid wreath coset source, normalized information, and matched classical permutation recovery.",
    )
    wreath_coset_permutation_holevo_collapse.add_argument("--no-registry", action="store_true")
    wreath_coset_permutation_holevo_collapse.set_defaults(func=command_wreath_coset_permutation_holevo_collapse)


def command_wreath_coset_permutation_holevo_collapse(args: argparse.Namespace) -> int:
    from qsearch import validate_registry
    from theorems.wreath_coset_permutation_holevo_collapse import REPORT, write_report
    write_report(write_registry=not getattr(args, "no_registry", False))
    validation = validate_registry()
    print("Wreath source corrected; repaired family recovered classically, not general code equivalence.")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_character_shift_decoding_lower_bound_barrier(subparsers) -> None:
    character_shift_decoding_lower_bound_barrier = subparsers.add_parser(
        "character-shift-decoding-lower-bound-barrier",
        help="Run uniform character shift decoding lower bound, Weil agreement identity, and cyclotomic degree obstruction audit.",
    )
    character_shift_decoding_lower_bound_barrier.add_argument("--no-registry", action="store_true")
    character_shift_decoding_lower_bound_barrier.set_defaults(func=command_character_shift_decoding_lower_bound_barrier)


def command_character_shift_decoding_lower_bound_barrier(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    from theorems.character_shift_decoding_lower_bound_barrier import REPORT, write_report
    write_report(write_registry=not getattr(args, "no_registry", False))
    validation = validate_registry()
    print("character_shift_decoding_lower_bound_barrier complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_dihedral_coset_chirp_aliasing_spectral_flatness_barrier(subparsers) -> None:
    dihedral_coset_chirp_aliasing_spectral_flatness_barrier = subparsers.add_parser(
        "dihedral-coset-chirp-aliasing-spectral-flatness-barrier",
        help="Run dihedral coset quadratic chirp aliasing barrier, Gauss sum spectral flatness, and Bombieri-Weil anti-concentration audit.",
    )
    dihedral_coset_chirp_aliasing_spectral_flatness_barrier.add_argument("--no-registry", action="store_true")
    dihedral_coset_chirp_aliasing_spectral_flatness_barrier.set_defaults(func=command_dihedral_coset_chirp_aliasing_spectral_flatness_barrier)


def command_dihedral_coset_chirp_aliasing_spectral_flatness_barrier(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    import json
    from theorems.dihedral_coset_chirp_aliasing_spectral_flatness_barrier import REPORT, build_report, register_negative_result
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    if not getattr(args, "no_registry", False):
        register_negative_result()
    validation = validate_registry()
    print("dihedral_coset_chirp_aliasing_spectral_flatness_barrier complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_cfi_graph_coset_luks_subsumption_barrier(subparsers) -> None:
    cfi_graph_coset_luks_subsumption_barrier = subparsers.add_parser(
        "cfi-graph-coset-luks-subsumption-barrier",
        help="Check CFI graph structure and its fixed-valence classical baseline; retract unsupported quantum no-go claims.",
    )
    cfi_graph_coset_luks_subsumption_barrier.add_argument("--no-registry", action="store_true")
    cfi_graph_coset_luks_subsumption_barrier.set_defaults(func=command_cfi_graph_coset_luks_subsumption_barrier)


def command_cfi_graph_coset_luks_subsumption_barrier(args: argparse.Namespace) -> int:
    from qsearch import validate_registry
    from core.research_registry import _write_json
    from theorems.cfi_graph_coset_luks_subsumption_barrier import REPORT, build_report
    from theorems.nonabelian_barrier_scope_audit import quarantine_reviewed_negatives
    report = build_report()
    if not getattr(args, "no_registry", False):
        quarantine_reviewed_negatives()
    _write_json(REPORT, report)
    validation = validate_registry()
    print("CFI fixed-valence classical baseline checked; no general quantum lower bound claimed.")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_godsil_mckay_cospectral_tensor_invariance_barrier(subparsers) -> None:
    godsil_mckay_cospectral_tensor_invariance_barrier = subparsers.add_parser(
        "godsil-mckay-cospectral-tensor-invariance-barrier",
        help="Run Godsil-McKay switching cospectrality, CTQW amplitude invariance, and neighborhood topology barrier audit.",
    )
    godsil_mckay_cospectral_tensor_invariance_barrier.add_argument("--no-registry", action="store_true")
    godsil_mckay_cospectral_tensor_invariance_barrier.set_defaults(func=command_godsil_mckay_cospectral_tensor_invariance_barrier)


def command_godsil_mckay_cospectral_tensor_invariance_barrier(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    import json
    from theorems.godsil_mckay_cospectral_tensor_invariance_barrier import REPORT, build_report, register_negative_result
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    if not getattr(args, "no_registry", False):
        register_negative_result()
    validation = validate_registry()
    print("godsil_mckay_cospectral_tensor_invariance_barrier complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_rowspace_rref_gauge_elimination_fourier_extinction_barrier(subparsers) -> None:
    rowspace_rref_gauge_elimination_fourier_extinction_barrier = subparsers.add_parser(
        "rowspace-rref-gauge-elimination-fourier-extinction-barrier",
        help="Run rowspace RREF gauge elimination and self-dual code equivalence Fourier extinction barrier audit.",
    )
    rowspace_rref_gauge_elimination_fourier_extinction_barrier.add_argument("--no-registry", action="store_true")
    rowspace_rref_gauge_elimination_fourier_extinction_barrier.set_defaults(func=command_rowspace_rref_gauge_elimination_fourier_extinction_barrier)


def command_rowspace_rref_gauge_elimination_fourier_extinction_barrier(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    initialize_seed_registry(overwrite=False)
    import json
    from theorems.rowspace_rref_gauge_elimination_fourier_extinction_barrier import REPORT, build_report, register_negative_result
    report = build_report()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    if not getattr(args, "no_registry", False):
        register_negative_result()
    validation = validate_registry()
    print("rowspace_rref_gauge_elimination_fourier_extinction_barrier complete")
    print(f"Artifact: {REPORT}")
    print(f"Registry valid: {validation['valid']}")
    return 0 if validation["valid"] else 1


def add_planted_qary_source(subparsers) -> None:
    planted_qary_source = subparsers.add_parser(
        "planted-qary-source",
        help="Generate public q-ary kernel lattices with certified field/rank promises and classical attacks.",
    )
    planted_qary_source.add_argument("--no-write", action="store_true")
    planted_qary_source.set_defaults(func=command_planted_qary_source)


def command_planted_qary_source(args: argparse.Namespace) -> int:
    from theorems.planted_qary_usvp_source import REPORT, build_report, exact_json
    report = build_report()
    if not args.no_write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(exact_json(report), indent=2) + "\n")
    recovered = sum(c["matched_attack_calibration"]["tested_instance_classically_recovers_planted_direction"]
                    for c in report["source_controls"])
    print(report["status"])
    print(f"Public classical recovery: {recovered}/{len(report['source_controls'])} controls")
    print(f"Artifact: {REPORT}")
    print("Statistical uniqueness is not computational hardness. No quantum advantage admitted.")
    return 0


def add_lattice_localization_gap_frontier(subparsers) -> None:
    localization_frontier = subparsers.add_parser("lattice-localization-gap-frontier",
        help="Challenge public lower-gap cube/sine localization schedules with classical attacks.")
    localization_frontier.add_argument("--no-write", action="store_true")
    localization_frontier.set_defaults(func=command_lattice_localization_gap_frontier)


def command_lattice_localization_gap_frontier(args: argparse.Namespace) -> int:
    from theorems.lattice_localization_gap_frontier import REPORT, build_report, exact_json
    report = build_report()
    if not args.no_write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(exact_json(report), indent=2) + "\n")
    print(report["status"])
    print(f"Public classical recovery: {report['classically_recovered_controls']}/{report['controls_tested']} controls")
    print(f"Artifact: {REPORT}")
    print("Conditional source schedule, not certified hardness or an efficient receiver.")
    return 0


def add_lattice_sine_window_source(subparsers) -> None:
    sine_source=subparsers.add_parser("lattice-sine-window-source",
        help="Compile public coherent sine localization and audit actual unknown phase registers.")
    sine_source.add_argument("--no-write",action="store_true")
    sine_source.set_defaults(func=command_lattice_sine_window_source)


def command_lattice_sine_window_source(args: argparse.Namespace) -> int:
    from theorems.lattice_sine_window_source import REPORT,build_report,exact_json
    report=build_report()
    if not args.no_write:
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        REPORT.write_text(json.dumps(exact_json(report),indent=2)+"\n")
    print(report["status"])
    print(f"Charged source preparations: {report['charged_source_preparations']}")
    print(f"Artifact: {REPORT}")
    print("Public source only. Hardness and efficient noisy decoding remain unproved.")
    return 0


def add_lattice_cube_coset_source(subparsers) -> None:
    lattice_cube_source = subparsers.add_parser(
        "lattice-cube-coset-source",
        help="Census actual public lattice cube fibres, Born weights, contamination and LLL controls.",
    )
    lattice_cube_source.add_argument("--no-write", action="store_true")
    lattice_cube_source.set_defaults(func=command_lattice_cube_coset_source)


def command_lattice_cube_coset_source(args: argparse.Namespace) -> int:
    from theorems.lattice_cube_coset_source import REPORT, build_report
    report = build_report()
    if not args.no_write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(report["status"])
    print(f"Artifact: {REPORT}")
    print("Public LLL solves the calibration. Source circuits have separate workflows; the noisy decoder remains open.")
    return 0


def add_lattice_cube_source_circuit(subparsers) -> None:
    lattice_cube_circuit = subparsers.add_parser(
        "lattice-cube-source-circuit",
        help="Compile clean public lattice cube arithmetic and uniform-parent logical circuits.",
    )
    lattice_cube_circuit.add_argument("--no-write", action="store_true")
    lattice_cube_circuit.set_defaults(func=command_lattice_cube_source_circuit)


def command_lattice_cube_source_circuit(args: argparse.Namespace) -> int:
    from theorems.lattice_cube_source_circuit import REPORT, build_report
    report = build_report()
    if not args.no_write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(report["status"])
    print(f"Artifact: {REPORT}")
    print("Clean logical evaluator compiled. Full phase readout has a separate workflow; the receiver remains open.")
    return 0


def add_lattice_cube_dcp_readout(subparsers) -> None:
    lattice_phase_source = subparsers.add_parser(
        "lattice-cube-dcp-readout",
        help="Compile and audit actual lattice-to-DCP phase readout with opaque noisy registers.",
    )
    lattice_phase_source.add_argument("--no-write", action="store_true")
    lattice_phase_source.set_defaults(func=command_lattice_cube_dcp_readout)


def command_lattice_cube_dcp_readout(args: argparse.Namespace) -> int:
    from theorems.lattice_cube_dcp_readout import REPORT, build_report
    report = build_report()
    if not args.no_write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(report["status"])
    print(f"Artifact: {REPORT}")
    print("Actual lattice phase registers emitted. Finite diagnostics do not prove a growing-family speedup.")
    return 0


def add_lattice_qft_precision(subparsers) -> None:
    lattice_qft_precision = subparsers.add_parser(
        "lattice-qft-precision", help="Compile budgeted QFT cutoffs and audit encoded angles, inverse calls and rare-event debt.",
    )
    lattice_qft_precision.add_argument("--no-write", action="store_true")
    lattice_qft_precision.set_defaults(func=command_lattice_qft_precision)


def command_lattice_qft_precision(args: argparse.Namespace) -> int:
    from theorems.lattice_qft_precision import REPORT, build_report, exact_json
    report = build_report()
    if not args.no_write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(exact_json(report), indent=2) + "\n")
    print(report["status"])
    print(f"Artifact: {REPORT}")
    print("Joint QFT precision is budgeted. Rare conditional accuracy and full source/hardware correctness remain separate.")
    return 0


# --- Wired unwired commands, hooks, and theorem CLIs ---

def add_planted_qary_macwilliams_dual_weight_enumerator_bridge(subparsers) -> None:
    p = subparsers.add_parser(
        'planted-qary-macwilliams-dual-weight-enumerator-bridge',
        help='Planted q-ary MacWilliams dual weight enumerator and noisy QFT check survival bridge.',
    )
    p.set_defaults(func=command_planted_qary_macwilliams_dual_weight_enumerator_bridge)


def command_planted_qary_macwilliams_dual_weight_enumerator_bridge(args: argparse.Namespace) -> int:
    from theorems.planted_qary_macwilliams_dual_weight_enumerator_bridge import generate_planted_qary_macwilliams_dual_weight_enumerator_certificate
    cert = generate_planted_qary_macwilliams_dual_weight_enumerator_certificate()
    print(json.dumps(cert, indent=2, sort_keys=True, default=str))
    return 0


def add_abelian_quotient_torsion(subparsers) -> None:
    p = subparsers.add_parser(
        'abelian-quotient-torsion',
        help='Full p-torsion words from a public integer relation lattice.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.abelian_quotient_torsion.main.")
    p.set_defaults(func=command_abelian_quotient_torsion)


def command_abelian_quotient_torsion(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.abelian_quotient_torsion import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/abelian_quotient_torsion.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_affine_cluster_native_probe(subparsers) -> None:
    p = subparsers.add_parser(
        'affine-cluster-native-probe',
        help='Attack the BPQM sampling hypothesis with its actual classical competitor.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.affine_cluster_native_probe.main.")
    p.set_defaults(func=command_affine_cluster_native_probe)


def command_affine_cluster_native_probe(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.affine_cluster_native_probe import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/affine_cluster_native_probe.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_affine_phase_channel_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'affine-phase-channel-audit',
        help='Independent finite density-matrix audit of the affine phase instrument.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.affine_phase_channel_audit.main.")
    p.set_defaults(func=command_affine_phase_channel_audit)


def command_affine_phase_channel_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.affine_phase_channel_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/affine_phase_channel_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_affine_vs_mixed_phase_and_nonmetabelian_gap_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'affine-vs-mixed-phase-and-nonmetabelian-gap-audit',
        help='Pure-affine vs mixed-coherence polynomial-phase support and non-metabelian orbit-gap audit.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.affine_vs_mixed_phase_and_nonmetabelian_gap_audit.main.")
    p.set_defaults(func=command_affine_vs_mixed_phase_and_nonmetabelian_gap_audit)


def command_affine_vs_mixed_phase_and_nonmetabelian_gap_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.affine_vs_mixed_phase_and_nonmetabelian_gap_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/affine_vs_mixed_phase_and_nonmetabelian_gap_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ambient_filtered_induced(subparsers) -> None:
    p = subparsers.add_parser(
        'ambient-filtered-induced',
        help='Ambient-filtered public compiler for the metabelian-derived HSP proposal.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ambient_filtered_induced.main.")
    p.set_defaults(func=command_ambient_filtered_induced)


def command_ambient_filtered_induced(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ambient_filtered_induced import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ambient_filtered_induced.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_arbitrary_h_recursive_oracle_and_resource_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'arbitrary-h-recursive-oracle-and-resource-audit',
        help='Arbitrary-H black-box oracle pullback, reversible representative cleanup vs leaked-workspace verifier, advice-free fi...',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.arbitrary_h_recursive_oracle_and_resource_audit.main.")
    p.set_defaults(func=command_arbitrary_h_recursive_oracle_and_resource_audit)


def command_arbitrary_h_recursive_oracle_and_resource_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.arbitrary_h_recursive_oracle_and_resource_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/arbitrary_h_recursive_oracle_and_resource_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_balanced_codeword_filter(subparsers) -> None:
    p = subparsers.add_parser(
        'balanced-codeword-filter',
        help='Exact certificates for a balanced-predicate codeword filter.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.balanced_codeword_filter.main.")
    p.set_defaults(func=command_balanced_codeword_filter)


def command_balanced_codeword_filter(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.balanced_codeword_filter import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/balanced_codeword_filter.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_balanced_filter_channel_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'balanced-filter-channel-audit',
        help='Exact register-level audit of the existing balanced codeword filter.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.balanced_filter_channel_audit.main.")
    p.set_defaults(func=command_balanced_filter_channel_audit)


def command_balanced_filter_channel_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.balanced_filter_channel_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/balanced_filter_channel_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_balanced_mpi_heatbath_trap(subparsers) -> None:
    p = subparsers.add_parser(
        'balanced-mpi-heatbath-trap',
        help='Interval certificate for a fixed-state coordinate heat-bath mixing obstruction.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.balanced_mpi_heatbath_trap.main.")
    p.set_defaults(func=command_balanced_mpi_heatbath_trap)


def command_balanced_mpi_heatbath_trap(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.balanced_mpi_heatbath_trap import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/balanced_mpi_heatbath_trap.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_balanced_mpi_product_target(subparsers) -> None:
    p = subparsers.add_parser(
        'balanced-mpi-product-target',
        help='Average-center transfer to a product-weight classical sampling target.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.balanced_mpi_product_target.main.")
    p.set_defaults(func=command_balanced_mpi_product_target)


def command_balanced_mpi_product_target(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.balanced_mpi_product_target import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/balanced_mpi_product_target.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_balanced_signed_mpi(subparsers) -> None:
    p = subparsers.add_parser(
        'balanced-signed-mpi',
        help='Balanced signed pilots for public log-Cauchy decoding.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.balanced_signed_mpi.main.")
    p.set_defaults(func=command_balanced_signed_mpi)


def command_balanced_signed_mpi(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.balanced_signed_mpi import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/balanced_signed_mpi.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_binary_error_hensel_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'binary-error-hensel-decoder',
        help='Certified mod-four linearization and Hensel lifting for binary-error LWE.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.binary_error_hensel_decoder.main.")
    p.set_defaults(func=command_binary_error_hensel_decoder)


def command_binary_error_hensel_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.binary_error_hensel_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/binary_error_hensel_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_binary_gs_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'binary-gs-decoder',
        help='Known deterministic binary-field GS ingredients and complete-list controls.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.binary_gs_decoder.main.")
    p.set_defaults(func=command_binary_gs_decoder)


def command_binary_gs_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.binary_gs_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/binary_gs_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_bpqm_gibbs_frontier(subparsers) -> None:
    p = subparsers.add_parser(
        'bpqm-gibbs-frontier',
        help='Binary BPQM tree certificates versus Prange and affine-cluster baselines.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.bpqm_gibbs_frontier.main.")
    p.set_defaults(func=command_bpqm_gibbs_frontier)


def command_bpqm_gibbs_frontier(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.bpqm_gibbs_frontier import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/bpqm_gibbs_frontier.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_bpqm_log_reliability(subparsers) -> None:
    p = subparsers.add_parser(
        'bpqm-log-reliability',
        help='Certified classical reference for finite-register BPQM arithmetic.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.bpqm_log_reliability.main.")
    p.set_defaults(func=command_bpqm_log_reliability)


def command_bpqm_log_reliability(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.bpqm_log_reliability import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/bpqm_log_reliability.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_campaign_negative_claim_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'campaign-negative-claim-audit',
        help='Exact countercontrols to unsupported campaign-wide negative conclusions.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.campaign_negative_claim_audit.main.")
    p.set_defaults(func=command_campaign_negative_claim_audit)


def command_campaign_negative_claim_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.campaign_negative_claim_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/campaign_negative_claim_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_central_character_descent(subparsers) -> None:
    p = subparsers.add_parser(
        'central-character-descent',
        help='Bounded full-matrix controls for mixed central-character descent.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.central_character_descent.main.")
    p.set_defaults(func=command_central_character_descent)


def command_central_character_descent(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.central_character_descent import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/central_character_descent.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_central_instrument_and_dual_weight_bounds_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'central-instrument-and-dual-weight-bounds-audit',
        help='Complete central Fourier instrument verifier, nontrivial H-intersect-C zero-mass falsifier, and dual-weight class-thr...',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.central_instrument_and_dual_weight_bounds_audit.main.")
    p.set_defaults(func=command_central_instrument_and_dual_weight_bounds_audit)


def command_central_instrument_and_dual_weight_bounds_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.central_instrument_and_dual_weight_bounds_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/central_instrument_and_dual_weight_bounds_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_chain_support_budget(subparsers) -> None:
    p = subparsers.add_parser(
        'chain-support-budget',
        help='Support-budgeted guides on the ORIGINAL nonlinear residual chain.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.chain_support_budget.main.")
    p.set_defaults(func=command_chain_support_budget)


def command_chain_support_budget(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.chain_support_budget import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/chain_support_budget.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_class_four_complete_budget(subparsers) -> None:
    p = subparsers.add_parser(
        'class-four-complete-budget',
        help='Exact conservative schedule for the proposed class-four quotient-image call.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.class_four_complete_budget.main.")
    p.set_defaults(func=command_class_four_complete_budget)


def command_class_four_complete_budget(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.class_four_complete_budget import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/class_four_complete_budget.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_class_three_ambient_frontend(subparsers) -> None:
    p = subparsers.add_parser(
        'class-three-ambient-frontend',
        help='Ambient Lie filtration certifier, M/K normalizer-quotient transport, unrolled Solve(L,f) recursion, and two-tree reso...',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.class_three_ambient_frontend.main.")
    p.set_defaults(func=command_class_three_ambient_frontend)


def command_class_three_ambient_frontend(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.class_three_ambient_frontend import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/class_three_ambient_frontend.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_coherent_bpqm_erasure(subparsers) -> None:
    p = subparsers.add_parser(
        'coherent-bpqm-erasure',
        help='Known BPQM/linear-erasure mechanism, executed with every record retained.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.coherent_bpqm_erasure.main.")
    p.set_defaults(func=command_coherent_bpqm_erasure)


def command_coherent_bpqm_erasure(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.coherent_bpqm_erasure import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/coherent_bpqm_erasure.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_coherent_bpqm_split(subparsers) -> None:
    p = subparsers.add_parser(
        'coherent-bpqm-split',
        help='Paid ENU channel splitting and cyclic computation-tree BPQM controls.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.coherent_bpqm_split.main.")
    p.set_defaults(func=command_coherent_bpqm_split)


def command_coherent_bpqm_split(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.coherent_bpqm_split import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/coherent_bpqm_split.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_coherent_bpqm_tree(subparsers) -> None:
    p = subparsers.add_parser(
        'coherent-bpqm-tree',
        help='Actual binary tree BPQM gates with retained coherent parity heralds.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.coherent_bpqm_tree.main.")
    p.set_defaults(func=command_coherent_bpqm_tree)


def command_coherent_bpqm_tree(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.coherent_bpqm_tree import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/coherent_bpqm_tree.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_coherent_gibbs_readout(subparsers) -> None:
    p = subparsers.add_parser(
        'coherent-gibbs-readout',
        help='Matched classical Pauli readout for conditional-product canonical TFDs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.coherent_gibbs_readout.main.")
    p.set_defaults(func=command_coherent_gibbs_readout)


def command_coherent_gibbs_readout(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.coherent_gibbs_readout import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/coherent_gibbs_readout.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_coherent_local_gibbs(subparsers) -> None:
    p = subparsers.add_parser(
        'coherent-local-gibbs',
        help='Gate-level covariant local-PGM decoder and unconditional soft Gibbs readout.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.coherent_local_gibbs.main.")
    p.set_defaults(func=command_coherent_local_gibbs)


def command_coherent_local_gibbs(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.coherent_local_gibbs import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/coherent_local_gibbs.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_composed_full_jet_erasure_and_section_pullback_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'composed-full-jet-erasure-and-section-pullback-audit',
        help='Composed full-jet erasure verifier, terminal unit-character kernel check, non-homomorphic section pullback audit, and...',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.composed_full_jet_erasure_and_section_pullback_audit.main.")
    p.set_defaults(func=command_composed_full_jet_erasure_and_section_pullback_audit)


def command_composed_full_jet_erasure_and_section_pullback_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.composed_full_jet_erasure_and_section_pullback_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/composed_full_jet_erasure_and_section_pullback_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_conditional_boson_dynamics(subparsers) -> None:
    p = subparsers.add_parser(
        'conditional-boson-dynamics',
        help='Natural-dynamics candidate test: controlled displacement vs scalar readout.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.conditional_boson_dynamics.main.")
    p.set_defaults(func=command_conditional_boson_dynamics)


def command_conditional_boson_dynamics(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.conditional_boson_dynamics import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/conditional_boson_dynamics.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_conjugate_chirp_repair(subparsers) -> None:
    p = subparsers.add_parser(
        'conjugate-chirp-repair',
        help='Decisive native test of a proposed conjugate-register quadratic-DQI repair.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.conjugate_chirp_repair.main.")
    p.set_defaults(func=command_conjugate_chirp_repair)


def command_conjugate_chirp_repair(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.conjugate_chirp_repair import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/conjugate_chirp_repair.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_cubic_orbit_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'cubic-orbit-decoder',
        help='Three-point anisotropic residual DQI, using ONE polynomial syndrome.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.cubic_orbit_decoder.main.")
    p.set_defaults(func=command_cubic_orbit_decoder)


def command_cubic_orbit_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.cubic_orbit_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/cubic_orbit_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_cyclic_centre_state_hsp_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'cyclic-centre-state-hsp-receiver',
        help='Costed odd-prime cyclic-centre StateHSP receiver and finite controls.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.cyclic_centre_state_hsp_receiver.main.")
    p.set_defaults(func=command_cyclic_centre_state_hsp_receiver)


def command_cyclic_centre_state_hsp_receiver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.cyclic_centre_state_hsp_receiver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/cyclic_centre_state_hsp_receiver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_cyclotomic_fiber_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'cyclotomic-fiber-receiver',
        help='Costed full-secret ternary frequency/fiber receiver reference.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.cyclotomic_fiber_receiver.main.")
    p.set_defaults(func=command_cyclotomic_fiber_receiver)


def command_cyclotomic_fiber_receiver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.cyclotomic_fiber_receiver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/cyclotomic_fiber_receiver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_cyclotomic_rescaling_gate(subparsers) -> None:
    p = subparsers.add_parser(
        'cyclotomic-rescaling-gate',
        help='Native cyclotomic rescaling: legal Gaussian levels and ramification gate.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.cyclotomic_rescaling_gate.main.")
    p.set_defaults(func=command_cyclotomic_rescaling_gate)


def command_cyclotomic_rescaling_gate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.cyclotomic_rescaling_gate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/cyclotomic_rescaling_gate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_dhsp_codomain_instrument(subparsers) -> None:
    p = subparsers.add_parser(
        'dhsp-codomain-instrument',
        help='Physical codomain instruments and a shared-oracle correlation audit.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.dhsp_codomain_instrument.main.")
    p.set_defaults(func=command_dhsp_codomain_instrument)


def command_dhsp_codomain_instrument(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.dhsp_codomain_instrument import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/dhsp_codomain_instrument.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_dhsp_codomain_sample_simulation(subparsers) -> None:
    p = subparsers.add_parser(
        'dhsp-codomain-sample-simulation',
        help='Classical-query / quantum-processing simulation of a codomain instrument.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.dhsp_codomain_sample_simulation.main.")
    p.set_defaults(func=command_dhsp_codomain_sample_simulation)


def command_dhsp_codomain_sample_simulation(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.dhsp_codomain_sample_simulation import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/dhsp_codomain_sample_simulation.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_dhsp_domain_collision_walk(subparsers) -> None:
    p = subparsers.add_parser(
        'dhsp-domain-collision-walk',
        help='Costed full-oracle, domain-retaining collision funnel workbench.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.dhsp_domain_collision_walk.main.")
    p.set_defaults(func=command_dhsp_domain_collision_walk)


def command_dhsp_domain_collision_walk(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.dhsp_domain_collision_walk import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/dhsp_domain_collision_walk.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_explicit_cubic_opi(subparsers) -> None:
    p = subparsers.add_parser(
        'explicit-cubic-opi',
        help='Compact cubic-target RS interpolation versus constructive classical attacks.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.explicit_cubic_opi.main.")
    p.set_defaults(func=command_explicit_cubic_opi)


def command_explicit_cubic_opi(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.explicit_cubic_opi import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/explicit_cubic_opi.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_explicit_quadratic_opi(subparsers) -> None:
    p = subparsers.add_parser(
        'explicit-quadratic-opi',
        help='Explicit balanced quadratic OPI inputs versus structural classical attacks.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.explicit_quadratic_opi.main.")
    p.set_defaults(func=command_explicit_quadratic_opi)


def command_explicit_quadratic_opi(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.explicit_quadratic_opi import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/explicit_quadratic_opi.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_finite_difference_log_filter(subparsers) -> None:
    p = subparsers.add_parser(
        'finite-difference-log-filter',
        help='Bounded exact regression for a false finite-difference log linearization.',
    )
    p.set_defaults(func=command_finite_difference_log_filter)


def command_finite_difference_log_filter(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.finite_difference_log_filter import report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_folded_balanced_filter(subparsers) -> None:
    p = subparsers.add_parser(
        'folded-balanced-filter',
        help='Proof certificates for a DIFFERENT, block-balanced inverse-trace relation.',
    )
    p.set_defaults(func=command_folded_balanced_filter)


def command_folded_balanced_filter(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.folded_balanced_filter import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_folded_norm_attacks(subparsers) -> None:
    p = subparsers.add_parser(
        'folded-norm-attacks',
        help='Matched explicit folded norm predicates and classical square completions.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.folded_norm_attacks.main.")
    p.set_defaults(func=command_folded_norm_attacks)


def command_folded_norm_attacks(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.folded_norm_attacks import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/folded_norm_attacks.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_folded_norm_mq(subparsers) -> None:
    p = subparsers.add_parser(
        'folded-norm-mq',
        help='Global native square-completion probe using a real finite-field solver.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.folded_norm_mq.main.")
    p.set_defaults(func=command_folded_norm_mq)


def command_folded_norm_mq(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.folded_norm_mq import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/folded_norm_mq.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_folded_norm_source(subparsers) -> None:
    p = subparsers.add_parser(
        'folded-norm-source',
        help='Explicit folded norm-character source, base-field rank and finite readout.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.folded_norm_source.main.")
    p.set_defaults(func=command_folded_norm_source)


def command_folded_norm_source(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.folded_norm_source import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/folded_norm_source.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_folded_rs_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'folded-rs-decoder',
        help='Executed known folded-RS interpolation and pruning, not a quantum algorithm.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.folded_rs_decoder.main.")
    p.set_defaults(func=command_folded_rs_decoder)


def command_folded_rs_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.folded_rs_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/folded_rs_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_free_lazard_pullback(subparsers) -> None:
    p = subparsers.add_parser(
        'free-lazard-pullback',
        help='Public free-domain pullback for exponent-p, bounded-class HSP inputs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.free_lazard_pullback.main.")
    p.set_defaults(func=command_free_lazard_pullback)


def command_free_lazard_pullback(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.free_lazard_pullback import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/free_lazard_pullback.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_full_jet_channel_and_logical_gap_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'full-jet-channel-and-logical-gap-audit',
        help='Full-jet Hilbert-space density-matrix channel verifier and logical-gate population-gap / access-matched baseline audit.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.full_jet_channel_and_logical_gap_audit.main.")
    p.set_defaults(func=command_full_jet_channel_and_logical_gap_audit)


def command_full_jet_channel_and_logical_gap_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.full_jet_channel_and_logical_gap_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/full_jet_channel_and_logical_gap_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_full_jet_complement_and_weighted_pullback_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'full-jet-complement-and-weighted-pullback-audit',
        help='Public full-jet residual-complement pullback verifier and weighted triangular matrix law audit.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.full_jet_complement_and_weighted_pullback_audit.main.")
    p.set_defaults(func=command_full_jet_complement_and_weighted_pullback_audit)


def command_full_jet_complement_and_weighted_pullback_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.full_jet_complement_and_weighted_pullback_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/full_jet_complement_and_weighted_pullback_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_full_jet_resource_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'full-jet-resource-certificate',
        help='Exact resource certificate for the proposed full-jet image receiver.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.full_jet_resource_certificate.main.")
    p.set_defaults(func=command_full_jet_resource_certificate)


def command_full_jet_resource_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.full_jet_resource_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/full_jet_resource_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_gibbs_orbit_parent(subparsers) -> None:
    p = subparsers.add_parser(
        'gibbs-orbit-parent',
        help='Test local orbit-span repair against an EXACT matched classical Gibbs walk.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.gibbs_orbit_parent.main.")
    p.set_defaults(func=command_gibbs_orbit_parent)


def command_gibbs_orbit_parent(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.gibbs_orbit_parent import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/gibbs_orbit_parent.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_graded_hsp_phase_descent(subparsers) -> None:
    p = subparsers.add_parser(
        'graded-hsp-phase-descent',
        help='Public linear/cubic cancellation and finite class-three HSP Gram controls.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.graded_hsp_phase_descent.main.")
    p.set_defaults(func=command_graded_hsp_phase_descent)


def command_graded_hsp_phase_descent(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.graded_hsp_phase_descent import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/graded_hsp_phase_descent.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hdqi_predecessor_uniform(subparsers) -> None:
    p = subparsers.add_parser(
        'hdqi-predecessor-uniform',
        help='Test the independent-Pauli predecessor-uniform HDQI construction.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hdqi_predecessor_uniform.main.")
    p.set_defaults(func=command_hdqi_predecessor_uniform)


def command_hdqi_predecessor_uniform(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hdqi_predecessor_uniform import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hdqi_predecessor_uniform.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hermite_compact_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'hermite-compact-decoder',
        help='Compact polynomial-module Hermite decoder, with recomputation instead of a dense basis.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hermite_compact_decoder.main.")
    p.set_defaults(func=command_hermite_compact_decoder)


def command_hermite_compact_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hermite_compact_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hermite_compact_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hermite_module_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'hermite-module-certificate',
        help='Independent CRT/codimension audit of the Hermite interpolation module.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hermite_module_certificate.main.")
    p.set_defaults(func=command_hermite_module_certificate)


def command_hermite_module_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hermite_module_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hermite_module_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hermite_parameter_theorem(subparsers) -> None:
    p = subparsers.add_parser(
        'hermite-parameter-theorem',
        help='Exact arithmetic for a uniform Hermite streaming theorem proposal.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hermite_parameter_theorem.main.")
    p.set_defaults(func=command_hermite_parameter_theorem)


def command_hermite_parameter_theorem(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hermite_parameter_theorem import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hermite_parameter_theorem.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hermite_pinned_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'hermite-pinned-decoder',
        help='Pinned Hasse-differential decoding; no native quantum execution or novelty claim.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hermite_pinned_decoder.main.")
    p.set_defaults(func=command_hermite_pinned_decoder)


def command_hermite_pinned_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hermite_pinned_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hermite_pinned_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hermite_reversible_workspace(subparsers) -> None:
    p = subparsers.add_parser(
        'hermite-reversible-workspace',
        help='Classical reversal controls for a proposed hybrid reversible Hermite decoder.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hermite_reversible_workspace.main.")
    p.set_defaults(func=command_hermite_reversible_workspace)


def command_hermite_reversible_workspace(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hermite_reversible_workspace import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hermite_reversible_workspace.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hermite_streaming_composition(subparsers) -> None:
    p = subparsers.add_parser(
        'hermite-streaming-composition',
        help='Finite identity controls for the proposed Hermite streaming composition.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hermite_streaming_composition.main.")
    p.set_defaults(func=command_hermite_streaming_composition)


def command_hermite_streaming_composition(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hermite_streaming_composition import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hermite_streaming_composition.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hermitian_qutrit_pilot(subparsers) -> None:
    p = subparsers.add_parser(
        'hermitian-qutrit-pilot',
        help='Physical qutrit pilot test: Hermitian completion and a matched MPS baseline.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hermitian_qutrit_pilot.main.")
    p.set_defaults(func=command_hermitian_qutrit_pilot)


def command_hermitian_qutrit_pilot(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hermitian_qutrit_pilot import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hermitian_qutrit_pilot.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_hidden_shift_public_evaluator_admission_theorem(subparsers) -> None:
    p = subparsers.add_parser(
        'hidden-shift-public-evaluator-admission-theorem',
        help='Admission theorem for explicit public-base hidden-shift phase families.',
    )
    p.add_argument("--no-registry", action="store_true")
    p.set_defaults(func=command_hidden_shift_public_evaluator_admission_theorem)


def command_hidden_shift_public_evaluator_admission_theorem(args: argparse.Namespace) -> int:
    from qsearch import initialize_seed_registry, validate_registry
    from theorems.hidden_shift_public_evaluator_admission_theorem import write_public_evaluator_admission_report
    initialize_seed_registry(overwrite=False)
    try:
        payload = write_public_evaluator_admission_report(write_registry=not args.no_registry)
    except TypeError:
        payload = write_public_evaluator_admission_report()
    validation = validate_registry()
    print('hidden_shift_public_evaluator_admission_theorem complete')
    if isinstance(payload, dict):
        print(f"Speedup claim allowed: {payload.get('claim_gate', {}).get('speedup_claim_allowed', False)}")
    print(f"Registry valid: {validation['valid']}")
    if validation["issues"]:
        print(json.dumps(validation["issues"], indent=2))
        return 1
    return 0


def add_hpgp_coset_interface(subparsers) -> None:
    p = subparsers.add_parser(
        'hpgp-coset-interface',
        help='Scope controls for reducing nilpotent cosets to known polynomial graphs.',
    )
    p.set_defaults(func=command_hpgp_coset_interface)


def command_hpgp_coset_interface(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.hpgp_coset_interface import report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_hsp_campaign_claim_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'hsp-campaign-claim-audit',
        help='Scoped corrections to campaign HSP and hidden-shift impossibility claims.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.hsp_campaign_claim_audit.main.")
    p.set_defaults(func=command_hsp_campaign_claim_audit)


def command_hsp_campaign_claim_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.hsp_campaign_claim_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/hsp_campaign_claim_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_babai(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-babai',
        help='Exact classical Babai test on the frozen integer-character lattice.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_babai.main.")
    p.set_defaults(func=command_integer_character_babai)


def command_integer_character_babai(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_babai import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_babai.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_feedback(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-feedback',
        help='Full-target feedback, multilevel beam search, J16 scaling, and 924-bit cosine attacks.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_feedback.main.")
    p.set_defaults(func=command_integer_character_feedback)


def command_integer_character_feedback(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_feedback import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_feedback.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_interpolation(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-interpolation',
        help='Public prime-power character interpolation via bounded rational decoding.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_interpolation.main.")
    p.set_defaults(func=command_integer_character_interpolation)


def command_integer_character_interpolation(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_interpolation import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_interpolation.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_near_vector(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-near-vector',
        help='Guarded Fourier-to-near-vector reduction for an explicit dual lattice.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_near_vector.main.")
    p.set_defaults(func=command_integer_character_near_vector)


def command_integer_character_near_vector(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_near_vector import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_near_vector.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_primitive_coset(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-primitive-coset',
        help='Classical primitive-coset attack on the weighted resonance task.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_primitive_coset.main.")
    p.set_defaults(func=command_integer_character_primitive_coset)


def command_integer_character_primitive_coset(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_primitive_coset import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_primitive_coset.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_readset(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-readset',
        help='Conditional scaling test for target-blind candidate lists, not CVP hardness.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_readset.main.")
    p.set_defaults(func=command_integer_character_readset)


def command_integer_character_readset(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_readset import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_readset.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_resonance(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-resonance',
        help='Primitive-character application of the guarded sampler, not a speedup.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_resonance.main.")
    p.set_defaults(func=command_integer_character_resonance)


def command_integer_character_resonance(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_resonance import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_resonance.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_sine_box(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-sine-box',
        help='Parameterized simultaneous phase alignment using a decoded sine-box source.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_sine_box.main.")
    p.set_defaults(func=command_integer_character_sine_box)


def command_integer_character_sine_box(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_sine_box import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_sine_box.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_integer_character_uniform(subparsers) -> None:
    p = subparsers.add_parser(
        'integer-character-uniform',
        help='Review-pending uniform algorithm and error budget, not a speedup claim.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.integer_character_uniform.main.")
    p.set_defaults(func=command_integer_character_uniform)


def command_integer_character_uniform(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.integer_character_uniform import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/integer_character_uniform.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_interval_character_rounding(subparsers) -> None:
    p = subparsers.add_parser(
        'interval-character-rounding',
        help='Constructive classical interval RS-ISIS using a bounded character basis.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.interval_character_rounding.main.")
    p.set_defaults(func=command_interval_character_rounding)


def command_interval_character_rounding(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.interval_character_rounding import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/interval_character_rounding.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_interval_local_lemma(subparsers) -> None:
    p = subparsers.add_parser(
        'interval-local-lemma',
        help='Local-resampling classical interval search on VERIFIED sparse RS frames.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.interval_local_lemma.main.")
    p.set_defaults(func=command_interval_local_lemma)


def command_interval_local_lemma(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.interval_local_lemma import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/interval_local_lemma.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_interval_soft_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'interval-soft-decoder',
        help='Explicit full-RS interval search: execute a known receiver and try to kill it.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.interval_soft_decoder.main.")
    p.set_defaults(func=command_interval_soft_decoder)


def command_interval_soft_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.interval_soft_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/interval_soft_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_interval_split_fibers(subparsers) -> None:
    p = subparsers.add_parser(
        'interval-split-fibers',
        help='Divisor-free public kernel construction from two split polynomial fibers.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.interval_split_fibers.main.")
    p.set_defaults(func=command_interval_split_fibers)


def command_interval_split_fibers(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.interval_split_fibers import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/interval_split_fibers.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_interval_subgroup_rounding(subparsers) -> None:
    p = subparsers.add_parser(
        'interval-subgroup-rounding',
        help='Sparse translation-frame classical attack on full-prime RS interval search.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.interval_subgroup_rounding.main.")
    p.set_defaults(func=command_interval_subgroup_rounding)


def command_interval_subgroup_rounding(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.interval_subgroup_rounding import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/interval_subgroup_rounding.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_inverse_trace_gibbs_target(subparsers) -> None:
    p = subparsers.add_parser(
        'inverse-trace-gibbs-target',
        help='Native inverse-trace Gibbs target: a conditional classical attack reduction.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.inverse_trace_gibbs_target.main.")
    p.set_defaults(func=command_inverse_trace_gibbs_target)


def command_inverse_trace_gibbs_target(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.inverse_trace_gibbs_target import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/inverse_trace_gibbs_target.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_inverse_trace_quadratic_closure(subparsers) -> None:
    p = subparsers.add_parser(
        'inverse-trace-quadratic-closure',
        help='Binary degree-two closure countercertificates, not an algebraic lower bound.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.inverse_trace_quadratic_closure.main.")
    p.set_defaults(func=command_inverse_trace_quadratic_closure)


def command_inverse_trace_quadratic_closure(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.inverse_trace_quadratic_closure import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/inverse_trace_quadratic_closure.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_jacobi_known_norm_reduction(subparsers) -> None:
    p = subparsers.add_parser(
        'jacobi-known-norm-reduction',
        help='Public Jacobi data meet a classical known-norm recovery theorem.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.jacobi_known_norm_reduction.main.")
    p.set_defaults(func=command_jacobi_known_norm_reduction)


def command_jacobi_known_norm_reduction(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.jacobi_known_norm_reduction import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/jacobi_known_norm_reduction.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_jacobi_surface_reconstruction(subparsers) -> None:
    p = subparsers.add_parser(
        'jacobi-surface-reconstruction',
        help='Exact Jacobi/CM experiment for split Fermat SURFACES, not a quantum oracle.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.jacobi_surface_reconstruction.main.")
    p.set_defaults(func=command_jacobi_surface_reconstruction)


def command_jacobi_surface_reconstruction(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.jacobi_surface_reconstruction import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/jacobi_surface_reconstruction.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_jet_oracle_homogenization(subparsers) -> None:
    p = subparsers.add_parser(
        'jet-oracle-homogenization',
        help='Public query compiler for the deterministic polynomial-jet oracle lift.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.jet_oracle_homogenization.main.")
    p.set_defaults(func=command_jet_oracle_homogenization)


def command_jet_oracle_homogenization(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.jet_oracle_homogenization import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/jet_oracle_homogenization.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_jet_tuple_oracle_central_descent_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'jet-tuple-oracle-central-descent-audit',
        help='Deterministic tuple-oracle to nondestructive central-character descent verifier and arbitrary-H filtered-chart rebuil...',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.jet_tuple_oracle_central_descent_audit.main.")
    p.set_defaults(func=command_jet_tuple_oracle_central_descent_audit)


def command_jet_tuple_oracle_central_descent_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.jet_tuple_oracle_central_descent_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/jet_tuple_oracle_central_descent_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_known_preparation_coherent_reflection(subparsers) -> None:
    p = subparsers.add_parser(
        'known-preparation-coherent-reflection',
        help='Costed fixed-bank pure-seed reflections and source-contract falsifiers.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.known_preparation_coherent_reflection.main.")
    p.set_defaults(func=command_known_preparation_coherent_reflection)


def command_known_preparation_coherent_reflection(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.known_preparation_coherent_reflection import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/known_preparation_coherent_reflection.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_known_preparation_packet_simulation(subparsers) -> None:
    p = subparsers.add_parser(
        'known-preparation-packet-simulation',
        help='Same-original-data simulation of measured native phase compression.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.known_preparation_packet_simulation.main.")
    p.set_defaults(func=command_known_preparation_packet_simulation)


def command_known_preparation_packet_simulation(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.known_preparation_packet_simulation import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/known_preparation_packet_simulation.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_known_reflection_tensor_simulation(subparsers) -> None:
    p = subparsers.add_parser(
        'known-reflection-tensor-simulation',
        help='Exact rational tensor counterpart for known full-system seed reflections.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.known_reflection_tensor_simulation.main.")
    p.set_defaults(func=command_known_reflection_tensor_simulation)


def command_known_reflection_tensor_simulation(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.known_reflection_tensor_simulation import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/known_reflection_tensor_simulation.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_lattice_product_phase_source(subparsers) -> None:
    p = subparsers.add_parser(
        'lattice-product-phase-source',
        help='Product-group Fourier readout of the public sine-localized lattice parent.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.lattice_product_phase_source.main.")
    p.set_defaults(func=command_lattice_product_phase_source)


def command_lattice_product_phase_source(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.lattice_product_phase_source import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/lattice_product_phase_source.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_mersenne_carry_walsh(subparsers) -> None:
    p = subparsers.add_parser(
        'mersenne-carry-walsh',
        help='Exact 2-adic moment/carry evaluation, with explicit optional work caps.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.mersenne_carry_walsh.main.")
    p.set_defaults(func=command_mersenne_carry_walsh)


def command_mersenne_carry_walsh(args: argparse.Namespace) -> int:
    from theorems.mersenne_carry_walsh import main as _mod_main
    try:
        rc = _mod_main(list(args.extra_args))
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    return 0 if rc is None else int(rc)


def add_mersenne_global_structure(subparsers) -> None:
    p = subparsers.add_parser(
        'mersenne-global-structure',
        help='Exact certificates for MDS completion moments and coordinate Schmidt ranks.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.mersenne_global_structure.main.")
    p.set_defaults(func=command_mersenne_global_structure)


def command_mersenne_global_structure(args: argparse.Namespace) -> int:
    from theorems.mersenne_global_structure import main as _mod_main
    try:
        rc = _mod_main(list(args.extra_args))
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    return 0 if rc is None else int(rc)


def add_mersenne_partial_norm_filter(subparsers) -> None:
    p = subparsers.add_parser(
        'mersenne-partial-norm-filter',
        help='Exact filter for balanced low-degree partial-norm factors, not native search.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.mersenne_partial_norm_filter.main.")
    p.set_defaults(func=command_mersenne_partial_norm_filter)


def command_mersenne_partial_norm_filter(args: argparse.Namespace) -> int:
    from theorems.mersenne_partial_norm_filter import main as _mod_main
    try:
        rc = _mod_main(list(args.extra_args))
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    return 0 if rc is None else int(rc)


def add_mersenne_reciprocal_access(subparsers) -> None:
    p = subparsers.add_parser(
        'mersenne-reciprocal-access',
        help='Bounded access controls for the tagged Mersenne reciprocal family.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.mersenne_reciprocal_access.main.")
    p.set_defaults(func=command_mersenne_reciprocal_access)


def command_mersenne_reciprocal_access(args: argparse.Namespace) -> int:
    from theorems.mersenne_reciprocal_access import main as _mod_main
    try:
        rc = _mod_main(list(args.extra_args))
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    return 0 if rc is None else int(rc)


def add_mersenne_reciprocal_curve(subparsers) -> None:
    p = subparsers.add_parser(
        'mersenne-reciprocal-curve',
        help='Bounded primitives for explicitly tagged Mersenne reciprocal-trace inputs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.mersenne_reciprocal_curve.main.")
    p.set_defaults(func=command_mersenne_reciprocal_curve)


def command_mersenne_reciprocal_curve(args: argparse.Namespace) -> int:
    from theorems.mersenne_reciprocal_curve import main as _mod_main
    try:
        rc = _mod_main(list(args.extra_args))
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    return 0 if rc is None else int(rc)


def add_mersenne_scalar_flats(subparsers) -> None:
    p = subparsers.add_parser(
        'mersenne-scalar-flats',
        help='Bounded direct accepted-flat classical attack on strict Mersenne inputs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.mersenne_scalar_flats.main.")
    p.set_defaults(func=command_mersenne_scalar_flats)


def command_mersenne_scalar_flats(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.mersenne_scalar_flats import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/mersenne_scalar_flats.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_module_ideal_metric_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'module-ideal-metric-audit',
        help='Exact literature-linked falsifiers for missing module-to-ideal bridges.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.module_ideal_metric_audit.main.")
    p.set_defaults(func=command_module_ideal_metric_audit)


def command_module_ideal_metric_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.module_ideal_metric_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/module_ideal_metric_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_moment_target_masking(subparsers) -> None:
    p = subparsers.add_parser(
        'moment-target-masking',
        help='Fixed-target classical moment-square search by paid native-variable masking.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.moment_target_masking.main.")
    p.set_defaults(func=command_moment_target_masking)


def command_moment_target_masking(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.moment_target_masking import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/moment_target_masking.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_moore_common_algebra_stabilizer_backend(subparsers) -> None:
    p = subparsers.add_parser(
        'moore-common-algebra-stabilizer-backend',
        help='Elementary common-matrix-algebra (J^nu = 0, nu <= p) Moore-form stabilizer',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.moore_common_algebra_stabilizer_backend.main.")
    p.set_defaults(func=command_moore_common_algebra_stabilizer_backend)


def command_moore_common_algebra_stabilizer_backend(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.moore_common_algebra_stabilizer_backend import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/moore_common_algebra_stabilizer_backend.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_moore_gradient_filter(subparsers) -> None:
    p = subparsers.add_parser(
        'moore-gradient-filter',
        help='Semantic Moore-form recognition from a public division-free circuit.',
    )
    p.set_defaults(func=command_moore_gradient_filter)


def command_moore_gradient_filter(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.moore_gradient_filter import report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_nil3_cocycle_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'nil3-cocycle-receiver',
        help='Explicit class-three BCH groups and a finite cyclic-HSP receiver control.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.nil3_cocycle_receiver.main.")
    p.set_defaults(func=command_nil3_cocycle_receiver)


def command_nil3_cocycle_receiver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.nil3_cocycle_receiver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/nil3_cocycle_receiver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_nil3_complete_budget(subparsers) -> None:
    p = subparsers.add_parser(
        'nil3-complete-budget',
        help='Exact resource/error envelope for the PROPOSED class-three composition.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.nil3_complete_budget.main.")
    p.set_defaults(func=command_nil3_complete_budget)


def command_nil3_complete_budget(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.nil3_complete_budget import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/nil3_complete_budget.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_nil3_guarded_cyclic_dispatch(subparsers) -> None:
    p = subparsers.add_parser(
        'nil3-guarded-cyclic-dispatch',
        help='Standalone guarded trivial/normal/transverse/abelian cyclic-H dispatcher.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.nil3_guarded_cyclic_dispatch.main.")
    p.set_defaults(func=command_nil3_guarded_cyclic_dispatch)


def command_nil3_guarded_cyclic_dispatch(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.nil3_guarded_cyclic_dispatch import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/nil3_guarded_cyclic_dispatch.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_nil3_normal_word_bridge(subparsers) -> None:
    p = subparsers.add_parser(
        'nil3-normal-word-bridge',
        help='Public normal-word to class-three Lie-coordinate bridge, p>3.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.nil3_normal_word_bridge.main.")
    p.set_defaults(func=command_nil3_normal_word_bridge)


def command_nil3_normal_word_bridge(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.nil3_normal_word_bridge import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/nil3_normal_word_bridge.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_nil3_polynomial_hiding_attack(subparsers) -> None:
    p = subparsers.add_parser(
        'nil3-polynomial-hiding-attack',
        help='Classical baseline for polynomial-valued bounded-class HSP instances.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.nil3_polynomial_hiding_attack.main.")
    p.set_defaults(func=command_nil3_polynomial_hiding_attack)


def command_nil3_polynomial_hiding_attack(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.nil3_polynomial_hiding_attack import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/nil3_polynomial_hiding_attack.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_noisy_coset_lpn_boundary(subparsers) -> None:
    p = subparsers.add_parser(
        'noisy-coset-lpn-boundary',
        help='Exact noisy-coset access reduction and scoped purification cost controls.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.noisy_coset_lpn_boundary.main.")
    p.set_defaults(func=command_noisy_coset_lpn_boundary)


def command_noisy_coset_lpn_boundary(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.noisy_coset_lpn_boundary import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/noisy_coset_lpn_boundary.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_nonabelian_jet_homogenization(subparsers) -> None:
    p = subparsers.add_parser(
        'nonabelian-jet-homogenization',
        help='Exact control algebra for a provisional nonabelian polynomial-jet lift.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.nonabelian_jet_homogenization.main.")
    p.set_defaults(func=command_nonabelian_jet_homogenization)


def command_nonabelian_jet_homogenization(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.nonabelian_jet_homogenization import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/nonabelian_jet_homogenization.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_nonlinear_filter_pinning(subparsers) -> None:
    p = subparsers.add_parser(
        'nonlinear-filter-pinning',
        help='Can positive sparse residual pinning replace a nonlinear DQI filter?',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.nonlinear_filter_pinning.main.")
    p.set_defaults(func=command_nonlinear_filter_pinning)


def command_nonlinear_filter_pinning(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.nonlinear_filter_pinning import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/nonlinear_filter_pinning.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_nonlinear_residual_lift(subparsers) -> None:
    p = subparsers.add_parser(
        'nonlinear-residual-lift',
        help="Exact feasibility audit of the nonlinear residual chain's quadratic lift.",
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.nonlinear_residual_lift.main.")
    p.set_defaults(func=command_nonlinear_residual_lift)


def command_nonlinear_residual_lift(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.nonlinear_residual_lift import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/nonlinear_residual_lift.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_opi_filter_tail_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'opi-filter-tail-certificate',
        help='Exact OPI filter moments and independently checked rational tail bounds.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.opi_filter_tail_certificate.main.")
    p.set_defaults(func=command_opi_filter_tail_certificate)


def command_opi_filter_tail_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.opi_filter_tail_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/opi_filter_tail_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_outer_coded_chirp_probe(subparsers) -> None:
    p = subparsers.add_parser(
        'outer-coded-chirp-probe',
        help='Test an outer-coded quadratic-phase receiver against native classical search.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.outer_coded_chirp_probe.main.")
    p.set_defaults(func=command_outer_coded_chirp_probe)


def command_outer_coded_chirp_probe(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.outer_coded_chirp_probe import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/outer_coded_chirp_probe.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_paired_residual_classical(subparsers) -> None:
    p = subparsers.add_parser(
        'paired-residual-classical',
        help="Feasible classical search in the paired residual problem's information manifold.",
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.paired_residual_classical.main.")
    p.set_defaults(func=command_paired_residual_classical)


def command_paired_residual_classical(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.paired_residual_classical import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/paired_residual_classical.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_paired_residual_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'paired-residual-decoder',
        help='Single-polynomial paired DQI with an observable-guarded collaborative decoder.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.paired_residual_decoder.main.")
    p.set_defaults(func=command_paired_residual_decoder)


def command_paired_residual_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.paired_residual_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/paired_residual_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_planted_mis_pair_closure(subparsers) -> None:
    p = subparsers.add_parser(
        'planted-mis-pair-closure',
        help='Graph-only recovery of a planted independent set with a two-seed separator.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.planted_mis_pair_closure.main.")
    p.set_defaults(func=command_planted_mis_pair_closure)


def command_planted_mis_pair_closure(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.planted_mis_pair_closure import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/planted_mis_pair_closure.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_planted_mis_star_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'planted-mis-star-certificate',
        help='Optimality certificate for protected planting with disjoint-star deletions.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.planted_mis_star_certificate.main.")
    p.set_defaults(func=command_planted_mis_star_certificate)


def command_planted_mis_star_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.planted_mis_star_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/planted_mis_star_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_polar_conditional_sampler(subparsers) -> None:
    p = subparsers.add_parser(
        'polar-conditional-sampler',
        help='Exact-arithmetic polar SC shaping as a classical Gibbs competitor.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.polar_conditional_sampler.main.")
    p.set_defaults(func=command_polar_conditional_sampler)


def command_polar_conditional_sampler(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.polar_conditional_sampler import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/polar_conditional_sampler.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_polar_source_design(subparsers) -> None:
    p = subparsers.add_parser(
        'polar-source-design',
        help='Finite certified polar source design for native random-sign Gibbs sampling.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.polar_source_design.main.")
    p.set_defaults(func=command_polar_source_design)


def command_polar_source_design(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.polar_source_design import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/polar_source_design.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_polynomial_orbit_module(subparsers) -> None:
    p = subparsers.add_parser(
        'polynomial-orbit-module',
        help='Capped classical orbit-span discovery from a public polynomial evaluator.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.polynomial_orbit_module.main.")
    p.set_defaults(func=command_polynomial_orbit_module)


def command_polynomial_orbit_module(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.polynomial_orbit_module import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/polynomial_orbit_module.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_prime_character_exterior_bound(subparsers) -> None:
    p = subparsers.add_parser(
        'prime-character-exterior-bound',
        help='A fixed-input classical OPI bound using exterior-power character traces.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.prime_character_exterior_bound.main.")
    p.set_defaults(func=command_prime_character_exterior_bound)


def command_prime_character_exterior_bound(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.prime_character_exterior_bound import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/prime_character_exterior_bound.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_prime_character_interleaved_probe(subparsers) -> None:
    p = subparsers.add_parser(
        'prime-character-interleaved-probe',
        help='Test a shared-support interleaved-decoder bypass without changing its objective.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.prime_character_interleaved_probe.main.")
    p.set_defaults(func=command_prime_character_interleaved_probe)


def command_prime_character_interleaved_probe(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.prime_character_interleaved_probe import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/prime_character_interleaved_probe.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_prime_character_morse_attack(subparsers) -> None:
    p = subparsers.add_parser(
        'prime-character-morse-attack',
        help='Fixed-input classical OPI certificates via tame Morse rational maps.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.prime_character_morse_attack.main.")
    p.set_defaults(func=command_prime_character_morse_attack)


def command_prime_character_morse_attack(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.prime_character_morse_attack import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/prime_character_morse_attack.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_prime_character_norm_attack(subparsers) -> None:
    p = subparsers.add_parser(
        'prime-character-norm-attack',
        help='Classical quadratic-extension norm attack on explicit mixed-coset OPI.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.prime_character_norm_attack.main.")
    p.set_defaults(func=command_prime_character_norm_attack)


def command_prime_character_norm_attack(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.prime_character_norm_attack import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/prime_character_norm_attack.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_prime_character_opi(subparsers) -> None:
    p = subparsers.add_parser(
        'prime-character-opi',
        help='Explicit prime-field character OPI and a constructive power-completion attack.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.prime_character_opi.main.")
    p.set_defaults(func=command_prime_character_opi)


def command_prime_character_opi(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.prime_character_opi import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/prime_character_opi.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_prime_character_phase_feedback(subparsers) -> None:
    p = subparsers.add_parser(
        'prime-character-phase-feedback',
        help='Execute an auxiliary-measurement repair and charge its encoded phase action.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.prime_character_phase_feedback.main.")
    p.set_defaults(func=command_prime_character_phase_feedback)


def command_prime_character_phase_feedback(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.prime_character_phase_feedback import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/prime_character_phase_feedback.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_product_channel_erasure_ceiling(subparsers) -> None:
    p = subparsers.add_parser(
        'product-channel-erasure-ceiling',
        help='Scalable affine-erasure ceiling, with named minimum-error benchmarks.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.product_channel_erasure_ceiling.main.")
    p.set_defaults(func=command_product_channel_erasure_ceiling)


def command_product_channel_erasure_ceiling(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.product_channel_erasure_ceiling import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/product_channel_erasure_ceiling.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_reciprocal_affine_pencil(subparsers) -> None:
    p = subparsers.add_parser(
        'reciprocal-affine-pencil',
        help='Complete classical search on a chosen reciprocal-affine pencil.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.reciprocal_affine_pencil.main.")
    p.set_defaults(func=command_reciprocal_affine_pencil)


def command_reciprocal_affine_pencil(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.reciprocal_affine_pencil import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/reciprocal_affine_pencil.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_reciprocal_trace_flats(subparsers) -> None:
    p = subparsers.add_parser(
        'reciprocal-trace-flats',
        help='Scalar-normalized accepted flats for the native reciprocal-trace task.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.reciprocal_trace_flats.main.")
    p.set_defaults(func=command_reciprocal_trace_flats)


def command_reciprocal_trace_flats(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.reciprocal_trace_flats import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/reciprocal_trace_flats.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_reciprocal_trace_source_access(subparsers) -> None:
    p = subparsers.add_parser(
        'reciprocal-trace-source-access',
        help='Classical Fourier-source access via known binary elliptic point counting.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.reciprocal_trace_source_access.main.")
    p.set_defaults(func=command_reciprocal_trace_source_access)


def command_reciprocal_trace_source_access(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.reciprocal_trace_source_access import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/reciprocal_trace_source_access.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rectangular_character_sampler(subparsers) -> None:
    p = subparsers.add_parser(
        'rectangular-character-sampler',
        help='Classical QCT basis-column sampling via the known rim-hook correspondence.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rectangular_character_sampler.main.")
    p.set_defaults(func=command_rectangular_character_sampler)


def command_rectangular_character_sampler(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rectangular_character_sampler import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rectangular_character_sampler.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_recursive_jet_recovery(subparsers) -> None:
    p = subparsers.add_parser(
        'recursive-jet-recovery',
        help='Public section composition and whole-recursion resource contracts.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.recursive_jet_recovery.main.")
    p.set_defaults(func=command_recursive_jet_recovery)


def command_recursive_jet_recovery(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.recursive_jet_recovery import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/recursive_jet_recovery.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_relative_gibbs_worldline(subparsers) -> None:
    p = subparsers.add_parser(
        'relative-gibbs-worldline',
        help='Matched classical sampling audit for the relative-decoding spin-chain target.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.relative_gibbs_worldline.main.")
    p.set_defaults(func=command_relative_gibbs_worldline)


def command_relative_gibbs_worldline(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.relative_gibbs_worldline import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/relative_gibbs_worldline.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_right_abelian_induced_source(subparsers) -> None:
    p = subparsers.add_parser(
        'right-abelian-induced-source',
        help='Noncentral right-fiber Fourier source and a larger-scope Lie witness.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.right_abelian_induced_source.main.")
    p.set_defaults(func=command_right_abelian_induced_source)


def command_right_abelian_induced_source(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.right_abelian_induced_source import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/right_abelian_induced_source.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_scalar_fermat_solver(subparsers) -> None:
    p = subparsers.add_parser(
        'scalar-fermat-solver',
        help='Verified scalar Fermat witnesses for public Rees moment designs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.scalar_fermat_solver.main.")
    p.set_defaults(func=command_scalar_fermat_solver)


def command_scalar_fermat_solver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.scalar_fermat_solver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/scalar_fermat_solver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_singer_residual_hardness(subparsers) -> None:
    p = subparsers.add_parser(
        'singer-residual-hardness',
        help='Singer hidden-shift access audit: reconstruct geometry, expose residual DLog.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.singer_residual_hardness.main.")
    p.set_defaults(func=command_singer_residual_hardness)


def command_singer_residual_hardness(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.singer_residual_hardness import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/singer_residual_hardness.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_singer_shor_access_closure(subparsers) -> None:
    p = subparsers.add_parser(
        'singer-shor-access-closure',
        help='Known-solver closure of public-field Singer membership shifts.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.singer_shor_access_closure.main.")
    p.set_defaults(func=command_singer_shor_access_closure)


def command_singer_shor_access_closure(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.singer_shor_access_closure import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/singer_shor_access_closure.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_state_hsp_dhsp_scope(subparsers) -> None:
    p = subparsers.add_parser(
        'state-hsp-dhsp-scope',
        help='StateHSP literature applicability audit for the existing DHSP source.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.state_hsp_dhsp_scope.main.")
    p.set_defaults(func=command_state_hsp_dhsp_scope)


def command_state_hsp_dhsp_scope(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.state_hsp_dhsp_scope import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/state_hsp_dhsp_scope.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_state_isomorphism_transfer(subparsers) -> None:
    p = subparsers.add_parser(
        'state-isomorphism-transfer',
        help='Evidence-gated circuit-state-isomorphism transfer to native hidden shift.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.state_isomorphism_transfer.main.")
    p.set_defaults(func=command_state_isomorphism_transfer)


def command_state_isomorphism_transfer(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.state_isomorphism_transfer import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/state_isomorphism_transfer.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_structured_edcp_upstream_mixing(subparsers) -> None:
    p = subparsers.add_parser(
        'structured-edcp-upstream-mixing',
        help='Upstream mixing, exact negacyclic carry lifts, and forward source repair for Structured EDCP.',
    )
    p.add_argument("--write", action="store_true", help="Write report artifact.")
    p.set_defaults(func=command_structured_edcp_upstream_mixing)


def command_structured_edcp_upstream_mixing(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.structured_edcp_upstream_mixing import build_analytic_scaling_table as _read_fn, write_structured_edcp_upstream_mixing_report as _write_fn
    payload = _write_fn() if args.write else _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_symbolic_scalar_phase_erasure(subparsers) -> None:
    p = subparsers.add_parser(
        'symbolic-scalar-phase-erasure',
        help='Sparse symbolic-scalar phase-erasure adapter and certified class-descent controller.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.symbolic_scalar_phase_erasure.main.")
    p.set_defaults(func=command_symbolic_scalar_phase_erasure)


def command_symbolic_scalar_phase_erasure(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.symbolic_scalar_phase_erasure import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/symbolic_scalar_phase_erasure.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_tensor_train_pgroup_stabilizer(subparsers) -> None:
    p = subparsers.add_parser(
        'tensor-train-pgroup-stabilizer',
        help='Exact, scoped classical stabilizers of explicit finite-field tensor trains.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.tensor_train_pgroup_stabilizer.main.")
    p.set_defaults(func=command_tensor_train_pgroup_stabilizer)


def command_tensor_train_pgroup_stabilizer(args: argparse.Namespace) -> int:
    from theorems.tensor_train_pgroup_stabilizer import main as _mod_main
    try:
        rc = _mod_main(list(args.extra_args))
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    return 0 if rc is None else int(rc)


def add_ternary_adaptive_shell(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-adaptive-shell',
        help='Target-adaptive native shell enumeration with exact simplex/projector cuts.',
    )
    p.set_defaults(func=command_ternary_adaptive_shell)


def command_ternary_adaptive_shell(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_adaptive_shell import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_affine_line_extractor(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-affine-line-extractor',
        help='Clean native affine-line extractor and exact random-label coverage gate.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_affine_line_extractor.main.")
    p.set_defaults(func=command_ternary_affine_line_extractor)


def command_ternary_affine_line_extractor(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_affine_line_extractor import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_affine_line_extractor.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_batch_fiber_compiler(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-batch-fiber-compiler',
        help='Balanced native low-frequency fibers and a COSTED batch extractor reference.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_batch_fiber_compiler.main.")
    p.set_defaults(func=command_ternary_batch_fiber_compiler)


def command_ternary_batch_fiber_compiler(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_batch_fiber_compiler import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_batch_fiber_compiler.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_blind_product_gate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-blind-product-gate',
        help='Label-independent product POVM copy gate, including opposite secrets.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_blind_product_gate.main.")
    p.set_defaults(func=command_ternary_blind_product_gate)


def command_ternary_blind_product_gate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_blind_product_gate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_blind_product_gate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_bpqm_block(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-bpqm-block',
        help='Extrinsic ternary tree schedules, exact erasure maps, and coherent DAG lowering.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_bpqm_block.main.")
    p.set_defaults(func=command_ternary_bpqm_block)


def command_ternary_bpqm_block(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_bpqm_block import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_bpqm_block.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_bpqm_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-bpqm-certificate',
        help='One-sided physical degradation certificates for signed ternary BPQM.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_bpqm_certificate.main.")
    p.set_defaults(func=command_ternary_bpqm_certificate)


def command_ternary_bpqm_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_bpqm_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_bpqm_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_carry_packets(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-carry-packets',
        help='Native odd-level cyclotomic kernel packets, not IID phase-state outputs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_carry_packets.main.")
    p.set_defaults(func=command_ternary_carry_packets)


def command_ternary_carry_packets(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_carry_packets import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_carry_packets.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_character_cyclic_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-character-cyclic-decoder',
        help='Finite cyclic Fourier-positivity repair of the native character SDP.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_character_cyclic_decoder.main.")
    p.set_defaults(func=command_ternary_character_cyclic_decoder)


def command_ternary_character_cyclic_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_character_cyclic_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_character_cyclic_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_character_cyclic_gap_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-character-cyclic-gap-certificate',
        help='Exact finite gaps after ALL represented complete cyclic positivity cuts.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_character_cyclic_gap_certificate.main.")
    p.set_defaults(func=command_ternary_character_cyclic_gap_certificate)


def command_ternary_character_cyclic_gap_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_character_cyclic_gap_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_character_cyclic_gap_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_character_joint_plane(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-character-joint-plane',
        help='Exact nine-sector joint-law probes on represented order-three planes.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_character_joint_plane.main.")
    p.set_defaults(func=command_ternary_character_joint_plane)


def command_ternary_character_joint_plane(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_character_joint_plane import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_character_joint_plane.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_character_sdp_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-character-sdp-decoder',
        help='A secret-blind SDP/rounding attempt for actual native covariant records.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_character_sdp_decoder.main.")
    p.set_defaults(func=command_ternary_character_sdp_decoder)


def command_ternary_character_sdp_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_character_sdp_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_character_sdp_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_character_sdp_gap_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-character-sdp-gap-certificate',
        help='Exact finite non-tightness certificates for the native character SDP.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_character_sdp_gap_certificate.main.")
    p.set_defaults(func=command_ternary_character_sdp_gap_certificate)


def command_ternary_character_sdp_gap_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_character_sdp_gap_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_character_sdp_gap_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_character_synchronization(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-character-synchronization',
        help='Exact native character-consistency audit for sparse Bochner relaxations.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_character_synchronization.main.")
    p.set_defaults(func=command_ternary_character_synchronization)


def command_ternary_character_synchronization(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_character_synchronization import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_character_synchronization.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_classical_sampling(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-classical-sampling',
        help='Matched UniGen baseline for the ORIGINAL sparse ternary affine-exclusion CSP.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_classical_sampling.main.")
    p.set_defaults(func=command_ternary_classical_sampling)


def command_ternary_classical_sampling(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_classical_sampling import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_classical_sampling.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_coherent_edge_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-coherent-edge-receiver',
        help='Native full-label coherent-edge least-trit receiver, with charged search.',
    )
    p.set_defaults(func=command_ternary_coherent_edge_receiver)


def command_ternary_coherent_edge_receiver(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_coherent_edge_receiver import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_coherent_reliability(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-coherent-reliability',
        help='Exact ternary message circuits and a division-free CORDIC rotation contract.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_coherent_reliability.main.")
    p.set_defaults(func=command_ternary_coherent_reliability)


def command_ternary_coherent_reliability(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_coherent_reliability import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_coherent_reliability.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_collective_character_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-collective-character-receiver',
        help='Costed collective frequency evaluation with exact character feedforward.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_collective_character_receiver.main.")
    p.set_defaults(func=command_ternary_collective_character_receiver)


def command_ternary_collective_character_receiver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_collective_character_receiver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_collective_character_receiver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_coloring_bpqm(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-coloring-bpqm',
        help='A natural ternary BPQM-to-coloring hypothesis with singular-source checks.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_coloring_bpqm.main.")
    p.set_defaults(func=command_ternary_coloring_bpqm)


def command_ternary_coloring_bpqm(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_coloring_bpqm import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_coloring_bpqm.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_conditioned_sampling(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-conditioned-sampling',
        help='Rank-conditioned rejection and count-window ternary isolation sampling.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_conditioned_sampling.main.")
    p.set_defaults(func=command_ternary_conditioned_sampling)


def command_ternary_conditioned_sampling(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_conditioned_sampling import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_conditioned_sampling.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_continuous_loop_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-continuous-loop-certificate',
        help='Exact torus sum-of-squares search for the actual two-layer self loops.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_continuous_loop_certificate.main.")
    p.set_defaults(func=command_ternary_continuous_loop_certificate)


def command_ternary_continuous_loop_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_continuous_loop_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_continuous_loop_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_cordic_step(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-cordic-step',
        help='Actual reversible variable-weight CORDIC decisions, updates and rotations.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_cordic_step.main.")
    p.set_defaults(func=command_ternary_cordic_step)


def command_ternary_cordic_step(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_cordic_step import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_cordic_step.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_correlated_packet_acquisition(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-correlated-packet-acquisition',
        help='Original-native acquisition of correlated carry packets.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_correlated_packet_acquisition.main.")
    p.set_defaults(func=command_ternary_correlated_packet_acquisition)


def command_ternary_correlated_packet_acquisition(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_correlated_packet_acquisition import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_correlated_packet_acquisition.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_cubic_program_factory(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-cubic-program-factory',
        help='Unmatched one-use native cubic-to-quadratic phase program factory.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_cubic_program_factory.main.")
    p.set_defaults(func=command_ternary_cubic_program_factory)


def command_ternary_cubic_program_factory(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_cubic_program_factory import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_cubic_program_factory.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_decoded_sampler(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-decoded-sampler',
        help='Unconditional q-ary decoder-to-product-coset sampling with actual BPQM gates.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_decoded_sampler.main.")
    p.set_defaults(func=command_ternary_decoded_sampler)


def command_ternary_decoded_sampler(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_decoded_sampler import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_decoded_sampler.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_decoder_filter(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-decoder-filter',
        help='Executed finite-state audit of the published ternary decoder-to-filter reduction.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_decoder_filter.main.")
    p.set_defaults(func=command_ternary_decoder_filter)


def command_ternary_decoder_filter(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_decoder_filter import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_decoder_filter.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_event_triangles(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-event-triangles',
        help='Exact Boolean-event triangle separation of native pair moments.',
    )
    p.set_defaults(func=command_ternary_event_triangles)


def command_ternary_event_triangles(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_event_triangles import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_flat_character_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-flat-character-certificate',
        help='Exact finite-group flat certificate and conditional classical extraction.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_flat_character_certificate.main.")
    p.set_defaults(func=command_ternary_flat_character_certificate)


def command_ternary_flat_character_certificate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_flat_character_certificate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_flat_character_certificate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_fourier_information(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-fourier-information',
        help='Source-aware information cost of local Fourier reads of ridge outputs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_fourier_information.main.")
    p.set_defaults(func=command_ternary_fourier_information)


def command_ternary_fourier_information(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_fourier_information import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_fourier_information.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_full_record_cvp(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-full-record-cvp',
        help='Full-record Euclidean native decoder with exact public lattice proposals.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_full_record_cvp.main.")
    p.set_defaults(func=command_ternary_full_record_cvp)


def command_ternary_full_record_cvp(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_full_record_cvp import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_full_record_cvp.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_gaussian_drive(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-gaussian-drive',
        help='Costed Gaussian-endpoint sparse drive, not a hidden-secret decoder.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_gaussian_drive.main.")
    p.set_defaults(func=command_ternary_gaussian_drive)


def command_ternary_gaussian_drive(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_gaussian_drive import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_gaussian_drive.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_graph_reduction(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-graph-reduction',
        help='Graph-coloring test of two-fold ternary decoding and edge subdivision.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_graph_reduction.main.")
    p.set_defaults(func=command_ternary_graph_reduction)


def command_ternary_graph_reduction(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_graph_reduction import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_graph_reduction.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_hot_phase_mixer(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-hot-phase-mixer',
        help='Actual hot phase/mixer fiber search and one-round native population law.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_hot_phase_mixer.main.")
    p.set_defaults(func=command_ternary_hot_phase_mixer)


def command_ternary_hot_phase_mixer(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_hot_phase_mixer import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_hot_phase_mixer.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_incidence_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-incidence-decoder',
        help='Native line source and a final-field incidence decoder.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_incidence_decoder.main.")
    p.set_defaults(func=command_ternary_incidence_decoder)


def command_ternary_incidence_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_incidence_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_incidence_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_joint_realizability(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-joint-realizability',
        help='Bounded joint local-marginal/PSD audit of an original native prefix.',
    )
    p.set_defaults(func=command_ternary_joint_realizability)


def command_ternary_joint_realizability(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_joint_realizability import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_likelihood_gate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-likelihood-gate',
        help='Exact orthogonal likelihoods of native ternary MUB measurement records.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_likelihood_gate.main.")
    p.set_defaults(func=command_ternary_likelihood_gate)


def command_ternary_likelihood_gate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_likelihood_gate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_likelihood_gate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_local_marginals(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-local-marginals',
        help='Exact three-block realizability probes of a certified native PSD gap.',
    )
    p.set_defaults(func=command_ternary_local_marginals)


def command_ternary_local_marginals(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_local_marginals import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_moment_psd(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-moment-psd',
        help='Exact native moment positivity and bounded, proof-carrying quadratic cuts.',
    )
    p.set_defaults(func=command_ternary_moment_psd)


def command_ternary_moment_psd(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_moment_psd import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_moment_psd_mixtures(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-moment-psd-mixtures',
        help='Exact facial reduction and convex-mixture probes of native moment gaps.',
    )
    p.set_defaults(func=command_ternary_moment_psd_mixtures)


def command_ternary_moment_psd_mixtures(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_moment_psd_mixtures import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_native_block_walk(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-native-block-walk',
        help='Costed native block heat-bath sampler and exact local-move falsifiers.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_native_block_walk.main.")
    p.set_defaults(func=command_ternary_native_block_walk)


def command_ternary_native_block_walk(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_native_block_walk import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_native_block_walk.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_native_cvp_reduction(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-native-cvp-reduction',
        help='Source-specific near-exact Euclidean CVP reduction for measured native data.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_native_cvp_reduction.main.")
    p.set_defaults(func=command_ternary_native_cvp_reduction)


def command_ternary_native_cvp_reduction(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_native_cvp_reduction import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_native_cvp_reduction.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_native_dual_separation(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-native-dual-separation',
        help='Exact dual certificates for coupled native prefix infeasibility.',
    )
    p.set_defaults(func=command_ternary_native_dual_separation)


def command_ternary_native_dual_separation(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_native_dual_separation import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_native_phase_identity(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-native-phase-identity',
        help='Compact growing-depth native phase merges and randomized identity tests.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_native_phase_identity.main.")
    p.set_defaults(func=command_ternary_native_phase_identity)


def command_ternary_native_phase_identity(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_native_phase_identity import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_native_phase_identity.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_native_spectral_access(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-native-spectral-access',
        help='Source-native access audit for proposed secret-phase spectral generators.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_native_spectral_access.main.")
    p.set_defaults(func=command_ternary_native_spectral_access)


def command_ternary_native_spectral_access(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_native_spectral_access import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_native_spectral_access.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_noise_degradation(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-noise-degradation',
        help='Conditional noisy-linear-to-native classical transcript reduction.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_noise_degradation.main.")
    p.set_defaults(func=command_ternary_noise_degradation)


def command_ternary_noise_degradation(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_noise_degradation import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_noise_degradation.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_nonlinear_cycle_compiler(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-nonlinear-cycle-compiler',
        help='Canonical three-cycle coordinates erase the original index without ranks.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_nonlinear_cycle_compiler.main.")
    p.set_defaults(func=command_ternary_nonlinear_cycle_compiler)


def command_ternary_nonlinear_cycle_compiler(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_nonlinear_cycle_compiler import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_nonlinear_cycle_compiler.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_observable_moment_lift(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-observable-moment-lift',
        help='Exact higher-rank falsifier and observable-basis repair for native moments.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_observable_moment_lift.main.")
    p.set_defaults(func=command_ternary_observable_moment_lift)


def command_ternary_observable_moment_lift(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_observable_moment_lift import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_observable_moment_lift.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_packet_line_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-packet-line-receiver',
        help='Exact all-translation affine-line gate for one-use native cubic packets.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_packet_line_receiver.main.")
    p.set_defaults(func=command_ternary_packet_line_receiver)


def command_ternary_packet_line_receiver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_packet_line_receiver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_packet_line_receiver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_packet_pauli_gate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-packet-pauli-gate',
        help='Conditional native packet Pauli visibility, not a general receiver no-go.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_packet_pauli_gate.main.")
    p.set_defaults(func=command_ternary_packet_pauli_gate)


def command_ternary_packet_pauli_gate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_packet_pauli_gate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_packet_pauli_gate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_pair_conditioning(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-pair-conditioning',
        help='Local source conditioning before coherent quotient decoding.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_pair_conditioning.main.")
    p.set_defaults(func=command_ternary_pair_conditioning)


def command_ternary_pair_conditioning(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_pair_conditioning import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_pair_conditioning.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_phase_depth(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-phase-depth',
        help='Exact growing-depth ternary native phase derivatives and visibility gates.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_phase_depth.main.")
    p.set_defaults(func=command_ternary_phase_depth)


def command_ternary_phase_depth(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_phase_depth import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_phase_depth.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_phase_feedback(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-phase-feedback',
        help='Causal public-phase feedback compiler and costed fixed-trine emulation.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_phase_feedback.main.")
    p.set_defaults(func=command_ternary_phase_feedback)


def command_ternary_phase_feedback(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_phase_feedback import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_phase_feedback.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_phase_qubit_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-phase-qubit-decoder',
        help='Copy-only F3 phase-qubit base decoder with actual anti-trine readout.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_phase_qubit_decoder.main.")
    p.set_defaults(func=command_ternary_phase_qubit_decoder)


def command_ternary_phase_qubit_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_phase_qubit_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_phase_qubit_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_pointed_triples(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-pointed-triples',
        help='Nonlinear native pointed three-witness construction and cover interface.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_pointed_triples.main.")
    p.set_defaults(func=command_ternary_pointed_triples)


def command_ternary_pointed_triples(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_pointed_triples import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_pointed_triples.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_prefix_integrality(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-prefix-integrality',
        help='Exact primal certificates for native prefix relaxations and integrality gaps.',
    )
    p.set_defaults(func=command_ternary_prefix_integrality)


def command_ternary_prefix_integrality(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_prefix_integrality import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_prefix_modular(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-prefix-modular',
        help='Exact modulo-two shadows of actual native integer-prefix continuations.',
    )
    p.set_defaults(func=command_ternary_prefix_modular)


def command_ternary_prefix_modular(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_prefix_modular import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_prefix_moments(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-prefix-moments',
        help='Exact pairwise native moments conditioned on all assigned prefix equations.',
    )
    p.set_defaults(func=command_ternary_prefix_moments)


def command_ternary_prefix_moments(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_prefix_moments import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_prefix_schmidt(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-prefix-schmidt',
        help='Native prefix-measurement Schmidt spectrum and source-weighted MPS audit.',
    )
    p.set_defaults(func=command_ternary_prefix_schmidt)


def command_ternary_prefix_schmidt(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_prefix_schmidt import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_product_trine(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-product-trine',
        help='Physical product-trine receivers and a costed joint classical baseline.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_product_trine.main.")
    p.set_defaults(func=command_ternary_product_trine)


def command_ternary_product_trine(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_product_trine import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_product_trine.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_proper_marginal_gap(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-proper-marginal-gap',
        help='Compressed exact proper-marginal/pair-PSD representation falsifiers.',
    )
    p.set_defaults(func=command_ternary_proper_marginal_gap)


def command_ternary_proper_marginal_gap(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_proper_marginal_gap import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_psd_support_lift(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-psd-support-lift',
        help='Lift finite-hull SOS separators to exact support tests of native moments.',
    )
    p.set_defaults(func=command_ternary_psd_support_lift)


def command_ternary_psd_support_lift(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_psd_support_lift import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_quadratic_program_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-quadratic-program-receiver',
        help='One-use isotropic-line receiver for supplied quadratic phase programs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_quadratic_program_receiver.main.")
    p.set_defaults(func=command_ternary_quadratic_program_receiver)


def command_ternary_quadratic_program_receiver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_quadratic_program_receiver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_quadratic_program_receiver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_quotient_cvp(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-quotient-cvp',
        help='Exact elimination of orthogonal code-zero directions; bounded active search.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_quotient_cvp.main.")
    p.set_defaults(func=command_ternary_quotient_cvp)


def command_ternary_quotient_cvp(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_quotient_cvp import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_quotient_cvp.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_quotient_cvp_certifier(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-quotient-cvp-certifier',
        help='Complete exact sphere search on the compiled periodic objective, or UNKNOWN.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_quotient_cvp_certifier.main.")
    p.set_defaults(func=command_ternary_quotient_cvp_certifier)


def command_ternary_quotient_cvp_certifier(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_quotient_cvp_certifier import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_quotient_cvp_certifier.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_quotient_decoder(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-quotient-decoder',
        help='Certified degree-D quotient decoder for ternary binary-error equations.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_quotient_decoder.main.")
    p.set_defaults(func=command_ternary_quotient_decoder)


def command_ternary_quotient_decoder(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_quotient_decoder import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_quotient_decoder.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_repair_catalog(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-repair-catalog',
        help='Fixed public repair catalogs: exact decoders and collision-mass falsifiers.',
    )
    p.set_defaults(func=command_ternary_repair_catalog)


def command_ternary_repair_catalog(args: argparse.Namespace) -> int:
    import dataclasses as _dc
    from theorems.ternary_repair_catalog import build_report as _read_fn
    payload = _read_fn()
    if _dc.is_dataclass(payload):
        payload = _dc.asdict(payload)
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    return 0


def add_ternary_residual_fiber_cooling(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-residual-fiber-cooling',
        help='Residual-aware native Gibbs parents: actual moves and cold warm-start test.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_residual_fiber_cooling.main.")
    p.set_defaults(func=command_ternary_residual_fiber_cooling)


def command_ternary_residual_fiber_cooling(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_residual_fiber_cooling import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_residual_fiber_cooling.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_ridge_cancellation(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-ridge-cancellation',
        help='Depth-independent low-ridge cancellation on real native phase programs.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_ridge_cancellation.main.")
    p.set_defaults(func=command_ternary_ridge_cancellation)


def command_ternary_ridge_cancellation(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_ridge_cancellation import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_ridge_cancellation.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_schur_closure(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-schur-closure',
        help='Costed higher native Schur admission and projective saturation gates.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_schur_closure.main.")
    p.set_defaults(func=command_ternary_schur_closure)


def command_ternary_schur_closure(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_schur_closure import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_schur_closure.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_schur_retention_bound(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-schur-retention-bound',
        help='Known product-Singleton bounds applied to native adaptive phase restrictions.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_schur_retention_bound.main.")
    p.set_defaults(func=command_ternary_schur_retention_bound)


def command_ternary_schur_retention_bound(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_schur_retention_bound import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_schur_retention_bound.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_schur_tensor(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-schur-tensor',
        help='Factored native level3 carry tensor and weighted Schur restriction gate.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_schur_tensor.main.")
    p.set_defaults(func=command_ternary_schur_tensor)


def command_ternary_schur_tensor(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_schur_tensor import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_schur_tensor.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_sequential_spectral_extraction(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-sequential-spectral-extraction',
        help='Exact sequential spectral moment extraction under supplied-model premises.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_sequential_spectral_extraction.main.")
    p.set_defaults(func=command_ternary_sequential_spectral_extraction)


def command_ternary_sequential_spectral_extraction(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_sequential_spectral_extraction import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_sequential_spectral_extraction.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_shallow_kernel_cycle(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-shallow-kernel-cycle',
        help='Known shallow sieve as a polynomial nonlinear cycle; exact unseen-prefix gate.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_shallow_kernel_cycle.main.")
    p.set_defaults(func=command_ternary_shallow_kernel_cycle)


def command_ternary_shallow_kernel_cycle(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_shallow_kernel_cycle import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_shallow_kernel_cycle.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_single_layer_fourier_gate(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-single-layer-fourier-gate',
        help='Native offset-energy obstruction for ONE word-diagonal/Fourier layer.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_single_layer_fourier_gate.main.")
    p.set_defaults(func=command_ternary_single_layer_fourier_gate)


def command_ternary_single_layer_fourier_gate(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_single_layer_fourier_gate import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_single_layer_fourier_gate.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_soft_fiber_cooling(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-soft-fiber-cooling',
        help='Actual soft-fiber heat-bath parents and a state-specific cooling bound.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_soft_fiber_cooling.main.")
    p.set_defaults(func=command_ternary_soft_fiber_cooling)


def command_ternary_soft_fiber_cooling(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_soft_fiber_cooling import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_soft_fiber_cooling.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_sparse_reduction(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-sparse-reduction',
        help='Solution-preserving ternary addition gadgets do not preserve decodability.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_sparse_reduction.main.")
    p.set_defaults(func=command_ternary_sparse_reduction)


def command_ternary_sparse_reduction(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_sparse_reduction import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_sparse_reduction.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_syndrome_correction(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-syndrome-correction',
        help='Decisive test of nonlinear syndrome correction in the actual ternary filter.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_syndrome_correction.main.")
    p.set_defaults(func=command_ternary_syndrome_correction)


def command_ternary_syndrome_correction(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_syndrome_correction import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_syndrome_correction.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_syndrome_phase_compiler(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-syndrome-phase-compiler',
        help='Constructive removal of initial polynomial frequency chirps for least trit.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_syndrome_phase_compiler.main.")
    p.set_defaults(func=command_ternary_syndrome_phase_compiler)


def command_ternary_syndrome_phase_compiler(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_syndrome_phase_compiler import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_syndrome_phase_compiler.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_tilted_type(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-tilted-type',
        help='Biased ternary phase decoding and a charged prescribed-type transfer.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_tilted_type.main.")
    p.set_defaults(func=command_ternary_tilted_type)


def command_ternary_tilted_type(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_tilted_type import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_tilted_type.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_translation_stability(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-translation-stability',
        help='Full-root translation rounding: a topology falsifier and a pair repair.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_translation_stability.main.")
    p.set_defaults(func=command_ternary_translation_stability)


def command_ternary_translation_stability(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_translation_stability import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_translation_stability.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_two_layer_path_transfer(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-two-layer-path-transfer',
        help='Exact full-root two-layer population interference without a native word cube.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_two_layer_path_transfer.main.")
    p.set_defaults(func=command_ternary_two_layer_path_transfer)


def command_ternary_two_layer_path_transfer(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_two_layer_path_transfer import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_two_layer_path_transfer.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ternary_type_transfer(subparsers) -> None:
    p = subparsers.add_parser(
        'ternary-type-transfer',
        help='Exact-type constraints: quotient obstruction and charged sampling transfer.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ternary_type_transfer.main.")
    p.set_defaults(func=command_ternary_type_transfer)


def command_ternary_type_transfer(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ternary_type_transfer import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ternary_type_transfer.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_twisted_relative_recursion(subparsers) -> None:
    p = subparsers.add_parser(
        'twisted-relative-recursion',
        help='Relative scalar-center character-normalizer quotient, quadratic-phase relative abelian base, character-attached weigh...',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.twisted_relative_recursion.main.")
    p.set_defaults(func=command_twisted_relative_recursion)


def command_twisted_relative_recursion(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.twisted_relative_recursion import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/twisted_relative_recursion.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_universal_lazard_words(subparsers) -> None:
    p = subparsers.add_parser(
        'universal-lazard-words',
        help='Exact public inverse-BCH word compilation at any fixed class c<p.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.universal_lazard_words.main.")
    p.set_defaults(func=command_universal_lazard_words)


def command_universal_lazard_words(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.universal_lazard_words import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/universal_lazard_words.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_ut4_affine_phase_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'ut4-affine-phase-receiver',
        help='Finite UT4 controls for the affine-support phase-erasure proposal.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.ut4_affine_phase_receiver.main.")
    p.set_defaults(func=command_ut4_affine_phase_receiver)


def command_ut4_affine_phase_receiver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.ut4_affine_phase_receiver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/ut4_affine_phase_receiver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_vector_centre_state_hsp_receiver(subparsers) -> None:
    p = subparsers.add_parser(
        'vector-centre-state-hsp-receiver',
        help='Heterogeneous zero-sum block receiver for vector-centre F3 StateHSP.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.vector_centre_state_hsp_receiver.main.")
    p.set_defaults(func=command_vector_centre_state_hsp_receiver)


def command_vector_centre_state_hsp_receiver(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.vector_centre_state_hsp_receiver import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/vector_centre_state_hsp_receiver.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_weighted_two_erasure_cascade(subparsers) -> None:
    p = subparsers.add_parser(
        'weighted-two-erasure-cascade',
        help='Bezout exponent-reduced fixed-degree SDE solver and two-stage weighted-to-ordinary phase-erasure cascade.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.weighted_two_erasure_cascade.main.")
    p.set_defaults(func=command_weighted_two_erasure_cascade)


def command_weighted_two_erasure_cascade(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.weighted_two_erasure_cascade import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/weighted_two_erasure_cascade.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_induced_resource_certificate(subparsers) -> None:
    p = subparsers.add_parser(
        'induced-resource-certificate',
        help='Conditional fixed-class resource schedule for the induced-source route.',
    )
    p.add_argument('--write', action='store_true', help='Write research/reductions/induced_resource_certificate.json.')
    p.set_defaults(func=command_induced_resource_certificate)


def command_induced_resource_certificate(args: argparse.Namespace) -> int:
    import json as _json
    from pathlib import Path as _Path
    from theorems.induced_resource_certificate import induced_resource_certificate, report
    reports = [
        report(
            induced_resource_certificate(
                p=p,
                ambient_class=9,
                normal_class=4,
                quotient_width=2,
                a_width=7,
                ideal_width=10,
                support_model=model,
            )
        )
        for p in (43, 2**127 - 1)
        for model in ("induced_support", "generic")
    ]
    result = {
        "scope": "conditional single transverse-image call at the strict c9/k4 witness dimensions",
        "reports": reports,
    }
    if getattr(args, "write", False):
        path = _Path(__file__).resolve().parents[2] / "research/reductions/induced_resource_certificate.json"
        path.write_text(_json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(_json.dumps(result, indent=2, sort_keys=True))
    return 0


def add_cubic_degree_reduction(subparsers) -> None:
    p = subparsers.add_parser(
        'cubic-degree-reduction',
        help='Cubic degree-reduction finite-control audit.',
    )
    p.add_argument('--output', type=Path, default=None, help='Optional JSON output path (defaults to module REPORT).')
    p.set_defaults(func=command_cubic_degree_reduction)


def command_cubic_degree_reduction(args: argparse.Namespace) -> int:
    import json as _json
    from theorems.cubic_degree_reduction import REPORT, run_audit
    report = run_audit()
    out = args.output if args.output is not None else REPORT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(_json.dumps({
        "report": str(out),
        "native_statuses": [row["status"] for row in report["native_cases"]],
        "n64_local_failures": sum(row["status"] != "ACCEPTED_FLAT" for row in report["n64_local_flats"]),
        "n64_expanded_failures": report["n64_expanded_local_campaign"]["flat_failures"],
        "beyond_64bit_controls": [
            {"bits": c["bits"], "blocks_tested": c["blocks_tested"], "failures": c["flat_failures"]}
            for c in report["beyond_64bit_local_controls"]
        ],
    }))
    return 0


def add_cubic_flat_polarization(subparsers) -> None:
    p = subparsers.add_parser(
        'cubic-flat-polarization',
        help='Cubic flat-polarization finite-control audit.',
    )
    p.add_argument('--output', type=Path, default=None, help='Optional JSON output path (defaults to module REPORT).')
    p.set_defaults(func=command_cubic_flat_polarization)


def command_cubic_flat_polarization(args: argparse.Namespace) -> int:
    import json as _json
    from theorems.cubic_flat_polarization import REPORT, run_audit
    report = run_audit()
    out = args.output if args.output is not None else REPORT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(_json.dumps({"report": str(out), "local_n64_failures": report["larger_local_control"]["flat_failures"]}))
    return 0


def add_cubic_rs_affine_flats(subparsers) -> None:
    p = subparsers.add_parser(
        'cubic-rs-affine-flats',
        help='Cubic Reed-Solomon affine-flat countercheck audit.',
    )
    p.add_argument('--output', type=Path, default=None, help='Optional JSON output path (defaults to module REPORT).')
    p.set_defaults(func=command_cubic_rs_affine_flats)


def command_cubic_rs_affine_flats(args: argparse.Namespace) -> int:
    import json as _json
    from theorems.cubic_rs_affine_flats import REPORT, run_audit
    report = run_audit()
    out = args.output if args.output is not None else REPORT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(_json.dumps({"report": str(out), "statuses": [case["status"] for case in report["cases"]]}))
    return 0


def add_induced_cocycle_formula(subparsers) -> None:
    p = subparsers.add_parser(
        'induced-cocycle-formula',
        help='Universal commuting-adjoint induced cocycle coefficient certificates (classes 1..7).',
    )
    p.add_argument('--write', action='store_true', help='Write research/reductions/induced_cocycle_formula.json.')
    p.set_defaults(func=command_induced_cocycle_formula)


def command_induced_cocycle_formula(args: argparse.Namespace) -> int:
    import json as _json
    from pathlib import Path as _Path
    from theorems.induced_cocycle_formula import certificate_report
    result = {
        "scope": "universal coefficient identities, not finite-source samples or a receiver",
        "reports": [certificate_report(k) for k in range(1, 8)],
    }
    if getattr(args, "write", False):
        path = _Path(__file__).resolve().parents[2] / "research/reductions/induced_cocycle_formula.json"
        path.write_text(_json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(path)
    for row in result["reports"]:
        print(_json.dumps({key: row[key] for key in ("class_bound", "universal_operator_terms", "universal_word_terms")}))
    return 0


def add_metabelian_induced_phase(subparsers) -> None:
    p = subparsers.add_parser(
        'metabelian-induced-phase',
        help='Public coefficient compiler diagnostics for metabelian induced phases.',
    )
    p.add_argument('--write', action='store_true', help='Write research/reductions/metabelian_induced_phase.json.')
    p.set_defaults(func=command_metabelian_induced_phase)


def command_metabelian_induced_phase(args: argparse.Namespace) -> int:
    import json as _json
    from pathlib import Path as _Path
    from theorems.metabelian_induced_phase import diagnostic_report
    report = diagnostic_report()
    if getattr(args, "write", False):
        path = _Path(__file__).resolve().parents[2] / "research/reductions/metabelian_induced_phase.json"
        path.write_text(_json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(path)
    print(_json.dumps(report, indent=2))
    return 0


def add_norm_sampler_clock(subparsers) -> None:
    p = subparsers.add_parser(
        'norm-sampler-clock',
        help='Scoped clock falsifier and conditional counting report for norm sampling.',
    )
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true', help='Write the norm sampler clock report.')
    mode.add_argument('--check', action='store_true', help='Verify the committed report matches freshly computed data.')
    p.set_defaults(func=command_norm_sampler_clock)


def command_norm_sampler_clock(args: argparse.Namespace) -> int:
    import json as _json
    from theorems.norm_sampler_clock import REPORT, _json_value, make_report
    data = make_report()
    encoded = _json.dumps(data, sort_keys=True, indent=2, default=_json_value) + "\n"
    if args.write:
        REPORT.write_text(encoded, encoding="utf-8")
    elif REPORT.read_text(encoding="utf-8") != encoded:
        raise SystemExit("report mismatch")
    print(_json.dumps({
        "status": "PASS",
        "report": str(REPORT),
        "forecasts": len(data["fixed_field_forecasts"]),
        "prefix_controls": len(data["prefix_count_countercontrols"]),
        "quantum_advantage": False,
    }))
    return 0

