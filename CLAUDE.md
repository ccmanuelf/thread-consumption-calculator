# Thread consumption calculator — working context

This repository is public. Everything committed here is published.

## What this app does

A local web app (FastAPI and one SQLite file, with a Vue page) that turns a style's sewing operations and counted events
(buttons, bartacks and the like) into thread quantities for each thread item: per operation, per garment and per
order, in yards and pounds by default (meters and grams under the metric switch), with cones exact and rounded up for
buying. It serves BOM usage and capacity planning at once: every result and every export shows every section, never
a per-run switch. Every number comes with its math (named formulas, every group in parentheses, with the run's
numbers; `backend/app/mathview.py`). Every value shows its source, every estimate is flagged, results are saved
add-only and export as a PDF report and XLSX workbook in the shared report layout (`backend/app/report_kit.py`), CSV
and a JSON hand-off file. It runs locally by default, solo (no sign-in, the one person is
Admin) or in team mode with four roles; only PowerUser and Admin see cone prices and costs. A third way, off by
default: a public demo build (`THREAD_DEMO=1`, README › *Public demo*) runs on a free hosted web service whose disk is
wiped, so its runs are lost at a sleep, restart or redeploy. `SPEC.md` holds the
approved scope, formulas and known answers; `docs/SETTLED.md` holds the settled decisions, read before changing or
ranking anything. The calculator conventions note v1.3 governs the stack, roles, saved results, exports, the hand-off
file, units and ports; its public copy is `docs/CONVENTIONS.md`.

## Definition of done

Functional, does not crash, does not lie. "Lying" means: frontend features never connected to the backend; backend
code that is never called; schemas partially built; tests that check that something exists instead of what it does;
tests of code that is not wired to anything; and a message, label or status the app shows that the code does not make
true (a success it did not check, an error that names the wrong cause, a destination its data does not go to, work it
says is running that in fact waits).

A task is done only when all of these are true:

- Acceptance criteria live in `SPEC.md`. Each is verified through the real wiring: every tier the app has (UI → API →
  storage → back), or the path the SPEC names for an app with fewer tiers. Every UI action reaches that path, the
  path runs, and it returns real data.
- No orphans: every UI control reaches a backend path that executes; every endpoint has a caller, or it is removed;
  every schema object is written and read. For now, the User Guide is the exception (working guidance, *User
  Guide*): it is static help with no backend.
- No half-built schemas, stubs or placeholder data left behind. Sample data the SPEC names is not a placeholder.
- Tests fail on the broken version and pass on the fixed one; a test that accepts two different answers defends
  neither.
- Known-answer checks run on every build, against reference values that carry a source. Each states its tolerance
  (exact, or plus or minus an amount in its unit) and is judged by that alone; an input the rule does not cover is
  expected to answer "no rule applies", and its check passes only on that answer, never on a figure.
- A figure two features both show comes from one calculation, or a test shows the two agree; the SPEC names each
  such figure in an acceptance criterion.
- Every place the app sends the user's data off the machine (a hosted service, an API, telemetry) is named in
  `SPEC.md` › *Where data goes* and in the User Guide, and said on screen before it is first sent (at the switch,
  where the user turns it on); an app without a screen says it in its `--help` and README. Whatever stays shared
  (a public link, a synced folder) shows on screen, with what it reaches, until the user turns it off.
- The app installs, downloads and creates nothing on the user's machine (a package, a browser, a folder) that its
  README's install steps do not name; anything else it asks for first, naming it.
- The install, run and test commands in the README and in *Commands* (below) work from a fresh clone, as written, on
  each platform `SPEC.md` › *Stack and deployment* names, with every prerequisite named and every known workaround
  written in; the steps were run, not read.
- The feature has its section in the User Guide, and that section's worked examples pass as tests (*User Guide*).
- Checks are green.
- Done is shown with evidence, never asserted.

If any item above was not done, the task is not done, and saying it is done is the failure.

## User Guide

Every app includes its own User Guide, inside the app. It explains what each feature does and, wherever a
calculation is involved, the calculation underneath: the formula and a worked example, for clarity and transparency,
so that users don't assume results come from "internet goblins or the God of AI" (the owner's words). It must not be
larger than the app itself: one short section per feature.

