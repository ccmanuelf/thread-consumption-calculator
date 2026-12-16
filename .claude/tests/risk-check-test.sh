#!/usr/bin/env bash
# Tests for .claude/hooks/risk-check.sh: which checks it counts before a merge, and the rules around them. A stand-in
# gh answers its reads from fixture files, so nothing reaches GitHub.
# Usage: .claude/tests/risk-check-test.sh   (needs jq and git). Prints failures and a total.
set -uo pipefail
hook="$(cd "$(dirname "$0")/.." && pwd)/hooks/risk-check.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/bin"
# The hook runs in a scratch repository, so its log lands there and not in this one.
git init -q "$tmp/repo" && cd "$tmp/repo" || exit 1
log="$tmp/repo/.git/risk-check.log"
merge='gh pr merge 7 --repo owner/app --merge'
cat > "$tmp/bin/gh" <<'EOF'
#!/usr/bin/env bash
# Stand-in for gh: answers `gh api [--paginate] <path> [--jq <filter>]` from the fixture folder in $FIX.
filter='.'; path=''
while [ $# -gt 0 ]; do
  case "$1" in
    api | --paginate) ;;
    --jq) shift; filter="$1" ;;
    *) path="$1" ;;
  esac
  shift
done
case "$path" in
  */pulls/*/files) f=files ;;
  */pulls/*) f=pull ;;
  */actions/runs\?head_sha=*) f=workflow-runs ;;
  */check-runs) f=check-runs ;;
  */status) f=status ;;
  *) echo "stand-in gh: no fixture for $path" >&2; exit 1 ;;
esac
jq -r "$filter" "$FIX/$f.json"
EOF
chmod +x "$tmp/bin/gh"
fix="$tmp/fix"
pass=0; fail=0

closed=$'## Decisions for the owner\n\n- [x] A question (answered).\n'
# A pull request with head abc123, one plain file, its owner decisions closed, no commit status and no checks yet.
pr() {
  rm -rf "$fix"; mkdir "$fix"
  jq -n --arg body "$closed" '{head: {sha: "abc123"}, body: $body, additions: 10, deletions: 2}' > "$fix/pull.json"
  echo '[{"filename": "src/app.py"}]' > "$fix/files.json"
  echo '{"total_count": 0, "state": "pending"}' > "$fix/status.json"
  echo '{"workflow_runs": []}' > "$fix/workflow-runs.json"
  echo '{"check_runs": []}' > "$fix/check-runs.json"
}
add() { # fixture, jq filter, then jq arguments
  local f="$fix/$1.json" filter="$2"; shift 2
  jq "$@" "$filter" "$f" > "$tmp/next.json" && mv "$tmp/next.json" "$f"
}
workflow_run() { # run id, check suite id, workflow file, event (pull_request), status (completed),
                 # conclusion (success; null until done)
  add workflow-runs '.workflow_runs += [{id: $id, check_suite_id: $suite, path: $path, event: $e, status: $s,
    conclusion: $c}]' --argjson id "$1" --argjson suite "$2" --arg path ".github/workflows/$3" \
    --arg e "${4:-pull_request}" --arg s "${5:-completed}" --argjson c "${6:-\"success\"}"
}
check_run() { # check run id, check suite id, app, name, conclusion (null while it runs)
  add check-runs '.check_runs += [{id: $id, check_suite: {id: $suite}, app: {slug: $app}, name: $name, conclusion: $c}]' \
    --argjson id "$1" --argjson suite "$2" --arg app "$3" --arg name "$4" --argjson c "$5"
}
expect() { # expected exit (0 lets the merge run, 2 blocks it), what the case shows, for a block the words of its
           # reason, so a block for another reason fails, and the words the log must hold (none: the log stays empty)
  local got logged
  rm -f "$log"
  jq -n --arg c "$merge" '{tool_name: "Bash", tool_input: {command: $c}}' \
    | FIX="$fix" PATH="$tmp/bin:$PATH" "$hook" 2> "$tmp/reason"; got=$?
  logged="$(cat "$log" 2>/dev/null)"
  if [ "$got" = "$1" ] && { [ -z "${3:-}" ] || grep -qF "$3" "$tmp/reason"; } &&
     if [ -n "${4:-}" ]; then grep -qF "$4" <<< "$logged"; else [ -z "$logged" ]; fi; then
    pass=$((pass + 1))
  else
    fail=$((fail + 1))
    echo "FAIL want $1${3:+ ($3)}${4:+ log ($4)} got $got ($(head -c 120 "$tmp/reason")) log ($logged): $2"
  fi
  merge='gh pr merge 7 --repo owner/app --merge'
}
green() { pr; workflow_run 100 10 ci.yml; check_run 1 10 github-actions test '"success"'; }

