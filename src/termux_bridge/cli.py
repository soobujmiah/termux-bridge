"""Command-line entry point for Bridge read-only diagnostics."""
from __future__ import annotations

import argparse
import json
import sys

from .discovery import discover


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="termux-bridge", description="Termux Bridge read-only discovery")
    subparsers = parser.add_subparsers(dest="command", required=True)
    inspect_parser = subparsers.add_parser("inspect", help="inspect Native Termux and documented Ternux capabilities")
    inspect_parser.add_argument("--json", action="store_true", help="emit JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "inspect":
        report = discover().to_dict()
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"Termux Bridge {report['bridge_version']} (API {report['api_version']})")
            for env in report["environments"]:
                print(f"- {env['environment_id']}: {env['kind']} [{env['status']}]")
            for cap in report["capabilities"]:
                print(f"- {cap['capability_id']}: {cap['status']}")
            for warning in report["warnings"]:
                print(f"! {warning}", file=sys.stderr)
        return 0
    return 2