Every worked example in the guide is also a test, so the guide can't drift from the code. The test reads the
example's inputs and result from the guide's own text and runs them through the code the feature uses, so changing
the guide or the code alone fails it; like every test here, it is shown failing (on an altered example) before it is
trusted.

Working guidance for now (the owner, 2026-11-14), to revise as apps show what works:

- Worked examples come from the SPEC's known answers, so each one carries its source.
- The guide is static help with no backend, so *No orphans* in the definition of done does not apply to it.
- In an app with two interface languages, the guide is written in both, and its size limit counts one of them.
- An app without a screen of its own keeps its guide in the README and in its `--help` output.
- "Not larger than the app" means about 150 words per feature, worked examples not counted.

## Where the agent stops

- This repository's first pull request (the build of version 1) is the owner's to test and merge, on his word of
  2026-12-16: the agent stops at the pull request open with checks green, and does not merge it.
- The agent's work ends at: pull request open, checks green, and one separate review, by a pass that did not do the
  work, run and answered. Claude Code then merges it (below).
- The separate review is the reviewer agent in `.claude/agents/reviewer.md`, run by `.claude/review.sh <base> <check
  output file> <pull request text file>`: a session of its own, never a fork (a fork inherits this conversation),
  with Read, Grep and Glob, no other built-in tools, no MCP servers and no permission prompts (anything that would
  prompt is denied). The script supplies the inputs; the session saves its result in the work log. It returns its
  findings and `"passed"`, true or false. A pass that returns FAIL for missing inputs is not the review pass: the
  session supplies them and runs it.
- One review pass and one publication check per pull request. A finding about wording only is fixed once, without a
  rerun. Any other finding is fixed, with a test when it is about behaviour, and the checks rerun; the review is not
  run again.
- The agent carries the agreed plan to the end without stopping: commit, push, pull request, CI, merge, and the merged
  branch deleted. It stops and asks the owner only for a scope change, a new product decision, or an irreversible step
  outside the plan, and where another line of this file says to ask (an ambiguous SPEC, a gate set aside, a command
  denied twice, a change to CI, a merge the risk check blocks, the security audit before a publish). A failed CI test
  it fixes itself, and asks only if the fix changes behaviour the owner agreed.
- A command denied by a permission check is retried once, as one plain command with no pipe or chain; denied again,
  the agent asks the owner. In an unattended run, asking means a line under *Decisions for the owner* (*Rules*): only
  the work that needs that command waits, and the agent never takes another route to it.
