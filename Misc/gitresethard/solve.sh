#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="${1:-gitresethard/repo}"

if [ ! -d "$REPO_DIR" ]; then
  echo "Usage: $0 [path-to-git-repo]" >&2
  echo "Could not find repo at: $REPO_DIR" >&2
  exit 1
fi

commit_hash="$(git --git-dir="$REPO_DIR" fsck --full | awk '/dangling commit/ {print $3; exit}')"

if [ -z "${commit_hash:-}" ]; then
  echo "No dangling commit found. Are you using the right repo?" >&2
  exit 1
fi

echo "[*] Using repo: $REPO_DIR"
echo "[*] Found dangling commit: $commit_hash"
echo "[*] Running hidden decrypt script to get the flag..."

git --git-dir="$REPO_DIR" show "$commit_hash:carpet/shit" | bash

