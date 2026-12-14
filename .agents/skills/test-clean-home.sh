#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CLEAN_HOME="$(mktemp -d "${TMPDIR:-/tmp}/gstack-clean-home.XXXXXX")"
cleanup() {
  rm -rf "${CLEAN_HOME}"
}
trap cleanup EXIT

export HOME="${CLEAN_HOME}"
cd "${REPO_ROOT}"

echo "=== Clean HOME: ${HOME} ==="
bash .agents/skills/setup-gstack.sh

echo "=== Installed skills in \$HOME/.claude/skills/gstack ==="
ls -1 "${HOME}/.claude/skills/gstack" | grep -E '^(autoplan|careful|freeze|office-hours|plan-ceo-review|plan-design-review|plan-eng-review|qa|review|ship|unfreeze)$'

echo "=== Verifying gstack/bin and design helper ==="
GSTACK_STATE_ROOT="$("${HOME}/.claude/skills/gstack/bin/gstack-paths" --get GSTACK_STATE_ROOT)"
echo "GSTACK_STATE_ROOT=${GSTACK_STATE_ROOT}"
"${HOME}/.claude/skills/gstack/bin/gstack-skill-load" start --skill "office-hours" --model "claude"
"${HOME}/.claude/skills/gstack/bin/gstack-skill-load" preamble "${HOME}/.claude/skills/gstack/office-hours/sections/preamble.md" | head -n 3
"${HOME}/.claude/skills/gstack/bin/gstack-skill-start" --skill "qa" --model "claude"
echo "gstack-slug=$(bash "${HOME}/.claude/skills/gstack/bin/gstack-slug")"
"${HOME}/.claude/skills/gstack/design/dist/design" --version
echo "=== Clean HOME verification: PASS ==="
