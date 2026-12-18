"""Command-line entry point for Bridge diagnostics, owner controls, and MCP."""
from __future__ import annotations

import argparse
import hashlib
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
    remote_parser = subparsers.add_parser(
        "remote-client", help="manage device-local remote client grants"
    )
    remote_actions = remote_parser.add_subparsers(dest="remote_action", required=True)
    grant_parser = remote_actions.add_parser("grant", help="grant a client access after local confirmation")
    grant_parser.add_argument("--client-id", required=True)
    grant_parser.add_argument("--scope", action="append", required=True)
    revoke_parser = remote_actions.add_parser("revoke", help="revoke a remote client")
    revoke_parser.add_argument("--client-id", required=True)
    remote_actions.add_parser("list", help="list local remote client grants")
    device_parser = subparsers.add_parser(
        "serve-device", help="run the outbound-only HTTPS relay polling agent"
    )
    device_parser.add_argument("--server-url", required=True)
    device_parser.add_argument("--poll-interval", type=float, default=15.0)
    subparsers.add_parser(
        "approval-ui-test",
        help="test the local Termux confirmation dialog; no command or approval is created",
    )
    subparsers.add_parser("serve-mcp", help="run the optional local MCP stdio server")
    subparsers.add_parser("serve-relay", help="run the HTTPS relay API service")
    subparsers.add_parser(
        "serve-mcp-gateway", help="run the OAuth-protected ChatGPT Streamable HTTP MCP gateway"
    )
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
    if args.command == "approval-ui-test":
        from .termux_confirmation import TermuxDialogConfirmation
        accepted = TermuxDialogConfirmation()({
            "owner_id": "local-smoke-test",
            "device_id": "not-bound",
            "environment": "local",
            "operation": "confirmation-ui-smoke-test",
            "plan": {
                "notice": (
                    "UI test only. No command will run and no approval will be stored."
                ),
            },
        })
        if accepted:
            print("Termux confirmation UI: PASS (no command was executed)")
            return 0
        print(
            "Termux confirmation UI: DENIED or UNAVAILABLE "
            "(no command was executed)",
            file=sys.stderr,
        )
        return 1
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
            device_id = None
            if status.public_jwk is not None:
                canonical = json.dumps(
                    status.public_jwk, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
                device_id = hashlib.sha256(canonical).hexdigest()
            report = {
                "device_id": device_id,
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
    if args.command == "remote-client":
        from .grants import DurableClientGrantStore
        try:
            with DurableClientGrantStore() as store:
                if args.remote_action == "list":
                    print(json.dumps([
                        {
                            "client_id": grant.client_id,
                            "scopes": list(grant.scopes),
                            "created_at": grant.created_at,
                            "revoked_at": grant.revoked_at,
                        }
                        for grant in store.list_grants()
                    ], ensure_ascii=False, indent=2))
                    return 0
                if args.remote_action == "revoke":
                    changed = store.revoke(args.client_id)
                    print("Client grant revoked." if changed else "No active grant found.")
                    return 0
                scopes = tuple(args.scope)
                store.validate(args.client_id, scopes)
                terminal_scopes = {
                    "bridge.terminal.execute",
                    "bridge.terminal.session.start",
                    "bridge.terminal.session.write",
                    "bridge.terminal.session.read",
                    "bridge.terminal.session.close",
                    "bridge.terminal.session.list",
                }
                if terminal_scopes.intersection(scopes):
                    print(
                        "WARNING: these scopes permit shell execution or control of persistent "
                        "terminal sessions if Native Full Access is also enabled. "
                        "The remote gateway must authenticate its ChatGPT client; "
                        "this local grant does not authenticate the gateway.",
                        file=sys.stderr,
                    )
                else:
                    print(
                        "This grants only the listed read-only/policy-preview scopes. "
                        "The remote gateway must authenticate its ChatGPT client.",
                        file=sys.stderr,
                    )
                phrase = f"GRANT REMOTE CLIENT {args.client_id}"
                try:
                    confirmation = input(f"Type {phrase} to continue: ")
                except (EOFError, KeyboardInterrupt):
                    print("No grant created.", file=sys.stderr)
                    return 1
                if confirmation != phrase:
                    print("Confirmation did not match; no grant created.", file=sys.stderr)
                    return 1
                grant = store.grant(args.client_id, scopes)
                print(json.dumps({
                    "client_id": grant.client_id,
                    "scopes": list(grant.scopes),
                    "created_at": grant.created_at,
                }, ensure_ascii=False, indent=2))
                return 0
        except (ValueError, OSError, RuntimeError) as exc:
            print(f"Remote client operation failed: {exc}", file=sys.stderr)
            return 2
    if args.command == "serve-device":
        from .core import BridgeCore
        from .device_agent import DevicePollingAgent, HttpsRelayTransport
        from .grants import DurableClientGrantStore
        from .native_terminal import NativeTerminalExecutor
        from .replay_ledger import DurableReplayLedger
        from .sessions import NativeSessionManager
        from .local_config import load_policy_context
        try:
            keystore = TermuxKeystore()
            key_status = keystore.status()
            if not key_status.available or key_status.public_jwk is None:
                raise RuntimeError("device_identity_not_initialized")
            if key_status.inside_secure_hardware is not True:
                raise RuntimeError("device_identity_not_hardware_backed")
            if key_status.user_authentication_required is not False:
                raise RuntimeError("device_identity_requires_interactive_user_authentication")
            canonical = json.dumps(
                key_status.public_jwk, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            device_id = hashlib.sha256(canonical).hexdigest()
            context = load_policy_context()
            terminal = (
                NativeTerminalExecutor(enabled=True)
                if context.native_full_access_enabled else None
            )
            sessions = (
                NativeSessionManager(enabled=True)
                if context.native_full_access_enabled else None
            )
            core = BridgeCore(
                policy_context=context,
                terminal_executor=terminal,
                session_manager=sessions,
            )
            transport = HttpsRelayTransport(args.server_url)
            with DurableClientGrantStore() as grants, DurableReplayLedger() as ledger:
                agent = DevicePollingAgent(
                    device_id=device_id, core=core, keystore=keystore,
                    grants=grants, replay_ledger=ledger, transport=transport,
                )
                print(
                    f"Termux Bridge device agent started (device_id={device_id}). "
                    "Outbound HTTPS only; press Ctrl+C to stop.",
                    file=sys.stderr,
                )
                try:
                    agent.run(
                        interval_seconds=args.poll_interval,
                        on_result=lambda result: print(
                            f"relay request: {result.status}"
                            + (f" ({result.tool})" if result.tool else ""),
                            file=sys.stderr,
                        ),
                        on_error=lambda code: print(
                            f"relay agent: {code}", file=sys.stderr
                        ),
                    )
                except KeyboardInterrupt:
                    print("Device agent stopped.", file=sys.stderr)
            return 0
        except (ValueError, OSError, RuntimeError) as exc:
            print(f"Device agent could not start: {exc}", file=sys.stderr)
            return 2
        finally:
            if "sessions" in locals() and sessions is not None:
                sessions.close_all()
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
    if args.command == "serve-relay":
        from .relay_asgi import main as serve_relay
        return serve_relay()
    if args.command == "serve-mcp-gateway":
        from .mcp_gateway import main as serve_gateway
        return serve_gateway()
    return 2
