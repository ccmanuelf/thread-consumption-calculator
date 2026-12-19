#!/usr/bin/env bash
# The ledger hook (CLAUDE.md › Where the agent stops): ties an unattended run's tool calls to its claim in the task
# ledger (.claude/ledger.sh). It acts only inside a run the launcher started (.claude/run.sh sets RUN_LEDGER_TASK,
# RUN_LEDGER_EPOCH and RUN_LEDGER_DB for its Claude Code); in a live session, with none of them set, it lets
# everything through and logs nothing.
#   ledger-hook.sh fence   PreToolUse: blocks the call (exit 2) when the run no longer holds its task: another run
#                          claimed it, it was released, or its launcher has ended, at once, whatever the lease (a
#                          Claude Code a killed launcher left behind). Anything it cannot read inside a run blocks it.
#   ledger-hook.sh log     PostToolUse on Bash: after a command that ran git commit, logs the new HEAD once.
# Reads the hook's JSON on stdin. Written for the bash a Mac ships (3.2).
set -uo pipefail
input="$(cat)"
[ -n "${RUN_LEDGER_TASK:-}" ] || exit 0
cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || true
ledger="$PWD/.claude/ledger.sh"

case "${1:-}" in
  fence)
    if [ ! -x "$ledger" ]; then
      echo "Ledger check: .claude/ledger.sh is missing, so this run cannot show it still holds its task. Stop here." >&2
      exit 2
    fi
    if ! why="$("$ledger" fence "$RUN_LEDGER_TASK" "${RUN_LEDGER_EPOCH:-x}" 2>&1)"; then
      echo "Ledger check: ${why#ledger.sh: }. This run is stale: another run may be working on these files. Write \
nothing more and end the run." >&2
      exit 2
    fi
    exit 0 ;;
  log)
    command -v jq >/dev/null 2>&1 || exit 0
    cmd="$(jq -r '.tool_input.command // ""' <<< "$input" 2>/dev/null)" || exit 0
    [[ $cmd == *commit* ]] || exit 0
    [ -x "$ledger" ] && "$ledger" commit-seen "$RUN_LEDGER_TASK" "${RUN_LEDGER_EPOCH:-x}" >/dev/null 2>&1
    exit 0 ;;
  *) echo "usage: ledger-hook.sh fence | log" >&2; exit 2 ;;
esac
