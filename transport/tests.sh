#!/usr/bin/env bash
# CompleteTech LLC · Linux SSH integration with no external network or human profile.
set -euo pipefail
cd "$(dirname "$0")/.."
python_env="${1:?pass the path to a Python 3.11+ virtual environment based on /usr/bin/python3}"
exec bwrap --unshare-all --die-with-parent --new-session --cap-drop ALL \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib \
  --symlink usr/lib64 /lib64 --ro-bind /etc/passwd /etc/passwd \
  --ro-bind /etc/group /etc/group --dev /dev --proc /proc --tmpfs /tmp \
  --ro-bind "$python_env" /venv --ro-bind "$PWD/transport" /app/transport \
  --clearenv --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv LC_ALL C \
  --chdir /app -- /venv/bin/python -B -m unittest -v transport.test_transport
