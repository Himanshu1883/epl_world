#!/usr/bin/env bash
# Opt this server checkout into release-on-pull. Never overwrite custom hooks.
set -euo pipefail
repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_dir"
if [[ -n "$(git config --get core.hooksPath || true)" ]]; then
  echo 'A custom core.hooksPath is configured; automatic release hook was not installed.' >&2
  exit 1
fi
hook_dir="$(git rev-parse --git-path hooks)"
hook_file="$hook_dir/post-merge"
marker='# tixtransfer-managed-release-hook-v1'
if [[ -e "$hook_file" ]] && ! grep -Fxq "$marker" "$hook_file"; then
  echo 'An existing post-merge hook was preserved. Integrate deploy/release.sh into that hook before enabling automatic releases.' >&2
  exit 1
fi
mkdir -p "$hook_dir"
temp_hook="$(mktemp "$hook_dir/.post-merge.XXXXXX")"
trap 'rm -f "$temp_hook"' EXIT
cat > "$temp_hook" <<'HOOK'
#!/usr/bin/env bash
# tixtransfer-managed-release-hook-v1
set -euo pipefail
# Emergency escape hatch for a code-only pull.
[[ "${TIXTRANSFER_SKIP_RELEASE:-0}" == 1 ]] && exit 0
repo_dir="$(git rev-parse --show-toplevel)"
echo 'New backend changes pulled. Running the release steps...'
if ! bash "$repo_dir/deploy/release.sh"; then
  echo 'RELEASE FAILED: Git updated the code, but deployment did not complete. Fix the reported error and rerun bash deploy/release.sh before reloading the web process.' >&2
  exit 1
fi
HOOK
chmod 755 "$temp_hook"
mv "$temp_hook" "$hook_file"
echo 'Automatic release enabled for this checkout: future fast-forward/merge pulls run deploy/release.sh.'
