#!/usr/bin/env bash
# Run after pulling the desired backend release, as the application owner.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[[ "$(uname -s)" == Linux ]] || {
  echo 'This release script targets Linux hosts.' >&2; exit 1;
}
[[ -x .venv/bin/python ]] || { echo 'Create .venv before deploying.' >&2; exit 1; }
# Serialize deployments for this checkout, including manual and Git-hook runs.
command -v flock >/dev/null || { echo 'Install util-linux (flock) before deploying.' >&2; exit 1; }
exec 9>"$(git rev-parse --git-path tixtransfer-release.lock)"
flock -n 9 || { echo 'Another release is already running; this release was not started.' >&2; exit 1; }
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py collectstatic --noinput
bash deploy/setup-release-hook.sh
echo 'Backend preparation complete. Reload your existing web process to serve the new release.'