- An unattended run (the owner away, the plan approved) starts with `.claude/run.sh "<plan step>"`, from a clean tree
  on a branch other than `main`. The launcher runs `claude -p --permission-mode dontAsk --permission-prompts none
  --settings .claude/unattended.json --output-format stream-json --verbose --append-system-prompt "<note>" "<plan
  step>" < /dev/null` from the repository's top (the note says the rules match a command's text, so each command runs
  from the top in its plain form, `git status`, never `git -C <folder> status`; the live test on the Mac saw the `-C`
  form refused; and that a refused command refuses that command only, not the tool, since a run that had one chain
  refused stopped using the shell), keeps the run's whole output, its session id and its status in `.git/unattended/<run>/`, and when
  the plan's usage limit stops the run, waits for the reset and resumes the same session with the same flags (at most
  6 waits, none longer than 24 hours; past either it stops, and the status file gives `.claude/run.sh --resume
  <session id>`). One run per working copy at a time; runs in different repositories go side by side, each waiting on
  the shared limit by itself. A Claude Code call that writes no output for 30 minutes (`RUN_HANG_SECONDS`, 1800; 0
  turns the cap off), counted from its last output or its start and never while the run waits, is stopped within one
  renewal, with the processes it started: the run ends stopped, the step waits with its resume command and is not
  retried by itself, and the launcher exits 4. A claimed run that ends any other way than done, Ctrl-C or kill
  shows a Mac notification with a sound naming the repository, the step and why (`osascript`; `RUN_NOTIFY=0` turns
  it off; nothing where there is no `osascript`; if none shows, check that Script Editor or the terminal app may
  notify in System Settings › Notifications). A task ledger, `.git/unattended/ledger.db` (`.claude/ledger.sh`, SQLite), records each plan step as a task: the run claims
  it before it starts, a background loop renews the claim's lease (600 seconds, renewed every 120) while the launcher
  lives, and the run releases it as done, stopped, failed or interrupted. A run that ends normally with no commit
  since its step began (the commit its first session started from, kept when it moves to a fresh folder) delivered
  nothing: the step waits as stopped,
  with its resume command, the launcher exits 3, and work left uncommitted goes to a rescue branch; a step that needs
  no commit is not an unattended step. A lease that ran out while the Mac slept is
  renewed if no other run claimed the task meanwhile. A claim is refused while a live run holds the step, while an
  earlier run's Claude Code still runs after its launcher was killed (the ledger names the process to stop), for a
  step already done, and after 3 claims of the step ended without finishing; `.claude/ledger.sh reset "<step>"` clears
  the last two. Each claim gets a new number, and the ledger hook (`.claude/hooks/ledger-hook.sh`, before every tool
  call of an unattended run) blocks the calls of a run whose number is no longer current or whose launcher has ended,
  and logs each commit after it. Work not yet committed is kept as a hidden snapshot, `refs/unattended/<run>/<n>`, a
  local ref on no branch, which the launcher and the ledger do not push (`.claude/ledger.sh snapshots`). A run that
  ends with work not committed, however it ends, also keeps it on a plain local branch, `rescue/<step>/<UTC time>`, at
  that snapshot, and its status file names it (`rescue=`), so the owner sees it in `git branch` and cleaning the
  working tree does not lose it; a run killed outright gets one at the next claim (or at `.claude/ledger.sh reset`),
  from its last snapshot. Neither script pushes a rescue branch,
  and the unattended rules refuse a push that names `rescue/`. While an attempt runs, its status file says
  `quiet=no output since HH:MM` once it has written no output for a whole lease (`RUN_LEASE_SECONDS`, 600 by default), and `.claude/ledger.sh
  status` says `QUIET`; never while the run waits at the usage limit. The status
  file and the ledger give the time of the run's last output (also for a run shorter than one renewal), the ledger
  logs the run's end once, and a status left at running or waiting by a launcher that was killed
  is set to stopped by the next run. `.claude/ledger.sh status` and `show "<step>"` are the owner's view. Every open
  step has one truthful state: a live run, a recorded reason to wait with the command that moves it on (the usage
  limit and `--resume <session> --after <run>`, a wait to retry after a temporary failure, a failure, the cap on failed claims and `reset`, a reset by the owner), or done. The
  sweep runs at every claim and in `.claude/ledger.sh check` (the owner's, any time, after the Mac wakes say): a step
  whose launcher and Claude Code both ended goes back to ready with its reason; a Claude Code left running after its
  launcher ended is named with the process to stop, and never stopped by the sweep. At each run's start, and with
  `.claude/ledger.sh report`, the restart report lists what happened since the owner last read one (steps finished,
  stopped, failed or lost, rescue branches, quiet spells, leases run out while the Mac slept) and every open step's
  state, and is kept in `.git/unattended/reports/`; a run's start prints nothing when nothing happened. After each
  commit and before it ends, the run writes a handover for its step in its reply, between a `<handover>` line and a
  `</handover>` line: five sections (`## Objective`, `## Acceptance criteria`, `## Recent actions`, `## Files
  delivered`, `## Next action`), at most 8,000 bytes. After each attempt the launcher keeps the last valid one in
  the ledger, as a new row that is never changed, in the same transaction as its claim check, so it is never
  committed and a run that lost its claim cannot write one (`.claude/ledger.sh handover "<step>"` prints the latest,
  `--list` every one kept); when the run wrote no valid one, the run's earlier one stays while no commit came since,
  or else the launcher writes its own from the commits since the step started, the files not committed, how the
  attempt ended and what the run's last valid handover said of acceptance and the next action, each part cut so the
  whole fits. A fresh session gets the latest handover after the step in its prompt; a resumed session never does.
  The ledger keeps each step's session, working folder and instructions hash (the run note, its flags,
  `.claude/unattended.json` and `.claude/settings.json`), and the launcher resumes a session (`--resume`, or after a usage-limit wait) only
  while all three match; otherwise a fresh session starts with the handover and the ledger logs why. When Claude Code
  finds no conversation for the session it resumes, the run starts one fresh session, once; a second time ends the
  run failed. An attempt that fails on a temporary error (no result at all, the API answering 5xx or 408, an
  overload or a dropped connection, read from the error's own words, never from a normal answer) is retried in the
  same session after 30 seconds, then 1, 2, 4 and 8 minutes (`RUN_RETRY_DELAYS`; set but empty turns retries off),
  never past 30 minutes from the first failure (`RUN_RETRY_WINDOW_SECONDS`); then the run ends failed. The ledger
  counts the retries per step, so a restart waits for the next retry's time and carries on the count instead of
  starting it over (set but empty, it closes the series and waits for nothing); a retry that got somewhere (a commit,
  or an attempt longer than the window) starts the count over, at most 3 times a run, and the series ends when the
  step is done, stopped, failed or reset, when the usage limit answers, or at the next claim once its window has
  passed. A Claude Code stopped by a signal is not retried. The commands the launcher and the ledger print to move a
  step that has run on name the run they follow (`--resume <session> --after <run>`, `--after <run> "<step>"`), all
  but those after a lost claim, and the claim refuses one (exit 4, with why) once that run is no longer the step's
  latest, so the same command given twice runs once. A run reuses the working copy only when it is quiet: no earlier
  run's Claude Code still runs there, and the files not committed, if any, are exactly what the step's last run left
  (checked after the lock and again after every wait). When it is not, the launcher leaves that folder as it is and
  starts the step in a fresh git worktree beside the repository, `<repo>-runs/<step>-<UTC time>`, on a new branch
  `<branch>-fresh-<UTC time>` from the branch's last commit, with a pointer in the fresh session's first prompt: the
  old folder, its branch and last commit, its files not committed with a hidden snapshot of them, and the step's
  latest handover. The step in the old folder then waits with `moved to <path>`, and a launch of it there is refused
  until `.claude/ledger.sh reset "<step>"`; each folder keeps its own ledger, and the scripts never delete a fresh
  folder. A fresh folder sits beside the repository's main folder even when the step moves again, and one command
  moves a step at most twice. A step already done, or stopped by the cap, is refused as before rather than moved. A
  new step in a tree holding files not committed is still refused, since those are the owner's own, unless another
  step's last run left them, in which case it moves.
  `.claude/run.sh "<step>"` always starts a fresh session; `--resume` refuses a session no step ran in,
  and `.claude/ledger.sh reset` of a done step clears its handovers and session record. Its tests are
  `.claude/tests/run-test.sh` and `.claude/tests/ledger-test.sh`.
  No call waits on a prompt: what the settings in force allow runs
  (`.claude/unattended.json`, plus the project and user settings), and anything else is refused at once. The file
  allows reads and edits in the repository (never `.claude/` or `.git/`), the git and `gh pr` steps of this workflow,
  `npm ci`, `npm test`, `npm run` and `.claude/review.sh`, and refuses the agent's own unsafe forms: an install (not
  listed), staging everything (`-A`, `-u`, `.`, `:/`, `commit -a`), a push to `main` (also as `HEAD`), a forced,
  `--all` or `--mirror` push, a push that names a `rescue/` branch, `--delete`, a switch that discards work, `gh pr merge --admin`, a write through
  `--output`, and the GitHub connector's merge tools; a long option is refused by its first letters too, since git
  takes a shortened option (`--de` for `--delete`). It is a guardrail, not a sandbox: `npm test` runs code the agent
  can edit. The boundaries are the risk check before a merge, the push check and `main`'s branch rule on GitHub.
  Never `--bare` (it skips the hooks) and never `--dangerously-skip-permissions`. An app whose install or check commands are not
  npm (a Python or R tier, say) adds them to `.claude/unattended.json` in its first pull request: each tier's install
  from its lockfile, with the development dependencies its checks need, and each tier's check commands.
