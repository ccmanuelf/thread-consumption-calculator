#!/usr/bin/env bash
# The task ledger for unattended runs (CLAUDE.md › Where the agent stops). One SQLite file per working copy,
# .git/unattended/ledger.db, holds each task (one plan step, named by its text): its state, which run holds it and
# until when (the lease), how many times it was claimed (the epoch, which fences a run that lost it), how many claims
# ended without finishing, and when the run last wrote output; and an append-only log of what happened to it. The run
# launcher (.claude/run.sh) claims, renews and releases; the ledger hook (.claude/hooks/ledger-hook.sh) blocks a stale
# run's tool calls and logs each commit; the owner reads it.
# Owner commands:
#   .claude/ledger.sh status              every task: its state and the truth about its run, its last output, its step;
#                                         a live run silent for a whole lease shows "QUIET: no output since HH:MM"
#                                         an open step not held by a live run says why it waits and the next command;
#                                         a step with an open retry series says how many retries it used
#   .claude/ledger.sh check               the sweep (also run by every claim), then every open step's one truthful
#                                         state: a live run, a reason to wait with the command that moves it on, or
#                                         no state (exit 1; the sweep should leave none); done steps are counted
#   .claude/ledger.sh report              the restart report: what happened since the last one was read (finished,
#                                         stopped, failed, lost, rescue branches, quiet spells, retries after a
#                                         temporary failure, leases run out while the Mac slept), then the open steps;
#                                         kept in .git/unattended/reports/
#   .claude/ledger.sh show "<step>"       one task and its whole log
#   .claude/ledger.sh reset "<step>"      a task back to ready with its failed claims at 0, after the cap stopped it or
#                                         to run a finished step again, and its retry count closed; refused while a
#                                         live run holds it
#   .claude/ledger.sh snapshots           the hidden snapshots of uncommitted work (refs/unattended/...) and the
#                                         rescue branches (rescue/<step>/<UTC time>, local; the scripts do not push them)
#   .claude/ledger.sh handover "<step>"   the step's latest handover: where it stands, for a fresh session
#   .claude/ledger.sh handover "<step>" --list   every handover kept for the step; with a number instead, that one
# The launcher's and the hook's commands (claim, child, renew, output, release, event, fence, commit-seen, snapshot,
# rescue, session-set, session-check, base, step, handover-add, handover-text, handover-meta, retry-state, retry-next,
# retry-close) are described where they are defined below. Every next command the ledger records for a step that has
# run names the run it follows (--after <run>), and the claim refuses it once that run is no longer the step's latest
# (the duplicate guard); the launcher's commands after a lost claim name none, since another run holds the step;
# a step's automatic retries after a temporary failure are counted here, so a restart does not reset the count. Each step also has a session record (its session, working folder and instructions hash, and the
# commit it started from), so the launcher resumes a session only while all three still match; and its handovers,
# one row per attempt (by Claude or by the launcher), never changed, of which the latest goes to a fresh session.
# Both live in the ledger, so neither is ever committed. Exit: 0 done; 1 refused or failed; 3 a live run holds it,
# or the claim was lost; 4 the step is done, stopped by the cap on failed claims, or the command's run is not the
# step's latest.
# A process is told apart from a later one with the same number by its start time (ps -o lstart).
# Needs sqlite3 (a Mac ships it) and git. Written for the bash a Mac ships (3.2).
set -uo pipefail

die() { echo "ledger.sh: $1" >&2; exit "${2:-1}"; }
command -v sqlite3 >/dev/null 2>&1 || die "sqlite3 is missing; install it, then start again"
gitdir="$(git rev-parse --absolute-git-dir 2>/dev/null)" || die "not inside a git repository"
db="${RUN_LEDGER_DB:-$gitdir/unattended/ledger.db}"
mkdir -p "$(dirname "$db")" || die "cannot create $(dirname "$db")"
now="$(date +%s)"

sql() { sqlite3 -batch -noheader -bail -cmd '.timeout 10000' "$db"; } # the SQL comes on standard input
# Text goes into SQL as hexadecimal, so no step, detail or path can end a string or add a statement. Rows come back
# with a last column 'end', since read drops empty fields at the end of a line.
t() { printf "CAST(X'%s' AS TEXT)" "$(printf '%s' "$1" | od -An -v -tx1 | tr -d ' \n')"; }
hx() { printf '%s' "$1" | od -An -v -tx1 | tr -d ' \n' | tr '[:lower:]' '[:upper:]'; } # as SQLite's hex()
unhx() { printf '%b' "$(printf '%s' "$1" | sed 's/../\\x&/g')"; }
num() { [[ ${1:-} =~ ^[0-9]+$ ]] || die "not a whole number: '${1:-}'"; }
started() { TZ=UTC LC_ALL=C ps -o lstart= -p "$1" 2>/dev/null | tr -s ' ' | sed 's/^ //; s/ $//'; }
alive() { # process number, recorded start time: true while that same process runs (a zombie has ended)
  [[ ${1:-} =~ ^[0-9]+$ ]] && [ -n "${2:-}" ] || return 1
  case "$(ps -o stat= -p "$1" 2>/dev/null)" in '' | Z* | *' Z'*) return 1 ;; esac
  [ "$(started "$1")" = "$2" ]
}
when() { [[ ${1:-} =~ ^[0-9]+$ ]] || { echo "never"; return; } # a Mac's date takes -r; GNU date takes -d
  if [ "$(uname)" = Darwin ]; then date -r "$1" '+%Y-%m-%d %H:%M:%S'; else date -d "@$1" '+%Y-%m-%d %H:%M:%S'; fi; }

sql <<'SQL' >/dev/null || die "cannot open the ledger $db"
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY,
  step TEXT NOT NULL UNIQUE,
  state TEXT NOT NULL DEFAULT 'ready' CHECK (state IN ('ready', 'claimed', 'done')),
  epoch INTEGER NOT NULL DEFAULT 0,
  failed_claims INTEGER NOT NULL DEFAULT 0,
  run TEXT, session TEXT,
  owner_pid INTEGER, owner_start TEXT,
  child_pid INTEGER, child_start TEXT,
  lease_until INTEGER, last_output_at INTEGER, last_commit TEXT,
  updated_at INTEGER NOT NULL DEFAULT 0, lease_seconds INTEGER);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, at INTEGER NOT NULL, task INTEGER, epoch INTEGER, run TEXT, kind TEXT NOT NULL,
  detail TEXT);
