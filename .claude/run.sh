#!/usr/bin/env bash
# The run launcher for an unattended run (CLAUDE.md › Where the agent stops). It starts the run with the unattended
# rules, keeps the run's whole output, and when the plan's usage limit stops the run partway, waits for the reset and
# resumes the same session, so the work finishes while the owner is away.
# Usage: .claude/run.sh [--after <run>] "<plan step>"      a new run, from a clean tree on a branch other than main
#        .claude/run.sh --resume <session id> [--after <run>] ["<prompt>"]
#                                                         carry on a run that stopped (its status file names the id)
# One run per working copy at a time (a lock in .git/unattended/; a git worktree has its own); runs in different
# repositories or worktrees go side by side and each waits on the shared limit by itself. Each run's output, session
# id and status are in .git/unattended/<run>/.
# Exit: 0 done; 2 stopped at the usage limit (reset too far out, or too many waits; the status file has the resume
# command); 3 ended normally but delivered nothing (no commit since the step began; the step waits, with the resume
# command); 4 a call stopped after writing nothing for RUN_HANG_SECONDS (the step waits, with the resume command); 1
# failed or refused; 130 or 143 stopped by Ctrl-C or kill (the status file has the resume command).
# The time cap and the stop notice (2026-11-29): a Claude Code call that writes no output for RUN_HANG_SECONDS (30 min;
# counted from its last output, or its start; never while the run waits) is stopped by the background loop, within one
# renewal, with the processes it started; the run ends stopped and the step waits with its resume command, never retried
# by itself. A claimed run that ends any other way than done, Ctrl-C or kill shows a notification with a sound on a Mac
# (osascript; it names the repository, the step and why; nothing elsewhere, or with RUN_NOTIFY=0).
# The task ledger (.claude/ledger.sh, .git/unattended/ledger.db): the run claims its step as a task before it starts,
# and a background loop renews the claim's lease, records when the run last wrote output, and keeps a hidden snapshot
# of work not yet committed (refs/unattended/<run>/<n>, a local ref); the run releases the task when it ends. A claim
# is refused while an earlier run's Claude Code still runs after its launcher was killed, for a step already done, and
# after RUN_MAX_CLAIMS claims of the step ended without finishing. A run whose claim is lost stops its Claude Code. A
# status left at running or waiting by a launcher that was killed is set to stopped by the next run.
# The rescue branch and the quiet flag (2026-11-29): a run that ends with work not committed, however it ends, keeps it
# on a local branch rescue/<step>/<UTC time> at its last snapshot, named in the status file (the scripts do not push
# it, and the unattended rules refuse a push that names rescue/); a killed run's last snapshot gets one at the next claim. While
# an attempt runs, the status file says "quiet=no output since HH:MM" once it has written nothing for a whole lease
# (RUN_LEASE_SECONDS), counted from its last output or its start; never while it waits at the usage limit.
# The truthful state and the restart report (2026-11-29): a run that ends stopped, failed or interrupted leaves its step
# with why it waits and the command that moves it on (its status file's resume command); the claim runs the sweep (a
# step whose launcher and Claude Code both ended goes back to ready with its reason; a Claude Code still running after
# its launcher ended is named, never stopped); then the run prints the restart report, what happened since the owner
# last read one (.claude/ledger.sh report), and keeps it in .git/unattended/reports/; nothing when nothing happened.
# The handover and the resume check: after each attempt the launcher keeps a handover for the step in the ledger
# (never committed; .claude/ledger.sh handover "<step>" prints it): the last valid block Claude wrote between a
# <handover> line and a </handover> line, with five sections (objective, acceptance criteria, recent actions, files
# delivered, next action) and at most 8,000 bytes; or, when Claude wrote no valid one, its earlier one while no commit
# came since; or one the launcher builds from the git log since the step started, the files not committed and the
# last output. Each is a new row; the latest goes to a fresh session, in its prompt; a
# resumed one never does. A session is resumed only while the step's record (.claude/ledger.sh session-check) has the
# same session, working folder and instructions hash (the run note, its flags, .claude/unattended.json and
# .claude/settings.json); otherwise a fresh session starts with the handover and the ledger logs why. When Claude
# Code finds no conversation for the session it resumes, the run starts one fresh session, once.
# Retries done right (2026-11-29): an attempt that fails on a temporary error (no result at all, the API answering 5xx,
# 529 or 408, an overload or a dropped connection, read from the error's own words) is retried by the launcher itself,
# resuming the same session, after waits of RUN_RETRY_DELAYS (30 s, 1, 2, 4 and 8 min), never past
# RUN_RETRY_WINDOW_SECONDS (30 min) from the series' first failure; past either the run ends failed, a failed claim. The
# count is the step's, in the ledger: a run killed mid-series leaves it, and the next run of the step waits for the
# retry's time and carries on from it; a retry that got somewhere (a commit, or an attempt longer than the window)
# starts the count over, at most 3 times a run; the usage limit answering and the step's end close it. A Claude Code
# stopped by a signal is not retried. Every next command the launcher and the ledger print for a step that has run
# names the run it follows (--after <run>), except after a lost claim, when another run holds the step: the claim
# refuses it once that run is not the step's latest, so the same command given twice runs once. One run per working copy holds (the lock and the claim); two worktrees have two ledgers.
# The quiet folder (2026-11-29): a run reuses this working copy only when it is proven quiet: no earlier run's Claude
# Code still runs here, and the files not committed, if any, are exactly what the step's last run left (a clean tree is
# quiet; checked after the lock, and again after every wait, retry and usage limit alike). When it is not, the launcher
# leaves the folder as it is and starts the step in a fresh git worktree beside the repository, <repo>-runs/<step>-<UTC
# time>, on a new branch <branch>-fresh-<UTC time> from this folder's last commit, with a pointer to the old folder in the
# fresh session's first prompt: its path, branch, last commit, the files not committed, a hidden snapshot of them, and
# the step's latest handover (.claude/ledger.sh move). The step here then waits with "moved to <path>", and commands for
# it here are refused until .claude/ledger.sh reset "<step>". Each folder keeps its own ledger; the scripts never delete
# a fresh folder (git worktree remove <path> does). Files not committed for a step that never ran here are the owner's
# own work, so that run is refused, as before. A live launcher here still refuses a second one: wait for it.
# Needs jq and sqlite3. Settings, all optional: RUN_MAX_WAIT_HOURS (24), RUN_MAX_WAITS (6), RUN_MARGIN_SECONDS (120),
# RUN_JITTER_SECONDS (60), RUN_FALLBACK_WAIT_SECONDS (1800), RUN_POLL_SECONDS (60), RUN_LEASE_SECONDS (600),
# RUN_RENEW_SECONDS (120), RUN_MAX_CLAIMS (3), RUN_RETRY_DELAYS ("30 60 120 240 480"; set but empty, no automatic
# retries), RUN_RETRY_WINDOW_SECONDS (1800), RUN_HANG_SECONDS (1800; 0, no time cap), RUN_NOTIFY (1; 0, no notice),
# RUN_NOTIFY_BIN (osascript), CLAUDE_BIN (claude).
# Written for the bash a Mac ships (3.2).
set -uo pipefail

max_wait_hours="${RUN_MAX_WAIT_HOURS:-24}"
max_waits="${RUN_MAX_WAITS:-6}"
margin="${RUN_MARGIN_SECONDS:-120}"
jitter="${RUN_JITTER_SECONDS:-60}"
fallback="${RUN_FALLBACK_WAIT_SECONDS:-1800}"
poll="${RUN_POLL_SECONDS:-60}"
lease="${RUN_LEASE_SECONDS:-600}"
renew_every="${RUN_RENEW_SECONDS:-120}"
max_claims="${RUN_MAX_CLAIMS:-3}"
claude_bin="${CLAUDE_BIN:-claude}"
retry_delays="${RUN_RETRY_DELAYS-30 60 120 240 480}" # set but empty: no automatic retries
retry_window="${RUN_RETRY_WINDOW_SECONDS:-1800}"
hang="${RUN_HANG_SECONDS:-1800}" # 0: no time cap on a call
notify="${RUN_NOTIFY:-1}"
notify_bin="${RUN_NOTIFY_BIN:-osascript}"
usage='usage: .claude/run.sh [--after <run>] "<plan step>"  |  .claude/run.sh --resume <session id> [--after <run>] ["<prompt>"]'
resume_prompt="The run stopped (at the usage limit, or on a temporary error) and has resumed. Check git status, then \
carry on with the plan step from where you stopped."
handover_max=8000