# Which checks count. GitHub lists a job that was re-run by its latest attempt only, so a run's suite holds one
# check run per job.
green; check_run 2 10 github-actions owner-decisions '"success"'
expect 0 'every check of the only run passed'
pr; workflow_run 100 10 ci.yml; workflow_run 101 11 ci.yml
check_run 5 10 github-actions owner-decisions '"failure"'; check_run 2 10 github-actions test '"success"'
check_run 3 11 github-actions owner-decisions '"success"'; check_run 4 11 github-actions test '"success"'
expect 0 'an older run of the workflow failed, also when re-run; the newest run for the same event passed'
pr; workflow_run 100 10 ci.yml; workflow_run 101 11 ci.yml
check_run 1 10 github-actions test '"success"'; check_run 2 11 github-actions test '"failure"'
expect 2 'the newest run of the workflow failed a job the older run passed' 'not green'
pr; workflow_run 101 11 ci.yml; workflow_run 100 10 ci.yml
check_run 2 11 github-actions test '"failure"'; check_run 1 10 github-actions test '"success"'
expect 2 'the same, listed newest first' 'not green'
pr; workflow_run 100 10 ci.yml pull_request; workflow_run 101 11 ci.yml push
check_run 1 10 github-actions test '"failure"'; check_run 2 11 github-actions test '"success"'
expect 2 'a newer push run of the workflow passed; its pull_request run failed' 'not green'
pr; workflow_run 100 10 ci.yml; workflow_run 101 11 lint.yml
check_run 1 10 github-actions test '"failure"'; check_run 2 11 github-actions test '"success"'
expect 2 'a job named test failed in one workflow and passed in another' 'not green'
green; check_run 2 10 github-actions test '"failure"'; check_run 3 10 github-actions test '"success"'
expect 2 'three jobs of the newest run share a name, and the one listed first failed' 'not green'
pr; workflow_run 100 10 ci.yml; workflow_run 101 11 ci.yml
check_run 1 10 github-actions test '"success"'; check_run 2 11 github-actions test null
expect 2 'a job of the newest run is still running' 'not green'
green; check_run 2 10 github-actions docs '"skipped"'; check_run 3 10 github-actions lint '"neutral"'
expect 0 'skipped and neutral count as passed'
green; check_run 2 20 other-ci build '"failure"'; check_run 3 21 other-ci build '"success"'
expect 0 'another app ran a check twice: failed, then passed'
green; check_run 2 20 other-ci build '"success"'; check_run 3 21 other-ci build '"failure"'
expect 2 'another app ran a check twice: passed, then failed' 'not green'
green; check_run 2 30 github-actions extra '"failure"'
expect 2 'a failed check from GitHub Actions whose run is not listed' 'not green'
green; check_run 2 30 github-actions extra '"failure"'; check_run 3 31 github-actions extra '"success"'
expect 2 'the same check from GitHub Actions, runs not listed: failed, then passed' 'not green'
pr; workflow_run 100 10 ci.yml pull_request completed '"failure"'; workflow_run 101 11 ci.yml pull_request queued null
workflow_run 102 12 lint.yml; check_run 1 10 github-actions test '"failure"'; check_run 3 12 github-actions lint '"success"'
expect 2 'an older run failed and the newest run is queued, with no job started; another workflow passed' 'not green'
pr; workflow_run 100 10 ci.yml pull_request completed '"failure"'
workflow_run 101 11 ci.yml pull_request in_progress null
check_run 1 10 github-actions test '"failure"'; check_run 2 11 github-actions test '"success"'
expect 2 'the newest run is still running, though its finished jobs passed' 'not green'
pr; workflow_run 100 10 ci.yml pull_request completed '"startup_failure"'
workflow_run 102 12 lint.yml; check_run 3 12 github-actions lint '"success"'
expect 2 'a run failed before any job started; another workflow passed' 'not green'