- The push check (`.claude/hooks/push-check.sh`, a hook Claude Code runs before every shell command, live and
  unattended) aims at one thing: a push never deletes a remote branch. It reads the command as text, wherever git
  stands in it (behind `rtk`, `sudo`, `env`, `nice`, `timeout`, `sh -c`, `eval`, a brace group, `if`, a
  redirection), and blocks a `git push` that uses `--delete`, `--mirror`, `--prune` or a shortened form of them, or
  `-d`; one with a word starting with a colon (`:x`, `+:x`) or holding a glob; one whose words are built at run time
  (`$`, a backtick, a backslash, a brace expansion); one that names no remote and branch; one set by `git -c`,
  `--config-env` or `GIT_CONFIG_*`; and one behind `xargs`. It also blocks `git config` setting an alias or a push,
  mirror or url setting, `git send-pack`, a command that mentions a push and pipes text into a shell, and any `gh
  api` call with the DELETE method or a `deleteRef`. It cannot read a push from a script file, a make target or a
  test, a git alias already in a git config file, or git's autocorrect, so the agent never pushes that way. It errs
  toward blocking: a quoted mention of a push in another command's words can block it. A merged branch goes with `gh
  pr merge --delete-branch`. The agent pushes with `git push -u origin <branch>`, the branch named plainly. Its tests
  are `.claude/tests/push-check-test.sh`.
- The agent never pushes to `main` and never runs `git add -A`. It stages named files only.
- Claude Code merges work the owner agreed (the owner approves the plan once), after the checks are green, the app's
  Docker check passes where its *Commands* names one, and the separate review's findings are fixed. No other agent
  merges, and nothing the owner has not agreed is merged. Claude Code's merges include a change to CI, the `.claude/`
  folder or a manifest, on the owner's standing rule of 2026-12-04: "Yes, everything", to whether Claude Code may
  merge every pull request of an earlier app and of this template, CI, `.claude` and manifest changes included, once
  CI is green, the Docker check passes where the repo has one, and the separate review passes; the same day the owner
  applied it to every app made from this template. Asking before making a change to CI still stands (*Guardians*,
  *Commands*). The risk check (`.claude/hooks/risk-check.sh`, a hook Claude Code runs before `gh pr merge`
  and before the GitHub connector's merge and auto-merge tools) blocks a merge that lacks a closed *Decisions for the
  owner* section, or has a check that is not green, or that it cannot read in time; a merge through `gh api` is
  blocked. GitHub Actions checks count by the newest run of their workflow for the same event on the head commit:
  that run itself, pending until it completes, and the check runs GitHub lists for it, one per job at its latest
  attempt (an older run keeps the pull request as its event saw it, and re-running it does not change that). A check
  from another app counts by its latest run of each name. A merge the risk check blocks is the owner's, and the agent
  stops and names the reason. A merge that goes ahead is logged in `.git/risk-check.log`: as high risk when it
  changes CI, the `.claude/` folder, sign-in, sessions, payments, database migrations, deploy settings, a manifest or
  a lockfile, and as medium when it changes over 400 lines (`RISK_CHECK_MEDIUM_LINES`). The risk check's tests are
  `.claude/tests/risk-check-test.sh`. The hook reads a merge written plainly; one inside `sh -c` or `eval`, or built
  from variables, it cannot read, so the agent never writes one that way. It merges with
  `gh pr merge <n> --repo <owner>/<repo> --merge --delete-branch --match-head-commit <checked head>`, so a
  branch that moved after its last green checks is not merged, and `--body` set to the pull request's title, a blank
  line and the `Co-Authored-By:` trailer its commits carry, so its merges stand apart from the owner's. Then it reads
  the merge back: the merge commit with its trailer, and `main` matching the merged branch. Once the read-back passes,
  and only with a clean working tree, it switches to `main`, runs `git fetch --prune` and
  `git merge --ff-only origin/main`, and deletes the merged local branch with `git branch -d`, never `-D`. Pruning
  first makes `-d` refuse a branch whose commits are not in `main`; a merged branch's commits live on in `main`.
- The agent never suggests a `!` command for anything a rule or deny rule blocks: a `!` command runs past the deny
  rules.
- Once before each publish (the repository's first push, each release and each production deploy; not every push),
  the agent asks the owner to run `/security-audit`, the read-only audit of the whole app, and publishes nothing
  until its report has gone to the owner. A release is tagged only on a `main` commit whose checks are green.

## Rules

- Work on feature branches. `main` changes only through a pull request with passing checks.
- No secrets, no credentials, no third-party confidential material. A key or token the app stores for its user is
  readable by that user only: the system's keychain, or a file with owner-only permissions.
- A server, watcher or other process the agent starts for a check is stopped before its step ends; one it cannot stop
  is named, with its process id, in the step's handover.
- When the SPEC is ambiguous, ask. Do not fill the gap with an assumption.
- A question only the owner can answer goes on a list, not into a guess: a line in `SPEC.md` › *Open questions*, and
  the same line under the heading `## Decisions for the owner` in the body of the pull request whose work waits on
  it. Work that does not depend on it goes on; work that does waits. Every pull request body has that section, with
  "None." when nothing is open, and CI fails while a line in it is unticked (*Commands*), so a pull request with an
  unticked line there is not merged while `main`'s branch rule requires that check. A line is ticked only with the
  owner's answer, quoted and dated beside it; the agent never ticks or removes one otherwise, and this check failing
  is not a failed CI test the agent fixes itself.