refuse() { echo "run.sh: $1" >&2; exit 1; }
for v in "$max_wait_hours" "$max_waits" "$margin" "$jitter" "$fallback" "$poll" "$lease" "$renew_every" "$max_claims" \
  "$retry_window" "$hang"; do
  [[ $v =~ ^[0-9]+$ ]] || refuse "the RUN_* settings take whole numbers; got '$v'"
done
[ "$retry_window" -gt 0 ] || refuse "RUN_RETRY_WINDOW_SECONDS must be above 0"
n=0
for v in $retry_delays; do
  [[ $v =~ ^[0-9]+$ ]] && [ "$v" -gt 0 ] || refuse "RUN_RETRY_DELAYS takes whole numbers above 0, apart by spaces; got '$v'"
  n=$((n + 1))
done
[ "$n" -le 10 ] || refuse "RUN_RETRY_DELAYS takes at most 10 waits; got $n"
[ "$poll" -gt 0 ] && [ "$fallback" -gt 0 ] || refuse "RUN_POLL_SECONDS and RUN_FALLBACK_WAIT_SECONDS must be above 0"
[ "$renew_every" -gt 0 ] && [ "$lease" -gt "$renew_every" ] || refuse "RUN_LEASE_SECONDS must be above RUN_RENEW_SECONDS, \
and both above 0"
[ "$max_claims" -gt 0 ] || refuse "RUN_MAX_CLAIMS must be above 0"
[ "$hang" -eq 0 ] || [ "$hang" -gt "$renew_every" ] || refuse "RUN_HANG_SECONDS must be 0 (no time cap) or above \
RUN_RENEW_SECONDS"
case "$notify" in 0 | 1) ;; *) refuse "RUN_NOTIFY takes 1 (a notice) or 0 (none); got '$notify'" ;; esac

sid=""
step=""
after="" # the duplicate guard: the run this command follows; the claim refuses it once that run is not the step's latest
take_after() { [[ ${1:-} =~ ^[0-9]{8}T[0-9]{6}Z-[0-9]+$ ]] || refuse "--after takes a run's name, as in a status \
file's resume line (such as 20261129T174200Z-12345); got '${1:-}'"; after="$1"; }
if [ "${1:-}" = --resume ]; then
  sid="${2:-}"
  [[ $sid =~ ^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$ ]] || refuse "$usage"
  shift 2
  if [ "${1:-}" = --after ]; then take_after "${2:-}"; shift 2; fi
  [ $# -le 1 ] || refuse "$usage"
  [ -z "${1:-}" ] || resume_prompt="$1"
else
  if [ "${1:-}" = --after ]; then take_after "${2:-}"; shift 2; fi
  step="${1:-}"
  [ -n "$step" ] && [ $# -eq 1 ] || refuse "$usage"
fi

command -v jq >/dev/null 2>&1 || refuse "jq is missing; install it, then start the run again"
command -v sqlite3 >/dev/null 2>&1 || refuse "sqlite3 is missing; install it, then start the run again"
command -v "$claude_bin" >/dev/null 2>&1 || refuse "Claude Code ($claude_bin) is not on the PATH"
top="$(git rev-parse --show-toplevel 2>/dev/null)" || refuse "not inside a git repository"
cd "$top" || refuse "cannot enter $top"
top="$(pwd -P)"
[ -f .claude/unattended.json ] || refuse "no .claude/unattended.json here, so the run has no unattended rules"
ledger="$top/.claude/ledger.sh"
[ -x "$ledger" ] || refuse "no .claude/ledger.sh here, so the run cannot claim its task"
branch="$(git branch --show-current)"
[ -n "$branch" ] || refuse "no branch checked out (detached HEAD)"
case "$branch" in main | master) refuse "on $branch; an unattended run works on its own branch" ;; esac
start_head="$(git rev-parse -q --verify HEAD 2>/dev/null)" # this run's start: what a step with no base delivered
# A run moved here keeps the step's base, the commit its first session started from in the old folder (move_away).
step_base="${RUN_STEP_BASE:-}"; unset RUN_STEP_BASE
[[ $step_base =~ ^[0-9a-f]{40}([0-9a-f]{24})?$ ]] && git cat-file -e "$step_base^{commit}" 2>/dev/null || step_base=""
# A run moved here from a folder that was not quiet carries the pointer to it (move_away, below).
pointer_in="${RUN_POINTER:-}"; unset RUN_POINTER
moves="${RUN_MOVES:-0}"; unset RUN_MOVES RUN_LEFT_TREE; [[ $moves =~ ^[0-9]+$ ]] || moves=0 # moves this launcher has made already

# The note tells the run how its commands are matched: the rules read a command's text, so `git -C <folder> status`
# is refused where `git status` is allowed (seen in the live test on the Mac, 2026-11-28); and asks it for the
# handover a fresh session gets if this one cannot be resumed.
run_note="This run is unattended: nobody answers a prompt, and a command the unattended rules do not allow is refused \
at once. The rules match a command's text, so run each command from the repository's top in its plain form: git \
status, never git -C <folder> status or cd <folder> && git status. A refused command refuses that command only, not \
the tool: run the next one in its plain form, one command at a time. After each commit, and as the last thing before \
you end, write a handover for this plan step in your reply: a line <handover>, then five sections headed exactly \
## Objective, ## Acceptance criteria, ## Recent actions, ## Files delivered and ## Next action, then a line \
</handover>, at most 8,000 bytes in all (an accented letter counts two). The launcher keeps the last one outside the repository and gives it to \
a fresh session if this one cannot be resumed, so write what that session needs to carry on: what the step is for, \
how to tell it is done, what is done, which files, and the next action. Never put a secret in it."
flags=(--permission-mode dontAsk --permission-prompts none --settings .claude/unattended.json
  --output-format stream-json --verbose --append-system-prompt "$run_note")
instructions_hash() { # what a resumed session was started with: the flags (the note among them) and the rule files
  { printf '%s\n' "${flags[@]}"; for f in .claude/unattended.json .claude/settings.json; do
      printf '== %s\n' "$f"; cat "$f" 2>/dev/null; done; } | git hash-object --stdin; }
new_sid() { local u
  if command -v uuidgen >/dev/null 2>&1; then u="$(uuidgen)"
  elif [ -r /proc/sys/kernel/random/uuid ]; then u="$(cat /proc/sys/kernel/random/uuid)"
  else u="$(python3 -c 'import uuid; print(uuid.uuid4())')"
  fi
  tr '[:upper:]' '[:lower:]' <<< "$u"; }

state="$(git rev-parse --absolute-git-dir)/unattended"
mkdir -p "$state" || refuse "cannot create $state"
# The lock is a symbolic link whose target is the owner's process id: made in one step, so two launchers cannot both
# take it. A lock whose process has ended is moved aside (only one launcher can win the move) and taken again.
lock="$state/lock"
if ! ln -s "$$" "$lock" 2>/dev/null; then
  other="$(readlink "$lock" 2>/dev/null || true)"
  if [[ $other =~ ^[0-9]+$ ]] && kill -0 "$other" 2>/dev/null; then
    refuse "another run is going here (process $other); one run per working copy, so wait for it"
  fi
  aside="$lock.stale.$$"
  mv "$lock" "$aside" 2>/dev/null || refuse "another launcher is taking the lock $lock; start again in a moment"
  moved="$(readlink "$aside" 2>/dev/null || true)"
  if [ "$moved" != "$other" ]; then # another launcher took the lock in between: give it back
    ln -s "$moved" "$lock" 2>/dev/null; rm -f "$aside"
    refuse "another run is going here (process $moved); one run per working copy, so wait for it"
  fi
  rm -f "$aside"
  ln -s "$$" "$lock" 2>/dev/null || refuse "another launcher took the lock $lock; one run per working copy"
fi

run="$(date -u +%Y%m%dT%H%M%SZ)-$$"
# move_away "<why>": this folder is not quiet. The ledger leaves it as it is, makes the fresh folder (a git worktree)
# and the pointer; the launcher writes a status here that names the fresh folder, gives back the lock and runs the step
# there, in this same process. Ends this script either way.
move_away() { local why="$1" st out err path nb ptr sb="" d="$state/$run" i=0
  st="$step"; [ -n "$st" ] || st="$("$ledger" session-step "$sid" 2>/dev/null)"
  if [ -z "$st" ]; then rm -f "$lock"; refuse "this folder is not quiet ($why), and the ledger has no step for \
session $sid to start in a fresh folder"; fi
  # at most two moves in a row from one launcher: a folder that is not quiet each time is the owner's to look at
  if [ "$moves" -ge 2 ]; then rm -f "$lock"; refuse "this folder is not quiet ($why), and the step has already moved \
$moves times from this command; look at the folders before starting it again"; fi
  err="$state/move.err.$$"
  if ! out="$("$ledger" move "$run" "$st" "$why" 2>"$err")"; then
    out="$(cat "$err" 2>/dev/null)"; rm -f "$err" "$lock"
    refuse "this folder is not quiet ($why), and no fresh folder could be made: ${out#ledger.sh: }"; fi
  rm -f "$err"
  { read -r path; read -r nb; read -r ptr; read -r sb; } <<< "$out"
  # the status keeps what the run wrote (its session and rescue branch, when it ran here) under the new state
  mkdir -p "$d" && printf '%s\n' "$st" > "$d/step" &&
  { grep -Ev '^(state|detail|updated|quiet|resume|moved_to|pointer)=' "$d/status" 2>/dev/null
    printf 'state=moved\n'; grep -q '^branch=' "$d/status" 2>/dev/null || printf 'branch=%s\n' "$branch"
    printf 'detail=this folder was not quiet (%s), so the step moved to a fresh folder\n' "$why"
    printf 'updated=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"; printf 'moved_to=%s (branch %s)\n' "$path" "$nb"
    printf 'pointer=%s\n' "$ptr"; } > "$d/status.tmp" && mv "$d/status.tmp" "$d/status"
  echo "run.sh: this folder is not quiet: $why"
  echo "run.sh: moved: the step starts in a fresh folder, $path, on branch $nb; this folder is left as it is"
  rm -f "$lock"
  # the fresh run's name must differ from this one's (the hidden snapshots are shared by both folders), and both carry
  # this process's number: wait for the next second
  while [ "$(date -u +%Y%m%dT%H%M%SZ)" = "${run%-*}" ] && [ "$i" -lt 30 ]; do sleep 0.1; i=$((i + 1)); done
  cd "$path" || refuse "cannot enter the fresh folder $path"
  unset RUN_LEDGER_DB RUN_LEDGER_TASK RUN_LEDGER_EPOCH # this folder's claim; the fresh folder has its own ledger
  RUN_POINTER="$ptr" RUN_STEP_BASE="$sb" RUN_MOVES=$((moves + 1)) exec bash .claude/run.sh "$st"
  refuse "cannot start .claude/run.sh in the fresh folder $path"; }
# The quiet folder: before the claim, whether this working copy is quiet for the step.
if [ -z "$sid" ]; then quiet="$("$ledger" quiet-check --step "$step" ${after:+--after} ${after:+"$after"} 2>&1)"
else quiet="$("$ledger" quiet-check --session "$sid" ${after:+--after} ${after:+"$after"} 2>&1)"; fi
case $? in
  0) ;;
  5) move_away "$quiet" ;;
  6) rm -f "$lock"; refuse "the working tree has changes and this step has not run here before; commit or stash them \
first, so the run starts from a known state" ;;
  *) rm -f "$lock"; refuse "${quiet#ledger.sh: }" ;;