CREATE TABLE IF NOT EXISTS sessions (
  task INTEGER PRIMARY KEY, session TEXT NOT NULL, folder TEXT NOT NULL, instructions TEXT NOT NULL,
  base_commit TEXT, updated_at INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS handovers (
  id INTEGER PRIMARY KEY, task INTEGER NOT NULL, epoch INTEGER NOT NULL, run TEXT, attempt INTEGER,
  source TEXT NOT NULL CHECK (source IN ('claude', 'launcher')), body TEXT NOT NULL, head TEXT, detail TEXT,
  at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS handovers_by_task ON handovers (task, id);
CREATE TRIGGER IF NOT EXISTS handovers_never_changed BEFORE UPDATE ON handovers
  BEGIN SELECT RAISE(ABORT, 'a handover is never changed'); END;
CREATE TRIGGER IF NOT EXISTS events_append_only_update BEFORE UPDATE ON events
  BEGIN SELECT RAISE(ABORT, 'the ledger log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_append_only_delete BEFORE DELETE ON events
  BEGIN SELECT RAISE(ABORT, 'the ledger log is append-only'); END;
SQL
# A ledger made before the quiet flag (2026-11-29) has no lease_seconds column, one made before the truthful state
# (2026-11-29) has no wait_reason, next_command or max_claims, and one made before the retry count (2026-11-29) has no
# retry_ columns: add them. Two scripts may both find one missing, so the
# second ALTER's error is ignored and the column is then checked.
addcol() { # column, type
  [ "$(sql <<< "SELECT COUNT(*) FROM pragma_table_info('tasks') WHERE name = '$1';")" = 1 ] && return 0
  sql <<< "ALTER TABLE tasks ADD COLUMN $1 $2;" >/dev/null 2>&1
  [ "$(sql <<< "SELECT COUNT(*) FROM pragma_table_info('tasks') WHERE name = '$1';")" = 1 ] ||
    die "cannot add the $1 column to the ledger $db"; }
addcol lease_seconds INTEGER; addcol wait_reason TEXT; addcol next_command TEXT; addcol max_claims INTEGER
# The retry count (2026-11-29): a step's open series of automatic retries after temporary failures: how many were
# scheduled, when the first failure came, when the next retry may start, the series' window and most retries, and the
# commit when the last one was scheduled. Kept per step, so a restart of the launcher does not reset it.
addcol retry_count INTEGER; addcol retry_first_at INTEGER; addcol retry_next_at INTEGER; addcol retry_window INTEGER
addcol retry_max INTEGER; addcol retry_head TEXT
# The quiet folder (2026-11-29): the tree a step's last run left in the working copy (its files not committed included),
# so the next run of the step can tell its own leftovers from another writer's changes.
addcol left_tree TEXT
# marks: where the owner last read the restart report (the last event it listed), kept by the report command.
sql <<< "CREATE TABLE IF NOT EXISTS marks (name TEXT PRIMARY KEY, value INTEGER NOT NULL, at INTEGER NOT NULL);" \
  >/dev/null || die "cannot open the ledger $db"

log() { # task, epoch, run, kind, detail
  sql <<< "INSERT INTO events (at, task, epoch, run, kind, detail) VALUES ($now, ${1:-NULL}, ${2:-NULL}, $(t "${3:-}"), \
$(t "$4"), $(t "${5:-}"));" >/dev/null
}
# The truthful state (2026-11-29): every open step has a live run, a recorded reason to wait with the command that moves
# it on, or an end state (done). These are the commands a reason names; "<step>" stands for the step's text, which the
# owner's views print beside it.
# Each names the run it follows (--after <run>, the duplicate guard, 2026-11-29): the claim refuses it once another
# run of the step has started, so the same command given twice runs once. With no run yet, it names none.
fresh_next() { echo ".claude/run.sh ${1:+--after $1 }\"<step>\""; } # run
resume_next() { echo ".claude/run.sh --resume $1${2:+ --after $2}"; } # session, run
cap_next() { echo ".claude/ledger.sh show \"<step>\", then .claude/ledger.sh reset \"<step>\" and $(fresh_next "${1:-}")"; }
cap_reason() { echo "stopped by the cap: $1 claim(s) ended without finishing (at most $2, RUN_MAX_CLAIMS)"; }
task_for_step() { # prints the task's id, adding the task if it is new
  sql <<< "INSERT OR IGNORE INTO tasks (step, updated_at) VALUES ($(t "$1"), $now);
SELECT id FROM tasks WHERE step = $(t "$1");"
}

# claim <run> <launcher pid> <lease seconds> <max failed claims> <session> (--step "<step>" | --session-step)
#   [--after <run>]
# Takes the task for a run and prints "<task id> <epoch>". --session-step finds the task an earlier run of that
# session held (a resumed run); a session no task holds is refused. First the sweep (repair, below) puts back every
# task whose launcher and Claude Code have both ended; then a task still held in this working copy, by a live launcher
# or by a Claude Code that still runs after its launcher ended, refuses the claim (exit 3), since a second run would
# work on the same files. Then the step: done, or at the cap on failed claims, refuses (exit 4). With --after (the
# duplicate guard, 2026-11-29), a claim whose run is no longer the step's latest is refused too (exit 4): the
# command was given before, or another run of the step came since. The claim itself only changes the row if the epoch
# and the latest run read are still the ones stored, so of two claims at once only one wins. A retry series whose
# window ended is closed by the claim, so a run long after a restart starts with a full retry count.
cmd_claim() {
  local run="$1" pid="$2" lease="$3" max="$4" session="$5" how="$6" step="" after="" pstart id rows row stale="" close=""
  shift 6
  if [ "$how" = --step ]; then step="${1:-}"; [ $# -eq 0 ] || shift; fi
  case "$how" in --step | --session-step) ;; *) die "claim takes --step \"<step>\" or --session-step" ;; esac
  if [ $# -gt 0 ]; then
    [ "$1" = --after ] && [ $# -eq 2 ] && [ -n "$2" ] || die "claim takes at most --after <run> after the step"
    after="$2"
  fi
  num "$pid"; num "$lease"; num "$max"
  pstart="$(started "$pid")"; [ -n "$pstart" ] || die "process $pid is not running"
  repair "$run" >/dev/null
  rows="$(sql <<< "SELECT id, epoch, IFNULL(owner_pid, ''), IFNULL(owner_start, ''), IFNULL(child_pid, ''),
IFNULL(child_start, ''), 'end' FROM tasks WHERE state = 'claimed';")"
  while IFS='|' read -r -a row; do
    [ "${#row[@]}" -ge 7 ] || continue
    if alive "${row[2]}" "${row[3]}"; then
      die "task ${row[0]} is held by a live run (launcher process ${row[2]}); one run per working copy, so wait for it" 3
    fi
    if alive "${row[4]}" "${row[5]}"; then
      log "${row[0]}" "${row[1]}" "$run" refused "an earlier run's Claude Code (process ${row[4]}) still runs; its \
launcher ended without releasing the task"
      die "an earlier run's Claude Code is still running (process ${row[4]}, started ${row[5]}) though its launcher \
ended, so a new run would work on the same files. Wait for it to end, or stop it (kill ${row[4]}), then start again" 3
    fi
  done <<< "$rows"

  if [ "$how" = --session-step ]; then
    id="$(sql <<< "SELECT id FROM tasks WHERE session = $(t "$session") ORDER BY updated_at DESC LIMIT 1;")"
    [ -n "$id" ] || die "no step in this working copy's ledger ran in session $session, so it cannot be resumed here; \
each run's status file names its latest session, and .claude/run.sh \"<step>\" starts a step afresh"
  else
    [ -n "$step" ] || die "claim needs the step"
    if [ -n "$after" ]; then # a command that follows a run names a step the ledger has; a step it lacks is not added
      id="$(sql <<< "SELECT id FROM tasks WHERE step = $(t "$step");")" || die "the ledger could not be read just now"
      [ -n "$id" ] || die "this command follows run $after, but no step by that text is in this working copy's ledger \
(check the step's text; .claude/ledger.sh status lists the open steps)" 4
    else id="$(task_for_step "$step")"; fi
  fi
  [ -n "$id" ] || die "cannot add the task to the ledger"
  IFS='|' read -r -a row <<< "$(sql <<< "SELECT state, epoch, failed_claims, updated_at, IFNULL(hex(run), ''),
IFNULL(retry_first_at, ''), IFNULL(retry_window, ''), 'end' FROM tasks WHERE id = $id;")"
  if [ -n "$after" ] && [ "${row[4]}" != "$(hx "$after")" ]; then
    stale="the step's latest run is $( [ -n "${row[4]}" ] && unhx "${row[4]}" || echo "none yet"), and the step is ${row[0]}"
    log "$id" "${row[1]}" "$run" refused "a command that follows run $after: $stale"
    die "this command follows run $after, which is no longer the step's latest ($stale): it was given before, or \
another run of the step came since. .claude/ledger.sh status shows the step's next command" 4
  fi
  case "${row[0]}" in
    done) log "$id" "${row[1]}" "$run" refused "the step is already done"
      die "this step is already done (since $(when "${row[3]}")); to run it again: .claude/ledger.sh reset \"<step>\"" 4 ;;
    claimed) die "task $id is held by another run that is starting; wait for it" 3 ;;
  esac
  if [ "${row[2]}" -ge "$max" ]; then
    sql <<< "UPDATE tasks SET max_claims = $max, wait_reason = $(t "$(cap_reason "${row[2]}" "$max")"),
next_command = $(t "$(cap_next "$(unhx "${row[4]}")")") WHERE id = $id AND state = 'ready';" >/dev/null
    log "$id" "${row[1]}" "$run" refused "stopped by the cap: ${row[2]} claims ended without finishing (at most $max)"
    die "this step stopped after ${row[2]} claims that did not finish (at most $max, RUN_MAX_CLAIMS); read \
.claude/ledger.sh show \"<step>\", then .claude/ledger.sh reset \"<step>\" to try again" 4
  fi
  if [[ ${row[5]} =~ ^[0-9]+$ ]] && [[ ${row[6]} =~ ^[0-9]+$ ]] && [ "$now" -ge $((row[5] + row[6])) ]; then
    close=", retry_count = NULL, retry_first_at = NULL, retry_next_at = NULL, retry_window = NULL, retry_max = NULL,
retry_head = NULL"; fi
  if [ "$(sql <<< "UPDATE tasks SET state = 'claimed', epoch = epoch + 1, run = $(t "$run"), session = $(t "$session"),
owner_pid = $pid, owner_start = $(t "$pstart"), child_pid = NULL, child_start = NULL, lease_until = $now + $lease,
lease_seconds = $lease, max_claims = $max, wait_reason = NULL, next_command = NULL, last_output_at = NULL,
updated_at = $now$close WHERE id = $id AND epoch = ${row[1]} AND state = 'ready' AND IFNULL(hex(run), '') = '${row[4]}';
SELECT changes();")" != 1 ]; then
    die "another run claimed this task at the same moment; wait for it" 3
  fi
  log "$id" "$((row[1] + 1))" "$run" claimed "launcher $pid, session $session, lease ${lease}s"
  [ -z "$close" ] || log "$id" "$((row[1] + 1))" "$run" retry-closed "the retry series that began at $(when "${row[5]}") \
was closed: its window ended at $(when $((row[5] + row[6]))), so this run starts with a full retry count"
  echo "$id $((row[1] + 1))"
}

held() { # task, epoch, then a SET clause: applies it while the claim is still this one; true if it did. A ledger
  # that cannot be read or written (busy past the timeout) exits 1, so it is not taken for a lost claim (exit 3).
  local out
  out="$(sql <<< "UPDATE tasks SET $3 WHERE id = $1 AND epoch = $2 AND state = 'claimed'; SELECT changes();")" ||
    die "the ledger could not be read or written just now; the claim on task $1 is unchanged"
  [ "$out" = 1 ]
}

# child <task> <epoch> <pid>: records the run's Claude Code process and its start time.
cmd_child() { num "$1"; num "$2"; num "$3"
  held "$1" "$2" "child_pid = $3, child_start = $(t "$(started "$3")"), updated_at = $now" ||
    die "the claim on task $1 is lost" 3; }

# renew <task> <epoch> <lease seconds>: moves the lease on. A lease that ran out (the machine slept) is renewed as
# long as no other run claimed the task meanwhile, and the log says so; a claim that is lost exits 3.
cmd_renew() { local until
  num "$1"; num "$2"; num "$3"
  until="$(sql <<< "SELECT IFNULL(lease_until, 0) FROM tasks WHERE id = $1 AND epoch = $2 AND state = 'claimed';")"
  if ! held "$1" "$2" "lease_until = $now + $3, updated_at = $now"; then
    log "$1" "$2" "" lost "the renewal found another claim, or none: this run no longer holds the task"
    die "the claim on task $1 is lost" 3
  fi
  if [ -n "$until" ] && [ "$until" -lt "$now" ]; then
    log "$1" "$2" "" renewed-late "the lease had run out at $(when "$until") (the machine likely slept); no other run \
had claimed the task, so it was renewed"
  fi; }

# output <task> <epoch> <unix time>: the time the run last wrote output.
cmd_output() { num "$1"; num "$2"; num "$3"
  held "$1" "$2" "last_output_at = $3" || die "the claim on task $1 is lost" 3; }

# release <task> <epoch> <run> done|stopped|failed|interrupted "<detail>" ["<next command>"]: ends the claim. done
# finishes the task and sets its failed claims to 0; stopped (the usage limit, a run that delivered nothing, the time
# cap) returns it to ready as it was; failed and interrupted return it to ready and count a failed claim. A task back at
# ready keeps why it waits (the outcome and the detail, or the cap when this failed claim reaches it) and the command
# that moves it on: the one given, else a resume of its session (the truthful state, 2026-11-29), each naming this run
# (--after). done, stopped and failed close the step's retry series; interrupted keeps it, so the next run carries on
# with the same count (the retry count).
cmd_release() { local set why next close left
  num "$1"; num "$2"
  why="$4: ${5:-}"; why="${why%: }"
  next="$(t "${6:-}")"; [ -n "${6:-}" ] || next="CASE WHEN session IS NULL THEN $(t "$(fresh_next "${3:-}")") ELSE \
$(t ".claude/run.sh --resume ") || session || $(t "${3:+ --after $3}") END"
  close=", retry_count = NULL, retry_first_at = NULL, retry_next_at = NULL, retry_window = NULL, retry_max = NULL,
retry_head = NULL"; [ "$4" != interrupted ] || close=""
  case "$4" in
    done) set="state = 'done', failed_claims = 0, wait_reason = NULL, next_command = NULL" ;;
    stopped) set="state = 'ready', wait_reason = $(t "$why"), next_command = $next" ;;
    failed | interrupted) set="state = 'ready', failed_claims = failed_claims + 1,
