#!/usr/bin/env bash
# Tests for .claude/ledger.sh and .claude/hooks/ledger-hook.sh, in throwaway repositories (no model, no usage).
# Usage: .claude/tests/ledger-test.sh   (from anywhere; needs git, jq and sqlite3). Prints one line per case and a total.
# The launcher's use of the ledger (claims, the hard kill, sleep, a lost claim, the cap, the handover and the resume
# check) is in run-test.sh.
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
work="$(cd "$(mktemp -d)" && pwd -P)" # resolved: the Mac gives /var/..., which the scripts print as /private/var/...
holders=""
trap 'for p in $holders; do kill "$p" 2>/dev/null; done; rm -rf "$work"' EXIT
pass=0; fail=0
ok() { pass=$((pass + 1)); echo "ok   $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1${2:+: $2}"; }

repo() { # a repository with the ledger, its hook and an ignored file name; prints its path
  local r="$work/$1"; mkdir -p "$r/.claude/hooks"
  cp "$here/ledger.sh" "$r/.claude/"; cp "$here/hooks/ledger-hook.sh" "$r/.claude/hooks/"
  printf 'secret.env\n' > "$r/.gitignore"
  git -C "$r" init -q -b main && git -C "$r" add .claude .gitignore &&
    git -C "$r" -c user.name=t -c user.email=t@t commit -q -m init && git -C "$r" switch -q -c feature
  echo "$r"
}
L() { ( cd "$r" && .claude/ledger.sh "$@" ); } # runs the ledger in $r; its exit code is the ledger's
q() { sqlite3 -cmd '.timeout 10000' "$r/.git/unattended/ledger.db" "$1"; } # waits on a busy database, as the ledger does
kinds() { q "SELECT kind FROM events ORDER BY id;" | tr '\n' ' '; }
holder() { sleep 300 & holders="$holders $!"; h=$!; } # a live process to stand for a launcher or a Claude Code
dead() { sh -c 'echo $$'; } # the number of a process that has ended
hook() { # mode, task, epoch, JSON: runs the hook as Claude Code would inside a run; sets $out and $code
  out="$(cd "$r" && printf '%s' "$4" | CLAUDE_PROJECT_DIR="$r" RUN_LEDGER_TASK="$2" RUN_LEDGER_EPOCH="$3" \
    RUN_LEDGER_DB="$r/.git/unattended/ledger.db" .claude/hooks/ledger-hook.sh "$1" 2>&1)"; code=$?
}

# 1. A claim prints the task and its epoch; a second claim while a live launcher holds a task is refused (exit 3).
r="$(repo claim)"; holder
a="$(L claim run1 "$h" 600 3 s1 --step "first step")"; c1=$?
b="$(L claim run2 "$$" 600 3 s2 --step "second step" 2>&1)"; c2=$?
if [ "$a" = "1 1" ] && [ $c1 = 0 ] && [ $c2 = 3 ] && [[ $b == *"held by a live run (launcher process $h)"* ]]; then
  ok "claim, and a second claim refused"; else bad "claim" "$a $c1 / $b $c2"; fi

# 2. Step text is stored exactly and never read as SQL: quotes, a pipe, a semicolon and a statement.
r="$(repo text)"; holder; S="it's a \"step\" | one; DROP TABLE tasks; --"
L claim run1 "$h" 600 3 s1 --step "$S" >/dev/null
if [ "$(q "SELECT step FROM tasks WHERE id = 1;")" = "$S" ] && [ "$(q "SELECT COUNT(*) FROM tasks;")" = 1 ] &&
   [[ $(L show "$S") == *claimed* ]]; then ok "step text kept exactly, not run as SQL"; else bad "text" "$(q 'SELECT step FROM tasks;')"; fi

# 3. Release: stopped leaves the failed claims, failed counts one, done finishes and clears them; the step done is
# refused (exit 4) until the owner resets it; a reset is refused while a live launcher holds the task.
r="$(repo release)"; holder
L claim run1 "$h" 600 9 s --step st >/dev/null; L release 1 1 run1 failed "broke"
L claim run2 "$h" 600 9 s --step st >/dev/null; L release 1 2 run2 stopped "limit"; f1="$(q 'SELECT failed_claims FROM tasks;')"
L claim run3 "$h" 600 9 s --step st >/dev/null; rr="$(L reset st 2>&1)"; rc=$?
L release 1 3 run3 done "ok"; f2="$(q 'SELECT failed_claims FROM tasks;')"
d="$(L claim run4 "$h" 600 9 s --step st 2>&1)"; dc=$?
L reset st >/dev/null; e="$(L claim run5 "$h" 600 9 s --step st)"
if [ "$f1" = 1 ] && [ $rc = 3 ] && [ "$f2" = 0 ] && [ $dc = 4 ] && [[ $d == *"already done"* ]] && [ "$e" = "1 4" ]; then
  ok "release outcomes, done refused, reset"; else bad "release" "$f1 $rc $f2 $dc $e"; fi

# 4. The cap: once the failed claims reach the maximum, a claim is refused (exit 4) and logged.
r="$(repo cap)"; holder
for n in 1 2; do L claim "run$n" "$h" 600 2 s --step st >/dev/null; L release 1 "$n" "run$n" interrupted "x"; done
c="$(L claim run3 "$h" 600 2 s --step st 2>&1)"; cc=$?
if [ $cc = 4 ] && [[ $c == *"stopped after 2 claims"* ]] && [[ $(kinds) == *refused* ]]; then ok "cap on failed claims"
else bad "cap" "$cc $c"; fi

# 5. Renew: moves the lease on; after the lease ran out (the machine slept) it is renewed when the epoch is still
# this run's, and logged; once another run claimed the task the renewal is refused (exit 3) and logged as lost.
r="$(repo renew)"; holder
L claim run1 "$h" 1 3 s --step st >/dev/null; L renew 1 1 1; r1=$?
sleep 2; L renew 1 1 600; r2=$?
q "UPDATE tasks SET epoch = 2 WHERE id = 1;"; L renew 1 1 600 2>/dev/null; r3=$?
if [ $r1 = 0 ] && [ $r2 = 0 ] && [ $r3 = 3 ] && [[ $(kinds) == *"renewed-late"*"lost"* ]]; then ok "renew, late renew, lost"
else bad "renew" "$r1 $r2 $r3 $(kinds)"; fi

# 6. Fence: allowed while the launcher lives, also after its lease ran out (asleep); refused at once when the launcher
# has ended, with the lease still running; refused for an old epoch and after release.
r="$(repo fence)"; holder
L claim run1 "$h" 1 3 s --step st >/dev/null
L fence 1 1; f1=$?; sleep 2; L fence 1 1; f2=$?; L fence 1 0 2>/dev/null; f3=$?
q "UPDATE tasks SET owner_pid = $(dead), lease_until = $(($(date +%s) + 600)) WHERE id = 1;"
L fence 1 1 2>/dev/null; f4=$?
L reset st >/dev/null; L fence 1 1 2>/dev/null; f5=$?
if [ "$f1$f2$f3$f4$f5" = 00333 ]; then ok "fence"; else bad "fence" "$f1$f2$f3$f4$f5"; fi

# 7. A process number now used by another process (its start time differs) is not taken for the recorded one.
r="$(repo pidreuse)"; holder
L claim run1 "$h" 600 3 s --step st >/dev/null
q "UPDATE tasks SET owner_start = 'Mon Jan  1 00:00:00 2001' WHERE id = 1;"
o="$(L claim run2 "$$" 600 3 s2 --step other)"; oc=$?
if [ $oc = 0 ] && [ "$o" = "2 1" ] && [ "$(q 'SELECT failed_claims FROM tasks WHERE id = 1;')" = 1 ]; then
  ok "a reused process number is not the launcher"; else bad "pid reuse" "$oc $o"; fi

