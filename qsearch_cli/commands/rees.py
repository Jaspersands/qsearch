"""Conditional Rees source resource certificates, never quantum executions."""

import json
import argparse
from fractions import Fraction


def add_subspace_source(subparsers):
    parser = subparsers.add_parser(
        "subspace-source", help="Audit copies-only flat-subspace source resources")
    parser.add_argument("--mixed-spectrum", action="store_true",
                        help="Replay known-spectrum controls for the proposed low-rank mixed-state reduction")
    parser.add_argument("--write", action="store_true")
    parser.set_defaults(func=command_subspace_source)


def command_subspace_source(args):
    if args.mixed_spectrum:
        from theorems.mixed_spectral_source import report
        filename = "mixed_spectral_source.json"
    else:
        from theorems.rees_subspace_source import report
        filename = "rees_subspace_source.json"

    def encode(value):
        if isinstance(value, Fraction):
            return {"numerator": value.numerator, "denominator": value.denominator}
        raise TypeError(f"unsupported report value: {type(value).__name__}")

    payload = json.dumps(report(), indent=2, default=encode)+"\n"
    if args.write:
        path = args.root/"research/reductions"/filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload)
    print(payload, end="")
    return 0


# --- Wired unwired commands, hooks, and theorem CLIs ---

def add_rees_blackbox_end_to_end(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-blackbox-end-to-end',
        help='End-to-end black-box control for the Rees HSP at exponent p (finite, exact).',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_blackbox_end_to_end.main.")
    p.set_defaults(func=command_rees_blackbox_end_to_end)


def command_rees_blackbox_end_to_end(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_blackbox_end_to_end import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_blackbox_end_to_end.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit',
        help='Gate-level Qiskit circuit for the whole Rees algorithm on Heis(F_3).',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit.main.")
    p.set_defaults(func=command_rees_circuit)


def command_rees_circuit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_arith(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-arith',
        help='poly(log p) reversible arithmetic backend for the gate-level Rees circuit generator.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_arith.main.")
    p.set_defaults(func=command_rees_circuit_arith)


def command_rees_circuit_arith(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_arith import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_arith.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_coherent(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-coherent',
        help='Coherent-label receiver backend for the gate-level Rees circuit generator.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_coherent.main.")
    p.set_defaults(func=command_rees_circuit_coherent)


def command_rees_circuit_coherent(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_coherent import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_coherent.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_coherent_c4(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-coherent-c4',
        help='Coherent-label Rees backend on a class-four instance: n5(F_7).',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_coherent_c4.main.")
    p.set_defaults(func=command_rees_circuit_coherent_c4)


def command_rees_circuit_coherent_c4(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_coherent_c4 import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_coherent_c4.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_coherent_k3(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-coherent-k3',
        help='Fifth backend: coherent-label Rees receiver with a kappa_d = 3 grade (n4(F_7)).',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_coherent_k3.main.")
    p.set_defaults(func=command_rees_circuit_coherent_k3)


def command_rees_circuit_coherent_k3(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_coherent_k3 import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_coherent_k3.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_exhaustive(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-exhaustive',
        help='Exhaustive merge checks at every grade, by an exact reduction.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_exhaustive.main.")
    p.set_defaults(func=command_rees_circuit_exhaustive)


def command_rees_circuit_exhaustive(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_exhaustive import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_exhaustive.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_full(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-full',
        help='One gate-level circuit per terminal sample for Heis(F_3) and n4(F_5):',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_full.main.")
    p.set_defaults(func=command_rees_circuit_full)


def command_rees_circuit_full(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_full import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_full.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_general(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-general',
        help='Gate-level Qiskit circuit generator for the Rees algorithm on general (L, c, p).',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_general.main.")
    p.set_defaults(func=command_rees_circuit_general)


def command_rees_circuit_general(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_general import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_general.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_mono(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-mono',
        help='Monolithic simulation of the assembled coherent terminal-sample circuit.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_mono.main.")
    p.set_defaults(func=command_rees_circuit_mono)


def command_rees_circuit_mono(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_mono import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_mono.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_mono_c3(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-mono-c3',
        help='Round 3 (2026-11-05): the exact output law of the assembled class-three',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_mono_c3.main.")
    p.set_defaults(func=command_rees_circuit_mono_c3)


def command_rees_circuit_mono_c3(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_mono_c3 import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_mono_c3.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_qft_wire(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-qft-wire',
        help='Explicit QFT over Z/p (lem:qft-mod) wired into the gate-level Rees circuit',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_qft_wire.main.")
    p.set_defaults(func=command_rees_circuit_qft_wire)


def command_rees_circuit_qft_wire(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_qft_wire import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_qft_wire.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_circuit_sparse(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-circuit-sparse',
        help='Sparse coset-support simulation mode for the gate-level Rees circuit generator.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_circuit_sparse.main.")
    p.set_defaults(func=command_rees_circuit_sparse)


def command_rees_circuit_sparse(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_circuit_sparse import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_circuit_sparse.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_coherent_sde(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-coherent-sde',
        help='Coherent (reversible) linear-grade SDE solve for the Rees HSP receiver.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_coherent_sde.main.")
    p.set_defaults(func=command_rees_coherent_sde)


def command_rees_coherent_sde(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_coherent_sde import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_coherent_sde.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_coherent_sde_k2(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-coherent-sde-k2',
        help='Coherent (reversible) SDE solve at kappa_d = 2 for the Rees HSP receiver.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_coherent_sde_k2.main.")
    p.set_defaults(func=command_rees_coherent_sde_k2)


def command_rees_coherent_sde_k2(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_coherent_sde_k2 import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_coherent_sde_k2.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_coherent_sde_kappa(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-coherent-sde-kappa',
        help='Coherent (reversible) SDE solve at any fixed kappa_d >= 2 (p not in E_2(kappa)).',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_coherent_sde_kappa.main.")
    p.set_defaults(func=command_rees_coherent_sde_kappa)


def command_rees_coherent_sde_kappa(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_coherent_sde_kappa import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_coherent_sde_kappa.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_complete_instrument(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-complete-instrument',
        help='Bounded end-to-end Rees falsifier in the faithful regular group algebra.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_complete_instrument.main.")
    p.set_defaults(func=command_rees_complete_instrument)


def command_rees_complete_instrument(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_complete_instrument import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_complete_instrument.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_cover_and_nontransverse_descent_audit(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-cover-and-nontransverse-descent-audit',
        help='Positive Rees cover dimension-optimality, single-stage class-2 UT3 non-transverse central-descent with fail-closed Be...',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_cover_and_nontransverse_descent_audit.main.")
    p.set_defaults(func=command_rees_cover_and_nontransverse_descent_audit)


def command_rees_cover_and_nontransverse_descent_audit(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_cover_and_nontransverse_descent_audit import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_cover_and_nontransverse_descent_audit.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_end_to_end_ext(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-end-to-end-ext',
        help='Scaled exact end-to-end Rees simulation: real SDE solvers, Rule W, class four.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_end_to_end_ext.main.")
    p.set_defaults(func=command_rees_end_to_end_ext)


def command_rees_end_to_end_ext(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_end_to_end_ext import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_end_to_end_ext.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_end_to_end_sim(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-end-to-end-sim',
        help='Exact end-to-end simulation of the whole Rees HSP algorithm on small groups.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_end_to_end_sim.main.")
    p.set_defaults(func=command_rees_end_to_end_sim)


def command_rees_end_to_end_sim(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_end_to_end_sim import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_end_to_end_sim.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_fcs_budget(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-fcs-budget',
        help='Exact recomputation of Table tab:fcs-budget of docs/papers/rees-hsp/main.tex.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_fcs_budget.main.")
    p.set_defaults(func=command_rees_fcs_budget)


def command_rees_fcs_budget(args: argparse.Namespace) -> int:
    from theorems.rees_fcs_budget import main as _mod_main
    try:
        rc = _mod_main(list(args.extra_args))
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    return 0 if rc is None else int(rc)


def add_rees_hsp_reduction(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-hsp-reduction',
        help='Positive Rees cover for ordinary-oracle Lazard HSP.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_hsp_reduction.main.")
    p.set_defaults(func=command_rees_hsp_reduction)


def command_rees_hsp_reduction(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_hsp_reduction import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_hsp_reduction.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_mixed_source_sim(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-mixed-source-sim',
        help='Exact end-to-end simulation of the mixed spectral source (rem:mixed-source) in the Rees core.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_mixed_source_sim.main.")
    p.set_defaults(func=command_rees_mixed_source_sim)


def command_rees_mixed_source_sim(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_mixed_source_sim import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_mixed_source_sim.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_noisy_state_source(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-noisy-state-source',
        help='Costed streaming purification before the proposed copy-only Rees receiver.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_noisy_state_source.main.")
    p.set_defaults(func=command_rees_noisy_state_source)


def command_rees_noisy_state_source(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_noisy_state_source import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_noisy_state_source.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_nongradable_control(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-nongradable-control',
        help='A nongradable Lazard input for the Rees HSP reduction.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_nongradable_control.main.")
    p.set_defaults(func=command_rees_nongradable_control)


def command_rees_nongradable_control(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_nongradable_control import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_nongradable_control.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_projective_source(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-projective-source',
        help='Public zero-moment Rees designs for copy-only scalar-support symmetry.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_projective_source.main.")
    p.set_defaults(func=command_rees_projective_source)


def command_rees_projective_source(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_projective_source import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_projective_source.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_qft_mod(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-qft-mod',
        help='Approximate QFT over Z/N (N odd, N = p or p^e) with clean workspace and an',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_qft_mod.main.")
    p.set_defaults(func=command_rees_qft_mod)


def command_rees_qft_mod(args: argparse.Namespace) -> int:
    import sys as _sys
    from theorems.rees_qft_mod import main as _mod_main
    _old_argv = _sys.argv
    _sys.argv = ['theorems/rees_qft_mod.py', *list(args.extra_args)]
    try:
        rc = _mod_main()
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    finally:
        _sys.argv = _old_argv
    return 0 if rc is None else int(rc)


def add_rees_zero_sum_node(subparsers) -> None:
    p = subparsers.add_parser(
        'rees-zero-sum-node',
        help='The zero-sum node at the grade kappa_d = p - 1 of the Rees Schedule 3 forest.',
    )
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to theorems.rees_zero_sum_node.main.")
    p.set_defaults(func=command_rees_zero_sum_node)


def command_rees_zero_sum_node(args: argparse.Namespace) -> int:
    from theorems.rees_zero_sum_node import main as _mod_main
    try:
        rc = _mod_main(list(args.extra_args))
    except SystemExit as exc:
        return 0 if exc.code in (None, 0) else (exc.code if isinstance(exc.code, int) else 1)
    return 0 if rc is None else int(rc)

