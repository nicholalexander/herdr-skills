#!/bin/sh
# Install the skills in this repo into an agent's skills directory.
#
#   ./install.sh [--link] [--force] [TARGET_DIR]
#
# TARGET_DIR defaults to ~/.claude/skills. Other agents that read SKILL.md folders
# take their own directory, e.g. ./install.sh ~/.codex/skills
# --link   symlink each skill instead of copying (edits in this repo show up live)
# --force  replace a skill folder that already exists in TARGET_DIR
set -eu

link=0
force=0
target=""
for arg in "$@"; do
  case "$arg" in
    --link) link=1 ;;
    --force) force=1 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    -*) echo "unknown option: $arg" >&2; exit 2 ;;
    *) target="$arg" ;;
  esac
done
[ -n "$target" ] || target="$HOME/.claude/skills"

repo="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$target"

for src in "$repo"/skills/*/; do
  name="$(basename "$src")"
  dest="$target/$name"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    if [ "$force" -ne 1 ]; then
      echo "skip $name: $dest exists (use --force to replace)" >&2
      continue
    fi
    rm -rf "$dest"
  fi
  if [ "$link" -eq 1 ]; then
    ln -s "${src%/}" "$dest"
  else
    cp -R "${src%/}" "$dest"
  fi
  echo "installed $name -> $dest"
done