wait_reason = CASE WHEN max_claims IS NOT NULL AND failed_claims + 1 >= max_claims THEN $(t "stopped by the cap: ") ||
(failed_claims + 1) || $(t " claim(s) ended without finishing (at most ") || max_claims || $(t ", RUN_MAX_CLAIMS); the \
last: $why") ELSE $(t "$why") END,
next_command = CASE WHEN max_claims IS NOT NULL AND failed_claims + 1 >= max_claims THEN $(t "$(cap_next "${3:-}")") ELSE $next END" ;;
    *) die "release takes done, stopped, failed or interrupted" ;;
  esac
  # the tree this run leaves (the quiet folder); a run that stops because something else wrote here meanwhile names
  # the tree it had before (RUN_LEFT_TREE), so the other change is never taken for the step's own
  left="${RUN_LEFT_TREE:-}"; [ -n "$left" ] || { left="$( (worktree_tree) 2>/dev/null)"; left="${left%% *}"; }
  held "$1" "$2" "$set, owner_pid = NULL, owner_start = NULL, child_pid = NULL, child_start = NULL,
lease_until = NULL, updated_at = $now$close, left_tree = $( [ -n "$left" ] && t "$left" || echo NULL)" ||
    die "the claim on task $1 is lost" 3
  log "$1" "$2" "$3" "$4" "${5:-}"; }

# fence <task> <epoch>: exit 0 while this run may act; exit 3 when another run claimed the task, it is no longer
# claimed, or the launcher that holds it has ended (a Claude Code left running by a killed launcher), at once and
# whatever the lease. A launcher that lives (asleep with the Mac included) keeps its run acting.
cmd_fence() { local row
  num "$1"; num "$2"
  IFS='|' read -r -a row <<< "$(sql <<< "SELECT state, epoch, IFNULL(owner_pid, ''), IFNULL(owner_start, ''), 'end'
FROM tasks WHERE id = $1;")"
  [ "${row[0]:-}" = claimed ] && [ "${row[1]:-}" = "$2" ] || die "this run no longer holds its task" 3
  alive "${row[2]}" "${row[3]}" || die "this run's launcher (process ${row[2]:-unknown}) has ended" 3; }

# commit-seen <task> <epoch>: logs HEAD once, when it differs from the last commit logged.
cmd_commit_seen() { local head subject
  num "$1"; num "$2"
  head="$(git rev-parse -q --verify HEAD 2>/dev/null)" || return 0
  subject="$(git log -1 --format=%s HEAD 2>/dev/null)"
  if ! held "$1" "$2" "last_commit = $(t "$head"), last_output_at = $now, updated_at = $now"; then
    die "the claim on task $1 is lost" 3; fi
  if [ "$(sql <<< "SELECT COUNT(*) FROM events WHERE task = $1 AND kind = 'commit' AND detail LIKE $(t "$head%");")" = 0 ]
  then log "$1" "$2" "" commit "$head $subject"; fi; }

# worktree_tree prints the working tree's tree as a snapshot keeps it (untracked files in, ignored files out) and how
# many files differ from HEAD, made through a temporary index: the branch, the index and the files are not touched.
worktree_tree() { local top tmp tree files
  top="$(git rev-parse --show-toplevel)" || die "no working tree"
  tmp="$gitdir/unattended/snapshot-index.$$"
  rm -f "$tmp"
  if git rev-parse -q --verify HEAD >/dev/null; then GIT_INDEX_FILE="$tmp" git read-tree HEAD || die "read-tree failed"
  fi
  ( cd "$top" && GIT_INDEX_FILE="$tmp" git add -A -- . >/dev/null 2>&1 ) || { rm -f "$tmp"; die "cannot read the tree"; }
  tree="$(GIT_INDEX_FILE="$tmp" git write-tree)" || { rm -f "$tmp"; die "write-tree failed"; }
  files="$(GIT_INDEX_FILE="$tmp" git diff --cached --name-only HEAD 2>/dev/null | wc -l | tr -d ' ')"
  rm -f "$tmp"
  echo "$tree $files"; }
head_tree() { git rev-parse -q --verify 'HEAD^{tree}' 2>/dev/null || true; }
last_snapshot() { git for-each-ref --sort=-refname --count=1 --format='%(refname)' "refs/unattended/$1/"; }

# snapshot <task> <epoch> <run> "<label>": keeps the working tree, untracked files included and ignored files left
# out, as a commit under refs/unattended/<run>/<n> (worktree_tree), and neither this script nor run.sh pushes the ref
# (a push names a branch). None is kept if the tree matches HEAD or the last snapshot of the run. Prints the ref when
# it keeps one.
cmd_snapshot() { local tree files last n ref commit
  num "$1"; num "$2"
  read -r tree files <<< "$(worktree_tree)"; [ -n "$tree" ] || exit 1
  [ "$tree" != "$(head_tree)" ] || return 0
  last="$(last_snapshot "$3")"
  [ -z "$last" ] || [ "$(git rev-parse "$last^{tree}")" != "$tree" ] || return 0
  n="$(git for-each-ref --format=x "refs/unattended/$3/" | wc -l | tr -d ' ')"
  ref="refs/unattended/$3/$(printf '%04d' $((n + 1)))"
  commit="$(GIT_AUTHOR_NAME='run.sh snapshot' GIT_AUTHOR_EMAIL='snapshot@localhost' \
    GIT_COMMITTER_NAME='run.sh snapshot' GIT_COMMITTER_EMAIL='snapshot@localhost' \
    git commit-tree "$tree" $(git rev-parse -q --verify HEAD >/dev/null && echo "-p HEAD") \
    -m "unattended snapshot: run $3, $4")" || die "commit-tree failed"
  git update-ref "$ref" "$commit" "" || die "cannot write $ref (it exists already)"
  log "$1" "$2" "$3" snapshot "$ref ${commit:0:12}: $files file(s) not committed, $4"
  echo "$ref"; }

# The rescue branch (2026-11-29): work a run leaves not committed goes on a
# plain local branch, rescue/<step>/<UTC time>, at the run's hidden snapshot of it, so the owner sees it in git branch
# and cleaning the working tree does not lose it. Neither script pushes it, and the unattended rules
# refuse a push that names rescue/. The step part is the step's text in lower case, letters and digits only, at most
# 40 of them with hyphens between words (task-<id> when nothing is left).
slug() { local s
  s="$(printf '%s' "$1" | LC_ALL=C tr '[:upper:]' '[:lower:]' | LC_ALL=C tr -c 'a-z0-9' '-' | tr -s '-' |
    sed 's/^-//' | cut -c 1-40 | sed 's/-$//')"
  printf '%s' "${s:-task-$2}"; }
# rescue_branch <task> <epoch> <run> <commit> "<detail>": makes the branch at the commit, unless a rescue branch
# already points at it, logs it and prints its name.
rescue_branch() { local have step name at k=1
  have="$(git for-each-ref --points-at "$4" --format='%(refname:short)' refs/heads/rescue/ | head -n 1)"
  [ -z "$have" ] || { echo "$have"; return 0; }
  step="$(sql <<< "SELECT step FROM tasks WHERE id = $1;")"
  at="$(date -u +%Y%m%dT%H%M%SZ)"
  name="rescue/$(slug "$step" "$1")/$at"
  git check-ref-format "refs/heads/$name" || name="rescue/task-$1/$at"
  until git update-ref "refs/heads/$name" "$4" "" 2>/dev/null; do # create only: never moves a branch that exists
    k=$((k + 1)); [ "$k" -le 9 ] || die "cannot make a rescue branch for $4"
    name="rescue/$(slug "$step" "$1")/$at-$k"
  done
  log "$1" "$2" "$3" rescue "$name at ${4:0:12}: $5; a local branch, which the scripts do not push"
  echo "$name"; }
# rescue <task> <epoch> <run> "<label>": when the working tree holds work not committed, keeps it on a rescue branch at
# the run's snapshot of that tree (taken here when the run has none of it yet). Prints the branch, or nothing for a
# tree that matches HEAD.
cmd_rescue() { local tree files last
  num "$1"; num "$2"
  read -r tree files <<< "$(worktree_tree)"; [ -n "$tree" ] || exit 1
  [ "$tree" != "$(head_tree)" ] || return 0
  cmd_snapshot "$1" "$2" "$3" "$4" >/dev/null
  last="$(last_snapshot "$3")"
  [ -n "$last" ] && [ "$(git rev-parse "$last^{tree}")" = "$tree" ] || die "no snapshot of the work not committed"
  rescue_branch "$1" "$2" "$3" "$(git rev-parse "$last^{commit}")" "$files file(s) not committed when the run ended, $4"; }
# rescue_abandoned <task> <epoch> <run>: a run whose launcher and Claude Code ended without releasing its task (killed
# or crashed): its last hidden snapshot, if it has one that differs from HEAD, goes on a rescue branch. That snapshot is
# the loop's last, so it may be up to one renewal older than the end of the run.
rescue_abandoned() { local last
  last="$(last_snapshot "$3")"; [ -n "$last" ] || return 0
  [ "$(git rev-parse "$last^{tree}")" != "$(head_tree)" ] || return 0
  rescue_branch "$1" "$2" "$3" "$(git rev-parse "$last^{commit}")" "the last snapshot ($last) of run $3, which ended \
without releasing its task (killed or crashed); it may be older than the run's last work"; }

# session-set <task> <epoch> <session> <folder> <instructions hash> <commit>: records the session a run starts or
# resumes for its task, the working folder and the hash of its instructions (the resume check compares them), while
# the claim is this run's. The commit is where the step started: kept from the first record, so a handover counts the
# step's commits from its start.
cmd_session_set() { local base="NULL" out
  num "$1"; num "$2"
  [[ $3 =~ ^[0-9a-f-]+$ ]] || die "not a session id: '$3'"
  [ -z "${6:-}" ] || base="$(t "$6")"
  # one transaction, so the record is written only while the claim is this one
  out="$(sql <<< "BEGIN IMMEDIATE;
UPDATE tasks SET session = $(t "$3"), updated_at = $now WHERE id = $1 AND epoch = $2 AND state = 'claimed';
SELECT changes();
INSERT INTO sessions (task, session, folder, instructions, base_commit, updated_at) SELECT $1, $(t "$3"), $(t "$4"),
$(t "$5"), $base, $now WHERE EXISTS (SELECT 1 FROM tasks WHERE id = $1 AND epoch = $2 AND state = 'claimed')
ON CONFLICT(task) DO UPDATE SET session = excluded.session, folder = excluded.folder,
instructions = excluded.instructions, base_commit = IFNULL(sessions.base_commit, excluded.base_commit),
updated_at = excluded.updated_at;
COMMIT;")" || die "the ledger could not be read or written just now; the session record of task $1 is unchanged"
  [ "$out" = 1 ] || die "the claim on task $1 is lost" 3; }