esac
# The commands that move the step on after this run, each naming this run (the duplicate guard): the next claim refuses
# one once another run of the step has started, so a command given twice runs once.
resume_cmd() { echo ".claude/run.sh --resume $sid --after $run"; }
fresh_cmd() { echo ".claude/run.sh --after $run \"<step>\""; }
dir="$state/$run"
resuming=""
if [ -z "$sid" ]; then
  sid="$(new_sid)"
  claimed="$("$ledger" claim "$run" "$$" "$lease" "$max_claims" "$sid" --step "$step" ${after:+--after} ${after:+"$after"} 2>&1)"
else
  resuming=1
  claimed="$("$ledger" claim "$run" "$$" "$lease" "$max_claims" "$sid" --session-step ${after:+--after} ${after:+"$after"} 2>&1)"
fi
if ! [[ $claimed =~ ^[0-9]+\ [0-9]+$ ]]; then
  rm -f "$lock"; refuse "the ledger refused the claim: ${claimed#ledger.sh: }"
fi
task="${claimed% *}"
epoch="${claimed#* }"
mkdir -p "$dir" || { "$ledger" release "$task" "$epoch" "$run" stopped "cannot create $dir" >/dev/null 2>&1
  rm -f "$lock"; refuse "cannot create $dir"; }
step_text="$step"
[ -n "$step_text" ] || step_text="$("$ledger" step "$task" 2>/dev/null)"
printf '%s\n' "$step_text" > "$dir/step"
printf '%s\n' "$sid" > "$dir/session-id"
# A run moved here keeps the pointer to the old folder with the step: every fresh session of the step here gets it.
moved_from=""
if [ -n "$pointer_in" ] && [ -s "$pointer_in" ] && mkdir -p "$state/pointers" &&
   cp "$pointer_in" "$state/pointers/$task.md"; then
  moved_from="$(sed -n 's/^- The old folder: \(.*\) (left as it is; .*/\1/p' "$state/pointers/$task.md" | head -n 1)"
  "$ledger" event "$task" "$epoch" "$run" moved-from "started here because ${moved_from:-the folder it ran in} was not \
quiet; the pointer to it is in the session's prompt" >/dev/null 2>&1
fi

# A status left at running or waiting belongs to a launcher that ended without writing its last one: this run holds
# the lock, so no other launcher here is alive.
for f in "$state"/2*/status; do
  [ -f "$f" ] && [ "$f" != "$dir/status" ] || continue
  grep -Eq '^state=(running|waiting)$' "$f" || continue
  { grep -Ev '^(state|detail|updated|quiet)=' "$f"; printf 'state=stopped\n'
    printf 'detail=the launcher ended without a last status (killed, crashed or the power went); found by run %s\n' "$run"
    printf 'updated=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"; } > "$f.tmp" && mv "$f.tmp" "$f"
done

# The status file is put together from the launcher's own part (status.base: state, detail, resume command), the last
# output, the quiet flag and the rescue branch, by the launcher when its state changes and by the background loop at
# each renewal, so the quiet flag shows while nothing else changes. Each write goes through a temporary file and a
# move. Should the loop's write land just after the launcher's with the part before it, the next renewal puts it right;
# the loop is stopped before a run's last status.
compose_status() { local f="$dir/status.tmp.${1:-launcher}" q="" # its argument names the writer, so two never share a file
  [ -s "$dir/status.base" ] || return 0
  grep -q '^state=running$' "$dir/status.base" && q="$(quiet_flag)"
  { cat "$dir/status.base"
    [ ! -s "$dir/last-output" ] || printf 'last_output=%s\n' "$(cat "$dir/last-output")"
    [ -z "$q" ] || printf 'quiet=%s\n' "$q"
    [ -z "$rescue" ] || printf 'rescue=%s (the work not committed when the run ended; a local branch; the scripts do not push it)\n' \
      "$rescue"; } > "$f" && mv -f "$f" "$dir/status"; }
write_status() { # state, detail, resume command: the status file and the launcher's line; status() also logs it
  local f="$dir/status.base.tmp"
  # an end state: the loop stops first, so its write cannot land after this one with the part before it
  case "$1" in running | waiting) ;; *) stop_renewer ;; esac
  { printf 'state=%s\n' "$1"; printf 'session=%s\n' "$sid"; printf 'branch=%s\n' "$branch"
    printf 'detail=%s\n' "$2"; printf 'updated=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'ledger=task %s, claim %s (.claude/ledger.sh status)\n' "$task" "$epoch"
    [ -z "$moved_from" ] || printf 'moved_from=%s\n' "$moved_from"
    [ -z "${3:-}" ] || printf 'resume=%s\n' "$3"; } > "$f" && mv -f "$f" "$dir/status.base"
  compose_status
  echo "run.sh: $1: $2"
  [ -z "$rescue" ] || [ "$1" = running ] || [ "$1" = waiting ] || echo "run.sh: the work not committed is on the \
local branch $rescue (the scripts do not push it)"
}
status() { write_status "$@"; "$ledger" event "$task" "$epoch" "$run" "$1" "$2" >/dev/null 2>&1; }
finished=""
released=""
stop_renewer() { [ -z "$renewer" ] || { kill "$renewer" 2>/dev/null; wait "$renewer" 2>/dev/null; renewer=""; }; }
keep_work() { # outcome: a snapshot of work not committed and a rescue branch at it, if the tree differs from HEAD
  rescue="$("$ledger" rescue "$task" "$epoch" "$run" "$1" 2>/dev/null | tail -n 1)" || rescue=""; }
