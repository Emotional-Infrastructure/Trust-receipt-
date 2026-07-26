"""Command line entry point: ``trust-receipt``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .conformance import default_vectors_dir, run_vectors
from .errors import VerificationError
from .issuer_auth import verify_receipt
from .trust_store import TrustStore


def _cmd_conformance(args: argparse.Namespace) -> int:
    outcomes = run_vectors(args.vectors)
    for outcome in outcomes:
        print(outcome)
    failed = [o for o in outcomes if not o.passed]
    print(f"\n{len(outcomes) - len(failed)}/{len(outcomes)} vectors passed")
    return 1 if failed else 0


def _cmd_verify(args: argparse.Namespace) -> int:
    receipt = json.loads(Path(args.receipt).read_text(encoding="utf-8"))
    store = TrustStore.from_file(args.trust_store)
    try:
        result = verify_receipt(receipt, store)
    except VerificationError as exc:
        print(f"REJECTED [{exc.code.value}] {exc.detail}", file=sys.stderr)
        return 1
    print(f"VERIFIED issuer={result.issuer_id} key={result.key_id} alg={result.algorithm}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="trust-receipt",
        description="Trust Receipt issuer-authentication reference implementation",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    conf = sub.add_parser("conformance", help="run the bundled conformance vectors")
    conf.add_argument("--vectors", default=None,
                      help=f"vector directory (default: {default_vectors_dir()})")
    conf.set_defaults(func=_cmd_conformance)

    ver = sub.add_parser("verify", help="verify a single receipt")
    ver.add_argument("receipt", help="path to a receipt JSON file")
    ver.add_argument("--trust-store", required=True, help="path to a trust store JSON file")
    ver.set_defaults(func=_cmd_verify)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