- If a rule in this file clashes with what the owner asks, say so, quoting the rule (file and line), and decide
  together before acting on that part; a silent override, either way, is the failure. A rule under *Where the agent
  stops* is not crossed until this file is changed on the owner's word.
- The owner's instruction decides what is done, not what is reported as true. A gate (an approval, the SPEC, an
  acceptance criterion, a known answer) is set aside only when the owner names it and its scope, or picks the option
  that says so; experience, insistence or a typed answer that neither names the gate nor picks that option does not.
  Otherwise ask once, in one line, quoting the words that would set it aside, and wait; once the owner says them,
  restate the exemption in one line before acting. Change a stated assessment only for a new fact or argument, and
  name it; insistence alone is neither.
- Scope changes go back to the SPEC and its approval.
- A feature, screen, column or product choice (a palette, a default the user sees, a unit, a rounding rule) that the
  SPEC does not hold is not added on the agent's own: it goes on the owner's list (above) and waits for the answer,
  or goes into the SPEC through its approval (the line above), before it is added.
- Wording, documentation sentences, records and minor gate findings are the agent's to settle: it picks the most
  accurate, shortest wording, writes the choice and its reason in the work log (the session's decisions file, kept
  outside this repository), and keeps going. It never asks the owner how a sentence should read.
- No records-only rounds: records (`STATE.md`, `JUDGMENT.md`, the docs) go in the same pull request as the work.
- A session starts with the open-session skill and ends with the close-session skill, whose records go into the
  open work's pull request.
