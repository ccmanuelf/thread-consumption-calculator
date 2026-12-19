#!/usr/bin/env bash
# Tests for .claude/run.sh with a stand-in for Claude Code that replays recorded output (no model, no usage).
# Usage: .claude/tests/run-test.sh   (from anywhere; needs git and jq). Prints one line per case and a total.
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
launcher="$here/run.sh"
work="$(cd "$(mktemp -d)" && pwd -P)" # resolved: the Mac gives /var/..., which the scripts print as /private/var/...
trap 'rm -rf "$work"' EXIT
pass=0; fail=0
ok() { pass=$((pass + 1)); echo "ok   $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1${2:+: $2}"; }

# The stand-in: answer number N records its arguments on one line (calls, line breaks as spaces), its prompt (the last
# argument) whole (prompt-N) and its ledger claim (env), writes a file named by $STUB_DIR/write-N if there is one,
# commits a file with the message in $STUB_DIR/commit-N if there is one, else, when out-N is a success and there is no
# $STUB_DIR/nocommit, commits delivered-N.txt (so a normal end has delivered something), sleeps $STUB_SLEEP seconds,
# prints $STUB_DIR/out-N (and err-N to stderr) and exits with $STUB_DIR/rc-N.
stub="$work/claude"
cat > "$stub" <<'STUB'
#!/usr/bin/env bash
n=$(( $(cat "$STUB_DIR/count" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$STUB_DIR/count"
args="$*"; printf '%s\n' "${args//$'\n'/ }" >> "$STUB_DIR/calls"
printf '%s' "${@: -1}" > "$STUB_DIR/prompt-$n"
printf '%s %s\n' "${RUN_LEDGER_TASK:-}" "${RUN_LEDGER_EPOCH:-}" >> "$STUB_DIR/env"
[ ! -s "$STUB_DIR/write-$n" ] || echo "work not yet committed" > "./$(cat "$STUB_DIR/write-$n")"
[ ! -s "$STUB_DIR/script-$n" ] || bash "$STUB_DIR/script-$n"
if [ -s "$STUB_DIR/commit-$n" ]; then
  echo "commit $n" > "./committed-$n.txt"; git add "committed-$n.txt"
  git -c user.name=t -c user.email=t@t commit -q -m "$(cat "$STUB_DIR/commit-$n")"
elif [ ! -e "$STUB_DIR/nocommit" ] && grep '"subtype":"success"' "$STUB_DIR/out-$n" > /dev/null 2>&1; then
  echo "delivered $n" > "./delivered-$n.txt"; git add "delivered-$n.txt"
  git -c user.name=t -c user.email=t@t commit -q -m "deliver $n"
fi
if [ -e "$STUB_DIR/term0" ]; then trap 'exit 0' TERM # ends well on a stop, and leaves its sleep running
else trap 'kill "$!" 2>/dev/null; exit 143' TERM; fi
sleep "${STUB_SLEEP:-0}" & echo "$!" > "$STUB_DIR/sleep-pid"; wait "$!"
cat "$STUB_DIR/out-$n" 2>/dev/null
cat "$STUB_DIR/err-$n" >&2 2>/dev/null
exit "$(cat "$STUB_DIR/rc-$n" 2>/dev/null || echo 0)"
STUB
chmod +x "$stub"
# The stand-in for osascript (the stop notice): records its arguments, one line per call, in $STUB_DIR/notified. Every
# launch here uses it, so the tests never show a real notification on a Mac.
notifier="$work/notify"
printf '%s\n' '#!/usr/bin/env bash' '[ -z "${STUB_DIR:-}" ] || printf "%s | %s | %s\n" "${@: -3:1}" "${@: -2:1}" "${@: -1}" >> "$STUB_DIR/notified"' > "$notifier"
chmod +x "$notifier"; export RUN_NOTIFY_BIN="$notifier"

success='{"type":"result","subtype":"success","is_error":false,"terminal_reason":"completed","result":"done"}'
limit_event() { printf '{"type":"rate_limit_event","rate_limit_info":{"status":"rejected","resetsAt":%s,"rateLimitType":"five_hour"}}\n' "$1"; }
limit_result='{"type":"result","subtype":"error_during_execution","is_error":true,"terminal_reason":"api_error"}'

repo() { # a repository on branch feature, with the launcher and unattended rules committed; prints its path
  local r="$work/$1"; mkdir -p "$r/.claude" "$r.stub"
  cp "$launcher" "$r/.claude/run.sh"; cp "$here/ledger.sh" "$r/.claude/ledger.sh"; echo '{}' > "$r/.claude/unattended.json"
  mkdir -p "$r/.claude/hooks"; cp "$here/hooks/ledger-hook.sh" "$r/.claude/hooks/"
  git -C "$r" init -q -b main && git -C "$r" add .claude &&
    git -C "$r" -c user.name=t -c user.email=t@t commit -q -m init && git -C "$r" switch -q -c feature
  echo "$r"
}
launch() { # repo, then launcher arguments; runs it with fast waits and sets $code and $outp
  local r="$1"; shift
  outp="$(cd "$r" && STUB_DIR="$r.stub" CLAUDE_BIN="$stub" RUN_MARGIN_SECONDS=0 RUN_JITTER_SECONDS=0 \
    RUN_POLL_SECONDS=1 RUN_FALLBACK_WAIT_SECONDS="${FALLBACK:-2}" RUN_MAX_WAITS="${MAXW:-6}" \
    STUB_SLEEP="${SLEEP:-0}" .claude/run.sh "$@" 2>&1)"; code=$?
}
calls() { if [ -f "$1.stub/calls" ]; then wc -l < "$1.stub/calls" | tr -d ' '; else echo 0; fi; }
st() { cat "$(rundir "$1")status"; }
now() { date +%s; }
gone() { [ ! -e "$1/.git/unattended/lock" ] && [ ! -L "$1/.git/unattended/lock" ]; }
until_lock() { local k=0; until [ -L "$1/.git/unattended/lock" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done; }
# The task ledger (.claude/ledger.sh). led runs it in a test repository; field reads one task's column.
led() { local r="$1"; shift; ( cd "$r" && .claude/ledger.sh "$@" ); }
# db waits on a busy database as the ledger does (.timeout), so a test's write never fails against the launcher's.
db() { sqlite3 -cmd '.timeout 10000' "$1/.git/unattended/ledger.db" "$2"; }
field() { db "$1" "SELECT $2 FROM tasks WHERE id = ${3:-1};"; }
events() { db "$1" "SELECT kind FROM events ORDER BY id;" | tr '\n' ' '; }
rundir() { ls -td "$1"/.git/unattended/2*/ | head -n 1; } # the newest run (a name sorts by its process number within a second)
# A pipe into grep reads to the end (grep ... > /dev/null, never grep -q): with pipefail, grep -q stops at its first
# match, and a writer still writing then fails on the closed pipe, which fails a check that held, or passes a negated
# one that should fail (case 12 failed this way 18 times in 20 on the Mac, 2026-11-28).

# 1. A run that ends normally: one call, the step 4 flags and the note on plain command forms, status done.
r="$(repo normal)"; echo "$success" > "$r.stub/out-1"
launch "$r" "do the step"
if [ $code -eq 0 ] && [ "$(calls "$r")" = 1 ] && grep -q -- '--session-id' "$r.stub/calls" &&
   grep -q -- '--permission-mode dontAsk --permission-prompts none --settings .claude/unattended.json' "$r.stub/calls" &&
   grep -q -- '--append-system-prompt This run is unattended: .*never git -C <folder> status' "$r.stub/calls" &&
   grep -q -- 'write a handover for this plan step in your reply: a line <handover>, then five sections' "$r.stub/calls" &&
   [ "$(cat "$r.stub/prompt-1")" = "do the step" ] && st "$r" | grep '^state=done' > /dev/null; then ok "normal run"
else bad "normal run" "$outp"; fi

# 2. The limit with a reset two seconds away: waits, resumes the same session with the same flags, then done.
r="$(repo limit)"; { limit_event $(( $(now) + 2 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$success" > "$r.stub/out-2"
t0=$(now); launch "$r" "do the step"; t1=$(now)
sid="$(sed -n 's/.*--session-id \([0-9a-f-]*\).*/\1/p' "$r.stub/calls" | head -n 1)"
second="$(sed -n 2p "$r.stub/calls")"
if [ $code -eq 0 ] && [ "$(calls "$r")" = 2 ] && [ -n "$sid" ] && [[ $second == "-p --resume $sid --permission-mode dontAsk --permission-prompts none --settings .claude/unattended.json"* ]] &&
   [ $((t1 - t0)) -ge 1 ] && st "$r" | grep '^state=done' > /dev/null; then ok "limit, wait, resume, done"; else bad "limit, wait, resume" "$outp"; fi

# 3. A reset two days away: stops with exit 2 and the resume command; no second call.
r="$(repo far)"; { limit_event $(( $(now) + 172800 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
launch "$r" "do the step"
if [ $code -eq 2 ] && [ "$(calls "$r")" = 1 ] && st "$r" | grep '^state=stopped' > /dev/null &&
   st "$r" | grep '^resume=.claude/run.sh --resume ' > /dev/null; then ok "reset beyond 24 hours stops"; else bad "far reset" "$outp"; fi

# 4. An error that is not the limit: stops at once, exit 1, no retry.
r="$(repo error)"; echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"something broke"}' > "$r.stub/out-1"
echo 1 > "$r.stub/rc-1"; launch "$r" "do the step"
if [ $code -eq 1 ] && [ "$(calls "$r")" = 1 ] && st "$r" | grep '^state=failed' > /dev/null; then ok "other error, no retry"; else bad "other error" "$outp"; fi

# 5. The limit named only in the message, no reset time: the fallback wait, then resume.
r="$(repo textonly)"; echo '{"type":"result","subtype":"success","is_error":true,"result":"You'"'"'ve hit your session limit · resets 3pm"}' > "$r.stub/out-1"
echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
launch "$r" "do the step"
if [ $code -eq 0 ] && [ "$(calls "$r")" = 2 ]; then ok "limit in the message, fallback wait"; else bad "limit text" "$outp"; fi

# 6. The cap on waits: with at most 1 wait, a second limit hit stops with exit 2.
r="$(repo cap)"; for n in 1 2; do { limit_event $(( $(now) + 1 )); echo "$limit_result"; } > "$r.stub/out-$n"; echo 1 > "$r.stub/rc-$n"; done
MAXW=1 launch "$r" "do the step"
if [ $code -eq 2 ] && [ "$(calls "$r")" = 2 ] && st "$r" | grep 'again after 1 wait' > /dev/null; then ok "cap on waits"; else bad "cap" "$outp"; fi

# 7. One run per repository: a second launcher in the same repository is refused while the first runs.
r="$(repo lock)"; echo "$success" > "$r.stub/out-1"
( SLEEP=5 launch "$r" "first"; echo "$code" > "$work/lock-first" ) &
until_lock "$r"; launch "$r" "second"; wait
if [ $code -eq 1 ] && [[ $outp == *"another run is going"* ]] && [ "$(cat "$work/lock-first")" = 0 ] && [ "$(calls "$r")" = 1 ] &&
   gone "$r"; then ok "second run in one repository refused"; else bad "lock" "$outp"; fi

# 8. Two repositories at once, both stopped by the same limit: each waits by itself and both finish.
a="$(repo app)"; b="$(repo tutor)"; reset=$(( $(now) + 2 ))
for r in "$a" "$b"; do { limit_event "$reset"; echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"; done
( SLEEP=1 launch "$a" "app step"; echo "$code" > "$work/par-a" ) &
( SLEEP=1 launch "$b" "tutor step"; echo "$code" > "$work/par-b" ) &
wait
if [ "$(cat "$work/par-a")" = 0 ] && [ "$(cat "$work/par-b")" = 0 ] && [ "$(calls "$a")" = 2 ] && [ "$(calls "$b")" = 2 ] &&
   [ "$(sed -n 's/.*--session-id \([0-9a-f-]*\).*/\1/p' "$a.stub/calls")" != "$(sed -n 's/.*--session-id \([0-9a-f-]*\).*/\1/p' "$b.stub/calls")" ]; then
  ok "two repositories in parallel"; else bad "parallel"; fi

# 9. Refusals: no argument, no unattended rules, a dirty tree, main checked out. None calls Claude Code.
r="$(repo refuse)"; echo "$success" > "$r.stub/out-1"
launch "$r"; c1=$code
echo x > "$r/dirty"; launch "$r" "step"; c2=$code; rm "$r/dirty"
git -C "$r" switch -q main; launch "$r" "step"; c3=$code; git -C "$r" switch -q feature
git -C "$r" rm -q .claude/unattended.json && git -C "$r" -c user.name=t -c user.email=t@t commit -q -m rm
launch "$r" "step"; c4=$code
if [ $c1 = 1 ] && [ $c2 = 1 ] && [ $c3 = 1 ] && [ $c4 = 1 ] && [ "$(calls "$r")" = 0 ]; then ok "refusals"; else bad "refusals" "$c1 $c2 $c3 $c4"; fi

# 10. A lock left by a process that is gone is taken over.
r="$(repo stale)"; echo "$success" > "$r.stub/out-1"; mkdir -p "$r/.git/unattended"
ln -s "$(sh -c 'echo $$')" "$r/.git/unattended/lock"
launch "$r" "step"
if [ $code -eq 0 ] && gone "$r"; then ok "stale lock taken over"; else bad "stale lock" "$outp"; fi
# A lock held by a live process is refused, and left in place.
sleep 30 & holder=$!; ln -s "$holder" "$r/.git/unattended/lock"
launch "$r" "step"
if [ $code -eq 1 ] && [ "$(readlink "$r/.git/unattended/lock")" = "$holder" ]; then ok "live lock refused and kept"
else bad "live lock" "$outp"; fi
kill "$holder" 2>/dev/null; rm -f "$r/.git/unattended/lock"

# 11. --resume carries on a session the ledger recorded (a run stopped by a limit two days away), also with the
# step's own uncommitted work in the tree; a session no step ran in is refused, and so is a bad id, without calling Claude Code.
r="$(repo resume)"; { limit_event $(( $(now) + 172800 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$success" > "$r.stub/out-2"
echo wip > "$r.stub/write-1" # the step's own work not committed: the folder stays quiet (the quiet folder)
launch "$r" "do the step"; sid="$(sed -n 's/.*--session-id \([0-9a-f-]*\).*/\1/p' "$r.stub/calls" | head -n 1)"
launch "$r" --resume "$sid"
if [ $code -eq 0 ] && [ "$(sed -n 2p "$r.stub/calls" | cut -c 1-48)" = "-p --resume $sid" ]; then ok "--resume"
else bad "--resume" "$outp"; fi
launch "$r" --resume 0b8f6a1e-1111-4222-8333-944455556666; c1=$code; o1="$outp"
launch "$r" --resume not-an-id
if [ $code -eq 1 ] && [ $c1 -eq 1 ] && [[ $o1 == *"no step in this working copy's ledger ran in session"* ]] &&
   [ "$(calls "$r")" = 2 ]; then ok "--resume refuses an unknown session and a bad id"; else bad "--resume refusals" "$o1"; fi

# 12. Stopped from outside while Claude Code runs: Claude Code is stopped too, the status says so, the lock is gone,
# and the handover and the status give the time of the output it wrote before the stop (not "none").
r="$(repo term)"; echo "$success" > "$r.stub/out-1"
echo "echo '{\"type\":\"system\",\"subtype\":\"init\"}'" > "$r.stub/script-1"
( cd "$r" && STUB_DIR="$r.stub" CLAUDE_BIN="$stub" STUB_SLEEP=30 .claude/run.sh "step" >/dev/null 2>&1
  echo $? > "$work/term-code" ) &
until_lock "$r"; k=0; until [ -s "$r.stub/sleep-pid" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
kill -TERM "$(readlink "$r/.git/unattended/lock")"
wait; sleep 1
if st "$r" | grep 'interrupted' > /dev/null && gone "$r" && [ "$(cat "$work/term-code")" = 143 ] &&
   led "$r" handover-text 1 | grep 'The last attempt stopped from outside (interrupted); last output 2' > /dev/null &&
   st "$r" | grep '^last_output=2' > /dev/null &&
   [ -z "$(ps -o stat= -p "$(cat "$r.stub/sleep-pid")" | grep -v Z)" ]; then # gone, or a zombie nobody reaped
  ok "stopped from outside"; else bad "stopped from outside" "$(st "$r" 2>&1)"; fi

# 13. The limit came before the session was saved: the resume finds no conversation, so one fresh session (a new
# id) starts the step again with the handover, and the ledger logs why.
r="$(repo unsaved)"; { limit_event $(( $(now) + 1 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo '{"type":"result","subtype":"error_during_execution","is_error":true}' > "$r.stub/out-2"; echo 1 > "$r.stub/rc-2"
echo "No conversation found with session ID: x" > "$r.stub/err-2"; echo "$success" > "$r.stub/out-3"
launch "$r" "do the step"
sid="$(sed -n 's/.*--session-id \([0-9a-f-]*\).*/\1/p' "$r.stub/calls" | head -n 1)"
third="$(sed -n 3p "$r.stub/calls")"; sid3="$(sed -n 's/.*--session-id \([0-9a-f-]*\).*/\1/p' "$r.stub/calls" | sed -n 2p)"
if [ $code -eq 0 ] && [ "$(calls "$r")" = 3 ] && [[ $third == "-p --session-id "* ]] && [ -n "$sid3" ] &&
   [ "$sid3" != "$sid" ] && [[ $(cat "$r.stub/prompt-3") == "do the step"*"Do not start the step over."*"<handover>"* ]] &&
   [ "$(cat "$(rundir "$r")session-id")" = "$sid3" ]; then
  ok "unsaved session: one fresh session with the handover"; else bad "unsaved session" "$outp"; fi

# 14. A reset time already past: the fallback wait, not an instant resume.
r="$(repo past)"; { limit_event $(( $(now) - 100 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$success" > "$r.stub/out-2"
t0=$(now); FALLBACK=2 launch "$r" "do the step"; t1=$(now)
if [ $code -eq 0 ] && [ "$(calls "$r")" = 2 ] && [ $((t1 - t0)) -ge 1 ]; then ok "past reset waits the fallback"
else bad "past reset" "$outp"; fi

# 15. A 429 from the API counts as the limit; a message about another service's rate limit does not.
r="$(repo api429)"; echo '{"type":"result","subtype":"error_during_execution","is_error":true,"api_error_status":429}' > "$r.stub/out-1"
echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
launch "$r" "do the step"
if [ $code -eq 0 ] && [ "$(calls "$r")" = 2 ]; then ok "429 waits and resumes"; else bad "429" "$outp"; fi
r="$(repo ghrate)"; echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"GitHub API rate limit exceeded"}' > "$r.stub/out-1"
echo 1 > "$r.stub/rc-1"; launch "$r" "do the step"
if [ $code -eq 1 ] && [ "$(calls "$r")" = 1 ]; then ok "another service's rate limit is not the usage limit"; else bad "gh rate" "$outp"; fi

# 16. A setting that is not a whole number is refused before anything runs.
r="$(repo settings)"
outp="$(cd "$r" && STUB_DIR="$r.stub" CLAUDE_BIN="$stub" RUN_POLL_SECONDS=x .claude/run.sh "step" 2>&1)"; code=$?
if [ $code -eq 1 ] && [ "$(calls "$r")" = 0 ]; then ok "bad setting refused"; else bad "bad setting" "$outp"; fi


# 17. A run claims its step, hands Claude Code its claim, and finishes the task: task done, its claim in the
# environment, failed claims 0, the status naming the claim and the last output. The run ends before the loop's
# first renewal, and the ledger still has its last output; the end is logged once.
r="$(repo ledger)"; echo "$success" > "$r.stub/out-1"
launch "$r" "build the parser"
if [ $code -eq 0 ] && [ "$(cat "$r.stub/env")" = "1 1" ] && [ "$(field "$r" state)" = done ] &&
   [ "$(field "$r" step)" = "build the parser" ] && [ "$(field "$r" failed_claims)" = 0 ] &&
   st "$r" | grep '^ledger=task 1, claim 1 ' > /dev/null && st "$r" | grep '^last_output=' > /dev/null &&
   [ -n "$(field "$r" last_output_at)" ] && ! led "$r" status | grep 'no output yet' > /dev/null &&
   [[ $(events "$r") == "claimed running "*"done " ]] && [[ $(events "$r") != *"done done"* ]]
then ok "ledger: claim, run, done"; else bad "ledger done" "$outp $(events "$r")"; fi
# The same step again is refused before Claude Code is called: it is done.
launch "$r" "build the parser"
if [ $code -eq 1 ] && [[ $outp == *"already done"* ]] && [ "$(calls "$r")" = 1 ] && gone "$r"; then
  ok "ledger: a done step is not run again"; else bad "done again" "$outp"; fi

# 18. A failed run keeps its uncommitted work in a hidden snapshot: the file stays in the tree, the branch and the
# index are untouched, the ref is outside refs/heads; then --resume claims the same task again (claim 2).
r="$(repo snap)"; echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"broke"}' > "$r.stub/out-1"
echo 1 > "$r.stub/rc-1"; echo "notes.txt" > "$r.stub/write-1"; head0="$(git -C "$r" rev-parse HEAD)"
launch "$r" "write the notes"
snap="$(git -C "$r" for-each-ref --format='%(refname)' refs/unattended/)"
sid="$(sed -n 's/.*--session-id \([0-9a-f-]*\).*/\1/p' "$r.stub/calls" | head -n 1)"
if [ $code -eq 1 ] && [ -f "$r/notes.txt" ] && [ "$(git -C "$r" rev-parse HEAD)" = "$head0" ] &&
   [ -z "$(git -C "$r" diff --cached --name-only)" ] && [[ $snap == refs/unattended/2*/0001 ]] &&
   [ "$(git -C "$r" show "$snap:notes.txt")" = "work not yet committed" ] && [ "$(field "$r" failed_claims)" = 1 ] &&
   [ "$(field "$r" state)" = ready ]; then ok "ledger: snapshot of uncommitted work, branch untouched"
else bad "snapshot" "$outp $snap"; fi
echo "$success" > "$r.stub/out-2"; rm "$r/notes.txt"
launch "$r" --resume "$sid"
if [ $code -eq 0 ] && [ "$(sed -n 2p "$r.stub/env")" = "1 2" ] && [ "$(field "$r" state)" = done ]; then
  ok "ledger: --resume claims the session's task again"; else bad "resume claim" "$outp $(cat "$r.stub/env")"; fi

# 19. The cap: three claims of a step that each fail; the fourth launch is refused without calling Claude Code, and
# a reset by the owner lets it run.
r="$(repo cap3)"
for n in 1 2 3; do echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"broke"}' > "$r.stub/out-$n"; echo 1 > "$r.stub/rc-$n"; done
for n in 1 2 3; do launch "$r" "flaky step"; done
launch "$r" "flaky step"; c4=$code; o4="$outp"
echo "$success" > "$r.stub/out-4"; led "$r" reset "flaky step" >/dev/null; launch "$r" "flaky step"
if [ "$c4" = 1 ] && [[ $o4 == *"stopped after 3 claims"* ]] && [ $code -eq 0 ] && [ "$(calls "$r")" = 4 ]; then
  ok "ledger: stop after 3 failed claims, reset"; else bad "cap claims" "$o4 / $outp"; fi

# 20. The hard kill: the launcher is killed with -9 while Claude Code runs. Claude Code is left running, so the folder
# is not quiet (the quiet folder, 2026-11-29): a new launch names it and moves the step to a fresh folder, where it
# runs; a later launch here is refused (the step moved) until reset. Once the orphan has ended, the old status, still
# "running", is set to stopped by the next run here, and the abandoned claim counts as failed.
r="$(repo hardkill)"; echo "$success" > "$r.stub/out-1"; echo "$success" > "$r.stub/out-2"; echo "$success" > "$r.stub/out-3"
( cd "$r" && STUB_DIR="$r.stub" CLAUDE_BIN="$stub" STUB_SLEEP=30 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=3 \
  .claude/run.sh "long step" >/dev/null 2>&1 ) 2>/dev/null &
until_lock "$r"; k=0; until [ -s "$r.stub/sleep-pid" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
first="$(rundir "$r")"; kill -9 "$(readlink "$r/.git/unattended/lock")"; wait 2>/dev/null
orphan="$(cat "$first/child-pid")"
launch "$r" "long step"; c1=$code; o1="$outp"
kill "$orphan" 2>/dev/null; k=0; while kill -0 "$orphan" 2>/dev/null && [ $k -lt 50 ]; do sleep 0.2; k=$((k + 1)); done
grep -q '^state=running' "$first/status"; was_running=$?
launch "$r" "long step"; c2=$code; o2="$outp"
led "$r" reset "long step" >/dev/null; launch "$r" "long step"
if [ "$c1" = 0 ] && [[ $o1 == *"(process $orphan, task 1) still runs in this folder"*"moved: the step starts in a fresh folder"* ]] &&
   [[ $(cat "$r.stub/prompt-2") == "long step"*"<pointer>"*"The step left no handover there."* ]] &&
   [ "$c2" = 1 ] && [[ $o2 == *"moved to a fresh folder"* ]] && [ "$(calls "$r")" = 3 ] && [ $was_running = 0 ] &&
   [ $code -eq 0 ] && grep -q '^state=stopped' "$first/status" && grep -q 'without a last status' "$first/status" &&
   [[ $(events "$r") == *"moved abandoned "*"reset claimed"* ]] && [ "$(field "$r" epoch)" = 2 ] &&
   [[ $(cat "$r.stub/prompt-3") == "long step"*"<handover>"*"an earlier run of this step left none"* ]]; then
  ok "ledger: a killed launcher's Claude Code moves a second run to a fresh folder; then taken back"
else bad "hard kill" "$c1 $c2 $(calls "$r") / $o1 / $o2 / $outp / $(events "$r")"; fi

# 21. A stale run is fenced: as soon as its launcher is killed, with its lease still running for minutes, the ledger
# hook blocks the left-behind Claude Code's tool calls (exit 2); while a live launcher holds the claim, it lets them
# through.
r="$(repo fence)"; echo "$success" > "$r.stub/out-1"
( cd "$r" && STUB_DIR="$r.stub" CLAUDE_BIN="$stub" STUB_SLEEP=30 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=600 \
  .claude/run.sh "fenced step" >/dev/null 2>&1 ) 2>/dev/null &
until_lock "$r"; k=0; until [ -s "$r.stub/sleep-pid" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
hook() { ( cd "$r" && echo '{"tool_name":"Edit","tool_input":{}}' | CLAUDE_PROJECT_DIR="$r" RUN_LEDGER_TASK=1 \
  RUN_LEDGER_EPOCH=1 RUN_LEDGER_DB="$r/.git/unattended/ledger.db" .claude/hooks/ledger-hook.sh fence 2>&1 ); }
sleep 2; live="$(hook)"; live_code=$?
first="$(rundir "$r")"; cp="$(cat "$first/child-pid")"; kill -9 "$(readlink "$r/.git/unattended/lock")"; wait 2>/dev/null
stale="$(hook)"; stale_code=$?; left="$(db "$r" "SELECT lease_until - strftime('%s','now') FROM tasks;")"
kill "$cp" 2>/dev/null
if [ $live_code = 0 ] && [ $stale_code = 2 ] && [[ $stale == *"launcher"*"has ended"* ]] && [ "$left" -gt 500 ]; then
  ok "ledger: the hook fences a stale run, not a live one"; else bad "fence" "$live_code $live / $stale_code $stale"; fi

# 22. The machine sleeps: the renewing loop is stopped past the lease, then goes on. The lease is renewed late, since
# no other run claimed the task, and the run ends done.
r="$(repo sleep)"; echo "$success" > "$r.stub/out-1"
( SLEEP=6 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=2 launch "$r" "sleepy step"; echo "$code" > "$work/sleep-code" ) &
until_lock "$r"; k=0; until [ -s "$(rundir "$r")renewer-pid" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
rp="$(cat "$(rundir "$r")renewer-pid")"; kill -STOP "$rp"; sleep 4; kill -CONT "$rp"; wait
if [ "$(cat "$work/sleep-code")" = 0 ] && [[ $(events "$r") == *renewed-late* ]] && [ "$(field "$r" state)" = done ]; then
  ok "ledger: a lease that ran out during sleep is renewed"; else bad "sleep renew" "$(events "$r")"; fi

# 23. The claim is lost while the run goes on (another run took the task): the loop stops Claude Code and the run
# ends failed, without releasing a claim it no longer holds; the work it left not committed goes on a rescue branch, and
# its last status is failed, never a late write of the loop's.
r="$(repo lost)"; echo "$success" > "$r.stub/out-1"; echo "partial.txt" > "$r.stub/write-1"
( SLEEP=30 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=5 launch "$r" "contested step"; echo "$code" > "$work/lost-code" ) &
until_lock "$r"; k=0; until [ -s "$r.stub/sleep-pid" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
db "$r" "UPDATE tasks SET epoch = epoch + 1 WHERE id = 1;"
t0=$(now); wait; t1=$(now)
if [ "$(cat "$work/lost-code")" = 1 ] && st "$r" | grep 'claim on the task was lost' > /dev/null && [ $((t1 - t0)) -lt 20 ] &&
   [ "$(field "$r" epoch)" = 2 ] && [ "$(field "$r" state)" = claimed ] && gone "$r" &&
   st "$r" | grep '^state=failed$' > /dev/null && st "$r" | grep '^rescue=rescue/contested-step/' > /dev/null; then
  ok "ledger: a lost claim stops the run"; else bad "lost claim" "$(st "$r") $(events "$r")"; fi

# 25. The claim is lost at the very end (another run took the task between the last renewal and the release): the run
# ends failed, exit 1, never done, and the task stays with the other claim.
r="$(repo lostend)"; echo "$success" > "$r.stub/out-1"
( SLEEP=3 RUN_RENEW_SECONDS=100 RUN_LEASE_SECONDS=200 launch "$r" "late loss"; echo "$code" > "$work/lostend-code" ) &
until_lock "$r"; k=0; until [ -s "$r.stub/sleep-pid" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
db "$r" "UPDATE tasks SET epoch = epoch + 1 WHERE id = 1;"
wait
if [ "$(cat "$work/lostend-code")" = 1 ] && st "$r" | grep '^state=failed' > /dev/null && st "$r" | grep 'claim on the task was lost' > /dev/null &&
   ! st "$r" | grep '^state=done' > /dev/null && [ "$(field "$r" state)" = claimed ] && [ "$(field "$r" epoch)" = 2 ] && gone "$r"
then ok "ledger: a claim lost at the end ends the run failed, not done"; else bad "lost at end" "$(st "$r") $(events "$r")"; fi

# 24. Settings: a lease not above the renewal interval is refused before anything runs.
r="$(repo leaseset)"
outp="$(cd "$r" && STUB_DIR="$r.stub" CLAUDE_BIN="$stub" RUN_LEASE_SECONDS=60 RUN_RENEW_SECONDS=60 .claude/run.sh "step" 2>&1)"; code=$?
if [ $code -eq 1 ] && [ "$(calls "$r")" = 0 ] && gone "$r"; then ok "lease setting refused"; else bad "lease setting" "$outp"; fi

# The handover and the resume check. say makes a message of Claude's; ho a handover block as Claude would write it
# (objective, acceptance criteria, recent actions, files delivered, next action); hof the step's handover file.
say() { jq -c -n --arg t "$1" '{type: "assistant", message: {content: [{type: "text", text: $t}]}}'; }
ho() { printf 'Where it stands.\n<handover>\n## Objective\n%s\n## Acceptance criteria\n%s\n## Recent actions\n%s\n## Files delivered\n%s\n## Next action\n%s\n</handover>\n' "$@"; }
hof() { # the step's latest handover, from the ledger, copied to a file outside the repository; prints its path
  local f="$work/handover-$(basename "$1")-${2:-1}"; led "$1" handover-text "${2:-1}" > "$f"; echo "$f"; }
failed='{"type":"result","subtype":"error_during_execution","is_error":true,"result":"broke"}'
sids() { sed -n 's/.*--session-id \([0-9a-f-]*\).*/\1/p' "$1.stub/calls"; }
headings() { [ "$(grep -c -E '^## (Objective|Acceptance criteria|Recent actions|Files delivered|Next action)$' "$1")" = 5 ] &&
  [ "$(wc -c < "$1" | tr -d ' ')" -le 8000 ]; }
whole() { # every byte of the file belongs to a whole UTF-8 character: iconv -c drops none. A Mac's iconv without -c
  # refuses valid text whose two-byte characters start at an odd byte, so a plain iconv cannot be the check (2026-11-28).
  [ "$(iconv -c -f UTF-8 -t UTF-8 < "$1" 2>/dev/null | wc -c | tr -d ' ')" = "$(wc -c < "$1" | tr -d ' ')" ]; }

# 26. Claude's handover is kept: the last valid block of the attempt (an earlier one is replaced), inside .git so it
# is never committed, and logged; the next run of the step, after a failure, starts a fresh session (a new id) whose
# prompt is the step and then that handover.
r="$(repo hoclaude)"
{ say "$(ho "old" "old" "old" "old" "old")"; say "$(ho "Parse the file" "The parser tests pass" "Wrote parse()" "src/parse.js" "Write the tests")"
  echo "$failed"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
launch "$r" "write the parser"; c1=$code; kept="$(cat "$(hof "$r")")"; headings "$(hof "$r")"; h1=$?
launch "$r" "write the parser"
s1="$(sids "$r" | sed -n 1p)"; s2="$(sids "$r" | sed -n 2p)"
if [ $c1 = 1 ] && [ $code = 0 ] && [ "$(sed -n 2p <<< "$kept")" = "Parse the file" ] && [[ $kept != *old* ]] &&
   [ $h1 = 0 ] && [ -z "$(git -C "$r" status --porcelain)" ] && [ ! -e "$r/.git/unattended/handover" ] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM handovers WHERE source = 'claude';")" = 1 ] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'handover' AND detail LIKE 'written by Claude in attempt 1%';")" = 1 ] &&
   [ -n "$s2" ] && [ "$s2" != "$s1" ] &&
   [[ $(cat "$r.stub/prompt-2") == "write the parser"*"Do not start the step over."*"<handover>"*"## Next action"*"Write the tests"*"</handover>" ]]
then ok "handover: Claude's kept, given to the next fresh session"; else bad "handover claude" "$outp $(cat "$(hof "$r")" 2>&1)"; fi

# 27. A handover with a section missing, and one over 8000 bytes, are not kept: the launcher writes its own, with the
# five sections and the reason, and logs it.
r="$(repo hobad)"
{ say "$(printf 'x\n<handover>\n## Objective\na\n## Acceptance criteria\nb\n## Recent actions\nc\n## Files delivered\nd\n</handover>\n')"
  echo "$failed"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
launch "$r" "half a handover"; bad1="$(cat "$(hof "$r")")"
r2="$(repo holong)"; big="$(head -c 9000 /dev/zero | tr '\0' 'x')"
{ say "$(ho "a" "b" "c" "d" "$big")"; echo "$failed"; } > "$r2.stub/out-1"; echo 1 > "$r2.stub/rc-1"
launch "$r2" "a long handover"
if [[ $bad1 == "<!-- written by run.sh"*"it had no ## Next action section"*"## Objective"*"half a handover"* ]] &&
   headings "$(hof "$r")" && headings "$(hof "$r2")" && grep -q 'over 8000' "$(hof "$r2")" &&
   [ "$(db "$r2" "SELECT COUNT(*) FROM events WHERE kind = 'handover' AND detail LIKE 'written by the launcher:%over 8000%';")" = 1 ]
then ok "handover: an invalid one is replaced by the launcher's"; else bad "handover invalid" "$bad1"; fi

# 28. The launcher's handover, when Claude wrote none in the last attempt: the commits since the step started, the
# files not committed, how the attempt ended, and what Claude's last valid handover said of acceptance and the next
# action.
r="$(repo hofacts)"; { say "$(ho "o" "All six tests pass" "started" "none" "Commit the parser")"; limit_event $(( $(now) + 1 ))
  echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$failed" > "$r.stub/out-2"; echo 1 > "$r.stub/rc-2"; echo "add the parser" > "$r.stub/commit-2"; echo notes.txt > "$r.stub/write-2"
launch "$r" "build it"; f="$(cat "$(hof "$r")")"
if [ $code = 1 ] && headings "$(hof "$r")" && [[ $f == *"Claude wrote none in attempt 2"* ]] &&
   [[ $f == *"The last attempt failed (exit 1)"* ]] && [[ $f == *"1 commit(s) since the step started"*"add the parser"* ]] &&
   [[ $f == *"committed-2.txt"* ]] && [[ $f == *"?? notes.txt"* ]] && [[ $f == *"All six tests pass"* ]] &&
   [[ $f == *"Commit the parser"* ]] && [[ $f == *"## Objective"$'\n'"build it"* ]]
then ok "handover: the launcher's own from git and Claude's last"; else bad "handover facts" "$f"; fi

# 29. The resume check: a run stopped by a limit two days away; the rules change before --resume, so the session is
# not resumed: a fresh session (a new id, recorded in the ledger) starts with the handover, and the ledger says why.
r="$(repo rcrules)"; { limit_event $(( $(now) + 172800 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$success" > "$r.stub/out-2"
launch "$r" "check rules"; s1="$(sids "$r" | sed -n 1p)"
echo '{"permissions":{}}' > "$r/.claude/unattended.json" # committed, so the folder stays quiet (the quiet folder)
git -C "$r" -c user.name=t -c user.email=t@t commit -q -am "new rules"
launch "$r" --resume "$s1"; s2="$(sids "$r" | sed -n 2p)"
if [ $code = 0 ] && [ -n "$s2" ] && [ "$s2" != "$s1" ] && [ "$(field "$r" session)" = "$s2" ] &&
   [[ $(cat "$r.stub/prompt-2") == "check rules"*"<handover>"* ]] && [[ $outp == *"is not resumed: the run's instructions changed"* ]] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'fresh' AND detail LIKE '%instructions changed%';")" = 1 ]
then ok "resume check: changed rules start a fresh session"; else bad "rules changed" "$outp"; fi

# 30. The resume check: the working copy moved to another folder, so the session is not resumed.
r="$(repo rcmove)"; { limit_event $(( $(now) + 172800 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
launch "$r" "move me"; s1="$(sids "$r" | sed -n 1p)"
mv "$r" "$r-moved"; mv "$r.stub" "$r-moved.stub"; r="$r-moved"; echo "$success" > "$r.stub/out-2"
launch "$r" --resume "$s1"
if [ $code = 0 ] && [ "$(sids "$r" | sed -n 2p)" != "$s1" ] && [[ $outp == *"the working folder changed"* ]]; then
  ok "resume check: a moved folder starts a fresh session"; else bad "folder moved" "$outp"; fi

# 31. The resume check after a wait: the rules change while the run waits on the limit, so the run goes on in a fresh
# session, not the old one.
r="$(repo rcwait)"; { limit_event $(( $(now) + 4 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$success" > "$r.stub/out-2"
( launch "$r" "wait and change"; echo "$code" > "$work/rcwait-code" ) &
k=0; until [ "$(calls "$r")" = 1 ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
sleep 1; echo '{"permissions":{"deny":[]}}' > "$r/.claude/unattended.json"; wait
s1="$(sids "$r" | sed -n 1p)"; s2="$(sids "$r" | sed -n 2p)"
if [ "$(cat "$work/rcwait-code")" = 0 ] && [ "$(calls "$r")" = 2 ] && [ -n "$s2" ] && [ "$s2" != "$s1" ] &&
   ! grep -q -- '--resume' "$r.stub/calls"; then ok "resume check after a wait"; else bad "wait and change" "$(cat "$r.stub/calls")"; fi

# 32. --resume finds the session gone: one fresh session with the handover; when that run's session is gone again,
# the run ends failed instead of retrying again, and its step's next command is a fresh run (the session is gone).
r="$(repo gone2)"; { limit_event $(( $(now) + 172800 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
launch "$r" "gone twice"; s1="$(sids "$r" | sed -n 1p)"
echo "$failed" > "$r.stub/out-2"; echo 1 > "$r.stub/rc-2"; echo "No conversation found with session ID: $s1" > "$r.stub/err-2"
{ limit_event $(( $(now) + 2 )); echo "$limit_result"; } > "$r.stub/out-3"; echo 1 > "$r.stub/rc-3"
echo "$failed" > "$r.stub/out-4"; echo 1 > "$r.stub/rc-4"; echo "No conversation found with session ID: y" > "$r.stub/err-4"
launch "$r" --resume "$s1"; rn="$(basename "$(rundir "$r")")"
if [ $code = 1 ] && [ "$(calls "$r")" = 4 ] && [ "$(sed -n 2p "$r.stub/calls" | cut -c 1-48)" = "-p --resume $s1" ] &&
   [ "$(sed -n 3p "$r.stub/calls" | cut -c 1-16)" = "-p --session-id " ] && [ "$(sed -n 4p "$r.stub/calls" | cut -c 1-11)" = "-p --resume" ] &&
   st "$r" | grep 'after one fresh retry' > /dev/null &&
   [ "$(field "$r" next_command)" = ".claude/run.sh --after $rn \"<step>\" (a fresh session, with the handover)" ]
then ok "a gone session: one fresh retry, no more"; else bad "gone twice" "$outp"; fi

# 33. A session from before the resume check (its task has no session record): not resumed, a fresh session instead.
r="$(repo rcold)"; { limit_event $(( $(now) + 172800 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$success" > "$r.stub/out-2"
launch "$r" "old session"; s1="$(sids "$r" | sed -n 1p)"; db "$r" "DELETE FROM sessions;"
launch "$r" --resume "$s1"
if [ $code = 0 ] && [ "$(sids "$r" | sed -n 2p)" != "$s1" ] && [[ $outp == *"has no session record"* ]]; then
  ok "resume check: no record starts a fresh session"; else bad "no record" "$outp"; fi

# 34. The last valid block, not the last block: an attempt writes a valid handover, then one with a section missing,
# and stops at the limit; the valid one is kept. The resume after the wait writes none and commits nothing, so
# Claude's handover stays, not the launcher's.
r="$(repo hokeep)"
{ say "$(ho "Parse the file" "The parser tests pass" "Wrote parse()" "src/parse.js" "Write the tests")"
  say "$(printf 'y\n<handover>\n## Objective\na\n## Acceptance criteria\nb\n</handover>\n')"
  limit_event $(( $(now) + 1 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$failed" > "$r.stub/out-2"; echo 1 > "$r.stub/rc-2"
launch "$r" "keep the good one"; f="$(cat "$(hof "$r")")"
if [ $code = 1 ] && [ "$(sed -n 2p <<< "$f")" = "Parse the file" ] && [[ $f != *"written by run.sh"* ]] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'handover' AND detail LIKE 'written by Claude in attempt 1%later one was not valid%';")" = 1 ] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'handover' AND detail LIKE 'kept Claude''s earlier handover: Claude wrote none in attempt 2%';")" = 1 ]
then ok "handover: the last valid block, kept over an empty attempt"; else bad "handover keep" "$f"; fi

# 35. The launcher's own handover stays under 8000 bytes with its next action, whole characters only, and says how
# many files it left out: a long step, a long earlier handover, 20 commits with long subjects, many files. Run in the
# C locale and in a UTF-8 one, where a Mac's cut -c counts characters, not bytes (live test, 2026-11-28).
hobig() { # the locale
  local r e f had="${LC_ALL+x}" old="${LC_ALL-}"
  r="$(repo "hobig-$1")"; e="$(printf 'é%.0s' $(seq 1 900))"
  { say "$(ho "o" "$e" "r" "f" "$e")"; limit_event $(( $(now) + 1 )); echo "$limit_result"; } > "$r.stub/out-1"
  echo 1 > "$r.stub/rc-1"; echo "$failed" > "$r.stub/out-2"; echo 1 > "$r.stub/rc-2"
  cat > "$r.stub/script-2" <<'SCRIPT'
long="$(printf '%0120d' 0)"
for i in $(seq 1 20); do
  echo "$i" > "file-$i-$long.txt"; git add "file-$i-$long.txt"
  git -c user.name=t -c user.email=t@t commit -q -m "$(printf 'é%.0s' $(seq 1 150)) $i"
done
for i in $(seq 1 15); do echo x > "loose-$i-$long.txt"; done
SCRIPT
  export LC_ALL="$1"; launch "$r" "$(printf 'É%.0s' $(seq 1 3000))"
  if [ -n "$had" ]; then LC_ALL="$old"; else unset LC_ALL; fi
  f="$(hof "$r")"
  if [ $code = 1 ] && headings "$f" && whole "$f" &&
     [[ $(tail -n 1 "$f") == *"do not start it over." ]] && grep -q "Claude's last handover" "$f" &&
     grep -q "^  and 13 more$" "$f" && grep -q "^  and 8 more$" "$f" && grep -q "^  - and 12 more (git log)$" "$f"
  then ok "handover: the launcher's own stays under the limit ($1)"
  else bad "handover big ($1)" "$outp $(wc -c < "$f") $(tail -n 3 "$f")"; fi
}
hobig C
utf8="$(locale -a 2>/dev/null | awk 'tolower($0) ~ /^(c|en_us)\.utf-?8$/ && !n++')"
if [ -n "$utf8" ]; then hobig "$utf8"; else echo "skip handover big in a UTF-8 locale: locale -a lists none"; fi

# 36. The rescue branch: a run that ends done with a file left not committed keeps it on rescue/<step>/<UTC time>, a
# plain local branch at the run's last snapshot, named in the status file and the launcher's output; the file stays in
# the tree. A run that leaves nothing gets no rescue line and no branch. A failed run with work left gets one too.
r="$(repo rescue)"; echo "$success" > "$r.stub/out-1"; echo "left.txt" > "$r.stub/write-1"
launch "$r" "Write the notes"; c1=$code; o1="$outp"; s1="$(st "$r")"
b="$(git -C "$r" for-each-ref --format='%(refname:short)' refs/heads/rescue/)"
snap="$(git -C "$r" for-each-ref --sort=-refname --count=1 --format='%(objectname)' refs/unattended/)"
r2="$(repo norescue)"; echo "$success" > "$r2.stub/out-1"; launch "$r2" "clean step"; c2=$code
r3="$(repo rescuefail)"; echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"broke"}' > "$r3.stub/out-1"
echo 1 > "$r3.stub/rc-1"; echo "half.txt" > "$r3.stub/write-1"; launch "$r3" "fail step"; c3=$code
b3="$(git -C "$r3" for-each-ref --format='%(refname:short)' refs/heads/rescue/)"
if [ $c1 = 0 ] && [[ $b =~ ^rescue/write-the-notes/[0-9]{8}T[0-9]{6}Z$ ]] && [ -f "$r/left.txt" ] &&
   [ "$(git -C "$r" rev-parse "refs/heads/$b")" = "$snap" ] && [ "$(git -C "$r" show "$b:left.txt")" = "work not yet committed" ] &&
   [[ $s1 == *"rescue=$b (the work not committed when the run ended; a local branch; the scripts do not push it)"* ]] &&
   [[ $o1 == *"the work not committed is on the local branch $b (the scripts do not push it)"* ]] && [ "$(git -C "$r" branch --show-current)" = feature ] &&
   [ $c2 = 0 ] && [ -z "$(git -C "$r2" for-each-ref refs/heads/rescue/)" ] && ! st "$r2" | grep '^rescue=' > /dev/null &&
   [ $c3 = 1 ] && [[ $b3 == rescue/fail-step/* ]] && st "$r3" | grep "^rescue=$b3 " > /dev/null
then ok "rescue branch when a run ends with work not committed"; else bad "rescue" "$o1 / $s1 / [$b] [$b3]"; fi

# 37. The quiet flag: a run whose Claude Code writes nothing for a whole lease shows "no output since HH:MM" in its
# status file while it runs, and the ledger's status says QUIET; the ledger logs it once; the last status has no flag.
r="$(repo quiet)"; echo "$success" > "$r.stub/out-1"
( SLEEP=8 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=3 launch "$r" "silent step"; echo "$code" > "$work/quiet-code" ) &
until_lock "$r"; k=0; qs=""
until [ -n "$qs" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); qs="$(grep '^quiet=' "$(rundir "$r")status" 2>/dev/null)"; done
ls1="$(led "$r" status)"; wait
if [ "$(cat "$work/quiet-code")" = 0 ] && [[ $qs =~ ^quiet=no\ output\ since\ [0-9]{2}:[0-9]{2}\ \([0-9]+\ s\;\ a\ lease\ is\ 3\ s\),\ so\ the\ run\ may\ be\ stuck$ ]] &&
   [[ $ls1 == *"QUIET: no output since "* ]] && [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'quiet';")" = 1 ] &&
   ! st "$r" | grep '^quiet=' > /dev/null && st "$r" | grep '^state=done' > /dev/null
then ok "quiet flag: no output for a whole lease"; else bad "quiet" "[$qs] [$ls1] $(events "$r")"; fi

# 38. A run waiting at the usage limit is not flagged quiet, however long the wait: the status says waiting and has no
# quiet line, and the ledger's status says it waits.
r="$(repo quietwait)"; { limit_event $(( $(now) - 10 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$success" > "$r.stub/out-2"
( FALLBACK=7 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=2 launch "$r" "waiting step"; echo "$code" > "$work/wait-code" ) &
until_lock "$r"; k=0; until grep -q '^state=waiting' "$(rundir "$r")status" 2>/dev/null || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
sleep 4; ws="$(st "$r")"; lw="$(led "$r" status)"; wait
if [ "$(cat "$work/wait-code")" = 0 ] && [[ $ws == *state=waiting* ]] && [[ $ws != *quiet=* ]] &&
   [[ $lw == *"waiting at the usage limit since"* ]] && [[ $lw != *QUIET* ]] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'quiet';")" = 0 ]
then ok "quiet flag: not while waiting at the usage limit"; else bad "quiet wait" "$ws / $lw / $(events "$r")"; fi

# 45. The truthful state: a run the usage limit stops (reset two days away) leaves its step waiting with that reason
# and the run's own resume command; a run that fails leaves "failed: exit 1 ..." and its resume command; one that ends
# done leaves neither.
r="$(repo reasons)"; { limit_event $(( $(now) + 172800 )); echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
launch "$r" "limited step"; c1=$code; sid1="$(cat "$(rundir "$r")session-id")"; rn1="$(basename "$(rundir "$r")")"
w1="$(field "$r" wait_reason)"; n1="$(field "$r" next_command)"
echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"something broke"}' > "$r.stub/out-2"
echo 1 > "$r.stub/rc-2"; launch "$r" "failing step"; c2=$code; sid2="$(cat "$(rundir "$r")session-id")"; rn2="$(basename "$(rundir "$r")")"
w2="$(field "$r" wait_reason 2)"; n2="$(field "$r" next_command 2)"
echo "$success" > "$r.stub/out-3"; launch "$r" "good step"; c3=$code
w3="$(field "$r" "IFNULL(wait_reason, 'none') || IFNULL(next_command, 'none')" 3)"
if [ $c1 = 2 ] && [[ $w1 == "stopped: the usage limit resets at "*"more than 24 hours away" ]] &&
   [ "$n1" = ".claude/run.sh --resume $sid1 --after $rn1" ] && [ $c2 = 1 ] && [[ $w2 == "failed: exit 1; "*"something broke"* ]] &&
   [ "$n2" = ".claude/run.sh --resume $sid2 --after $rn2" ] && [ $c3 = 0 ] && [ "$w3" = nonenone ]
then ok "a stopped or failed run's step keeps why it waits and the command that moves it on"
else bad "run reasons" "$c1 $w1 | $n1 // $c2 $w2 | $n2 // $c3 $w3"; fi

# 46. The restart report at a run's start: a run killed before this one (launcher and Claude Code ended, its claim
# left) shows as lost in the next run's report, with its step back at ready and its reason, and the new run's own step
# as running; that run's own end shows
# as finished in the report of the run after it, and the lost one is not listed again; the report is kept in a file.
r="$(repo report)"; sleep 300 >/dev/null 2>&1 & hp=$!
led "$r" claim old1 "$hp" 600 3 sess-old --step "killed earlier" >/dev/null
kill "$hp"; wait "$hp" 2>/dev/null
echo "$success" > "$r.stub/out-1"; launch "$r" "second step"; o1="$outp"; c1=$code
echo "$success" > "$r.stub/out-2"; launch "$r" "third step"; o2="$outp"; c2=$code
if [ $c1 = 0 ] && [ $c2 = 0 ] && [[ $o1 == *"Restart report"*"Lost ("*"task 1 (killed earlier): abandoned"* ]] &&
   [[ $o1 == *"Open steps now (2)"*"waiting: its run old1 ended without releasing it"*"next: .claude/run.sh --resume sess-old"*"task 2: running: launcher"*"second step"* ]] &&
   [[ $o1 != *"Finished"* ]] &&
   [[ $o2 == *"Restart report"*"Finished (1)"*"(second step): done"* ]] && [[ $o2 != *abandoned* ]] &&
   [ "$(ls "$r/.git/unattended/reports/" | wc -l | tr -d ' ')" = 2 ] &&
   [ "$(field "$r" state 1)" = ready ]
then ok "restart report at a run's start: the lost run, then the finished one, each once"
else bad "run report" "$c1 $o1 // $c2 $o2"; fi

# Retries done right (2026-11-29): a temporary failure is retried in the same session after a short wait, counted in the
# ledger; the count survives a restart; a command names the run it follows, so given twice it runs once.
over='{"type":"result","subtype":"error_during_execution","is_error":true,"api_error_status":529,"result":"API Error: 529 overloaded"}'
retries() { db "$1" "SELECT COUNT(*) FROM events WHERE kind = 'retry';"; }

# 47. The API answers 529, then the retry succeeds: one retry, in the same session, and the done step has no series.
r="$(repo retryok)"; echo "$over" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
RUN_RETRY_DELAYS="1 1 1" launch "$r" "flaky step"; s1="$(sids "$r" | sed -n 1p)"
if [ $code = 0 ] && [ "$(calls "$r")" = 2 ] && [ "$(sed -n 2p "$r.stub/calls" | cut -c 1-48)" = "-p --resume $s1" ] &&
   [[ $outp == *"retry 1 of at most 3"*"after the API answered 529"* ]] && [ "$(retries "$r")" = 1 ] &&
   [ -z "$(led "$r" retry-state 1)" ] && [ "$(field "$r" state)" = done ]
then ok "a 529, then a retry in the same session that finishes the step"; else bad "retry ok" "$code $(calls "$r") $outp"; fi

# 48. Claude Code ending with no result at all is retried; a failure that is not temporary is not.
r="$(repo retrynone)"; echo 1 > "$r.stub/rc-1"
echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"something broke"}' > "$r.stub/out-2"
echo 1 > "$r.stub/rc-2"
RUN_RETRY_DELAYS="1 1 1" launch "$r" "flaky step"
if [ $code = 1 ] && [ "$(calls "$r")" = 2 ] && [ "$(retries "$r")" = 1 ] &&
   [[ $outp == *"after Claude Code ended (exit 1) with no result"* ]] &&
   [[ $(field "$r" wait_reason) == "failed: exit 1; "*"something broke"* ]] && [ -z "$(led "$r" retry-state 1)" ]
then ok "no result is retried; an ordinary failure ends the run"; else bad "retry none" "$code $(calls "$r") $outp"; fi

# 49. The waits used up: two retries (RUN_RETRY_DELAYS="1 1"), then the run ends failed with one failed claim, the
# series closed, and a resume that names the run; a window too short for the next wait ends it sooner. The resume
# command given twice runs once; a malformed --after and a zero wait are refused.
r="$(repo retryout)"; for n in 1 2 3; do echo "$over" > "$r.stub/out-$n"; echo 1 > "$r.stub/rc-$n"; done
RUN_RETRY_DELAYS="1 1" launch "$r" "flaky step"; c1=$code; rn="$(basename "$(rundir "$r")")"; s1="$(sids "$r" | sed -n 1p)"
w1="$(field "$r" wait_reason)"; n1="$(field "$r" next_command)"; f1="$(field "$r" failed_claims)"; k1="$(calls "$r")"
echo "$success" > "$r.stub/out-4"; launch "$r" --resume "$s1" --after "$rn"; c2=$code
launch "$r" --resume "$s1" --after "$rn"; c3=$code; o3="$outp"
launch "$r" --after "not-a-run" "x"; c4=$code; o4="$outp"
RUN_RETRY_DELAYS="0" launch "$r" "x"; c5=$code; o5="$outp"
r2="$(repo retrywin2)"; for n in 1 2; do echo "$over" > "$r2.stub/out-$n"; echo 1 > "$r2.stub/rc-$n"; done
RUN_RETRY_DELAYS="1 5" RUN_RETRY_WINDOW_SECONDS=3 launch "$r2" "flaky step"
if [ $c1 = 1 ] && [ "$k1" = 3 ] && [ "$f1" = 1 ] &&
   [[ $w1 == "failed: the API answered 529, and the automatic retries are used up: 2 made since"*"(at most 2, within 30 min)" ]] &&
   [ "$n1" = ".claude/run.sh --resume $s1 --after $rn" ] && [ $c2 = 0 ] && [ "$(calls "$r")" = 4 ] &&
   [ $c3 = 1 ] && [[ $o3 == *"follows run $rn, which is no longer the step's latest"* ]] &&
   [ $c4 = 1 ] && [[ $o4 == *"--after takes a run's name"* ]] && [ $c5 = 1 ] && [[ $o5 == *RUN_RETRY_DELAYS* ]] &&
   [ $code = 1 ] && [ "$(calls "$r2")" = 2 ] && [[ $(field "$r2" wait_reason) == *"used up: 1 made"*"within 3 s)" ]]
then ok "retries used up end the run with a resume that runs once; bad settings refused"
else bad "retry out" "$c1 $k1 $f1 $w1 | $n1 // $c2 $c3 $o3 // $c4 $o4 // $c5 $o5 // $code $(calls "$r2") $(field "$r2" wait_reason)"; fi

# 50. A restart does not reset the count: a launcher stopped while it waits for retry 2 leaves the series in the
# ledger; a second launcher meanwhile is refused (one run per working copy); the step's resume (naming the run) waits
# until retry 2's time, logs that it carried on, and makes it as retry 2, not retry 1.
r="$(repo retryrestart)"; for n in 1 2; do echo "$over" > "$r.stub/out-$n"; echo 1 > "$r.stub/rc-$n"; done
echo "$success" > "$r.stub/out-3"; echo 'date +%s > "$STUB_DIR/t3"' > "$r.stub/script-3"
( RUN_RETRY_DELAYS="1 8 8" launch "$r" "flaky step"; echo "$code" > "$work/rr-code" ) &
until_lock "$r"; k=0; until grep -q 'retry 2 of at most 3' "$(rundir "$r")status" 2>/dev/null || [ $k -ge 50 ]; do
  sleep 0.2; k=$((k + 1)); done
launch "$r" "another step"; c2=$code; o2="$outp"
nx="$(field "$r" retry_next_at)"; kill -TERM "$(field "$r" owner_pid)"; wait
rn="$(basename "$(rundir "$r")")"; s1="$(sids "$r" | sed -n 1p)"; n1="$(field "$r" next_command)"; rc1="$(field "$r" retry_count)"
RUN_RETRY_DELAYS="1 8 8" launch "$r" --resume "$s1" --after "$rn"
if [ "$(cat "$work/rr-code")" = 143 ] && [ $c2 = 1 ] && [[ $o2 == *"one run per working copy"* ]] &&
   [ "$n1" = ".claude/run.sh --resume $s1 --after $rn" ] && [ "$rc1" = 2 ] && [ $code = 0 ] && [ "$(calls "$r")" = 3 ] &&
   [ "$(cat "$r.stub/t3")" -ge "$nx" ] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'retry-resumed' AND detail LIKE 'carried on after a restart: retry 2 of at most 3%';")" = 1 ]
then ok "a restart carries the retry count on and waits for the retry's time"
else bad "retry restart" "$(cat "$work/rr-code") $c2 $o2 | $n1 $rc1 | $code $(calls "$r") $(cat "$r.stub/t3" 2>/dev/null) $nx | $outp"; fi

# 51. A retry that got somewhere (a commit) starts the count over; the usage limit answering closes a series.
r="$(repo retryprog)"; for n in 1 2 3; do echo "$over" > "$r.stub/out-$n"; echo 1 > "$r.stub/rc-$n"; done
echo "progress" > "$r.stub/commit-2"; echo "$success" > "$r.stub/out-4"
RUN_RETRY_DELAYS="1 1" launch "$r" "flaky step"; c1=$code; k1="$(calls "$r")"
p1="$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'retry-closed' AND detail LIKE '%got somewhere%';")"
r2="$(repo retrylimit)"; echo "$over" > "$r2.stub/out-1"; echo 1 > "$r2.stub/rc-1"
{ limit_event $(( $(now) + 3 )); echo "$limit_result"; } > "$r2.stub/out-2"; echo 1 > "$r2.stub/rc-2"
echo "$success" > "$r2.stub/out-3"
RUN_RETRY_DELAYS="1 1 1" launch "$r2" "flaky step"
if [ $c1 = 0 ] && [ "$k1" = 4 ] && [ "$p1" = 1 ] && [ $code = 0 ] && [ "$(calls "$r2")" = 3 ] &&
   [ "$(db "$r2" "SELECT COUNT(*) FROM events WHERE kind = 'retry-closed' AND detail LIKE 'the usage limit answered%';")" = 1 ]
then ok "a commit starts the retry count over; the usage limit closes a series"
else bad "retry progress" "$c1 $k1 $p1 // $code $(calls "$r2") $(events "$r2")"; fi

# 52. RUN_RETRY_DELAYS set but empty turns retries off: a 529 ends the run at once.
r="$(repo retryoff)"; echo "$over" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
RUN_RETRY_DELAYS= launch "$r" "flaky step"
if [ $code = 1 ] && [ "$(calls "$r")" = 1 ] && [ "$(retries "$r")" = 0 ] && [[ $(field "$r" wait_reason) == "failed: exit 1;"* ]]
then ok "retries off: a temporary failure ends the run"; else bad "retry off" "$code $(calls "$r") $outp"; fi

# 53. A dropped connection named only in the error's words (no API status) is retried; the same words in a normal
# answer are not read.
r="$(repo retryconn)"; echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"API Error: Connection error."}' > "$r.stub/out-1"
echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
RUN_RETRY_DELAYS="1 1" launch "$r" "flaky step"; c1=$code; k1="$(calls "$r")"
r2="$(repo retryword)"; echo '{"type":"result","subtype":"success","is_error":false,"result":"the server was overloaded"}' > "$r2.stub/out-1"
echo 1 > "$r2.stub/rc-1"
RUN_RETRY_DELAYS="1 1" launch "$r2" "wordy step"
if [ $c1 = 0 ] && [ "$k1" = 2 ] && [ "$(retries "$r")" = 1 ] && [ $code = 1 ] && [ "$(calls "$r2")" = 1 ] && [ "$(retries "$r2")" = 0 ]
then ok "a connection error is retried; the same words in a normal answer are not"
else bad "retry words" "$c1 $k1 // $code $(calls "$r2")"; fi

# 54. A Claude Code stopped by a signal (here killed outright, exit 137) with no result is not retried.
r="$(repo retrykilled)"; echo 'kill -KILL $PPID' > "$r.stub/script-1"; echo "$success" > "$r.stub/out-2"
RUN_RETRY_DELAYS="1 1" launch "$r" "flaky step"
if [ $code = 1 ] && [ "$(calls "$r")" = 1 ] && [ "$(retries "$r")" = 0 ] && [[ $(field "$r" wait_reason) == "failed: exit 137"* ]]
then ok "a killed Claude Code is not retried"; else bad "retry killed" "$code $(calls "$r") $(field "$r" wait_reason)"; fi

# 55. An attempt longer than the window starts the count over, at most 3 times a run: with one wait allowed, five
# long attempts that each fail end the run (without the restarts it ends after two, without the cap it goes on).
r="$(repo retrylong)"; for n in 1 2 3 4 5; do echo "$over" > "$r.stub/out-$n"; echo 1 > "$r.stub/rc-$n"; done
echo "$success" > "$r.stub/out-6"
SLEEP=3 RUN_RETRY_DELAYS="1" RUN_RETRY_WINDOW_SECONDS=2 launch "$r" "flaky step"
if [ $code = 1 ] && [ "$(calls "$r")" = 5 ] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'retry-closed' AND detail LIKE '%got somewhere%';")" = 3 ]
then ok "a long attempt starts the count over, three times at most"
else bad "retry long" "$code $(calls "$r") $(events "$r")"; fi

# 56. With retries off, a restart closes the step's open series and does not wait for its retry.
r="$(repo retryoffrestart)"; sleep 300 >/dev/null 2>&1 & hp=$!
led "$r" claim old1 "$hp" 600 3 sess-old --step "flaky step" >/dev/null
led "$r" retry-next 1 1 old1 1800 0 abc "the API answered 529" 600 >/dev/null; led "$r" release 1 1 old1 interrupted killed
kill "$hp"; wait "$hp" 2>/dev/null
echo "$success" > "$r.stub/out-1"; t0="$(now)"; RUN_RETRY_DELAYS= launch "$r" "flaky step"; t1="$(now)"
if [ $code = 0 ] && [ "$(calls "$r")" = 1 ] && [ $((t1 - t0)) -lt 30 ] &&
   [ "$(db "$r" "SELECT COUNT(*) FROM events WHERE kind = 'retry-closed' AND detail LIKE 'retries are off%';")" = 1 ]
then ok "retries off: a restart closes the open series and waits for nothing"
else bad "retry off restart" "$code $(calls "$r") $((t1 - t0)) $(events "$r")"; fi

# 57. A claim lost while the run waits to retry: no further attempt starts, and the run ends saying so.
r="$(repo retrylost)"; echo "$over" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
( RUN_RENEW_SECONDS=1 RUN_RETRY_DELAYS="6" launch "$r" "flaky step"; echo "$code" > "$work/rl-code" ) &
until_lock "$r"; k=0; until grep -q 'retry 1 of at most 1' "$(rundir "$r")status" 2>/dev/null || [ $k -ge 50 ]; do
  sleep 0.2; k=$((k + 1)); done
db "$r" "UPDATE tasks SET epoch = epoch + 1 WHERE id = 1;"; wait
if [ "$(cat "$work/rl-code")" = 1 ] && [ "$(calls "$r")" = 1 ] && st "$r" | grep 'while this run waited' > /dev/null
then ok "a claim lost during a retry wait starts no further attempt"
else bad "retry lost" "$(cat "$work/rl-code") $(calls "$r") $(st "$r")"; fi

# The quiet folder (2026-11-29). resume_args prints the arguments of the newest run's resume line; fresh_dir the fresh
# folder a move made (one); broke is an attempt that fails with nothing temporary in it.
resume_args() { sed -n 's/^resume=\.claude\/run\.sh //p' "$(rundir "$1")status"; }
fresh_dir() { ls -d "$1-runs"/*/ 2>/dev/null | head -n 1; }
# a fresh folder is a worktree: its .git is a file, its ledger and runs are in its own git dir
wdb() { sqlite3 -cmd '.timeout 10000' "$(git -C "$1" rev-parse --absolute-git-dir)/unattended/ledger.db" "$2"; }
wstatus() { cat "$(ls -td "$(git -C "$1" rev-parse --absolute-git-dir)"/unattended/2*/ | head -n 1)status"; }
broke='{"type":"result","subtype":"error_during_execution","is_error":true,"result":"broke"}'

# 58. A resume on the step's own leftovers (files its last run left not committed) runs in place.
r="$(repo qfown)"; echo "$broke" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo left.txt > "$r.stub/write-1"
echo "$success" > "$r.stub/out-2"
launch "$r" "own step"; c1=$code; read -r -a ra <<< "$(resume_args "$r")"
launch "$r" "${ra[@]}"
if [ "$c1" = 1 ] && [ $code = 0 ] && [ "$(calls "$r")" = 2 ] && [ -z "$(fresh_dir "$r")" ] &&
   grep -- '--resume' <(sed -n 2p "$r.stub/calls") > /dev/null && [ -n "$(field "$r" left_tree)" ]
then ok "quiet folder: a resume on the step's own leftovers runs in place"
else bad "quiet folder own" "$c1 $code $(calls "$r") $(fresh_dir "$r") / $outp"; fi

# 59. A change the step did not make: the resume moves to a fresh worktree beside the repository, on a new branch, and
# the fresh session's prompt carries the pointer (old folder, branch, the changed file, the snapshot, the handover);
# the old folder is left as it is, its status says moved, and the same resume command given again is refused.
r="$(repo qfmove)"; echo "$broke" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo left.txt > "$r.stub/write-1"
echo "$success" > "$r.stub/out-2"
launch "$r" "move step"; read -r -a ra <<< "$(resume_args "$r")"
echo "the owner's edit" > "$r/owner.txt"
launch "$r" "${ra[@]}"; c2=$code; o2="$outp"; f="$(fresh_dir "$r")"; f="${f%/}"; old="$(rundir "$r")"
launch "$r" "${ra[@]}"; c3=$code; o3="$outp"
nb="$(git -C "$f" branch --show-current 2>/dev/null)"
if [ "$c2" = 0 ] && [ "$(calls "$r")" = 2 ] && [ -n "$f" ] && [[ $f == "$r-runs/move-step-"* ]] &&
   [[ $nb == feature-fresh-* ]] && [ "$(git -C "$f" rev-parse HEAD^)" = "$(git -C "$r" rev-parse HEAD)" ] &&
   [ -z "$(git -C "$f" status --porcelain)" ] && [ -f "$r/owner.txt" ] && [ -f "$r/left.txt" ] &&
   grep -- '--session-id' <(sed -n 2p "$r.stub/calls") > /dev/null &&
   [[ $(cat "$r.stub/prompt-2") == "move step"*"<pointer>"*"The old folder: $r "*"owner.txt"*"refs/unattended/"*"<handover>"*"</pointer>" ]] &&
   grep '^state=moved$' "$old/status" > /dev/null && grep "^moved_to=$f (branch $nb)" "$old/status" > /dev/null &&
   [[ $(field "$r" wait_reason) == "moved to a fresh folder: to $f (branch $nb"* ]] &&
   [ "$c3" = 1 ] && [[ $o3 == *"moved to a fresh folder"* ]] && [ "$(calls "$r")" = 2 ] &&
   [ "$(wdb "$f" "SELECT COUNT(*) FROM events WHERE kind = 'moved-from';")" = 1 ] &&
   wstatus "$f" | grep "^moved_from=$r$" > /dev/null && wstatus "$f" | grep '^state=done$' > /dev/null &&
   [[ $(led "$r" report) == *"Moved to a fresh folder"* ]]
then ok "quiet folder: a change the step did not make moves it to a fresh folder, with the pointer"
else bad "quiet folder move" "$c2 $c3 $(calls "$r") f=$f nb=$nb / $o2 / $o3 / $(field "$r" wait_reason)"; fi

# 60. After the move, reset sets the step back here: the folder as it is counts as the step's own, so it runs in place.
echo "$success" > "$r.stub/out-3"; led "$r" reset "move step" >/dev/null; launch "$r" "move step"
if [ $code = 0 ] && [ "$(calls "$r")" = 3 ] && [ "$(ls -d "$r-runs"/*/ | wc -l | tr -d ' ')" = 1 ]
then ok "quiet folder: reset after a move runs the step in place"; else bad "quiet folder reset" "$code $(calls "$r") / $outp"; fi

# 60b. In the fresh folder, every fresh session of the step gets the pointer, also one that follows a handover kept
# there: an attempt there fails, and the next run, a fresh session, has the handover and the pointer.
r="$(repo qfagain)"; echo "$broke" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo left.txt > "$r.stub/write-1"
echo "$broke" > "$r.stub/out-2"; echo 1 > "$r.stub/rc-2"; echo "$success" > "$r.stub/out-3"
launch "$r" "again step"; read -r -a ra <<< "$(resume_args "$r")"; echo mine > "$r/owner.txt"
launch "$r" "${ra[@]}"; c2=$code; f="$(fresh_dir "$r")"; f="${f%/}"
fr="$(sed -n 's/^resume=\.claude\/run\.sh --resume [0-9a-f-]* --after //p' <<< "$(wstatus "$f")")"
outp="$(cd "$f" && STUB_DIR="$r.stub" CLAUDE_BIN="$stub" .claude/run.sh --after "$fr" "again step" 2>&1)"; code=$?
if [ "$c2" = 1 ] && [ $code = 0 ] && [ "$(calls "$r")" = 3 ] &&
   [[ $(cat "$r.stub/prompt-3") == "again step"*"This plan step was started before"*"<handover>"*"</handover>"*"<pointer>"*"The old folder: $r "*"</pointer>" ]]
then ok "quiet folder: a later fresh session in the fresh folder gets the handover and the pointer"
else bad "quiet folder again" "$c2 $code $(calls "$r") fr=$fr / $outp"; fi

# 61. Files not committed for a step that never ran here are the owner's own work: refused, as before; files another
# step's last run left move the new step to a fresh folder.
r="$(repo qfowner)"; echo "mine" > "$r/mine.txt"; launch "$r" "new step"; c1=$code; o1="$outp"; rm "$r/mine.txt"
echo "$broke" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo left.txt > "$r.stub/write-1"
echo "$success" > "$r.stub/out-2"
launch "$r" "step a"; launch "$r" "step b"
if [ "$c1" = 1 ] && [[ $o1 == *"has not run here before"* ]] && [ $code = 0 ] && [ "$(calls "$r")" = 2 ] &&
   [ -n "$(fresh_dir "$r")" ] && [[ $outp == *"another step's last run left here (step a)"* ]]
then ok "quiet folder: the owner's changes refuse a new step; another step's leftovers move it"
else bad "quiet folder owner" "$c1 $code $(calls "$r") / $o1 / $outp"; fi

# 62. A clean tree is quiet, a commit of the owner's included: the resume runs in place.
r="$(repo qfclean)"; echo "$broke" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
launch "$r" "clean step"; read -r -a ra <<< "$(resume_args "$r")"
echo x > "$r/own.txt"; git -C "$r" add own.txt; git -C "$r" -c user.name=t -c user.email=t@t commit -q -m own
launch "$r" "${ra[@]}"
if [ $code = 0 ] && [ "$(calls "$r")" = 2 ] && [ -z "$(fresh_dir "$r")" ]
then ok "quiet folder: a clean tree runs in place"; else bad "quiet folder clean" "$code $(calls "$r") / $outp"; fi

# 63. A change while the run waits at the usage limit: the run ends stopped and the step moves to a fresh folder.
r="$(repo qflimit)"; { limit_event "$(( $(now) + 4 ))"; echo "$limit_result"; } > "$r.stub/out-1"
echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
( launch "$r" "wait step"; echo "$code" > "$work/qw-code"; printf '%s' "$outp" > "$work/qw-out" ) &
until_lock "$r"; k=0; until grep -q '^state=waiting' "$(rundir "$r")status" 2>/dev/null || [ $k -ge 50 ]; do
  sleep 0.2; k=$((k + 1)); done
old="$(rundir "$r")"; sleep 0.5; echo "meanwhile" > "$r/meanwhile.txt"; wait
f="$(fresh_dir "$r")"
if [ "$(cat "$work/qw-code")" = 0 ] && [ "$(calls "$r")" = 2 ] && [ -n "$f" ] && grep '^state=moved$' "$old/status" > /dev/null &&
   [[ $(cat "$r.stub/prompt-2") == *"changed in this folder while the run waited"*"meanwhile.txt"* ]] &&
   [[ $(events "$r") == *"stopped moved"* ]]
then ok "quiet folder: a change during a wait moves the step"
else bad "quiet folder limit" "$(cat "$work/qw-code") $(calls "$r") f=$f / $(cat "$work/qw-out") / $(events "$r")"; fi

# 64. A change during a retry wait (the API answered 529) moves the step too; the step's tree here stays the one from
# before the change, so the change is never taken for the step's own; the old run's status keeps its session.
r="$(repo qfretry)"; echo "$over" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo "$success" > "$r.stub/out-2"
( RUN_RETRY_DELAYS="4" launch "$r" "retry step"; echo "$code" > "$work/qr-code"; printf '%s' "$outp" > "$work/qr-out" ) &
until_lock "$r"; k=0; until grep -q '^state=waiting' "$(rundir "$r")status" 2>/dev/null || [ $k -ge 50 ]; do
  sleep 0.2; k=$((k + 1)); done
old="$(rundir "$r")"; sleep 0.5; echo "meanwhile" > "$r/meanwhile.txt"; wait
f="$(fresh_dir "$r")"
if [ "$(cat "$work/qr-code")" = 0 ] && [ "$(calls "$r")" = 2 ] && [ -n "$f" ] && grep '^state=moved$' "$old/status" > /dev/null &&
   grep '^session=' "$old/status" > /dev/null && ! grep '^resume=' "$old/status" > /dev/null &&
   [ "$(field "$r" left_tree)" = "$(git -C "$r" rev-parse 'HEAD^{tree}')" ] &&
   [[ $(cat "$work/qr-out") == *"retry 1 of at most 1"*"this folder is not quiet: files changed"* ]]
then ok "quiet folder: a change during a retry wait moves the step; the step's tree is the one from before"
else bad "quiet folder retry" "$(cat "$work/qr-code") $(calls "$r") f=$f / $(field "$r" left_tree) / $(cat "$work/qr-out")"; fi

# 65. A launcher that has moved the step twice refuses a third move (RUN_MOVES, carried across each move), and a done
# step with a change in the folder is refused as done, not moved.
r="$(repo qfbound)"; echo "$success" > "$r.stub/out-1"; launch "$r" "bounded"; d1=$code
echo "x" > "$r/x.txt"; launch "$r" "bounded"; d2=$code; o2="$outp"
led "$r" reset "bounded" >/dev/null; git -C "$r" add x.txt; git -C "$r" -c user.name=t -c user.email=t@t commit -q -m x
echo 1 > "$r.stub/rc-2"; echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"broke"}' \
  > "$r.stub/out-2"; launch "$r" "bounded"; f2=$code
echo "$success" > "$r.stub/out-3"; echo "y" > "$r/y.txt"; RUN_MOVES=2 launch "$r" "bounded"; m=$code; om="$outp"
if [ $d1 = 0 ] && [ $d2 = 1 ] && [[ $o2 == *"already done"* ]] && [ $f2 = 1 ] && [ -z "$(fresh_dir "$r")" ] &&
   [ $m = 1 ] && [[ $om == *"has already moved 2 times from this command"* ]] && [ -z "$(fresh_dir "$r")" ]
then ok "quiet folder: a done step is refused, not moved; a third move from one command is refused"
else bad "quiet folder bound" "$d1 $d2 $f2 $m / $o2 / $om"; fi

# 66. Nothing delivered: a normal end with no commit since the step began is not done. The step waits (stopped, exit
# 3) with its resume command and is not counted as a failed claim; a file left not committed goes to a rescue branch;
# a resume that then commits ends done.
r="$(repo nothing)"; echo "$success" > "$r.stub/out-1"; touch "$r.stub/nocommit"; echo left.txt > "$r.stub/write-1"
base="$(git -C "$r" rev-parse HEAD)"; launch "$r" "write the parser"; c1=$code; o1="$outp"
sid="$(st "$r" | sed -n 's/^session=//p')"; s1="$(field "$r" state)"; w1="$(field "$r" wait_reason)"
n1="$(field "$r" next_command)"; f1="$(field "$r" failed_claims)"
b="$(git -C "$r" for-each-ref --format='%(refname:short)' refs/heads/rescue/)"
st1="$(st "$r")"; h1="$(git -C "$r" rev-parse HEAD)"
rm -f "$r.stub/nocommit" "$r/left.txt"; echo "$success" > "$r.stub/out-2"
launch "$r" --resume "$sid"; c2=$code
if [ $c1 = 3 ] && [ "$s1" = ready ] && [ "$f1" = 0 ] && [[ $w1 == "stopped: "*"delivered nothing: no commit since ${base:0:12}"* ]] &&
   [[ $n1 == ".claude/run.sh --resume $sid"* ]] && grep '^state=stopped$' <<< "$st1" > /dev/null &&
   grep "^resume=.claude/run.sh --resume $sid" <<< "$st1" > /dev/null && [[ $b == rescue/write-the-parser/* ]] &&
   [[ $o1 == *"delivered nothing"* ]] && [ "$h1" = "$base" ] && [ "$(git -C "$r" show "$b:left.txt" 2>/dev/null)" = "work not yet committed" ] &&
   [ $c2 = 0 ] && [ "$(field "$r" state)" = done ]
then ok "nothing delivered: the step waits (exit 3), its work rescued; a resume that commits ends done"
else bad "nothing delivered" "$c1 $s1 f=$f1 / $w1 / $n1 / b=$b / c2=$c2 $(field "$r" state) / $o1"; fi

# 67. A commit by an earlier run of the same step counts: a fresh run of a step that already committed, and ends
# normally with no new commit, still ends done (delivered is measured from where the step began, not from this run).
r="$(repo earlier)"; echo "$failed" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo "add the lexer" > "$r.stub/commit-1"
launch "$r" "write the lexer"; c1=$code
touch "$r.stub/nocommit"; echo "$success" > "$r.stub/out-2"
launch "$r" "write the lexer"; c2=$code
if [ $c1 = 1 ] && [ $c2 = 0 ] && [ "$(field "$r" state)" = done ]; then ok "nothing delivered: an earlier run's commit counts"
else bad "earlier commit counts" "$c1 $c2 $(field "$r" state) / $outp"; fi

# 68. A step that committed and then moved to a fresh folder keeps its base: the fresh run that ends normally with no
# new commit still ends done, and the fresh ledger holds the old folder's base, not the fresh folder's start.
r="$(repo movedbase)"; base="$(git -C "$r" rev-parse HEAD)"
echo "$broke" > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; echo "add the scanner" > "$r.stub/commit-1"
launch "$r" "write the scanner"; c1=$code; read -r -a ra <<< "$(resume_args "$r")"
echo "the owner's edit" > "$r/owner.txt"; touch "$r.stub/nocommit"; echo "$success" > "$r.stub/out-2"
launch "$r" "${ra[@]}"; c2=$code; f="$(fresh_dir "$r")"; f="${f%/}"
if [ $c1 = 1 ] && [ $c2 = 0 ] && [ -n "$f" ] && [ "$(calls "$r")" = 2 ] &&
   [ "$(wdb "$f" "SELECT state FROM tasks;")" = done ] &&
   [ "$(wdb "$f" "SELECT base_commit FROM sessions;")" = "$base" ] && [ "$(git -C "$f" rev-parse HEAD)" != "$base" ]
then ok "nothing delivered: a step that committed and then moved keeps its base, and ends done"
else bad "moved base" "$c1 $c2 $f $(calls "$r") $(wdb "$f" "SELECT state, base_commit FROM tasks, sessions;" 2>&1) / $outp"; fi

# 69. A branch rewritten so it no longer holds the step's base: what the run delivered cannot be told, so the step
# waits (exit 3) and says why, rather than ending done.
r="$(repo rewritten)"; echo "$success" > "$r.stub/out-1"; touch "$r.stub/nocommit"
echo 'git -c user.name=t -c user.email=t@t commit -q --amend -m rewritten' > "$r.stub/script-1"
launch "$r" "rewrite the start"; w="$(field "$r" wait_reason)"
if [ $code = 3 ] && [ "$(field "$r" state)" = ready ] && [[ $w == *"what it delivered cannot be told: its branch no longer holds"* ]]
then ok "nothing delivered: a branch that no longer holds the step's base waits, with why"
else bad "rewritten branch" "$code $(field "$r" state) / $w / $outp"; fi

# 70. The time cap: a call that writes nothing for RUN_HANG_SECONDS is stopped (well before it would end); the run ends
# stopped (exit 4) with the resume command, not a failed claim, and shows one notice; the resume finishes the step.
r="$(repo hang)"; echo "$success" > "$r.stub/out-1"; echo "$success" > "$r.stub/out-2"; t0="$(now)"
RUN_HANG_SECONDS=3 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=2 SLEEP=40 launch "$r" "slow step"; c1=$code; o1="$outp"
t1=$(( $(now) - t0 )); sid="$(st "$r" | sed -n 's/^session=//p')"; w1="$(field "$r" wait_reason)"
n1="$(field "$r" next_command)"; f1="$(field "$r" failed_claims)"; nt1="$(cat "$r.stub/notified" 2>/dev/null)"
launch "$r" --resume "$sid"; c2=$code
if [ $c1 = 4 ] && [ $t1 -lt 30 ] && [ "$(calls "$r")" = 2 ] && [ "$f1" = 0 ] &&
   [[ $w1 == "stopped: Claude Code wrote no output for 3 s (none since "*"so the launcher stopped it"* ]] &&
   [[ $n1 == ".claude/run.sh --resume $sid"* ]] && [ "$(wc -l <<< "$nt1" | tr -d ' ')" = 1 ] &&
   [[ $nt1 == "Claude Code wrote no output"*" | hang: run stopped (exit 4) | slow step" ]] &&
   [ $c2 = 0 ] && [ "$(field "$r" state)" = done ] && [ "$(wc -l < "$r.stub/notified" | tr -d ' ')" = 1 ]
then ok "time cap: a call with no output is stopped; the step waits with its resume command and one notice"
else bad "time cap" "$c1 ${t1}s $(calls "$r") f=$f1 / $w1 / $n1 / [$nt1] / c2=$c2 $(field "$r" state) / $o1"; fi

# 71. Output keeps a call alive: one that writes something every second runs past the cap and ends done; with the cap
# set to 0, a silent call also runs to its end (0 is no cap, not a cap of no seconds); neither shows a notice.
r="$(repo alive)"; echo "$success" > "$r.stub/out-1"
echo '( for i in 1 2 3 4 5 6 7; do echo "{\"type\":\"system\",\"subtype\":\"tick\"}"; sleep 1; done ) &' > "$r.stub/script-1"
RUN_HANG_SECONDS=3 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=2 SLEEP=7 launch "$r" "busy step"; a1=$code
r2="$(repo capoff)"; echo "$success" > "$r2.stub/out-1"
RUN_HANG_SECONDS=0 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=2 SLEEP=5 launch "$r2" "silent step"; a2=$code
RUN_HANG_SECONDS=1 RUN_RENEW_SECONDS=1 launch "$r2" "x"; a3=$code; o3="$outp"
if [ $a1 = 0 ] && [ "$(field "$r" state)" = done ] && [ $a2 = 0 ] && [ "$(field "$r2" state)" = done ] &&
   [ ! -e "$r.stub/notified" ] && [ ! -e "$r2.stub/notified" ] && [ $a3 = 1 ] &&
   [[ $o3 == *"RUN_HANG_SECONDS must be 0 (no time cap) or above RUN_RENEW_SECONDS"* ]]
then ok "time cap: output keeps a call alive; 0 turns the cap off; a cap under the renewal is refused"
else bad "time cap alive" "$a1 $(field "$r" state) $a2 $(field "$r2" state) $a3 / $o3"; fi

# 72. The stop notice: a failed run and a run that delivered nothing each show one, with the repository, the step and
# why (quotes and backslashes as they are, line breaks as spaces, one line each); a done run and a run stopped by kill
# show none; RUN_NOTIFY=0 shows none.
r="$(repo notice)"; echo '{"type":"result","subtype":"error_during_execution","is_error":true,"result":"said \"no\" \\ here"}' \
  > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"; launch "$r" "the \"quoted\" step"; n1="$(cat "$r.stub/notified" 2>/dev/null)"
r2="$(repo notice2)"; echo "$success" > "$r2.stub/out-1"; touch "$r2.stub/nocommit"; launch "$r2" "empty
step"; e2=$code
n2="$(cat "$r2.stub/notified" 2>/dev/null)"
r3="$(repo notice3)"; echo "$success" > "$r3.stub/out-1"; launch "$r3" "good step"; e3=$code
r4="$(repo notice4)"; echo "$success" > "$r4.stub/out-1"
( cd "$r4" && STUB_DIR="$r4.stub" CLAUDE_BIN="$stub" STUB_SLEEP=30 .claude/run.sh "killed step" >/dev/null 2>&1
  echo $? > "$work/n4-code" ) &
until_lock "$r4"; k=0; until [ -s "$r4.stub/sleep-pid" ] || [ $k -ge 50 ]; do sleep 0.2; k=$((k + 1)); done
kill -TERM "$(readlink "$r4/.git/unattended/lock")"; wait
r5="$(repo notice5)"; echo "$success" > "$r5.stub/out-1"; touch "$r5.stub/nocommit"; RUN_NOTIFY=0 launch "$r5" "off step"
e5=$code; RUN_NOTIFY=2 launch "$r5" "x"; e6=$code
if [ "$(wc -l <<< "$n1" | tr -d ' ')" = 1 ] &&
   [[ $n1 == *' | notice: run failed (exit 1) | the "quoted" step' ]] && [[ $n1 == *'said "no" \ here'* ]] &&
   [ $e2 = 3 ] && [ "$(wc -l <<< "$n2" | tr -d ' ')" = 1 ] && [[ $n2 == *' | notice2: run stopped (exit 3) | empty step' ]] &&
   [[ $n2 == *"delivered nothing"* ]] &&
   [ $e3 = 0 ] && [ ! -e "$r3.stub/notified" ] && [ "$(cat "$work/n4-code")" = 143 ] && [ ! -e "$r4.stub/notified" ] &&
   [ $e5 = 3 ] && [ ! -e "$r5.stub/notified" ] && [ $e6 = 1 ]
then ok "stop notice: failed and nothing delivered show one; done, killed and RUN_NOTIFY=0 show none"
else bad "stop notice" "[$n1] [$e2 $n2] $e3 $(cat "$work/n4-code") $e5 $e6"; fi

# 73. A stopped call that exits 0 is still a time-cap stop (exit 4, not retried), and the stop reaches the processes the
# call started (the stand-in's own sleep, left running by it, is gone afterwards).
r="$(repo hang0)"; echo "$success" > "$r.stub/out-1"; touch "$r.stub/term0" "$r.stub/nocommit"
RUN_HANG_SECONDS=3 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=2 SLEEP=40 launch "$r" "stubborn step"; sp="$(cat "$r.stub/sleep-pid")"
if [ $code = 4 ] && [ "$(calls "$r")" = 1 ] && [ "$(field "$r" state)" = ready ] && [ -n "$sp" ] && ! kill -0 "$sp" 2>/dev/null
then ok "time cap: a stopped call that exits 0 still waits (exit 4); the processes it started are stopped too"
else bad "time cap exit 0" "$code $(calls "$r") $(field "$r" state) sleep=$sp / $outp"; kill "$sp" 2>/dev/null; fi

# 74. The time cap never counts a wait: a wait at the usage limit longer than the cap ends in a resume that finishes.
r="$(repo hangwait)"; { limit_event "$(( $(now) + 6 ))"; echo "$limit_result"; } > "$r.stub/out-1"; echo 1 > "$r.stub/rc-1"
echo "$success" > "$r.stub/out-2"
RUN_HANG_SECONDS=3 RUN_RENEW_SECONDS=1 RUN_LEASE_SECONDS=2 launch "$r" "patient step"
if [ $code = 0 ] && [ "$(calls "$r")" = 2 ] && [ "$(field "$r" state)" = done ] && [ ! -e "$r.stub/notified" ]
then ok "time cap: a wait at the usage limit longer than the cap is not counted"
else bad "time cap wait" "$code $(calls "$r") $(field "$r" state) / $outp"; fi

echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
