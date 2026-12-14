#!/usr/bin/env bash
set -euo pipefail

# Pinned upstream gstack source for QazCord (vendored in .agents/skills/)
GSTACK_REPO="https://github.com/garrytan/gstack.git"
GSTACK_PINNED_REF="main"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/.agents/skills"
TARGET_DIR="${HOME}/.claude/skills/gstack"

mkdir -p "$(dirname "${TARGET_DIR}")"
if [ -L "${TARGET_DIR}" ] || [ -d "${TARGET_DIR}" ]; then
  rm -rf "${TARGET_DIR}"
fi
ln -s "${SKILLS_SRC}" "${TARGET_DIR}" 2>/dev/null || cp -R "${SKILLS_SRC}" "${TARGET_DIR}"

echo "Linked ${TARGET_DIR} -> ${SKILLS_SRC} (pinned source: ${GSTACK_REPO}@${GSTACK_PINNED_REF})"
