#!/usr/bin/env bash
# Fetch the official Linux amd64 release after verifying its signed manifest.
set -euo pipefail

destination="${1:?fresh destination required}"
version=v0.20.0
asset=restic_0.20.0_linux_amd64.bz2
checksum=0ccd9fa7885074a24603b051e01bf9bd8b5e45d6a1791e9d9887e9e9372107f7
fingerprint=CF8F18F2844575973F79D4E191A6868BD3F7A907
release="https://github.com/restic/restic/releases/download/$version"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
mkdir -m 700 "$work/pgp"

download() {
  curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error --max-time 120 "$1" -o "$2"
}

download "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x$fingerprint" "$work/key.asc"
gpg --batch --dearmor < "$work/key.asc" > "$work/key.gpg"
download "$release/SHA256SUMS" "$work/SHA256SUMS"
download "$release/SHA256SUMS.asc" "$work/SHA256SUMS.asc"
gpg --batch --no-autostart --no-auto-key-retrieve --homedir "$work/pgp" \
  --no-default-keyring --keyring "$work/key.gpg" --status-fd 1 \
  --verify "$work/SHA256SUMS.asc" "$work/SHA256SUMS" > "$work/verify.log"
awk -v fingerprint="$fingerprint" '
  $1 == "[GNUPG:]" && $2 == "VALIDSIG" { signatures++; if ($NF == fingerprint) valid++ }
  $1 == "[GNUPG:]" && $2 == "GOODSIG" { good++ }
  END { exit !(signatures == 1 && valid == 1 && good == 1) }
' "$work/verify.log"
printf 'Verified Restic signed manifest with primary key %s\n' "$fingerprint"
awk -v asset="$asset" -v checksum="$checksum" '
  $2 == asset { matches++; if ($1 == checksum) valid++ }
  END { exit !(matches == 1 && valid == 1) }
' "$work/SHA256SUMS"
download "$release/$asset" "$work/$asset"
printf '%s  %s\n' "$checksum" "$work/$asset" | sha256sum -c -
bzip2 -dc "$work/$asset" > "$work/restic"
mkdir -m 700 "$destination"
install -m 500 "$work/restic" "$destination/restic"
sha256sum "$destination/restic"