# 8. The hard kill: the launcher has ended but its Claude Code runs. Any new claim in this working copy, for any step,
# is refused (exit 3) and names the process; once it ends, the claim takes the task back and counts a failed claim.
r="$(repo orphan)"; holder
L claim run1 "$(dead 2>/dev/null || true)" 600 3 s --step st >/dev/null 2>&1; c0=$? # a dead launcher cannot claim
L claim run1 "$$" 600 3 s --step st >/dev/null; L child 1 1 "$h"
q "UPDATE tasks SET owner_pid = $(dead) WHERE id = 1;"
o1="$(L claim run2 "$$" 600 3 s2 --step "another step" 2>&1)"; c1=$?
kill "$h"; wait "$h" 2>/dev/null
o2="$(L claim run3 "$$" 600 3 s3 --step st)"; c2=$?
if [ $c0 = 1 ] && [ $c1 = 3 ] && [[ $o1 == *"still running (process $h"* ]] && [ $c2 = 0 ] && [ "$o2" = "1 2" ] &&
   [ "$(q 'SELECT failed_claims FROM tasks WHERE id = 1;')" = 1 ] && [[ $(kinds) == *"refused abandoned claimed "* ]]; then
  ok "an orphaned Claude Code blocks every claim, then is taken back"; else bad "orphan" "$c0 $c1 $o1 / $c2 $o2 $(kinds)"; fi

# 9. A resumed run finds its task by session.
r="$(repo session)"; holder
L claim run1 "$h" 600 3 sess-a --step "the step" >/dev/null; L release 1 1 run1 stopped "limit"
s="$(L claim run2 "$h" 600 3 sess-a --session-step)"; n="$(L claim run3 "$h" 600 3 sess-b --session-step 2>&1)"
if [ "$s" = "1 2" ] && [[ $n == *"held by a live run"* ]]; then ok "claim by session"; else bad "session" "$s / $n"; fi

# 10. Snapshot: keeps untracked and changed files, leaves ignored files out, touches neither the branch, the index nor
# the files; keeps nothing for a clean tree or an unchanged one; numbers the next one.
r="$(repo snap)"; holder; L claim run1 "$h" 600 3 s --step st >/dev/null
none="$(L snapshot 1 1 run1 clean)"
echo new > "$r/new.txt"; echo changed >> "$r/.gitignore"; echo key=1 > "$r/secret.env"; git -C "$r" add .gitignore
before="$(git -C "$r" status --porcelain; git -C "$r" rev-parse HEAD)"
s1="$(L snapshot 1 1 run1 first)"; s2="$(L snapshot 1 1 run1 same)"; echo more > "$r/new.txt"; s3="$(L snapshot 1 1 run1 again)"
after="$(git -C "$r" status --porcelain | sed 's/^ M new.txt/?? new.txt/'; git -C "$r" rev-parse HEAD)"
files="$(git -C "$r" show --name-only --format= refs/unattended/run1/0001 | sort | tr '\n' ' ')"
if [ -z "$none" ] && [ "$s1" = refs/unattended/run1/0001 ] && [ -z "$s2" ] && [ "$s3" = refs/unattended/run1/0002 ] &&
   [ "$files" = ".gitignore new.txt " ] && [ "$before" = "$after" ] && [ -z "$(git -C "$r" branch --list 'unattended*')" ] &&
   [ "$(git -C "$r" show refs/unattended/run1/0002:new.txt)" = more ]; then ok "snapshot"
else bad "snapshot" "[$none] [$s1] [$s2] [$s3] [$files]"; fi

# 11. The log is append-only: a delete or an update is refused by the database.
r="$(repo append)"; holder; L claim run1 "$h" 600 3 s --step st >/dev/null
q "DELETE FROM events;" 2>/dev/null; d=$?; q "UPDATE events SET kind = 'x';" 2>/dev/null; u=$?
if [ $d != 0 ] && [ $u != 0 ] && [ "$(q 'SELECT COUNT(*) FROM events;')" = 1 ]; then ok "the log is append-only"
else bad "append-only" "$d $u"; fi

# 12. Status tells the truth about a claimed task: a live launcher, a launcher gone with its Claude Code running, or
# both ended; and the last output time once recorded.
r="$(repo truth)"; holder; L claim run1 "$h" 600 3 s --step st >/dev/null; L output 1 1 "$(date +%s)"
t1="$(L status)"; q "UPDATE tasks SET owner_pid = $(dead), child_pid = $h, child_start = owner_start WHERE id = 1;"
t2="$(L status)"; q "UPDATE tasks SET child_pid = $(dead) WHERE id = 1;"; t3="$(L status)"
if [[ $t1 == *"running: launcher $h is alive"*"last output"* ]] && [[ $t2 == *"still runs"* ]] &&
   [[ $t3 == *"no live run"* ]]; then ok "status tells the truth"; else bad "status" "$t1 / $t2 / $t3"; fi

# 13. The fence hook: no run, no check; a run that holds its task passes; a stale one is blocked (exit 2) with the
# reason; a run whose ledger script is missing is blocked.
r="$(repo hookfence)"; holder; L claim run1 "$h" 600 3 s --step st >/dev/null
n="$(cd "$r" && echo '{}' | .claude/hooks/ledger-hook.sh fence 2>&1)"; nc=$?
hook fence 1 1 '{"tool_name":"Edit"}'; c1=$code
hook fence 1 7 '{"tool_name":"Bash"}'; c2=$code; o2="$out"
mv "$r/.claude/ledger.sh" "$r/ledger.sh.away"; hook fence 1 1 '{"tool_name":"Edit"}'; c3=$code; mv "$r/ledger.sh.away" "$r/.claude/ledger.sh"
if [ $nc = 0 ] && [ -z "$n" ] && [ $c1 = 0 ] && [ $c2 = 2 ] && [[ $o2 == *"no longer holds its task"*"end the run"* ]] && [ $c3 = 2 ]
then ok "fence hook"; else bad "fence hook" "$nc $c1 $c2 $c3 $o2"; fi

# 14. The log hook: after git commit, the new HEAD is logged once; another command logs nothing.
r="$(repo hooklog)"; holder; L claim run1 "$h" 600 3 s --step st >/dev/null
echo x > "$r/a.txt"; git -C "$r" add a.txt; git -C "$r" -c user.name=t -c user.email=t@t commit -q -m "add a"
hook log 1 1 '{"tool_name":"Bash","tool_input":{"command":"git commit -m \"add a\""}}'
hook log 1 1 '{"tool_name":"Bash","tool_input":{"command":"git commit -m \"add a\""}}'
hook log 1 1 '{"tool_name":"Bash","tool_input":{"command":"npm test"}}'
head="$(git -C "$r" rev-parse HEAD)"
if [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'commit';")" = 1 ] &&
   [ "$(q "SELECT detail FROM events WHERE kind = 'commit';")" = "$head add a" ] && [ "$(q 'SELECT last_commit FROM tasks;')" = "$head" ]
then ok "log hook"; else bad "log hook" "$(q 'SELECT kind, detail FROM events;')"; fi

# 15. A ledger that cannot be written (a write refused by the database) exits 1, not 3, so the launcher does not read
# it as a lost claim and stop its Claude Code; the claim is unchanged.
r="$(repo busy)"; holder; L claim run1 "$h" 600 3 s --step st >/dev/null
q "CREATE TRIGGER no_write BEFORE UPDATE ON tasks BEGIN SELECT RAISE(ABORT, 'busy'); END;"
L renew 1 1 600 >/dev/null 2>&1; rc=$?
q "DROP TRIGGER no_write;"
if [ $rc = 1 ] && [ "$(q 'SELECT state, epoch FROM tasks;')" = "claimed|1" ] && [[ $(kinds) != *lost* ]]; then
  ok "a ledger error is not a lost claim"; else bad "ledger error" "$rc $(kinds)"; fi

# 16. A snapshot never overwrites an existing snapshot ref: with the next number already taken, it fails and the
# ref keeps its commit.
r="$(repo noclobber)"; holder; L claim run1 "$h" 600 3 s --step st >/dev/null
git -C "$r" update-ref refs/unattended/run1/0001 HEAD; git -C "$r" update-ref refs/unattended/run1/0003 HEAD
echo new > "$r/n.txt"; before="$(git -C "$r" rev-parse refs/unattended/run1/0003)" # two refs, so the next is 0003
L snapshot 1 1 run1 test >/dev/null 2>&1; rc=$?
if [ $rc != 0 ] && [ "$(git -C "$r" rev-parse refs/unattended/run1/0003)" = "$before" ]; then
  ok "a snapshot does not overwrite a ref"; else bad "no clobber" "$rc"; fi

# 17. A launcher's start time is compared in UTC, so a change of time zone between the claim and the next claim does
# not make a live launcher look ended.
r="$(repo tz)"; holder
( cd "$r" && TZ=Asia/Tokyo .claude/ledger.sh claim run1 "$h" 600 3 s --step st ) >/dev/null
b="$( cd "$r" && TZ=America/Chicago .claude/ledger.sh claim run2 "$$" 600 3 s --step other 2>&1 )"; c=$?
if [ $c = 3 ] && [[ $b == *"held by a live run"* ]]; then ok "time zone change"; else bad "time zone" "$c $b"; fi