# session-check <task> <session> <folder> <instructions hash>: the resume check. Prints nothing when the task's
# record names this session, this folder and this hash, so the session may be resumed; otherwise prints why not.
cmd_session_check() { local row
  num "$1"
  IFS='|' read -r -a row <<< "$(sql <<< "SELECT hex(session), hex(folder), hex(instructions), 'end' FROM sessions
WHERE task = $1;")"
  if [ "${#row[@]}" -lt 4 ]; then echo "this step has no session record (its session started before the resume check)"
  elif [ "${row[0]}" != "$(hx "$2")" ]; then echo "the step's latest session is $(unhx "${row[0]}"), not $2"
  elif [ "${row[1]}" != "$(hx "$3")" ]; then echo "the working folder changed (the session ran in $(unhx "${row[1]}"), \
this run is in $3)"
  elif [ "${row[2]}" != "$(hx "$4")" ]; then echo "the run's instructions changed since the session started (the run \
note, its flags, .claude/unattended.json or .claude/settings.json)"
  fi; }

# base <task>: the commit the step started from, or nothing. step <task>: the step's text.
cmd_base() { num "$1"; sql <<< "SELECT IFNULL(base_commit, '') FROM sessions WHERE task = $1;"; }
cmd_step() { num "$1"; sql <<< "SELECT step FROM tasks WHERE id = $1;"; }

# handover-add <task> <epoch> <run> <attempt> <claude|launcher> <commit> "<detail>" "<body>": keeps a handover and logs
# the detail, in one transaction and only while the claim is this run's (exit 3 when it is lost).
cmd_handover_add() { local out
  num "$1"; num "$2"; num "$4"
  case "$5" in claude | launcher) ;; *) die "not a handover source: '$5'" ;; esac
  [ -n "$8" ] || die "an empty handover"
  out="$(sql <<< "BEGIN IMMEDIATE;
INSERT INTO handovers (task, epoch, run, attempt, source, body, head, detail, at) SELECT $1, $2, $(t "$3"), $4,
'$5', $(t "$8"), $(t "$6"), $(t "$7"), $now WHERE EXISTS (SELECT 1 FROM tasks WHERE id = $1 AND epoch = $2 AND
state = 'claimed');
SELECT changes();
INSERT INTO events (at, task, epoch, run, kind, detail) SELECT $now, $1, $2, $(t "$3"), 'handover', $(t "$7")
WHERE EXISTS (SELECT 1 FROM tasks WHERE id = $1 AND epoch = $2 AND state = 'claimed');
COMMIT;")" || die "the ledger could not be read or written just now; the handover was not kept"
  [ "$out" = 1 ] || die "the claim on task $1 is lost" 3; }
# handover-text <task> [claude]: the latest handover's text (only Claude's with claude), or nothing.
cmd_handover_text() { local h; num "$1" # read back as hexadecimal, so the text comes back byte for byte
  h="$(sql <<< "SELECT hex(body) FROM handovers WHERE task = $1 ${2:+AND source = 'claude'} ORDER BY id DESC
LIMIT 1;")" || die "the ledger could not be read just now"
  [ -z "$h" ] || { unhx "$h"; echo; }; }
# handover-meta <task> [claude]: the latest handover's source, commit, time and size, or nothing.
cmd_handover_meta() { num "$1"
  sql <<< "SELECT source || '|' || IFNULL(head, '') || '|' || at || '|' || length(CAST(body AS BLOB)) FROM handovers
WHERE task = $1 ${2:+AND source = 'claude'} ORDER BY id DESC LIMIT 1;"; }

# event <task> <epoch> <run> <kind> "<detail>": adds a line to the log.
cmd_event() { num "$1"; num "$2"; log "$1" "$2" "$3" "$4" "${5:-}"; }

# The retry count (2026-11-29). When an attempt fails on a temporary error (the server overloaded or failing, the
# connection dropped, Claude Code ending with no result), the launcher retries it by itself after a wait that grows
# (RUN_RETRY_DELAYS, 30 s, 1, 2, 4 and 8 minutes by default), at most as many times as there are waits and never past
# a window from the first failure (RUN_RETRY_WINDOW_SECONDS, 30 minutes). The count is the step's, in this ledger, so
# a launcher killed or a Mac restarted mid-series carries on from it: the next run waits for the retry's time and the
# count goes on. A series closes when the step ends done, stopped or failed (an interrupted run keeps it), when the
# usage limit answers (the server is reachable again), when a retry got somewhere (a commit, or an attempt that ran
# longer than the window), at the owner's reset, and at the next claim once its window has ended.
# retry-state <task>: the open series as "count|first failure|next retry|window|commit|most", or nothing.
cmd_retry_state() { num "$1"
  sql <<< "SELECT retry_count || '|' || retry_first_at || '|' || IFNULL(retry_next_at, '') || '|' || retry_window ||
'|' || IFNULL(retry_head, '') || '|' || IFNULL(retry_max, '') FROM tasks WHERE id = $1 AND retry_first_at IS NOT NULL
AND retry_count IS NOT NULL AND retry_window IS NOT NULL;" || die "the ledger could not be read just now"; }
# retry-next <task> <epoch> <run> <window seconds> <progress 0|1> <commit> "<why>" <wait>...: after a temporary failure,
# schedules the next retry of the step's series, while the claim is this run's (exit 3 when it is lost). The series
# starts over when there is none or when progress is 1 (the last retry got somewhere). Prints "wait <unix time> <n>
# <most>" for retry n, or "exhausted <retries made> <first failure> <most>" when the waits are used up or the next one
# would end past the window; the series is then left for the release to close.
cmd_retry_next() { local task="$1" epoch="$2" run="$3" window="$4" progress="$5" head="$6" why="$7" row count first n
  local most at d waits out
  num "$task"; num "$epoch"; num "$window"; [ "$window" -gt 0 ] || die "the retry window must be above 0"
  case "$progress" in 0 | 1) ;; *) die "progress is 0 or 1" ;; esac
  shift 7; [ $# -gt 0 ] || die "retry-next needs at least one wait"
  for d in "$@"; do num "$d"; [ "$d" -gt 0 ] || die "a retry wait must be above 0"; done
  most=$#; waits=("$@")
  out="$(sql <<< "SELECT IFNULL(retry_count, ''), IFNULL(retry_first_at, ''),
IFNULL(retry_window, ''), 'end' FROM tasks WHERE id = $task AND epoch = $epoch AND state = 'claimed';")" ||
    die "the ledger could not be read just now; no retry was scheduled"
  IFS='|' read -r -a row <<< "$out"
  [ "${#row[@]}" -ge 4 ] || { log "$task" "$epoch" "$run" lost "the retry count found another claim, or none: this \
run no longer holds the task"; die "the claim on task $task is lost" 3; }
  count="${row[0]}"; first="${row[1]}"
  if [ -z "$first" ] || [ -z "$count" ] || [ "$progress" = 1 ]; then
    [ -z "$first" ] || log "$task" "$epoch" "$run" retry-closed "the retry series that began at $(when "$first") was \
closed: its last retry got somewhere (a commit, or an attempt longer than the window)"
    count=0; first="$now"
  else [[ ${row[2]} =~ ^[0-9]+$ ]] && window="${row[2]}"; fi # a series keeps the window it began with
  n=$((count + 1))
  if [ "$n" -gt "$most" ]; then echo "exhausted $count $first $most"; return 0; fi
  d="${waits[$((n - 1))]}"; at=$((now + d))
  if [ "$at" -gt $((first + window)) ]; then echo "exhausted $count $first $most"; return 0; fi
  held "$task" "$epoch" "retry_count = $n, retry_first_at = $first, retry_next_at = $at, retry_window = $window,
retry_max = $most, retry_head = $(t "$head"), updated_at = $now" || die "the claim on task $task is lost" 3
  log "$task" "$epoch" "$run" retry "$why; retry $n of at most $most at $(when "$at"), after $(dur "$d") (the first \
failure of this series at $(when "$first"), its window $(dur "$window"); the count is kept in the ledger, so a restart \
does not reset it)"
  echo "wait $at $n $most"; }
# retry-close <task> <epoch> <run> "<why>": closes the step's open series while the claim is this run's; logs it.
# Nothing happens when the step has no open series.
cmd_retry_close() { local open; num "$1"; num "$2"
  open="$(cmd_retry_state "$1")" || exit 1; [ -n "$open" ] || return 0
  held "$1" "$2" "retry_count = NULL, retry_first_at = NULL, retry_next_at = NULL, retry_window = NULL,
retry_max = NULL, retry_head = NULL, updated_at = $now" || die "the claim on task $1 is lost" 3
  log "$1" "$2" "$3" retry-closed "${4:-closed by the run}"; }

# The quiet folder (2026-11-29). A run reuses this working copy only when it is proven quiet: no earlier run's Claude
# Code still runs here (its launcher ended without releasing its step), and the files not committed, if any, are
# exactly what the step's last run left (left_tree, kept at each release; for a run that was killed, its last hidden
# snapshot). A clean tree is quiet. Otherwise the launcher leaves the folder as it is and starts the step in a fresh
# git worktree beside the repository (<repo>-runs/<step>-<UTC time>, on a new branch <branch>-fresh-<UTC time> made
# from this folder's last commit), with a pointer to this one: its path, branch, last commit, the files not committed,
# a hidden snapshot of them both folders see (refs/unattended/<run>/...), and the step's latest handover. Each folder
# keeps its own ledger. The scripts never delete a fresh folder: git worktree remove <path> does, once its work is in.
# abandoned_left <task> <run>: a task taken back from a run that ended without releasing it: the tree it left is its
# last snapshot's, or HEAD's when it kept none (the snapshot loop keeps none while the tree matches HEAD).
abandoned_left() { local last tree=""
  [ -n "${2:-}" ] && last="$(last_snapshot "$2")" && [ -n "$last" ] && tree="$(git rev-parse -q --verify "$last^{tree}")"
  [ -n "$tree" ] || tree="$(head_tree)"
  [ -z "$tree" ] || sql <<< "UPDATE tasks SET left_tree = $(t "$tree") WHERE id = $1;" >/dev/null 2>&1 || true; }
# moved_to <task>: when the step's latest claim, move or reset is a move, prints that move's detail (where it went).
moved_to() { local h
  h="$(sql <<< "SELECT CASE WHEN kind = 'moved' THEN hex(detail) ELSE '' END FROM events WHERE task = $1 AND kind IN
('claimed', 'moved', 'reset') ORDER BY id DESC LIMIT 1;")" || return 1
  [ -z "$h" ] || unhx "$h"; }
moved_next() { echo "carry on in the fresh folder: cd \"$1\", then .claude/ledger.sh status there; or, to run the step \
here again, .claude/ledger.sh reset \"<step>\""; }
# moved_reason <task>: a ready step that moved keeps "moved" as its reason (the truthful state), whatever ended last.
moved_reason() { local m path
  m="$(moved_to "$1")" && [ -n "$m" ] || return 0
  path="${m#to }"; path="${path%% (branch *}"
  sql <<< "UPDATE tasks SET wait_reason = $(t "moved to a fresh folder: $m"), next_command = $(t "$(moved_next "$path")")
WHERE id = $1 AND state = 'ready';" >/dev/null 2>&1 || true; }
# find_task --step "<step>" | --session <id>: prints the task's id, or nothing.
find_task() { case "$1" in
    --step) sql <<< "SELECT id FROM tasks WHERE step = $(t "$2");" ;;
    --session) sql <<< "SELECT id FROM tasks WHERE session = $(t "$2") ORDER BY updated_at DESC LIMIT 1;" ;;
    *) die "takes --step \"<step>\" or --session <id>" ;;
  esac; }