finish() { # ledger outcome, status state, detail, resume command: keeps a snapshot and, when work is left not
  # committed, a rescue branch at it; releases; writes the status.
  # The release comes before the status: when it finds the claim lost (another run took the task), the run ends
  # failed (exit 1), whatever it was about to report, since its work may overlap the other run's.
  local rc
  finished=1
  stop_renewer # first, so no renewal reads the released claim as lost
  keep_work "$1"
  "$ledger" release "$task" "$epoch" "$run" "$1" "$3" "${4:-}" >/dev/null 2>&1; rc=$? # the resume command: the next one
  released="$rc"
  if [ "$rc" -eq 3 ]; then
    status failed "the claim on the task was lost (another run took it) before this run could end as $2: $3" \
      ".claude/run.sh --resume $sid"
    exit 1
  fi
  if [ "$rc" -eq 0 ]; then write_status "$2" "$3" "${4:-}" # the release has logged this end in the ledger
  else
    echo "run.sh: the ledger did not take the release of task $task; .claude/ledger.sh status shows why" >&2
    status "$2" "$3" "${4:-}"
  fi
}
renewer=""
out=""
refreshed=""
rescue=""
# The stop notice: a claimed run that ends any way but done (exit 0) or stopped by a signal (130, 143) shows a
# notification with a sound, through osascript on a Mac; with no such command, or RUN_NOTIFY=0, nothing. Its text is
# the status file's state and detail, the repository and the step, given to the script as its arguments (never written
# into it) on one line each, and cut there by characters; it never stops the run from ending.
notify_end() { local s d what title
  case "$1" in 0 | 130 | 143) return 0 ;; esac
  [ "$notify" = 1 ] && command -v "$notify_bin" >/dev/null 2>&1 || return 0
  s="$(sed -n 's/^state=//p' "$dir/status" 2>/dev/null | tail -n 1)"; [ -n "$s" ] || s="ended"
  d="$(sed -n 's/^detail=//p' "$dir/status" 2>/dev/null | tail -n 1)"
  what="$step"; [ -n "$what" ] || what="$("$ledger" step "$task" 2>/dev/null)"
  title="$(basename "$top"): run $s (exit $1)"
  "$notify_bin" -e 'on run argv' -e 'set t to {}' -e 'repeat with i from 1 to 3' \
    -e 'set x to item i of argv' -e 'if length of x > 200 then set x to text 1 thru 200 of x' \
    -e 'set end of t to x' -e 'end repeat' \
    -e 'display notification (item 1 of t) with title (item 2 of t) subtitle (item 3 of t) sound name "Glass"' \
    -e 'end run' "$(printf '%s' "$d" | tr '\n\r' '  ')" "$(printf '%s' "$title" | tr '\n\r' '  ')" \
    "$(printf '%s' "$what" | tr '\n\r' '  ')" < /dev/null > /dev/null 2>&1 || true
}
on_exit() {
  local rc=$? # the run's exit code, for the stop notice
  stop_renewer
  # a run stopped from outside records its last output (the stop cut short the wait for Claude Code, so the attempt's
  # end did not) and keeps the handover of the attempt it stopped, unless its claim was lost
  if [ -n "$out" ] && [ -z "$finished" ] && [ ! -e "$dir/lost" ]; then note_output
    [ "$refreshed" = "$attempt" ] || handover_refresh "$attempt" "stopped from outside (interrupted)"; fi
  [ -n "$finished" ] || finish interrupted stopped "interrupted before the run ended" "$(resume_cmd)"
  if [ "$(readlink "$lock" 2>/dev/null)" = "$$" ]; then rm -f "$lock"; fi
  notify_end "$rc"
}
child=""
trap on_exit EXIT
trap '[ -z "$child" ] || kill "$child" 2>/dev/null; exit 130' INT
trap '[ -z "$child" ] || kill "$child" 2>/dev/null; exit 143' TERM

# The restart report (the truthful state, 2026-11-29), once the traps are set, so a stop here still releases the
# claim. The claim ran the sweep: a step whose run ended without
# releasing it went back to ready with its reason, and a Claude Code left running after its launcher ended is named,
# never stopped. The report lists what happened since the owner last read one: steps finished, stopped, failed or
# lost, rescue branches, quiet spells, leases that ran out while the Mac slept; then every open step's one state, this
# run's included. Printed once, here, and kept in .git/unattended/reports/; nothing when nothing happened. A report
# that cannot be made does not stop the run.
"$ledger" report --new-only 2>/dev/null

# On a Mac, keep it from idle sleep until this script ends, waits included (a closed lid still sleeps it).
command -v caffeinate >/dev/null 2>&1 && { caffeinate -i -w $$ >/dev/null 2>&1 & }
limit_words='(usage|session|weekly|5-hour|five-hour|plan)[[:space:]-]limit|hit your limit|limit reached'
temporary_words='overloaded|internal server error|bad gateway|service unavailable|gateway time-?out|api error: ?5[0-9][0-9]|\
status (code )?5[0-9][0-9]|econnreset|etimedout|econnrefused|enotfound|eai_again|socket hang up|fetch failed|\
network error|connection error|request timed out|connection timed out'
human() { # a Mac's date takes -r; GNU date takes -d
  if [ "$(uname)" = Darwin ]; then date -u -r "$1" +%Y-%m-%dT%H:%M:%SZ; else date -u -d "@$1" +%Y-%m-%dT%H:%M:%SZ; fi; }
mtime() { stat -c %Y "$1" 2>/dev/null || stat -f %m "$1"; }
note_output() { local m # the attempt's last output (its file's time), into the ledger and the status file
  [ -s "$out" ] && m="$(mtime "$out")" || return 0
  "$ledger" output "$task" "$epoch" "$m" >/dev/null 2>&1; human "$m" > "$dir/last-output"
  printf '%s\n' "$m" > "$dir/last-output-at"; }
hhmm() { # local HH:MM, with the date before it when it is not today
  local d h
  if [ "$(uname)" = Darwin ]; then d="$(date -r "$1" +%Y-%m-%d)"; h="$(date -r "$1" +%H:%M)"
  else d="$(date -d "@$1" +%Y-%m-%d)"; h="$(date -d "@$1" +%H:%M)"; fi
  [ "$d" = "$(date +%Y-%m-%d)" ] && echo "$h" || echo "$d $h"; }
# quiet_since prints when the running attempt last showed a sign of life (its last output, or its start, whichever is
# later) when that is a whole lease ago or more, else nothing. quiet_flag says it in words (the quiet flag,
# 2026-11-29): a run that writes nothing for that long may be stuck.
# last_sign prints that time whatever it is (the time cap counts from it).
last_sign() { local ref s f
  ref="$(cat "$dir/attempt-start-at" 2>/dev/null)"; [[ $ref =~ ^[0-9]+$ ]] || return 0
  s="$(cat "$dir/last-output-at" 2>/dev/null)"; [[ $s =~ ^[0-9]+$ ]] && [ "$s" -gt "$ref" ] && ref="$s"
  # the attempt's output file itself, so a ledger too busy to record the output never makes a live call look silent
  f="$(ls -t "$dir"/attempt-*.jsonl 2>/dev/null | head -n 1)"
  [ -n "$f" ] && s="$(mtime "$f")" && [[ $s =~ ^[0-9]+$ ]] && [ "$s" -gt "$ref" ] && ref="$s"
  echo "$ref"; }
quiet_since() { local ref; ref="$(last_sign)"; [ -n "$ref" ] || return 0
  [ $(( $(date +%s) - ref )) -ge "$lease" ] && echo "$ref"; return 0; }