# 18. The session record and the resume check: nothing printed while the session, the folder and the hash match; the
# reason when one differs or there is no record; a folder with a pipe in it compared exactly; the start commit kept
# from the first record; a record refused (exit 3) for a claim that is not current; a session no task holds refused.
r="$(repo sessrec)"; holder; L claim run1 "$h" 600 3 aaaa-1 --step st >/dev/null
n0="$(L session-check 1 aaaa-1 /x h1)"
L session-set 1 1 aaaa-1 "/tmp/a|b" h1 c0ffee1; m="$(L session-check 1 aaaa-1 "/tmp/a|b" h1)"; mc=$?
d1="$(L session-check 1 bbbb-2 "/tmp/a|b" h1)"; d2="$(L session-check 1 aaaa-1 "/tmp/a|c" h1)"; d3="$(L session-check 1 aaaa-1 "/tmp/a|b" h2)"
L session-set 1 1 cccc-3 "/tmp/a|b" h1 beef2; b="$(L base 1)"; sess="$(q 'SELECT session FROM tasks;')"
L session-set 1 7 dddd-4 /x h 2>/dev/null; sc=$?
L release 1 1 run1 stopped x; u="$(L claim run2 "$$" 600 3 eeee-5 --session-step 2>&1)"; uc=$?
if [[ $n0 == *"no session record"* ]] && [ $mc = 0 ] && [ -z "$m" ] && [[ $d1 == *"latest session is aaaa-1"* ]] &&
   [[ $d2 == *"working folder changed"*"/tmp/a|b"*"/tmp/a|c"* ]] && [[ $d3 == *"instructions changed"* ]] &&
   [ "$b" = c0ffee1 ] && [ "$sess" = cccc-3 ] && [ $sc = 3 ] && [ $uc = 1 ] && [[ $u == *"no step"*"eeee-5"* ]]
then ok "session record and resume check"; else bad "session record" "$n0 / $m / $d1 / $d2 / $d3 / $b $sess $sc / $uc $u"; fi

# 19. The handovers: kept in the ledger only while the claim is this run's (a stale claim is refused, exit 3, and
# nothing is kept); never changed; show counts them, handover prints the latest, --list all, a number one; a reset of
# a step not done keeps them and the session record, a reset of a done step removes both, so the step starts over.
r="$(repo horeset)"; holder; L claim run1 "$h" 600 3 aaaa-1 --step st >/dev/null; L session-set 1 1 aaaa-1 /x h c1
L handover-add 1 1 run1 1 claude c1 "written by Claude in attempt 1" "$(printf '## Objective\nst')"; a1=$?
L handover-add 1 0 run1 1 claude c1 "stale" "x" 2>/dev/null; a2=$?
L handover-add 1 1 run1 2 launcher c2 "written by the launcher: none" "launcher's"; a3=$?
sqlite3 "$r/.git/unattended/ledger.db" "UPDATE handovers SET body = 'x';" 2>/dev/null; u=$?
sh1="$(L show st)"; ho1="$(L handover st)"; ls1="$(L handover st --list)"; one="$(L handover st 1)"
me="$(L handover-meta 1 claude)"; tx="$(L handover-text 1 claude)"
L release 1 1 run1 failed x; L reset st >/dev/null; kept="$(L base 1)"; k="$(L handover-meta 1)"
L claim run2 "$h" 600 3 aaaa-1 --step st >/dev/null; L release 1 2 run2 done ok; L reset st >/dev/null
if [ $a1 = 0 ] && [ $a2 = 3 ] && [ $a3 = 0 ] && [ $u != 0 ] &&
   [[ $sh1 == *"handover: 2 kept, the latest by launcher in attempt 2"* ]] && [[ $sh1 == *"handover: written by Claude"* ]] &&
   [ "$ho1" = "launcher's" ] && [ "$(wc -l <<< "$ls1" | tr -d ' ')" = 2 ] && [[ $ls1 == "1  "*"claude, attempt 1, 15 bytes"* ]] &&
   [ "$one" = "$(printf '## Objective\nst')" ] && [ "$tx" = "$one" ] && [[ $me == "claude|c1|"*"|15" ]] &&
   [ "$kept" = c1 ] && [[ $k == launcher* ]] && [ -z "$(L base 1)" ] && [ -z "$(L handover-meta 1)" ] &&
   [[ $(L show st) == *"handover: none yet"* ]] && [ ! -e "$r/.git/unattended/handover" ]
then ok "handovers in the ledger: kept, fenced, listed, reset"; else bad "handovers" "$a1 $a2 $a3 $u / $sh1 / $ho1 / $ls1 / $me / $kept / $k"; fi

# 20. A step with a long run of the same byte (od folds repeated lines into a * unless told not to) is claimed, read
# back exactly and found again; so is a folder with one, in the session record.
r="$(repo longstep)"; holder; long="$(printf 'a%.0s' $(seq 1 100))"
a="$(L claim run1 "$h" 600 3 aaaa-1 --step "$long" 2>&1)"; c=$?
L session-set 1 1 aaaa-1 "/tmp/$long" h1 2>/dev/null; m="$(L session-check 1 aaaa-1 "/tmp/$long" h1)"
if [ $c = 0 ] && [ "$a" = "1 1" ] && [ "$(L step 1)" = "$long" ] && [ -z "$m" ] && [[ $(L show "$long") == *"task 1"* ]]
then ok "a step with a long repeated run"; else bad "long step" "$a $c / $(L step 1) / $m"; fi

# 21. The rescue branch: a clean tree gets none; work not committed (a changed file and a new one, an ignored file left
# out) goes on rescue/<step>/<UTC time> at the run's snapshot of it, a plain local branch; the branch, the index and the
# files are untouched; a second call with the same work makes no second branch; snapshots lists it; the log says so.
r="$(repo rescue)"; holder; L claim run1 "$h" 600 3 s --step "Add the Login page! (v2)" >/dev/null
none="$(L rescue 1 1 run1 done)"
echo new > "$r/new.txt"; echo more >> "$r/.gitignore"; echo key=1 > "$r/secret.env"
before="$(git -C "$r" status --porcelain; git -C "$r" rev-parse HEAD; git -C "$r" branch --show-current)"
b1="$(L rescue 1 1 run1 failed)"; b2="$(L rescue 1 1 run1 failed)"
after="$(git -C "$r" status --porcelain; git -C "$r" rev-parse HEAD; git -C "$r" branch --show-current)"
files="$(git -C "$r" show --name-only --format= "$b1" 2>/dev/null | sort | tr '\n' ' ')"
if [ -z "$none" ] && [[ $b1 =~ ^rescue/add-the-login-page-v2/[0-9]{8}T[0-9]{6}Z$ ]] && [ "$b2" = "$b1" ] &&
   [ "$(git -C "$r" rev-parse "refs/heads/$b1")" = "$(git -C "$r" rev-parse refs/unattended/run1/0001)" ] &&
   [ "$(git -C "$r" for-each-ref --format=x refs/heads/rescue/ | wc -l | tr -d ' ')" = 1 ] &&
   [ "$files" = ".gitignore new.txt " ] && [ "$before" = "$after" ] &&
   [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'rescue';")" = 1 ] &&
   [[ $(q "SELECT detail FROM events WHERE kind = 'rescue';") == "$b1 at "*"2 file(s) not committed when the run ended, failed; a local branch, which the scripts do not push" ]] &&
   [[ $(L snapshots) == *"$b1  "*"rescue branch (local; the scripts do not push it)"* ]]
then ok "rescue branch for work not committed"; else bad "rescue" "[$none] [$b1] [$b2] [$files] $(kinds)"; fi