# tree: the working tree as a snapshot keeps it (its tree's id), to tell whether anything wrote here meanwhile.
cmd_tree() { local tree files; read -r tree files <<< "$(worktree_tree)"; [ -n "$tree" ] || exit 1; echo "$tree"; }
# quiet-check (--step "<step>" | --session <id>) [--after <run>]: whether this working copy is quiet for a run of the
# step. Runs the sweep first. Exit 0: quiet (nothing printed); 5: not quiet, with why on one line (the launcher then
# moves to a fresh folder); 6: files not committed and the step has not run here before (the owner's own work: the
# launcher refuses, as before); 4: the step moved to a fresh folder (carry on there, or reset it here), or the command
# follows a run that is no longer the step's latest; 1: the ledger could not be read. A session this ledger does not
# know is left to the claim, which refuses it.
cmd_quiet_check() { local how="$1" key="$2" after="" id row m tree files left orphan="" rows
  [ $# -eq 2 ] || { [ $# -eq 4 ] && [ "$3" = --after ] && [ -n "$4" ]; } || die "usage: quiet-check (--step \"<step>\" | \
--session <id>) [--after <run>]"
  [ $# -eq 2 ] || after="$4"
  repair "" >/dev/null 2>&1
  id="$(find_task "$how" "$key")" || die "the ledger could not be read just now"
  if [ -n "$id" ]; then
    m="$(moved_to "$id")" || die "the ledger could not be read just now"
    if [ -n "$m" ]; then
      die "this step moved to a fresh folder ($m); carry on there, or run it here again after .claude/ledger.sh reset \
\"<step>\"" 4; fi
    row="$(sql <<< "SELECT IFNULL(hex(run), '') || '|' || IFNULL(left_tree, '') || '|' || state || '|' ||
failed_claims FROM tasks WHERE id = $id;")"
    IFS='|' read -r -a row <<< "$row"
    if [ -n "$after" ] && [ "${row[0]:-}" != "$(hx "$after")" ]; then
      die "this command follows run $after, which is no longer the step's latest: it was given before, or another run \
of the step came since. .claude/ledger.sh status shows the step's next command" 4; fi
    # a step already done, or stopped by the cap (RUN_MAX_CLAIMS, as the claim reads it), is the claim's to refuse:
    # it never moves to a fresh folder to run again
    [ "${row[2]:-}" != done ] || return 0
    [[ ${row[3]:-0} =~ ^[0-9]+$ ]] && [ "${row[3]}" -lt "${RUN_MAX_CLAIMS:-3}" ] || return 0
  fi
  # an earlier run's Claude Code still running here, its launcher gone: something still writes in this folder
  rows="$(sql <<< "SELECT id, IFNULL(owner_pid, ''), IFNULL(owner_start, ''), IFNULL(child_pid, ''),
IFNULL(child_start, ''), 'end' FROM tasks WHERE state = 'claimed';")"
  while IFS='|' read -r -a r; do
    [ "${#r[@]}" -ge 6 ] || continue
    if ! alive "${r[1]}" "${r[2]}" && alive "${r[3]}" "${r[4]}"; then
      orphan="an earlier run's Claude Code (process ${r[3]}, task ${r[0]}) still runs in this folder though its \
launcher ended"; break; fi
  done <<< "$rows"
  if [ -n "$orphan" ]; then echo "$orphan"; exit 5; fi
  read -r tree files <<< "$(worktree_tree)"; [ -n "$tree" ] || die "cannot read the working tree"
  [ "$tree" != "$(head_tree)" ] || return 0
  if [ -z "$id" ] || [ -z "${row[0]:-}" ]; then
    [ "$how" = --session ] && [ -z "$id" ] && return 0 # the claim refuses a session it does not know
    # what another step's last run left is that step's, not the owner's: this step moves to a fresh folder
    m="$(sql <<< "SELECT step FROM tasks WHERE left_tree = $(t "$tree") AND id IS NOT ${id:-NULL}
ORDER BY updated_at DESC LIMIT 1;")"
    if [ -n "$m" ]; then echo "the folder has $files file(s) not committed that another step's last run left here \
($(printf '%s' "$m" | cut -c 1-80))"; exit 5; fi
    echo "the working tree has $files file(s) not committed, and this step has not run here before"; exit 6; fi
  left="${row[1]:-}"
  if [ -z "$left" ]; then # a ledger made before the quiet folder: the step's last run's last snapshot
    m="$(last_snapshot "$(unhx "${row[0]}")")"; [ -z "$m" ] || left="$(git rev-parse -q --verify "$m^{tree}")"; fi
  [ "$tree" != "$left" ] || return 0
  echo "the folder has $files file(s) not committed that are not what the step's last run ($(unhx "${row[0]}")) left \
here, so something else wrote in it"
  exit 5; }
# session-step <id>: the step a session ran, or nothing.
cmd_session_step() { local id; id="$(find_task --session "$1")" || exit 1; [ -z "$id" ] || cmd_step "$id"; }
# move <run> "<step>" "<why>": leaves this working copy as it is and makes the fresh folder for the step: a hidden
# snapshot of the files not committed here (none when the tree is clean), the worktree and its branch, and the pointer
# the fresh run starts with (kept in .git/unattended/moves/<run>.md). The step, added when it is new, waits here with
# "moved" as its reason, and later commands for it here are refused until the owner resets it. Prints four lines: the
# fresh folder, its branch, the pointer file, and the commit the step's first session started from (empty when it has
# none), which the fresh run keeps as the step's base.
cmd_move() { local run="$1" step="$2" why="$3" id epoch top branch head subject snap="" files base name nb nb0 path k=1
  local at ptr ho list m main first="" text tail cap=12000 LC_ALL=C
  id="$(task_for_step "$step")"; [ -n "$id" ] || die "cannot add the task to the ledger"
  epoch="$(sql <<< "SELECT epoch FROM tasks WHERE id = $id;")"
  top="$(git rev-parse --show-toplevel)" || die "no working tree"
  branch="$(git branch --show-current)"; [ -n "$branch" ] || die "no branch checked out (detached HEAD)"
  head="$(git rev-parse -q --verify HEAD)" || die "this branch has no commit yet"
  subject="$(git log -1 --format=%s HEAD | cut -c 1-120)"
  snap="$(cmd_snapshot "$id" "$epoch" "$run" "the folder was not quiet: $why" 2>/dev/null)" || snap=""
  files="$(git status --porcelain --untracked-files=all 2>/dev/null)"
  at="$(date -u +%Y%m%dT%H%M%SZ)"
  # the fresh folders sit beside the repository's main folder, also when this one is itself a fresh folder, and a
  # fresh branch's name drops the time an earlier move gave it, so moves never nest
  main="$(cd "$(git rev-parse --git-common-dir)" && pwd -P)" || die "cannot find the repository's main folder"
  main="$(dirname "$main")"
  base="$(dirname "$main")/$(basename "$main")-runs"
  mkdir -p "$base" || die "cannot make $base"
  name="$(slug "$step" "$id")-$at"
  nb0="$branch"; [[ $branch =~ ^(.+)-fresh-[0-9]{8}T[0-9]{6}Z(-[0-9])?$ ]] && nb0="${BASH_REMATCH[1]}"
  nb0="$nb0-fresh-$at"; git check-ref-format "refs/heads/$nb0" || nb0="fresh/task-$id-$at"
  nb="$nb0"; path="$base/$name"
  # hooks off: a post-checkout hook of the repository's own does not run for a folder the launcher makes
  until [ ! -e "$path" ] && git -c core.hooksPath=/dev/null worktree add -q -b "$nb" "$path" "$head" >/dev/null 2>&1; do
    k=$((k + 1)); [ "$k" -le 9 ] || die "cannot make a fresh folder at $base/$name (git worktree add failed)"
    path="$base/$name-$k"; nb="$nb0-$k"
  done
  # logged at once, so the ledger names the fresh folder even if the pointer cannot be written
  log "$id" "$epoch" "$run" moved "to $path (branch $nb, from $(git rev-parse --short "$head") on $branch): $why${snap:+; \
the files not committed: $snap}"
  moved_reason "$id"
  ho="$(cmd_handover_text "$id" 2>/dev/null)" || ho=""
  list="none"; [ -z "$files" ] || list="$(printf '%s\n' "$files" | awk 'NR <= 20 { print "  " $0 }
    END { if (NR > 20) print "  and " NR - 20 " more" }')"
  [ -z "$files" ] || list="$(printf '%s\n' "$files" | wc -l | tr -d ' ') file(s):
$list"
  # a folder that was itself a fresh one names the folder the step first ran in, from its own pointer
  [ ! -f "$gitdir/unattended/pointers/$id.md" ] ||
    first="$(sed -n 's/^- The old folder: \(.*\) (left as it is; .*/\1/p;s/^- The folder the step first ran in: \(.*\)$/\1/p' \
      "$gitdir/unattended/pointers/$id.md" | tail -n 1)"
  mkdir -p "$gitdir/unattended/moves" || die "cannot make $gitdir/unattended/moves"
  ptr="$gitdir/unattended/moves/$run.md"
  text="<pointer>
This plan step moved to this fresh folder because the folder it ran in was not quiet: $why.
- The old folder: $top (left as it is; do not edit files there, since something else may still write in it).
${first:+- The folder the step first ran in: $first
}- Its branch: $branch, last commit $(git rev-parse --short "$head") $subject. This folder's branch, $nb, starts at that commit, so the work committed there is here.
- Its files not committed when it moved: $list
"
  if [ -n "$snap" ]; then text="$text- A copy of them: $snap, a hidden ref this folder sees too. git diff HEAD $snap shows them; git show $snap:<file> prints one.
"
  elif [ -n "$files" ]; then m="$(last_snapshot "$run")"; [ -z "$m" ] || text="$text- A copy of them: $m (git diff HEAD $m).
"; fi
  tail="Check git status and git log here first. Take from the old work only what the step still needs.
</pointer>
"
  if [ -n "$ho" ]; then # the handover is cut, at a line, to keep the pointer within its cap
    m="- The step's latest handover there follows.
<handover>
"
    list="
(cut here to fit the pointer; .claude/ledger.sh handover \"<step>\" in the old folder prints it whole)"
    k=$((cap - ${#text} - ${#m} - ${#tail} - ${#list} - 20))
    if [ "${#ho}" -gt "$k" ]; then
      [ "$k" -gt 0 ] && ho="${ho:0:$k}" || ho=""; ho="${ho%$'\n'*}$list"; fi
    text="$text$m$ho
</handover>
"
  else text="$text- The step left no handover there.
"; fi
  printf '%s' "$text$tail" > "$ptr" || die "cannot write $ptr"
  printf '%s\n%s\n%s\n%s\n' "$path" "$nb" "$ptr" "$(cmd_base "$id" 2>/dev/null)"; }

truth() { # state, lease_until, owner pid, owner start, child pid, child start, failed claims
  case "$1" in
    done) echo "done" ;;
    ready) [ "${7:-0}" -gt 0 ] && echo "ready, $7 claim(s) ended without finishing" || echo "ready" ;;
    claimed)
      if alive "$3" "$4"; then echo "running: launcher $3 is alive, lease until $(when "$2")"
      elif alive "$5" "$6"; then echo "no launcher: it ended, but its Claude Code (process $5) still runs; lease until \
$(when "$2")"
      else echo "no live run: its launcher and Claude Code have ended (killed or crashed); the next claim takes it back"
      fi ;;
  esac; }

# hhmm <unix time>: the local time as HH:MM, with the date before it when it is not today.
hhmm() { local d h
  if [ "$(uname)" = Darwin ]; then d="$(date -r "$1" +%Y-%m-%d)"; h="$(date -r "$1" +%H:%M)"
  else d="$(date -d "@$1" +%Y-%m-%d)"; h="$(date -d "@$1" +%H:%M)"; fi
  [ "$d" = "$(date +%Y-%m-%d)" ] && echo "$h" || echo "$d $h"; }
# quiet <last output> <attempt start> <lease seconds> <phase> <phase time>: for a run whose launcher lives, the line
# that says it is waiting at the usage limit, or that it has written no output for a whole lease (the quiet flag,
# 2026-11-29), counted from its last output or the start of its attempt, whichever is later; else
# nothing. A ledger made before the quiet flag has no lease for the claim: 600 seconds, the launcher's default.
dur() { [ "$1" -ge 60 ] && echo "$(( $1 / 60 )) min" || echo "$1 s"; } # seconds, in minutes from a minute on
quiet() { local ref lease="${3:-}"
  [[ $lease =~ ^[0-9]+$ ]] && [ "$lease" -gt 0 ] || lease=600
  if [ "${4:-}" = waiting ]; then echo "waiting at the usage limit since $(hhmm "$5")"; return 0; fi
  if [ "${4:-}" = retry ] || [ "${4:-}" = retry-resumed ]; then echo "waiting to retry after a temporary failure since $(hhmm "$5")"; return 0; fi
  ref="${2:-0}"; [[ $ref =~ ^[0-9]+$ ]] || ref=0
  [[ ${1:-} =~ ^[0-9]+$ ]] && [ "$1" -gt "$ref" ] && ref="$1"
  [ "$ref" -gt 0 ] && [ $((now - ref)) -ge "$lease" ] || return 0
  echo "QUIET: no output since $(hhmm "$ref") ($(dur $((now - ref))), a lease is $(dur "$lease")); the run \
may be stuck: .claude/ledger.sh show \"<step>\" and the run's output in .git/unattended/"; }

cmd_status() { local rows row out q
  rows="$(sql <<< "SELECT id, state, IFNULL(lease_until, ''), IFNULL(owner_pid, ''), IFNULL(owner_start, ''),
IFNULL(child_pid, ''), IFNULL(child_start, ''), failed_claims, epoch, IFNULL(last_output_at, ''), hex(step),
IFNULL(lease_seconds, ''),
IFNULL((SELECT at FROM events e WHERE e.task = tasks.id AND e.epoch = tasks.epoch AND e.kind IN ('claimed',
'running') ORDER BY e.id DESC LIMIT 1), ''),
IFNULL((SELECT kind || '|' || at FROM events e WHERE e.task = tasks.id AND e.epoch = tasks.epoch AND e.kind IN
('claimed', 'running', 'waiting', 'retry', 'retry-resumed') ORDER BY e.id DESC LIMIT 1), '|'), IFNULL(hex(wait_reason), ''),
IFNULL(hex(next_command), ''), IFNULL(retry_count, ''), IFNULL(retry_max, ''), IFNULL(retry_first_at, ''),
IFNULL(retry_next_at, ''), 'end' FROM tasks ORDER BY updated_at DESC;")"
  [ -n "$rows" ] || { echo "no tasks yet"; return 0; }
  while IFS='|' read -r -a row; do
    out="no output yet"
    [ -z "${row[9]}" ] || out="last output $(when "${row[9]}"), $(( (now - row[9]) / 60 )) min ago"
    printf 'task %s: %s; %s; claims %s\n  %s\n' "${row[0]}" \
      "$(truth "${row[1]}" "${row[2]}" "${row[3]}" "${row[4]}" "${row[5]}" "${row[6]}" "${row[7]}")" "$out" \
      "${row[8]}" "$(printf '%b' "$(printf '%s' "${row[10]}" | sed 's/../\\x&/g')")"
    if [ "${row[1]}" = claimed ] && alive "${row[3]}" "${row[4]}"; then
      q="$(quiet "${row[9]}" "${row[12]}" "${row[11]}" "${row[13]}" "${row[14]}")"
      [ -z "$q" ] || printf '  %s\n' "$q"
    elif [ -n "${row[15]}" ] && [ "${row[1]}" != done ]; then # the truthful state: why it waits, and what moves it on
      printf '  waiting: %s\n' "$(unhx "${row[15]}")"; [ -z "${row[16]}" ] || printf '  next: %s\n' "$(unhx "${row[16]}")"
    fi
    [ -z "${row[19]}" ] || [ "${row[1]}" = done ] || printf '  %s\n' "$(retry_line "${row[17]}" "${row[18]}" "${row[19]}" \
"${row[20]}")"
  done <<< "$rows"; }
# retry_line <count> <most> <first failure> <next retry>: the step's open retry series, in words.
retry_line() { echo "retries after a temporary failure: $1 of at most ${2:-?} used since $(hhmm "$3")${4:+, the last at \
or after $(hhmm "$4")} (kept in the ledger; a restart does not reset it)"; }

cmd_show() { local id
  id="$(sql <<< "SELECT id FROM tasks WHERE step = $(t "$1");")"; [ -n "$id" ] || die "no task with that step"
  sql <<< "SELECT 'task ' || id || ': ' || state || ', epoch ' || epoch || ', failed claims ' || failed_claims ||
', session ' || IFNULL(session, '-') || ', last commit ' || IFNULL(last_commit, '-') FROM tasks WHERE id = $id;"
  sql <<< "SELECT datetime(at, 'unixepoch', 'localtime') || '  [' || IFNULL(epoch, '-') || '] ' || kind || ': ' ||
IFNULL(detail, '') FROM events WHERE task = $id ORDER BY id;"
  sql <<< "SELECT CASE WHEN COUNT(*) = 0 THEN 'handover: none yet' ELSE 'handover: ' || COUNT(*) ||
' kept, the latest by ' || (SELECT source || ' in attempt ' || IFNULL(attempt, '-') || ' at ' || datetime(at, 'unixepoch', 'localtime')
FROM handovers WHERE task = $id ORDER BY id DESC LIMIT 1) || ' (.claude/ledger.sh handover \"<step>\")' END
FROM handovers WHERE task = $id;"; }

cmd_handover() { local id
  id="$(sql <<< "SELECT id FROM tasks WHERE step = $(t "$1");")"; [ -n "$id" ] || die "no task with that step"
  case "${2:-}" in
    "") [ -n "$(cmd_handover_meta "$id")" ] || die "no handover for task $id yet"; cmd_handover_text "$id" ;;
    --list) sql <<< "SELECT id || '  ' || datetime(at, 'unixepoch', 'localtime') || '  ' || source || ', attempt ' ||
IFNULL(attempt, '-') || ', ' || length(CAST(body AS BLOB)) || ' bytes: ' || IFNULL(detail, '') FROM handovers
WHERE task = $id ORDER BY id;" ;;
    *) num "$2"; [ -n "$(sql <<< "SELECT 1 FROM handovers WHERE task = $id AND id = $2;")" ] ||
        die "no handover $2 for task $id"
      unhx "$(sql <<< "SELECT hex(body) FROM handovers WHERE task = $id AND id = $2;")"; echo ;;
  esac; }