dur() { [ "$1" -ge 60 ] && echo "$(( $1 / 60 )) min" || echo "$1 s"; } # seconds, in minutes from a minute on
quiet_flag() { local q; q="$(quiet_since)"; [ -n "$q" ] || return 0
  echo "no output since $(hhmm "$q") ($(dur $(( $(date +%s) - q ))); a lease is $(dur "$lease")), so the run may be \
stuck"; }
wait_until() { local now s; now="$(date +%s)"
  while [ "$now" -lt "$1" ]; do # short sleeps against the clock, so a Mac that slept still wakes on time
    s="$poll"; [ $(( $1 - now )) -lt "$s" ] && s=$(( $1 - now ))
    sleep "$s" & child=$!; wait "$child"; child=""
    now="$(date +%s)"
  done; }

# The handover. handover_blocks writes each block Claude wrote between a <handover> line and a </handover> line in an
# attempt's output (its messages and its result), in order, to <folder>/block-<n>, and prints how many there were.
handover_blocks() {
  jq -R -r 'fromjson? | select(type == "object")
    | if .type == "assistant" then (.message.content | if type == "array" then .[] else empty end
        | select(type == "object" and .type == "text") | .text)
      elif .type == "result" then (.result // "" | tostring) else empty end' "$1" 2>/dev/null |
  awk -v d="$2" '/^[[:space:]]*<handover>[[:space:]]*$/ { inb = 1; buf = ""; next }
    /^[[:space:]]*<\/handover>[[:space:]]*$/ { if (inb) { n++; f = d "/block-" n; printf "%s", buf > f; close(f) }
      inb = 0; next }
    inb { buf = buf $0 "\n" }
    END { print n + 0 }'
}
# handover_check prints why a file is not a valid handover, or nothing: at most $handover_max bytes, and each of the
# five sections present and not empty.
handover_check() { local size
  size="$(wc -c < "$1" | tr -d ' ')"
  [ "$size" -gt 0 ] || { echo "it was empty"; return; }
  [ "$size" -le "$handover_max" ] || { echo "it was $size bytes, over $handover_max"; return; }
  awk 'BEGIN { n = split("Objective|Acceptance criteria|Recent actions|Files delivered|Next action", h, "|") }
    /^## / { cur = substr($0, 4); sub(/[[:space:]]+$/, "", cur); seen[cur] = 1; next }
    /[^[:space:]]/ { if (cur != "") body[cur] = 1 }
    END { for (i = 1; i <= n; i++) {
        if (!(h[i] in seen)) { print "it had no ## " h[i] " section"; exit }
        if (!(h[i] in body)) { print "its ## " h[i] " section was empty"; exit } } }' "$1"
}
section() { # name: the lines of that section of the handover on standard input, without its heading
  awk -v want="$1" '/^## / { cur = substr($0, 4); sub(/[[:space:]]+$/, "", cur); next } cur == want'; }
# The step's handovers in the ledger: ho_text prints the latest (Claude's latest with claude), ho_meta its source,
# commit, time and size (source|commit|time|bytes), each nothing when there is none; each fails when the ledger
# cannot be read (busy past its timeout), and the callers then write nothing.
ho_text() { "$ledger" handover-text "$task" ${1:+claude} 2>/dev/null; }
ho_meta() { "$ledger" handover-meta "$task" ${1:+claude} 2>/dev/null; }
ho_field() { local IFS='|' f; read -r -a f <<< "$1"; printf '%s' "${f[$2]:-}"; } # meta, field number
# ho_add keeps a handover: attempt, source, detail (logged), text. A lost claim marks the run lost; a ledger busy past
# its timeout keeps the step's earlier handover, and says so.
ho_add() { local rc
  "$ledger" handover-add "$task" "$epoch" "$run" "$1" "$2" "$(git rev-parse -q --verify HEAD)" "$3" "$4" \
    >/dev/null 2>&1; rc=$?
  [ "$rc" -ne 3 ] || : > "$dir/lost"
  [ "$rc" -ne 1 ] || echo "run.sh: the ledger did not keep the handover of attempt $1 (busy or unreadable); the \
step's earlier one stays" >&2
  return "$rc"; }
# whole_chars drops a character cut in two (where there is iconv). cut_lines shortens long lines to 160 bytes, so the
# lists fit, counted in bytes on every system: a Mac's cut -c counts characters in a UTF-8 locale, where a line of
# accented letters reached 308 bytes and the section's byte limit then cut its list short (live test, 2026-11-28).
# cut_bytes keeps at most that many bytes. Both end with whole characters.
whole_chars() { if command -v iconv >/dev/null 2>&1; then iconv -c -f UTF-8 -t UTF-8 2>/dev/null || true; else cat; fi; }
cut_lines() { LC_ALL=C cut -b 1-160 | whole_chars; }
cut_bytes() { head -c "$1" | whole_chars; }
list() { # at most that many lines of standard input, indented, then how many more
  awk -v max="$1" 'NR <= max { print "  " $0 } END { if (NR > max) print "  and " NR - max " more" }' | cut_lines; }
# handover_fallback writes the launcher's own handover to standard output: the facts git and the run keep, and what
# Claude's last valid handover said about acceptance and the next action. Arguments: why, how the attempt ended.
# Each part has its own limit (lines of at most 160 bytes, 8 commits, 7 files of each kind, the parts carried
# from Claude cut at 800 and 900 bytes), so the whole stays under $handover_max bytes and keeps its next action.
handover_fallback() { local base n uncommitted snap cl cl_at
  cl="$(ho_text claude)"; cl_at="$(ho_field "$(ho_meta claude)" 2)"
  base="$("$ledger" base "$task" 2>/dev/null)"
  git rev-parse -q --verify "${base:-x}^{commit}" >/dev/null 2>&1 || base=""
  {
    printf '<!-- written by run.sh at %s, for run %s: %s -->\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$run" "$1" |
      cut_bytes 400
    printf '## Objective\n%s\n\n## Acceptance criteria\n' "$(printf '%s' "$step_text" | cut_bytes 1000)"
    if [ -n "$(section 'Acceptance criteria' <<< "$cl")" ]; then
      printf '(From the last handover Claude wrote, %s.)\n' "$(human "$cl_at")"
      section 'Acceptance criteria' <<< "$cl" | cut_bytes 800; printf '\n'
    else printf 'Not recorded by the run: read the plan step and the SPEC.\n'; fi
    {
      printf '\n## Recent actions\n- The last attempt %s; last output %s.\n' "$2" \
        "$(cat "$dir/last-output" 2>/dev/null || echo none)"
      if [ -n "$base" ]; then
        n="$(git rev-list --count "$base..HEAD" 2>/dev/null || echo 0)"
        printf -- '- %s commit(s) since the step started at %s:\n' "$n" "$(git rev-parse --short "$base")"
        git log --format='  - %h %s' -n 8 "$base..HEAD" 2>/dev/null | cut_lines
        [ "$n" -le 8 ] || printf '  - and %s more (git log)\n' "$((n - 8))"
      else printf -- '- No record of the commit the step started from; git log shows the branch.\n'; fi
    } | cut_bytes 1600
    {
      printf '\n## Files delivered\n'
      if [ -n "$base" ]; then printf 'Committed since the step started:\n'
        n="$(git diff --name-status "$base" HEAD 2>/dev/null)"
        if [ -n "$n" ]; then printf '%s\n' "$n" | list 7; else printf '  none\n'; fi
      fi
      uncommitted="$(git status --porcelain 2>/dev/null)"
      if [ -n "$uncommitted" ]; then printf 'Not committed (git status --short):\n'
        printf '%s\n' "$uncommitted" | list 7
        snap="$(git for-each-ref --sort=-refname --count=1 --format='%(refname)' "refs/unattended/$run/")"
        [ -z "$snap" ] || printf 'The hidden snapshot %s keeps a copy of them.\n' "$snap"
      else printf 'Nothing left uncommitted.\n'; fi
    } | cut_bytes 2400
    printf '\n## Next action\n'
    if [ -n "$(section 'Next action' <<< "$cl")" ]; then
      printf 'Claude'"'"'s last handover (%s) said:\n' "$(human "$cl_at")"
      section 'Next action' <<< "$cl" | cut_bytes 900; printf '\n'
    fi
    printf '%s\n' "Check git status and git log, then carry on with the plan step from where the work above stops; do \
not start it over."
  } | cut_bytes "$handover_max"
}
# handover_refresh keeps the attempt's handover: the last valid block Claude wrote in it; or, when it wrote none that
# is valid, Claude's earlier one while no commit came since; or the launcher's own. Arguments: the attempt number,
# how it ended.
handover_refresh() { local blocks="$dir/blocks-$1" n i w why size note="" meta
  refreshed="$1"
  rm -rf "$blocks"; mkdir -p "$blocks"
  n="$(handover_blocks "$out" "$blocks")"; [[ $n =~ ^[0-9]+$ ]] || n=0
  why="Claude wrote none in attempt $1"
  i="$n"
  while [ "$i" -gt 0 ]; do
    w="$(handover_check "$blocks/block-$i")"
    if [ -z "$w" ]; then
      w="$(cat "$blocks/block-$i")"; size="$(printf '%s' "$w" | wc -c | tr -d ' ')"
      [ "$i" -eq "$n" ] || note="; its later one was not valid: ${why#*was not valid: }"
      ho_add "$1" claude "written by Claude in attempt $1 ($size bytes)$note" "$w"
      rm -rf "$blocks"; return 0
    fi
    [ "$i" -lt "$n" ] || why="Claude's handover in attempt $1 was not valid: $w"
    i=$((i - 1))
  done
  rm -rf "$blocks"
  meta="$(ho_meta)" || { echo "run.sh: the ledger could not be read, so attempt $1's handover was not written \
(the step's earlier one stays)" >&2; return 1; }
  if [ "$(ho_field "$meta" 0)" = claude ] && [ "$(ho_field "$meta" 1)" = "$(git rev-parse -q --verify HEAD)" ]; then
    "$ledger" event "$task" "$epoch" "$run" handover "kept Claude's earlier handover: $why, and no commit came since" \
      >/dev/null 2>&1
    return 0
  fi
  ho_add "$1" launcher "written by the launcher: $why" "$(handover_fallback "$why" "$2")"
}
# fresh_prompt prints the prompt of a fresh session: the step, then, when the step has a handover, the handover and
# what git shows now.
fresh_prompt() { local base facts n body meta ptr=""
  meta="$(ho_meta)" && body="$(ho_text)" || return 1 # the ledger cannot be read: no prompt without the handover
  [ ! -s "$state/pointers/$task.md" ] || ptr="$(printf '\n\n%s' "$(cat "$state/pointers/$task.md")")"
  if [ -z "$meta" ]; then printf '%s%s' "$step_text" "$ptr"; return; fi
  base="$("$ledger" base "$task" 2>/dev/null)"
  facts="$(git status --porcelain 2>/dev/null | wc -l | tr -d ' ') file(s) not committed now"
  if [ -n "$base" ] && n="$(git rev-list --count "$base..HEAD" 2>/dev/null)"; then
    facts="$n commit(s) since the step started, the last $(git log -1 --format='%h %s' HEAD | cut -c 1-120); $facts"
  fi
  printf '%s\n\n%s\n\n<handover>\n%s\n</handover>' "$step_text" "This plan step was started before, in a session \
that is not resumed. Its handover follows, as of $(human "$(ho_field "$meta" 2)"). The work it names is already in this \
working copy ($facts), and the handover may be older than the last commits: check git status and git log first, then \
carry on from its next action. Do not start the step over." "$body"
  printf '%s' "$ptr"
}
# record_session: the step's session, folder and instructions, in the ledger, before Claude Code starts. A lost claim
# ends the run; a ledger busy past its timeout twice stops it, since the resume check would then refuse a good session.
record_session() { local rc tries=0
  while :; do
    "$ledger" session-set "$task" "$epoch" "$sid" "$top" "$ihash" "${step_base:-$(git rev-parse -q --verify HEAD)}" \
      >/dev/null 2>&1
    rc=$?
    [ "$rc" -ne 0 ] || return 0
    if [ "$rc" -eq 3 ]; then
      : > "$dir/lost"; finished=1; stop_renewer; keep_work "claim lost"
      status failed "the claim on the task was lost (another run took it) before session $sid could start" \
        ".claude/run.sh \"<step>\" (a fresh session, with the handover)"
      exit 1
    fi
    tries=$((tries + 1)); [ "$tries" -lt 2 ] || break
  done
  finish failed failed "the ledger could not record session $sid for this step (busy or unreadable, twice), so \
Claude Code was not started" "$(fresh_cmd) (a fresh session, with the handover)"
  exit 1
}
# switch_fresh: the session is not resumed (the argument says why): a new session for the step, with the handover.
switch_fresh() { local old="$sid"
  sid="$(new_sid)"; resuming=""
  printf '%s\n' "$sid" > "$dir/session-id"
  record_session
  if m="$(ho_meta)" && [ -z "$m" ]; then # none yet (a failed read writes nothing over one there may be)
    ho_add "$attempt" launcher "written by the launcher: the session ($old) left none" \
      "$(handover_fallback "the session ($old) left none" "ended without a handover")"
  fi
  "$ledger" event "$task" "$epoch" "$run" fresh "session $old not resumed: $1; fresh session $sid, with the handover" \
    >/dev/null 2>&1
  echo "run.sh: session $old is not resumed: $1; a fresh session $sid starts with the step's handover"
}
# retry_temporary: after an attempt that failed on a temporary error ($temporary), asks the ledger for the next retry
# of the step's series and waits for it, or ends the run failed when the series is used up (RUN_RETRY_DELAYS, at most
# RUN_RETRY_WINDOW_SECONDS from the first failure). The series starts over when the last retry got somewhere: a commit
# since it was scheduled, or an attempt that ran longer than the window. The ledger holds the count, so a restart
# carries on from it.
# wait_quiet <time> <tree>: wait_until, then the quiet check again, against the tree read before the wait's status: when the folder changed while the run waited (nothing of
# this run writes in it then), something else wrote in it, so the run ends here as stopped and the step moves to a fresh
# folder (move_away). A tree that cannot be read is not checked.
wait_quiet() { local before="${2:-}" after why
  wait_until "$1"
  [ -n "$before" ] && after="$("$ledger" tree 2>/dev/null)" && [ -n "$after" ] && [ "$after" != "$before" ] || return 0
  [ ! -e "$dir/lost" ] || return 0 # a lost claim ends the run as before
  why="files changed in this folder while the run waited"
  # the release keeps the tree from before the wait as the step's own, so the other change is never taken for it
  export RUN_LEFT_TREE="$before"
  finish stopped stopped "$why, so the step moves to a fresh folder" "$(resume_cmd)"
  unset RUN_LEFT_TREE
  # a release the ledger did not take leaves the claim this process's: no move, since the fresh run would keep it
  if [ "$released" != 0 ]; then echo "run.sh: not moved to a fresh folder: the ledger did not take this run's \
release; .claude/ledger.sh status shows the step" >&2; exit 1; fi
  move_away "$why"; }
span() { [ "$1" -ge 60 ] && echo "$(( $1 / 60 )) min" || echo "$1 s"; } # seconds, in minutes from a minute on
retry_temporary() { local rs started head r rc progress=0 c_count c_first c_next c_window c_head c_most kind at n most
  head="$(git rev-parse -q --verify HEAD)"
  if rs="$("$ledger" retry-state "$task" 2>/dev/null)" && [ -n "$rs" ]; then
    IFS='|' read -r c_count c_first c_next c_window c_head c_most <<< "$rs"
    [ "$head" = "$c_head" ] || progress=1
    started="$(cat "$dir/attempt-start-at" 2>/dev/null)"
    [[ $started =~ ^[0-9]+$ ]] && [ $(( $(date +%s) - started )) -ge "${c_window:-$retry_window}" ] && progress=1
  fi
  # progress starts the count over at most 3 times in one run, so a step that commits and then fails on a temporary
  # error every time still ends
  if [ "$progress" = 1 ]; then
    if [ "$fresh_counts" -ge 3 ]; then progress=0; else fresh_counts=$((fresh_counts + 1)); fi
  fi
  # shellcheck disable=SC2086 # the waits are whole numbers apart by spaces, checked at the start
  r="$("$ledger" retry-next "$task" "$epoch" "$run" "$retry_window" "$progress" "$head" "$temporary" $retry_delays \
    2> "$dir/retry.err")"; rc=$?
  r="$(grep -E '^(wait|exhausted) ' <<< "$r" | tail -n 1)"; [ -n "$r" ] || r="$(tail -n 1 "$dir/retry.err")"
  if [ "$rc" -eq 3 ]; then
    : > "$dir/lost"; finished=1; stop_renewer; keep_work "claim lost"
    status failed "the claim on the task was lost (another run took it) before the retry after $temporary" \
      ".claude/run.sh --resume $sid"
    exit 1
  fi
  read -r kind at n most <<< "$r"
  case "$rc:$kind" in
    0:wait)
      "$ledger" snapshot "$task" "$epoch" "$run" "before retry $n" >/dev/null 2>&1
      wt="$("$ledger" tree 2>/dev/null)" || wt=""
      write_status waiting "$temporary; retry $n of at most $most at $(human "$at") (the count is kept in the \
ledger, so a restart does not reset it)"
      echo "run.sh: retry $n of at most $most at $(human "$at"), after $temporary"
      wait_quiet "$at" "$wt" ;;
    0:exhausted)
      finish failed failed "$temporary, and the automatic retries are used up: $at made since the first failure at \
$(human "$n") (at most $most, within $(span "$retry_window"))" "$(resume_cmd)"
      exit 1 ;;
    *)
      finish failed failed "$temporary; the ledger could not count a retry (${r#ledger.sh: }), so none was made" \
        "$(resume_cmd)"
      exit 1 ;;
  esac; }