# 22. The step part of the name: a step with nothing usable becomes task-<id>; a long one is cut to 40 characters with
# no hyphen at its end; a rescue branch that exists already is never moved: the next one gets -2.
utc() { date -u -d "@$1" +%Y%m%dT%H%M%SZ 2>/dev/null || date -u -r "$1" +%Y%m%dT%H%M%SZ; }
r="$(repo rescuename)"; holder; L claim run1 "$h" 600 3 s --step "¿¡ ... !?" >/dev/null
echo a > "$r/a.txt"; n1="$(L rescue 1 1 run1 x)"
L release 1 1 run1 done ok
L claim run2 "$h" 600 3 s2 --step "$(printf 'word %.0s' $(seq 1 20))" >/dev/null
echo b > "$r/b.txt"; n2="$(L rescue 2 1 run2 x)"
w=rescue/word-word-word-word-word-word-word-word; t0=$(date +%s)
for i in 0 1 2 3; do git -C "$r" update-ref "refs/heads/$w/$(utc $((t0 + i)))" HEAD; done
echo c > "$r/c.txt"; n3="$(L rescue 2 1 run2 y)"
moved=""; for i in 0 1 2 3; do [ "$(git -C "$r" rev-parse "refs/heads/$w/$(utc $((t0 + i)))")" = "$(git -C "$r" rev-parse HEAD)" ] || moved=1; done
if [[ $n1 == rescue/task-1/* ]] && [[ $n2 == $w/* ]] && [[ $n3 =~ ^$w/[0-9]{8}T[0-9]{6}Z-2$ ]] && [ -z "$moved" ] &&
   [ "$(git -C "$r" rev-parse "refs/heads/$n3")" = "$(git -C "$r" rev-parse refs/unattended/run2/0002)" ]
then ok "rescue branch names"; else bad "rescue names" "$n1 / $n2 / $n3 / $moved"; fi

# 23. A run killed with its work not committed (launcher and Claude Code both ended without a release): the next claim
# takes the task back and puts the run's last snapshot on a rescue branch, even when the tree was cleaned since.
r="$(repo rescuekill)"; holder; L claim run1 "$h" 600 3 s --step "killed step" >/dev/null
echo lost > "$r/work.txt"; L snapshot 1 1 run1 periodic >/dev/null; snap="$(git -C "$r" rev-parse refs/unattended/run1/0001)"
kill "$h"; wait "$h" 2>/dev/null; rm "$r/work.txt"; holder
o="$(L claim run2 "$h" 600 3 s2 --step "killed step")"
b="$(git -C "$r" for-each-ref --format='%(refname:short)' refs/heads/rescue/)"
if [ "$o" = "1 2" ] && [[ $b == rescue/killed-step/* ]] && [ "$(git -C "$r" rev-parse "refs/heads/$b")" = "$snap" ] &&
   [[ $(kinds) == *"abandoned rescue claimed "* ]]
then ok "a killed run's last snapshot goes on a rescue branch"; else bad "rescue after kill" "$o [$b] $(kinds)"; fi

# 24. The quiet flag in status: a live run with no output for a whole lease (from its last output, or its attempt's
# start when that is later) shows "QUIET: no output since HH:MM"; one with recent output does not; one waiting at the
# usage limit says so instead. A ledger made before the flag gets its lease column, and a claim then 600 seconds.
r="$(repo quiet)"; holder; L claim run1 "$h" 120 3 s --step "quiet step" >/dev/null
t0=$(( $(date +%s) - 300 )); L output 1 1 "$t0"; q "INSERT INTO events (at, task, epoch, kind) VALUES ($t0, 1, 1, 'running');"
hm="$(date -d "@$t0" +%H:%M 2>/dev/null || date -r "$t0" +%H:%M)"
s1="$(L status)"
q "INSERT INTO events (at, task, epoch, kind) VALUES ($(date +%s), 1, 1, 'running');"; s2="$(L status)"
q "INSERT INTO events (at, task, epoch, kind) VALUES ($t0, 1, 1, 'waiting');"; s3="$(L status)"
q "INSERT INTO events (at, task, epoch, kind) VALUES ($t0, 1, 1, 'running');"; L output 1 1 "$(date +%s)"; s4="$(L status)"
r="$(repo quietold)"; mkdir -p "$r/.git/unattended"
q "CREATE TABLE tasks (id INTEGER PRIMARY KEY, step TEXT NOT NULL UNIQUE, state TEXT NOT NULL DEFAULT 'ready',
epoch INTEGER NOT NULL DEFAULT 0, failed_claims INTEGER NOT NULL DEFAULT 0, run TEXT, session TEXT, owner_pid INTEGER,
owner_start TEXT, child_pid INTEGER, child_start TEXT, lease_until INTEGER, last_output_at INTEGER, last_commit TEXT,
updated_at INTEGER NOT NULL DEFAULT 0);"
L claim run1 "$h" 600 3 s --step st >/dev/null; c=$?
if [[ $s1 == *"QUIET: no output since $hm (5 min, a lease is 2 min); the run may be stuck"* ]] && [[ $s2 != *QUIET* ]] &&
   [[ $s3 == *"waiting at the usage limit since $hm"* ]] && [[ $s3 != *QUIET* ]] && [[ $s4 != *QUIET* ]] &&
   [ $c = 0 ] && [ "$(q 'SELECT lease_seconds FROM tasks;')" = 600 ]
then ok "quiet flag in status"; else bad "quiet" "$s1 / $s2 / $s3 / $s4 / $c"; fi

# 25. The unattended rules refuse a push that names a rescue branch (they are kept local).
if jq -e '.permissions.deny | index("Bash(git push *rescue/*)") and index("Bash(rtk git push *rescue/*)")' \
   "$here/unattended.json" > /dev/null; then ok "unattended rules refuse a push of a rescue branch"
else bad "rescue push rule"; fi

# 26. The owner resets a task a killed run left claimed: its last snapshot goes on a rescue branch, as a claim would do.
r="$(repo rescuereset)"; holder; L claim run1 "$h" 600 3 s --step "reset step" >/dev/null
echo lost > "$r/work.txt"; L snapshot 1 1 run1 periodic >/dev/null; snap="$(git -C "$r" rev-parse refs/unattended/run1/0001)"
kill "$h"; wait "$h" 2>/dev/null; rm "$r/work.txt"
o="$(L reset "reset step")"; b="$(git -C "$r" for-each-ref --format='%(refname:short)' refs/heads/rescue/)"
if [ "$o" = "task 1 is ready" ] && [[ $b == rescue/reset-step/* ]] && [ "$(git -C "$r" rev-parse "refs/heads/$b")" = "$snap" ]
then ok "a reset of a killed run's task keeps its snapshot on a rescue branch"; else bad "rescue at reset" "$o [$b] $(kinds)"; fi

# 27. The truthful state at release: stopped keeps its detail and the command given; failed with no command gets a
# resume of its session; the failed claim that reaches the cap gets the cap's reason and the reset; done clears both,
# even a reason left on the claim;
# a reset records that the owner set it back. status shows the reason and the next command under the step.
r="$(repo reason)"; holder
L claim run1 "$h" 600 2 sess-a --step one >/dev/null; L release 1 1 run1 stopped "limit resets at 05:00" ".claude/run.sh --resume sess-a"
w1="$(q 'SELECT wait_reason || "|" || next_command FROM tasks WHERE id = 1;')"
L claim run2 "$h" 600 2 sess-a --step one >/dev/null; L release 1 2 run2 failed "exit 1; boom"
w2="$(q 'SELECT wait_reason || "|" || next_command FROM tasks WHERE id = 1;')"
L claim run3 "$h" 600 2 sess-a --step one >/dev/null; L release 1 3 run3 interrupted "killed"
w3="$(q 'SELECT wait_reason || "|" || next_command FROM tasks WHERE id = 1;')"; st3="$(L status)"
L reset one >/dev/null; w4="$(q 'SELECT wait_reason || "|" || next_command FROM tasks WHERE id = 1;')"
L claim run4 "$h" 600 2 sess-b --step one >/dev/null; c4="$(q 'SELECT IFNULL(wait_reason, "none") FROM tasks WHERE id = 1;')"
q "UPDATE tasks SET wait_reason = 'left from before', next_command = 'x' WHERE id = 1;"
L release 1 4 run4 done "ok"; w5="$(q 'SELECT IFNULL(wait_reason, "none") || "|" || IFNULL(next_command, "none") FROM tasks WHERE id = 1;')"
if [ "$w1" = "stopped: limit resets at 05:00|.claude/run.sh --resume sess-a" ] &&
   [ "$w2" = "failed: exit 1; boom|.claude/run.sh --resume sess-a --after run2" ] &&
   [[ $w3 == "stopped by the cap: 2 claim(s) ended without finishing (at most 2, RUN_MAX_CLAIMS); the last: interrupted: killed|.claude/ledger.sh show "* ]] &&
   [[ $st3 == *"waiting: stopped by the cap: 2 claim(s)"*"next: .claude/ledger.sh show \"<step>\", then .claude/ledger.sh reset"* ]] &&
   [[ $w4 == "set back to ready by the owner at "*"(it was ready); not run since|.claude/run.sh --after run3 \"<step>\"" ]] &&
   [ "$c4" = none ] && [ "$w5" = "none|none" ]
then ok "a reason and a next command at each release, the cap, a reset; none once done"
else bad "release reasons" "$w1 / $w2 / $w3 / $w4 / $c4 / $w5"; fi

# 28. check: a run whose launcher and Claude Code both ended is taken back with its reason (a resume of its session)
# and its last snapshot on a rescue branch; a Claude Code left running after its launcher ended is named with its
# reason and the process to stop, and is still running after the check (the sweep never stops a process); a live run
# is listed as running and left claimed; a ready step with no reason (an older ledger) gets one from its log; done
# steps are counted, not listed. Exit 0. Then a second check repairs nothing.
r="$(repo check)"; holder; live=$h; holder; orphan=$h
L claim run1 "$live" 600 3 s1 --step "live step" >/dev/null
L release 1 1 run1 done ok; L reset "live step" >/dev/null; L claim run1b "$live" 600 3 s1 --step "live step" >/dev/null
q "INSERT INTO tasks (step, state, epoch, run, session, owner_pid, owner_start, lease_until, max_claims, updated_at)
VALUES ('killed step', 'claimed', 1, 'run2', 's2', $(dead), 'x', $(date +%s), 3, 0);"
echo half > "$r/half.txt"; L snapshot 2 1 run2 periodic >/dev/null; rm "$r/half.txt"
q "INSERT INTO tasks (step, state, epoch, run, session, owner_pid, owner_start, child_pid, child_start, updated_at)
VALUES ('orphan step', 'claimed', 1, 'run3', 's3', $(dead), 'x', $orphan, (SELECT owner_start FROM tasks WHERE id = 1), 0);"
q "INSERT INTO tasks (step, state, updated_at) VALUES ('old step', 'ready', 0);"
q "INSERT INTO events (at, task, epoch, kind, detail) VALUES (1, (SELECT id FROM tasks WHERE step = 'old step'), 1, 'failed', 'exit 9');"
q "INSERT INTO tasks (step, state, updated_at) VALUES ('done step', 'done', 0);"
o="$(L check)"; rc=$?; o2="$(L check)"
b="$(git -C "$r" for-each-ref --format='%(refname:short)' refs/heads/rescue/)"
if [ $rc = 0 ] && [[ $o == *"4 open step(s), 1 done; 3 repaired now"* ]] &&
   [[ $o == *"running: launcher $live is alive"*"live step"* ]] &&
   [[ $o == *"waiting: its run run2 ended without releasing it"*"next: .claude/run.sh --resume s2"*"killed step"* ]] &&
   [[ $o == *"waiting: its launcher ended, but its Claude Code (process $orphan, started "*" UTC) still runs"* ]] &&
   [[ $o == *"next: wait for it to end, or stop it: kill $orphan"* ]] &&
   [[ $o == *"waiting: from its log: failed: exit 9"*"old step"* ]] && [[ $o != *"done step"* ]] &&
   kill -0 "$orphan" 2>/dev/null && [ "$(q "SELECT state FROM tasks WHERE step = 'orphan step';")" = claimed ] &&
   [ "$(q "SELECT state FROM tasks WHERE step = 'live step';")" = claimed ] &&
   [[ $b == rescue/killed-step/* ]] && [[ $o2 == *"0 repaired now"* ]] &&
   [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'orphan';")" = 1 ]
then ok "check: taken back, left running and named, live, an older ledger's step given a reason"
else bad "check" "$rc [$b] $o // $o2"; fi

# 29. check exits 1 and says so when an open step has no truthful state (here the repair's write is refused).
r="$(repo nostate)"; L status >/dev/null
q "INSERT INTO tasks (step, state, updated_at) VALUES ('stuck', 'ready', 0);"
q "CREATE TRIGGER no_write BEFORE UPDATE ON tasks BEGIN SELECT RAISE(ABORT, 'busy'); END;"
o="$(L check 2>&1)"; rc=$?; q "DROP TRIGGER no_write;"
if [ $rc = 1 ] && [[ $o == *"task 1: NO TRUTHFUL STATE: ready, with no live run and no recorded reason"* ]]; then
  ok "check fails on an open step with no state"; else bad "no state" "$rc $o"; fi

# 30. The restart report: a run's start with nothing to say prints nothing and is no report read, so the first report
# after it lists what happened since the ledger began (finished, stopped or failed, lost, rescue branches, quiet
# spells, leases run out while asleep) and the open steps, and keeps it in a file; the next lists nothing; --new-only
# then prints and keeps nothing; a new end shows up alone in the next, and not again after.
r="$(repo report)"; holder
L claim run1 "$h" 600 3 s1 --step "first" >/dev/null; p0="$(L report --new-only)"; L release 1 1 run1 done "ok"
L claim run2 "$h" 600 3 s2 --step "second" >/dev/null; L event 2 1 run2 quiet "no output since 01:00"
L event 2 1 run2 renewed-late "the lease had run out"; L release 2 1 run2 stopped "limit"
d="$(dead)"; L claim run3 "$h" 600 3 s3 --step "third" >/dev/null
echo w > "$r/w.txt"; L snapshot 3 1 run3 periodic >/dev/null; rm "$r/w.txt"
q "UPDATE tasks SET owner_pid = $d WHERE id = 3;"
p1="$(L report)"; f1="$(ls "$r/.git/unattended/reports/" | wc -l | tr -d ' ')"
p2="$(L report)"; p3="$(L report --new-only)"; c3=$?; f3="$(ls "$r/.git/unattended/reports/" | wc -l | tr -d ' ')"
L claim run4 "$h" 600 3 s4 --step "fourth" >/dev/null; L release 4 1 run4 failed "exit 1"; p4="$(L report --new-only)"
p5="$(L report --new-only)"
if [ -z "$p0" ] && [[ $p1 == *"since the ledger began"* ]] &&
   [[ $p1 == *"Finished (1)"*"task 1 (first): done: ok"* ]] &&
   [[ $p1 == *"Stopped or failed (1)"*"task 2 (second): stopped: limit"* ]] &&
   [[ $p1 == *"Lost ("*"task 3 (third): abandoned"* ]] && [[ $p1 == *"Rescue branches made"*"rescue/third/"* ]] &&
   [[ $p1 == *"Quiet spells"*"no output since 01:00"* ]] && [[ $p1 == *"Slept through"*"the lease had run out"* ]] &&
   [[ $p1 == *"Open steps now (2)"*"waiting: stopped: limit"*"waiting: its run run3 ended"* ]] && [ "$f1" = 1 ] &&
   [[ $p2 == *"since the last report"*"Nothing finished, stopped, failed or was lost."* ]] &&
   [ -z "$p3" ] && [ $c3 = 0 ] && [ "$f3" = 1 ] &&
   [[ $p4 == *"Stopped or failed (1)"*"task 4 (fourth): failed: exit 1"* ]] && [[ $p4 != *first* ]] && [[ $p4 != *Finished* ]] && [ -z "$p5" ]
then ok "restart report since the last read, kept in a file; nothing new, nothing printed"
else bad "report" "[$p0] // $p1 // $p2 // [$p3] $c3 $f1 $f3 // $p4"; fi

# 31. A ledger made before the truthful state gets its columns and the marks table, and a claim then records the cap.
r="$(repo oldcols)"; mkdir -p "$r/.git/unattended"
q "CREATE TABLE tasks (id INTEGER PRIMARY KEY, step TEXT NOT NULL UNIQUE, state TEXT NOT NULL DEFAULT 'ready',
epoch INTEGER NOT NULL DEFAULT 0, failed_claims INTEGER NOT NULL DEFAULT 0, run TEXT, session TEXT, owner_pid INTEGER,
owner_start TEXT, child_pid INTEGER, child_start TEXT, lease_until INTEGER, last_output_at INTEGER, last_commit TEXT,
updated_at INTEGER NOT NULL DEFAULT 0, lease_seconds INTEGER);"
holder; L claim run1 "$h" 600 4 s --step st >/dev/null; c=$?
cols="$(q "SELECT group_concat(name) FROM pragma_table_info('tasks') WHERE name IN ('wait_reason', 'next_command', 'max_claims');")"
if [ $c = 0 ] && [ "$cols" = "wait_reason,next_command,max_claims" ] && [ "$(q 'SELECT max_claims FROM tasks;')" = 4 ] &&
   [ "$(q "SELECT COUNT(*) FROM sqlite_master WHERE name = 'marks';")" = 1 ]
then ok "an older ledger gets the truthful-state columns"; else bad "old columns" "$c $cols"; fi

# 32. Where ps cannot see processes (a sandbox, another process namespace), check and report take back nothing: a live
# run stays claimed with no failed claim and no abandoned event, check says why on its error output and exits 1.
r="$(repo blindps)"; holder; L claim run1 "$h" 600 3 s1 --step "live step" >/dev/null
mkdir -p "$work/blindps-bin"; printf '#!/bin/sh\nexit 0\n' > "$work/blindps-bin/ps"; chmod +x "$work/blindps-bin/ps"
o="$(PATH="$work/blindps-bin:$PATH" L check 2>&1)"; rc=$?; PATH="$work/blindps-bin:$PATH" L report >/dev/null 2>&1
if [ $rc = 1 ] && [[ $o == *"nothing repaired: ps cannot see"* ]] && [[ $o == *"0 repaired now"* ]] &&
   [ "$(q 'SELECT state || " " || failed_claims FROM tasks WHERE id = 1;')" = "claimed 0" ] &&
   [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'abandoned';")" = 0 ]
then ok "a ps that sees nothing takes no live run back"; else bad "blind ps" "$rc $o $(kinds)"; fi

# 33. A report that cannot read its events says so, keeps no file and leaves the mark where it was, so the next report
# lists those events.
r="$(repo readfail)"; holder; L claim run1 "$h" 600 3 s1 --step "first" >/dev/null; L release 1 1 run1 done "ok"
real="$(command -v sqlite3)"; mkdir -p "$work/readfail-bin"
printf '#!/bin/sh\nin="$(cat)"\ncase "$in" in *"JOIN tasks t ON t.id = e.task"*) exit 1 ;; esac\nprintf "%%s\\n" "$in" | "%s" "$@"\n' \
  "$real" > "$work/readfail-bin/sqlite3"; chmod +x "$work/readfail-bin/sqlite3"
o1="$(PATH="$work/readfail-bin:$PATH" L report 2>&1)"; c1=$?
m1="$(q "SELECT COUNT(*) FROM marks;")"; f1="$(ls "$r/.git/unattended/reports/" 2>/dev/null | wc -l | tr -d ' ')"
o2="$(L report)"; c2=$?
if [ $c1 != 0 ] && [[ $o1 == *"could not be read just now; no report"* ]] && [ "$m1" = 0 ] && [ "$f1" = 0 ] &&
   [ $c2 = 0 ] && [[ $o2 == *"since the ledger began"*"Finished (1)"*"task 1 (first): done: ok"* ]]
then ok "a report that cannot read its events leaves them for the next"; else bad "report read" "$c1 $o1 / $m1 $f1 / $c2 $o2"; fi

# 34. A ready step from an older ledger (no reason, no cap kept) gets its next command from its log: the reset at 3
# failed claims, a fresh run after the owner's reset even with a session, a resume of its session after a failure.
r="$(repo legacy)"; L status >/dev/null
q "INSERT INTO tasks (step, state, session, failed_claims, updated_at) VALUES ('capped', 'ready', 'sa', 3, 0);
INSERT INTO tasks (step, state, session, failed_claims, updated_at) VALUES ('was reset', 'ready', 'sb', 0, 0);
INSERT INTO tasks (step, state, session, failed_claims, updated_at) VALUES ('failed once', 'ready', 'sc', 1, 0);
INSERT INTO events (at, task, epoch, kind, detail) VALUES (1, 1, 3, 'failed', 'exit 2'), (1, 2, 1, 'failed', 'exit 3'),
(2, 2, 1, 'reset', 'by the owner'), (1, 3, 1, 'failed', 'exit 4');"
L check >/dev/null; rc=$?
w() { q "SELECT wait_reason || '|' || next_command FROM tasks WHERE id = $1;"; }
if [ $rc = 0 ] && [[ $(w 1) == "stopped by the cap: 3 claim(s) ended without finishing (at most 3, RUN_MAX_CLAIMS); from its log: failed: exit 2"*"|.claude/ledger.sh show \"<step>\", then"* ]] &&
   [[ $(w 2) == "from its log: reset: by the owner"*'|.claude/run.sh "<step>"' ]] &&
   [[ $(w 3) == "from its log: failed: exit 4"*"|.claude/run.sh --resume sc" ]]
then ok "an older ledger's ready steps: the cap, a reset, a resume, from the log"; else bad "legacy reasons" "$rc $(w 1) / $(w 2) / $(w 3)"; fi

# 35. A claim lost to another run and then released as failed is listed once, as lost, not again as failed; and of two
# reports at once, the one that finds the mark moved under it says so (exit 3) instead of listing the same events.
r="$(repo lostonce)"; holder; L claim run1 "$h" 600 3 s1 --step "taken" >/dev/null
L event 1 1 run1 lost "another run took the claim"; L release 1 1 run1 failed "exit 1"
o1="$(L report)"
L claim run2 "$h" 600 3 s2 --step "next" >/dev/null; L release 2 1 run2 done ok
real="$(command -v sqlite3)"; mkdir -p "$work/race-bin"
printf '#!/bin/sh\nin="$(cat)"\ncase "$in" in *"UPDATE marks SET value"*) printf "UPDATE marks SET value = value + 1;\\n" | "%s" "$@" >/dev/null ;; esac\nprintf "%%s\\n" "$in" | "%s" "$@"\n' \
  "$real" "$real" > "$work/race-bin/sqlite3"; chmod +x "$work/race-bin/sqlite3"
o2="$(PATH="$work/race-bin:$PATH" L report 2>&1)"; c2=$?
if [[ $o1 == *"Lost ("*"task 1 (taken): lost"* ]] && [[ $o1 != *"Stopped or failed"* ]] &&
   [ $c2 = 3 ] && [[ $o2 == *"another report listed these events at the same moment"* ]]
then ok "a lost claim listed once; a report racing another stops"; else bad "lost once" "$o1 // $c2 $o2"; fi

# 36. The retry count (2026-11-29): retry-next schedules each retry of a step's series and counts it in the ledger;
# status shows the count; an interrupted release keeps the series, so the next claim carries on from it; the waits
# used up print "exhausted"; a failed release closes the series.
r="$(repo retrycount)"; holder; L claim run1 "$h" 600 5 s1 --step "flaky" >/dev/null
a1="$(L retry-next 1 1 run1 1800 0 c1 "the API answered 529" 30 60 120)"
a2="$(L retry-next 1 1 run1 1800 0 c1 "the API answered 529" 30 60 120)"
s2="$(L retry-state 1)"; st2="$(L status)"
L release 1 1 run1 interrupted "killed"; s3="$(L retry-state 1)"
L claim run2 "$h" 600 5 s1 --step "flaky" >/dev/null
a3="$(L retry-next 1 2 run2 1800 0 c1 "the API answered 529" 30 60 120)"
a4="$(L retry-next 1 2 run2 1800 0 c1 "the API answered 529" 30 60 120)"
L release 1 2 run2 failed "used up"; s5="$(L retry-state 1)"
if [[ $a1 == "wait "*" 1 3" ]] && [[ $a2 == "wait "*" 2 3" ]] && [[ $s2 == "2|"*"|1800|c1|3" ]] &&
   [[ $st2 == *"retries after a temporary failure: 2 of at most 3 used since"*"a restart does not reset it"* ]] &&
   [[ $s3 == "2|"* ]] && [[ $a3 == "wait "*" 3 3" ]] && [[ $a4 == "exhausted 3 "*" 3" ]] && [ -z "$s5" ] &&
   [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'retry';")" = 3 ]
then ok "a retry series counted in the ledger, kept across an interrupted release, closed by a failed one"
else bad "retry count" "$a1 / $a2 / $s2 / $s3 / $a3 / $a4 / $s5 / $(kinds)"; fi

# 37. A series that got somewhere (progress 1) starts over and logs that; a retry whose time would pass the window is
# not made; a series keeps the window it began with, whatever a later call passes.
r="$(repo retrywin)"; holder; L claim run1 "$h" 600 5 s1 --step "flaky" >/dev/null
b1="$(L retry-next 1 1 run1 100 0 c1 why 30 60 120)"; b2="$(L retry-next 1 1 run1 100 1 c2 why 30 60 120)"
b3="$(L retry-next 1 1 run1 100 0 c2 why 30 60 120)"; b4="$(L retry-next 1 1 run1 100 0 c2 why 30 60 120)"
b5="$(L retry-next 1 1 run1 99999 0 c2 why 30 60 120)"
if [[ $b1 == "wait "*" 1 3" ]] && [[ $b2 == "wait "*" 1 3" ]] && [[ $b3 == "wait "*" 2 3" ]] &&
   [[ $b4 == "exhausted 2 "*" 3" ]] && [[ $b5 == "exhausted 2 "*" 3" ]] &&
   [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'retry-closed' AND detail LIKE '%got somewhere%';")" = 1 ]
then ok "a series starts over after progress; no retry past the window; the window it began with holds"
else bad "retry window" "$b1 / $b2 / $b3 / $b4 / $b5 / $(kinds)"; fi

# 38. retry-close does nothing without a series and closes one with its reason; a reset closes it; retry-next and
# retry-close on a claim that is not this run's exit 3; a done release closes it too.
r="$(repo retryclose)"; holder; L claim run1 "$h" 600 5 s1 --step "flaky" >/dev/null
L retry-close 1 1 run1 "nothing open"; c0=$?; k0="$(q "SELECT COUNT(*) FROM events WHERE kind = 'retry-closed';")"
L retry-next 1 1 run1 1800 0 c1 why 30 >/dev/null; L retry-close 1 1 run1 "the usage limit answered"; s1="$(L retry-state 1)"
L retry-next 1 1 run1 1800 0 c1 why 30 >/dev/null
L retry-next 1 9 run1 1800 0 c1 why 30 >/dev/null 2>&1; c9=$?; L retry-close 1 9 run1 x >/dev/null 2>&1; c9b=$?
L release 1 1 run1 interrupted killed; L reset flaky >/dev/null; s2="$(L retry-state 1)"
L claim run2 "$h" 600 5 s1 --step "flaky" >/dev/null; L retry-next 1 2 run2 1800 0 c1 why 30 >/dev/null; s2b="$(L retry-state 1)"
L release 1 2 run2 done ok; s3="$(L retry-state 1)"
if [ $c0 = 0 ] && [ "$k0" = 0 ] && [ -z "$s1" ] && [ $c9 = 3 ] && [ $c9b = 3 ] && [ -z "$s2" ] && [[ $s2b == "1|"* ]] && [ -z "$s3" ] &&
   [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'retry-closed' AND detail = 'the usage limit answered';")" = 1 ]
then ok "retry-close, a reset and a done release close a series; another claim's run cannot touch it"
else bad "retry close" "$c0 $k0 [$s1] $c9 $c9b [$s2] [$s3] $(kinds)"; fi

# 39. The duplicate guard: a claim --after <run> goes ahead only while that run is the step's latest; the same command
# given twice runs once (exit 4, with the reason, logged as refused); one naming a step the ledger lacks is refused
# without adding it; a claim after a series' window ended closes it.
r="$(repo after)"; holder
L claim run1 "$h" 600 9 s1 --step "one" >/dev/null; L release 1 1 run1 failed "exit 1"
o0="$(L claim run2 "$h" 600 9 s1 --step "one" --after run0 2>&1)"; c0=$?
o1="$(L claim run2 "$h" 600 9 s1 --step "one" --after run1 2>&1)"; c1=$?; L release 1 2 run2 failed "exit 1"
o2="$(L claim run3 "$h" 600 9 s1 --step "one" --after run1 2>&1)"; c2=$?
o3="$(L claim run9 "$h" 600 9 s1 --step "never ran" --after run1 2>&1)"; c3=$?
q "UPDATE tasks SET retry_count = 2, retry_first_at = 1, retry_next_at = 2, retry_window = 100, retry_max = 5,
retry_head = 'x' WHERE id = 1;"
o4="$(L claim run3 "$h" 600 9 s1 --step "one" --after run2 2>&1)"; c4=$?; s4="$(L retry-state 1)"
if [ $c0 = 4 ] && [[ $o0 == *"follows run run0, which is no longer the step's latest (the step's latest run is run1"* ]] &&
   [ $c1 = 0 ] && [ "$o1" = "1 2" ] && [ $c2 = 4 ] && [[ $o2 == *"latest run is run2"* ]] &&
   [ $c3 = 4 ] && [[ $o3 == *"no step by that text"* ]] && [ "$(q 'SELECT COUNT(*) FROM tasks;')" = 1 ] && [ $c4 = 0 ] && [ "$o4" = "1 3" ] && [ -z "$s4" ] &&
   [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'refused' AND detail LIKE 'a command that follows run%';")" = 2 ] &&
   [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'retry-closed' AND detail LIKE '%its window ended%';")" = 1 ]
then ok "a command naming the run it follows runs once; a claim past a series' window starts a full count"
else bad "after guard" "$c0 $o0 / $c1 $o1 / $c2 $o2 / $c3 $o3 / $c4 $o4 [$s4]"; fi

# 40. The report lists the launcher's retries; check (repair) of a run killed while it waited to retry keeps the series
# and gives the step a resume naming that run.
r="$(repo retryreport)"; L report >/dev/null; holder; L claim run1 "$h" 600 5 s1 --step "flaky" >/dev/null
L retry-next 1 1 run1 1800 0 c1 "the API answered 529" 30 60 >/dev/null
kill "$h"; wait "$h" 2>/dev/null; L check >/dev/null
o="$(L report)"; s="$(L retry-state 1)"; n="$(q 'SELECT next_command FROM tasks WHERE id = 1;')"
if [[ $o == *"Retries after a temporary failure"*"the API answered 529; retry 1 of at most 2"* ]] && [[ $s == "1|"* ]] &&
   [ "$n" = ".claude/run.sh --resume s1 --after run1" ]
then ok "the report lists retries; a killed run's series survives the check, with a resume naming the run"
else bad "retry report" "$o / [$s] / $n"; fi

# 41. A busy ledger while retry-next reads the claim is an error (exit 1), never taken for a lost claim (exit 3).
r="$(repo retrybusy)"; holder; L claim run1 "$h" 600 5 s1 --step "flaky" >/dev/null
real="$(command -v sqlite3)"; mkdir -p "$work/busy-bin"
printf '#!/bin/sh\nin="$(cat)"\ncase "$in" in *"IFNULL(retry_window, '"''"'), '"'end'"'"*) echo "Error: database is locked" >&2; exit 5 ;; esac\nprintf "%%s\\n" "$in" | "%s" "$@"\n' \
  "$real" > "$work/busy-bin/sqlite3"; chmod +x "$work/busy-bin/sqlite3"
o="$(PATH="$work/busy-bin:$PATH" L retry-next 1 1 run1 1800 0 c1 why 30 2>&1)"; c=$?
if [ $c = 1 ] && [[ $o == *"could not be read just now"* ]] && [ "$(q "SELECT COUNT(*) FROM events WHERE kind = 'lost';")" = 0 ]
then ok "a busy ledger at a retry is an error, not a lost claim"; else bad "retry busy" "$c $o / $(kinds)"; fi

# 42. The quiet folder: quiet-check is 0 on a clean tree; 6 when files not committed meet a step that never ran here
# (the owner's own work); 0 again when they are exactly what the step's last run left (kept at its release); 5 when
# anything else changed, or when an earlier run's Claude Code still runs after its launcher ended; 4 for a command
# that follows a run no longer the step's latest; a session the ledger does not know is left to the claim.
r="$(repo qfcheck)"; holder
L quiet-check --step "build"; c0=$?
echo draft > "$r/draft.txt"; o6="$(L quiet-check --step "build" 2>&1)"; c6=$?; rm "$r/draft.txt"
L claim run1 "$h" 600 3 s1 --step "build" >/dev/null; echo left > "$r/left.txt"
L release 1 1 run1 stopped "stopped at the limit" >/dev/null
left="$(q "SELECT left_tree FROM tasks WHERE id = 1;")"; tree="$(L tree)"
L quiet-check --step "build"; ca=$?; L quiet-check --session s1; cb=$?
echo other > "$r/other.txt"; o5="$(L quiet-check --step "build" 2>&1)"; c5=$?; rm "$r/other.txt"
o4="$(L quiet-check --step "build" --after run0 2>&1)"; c4=$?; L quiet-check --session nobody; cn=$?
L claim run2 "$(dead)" 600 3 s1 --step "build" >/dev/null 2>&1 || q "UPDATE tasks SET state = 'claimed', owner_pid = $(dead),
  owner_start = 'x', run = 'run2', epoch = 2 WHERE id = 1;"
holder; L child 1 2 "$h" >/dev/null; oo="$(L quiet-check --step "build" 2>&1)"; co=$?
if [ $c0 = 0 ] && [ $c6 = 6 ] && [[ $o6 == *"has not run here before"* ]] && [ -n "$left" ] && [ "$left" = "$tree" ] &&
   [ $ca = 0 ] && [ $cb = 0 ] && [ $c5 = 5 ] && [[ $o5 == *"not what the step's last run (run1) left here"* ]] &&
   [ $c4 = 4 ] && [[ $o4 == *"follows run run0"* ]] && [ $cn = 0 ] &&
   [ $co = 5 ] && [[ $oo == *"(process $h, task 1) still runs in this folder"* ]]
then ok "quiet-check: clean, the owner's work, the step's own leftovers, a change, an orphan, a stale command"
else bad "quiet-check" "$c0 $c6 $ca $cb $c5 $c4 $cn $co / $o6 / $o5 / $o4 / $oo"; fi

# 43. move makes the fresh folder beside the repository (a worktree on a new branch at this folder's last commit,
# clean), a hidden snapshot of the files not committed here, and the pointer; the step here then waits with "moved",
# quiet-check refuses it (4) until reset, which takes the folder as it is as the step's own.
r="$(repo qfmove)"; holder; L claim run1 "$h" 600 3 s1 --step "Move it, please" >/dev/null
L release 1 1 run1 stopped "stopped" >/dev/null; echo foreign > "$r/foreign.txt"
o="$(L move run2 "Move it, please" "a test" 2>&1)"; c=$?
{ read -r path; read -r nb; read -r ptr; } <<< "$o"
snap="$(git -C "$r" for-each-ref --format='%(refname)' refs/unattended/run2/)"
wr="$(q "SELECT wait_reason FROM tasks WHERE id = 1;")"; nc="$(q "SELECT next_command FROM tasks WHERE id = 1;")"
L quiet-check --step "Move it, please" >/dev/null 2>&1; cq=$?
L reset "Move it, please" >/dev/null; L quiet-check --step "Move it, please"; cr=$?
if [ $c = 0 ] && [[ $path == "$r-runs/move-it-please-"* ]] && [[ $nb == feature-fresh-* ]] &&
   [ "$(git -C "$path" branch --show-current)" = "$nb" ] && [ "$(git -C "$path" rev-parse HEAD)" = "$(git -C "$r" rev-parse HEAD)" ] &&
   [ -z "$(git -C "$path" status --porcelain)" ] && [ -f "$r/foreign.txt" ] && [ -n "$snap" ] &&
   [ "$(git -C "$path" show "$snap:foreign.txt")" = foreign ] &&
   grep -F -- "- The old folder: $r (left as it is" "$ptr" > /dev/null && grep -F -- "?? foreign.txt" "$ptr" > /dev/null &&
   grep -F -- "$snap" "$ptr" > /dev/null && [[ $(kinds) == *"moved"* ]] &&
   [[ $wr == "moved to a fresh folder: to $path (branch $nb"* ]] && [[ $nc == "carry on in the fresh folder: cd \"$path\","* ]] &&
   [ $cq = 4 ] && [ $cr = 0 ]
then ok "move: the fresh folder, its branch, the snapshot and the pointer; refused here until reset"
else bad "move" "$c $cq $cr / $o / $(kinds)"; fi

# 44. A step already done, or stopped by the cap, is the claim's to refuse: quiet-check passes it (0) with a change in
# the folder, rather than sending it to a fresh folder to run again; the claim then refuses it (4) as before.
r="$(repo qfdone)"; holder
L claim run1 "$h" 600 3 s1 --step "finished" >/dev/null; L release 1 1 run1 done "ok" >/dev/null
for n in 1 2 3; do L claim "c$n" "$h" 600 3 s2 --step "capped" >/dev/null; L release 2 "$n" "c$n" failed "x" >/dev/null; done
echo foreign > "$r/foreign.txt"
L quiet-check --step "finished"; cd1=$?; L quiet-check --step "capped"; cc=$?
RUN_MAX_CLAIMS=5 L quiet-check --step "capped" >/dev/null 2>&1; c5=$?
dc="$(L claim run9 "$h" 600 3 s1 --step "finished" 2>&1)"; d4=$?
if [ $cd1 = 0 ] && [ $cc = 0 ] && [ $c5 = 5 ] && [ $d4 = 4 ] && [[ $dc == *"already done"* ]] &&
   [ ! -e "$r-runs" ]; then ok "quiet-check leaves a done or capped step to the claim; a higher cap still checks"
else bad "done or capped" "$cd1 $cc $c5 $d4 / $dc"; fi

# 45. The pointer stays within its 12,000 bytes with a long handover: the handover is cut at a line, says so, and the
# pointer still ends with </pointer>.
r="$(repo qflong)"; holder; L claim run1 "$h" 600 3 s1 --step "long" >/dev/null
body="$(for i in $(seq 1 400); do printf 'line %03d of a handover that runs long, written to fill the pointer\n' "$i"; done)"
L handover-add 1 1 run1 1 claude "" "kept" "$body" >/dev/null
L release 1 1 run1 stopped "stopped" >/dev/null; echo foreign > "$r/foreign.txt"
o="$(L move run2 "long" "a test" 2>&1)"; c=$?; ptr="$(sed -n 3p <<< "$o")"
size="$(wc -c < "$ptr" | tr -d ' ')"
if [ $c = 0 ] && [ "$size" -le 12000 ] && [ "$size" -gt 9000 ] && [ "$(tail -n 1 "$ptr")" = "</pointer>" ] &&
   grep -F "cut here to fit the pointer" "$ptr" > /dev/null && grep -F "</handover>" "$ptr" > /dev/null &&
   grep -F "line 001 of a handover" "$ptr" > /dev/null
then ok "a long handover is cut at a line, and the pointer keeps its end"
else bad "long pointer" "$c $size / $o / $(tail -n 3 "$ptr" 2>&1)"; fi

# 46. A move from a fresh folder (in a repository whose path holds a space) makes its folder beside the main one, not
# inside a -runs folder of its own; its branch drops the earlier time; its pointer names the folder the step first
# ran in.
r="$(repo "qf space")"; holder; L claim run1 "$h" 600 3 s1 --step "again" >/dev/null
L release 1 1 run1 stopped "stopped" >/dev/null; echo foreign > "$r/foreign.txt"
o="$(L move run2 "again" "first move" 2>&1)"; c1=$?; f1="$(sed -n 1p <<< "$o")"; p1="$(sed -n 3p <<< "$o")"
g1="$(git -C "$f1" rev-parse --absolute-git-dir)"; mkdir -p "$g1/unattended/pointers"; cp "$p1" "$g1/unattended/pointers/1.md"
o2="$( cd "$f1" && .claude/ledger.sh claim run3 "$h" 600 3 s3 --step "again" >/dev/null &&
  .claude/ledger.sh release 1 1 run3 stopped "stopped" >/dev/null && echo more > "$f1/more.txt" &&
  .claude/ledger.sh move run4 "again" "second move" 2>&1 )"; c2=$?
f2="$(sed -n 1p <<< "$o2")"; b2="$(sed -n 2p <<< "$o2")"; p2="$(sed -n 3p <<< "$o2")"
if [ $c1 = 0 ] && [ $c2 = 0 ] && [[ $f1 == "$r-runs/again-"* ]] && [[ $f2 == "$r-runs/again-"* ]] && [ "$f1" != "$f2" ] &&
   [[ $b2 =~ ^feature-fresh-[0-9]{8}T[0-9]{6}Z(-[0-9])?$ ]] && [ "$(git -C "$f2" branch --show-current)" = "$b2" ] &&
   grep -F -- "- The old folder: $f1 (left as it is" "$p2" > /dev/null &&
   grep -F -- "- The folder the step first ran in: $r" "$p2" > /dev/null && [ ! -e "$f1-runs" ]
then ok "a second move goes beside the main folder, with the branch's base name and the first folder named"
else bad "second move" "$c1 $c2 / $f1 / $o2 / $(cat "$p2" 2>&1 | head -n 5)"; fi

echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
