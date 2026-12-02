#!/usr/bin/env bash
# Run the candidate's synthetic acceptance protocol from the repository root.
set -euo pipefail

work="$(cd "${1:?existing empty work directory required}" && pwd -P)"
test "$(id -u)" -ne 0
test "$(uname -s)" = Linux
test "$(uname -m)" = x86_64
test "$(podman --remote=false info --format '{{.Host.Security.Rootless}}')" = true
test -z "$(podman --remote=false ps -aq --filter label=io.recover-invariant.drill)"
podman --version

bash scripts/build_r07_image.sh "$work"
image="$(cat "$work/image-id")"
gowith="$work/tools/go/bin/go"
"$gowith" version
GOTOOLCHAIN=local GOPROXY=off "$gowith" build -o "$work/recover-drill" prototype/r07/main.go

run_case() {
  local case_name="$1" expected="$2" rc=0
  shift 2
  "$work/recover-drill" --image "$image" "$@" > "$work/$case_name.json" || rc=$?
  printf 'CASE %s exit=%s expected=%s\n' "$case_name" "$rc" "$expected"
  cat "$work/$case_name.json"
  test "$rc" -eq "$expected"
  python3 -B scripts/verify_live_evidence.py "$case_name" "$work/$case_name.json" "$image"
  test -z "$(podman --remote=false ps -aq --filter label=io.recover-invariant.drill)"
}
run_case positive 0
run_case corrupt 1 --corrupt-archive
run_case budget 1 --max-rpo-s 0
python3 -B scripts/check_r07_interruption.py "$work" "$image" | tee "$work/interruption.log"
test -z "$(podman --remote=false ps -aq --filter label=io.recover-invariant.drill)"