cmd_reset() { local row left
  IFS='|' read -r -a row <<< "$(sql <<< "SELECT id, state, epoch, IFNULL(owner_pid, ''), IFNULL(owner_start, ''),
IFNULL(child_pid, ''), IFNULL(child_start, ''), IFNULL(run, ''), 'end' FROM tasks WHERE step = $(t "$1");")"
  [ -n "${row[0]:-}" ] || die "no task with that step"
  if [ "${row[1]}" = claimed ] && { alive "${row[3]}" "${row[4]}" || alive "${row[5]}" "${row[6]}"; }; then
    die "a live run holds this task; stop it first" 3; fi
  # the owner sets the step back here, so the folder as it is now counts as the step's own (the quiet folder)
  left="$( (worktree_tree) 2>/dev/null)"; left="${left%% *}"
  [ "$(sql <<< "UPDATE tasks SET state = 'ready', failed_claims = 0, owner_pid = NULL, owner_start = NULL,
child_pid = NULL, child_start = NULL, lease_until = NULL, updated_at = $now, retry_count = NULL,
retry_first_at = NULL, retry_next_at = NULL, retry_window = NULL, retry_max = NULL, retry_head = NULL,
wait_reason = $(t "set back to ready by the owner at $(when "$now") (it was ${row[1]}); not run since"),
next_command = $(t "$(fresh_next "${row[7]}")"),
left_tree = $( [ -n "$left" ] && t "$left" || echo NULL) WHERE id = ${row[0]} AND epoch = ${row[2]};
SELECT changes();")" = 1 ] || die "the task changed meanwhile; try again"
  if [ "${row[1]}" = done ]; then # run again from the start: no session to resume, no handover, a new start commit
    sql <<< "DELETE FROM sessions WHERE task = ${row[0]}; DELETE FROM handovers WHERE task = ${row[0]};" >/dev/null
  fi
  log "${row[0]}" "${row[2]}" "" reset "set back to ready by the owner (was ${row[1]})"
  # a task left claimed by a run that ended without releasing it: its last snapshot goes on a rescue branch, as the
  # next claim would have done
  [ "${row[1]}" != claimed ] || [ -z "${row[7]}" ] || ( rescue_abandoned "${row[0]}" "${row[2]}" "${row[7]}" ) >/dev/null 2>&1
  echo "task ${row[0]} is ready"; }