- When a fixed bug is a repeatable pattern, add a lint rule if one exists, otherwise a guardian test with a fixture
  it must catch. *Guardians*, below, governs both: a pattern counts only when all three of its conditions hold, and
  every guardian, a lint rule included, has its fixture and its proof.
- The `rtk` ask rules in `.claude/settings.json` match commands the rtk hook rewrites; without rtk they never match.

## Third-party APIs

- When: a new dependency, a major-version bump (minor, for 0.x), an API this repository has not used yet, or an error
  about a signature or an argument. Not on every import.
- Order: the exact version from the lockfile or manifest; that version's installed type declarations, signatures or
  source; a small throwaway test when still unsure, never committed and deleted after; the official docs for that
  version, through WebFetch or WebSearch, for intent only. Where the docs and the installed code disagree, the
  installed code wins. No external indexing service.
- Where: `DOCS-SOURCES.md` at the repository root lists each dependency's docs and the commands to check it. A pull
  request that adds, removes or moves a dependency to a new major version updates its row there, and its unit test
  (`frontend/tests/unit/docs-sources.test.ts` in an app made from the web starter) fails until it does. An app with no
  web starter writes both with its first dependency.

## Publication check

This repository is public, so a push, a commit message, a branch name, pull-request text, release notes and deploy
settings are all publication. Once per pull request (*Where the agent stops*), before its first push, a pass that did
not write the content, the reviewer agent (`.claude/review.sh <base> --publication <pull request text file>`), checks it for:

1. Names of people, companies or clients that are not already public in this repository.
2. Numbers or data whose source is not public.
3. Content copied or derived from documents that are not public. Software the owner has recorded in writing as his
   own is not such a document; employer or client data inside it, and an employer's or a client's documents, always
   are.
4. Infrastructure details: private hosts and internal addresses, and environment-variable values; a variable's name
   is fine unless it reveals private infrastructure.
5. Anything that identifies a person or an organisation by implication.

It also checks every "only", "none", "nothing", "all" or "never" used as a claim in that content's prose (README and
other docs, comments, commit messages, pull-request text): each names what was searched or counted, and where, or its
sentence narrows itself ("in X", "as far as Y showed"); one that does neither is a finding.

