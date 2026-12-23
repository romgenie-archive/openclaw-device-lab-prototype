#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
exec bwrap --unshare-all --die-with-parent --new-session --cap-drop ALL \
  --ro-bind /usr /usr --ro-bind /lib /lib --ro-bind /lib64 /lib64 --ro-bind /bin /bin \
  --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$PWD/hosts" /etc/hosts \
  --dir /app --ro-bind "$PWD/guard.py" /app/guard.py --ro-bind "$PWD/test_guard.py" /app/test_guard.py --ro-bind "$PWD/policy.yaml" /app/policy.yaml --ro-bind "${1:?pass an absolute OpenShell inputs directory}" /app/inputs \
  --chdir /app --clearenv --setenv PATH /usr/bin:/bin -- /usr/bin/python3 -IB -c \
  'import sys, runpy; sys.path.insert(0, "/app"); runpy.run_path("/app/test_guard.py", run_name="__main__")'