cmd_snapshots() { git for-each-ref --format='%(refname)  %(objectname:short)  %(contents:subject)' refs/unattended/
  git for-each-ref --format='%(refname:short)  %(objectname:short)  rescue branch (local; the scripts do not push it)' refs/heads/rescue/; }

# repair <run>: the sweep, run by every claim (so at every run's start) and by the owner's check and report. It reads
# every task held in this working copy. One whose launcher lives is a live run, and is left as it is. One whose launcher
# ended while its Claude Code still runs is left running (the sweep never stops a process) and is given that as its
# reason, with the process to stop. One whose launcher and Claude Code have both ended (killed, crashed, or the power
# went) goes back to ready, counts a failed claim (the cap's reason when that reaches it), keeps its run's last snapshot
# on a rescue branch, and is given that as its reason. Then a ready task with no reason (a ledger made before the
# truthful state) gets one from its last log line. Prints one line for each task it changed.
repair() { local run="${1:-}" rows row why next n
  # a shell where ps cannot see processes (a sandbox, another process namespace) would take every run for dead
  [ -n "$(started $$)" ] || { echo "nothing repaired: ps cannot see this shell's own process here, so no run can be \
told dead" >&2; return 1; }
  rows="$(sql <<< "SELECT id, epoch, IFNULL(owner_pid, ''), IFNULL(owner_start, ''), IFNULL(child_pid, ''),
IFNULL(child_start, ''), IFNULL(lease_until, ''), IFNULL(run, ''), IFNULL(session, ''), failed_claims,
IFNULL(max_claims, ''), 'end' FROM tasks WHERE state = 'claimed';")"
  while IFS='|' read -r -a row; do
    [ "${#row[@]}" -ge 12 ] || continue
    alive "${row[2]}" "${row[3]}" && continue
    if alive "${row[4]}" "${row[5]}"; then
      why="its launcher ended, but its Claude Code (process ${row[4]}, started ${row[5]} UTC) still runs; the sweep \
does not stop it"
      if [ "$(sql <<< "UPDATE tasks SET wait_reason = $(t "$why"), next_command = $(t "wait for it to end, or stop it: \
kill ${row[4]}; the next check or run takes the step back") WHERE id = ${row[0]} AND epoch = ${row[1]} AND
state = 'claimed' AND wait_reason IS NOT $(t "$why"); SELECT changes();")" = 1 ]; then
        log "${row[0]}" "${row[1]}" "$run" orphan "$why"; echo "task ${row[0]}: $why"
      fi
      continue
    fi
    n=$((row[9] + 1))
    why="its run ${row[7]:-unknown} ended without releasing it (killed, crashed or the power went; lease until \
$(when "${row[6]}")), found at $(when "$now")"
    next="$(fresh_next "${row[7]}")"; [ -z "${row[8]}" ] || next="$(resume_next "${row[8]}" "${row[7]}")"
    if [[ ${row[10]} =~ ^[0-9]+$ ]] && [ "$n" -ge "${row[10]}" ]; then
      why="$(cap_reason "$n" "${row[10]}"); the last: $why"; next="$(cap_next "${row[7]}")"; fi
    if [ "$(sql <<< "UPDATE tasks SET state = 'ready', failed_claims = failed_claims + 1, owner_pid = NULL,
owner_start = NULL, child_pid = NULL, child_start = NULL, lease_until = NULL, updated_at = $now,
wait_reason = $(t "$why"), next_command = $(t "$next")
WHERE id = ${row[0]} AND epoch = ${row[1]} AND state = 'claimed'; SELECT changes();")" = 1 ]; then
      log "${row[0]}" "${row[1]}" "$run" abandoned "its launcher and Claude Code had both ended without releasing it \
(killed or crashed; lease until $(when "${row[6]}")); counted as a failed claim"
      [ -z "${row[7]}" ] || ( rescue_abandoned "${row[0]}" "${row[1]}" "${row[7]}" ) >/dev/null 2>&1
      abandoned_left "${row[0]}" "${row[7]}"
      moved_reason "${row[0]}"
      echo "task ${row[0]}: taken back: $why"
    fi
  done <<< "$rows"
  # ready tasks with no reason: from the last log line that ended a claim, or "not run yet"
  # (the next command: the reset at the cap, 3 failed claims when the ledger kept no cap; a fresh run after a reset or
  # with no session; else a resume of its session)
  rows="$(sql <<< "SELECT t.id, IFNULL((SELECT hex(e.kind || ': ' || IFNULL(e.detail, '') || ' (' ||
datetime(e.at, 'unixepoch', 'localtime') || ')') FROM events e WHERE e.task = t.id AND e.kind IN ('stopped', 'failed',
'interrupted', 'abandoned', 'refused', 'reset') ORDER BY e.id DESC LIMIT 1), ''), IFNULL(t.session, ''),
IFNULL((SELECT kind FROM events e WHERE e.task = t.id AND e.kind IN ('stopped', 'failed', 'interrupted', 'abandoned',
'refused', 'reset') ORDER BY e.id DESC LIMIT 1), ''), t.failed_claims, IFNULL(t.max_claims, 3), IFNULL(t.run, ''),
'end' FROM tasks t WHERE t.state = 'ready' AND t.wait_reason IS NULL;")"
  while IFS='|' read -r -a row; do
    [ "${#row[@]}" -ge 8 ] || continue
    if [ -n "${row[1]}" ]; then why="from its log: $(unhx "${row[1]}")"; else why="not run yet"; fi
    if [ "${row[4]}" -ge "${row[5]}" ]; then why="$(cap_reason "${row[4]}" "${row[5]}"); $why"; next="$(cap_next "${row[6]}")"
    elif [ -z "${row[2]}" ] || [ -z "${row[3]}" ] || [ "${row[3]}" = reset ]; then next="$(fresh_next "${row[6]}")"
    else next="$(resume_next "${row[2]}" "${row[6]}")"; fi
    [ "$(sql <<< "UPDATE tasks SET wait_reason = $(t "$why"), next_command = $(t "$next") WHERE id = ${row[0]} AND
state = 'ready' AND wait_reason IS NULL; SELECT changes();")" != 1 ] || echo "task ${row[0]}: reason recorded: $why"
  done <<< "$rows"; }

# cut1 <bytes> <text>: one line of at most that many bytes, with "..." when it was longer.
cut1() { local x; x="$(printf '%s' "$2" | tr '\n' ' ')"; [ "${#x}" -le "$1" ] && printf '%s' "$x" ||
  printf '%s...' "$(printf '%s' "$x" | LC_ALL=C cut -b "1-$1" | { if command -v iconv >/dev/null 2>&1; then
    iconv -c -f UTF-8 -t UTF-8 2>/dev/null || true; else cat; fi; })"; }
# open_steps: one line per open step (claimed or ready), its one truthful state; done steps are counted, not listed.
# Sets $unaccounted to the number of open steps that have none (the rule broken), which the check reports.
open_steps() { local rows row line q
  unaccounted=0
  rows="$(sql <<< "SELECT id, state, IFNULL(lease_until, ''), IFNULL(owner_pid, ''), IFNULL(owner_start, ''),
IFNULL(child_pid, ''), IFNULL(child_start, ''), IFNULL(last_output_at, ''), hex(step), IFNULL(lease_seconds, ''),
IFNULL((SELECT at FROM events e WHERE e.task = tasks.id AND e.epoch = tasks.epoch AND e.kind IN ('claimed',
'running') ORDER BY e.id DESC LIMIT 1), ''),
IFNULL((SELECT kind || '|' || at FROM events e WHERE e.task = tasks.id AND e.epoch = tasks.epoch AND e.kind IN
('claimed', 'running', 'waiting', 'retry', 'retry-resumed') ORDER BY e.id DESC LIMIT 1), '|'), IFNULL(hex(wait_reason), ''),
IFNULL(hex(next_command), ''), IFNULL(retry_count, ''), IFNULL(retry_max, ''), IFNULL(retry_first_at, ''),
IFNULL(retry_next_at, ''), 'end' FROM tasks WHERE state != 'done' ORDER BY id;")"
  while IFS='|' read -r -a row; do
    [ "${#row[@]}" -ge 15 ] || continue
    if [ "${row[1]}" = claimed ] && alive "${row[3]}" "${row[4]}"; then
      q="$(quiet "${row[7]}" "${row[10]}" "${row[9]}" "${row[11]}" "${row[12]}")"
      line="running: launcher ${row[3]} is alive, lease until $(when "${row[2]}")"
      case "$q" in waiting*) line="running, $q" ;; QUIET*) line="$line; $q" ;; esac
    elif [ -n "${row[13]}" ]; then line="waiting: $(unhx "${row[13]}")"
      [ -z "${row[14]}" ] || line="$line
  next: $(unhx "${row[14]}")"
    else line="NO TRUTHFUL STATE: ${row[1]}, with no live run and no recorded reason"; unaccounted=$((unaccounted + 1))
    fi
    [ -z "${row[17]}" ] || line="$line
  $(retry_line "${row[15]}" "${row[16]}" "${row[17]}" "${row[18]}")"
    printf 'task %s: %s\n  %s\n' "${row[0]}" "$line" "$(cut1 100 "$(unhx "${row[8]}")")"
  done <<< "$rows"; }

# check: the owner's sweep, any time (after the Mac wakes, say): runs the repair, then lists every open step with its
# one truthful state. Exit 0 when each has one; 1 when one has none (it should not happen: the repair gives one).
cmd_check() { local fixed list done_n
  fixed="$(repair "")"
  list="$(open_steps)"; unaccounted="$(printf '%s\n' "$list" | grep -c '^task [0-9]*: NO TRUTHFUL STATE')"
  done_n="$(sql <<< "SELECT COUNT(*) FROM tasks WHERE state = 'done';")"
  printf 'check at %s: %s open step(s), %s done; %s repaired now\n' "$(when "$now")" \
    "$(sql <<< "SELECT COUNT(*) FROM tasks WHERE state != 'done';")" "$done_n" \
    "$( [ -n "$fixed" ] && printf '%s\n' "$fixed" | wc -l | tr -d ' ' || echo 0)"
  [ -z "$fixed" ] || printf '%s\n' "$fixed" | sed 's/^/  repaired /'
  [ -z "$list" ] || printf '%s\n' "$list"
  [ "$unaccounted" -eq 0 ]; }