# The rules around them, as before.
pr
expect 2 'no check ran and there is no commit status' 'no checks ran'
pr; workflow_run 100 10 ci.yml
expect 2 'a run completed with no check run, and there is no commit status' 'no checks ran'
pr; echo '{"total_count": 1, "state": "success"}' > "$fix/status.json"
expect 0 'no check ran and the commit status passed'
green; echo '{"total_count": 1, "state": "failure"}' > "$fix/status.json"
expect 2 'every check passed and the commit status failed' 'commit status is failure'
green; add pull '.body = "## Decisions for the owner\n\n- [ ] A question.\n"'
expect 2 'every check passed and an owner decision is open' '1 owner decision(s) open'
green; add pull '.body = "Nothing to decide."'
expect 2 'every check passed and the body has no Decisions for the owner section' 'no Decisions for the owner'
green; rm "$fix/pull.json"
expect 2 'the pull request cannot be read' 'could not read pull request #7'
green; merge='gh api -X PUT repos/owner/app/pulls/7/merge'
expect 2 'a merge through the API' 'not through the API'
green; add pull '.additions = 450 | .deletions = 50'
expect 0 'every check passed and 500 lines changed: logged as medium' '' 'owner/app#7 medium: 500 lines changed (over 400)'
green; add pull '.additions = 450 | .deletions = 50'; check_run 2 10 github-actions lint '"failure"'
expect 2 '500 lines changed and a check failed: blocked, not logged' 'not green'

# A high-risk path goes ahead once everything else passes, logged as high (the owner's standing rule, 2026-12-04).
green; echo '[{"filename": "backend/requirements.txt"}]' > "$fix/files.json"
expect 0 'every check passed and a manifest changed' '' 'owner/app#7 high: it changes backend/requirements.txt'
green; echo '[{"filename": ".github/workflows/ci.yml"}, {"filename": ".claude/hooks/risk-check.sh"}]' > "$fix/files.json"
expect 0 'every check passed and CI and .claude/ changed' '' 'high: it changes .claude/hooks/risk-check.sh .github/workflows/ci.yml'
green; jq -n '[".claude/a.sh", ".claude/b.sh", ".claude/c.sh", ".claude/d.sh", ".claude/e.sh", "pyproject.toml",
  "src/auth/login.py", "src/app.py"] | map({filename: .})' > "$fix/files.json"
expect 0 'seven high-risk paths changed: the log names five and counts the rest' '' \
  'high: it changes .claude/a.sh .claude/b.sh .claude/c.sh .claude/d.sh .claude/e.sh and 2 more'
green; echo '[{"filename": "backend/requirements.txt"}]' > "$fix/files.json"
check_run 2 10 github-actions lint '"failure"'
expect 2 'a manifest changed and a check failed: blocked, not logged' 'not green'
green; echo '[{"filename": "backend/requirements.txt"}]' > "$fix/files.json"
add pull '.body = "## Decisions for the owner\n\n- [ ] A question.\n"'
expect 2 'a manifest changed and an owner decision is open: blocked, not logged' '1 owner decision(s) open'

echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
