#!/usr/bin/env bash
# Build and inspect the synthetic R07 image from verified, fixed inputs.
set -euo pipefail

work="${1:?existing temporary build directory required}"
containerfile=prototype/r07/Containerfile
base=docker.io/library/postgres@sha256:e80acae3f1109e8e4533618b594918936f2858c63afc7204c4773148a673add8
gosu_commit=29b939aa5bd4dc588af765b8248f6e39150d2565
tag=localhost/recover-invariant-r07:remediation
# Podman 4.9 treats 0 as an unset build timestamp. Use a fixed, non-zero epoch.
epoch=946684800

download() {
  local url="$1" destination="$2" hash="$3"
  curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error --max-time 120 "$url" -o "$destination"
  printf '%s  %s\n' "$hash" "$destination" | sha256sum -c -
}

mkdir "$work/tools" "$work/context" "$work/gosu"
download https://go.dev/dl/go1.27.4.linux-amd64.tar.gz "$work/go.tar.gz" \
  7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840
tar -xzf "$work/go.tar.gz" -C "$work/tools"
gowith="$work/tools/go/bin/go"
download https://dl-cdn.alpinelinux.org/alpine/v3.24/main/x86_64/libxml2-2.13.9-r5.apk \
  "$work/context/libxml2.apk" b7d56295eab909875e724992b53ccc242fa792b40d682f303595f958a97b0224

git -C "$work/gosu" init --quiet
git -C "$work/gosu" fetch --quiet --depth 1 https://github.com/tianon/gosu.git "$gosu_commit"
git -C "$work/gosu" -c advice.detachedHead=false checkout --quiet --detach FETCH_HEAD
test "$(git -C "$work/gosu" rev-parse HEAD)" = "$gosu_commit"
(
  cd "$work/gosu"
  export GOTOOLCHAIN=local GOOS=linux GOARCH=amd64 GOAMD64=v1 CGO_ENABLED=0
  export GOPATH="$work/gopath" GOCACHE="$work/go-cache" GOWORK=off GOENV=off GOFLAGS=
  export GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
  "$gowith" mod download
  "$gowith" mod verify
  git diff --exit-code -- go.mod go.sum
  GOPROXY=off "$gowith" build -mod=readonly -trimpath -buildvcs=false -ldflags '-s -w -buildid=' \
    -o "$work/context/gosu" .
  "$gowith" version -m "$work/context/gosu"
)
printf '%s  %s\n' 56ec213e0e459df8a1129d8754c6decbdebe25f9734283a6fba26ed46779482c \
  "$work/context/gosu" | sha256sum -c -

grep -Fxq "FROM $base" "$containerfile"
podman --remote=false pull --platform linux/amd64 "$base"
build_and_export() {
  local output="$1" image_tag="$2" id
  mkdir -p "$output/context"
  install -m 0755 "$work/context/gosu" "$output/context/gosu"
  install -m 0644 "$work/context/libxml2.apk" "$output/context/libxml2.apk"
  touch -d "@$epoch" "$output/context/gosu" "$output/context/libxml2.apk"
  podman --remote=false build --pull=never --network=none --timestamp "$epoch" --no-cache \
    --platform linux/amd64 --file "$containerfile" --tag "$image_tag" "$output/context"
  id="$(podman --remote=false image inspect --format '{{.Id}}' "$image_tag")"
  id="${id#sha256:}"
  [[ "$id" =~ ^[a-f0-9]{64}$ ]]
  printf '%s\n' "$id" > "$output/image-id"
  podman --remote=false save --format oci-dir --output "$output/oci" "$image_tag"
}

build_and_export "$work/build-a" "$tag"
build_and_export "$work/build-b" "$tag-rebuild"
python3 -B scripts/verify_oci_build.py "$work/build-a" "$work/build-b"
id="$(cat "$work/build-a/image-id")"
printf '%s\n' "$id" > "$work/image-id"
podman --remote=false save --format docker-archive --output "$work/image.tar" "$tag"

download https://github.com/aquasecurity/trivy/releases/download/v0.70.0/trivy_0.70.0_Linux-64bit.tar.gz \
  "$work/trivy.tar.gz" 8b4376d5d6befe5c24d503f10ff136d9e0c49f9127a4279fd110b727929a5aa9
tar -xzf "$work/trivy.tar.gz" -C "$work/tools" trivy
"$work/tools/trivy" --version
scan_exit=0
"$work/tools/trivy" image --input "$work/image.tar" --cache-dir "$work/trivy-cache" \
  --scanners vuln --severity HIGH,CRITICAL --list-all-pkgs --ignorefile /dev/null \
  --ignore-unfixed=false --exit-code 1 --format json --output "$work/scan.json" \
  --no-progress --timeout 8m || scan_exit=$?
python3 scripts/verify_postgres_scan.py "$work/scan.json" "$id"
test "$scan_exit" -eq 0
"$work/tools/trivy" --cache-dir "$work/trivy-cache" --version
