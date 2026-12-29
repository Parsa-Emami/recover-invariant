#!/usr/bin/env bash
# CI only. Build the signed upstream source with pinned dependency fixes.
set -euo pipefail
destination="${1:?fresh destination required}"
go="${2:?verified Go toolchain required}"
test ! -e "$destination"
test "$(id -u)" -ne 0
test "$("$go" version)" = 'go version go1.27.5 linux/amd64'
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir -m 700 pgp
fingerprint=CF8F18F2844575973F79D4E191A6868BD3F7A907
release=https://github.com/restic/restic/releases/download/v0.20.0/restic-0.20.0.tar.gz
download() {
  curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error --max-time 120 --retry 2 "$1" -o "$2"
}
download "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x$fingerprint" key.asc
gpg --batch --dearmor < key.asc > key.gpg
download "$release" source.tar.gz
download "$release.asc" source.tar.gz.asc
sha256sum -c - <<'SUMS'
7def5bbe05e62640f7b030b865b6f304701fd876f7836f5a6a603b56e1f4e30a  source.tar.gz
2c4c56d3286f756c7f27d54ca2d8346423beeba2442db863452be53f493bde7b  source.tar.gz.asc
SUMS
gpg --batch --no-autostart --no-auto-key-retrieve --homedir "$work/pgp" \
  --no-default-keyring --keyring "$work/key.gpg" --status-fd 1 \
  --verify source.tar.gz.asc source.tar.gz > verify.log
awk -v fingerprint="$fingerprint" '
  $1 == "[GNUPG:]" && $2 == "VALIDSIG" { signatures++; if ($NF == fingerprint) valid++ }
  $1 == "[GNUPG:]" && $2 == "GOODSIG" { good++ }
  END { exit !(signatures == 1 && valid == 1 && good == 1) }
' verify.log
tar --no-same-owner -xzf source.tar.gz
cd restic-0.20.0
test "$(cat VERSION)" = 0.20.0
export GOENV=off GOWORK=off GOTOOLCHAIN=local GOPATH="$work/modules" GOCACHE="$work/cache"
export GOOS=linux GOARCH=amd64 GOAMD64=v1 CGO_ENABLED=0 GOFLAGS=-modcacherw
export GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
"$go" mod edit -require=golang.org/x/net@v0.64.0 -require=golang.org/x/crypto@v0.60.0 \
  -require=golang.org/x/sys@v0.50.0 -require=golang.org/x/term@v0.48.0 -require=golang.org/x/text@v0.44.0
cat >> go.sum <<'LOCK'
golang.org/x/net v0.64.0 h1:53ifrhEzp+ONK30skBCpjs0ucZyn/eIpWUhqQQjrFNM=
golang.org/x/net v0.64.0/go.mod h1:gOcQcV4PHo2QhD63hJ2d6hB5KrznRWNqYXmFsfIVSWc=
golang.org/x/crypto v0.60.0 h1:ZZMKc4TJTB73XU6H3cfAlI5bOWTnn47DUwAop52Vv/I=
golang.org/x/crypto v0.60.0/go.mod h1:NhOHI5RBk/SM9yMD4GtHS6kNo+dnvAWYDXffMinM6+U=
golang.org/x/sys v0.50.0 h1:dkKZEFTEKaLr1sjhs0WiKqoi8Jj5nHbS3Njmx1UoMJs=
golang.org/x/sys v0.50.0/go.mod h1:hNLxWAXmnKAxqDtdwIYC4bM9oQPEecfsnNMuSxOs3og=
golang.org/x/term v0.48.0 h1:G6UU1eiSB8nl3DzeUGt7Mg+2SctI8tPS6Z5/mBt6cOk=
golang.org/x/term v0.48.0/go.mod h1:BRDLHCZr2SUjIeBHHpRyQeC9xzSAVbzY2rvKgafnHf4=
golang.org/x/text v0.44.0 h1:YItdp/mQNGnsmrgpcdA5yQ3bnRxCfo/Tj/iByGW9GGo=
golang.org/x/text v0.44.0/go.mod h1:S4FR1waQ9LbjQTls97SyRjDaUUVkaM+cXwwuG/G+MwY=
LOCK
LC_ALL=C sort -u -o go.sum go.sum
# Go may sort checksums by module version. Compare the set of records as well
# as the manifest, so downloads cannot silently introduce unlocked content.
cp go.mod "$work/expected.mod"
cp go.sum "$work/expected.sum"
"$go" mod download
"$go" mod verify
export GOPROXY=off
"$go" build -mod=readonly -trimpath -buildvcs=false -tags disable_grpc_modules \
  -ldflags '-s -w -buildid= -X "main.version=0.20.0 (recover-invariant CI rebuild)"' \
  -o "$work/restic" ./cmd/restic
cmp "$work/expected.mod" go.mod
LC_ALL=C sort -u go.sum | diff -u "$work/expected.sum" -
"$go" version -m "$work/restic" | tee "$work/build.txt"
grep -Eq '^[[:space:]]*dep[[:space:]]+golang.org/x/net[[:space:]]+v0\.64\.0[[:space:]]' "$work/build.txt"
mkdir -m 700 "$destination"
install -m 500 "$work/restic" "$destination/restic"
sha256sum "$destination/restic"