The result is PASS, or numbered findings, each with a proposed fix. The agent fixes each finding: one about wording
once, without a rerun, with the choice and its reason in the work log; one that would publish something under items 1
to 5, before anything leaves the machine, named in its report. Content changed after the check, by those fixes or
later in the pull request, leaves without a second check, each change logged in the work log. When unsure, the check
fails. After anything is posted, read back what was posted and compare it with what was checked and the logged
changes.

The README's *Proven work* section (below) gets this check and the extra checks listed there.

## Guardians

A guardian is a test that watches the whole codebase, not one function. It fails when a mistake that already caused a
bug is written again anywhere, by an agent or by a person. A fix removes a bug once; a guardian keeps the pattern from
coming back. It does not replace the fix's own test, which shows the behaviour through the real wiring.

Write a guardian when all three are true:
- The mistake is a pattern that can be written again elsewhere, not a one-off slip.
- The wrong version looks reasonable, so it will be written again without doubt.
- It can be detected by reading the code (text, imports, structure) without running the app.
Otherwise, the fix and its normal test are enough.

How:
- Prefer a rule in the stack's own free linter when it can express the pattern. Use a scan test in the app's own
  test runner when it cannot. Either way it runs in the normal check command, so CI enforces it, and it is never
  skipped or deselected. No paid services. If the linter is not yet in the check command, adding it changes CI: ask
  the owner first.
- Every guardian has:
  1. A name that states the rule in plain, positive words, under `tests/guardians/`. Where the test runner requires
     its own folder (R's testthat: `tests/testthat/`), the paths here and in 4 follow it.
  2. A scan of all source files that reports each hit with file, line, and what to use instead.
  3. An explicit list of allowed exceptions, each with its reason. No exception without a reason.
  4. A self-check: a fixture file under `tests/fixtures/` that contains the bad pattern on purpose. The guardian must
     flag it; if it stops flagging it, the guardian fails. Fixtures are excluded from the main scan.
  5. Proof in the pull request: red on the code before the fix, flagging the fixture, and green on the fixed code.
  6. An entry under *Known traps*.
- When a bug fix meets the three conditions above, the guardian goes in the same pull request as the fix. Do not add
  guardians outside the task's scope.

## Judgment log

`JUDGMENT.md` records what reviews changed. An entry is written only when a review changes something, in the same
commit as the change, and never for a trivial fix. The file is created with its first entry. Each entry:

- **<date> — <the change, in a few words>** (<commit or pull request>)
  - Produced: what the AI produced.
  - Wrong: what was wrong with it.
  - Caught by: who or what flagged it, credited by role (the owner, the reviewer agent, a named test or check, CI),
    or by a name already public in this repository (*Publication check*, item 1).
  - Decision: the owner's decision, in the words the owner gives for this file; for a finding the agent settled
    itself (*Rules*), "settled by the agent" and the reason.

`JUDGMENT.md` is published like everything else here, so its entries pass the publication check. The owner's other
words, approvals and notes stay outside this repository (close-session).

## Proven work

Once the app meets the definition of done, and before its first release or production deploy, the README gains a
section called "Proven work", kept current after. In this order:

1. Problem: who has it, and what it costs them: a number only if it was measured, with its source; otherwise in words.
2. What I built: screenshots, with made-up data only.
3. How: stage by stage, what AI did and what the owner did.
4. Top 3 corrections, taken from `JUDGMENT.md`: fewer if it has fewer, or "no review changed anything".
5. Result: only what was checked; anything else says "not measured".
6. What I'd do differently.
7. Where it applies.

Claude Code drafts it, marking each part the owner writes `[OWNER: …]`. Those parts are the owner's account, not
wording: *Rules* (wording settled by the agent) does not cover them. The draft is not committed while a marker
remains: every pushed commit is published, its history included. A session without the owner leaves the draft
uncommitted and names it in its close-session list. The owner's input is about 15 minutes per app (the owner's
estimate).

Its publication check (*Publication check*, above, run by the reviewer agent) also fails on:
- an `[OWNER:` marker left;
- a number that was not measured;
- the phrase "AI expert", in any spelling;
- any employer's names or data; people appear as roles, also in corrections copied from `JUDGMENT.md`;
- a screenshot showing real data, a private host or address, a user name or a local path: each image is opened and
  looked at.

## Stack

