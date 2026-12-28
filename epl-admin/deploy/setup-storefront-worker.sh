#!/usr/bin/env bash
# Idempotent systemd installation; invoked by deploy/release.sh.
set -euo pipefail
repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
service_user="${STOREFRONT_SERVICE_USER:-${SUDO_USER:-$(id -un)}}"
service_group="$(id -gn "$service_user")"
python_bin="$repo_dir/.venv/bin/python"
[[ -x "$python_bin" ]] || { echo 'Create the repository .venv before deploying.' >&2; exit 1; }
# Reject ambiguous systemd paths instead of writing a broken unit.
[[ "$repo_dir" =~ ^[a-zA-Z0-9_./-]+$ ]] || { echo 'Repository path contains unsupported systemd characters.' >&2; exit 1; }
unit_dir="$(mktemp -d)"
unit_file="$unit_dir/tixtransfer-storefront.service"
trap 'rm -rf "$unit_dir"' EXIT
"$python_bin" - "$repo_dir" "$service_user" "$service_group" > "$unit_file" <<'PY'
import pathlib
import sys
root, user, group = sys.argv[1:]
unit = pathlib.Path(root, 'deploy/systemd/tixtransfer-storefront.service').read_text()
unit = unit.replace('/var/www/html/tixtransfer-admin', root)
unit = unit.replace('User=ubuntu', f'User={user}').replace('Group=ubuntu', f'Group={group}')
print(unit, end='')
PY
if [[ "${1:-}" == '--print' ]]; then
  cat "$unit_file"
  exit 0
fi
[[ $# == 0 ]] || { echo 'Usage: setup-storefront-worker.sh [--print]' >&2; exit 1; }
[[ "$(uname -s)" == Linux && -d /run/systemd/system ]] || {
  echo 'Automatic service installation requires a Linux host running systemd.' >&2; exit 1;
}
privilege=()
if [[ "$EUID" != 0 ]]; then
  sudo -v
  privilege=(sudo)
fi
"${privilege[@]}" systemd-analyze verify "$unit_file"
"${privilege[@]}" install -m 644 "$unit_file" /etc/systemd/system/tixtransfer-storefront.service
"${privilege[@]}" systemctl daemon-reload
"${privilege[@]}" systemctl enable tixtransfer-storefront.service
"${privilege[@]}" systemctl restart tixtransfer-storefront.service
"${privilege[@]}" systemctl is-active --quiet tixtransfer-storefront.service
echo 'Storefront worker enabled and running. It will restart after failures and server reboots.'
