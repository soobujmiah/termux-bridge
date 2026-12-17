#!/usr/bin/env bash
# Read-only Native Termux preflight. This script never creates keys, grants access,
# installs packages, scans shared storage, or starts/restarts services.
set -Eeuo pipefail

failures=0
PYTHON_BIN="$(command -v python || command -v python3 || true)"
printf '%s\n' "Termux Bridge — Android preflight (read-only)"
printf '%s\n' "No key generation, permission changes, package installation, or service actions."

if [[ -n "${PREFIX:-}" ]]; then
  printf 'TERMUX_PREFIX=%s\n' "$PREFIX"
else
  printf '%s\n' "TERMUX_PREFIX=not-detected"
  failures=$((failures + 1))
fi

for cmd in python python3 pkg termux-keystore termux-bridge; do
  if command -v "$cmd" >/dev/null 2>&1; then
    printf 'command %-18s %s\n' "$cmd" "$(command -v "$cmd")"
  else
    printf 'command %-18s MISSING\n' "$cmd"
    case "$cmd" in
      python|python3|pkg|termux-bridge) failures=$((failures + 1)) ;;
      termux-keystore) ;;
    esac
  fi
done

if command -v python >/dev/null 2>&1; then
  python --version 2>&1
elif command -v python3 >/dev/null 2>&1; then
  python3 --version 2>&1
fi

if command -v getprop >/dev/null 2>&1; then
  printf 'android_release=%s\n' "$(getprop ro.build.version.release 2>/dev/null || true)"
  printf 'android_api=%s\n' "$(getprop ro.build.version.sdk 2>/dev/null || true)"
  printf 'device_abi=%s\n' "$(getprop ro.product.cpu.abi 2>/dev/null || true)"
else
  printf '%s\n' "getprop=MISSING (not an Android shell or unavailable)"
  failures=$((failures + 1))
fi

if command -v termux-bridge >/dev/null 2>&1; then
  printf '%s\n' "Running read-only capability inspection..."
  if inspect_json="$(termux-bridge inspect --json 2>&1)"; then
    printf '%s' "$inspect_json" | "$PYTHON_BIN" -c '
import json, sys
data = json.load(sys.stdin)
print("bridge_version=" + str(data.get("bridge_version", "unknown")))
for env in data.get("environments", []):
    print("environment=" + str(env.get("environment_id")) + ":" + str(env.get("status")))
for cap in data.get("capabilities", []):
    print("capability=" + str(cap.get("capability_id")) + ":" + str(cap.get("status")))
for warning in data.get("warnings", []):
    print("warning=" + str(warning))
'
  else
    printf 'inspect_failed=%s\n' "$inspect_json"
    failures=$((failures + 1))
  fi
fi

if command -v termux-keystore >/dev/null 2>&1 && command -v termux-bridge >/dev/null 2>&1; then
  printf '%s\n' "Checking only the configured Bridge key alias (read-only)..."
  if identity_json="$(termux-bridge device-identity status 2>&1)"; then
    printf '%s' "$identity_json" | python -c '
import json, sys
data = json.load(sys.stdin)
for key in ("available", "alias", "algorithm", "key_size",
            "inside_secure_hardware", "user_authentication_required"):
    print(f"{key}={data.get(key)}")
print("device_id_and_public_key=withheld")
'
  else
    printf 'device_identity_status_failed=%s\n' "$identity_json"
    failures=$((failures + 1))
  fi
else
  printf '%s\n' "device_identity_status=not_checked (termux-keystore or termux-bridge missing)"
fi

printf '\n%s\n' "Preflight finished. No device state was changed."
if (( failures > 0 )); then
  printf 'preflight_result=INCOMPLETE (%s prerequisite/check failure(s))\n' "$failures"
  exit 1
fi
printf '%s\n' "preflight_result=READ_ONLY_CHECKS_PASSED"
