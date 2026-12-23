#!/bin/sh
# A && ok || bad is safe here: ok only echoes, so bad never runs after a pass.
# shellcheck disable=SC2015
# Smoke tests: manifests parse, the hook behaves, install.sh copies/links/skips.
set -eu
repo="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
fail=0
ok()  { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }

for f in .claude-plugin/plugin.json .claude-plugin/marketplace.json hooks/hooks.json; do
  if python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$repo/$f"; then ok "$f parses"; else bad "$f parses"; fi
done

for s in "$repo"/skills/*/SKILL.md; do
  name="$(basename "$(dirname "$s")")"
  if head -1 "$s" | grep -qx -- '---' && grep -q "^name: $name\$" "$s" && grep -q '^description: ' "$s"; then
    ok "$name frontmatter"; else bad "$name frontmatter"; fi
done

# Hook: silent outside Herdr, prints pane context inside it.
out="$(env -u HERDR_ENV sh "$repo/hooks/herdr-context.sh")"
[ -z "$out" ] && ok "hook silent outside Herdr" || bad "hook silent outside Herdr"
out="$(HERDR_ENV=1 HERDR_PANE_ID=wX:p9 HERDR_TAB_ID=wX:t1 HERDR_WORKSPACE_ID=wX sh "$repo/hooks/herdr-context.sh")"
echo "$out" | grep -q 'pane wX:p9, tab wX:t1, workspace wX' && ok "hook prints context in Herdr" || bad "hook prints context in Herdr"

# install.sh: copy, skip existing, force, link.
sh "$repo/install.sh" "$tmp/a" >/dev/null
[ -f "$tmp/a/herdr-layouts/SKILL.md" ] && [ ! -L "$tmp/a/herdr-layouts" ] && ok "install copies" || bad "install copies"
echo marker > "$tmp/a/herdr-layouts/SKILL.md"
sh "$repo/install.sh" "$tmp/a" >/dev/null 2>&1
grep -qx marker "$tmp/a/herdr-layouts/SKILL.md" && ok "install skips existing" || bad "install skips existing"
sh "$repo/install.sh" --force "$tmp/a" >/dev/null
cmp -s "$tmp/a/herdr-layouts/SKILL.md" "$repo/skills/herdr-layouts/SKILL.md" && ok "install --force replaces" || bad "install --force replaces"
sh "$repo/install.sh" --link "$tmp/b" >/dev/null
[ -L "$tmp/b/herdr-layouts" ] && [ -f "$tmp/b/herdr-layouts/SKILL.md" ] && ok "install --link symlinks" || bad "install --link symlinks"

# The space helper, against a fake herdr.
if out="$(python3 -B -m unittest "$repo/tests/test_space.py" 2>&1)"; then ok "space.py"; else
  bad "space.py"; echo "$out"; fi
[ -x "$tmp/a/herdr-layouts/scripts/space.py" ] && ok "install includes scripts" || bad "install includes scripts"

# No personal paths leak into the package.
if grep -rn '/Users/' "$repo" --include='*.md' --include='*.json' --include='*.sh' --include='*.py' | grep -v '^.*tests/run.sh'; then
  bad "no absolute home paths"; else ok "no absolute home paths"; fi

exit $fail