# report_section <title> <kinds, an SQL list> <after event id> <up to event id>: those events, one line each.
report_section() { local out f n
  out="$(sql <<< "SELECT datetime(e.at, 'unixepoch', 'localtime'), e.task, hex(substr(t.step, 1, 60)), e.kind,
hex(substr(replace(IFNULL(e.detail, ''), char(10), ' '), 1, 240)), 'end' FROM events e JOIN tasks t ON t.id = e.task
WHERE e.id > $3 AND e.id <= $4 AND e.kind IN ($2) ORDER BY e.id;")" || out=FAILED
  [ -n "$out" ] || return 0
  [ "$out" != FAILED ] || { echo "REPORT-FAILED"; return 1; }
  n="$(printf '%s\n' "$out" | wc -l | tr -d ' ')"
  printf '\n%s (%s)\n' "$1" "$n"
  while IFS='|' read -r -a f; do
    [ "${#f[@]}" -ge 6 ] || continue
    printf -- '- %s  task %s (%s): %s: %s\n' "${f[0]}" "${f[1]}" "$(unhx "${f[2]}")" "${f[3]}" "$(unhx "${f[4]}")"
  done <<< "$out"; }

# report [--new-only]: the restart report. Runs the repair, then lists what happened since the owner last read a
# report (the mark, kept in the ledger and moved on by this command): steps finished, stopped or failed, runs lost
# (killed or crashed, a claim taken by another run, a Claude Code left running), rescue branches made, quiet spells,
# and leases that ran out while the Mac slept; then the open steps as they stand. It is printed and kept in
# .git/unattended/reports/<UTC time>.md when something happened. With --new-only (the launcher's, at each run's start) it prints and keeps
# nothing when nothing happened since the mark.
cmd_report() { local mark since body sec file out at
  repair "" >/dev/null
  # the mark: the last event a report listed. It is moved on only after this report is made, and only from the value
  # read here, so a report that cannot be read leaves its events for the next one, and of two reports at once the
  # second finds the mark moved and says so instead of listing the same events again.
  out="$(sql <<< "SELECT IFNULL((SELECT value FROM marks WHERE name = 'report'), -1) || '|' || IFNULL((SELECT at FROM
marks WHERE name = 'report'), 0) || '|' || IFNULL((SELECT MAX(id) FROM events), 0) || '|end';")" ||
    die "the ledger could not be read just now; no report (the next one lists what this one would have)"
  IFS='|' read -r -a mark <<< "$out"
  [ "${#mark[@]}" -ge 4 ] || die "the ledger could not be read just now; no report"
  local had="${mark[0]}"; [ "${mark[0]}" -ge 0 ] || mark[0]=0
  since="the ledger began"; [ "${mark[1]}" = 0 ] || since="the last report, $(when "${mark[1]}")"
  body="$(report_section "Finished" "'done'" "${mark[0]}" "${mark[2]}"
    report_section "Stopped or failed" "'stopped', 'failed', 'interrupted') AND NOT EXISTS (SELECT 1 FROM events l
WHERE l.task = e.task AND l.epoch = e.epoch AND l.kind = 'lost'" "${mark[0]}" "${mark[2]}"
    report_section "Lost (the run ended without releasing its step, or lost its claim)" "'abandoned', 'lost', 'orphan'" "${mark[0]}" "${mark[2]}"
    report_section "Rescue branches made (local; the scripts do not push them)" "'rescue'" "${mark[0]}" "${mark[2]}"
    report_section "Moved to a fresh folder (the one it ran in was not quiet)" "'moved', 'moved-from'" "${mark[0]}" "${mark[2]}"
    report_section "Quiet spells (a run wrote nothing for a whole lease)" "'quiet'" "${mark[0]}" "${mark[2]}"
    report_section "Retries after a temporary failure (the launcher's own, counted in the ledger)" "'retry'" "${mark[0]}" "${mark[2]}"
    report_section "Slept through (a lease ran out while the Mac slept, then renewed)" "'renewed-late'" "${mark[0]}" "${mark[2]}")"
  case "$body" in *REPORT-FAILED*) die "the ledger could not be read just now; no report (the next one lists what this \
one would have)" ;; esac
  # A run's start with nothing to say moves the mark on, not its time: nobody read a report then, so the next one still
  # says since when the owner last read one, or that the ledger began (the live test on the Mac, 2026-11-29, step 23).
  at="$now"; [ -n "$body" ] || [ "${1:-}" != --new-only ] || at="${mark[1]}"
  if [ "$had" -lt 0 ]; then out="INSERT OR IGNORE INTO marks (name, value, at) VALUES ('report', ${mark[2]}, $at)"
  else out="UPDATE marks SET value = ${mark[2]}, at = $at WHERE name = 'report' AND value = $had"; fi
  [ "$(sql <<< "$out; SELECT changes();")" = 1 ] || die "another report listed these events at the same moment" 3
  [ -n "$body" ] || [ "${1:-}" != --new-only ] || return 0
  file="/dev/null" # a report with something in it is kept; one that says nothing happened is only printed
  if [ -n "$body" ]; then file="$gitdir/unattended/reports/$(date -u +%Y%m%dT%H%M%SZ)-$$.md"
    mkdir -p "$(dirname "$file")" 2>/dev/null || { echo "ledger.sh: cannot make $(dirname "$file"); this report is \
printed only" >&2; file=/dev/null; }
  else body="
Nothing finished, stopped, failed or was lost."; fi
  sec="$(open_steps)"
  { printf 'Restart report, %s: what happened since %s\n' "$(when "$now")" "$since"
    printf '%s\n' "$body"
    printf '\nOpen steps now (%s)\n' "$(sql <<< "SELECT COUNT(*) FROM tasks WHERE state != 'done';")"
    [ -z "$sec" ] || printf '%s\n' "$sec"
  } | tee "$file"
  [ "$file" = /dev/null ] || printf '(kept in %s)\n' "$file"; }

c="${1:-}"; [ $# -eq 0 ] || shift
case "$c" in
  claim) [ $# -ge 6 ] || die "usage: claim <run> <pid> <lease> <max> <session> (--step <step> | --session-step) \
[--after <run>]"
    cmd_claim "$@" ;;
  child) [ $# -eq 3 ] || die "usage: child <task> <epoch> <pid>"; cmd_child "$@" ;;
  renew) [ $# -eq 3 ] || die "usage: renew <task> <epoch> <lease>"; cmd_renew "$@" ;;
  output) [ $# -eq 3 ] || die "usage: output <task> <epoch> <time>"; cmd_output "$@" ;;
  release) [ $# -ge 4 ] || die "usage: release <task> <epoch> <run> <outcome> [detail] [next command]"
    cmd_release "$@" ;;
  event) [ $# -ge 4 ] || die "usage: event <task> <epoch> <run> <kind> [detail]"; cmd_event "$@" ;;
  retry-state) [ $# -eq 1 ] || die "usage: retry-state <task>"; cmd_retry_state "$1" ;;
  retry-next) [ $# -ge 8 ] || die "usage: retry-next <task> <epoch> <run> <window> <progress> <commit> <why> <wait>..."
    cmd_retry_next "$@" ;;
  retry-close) [ $# -ge 3 ] || die "usage: retry-close <task> <epoch> <run> [why]"; cmd_retry_close "$@" ;;
  fence) [ $# -eq 2 ] || die "usage: fence <task> <epoch>"; cmd_fence "$@" ;;
  commit-seen) [ $# -eq 2 ] || die "usage: commit-seen <task> <epoch>"; cmd_commit_seen "$@" ;;
  snapshot) [ $# -ge 3 ] || die "usage: snapshot <task> <epoch> <run> [label]"; cmd_snapshot "$1" "$2" "$3" "${4:-}" ;;
  rescue) [ $# -ge 3 ] || die "usage: rescue <task> <epoch> <run> [label]"; cmd_rescue "$1" "$2" "$3" "${4:-}" ;;
  status) cmd_status ;;
  check) [ $# -eq 0 ] || die "usage: check"; cmd_check ;;
  report) [ $# -eq 0 ] || { [ $# -eq 1 ] && [ "$1" = --new-only ]; } || die "usage: report [--new-only]"
    cmd_report "$@" ;;
  show) [ $# -eq 1 ] || die 'usage: show "<step>"'; cmd_show "$1" ;;
  reset) [ $# -eq 1 ] || die 'usage: reset "<step>"'; cmd_reset "$1" ;;
  snapshots) cmd_snapshots ;;
  handover) [ $# -ge 1 ] && [ $# -le 2 ] || die 'usage: handover "<step>" [--list | <number>]'; cmd_handover "$@" ;;
  handover-add) [ $# -eq 8 ] || die 'usage: handover-add <task> <epoch> <run> <attempt> <source> <commit> "<detail>" "<body>"'
    cmd_handover_add "$@" ;;
  handover-text) [ $# -ge 1 ] || die "usage: handover-text <task> [claude]"; cmd_handover_text "$@" ;;
  handover-meta) [ $# -ge 1 ] || die "usage: handover-meta <task> [claude]"; cmd_handover_meta "$@" ;;
  session-set) [ $# -ge 5 ] || die "usage: session-set <task> <epoch> <session> <folder> <hash> [commit]"
    cmd_session_set "$@" ;;
  session-check) [ $# -eq 4 ] || die "usage: session-check <task> <session> <folder> <hash>"; cmd_session_check "$@" ;;
  base) [ $# -eq 1 ] || die "usage: base <task>"; cmd_base "$1" ;;
  step) [ $# -eq 1 ] || die "usage: step <task>"; cmd_step "$1" ;;
  tree) [ $# -eq 0 ] || die "usage: tree"; cmd_tree ;;
  quiet-check) [ $# -ge 2 ] || die "usage: quiet-check (--step \"<step>\" | --session <id>) [--after <run>]"
    cmd_quiet_check "$@" ;;
  session-step) [ $# -eq 1 ] || die "usage: session-step <id>"; cmd_session_step "$1" ;;
  move) [ $# -eq 3 ] || die 'usage: move <run> "<step>" "<why>"'; cmd_move "$@" ;;
  *) die "usage: status | check | report | show \"<step>\" | reset \"<step>\" | snapshots | handover \"<step>\"" ;;
esac
