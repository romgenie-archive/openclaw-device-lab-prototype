#!/usr/bin/env bash
# CompleteTech LLC · One read-only probe, no target files or persistent process.
set -euo pipefail
[[ $# == 1 && "$1" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,126}$ ]] || {
    echo "Expected one existing trusted SSH host alias." >&2
    exit 2
}
cd "$(dirname "$0")/.."
# Login and host verification stay with the SSH operator outside the agent.
exec ssh -T -oBatchMode=yes -oStrictHostKeyChecking=yes -oUpdateHostKeys=no -oClearAllForwardings=yes \
    -oForwardAgent=no -oForwardX11=no -oPermitLocalCommand=no -oConnectTimeout=8 \
    -oControlMaster=no -oControlPath=none -oServerAliveInterval=10 -oServerAliveCountMax=2 "$1" '
    set -eu
    test "$(id -u)" != 0
    python="$(readlink -f "$(command -v python3)")"
    case "$python" in
        /nix/store/*) set -- --ro-bind /nix/store /nix/store ;;
        /usr/*) set -- --ro-bind /usr /usr --ro-bind-try /lib /lib --ro-bind-try /lib64 /lib64 ;;
        *) echo "Use a packaged Python runtime" >&2; exit 2 ;;
    esac
    exec bwrap --unshare-all --new-session --die-with-parent --cap-drop ALL "$@" \
      --proc /proc --dev /dev --tmpfs /tmp --ro-bind-try /sys/fs/cgroup /sys/fs/cgroup \
      --ro-bind-try /sys/class/dmi/id/chassis_type /sys/class/dmi/id/chassis_type \
      --clearenv --setenv HOME /tmp --chdir /tmp -- "$python" -IBS -
' < probe/detect.py