# The background loop: renews the lease while this launcher lives; records the last output and keeps a snapshot of
# work not yet committed; when the claim is lost, marks it and stops this run's Claude Code.
launcher=$$
# tree_of <pid>: the process and every process under it (from ps), so a stop also reaches the tools it started.
tree_of() { ps -A -o pid= -o ppid= 2>/dev/null | awk -v root="$1" '{ kid[$2] = kid[$2] " " $1 }
  END { todo = root; while (todo != "") { n = split(todo, p, " "); todo = ""
    for (i = 1; i <= n; i++) { printf "%s ", p[i]; todo = todo kid[p[i]] } } }'; }
renew_loop() {
  local s="" f m rc q a t
  trap '[ -z "$s" ] || kill "$s" 2>/dev/null; exit 0' TERM
  while kill -0 "$launcher" 2>/dev/null; do
    sleep "$renew_every" & s=$!; wait "$s"; s=""
    kill -0 "$launcher" 2>/dev/null || break
    "$ledger" renew "$task" "$epoch" "$lease" >/dev/null 2>&1; rc=$?
    if [ "$rc" -eq 3 ]; then
      : > "$dir/lost"; f="$(cat "$dir/child-pid" 2>/dev/null)"; [ -z "$f" ] || kill "$f" 2>/dev/null; break
    fi
    f="$(ls -t "$dir"/attempt-*.jsonl 2>/dev/null | head -n 1)"
    if [ -n "$f" ] && m="$(mtime "$f")"; then
      "$ledger" output "$task" "$epoch" "$m" >/dev/null 2>&1 && { human "$m" > "$dir/last-output"
        printf '%s\n' "$m" > "$dir/last-output-at"; }
    fi
    "$ledger" snapshot "$task" "$epoch" "$run" periodic >/dev/null 2>&1
    # the quiet flag: into the status file at every renewal, and into the ledger's log once each time the run goes quiet
    q=""; grep -q '^state=running$' "$dir/status.base" 2>/dev/null && q="$(quiet_since)"
    if [ -n "$q" ] && [ "$q" != "$(cat "$dir/quiet-logged" 2>/dev/null)" ]; then
      "$ledger" event "$task" "$epoch" "$run" quiet "$(quiet_flag)" >/dev/null 2>&1 && printf '%s\n' "$q" > "$dir/quiet-logged"
    fi
    # the time cap: a running call with no output for RUN_HANG_SECONDS is marked and stopped (TERM, then KILL after 10
    # s); the launcher, back from its wait, ends the run stopped
    if [ "$hang" -gt 0 ] && [ ! -e "$dir/hung" ] && grep -q '^state=running$' "$dir/status.base" 2>/dev/null &&
       a="$(cat "$dir/attempt-start-at" 2>/dev/null)" && q="$(last_sign)" && [ -n "$q" ] &&
       [ $(( $(date +%s) - q )) -ge "$hang" ] &&
       f="$(cat "$dir/child-pid" 2>/dev/null)" && [ -n "$f" ] && kill -0 "$f" 2>/dev/null; then
      # the mark names the attempt it was made for (its start), so a late mark never stops a later attempt
      printf '%s %s\n' "$q" "$a" > "$dir/hung"; t="$(tree_of "$f")"; kill $t 2>/dev/null; m=0
      while kill -0 "$f" 2>/dev/null && [ $m -lt 10 ]; do sleep 1; m=$((m + 1)); done
      kill -KILL $t 2>/dev/null
    fi
    compose_status loop
  done
}
renew_loop < /dev/null > /dev/null 2>&1 &
renewer=$!
printf '%s\n' "$renewer" > "$dir/renewer-pid"
export RUN_LEDGER_DB="$state/ledger.db" RUN_LEDGER_TASK="$task" RUN_LEDGER_EPOCH="$epoch"

ihash="$(instructions_hash)"
if [ -z "$resuming" ]; then # a new run of the step: a fresh session, with the handover an earlier run left
  if m="$(ho_meta)" && [ -z "$m" ] && [ -n "$("$ledger" base "$task" 2>/dev/null)" ]; then
    w="an earlier run of this step left none (its launcher ended without writing one)"
    ho_add 0 launcher "written by the launcher: $w" "$(handover_fallback "$w" "of the earlier run is not known")"
  fi
  record_session
fi

echo "run.sh: run $run, session $sid, on $branch, task $task (claim $epoch); output in $dir"
attempt=0
waits=0
restarted=""
fresh_counts=0 # times progress started the retry count over in this run (at most 3)
# The retry count survives a restart: when the step has an open series (an earlier run of it was killed, or stopped
# from outside, while it waited to retry after a temporary failure), this run waits until that retry's time, then
# goes on with the same count (a changed RUN_RETRY_DELAYS applies from the next retry on; set but empty, the series is
# closed and nothing waits). A series whose window had ended was closed by the claim.
if rs="$("$ledger" retry-state "$task" 2>/dev/null)" && [ -n "$rs" ] && [ -z "$retry_delays" ]; then
  "$ledger" retry-close "$task" "$epoch" "$run" "retries are off in this run (RUN_RETRY_DELAYS is empty), so the \
open series was closed without waiting" >/dev/null 2>&1
elif [ -n "$rs" ]; then
  IFS='|' read -r r_count r_first r_next r_window r_head r_most <<< "$rs"
  if [[ $r_next =~ ^[0-9]+$ ]] && [ "$r_next" -gt "$(date +%s)" ]; then
    wt="$("$ledger" tree 2>/dev/null)" || wt=""
    "$ledger" event "$task" "$epoch" "$run" retry-resumed "carried on after a restart: retry $r_count of at most \
${r_most:-?} at $(human "$r_next") (the series began at $(human "$r_first"); the count was not reset)" >/dev/null 2>&1
    write_status waiting "a temporary failure before a restart; retry $r_count of at most ${r_most:-?}, at \
$(human "$r_next") (the count is kept in the ledger, so the restart did not reset it)"
    wait_quiet "$r_next" "$wt"
  fi
fi
while :; do
  if [ -e "$dir/lost" ]; then # the renewal found the claim lost while the run waited (a retry, a restart or the limit)
    finished=1; stop_renewer; keep_work "claim lost"
    status failed "the claim on the task was lost (another run took it) while this run waited, so no further attempt \
was started" ".claude/run.sh --resume $sid"
    exit 1
  fi
  if [ -n "$resuming" ]; then # the resume check: the same session, folder and instructions, or a fresh session
    ihash="$(instructions_hash)"
    if ! why="$("$ledger" session-check "$task" "$sid" "$top" "$ihash" 2>&1)"; then
      why="the ledger could not read the step's session record (${why#ledger.sh: })"; fi
    [ -z "$why" ] || switch_fresh "$why"
  fi
  attempt=$((attempt + 1))
  out="$dir/attempt-$attempt.jsonl"
  err="$dir/attempt-$attempt.err"
  was_resume="$resuming"
  rm -f "$dir/hung" # a mark is for the attempt it was made for (the time cap)
  date +%s > "$dir/attempt-start-at" # the quiet flag counts from here until the attempt writes output
  status running "attempt $attempt"
  if [ -z "$resuming" ]; then
    if ! prompt="$(fresh_prompt)"; then
      finish failed failed "the ledger could not be read for the step's handover (busy or unreadable), so the fresh \
session $sid was not started" "$(fresh_cmd) (a fresh session, with the handover)"
      exit 1
    fi
    "$claude_bin" -p --session-id "$sid" "${flags[@]}" "$prompt" < /dev/null > "$out" 2> "$err" &
  else
    "$claude_bin" -p --resume "$sid" "${flags[@]}" "$resume_prompt" < /dev/null > "$out" 2> "$err" &
  fi
  child=$!
  printf '%s\n' "$child" > "$dir/child-pid"
  "$ledger" child "$task" "$epoch" "$child" >/dev/null 2>&1
  wait "$child"
  rc=$?
  child=""
  rm -f "$dir/child-pid"
  resuming=1
  note_output # into the ledger too, for a run that ends before the loop's first renewal
  if [ -e "$dir/lost" ]; then
    finished=1; stop_renewer; keep_work "claim lost"
    status failed "the claim on the task was lost (another run took it), so this run's Claude Code was stopped" \
      ".claude/run.sh --resume $sid"
    exit 1
  fi
  # the time cap stopped this attempt's call, however it exited, unless it ended with a good result first
  hq=""; ha=""; [ ! -e "$dir/hung" ] || read -r hq ha < "$dir/hung"
  if [ -n "$hq" ] && [ "$ha" = "$(cat "$dir/attempt-start-at" 2>/dev/null)" ] && ! { [ "$rc" -eq 0 ] &&
     jq -R -e -s '[split("\n")[] | fromjson? | select(type == "object" and .type == "result" and .is_error == false)]
       | length > 0' "$out" >/dev/null 2>&1; }; then
    q="$hq"; rm -f "$dir/hung"
    handover_refresh "$attempt" "stopped by the time cap (no output for $(dur "$hang"))"
    finish stopped stopped "Claude Code wrote no output for $(dur "$hang") (none since $(hhmm "$q")), so the launcher \
stopped it; the step waits, and is not retried by itself; its output is in $out" "$(resume_cmd)"
    exit 4
  fi
  rm -f "$dir/hung"

  result="$(jq -R -c 'fromjson? | select(type == "object" and .type == "result")' "$out" | tail -n 1)"
  limits="$(jq -R -r 'fromjson? | select(type == "object" and .type == "rate_limit_event")
    | .rate_limit_info // {} | select(.status == "rejected") | (.resetsAt // 0 | tostring)' "$out")"
  res="$result"
  [ -n "$res" ] || res='{}'
  is_error="$(jq -r 'if .is_error == false then "false" else "true" end' <<< "$res")"
  text="$(jq -r '[.subtype // "", .terminal_reason // "", ((.result // "") | tostring)] | join(" ")' <<< "$res")"
  text="$text $(head -c 2000 "$err")"
  limited=""
  [ -n "$limits" ] && limited=1
  [ "$(jq -r '.api_error_status // ""' <<< "$res")" = 429 ] && limited=1
  shopt -s nocasematch
  [[ $text =~ $limit_words ]] && limited=1
  shopt -u nocasematch
  gone=""
  [ -n "$was_resume" ] && [[ $text == *"No conversation found"* ]] && gone=1
  # A temporary failure (the retry count, 2026-11-29): no result at all, a server error, an overload or a dropped
  # connection, read from the error's own words and Claude Code's error output, never from a normal answer's text.
  temporary=""
  if [ -z "$limited" ] && [ -z "$gone" ]; then
    api_status="$(jq -r '.api_error_status // "" | tostring' <<< "$res")"
    err_text="$(head -c 2000 "$err")"
    [ "$is_error" = true ] && err_text="$(jq -r '[.subtype // "", .terminal_reason // "", ((.result // "") | tostring)]
      | join(" ")' <<< "$res") $err_text"
    if [ -z "$result" ] && [ "$rc" -ne 130 ] && [ "$rc" -ne 137 ] && [ "$rc" -ne 143 ]; then
      temporary="Claude Code ended (exit $rc) with no result" # a Claude Code stopped by a signal is not retried
    elif [ -z "$result" ]; then :
    elif [[ $api_status =~ ^(5[0-9][0-9]|408)$ ]]; then temporary="the API answered $api_status"
    else
      shopt -s nocasematch
      [[ $err_text =~ $temporary_words ]] && temporary="a temporary error (\"${BASH_REMATCH[0]}\")"
      shopt -u nocasematch
    fi
  fi

  if [ "$rc" -eq 0 ] && [ -n "$result" ] && [ "$is_error" = false ]; then
    handover_refresh "$attempt" "ended normally"
    # Nothing delivered (2026-11-29): a normal end that left no new commit on the branch since the step began (the
    # commit its first session started from, kept across a move) or, when the ledger has none, since this run began, is
    # not done; the step waits, and any work left uncommitted goes to a rescue branch.
    from=""; reads=0
    until from="$("$ledger" base "$task" 2>/dev/null)"; do
      from=""; reads=$((reads + 1)); [ "$reads" -lt 2 ] || break; sleep 1; done
    where="where the step began"
    if [ -z "$from" ]; then from="$start_head"; where="where this run began"; fi
    head_now="$(git rev-parse -q --verify HEAD 2>/dev/null)"; none_why=""
    if [ -z "$head_now" ]; then none_why="delivered nothing: the branch has no commit"
    elif [ "$head_now" = "$from" ]; then none_why="delivered nothing: no commit since ${from:0:12}, $where"
    elif [ -n "$from" ] && ! git merge-base --is-ancestor "$from" "$head_now" 2>/dev/null; then
      none_why="what it delivered cannot be told: its branch no longer holds ${from:0:12}, $where; look at git log"; fi
    if [ -n "$none_why" ]; then
      finish stopped stopped "the run ended normally after $attempt attempt(s) but $none_why; its reply is in $out" \
        "$(resume_cmd)"
      exit 3
    fi
    finish done done "the run ended normally after $attempt attempt(s) and $waits wait(s)"
    exit 0
  fi

  # The resumed session is gone (Claude Code found no conversation for it, as when the limit came before it was
  # saved): one fresh session, with the handover, and no more.
  if [ -n "$gone" ]; then
    handover_refresh "$attempt" "found no conversation to resume"
    if [ -z "$restarted" ]; then
      restarted=1
      switch_fresh "Claude Code found no conversation for it"
      continue
    fi
    finish failed failed "Claude Code found no conversation for session $sid, after one fresh retry in this run" \
      "$(fresh_cmd) (a fresh session, with the handover)"
    exit 1
  fi

  if [ -n "$temporary" ] && [ -n "$retry_delays" ]; then
    handover_refresh "$attempt" "failed on $temporary"
    retry_temporary # waits for the next retry, or ends the run when the count is used up
    continue
  fi
  if [ -z "$limited" ]; then
    handover_refresh "$attempt" "failed (exit $rc)"
    finish failed failed "exit $rc; $(head -c 300 <<< "$text" | tr '\n' ' ')" "$(resume_cmd)"
    exit 1
  fi
  handover_refresh "$attempt" "stopped at the usage limit"
  # the usage limit answered, so the server is reachable again: an open retry series ends here
  "$ledger" retry-close "$task" "$epoch" "$run" "the usage limit answered, so the temporary failure had passed" \
    >/dev/null 2>&1

  now="$(date +%s)"
  reset="$(sort -n <<< "$limits" | tail -n 1)"
  if [[ $reset =~ ^[0-9]+$ ]] && [ "$reset" -gt "$now" ]; then how="the reset the run reported"
  else reset=$((now + fallback)); how="no reset time ahead was reported, so a ${fallback}-second wait"
  fi
  if [ "$waits" -ge "$max_waits" ]; then
    finish stopped stopped "the usage limit stopped the run again after $waits wait(s); it resets at $(human "$reset")" \
      "$(resume_cmd)"
    exit 2
  fi
  if [ $((reset - now)) -gt $((max_wait_hours * 3600)) ]; then
    finish stopped stopped "the usage limit resets at $(human "$reset"), more than $max_wait_hours hours away" \
      "$(resume_cmd)"
    exit 2
  fi
  waits=$((waits + 1))
  target=$((reset + margin + RANDOM % (jitter + 1)))
  "$ledger" snapshot "$task" "$epoch" "$run" "before wait $waits" >/dev/null 2>&1
  wt="$("$ledger" tree 2>/dev/null)" || wt=""
  status waiting "usage limit; wait $waits of at most $max_waits, until $(human "$target") ($how)"
  wait_quiet "$target" "$wt"
done
