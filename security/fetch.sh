#!/usr/bin/env bash
# CompleteTech LLC · Fetch public release inputs into private storage, outside the checkout.
set -euo pipefail
umask 077
dest="${1:?pass a new destination outside Git}"
test ! -e "$dest"
dir="$(mktemp -d)"
trap 'rm -rf -- "$dir"' EXIT
v=v0.1.13
curl -qfsSL --max-time 120 --retry 2 "https://github.com/NVIDIA/OpenShell/releases/download/$v/openshell-supervisor-x86_64-unknown-linux-gnu.tar.gz" > "$dir/release.tgz"
curl -qfsSL --max-time 60 --retry 2 "https://raw.githubusercontent.com/NVIDIA/OpenShell/$v/crates/openshell-supervisor-network/data/sandbox-policy.rego" > "$dir/sandbox-policy.rego"
(
    cd "$dir"
    printf '%s  %s\n' \
      7b9de912cdd774dce4e1d7adb2272e5dad14a4acc2298b88779ad9d97ea5cbe1 release.tgz \
      5b56c2c5108e6bf7d96f9e91ef2973a17e35c440643f074946e560647d4124ef sandbox-policy.rego | sha256sum -c -
    tar --no-same-owner -xzf release.tgz openshell-supervisor
    echo '833944b7c15cb54944f75fd3c5cc3cbbd8e50470cbd5ae4102ec635fb5c3f6d7  openshell-supervisor' | sha256sum -c -
)
mkdir -m 700 "$dest"
install -m 500 "$dir/openshell-supervisor" "$dest/"
install -m 400 "$dir/sandbox-policy.rego" "$dest/"
