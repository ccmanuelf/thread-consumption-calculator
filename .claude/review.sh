#!/usr/bin/env bash
# The separate review, run headless and read-only: the reviewer agent gets Read, Grep and Glob, no other built-in
# tools, no MCP servers and no user settings, and has no permission prompts (dontAsk with prompts set to none:
# anything that would prompt is denied) (CLAUDE.md › Where the agent stops).
# Usage: .claude/review.sh <base> <check output file> [<pull request title and body file>]
#        .claude/review.sh <base> --publication <pull request title and body file>   (before the first push)
# Prints Claude Code's JSON result; its "result" field holds the findings and the reviewer's last JSON line.
set -euo pipefail
usage='usage: .claude/review.sh <base> <check output file | --publication> [<pull request text file>]'
base="${1:?$usage}"
checks="${2:?$usage}"
prtext="${3:-}"
top="$(git rev-parse --show-toplevel)" || { echo "review.sh: not inside a git repository" >&2; exit 1; }
cd "$top"
git rev-parse --verify --quiet "$base^{commit}" >/dev/null || { echo "review.sh: unknown base $base" >&2; exit 1; }
branch="$(git branch --show-current)"
[ -n "$branch" ] || { echo "review.sh: no branch checked out (detached HEAD)" >&2; exit 1; }
if [ "$checks" = --publication ]; then
  ask="Run the publication check only, on a push of unfinished work. Its inputs follow, as raw command output."
  [ -s "$prtext" ] || { echo "review.sh: --publication needs the drafted pull request title and body" >&2; exit 1; }
else
  ask="Review this change. Its inputs follow, as raw command output."
  [ -s "$checks" ] || { echo "review.sh: no check output in $checks" >&2; exit 1; }
fi
[ -z "$prtext" ] || [ -s "$prtext" ] || { echo "review.sh: no pull request text in $prtext" >&2; exit 1; }
input="$(mktemp)"
trap 'rm -f "$input"' EXIT
{
  printf '## Branch and base\n%s, base %s\n\n' "$branch" "$base"
  printf '## Changed files\n'; git diff --name-only "$base"...HEAD; printf '\n'
  printf '## Commit messages\n'; git log --format='%H%n%B' "$base"..HEAD; printf '\n'
  printf '## Diff\n'; git diff "$base"...HEAD
  if [ -n "$prtext" ]; then printf '\n## Pull request title and body\n'; cat "$prtext"; fi
  if [ "$checks" != --publication ]; then printf '\n## Check output\n'; cat "$checks"; fi
} > "$input"
claude -p --agent reviewer --tools "Read,Grep,Glob" --strict-mcp-config --setting-sources project \
  --permission-mode dontAsk --permission-prompts none --output-format json "$ask" < "$input"