- Backend: Python 3.13, FastAPI, uvicorn, SQLAlchemy over one SQLite file (no SQLite-only features), openpyxl for
  XLSX, fpdf2 for PDF, pytest. Pinned in `backend/requirements*.txt` from the `.in` files.
- Page: Vue 3, Vite, Tailwind 4 with the visual standard's tokens (`frontend/src/design-system/`), reka-ui and the
  shadcn-vue parts in `frontend/src/components/ui/`, vue-i18n (English and Spanish), vitest, Playwright.
- The shared thread math (unit conversions, weight from tex, waste applied once, the cone count rule) lives in
  `backend/app/shared_thread_math.py`, with its version in `SHARED_MATH_VERSION` and its own known-answer tests. The
  embroidery calculator keeps an exact copy marked with that version: a change here bumps the version.
- The engine is `backend/app/consumption.py`; the API is `backend/app/main.py`; storage is `backend/app/store.py`;
  sign-in and roles are `backend/app/auth.py`; exports are `backend/app/exports.py`.
- Ports: backend 8711, page 5711 (`.env.example`, `frontend/ports.js`).
- Rules from the conventions note that the code holds: a missing required input stops the run and is never read as
  0; no value is borrowed from a neighboring class; no rounding inside a chain of calculations; results are
  add-only; the hand-off file never carries a rate or cost; Creator and Reader exports carry no cost.
- Real rates, costs, workbooks and orders never enter this repository. The private check and its word list live
  outside it and run before a push; nothing from them is committed, printed or quoted here. `scripts/prepush_scan.py`
  scans the staged files, the commits since the base, the branch name and the pull request text against the word list
  named by `THREAD_PRIVATE_WORDS` (README › *The pre-push scan*); it fails when the list is missing or empty and masks
  any listed word in what it prints.

## Commands

From a fresh clone (README › *Install*):

```sh
cd backend && uv venv .venv && uv pip install --python .venv/bin/python -r requirements-dev.txt
cd ../frontend && npm ci && npm run test:browser-install
```

Run: `cd frontend && npm run build && npm run backend` (http://127.0.0.1:8711); `npm run dev` for the page on 5711.
Team mode: `THREAD_MODE=team`, first Admin with `cd backend && .venv/bin/python -m app.cli create-admin <name>`.
Database: `backend/data/thread.sqlite`, or the file `THREAD_DB` names.

Check command, the same as CI:

```sh
cd backend && .venv/bin/python -m pytest
cd frontend && npm run typecheck && npm test && npm run build && npm run test:e2e
```

Before the first push of a pull request, with the private word list on hand:

```sh
THREAD_PRIVATE_WORDS=<private word list> backend/.venv/bin/python scripts/prepush_scan.py \
  --base origin/main --pr-text <pull request text file>
```

CI is `.github/workflows/ci.yml`. It installs the backend with pip into `backend/.venv` from the same pinned files; it runs the backend tests, the page's typecheck, unit tests, build and browser tests, and the
owner-decisions step below.

CI is per app: this template ships no workflow. Each app adds its own GitHub Actions workflow, which runs the check
command and the step below, with its first push; the branch rule on `main` then requires the check that workflow
reports. Changing the workflow changes CI: ask the owner first.

The step that fails while an owner decision is open (*Rules*). The workflow runs on `pull_request` with `types:
[opened, edited, synchronize, reopened]`, so ticking a line in the pull request body reruns it. It counts every
task-list form GitHub draws as a box (`-`, `*`, `+` or numbered, indented or quoted) and skips fenced code:

```yaml
- name: Owner decisions closed
  if: github.event_name == 'pull_request'
  env:
    BODY: ${{ github.event.pull_request.body }}
  run: |
    grep -q '^## Decisions for the owner' <<< "$BODY" || { echo "no Decisions for the owner section"; exit 1; }
    open=$(printf '%s\n' "$BODY" | awk '/^[[:space:]]*(```|~~~)/{c=!c;next} c{next}
      /^## Decisions for the owner/{f=1;next} /^##? /{f=0}
      f && /^[[:space:]]*(>[[:space:]]*)*([-*+]|[0-9]+[.)])[[:space:]]+\[ \]/' | wc -l)
    test "$open" -eq 0 || { echo "$open owner decision(s) open"; exit 1; }
```

## Known traps

One entry per guardian: what goes wrong, why, the correct pattern, and the guardian's name.

None yet.
