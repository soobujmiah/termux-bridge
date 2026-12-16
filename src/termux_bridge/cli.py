"""Command-line entry point for Bridge diagnostics, owner controls, and MCP."""
from __future__ import annotations

import argparse
import json
import sys

from .discovery import discover
from .device_identity import TermuxKeystore, TermuxKeystoreError
from .local_config import save_native_full_access


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="termux-bridge", description="Termux Bridge")
    subparsers = parser.add_subparsers(dest="command", required=True)
    inspect_parser = subparsers.add_parser("inspect", help="inspect Native Termux and documented Ternux capabilities")
    inspect_parser.add_argument("--json", action="store_true", help="emit JSON")
    identity_parser = subparsers.add_parser(
        "device-identity", help="inspect or initialize the Android Keystore device identity"
    )
    identity_parser.add_argument("action", choices=("status", "init"))
    subparsers.add_parser("serve-mcp", help="run the optional local MCP stdio server")
    subparsers.add_parser(
        "enable-native-full-access",
        help="locally grant the connected AI client full Termux userland terminal access",
    )
    subparsers.add_parser(
        "disable-native-full-access",
        help="revoke the locally configured full terminal grant",
    )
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
    if args.command == "device-identity":
        try:
            keystore = TermuxKeystore()
            if args.action == "status":
                status = keystore.status()
            else:
                print(
                    "This creates a P-256 signing key in Android Keystore. "
                    "The private key is not exported. The key may be hardware-backed "
                    "or software-backed; production pairing requires "
                    "inside_secure_hardware=true.",
                    file=sys.stderr,
                )
                try:
                    confirmation = input(
                        "Type CREATE TERMUX BRIDGE DEVICE KEY to continue: "
                    )
                except (EOFError, KeyboardInterrupt):
                    print("Device key was not created.", file=sys.stderr)
                    return 1
                if confirmation != "CREATE TERMUX BRIDGE DEVICE KEY":
                    print("Confirmation did not match; no key was created.", file=sys.stderr)
                    return 1
                status = keystore.generate()
            report = {
                "available": status.available,
                "alias": status.alias,
                "algorithm": status.algorithm,
                "key_size": status.key_size,
                "inside_secure_hardware": status.inside_secure_hardware,
                "user_authentication_required": status.user_authentication_required,
                "public_jwk": status.public_jwk,
            }
            print(json.dumps(report, ensure_ascii=False, indent=2))
            if status.available and status.inside_secure_hardware is not True:
                print(
                    "WARNING: this key is not reported as hardware-backed; "
                    "production device pairing must remain disabled.",
                    file=sys.stderr,
                )
            return 0
        except TermuxKeystoreError as exc:
            print(f"Device identity unavailable: {exc}", file=sys.stderr)
            return 2
    if args.command == "enable-native-full-access":
        print(
            "WARNING: This grants the connected AI client arbitrary shell commands "
            "with the Termux app user's permissions. Commands can read, modify, "
            "or delete any data accessible to Termux and can install packages or "
            "change user processes. It does not grant Android root or bypass the "
            "Android app sandbox. Do not enable this for an untrusted client.",
            file=sys.stderr,
        )
        try:
            confirmation = input("Type ENABLE NATIVE FULL ACCESS to continue: ")
        except (EOFError, KeyboardInterrupt):
            print("Not enabled.", file=sys.stderr)
            return 1
        if confirmation != "ENABLE NATIVE FULL ACCESS":
            print("Confirmation did not match; full terminal access remains disabled.", file=sys.stderr)
            return 1
        path = save_native_full_access(True)
        print(f"Native full terminal access enabled in device-local config: {path}")
        return 0
    if args.command == "disable-native-full-access":
        path = save_native_full_access(False)
        print(f"Native full terminal access disabled: {path}")
        return 0
    if args.command == "serve-mcp":
        from .mcp_server import main as serve_mcp
        return serve_mcp()
    return 2
