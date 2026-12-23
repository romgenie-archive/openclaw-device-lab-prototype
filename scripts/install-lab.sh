#!/usr/bin/env bash
# CompleteTech LLC · Prepare a new private Linux runtime without a login.
set -euo pipefail
umask 077

usage() {
    cat <<'EOF'
Usage: bash scripts/install-lab.sh --lab NEW_DIRECTORY --node NODE_BINARY
       [--npm NPM_CLI] [--openshell VERIFIED_INPUT_DIRECTORY]

Use Linux x86-64, a non-root account and a new directory outside the checkout.
Supply the Node 24.24.0 Linux x64 release binary. npm defaults to the npm
beside that binary or the one on PATH. If --openshell is omitted, fetch and
verify the public NVIDIA OpenShell 0.1.13 supervisor and policy.
EOF
}

fail() { printf 'Device Lab: %s\n' "$*" >&2; exit 2; }
lab='' node='' npm='' inputs=''
while (($#)); do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --lab) lab=${2:?missing directory} ;;
        --node) node=${2:?missing Node binary} ;;
        --npm) npm=${2:?missing npm CLI path} ;;
        --openshell) inputs=${2:?missing directory} ;;
        *) fail "Unknown option $1" ;;
    esac
    shift 2
done
[[ $EUID != 0 ]] || fail 'Run as an ordinary user'
[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'The lab controller requires Linux x86-64'
[[ $lab == /* && ! -e $lab && ! -L $lab ]] || fail 'Choose an unused absolute path for --lab'
lab=$(realpath -m -- "$lab")
repo=$(realpath -- "$(dirname -- "$0")/..")
[[ $lab != "$repo" && $lab != "$repo/"* ]] || fail 'Keep the installation outside Git'
[[ -f $node && -x $node ]] || fail 'Provide --node with a regular executable'
node=$(realpath -- "$node")
if [[ -z $npm ]]; then
    npm="$(dirname -- "$node")/npm"
    [[ -f $npm ]] || npm=$(command -v npm) || fail 'Provide --npm pointing to npm-cli.js'
fi
npm=$(realpath -e -- "$npm")
uv=$(command -v uv) || fail 'Install uv first'
if [[ -n $inputs ]]; then
    inputs=$(realpath -e -- "$inputs")
    for name in openshell-supervisor sandbox-policy.rego; do
        [[ -f $inputs/$name && ! -L $inputs/$name ]] || fail "Expected a regular $name"
    done
fi
for tool in /usr/bin/{python3,bwrap,openssl,ssh,ssh-keygen}; do
    [[ -x $tool ]] || fail "Missing $tool"
done
/usr/bin/python3 -IBS -c 'import sys; sys.exit(sys.version_info < (3, 11))' || fail 'Need Python 3.11+'
bwrap --unshare-all --die-with-parent --new-session --cap-drop ALL \
    --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --clearenv -- /usr/bin/true || fail 'Unprivileged Bubblewrap unavailable'

# Claim the directory before registering cleanup. Never remove a pre-existing lab.
mkdir -m 700 -- "$lab"
ready=0
cleanup() {
    if ((ready)); then rm -rf -- "$lab/.bootstrap"
    else rm -rf -- "$lab"
    fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
mkdir -m 700 -- "$lab"/{.bootstrap,deps,runtime,runtime/bin}
runtime="$lab/runtime"
clean=(env -i "HOME=$lab/.bootstrap" "PATH=$runtime/bin:/usr/bin:/bin" LC_ALL=C.UTF-8)
install -m 500 -- "$node" "$runtime/bin/node"
install -m 400 -- "$repo"/runtime/package{,-lock}.json "$runtime/"
cd "$lab"
printf '%s  %s\n' \
    33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f runtime/bin/node \
    7034e29bdf93b66f720e12731a123330050c2bff02158dc40e074da5caf6cf8d runtime/package-lock.json \
    772a78d645714b9f1188f8de0d17f1a2fe25d137737a77cc59af5f23f1305da8 runtime/package.json | sha256sum -c -
[[ $("${clean[@]}" node --version) == v24.24.0 ]] || fail 'Wrong Node version'

if [[ -n $inputs ]]; then
    mkdir -m 700 deps/openshell
    install -m 500 -- "$inputs/openshell-supervisor" deps/openshell/
    install -m 400 -- "$inputs/sandbox-policy.rego" deps/openshell/
else
    "${clean[@]}" bash "$repo/security/fetch.sh" "$lab/deps/openshell"
fi
printf '%s  %s\n' \
    833944b7c15cb54944f75fd3c5cc3cbbd8e50470cbd5ae4102ec635fb5c3f6d7 deps/openshell/openshell-supervisor \
    5b56c2c5108e6bf7d96f9e91ef2973a17e35c440643f074946e560647d4124ef deps/openshell/sandbox-policy.rego | sha256sum -c -

# The Node CLI and uv see an empty HOME, no personal configuration or tokens.
(
    cd runtime
    "${clean[@]}" node "$npm" ci --ignore-scripts --no-fund --no-audit \
        --no-update-notifier --userconfig="$lab/.bootstrap/user" --globalconfig="$lab/.bootstrap/global"
    "${clean[@]}" node -e 'if (require("./node_modules/openclaw/package.json").version !== "2026.12.17") process.exit(1)'
)
wheel=("${clean[@]}" "$uv" --no-config --no-cache --no-python-downloads)
"${wheel[@]}" venv --no-project --python /usr/bin/python3 deps/ssh
"${wheel[@]}" pip install --python deps/ssh/bin/python --require-hashes --only-binary :all: -r "$repo/transport/requirements.txt"
"${wheel[@]}" pip check --python deps/ssh/bin/python

"${clean[@]}" /usr/bin/python3 -IB "$repo/scripts/lab.py" check --lab "$lab" --run "$lab/.bootstrap/check"
ready=1
printf 'Private Device Lab ready at %s\n' "$lab"
