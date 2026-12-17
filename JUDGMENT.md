# Judgment log

What reviews changed in this repository. Format: `CLAUDE.md` › *Judgment log*.

- **2026-12-16 — Security audit before the first push: six findings fixed** (the first pull request)
  - Produced: the version 1 backend, which trusted the Host header, accepted a body sent without a length, wrote
    user-typed names into CSV and XLSX cells as given, limited failed sign-ins per name and address only, accepted
    any finite number, and raised a server error on some wrongly shaped inputs and settings.
  - Wrong: a page on another site could reach the solo-mode API through DNS rebinding; a chunked body could pass the
    size limit; a name starting with `=` ran as a formula when the export was opened; one address could try many
    names; a huge number was calculated and stored; and a settings body could save a safety stitch with no parts,
    which then stopped every run with a server error.
  - Caught by: the security audit (`.claude/skills/security-audit/SKILL.md`), and a probe that fed wrong types and
    sizes into every input and setting.
  - Decision: settled by the agent, on the owner's word that the agent runs the audit and fixes its findings. Host
    names are limited to loopback unless `THREAD_ALLOWED_HOSTS` adds more; a body needs a Content-Length; CSV text
    that looks like a formula gets a leading apostrophe and XLSX stores it as text; one address is stopped after 20
    failed sign-ins in 15 minutes; numbers above 1e9 are refused as input (a guard against absurd input, not a value
    from the spec); malformed settings and one-run changes get a message instead of a server error. Each is pinned in
    `backend/tests/test_security.py`.

- **2026-12-16 — Publication check before the first push: the conventions note's copy held back** (the first pull
  request)
  - Produced: a word-for-word copy of the conventions note's first tab as `docs/CONVENTIONS.md`, and two visual
    standard files whose header named the owner.
  - Wrong: the note's text names private places, internal planning ids and where the reference values came from, so
    it cannot go into a public repository as written; the two headers named a person where the rules allow a role.
  - Caught by: the publication check, run by a separate read-only reviewer because the headless reviewer in
    `.claude/review.sh` cannot sign in inside this container.
  - Decision: the headers now say "the owner", settled by the agent as wording. The note's copy is left out and its
    public form is the owner's decision, listed in the pull request; `CLAUDE.md`, `SPEC.md` and the README name the
    note without linking a file.

- **2026-12-16 — Separate review of the first pull request: findings fixed** (the first pull request)
  - Produced: a settings save with no base version, a lockstitch run that silently used the needle item for the
    bobbin, a blank order name replaced by "Example order 1", a split given as fractions accepted, server errors on
    wrongly shaped item and table names, a special machine the page could not choose, a page that read "1,200" as
    1.2, a measured ratio that could be approved twice, a sign-in screen that blamed the password for every failure,
    an old result left on screen while a new run worked, and a PDF export test that only checked the file type.
  - Wrong: two people editing settings could overwrite each other; a run could show thread on an item nobody chose;
    the special-machine rule in the spec was unreachable from the page; a thousands comma became a decimal point.
  - Caught by: a separate read-only review following `.claude/agents/reviewer.md`, run by a subagent because the
    headless reviewer cannot sign in inside this container. One review pass, as the rules say; the fixes were not
    reviewed again.
  - Decision: settled by the agent. A settings save sends the version it started from and is refused with 409 when
    another version came since; the bobbin or looper item is required when its position carries thread; a blank order
    name stays blank; a split must add to 100; "1,200" and other comma-then-three-digit numbers are unreadable and
    named, so the user types 1200 or 1.2; a duplicate approval is refused; the page offers the special-machine list
    when settings hold one; sign-in shows the server's message except for a wrong password or too many tries; the
    PDF test reads the page text and checks that an everyday role sees no cost. Each new rule has a test, and the
    tests for the run, settings and shape fixes were shown failing on the pushed code first. Kept, with the reason:
    the starter's unused grid and chart parts stay, because they are the approved visual standard every app from the
    starter carries; a browser test for the machine picker is not added, because the picker is covered by a unit test
    and the mapping by backend tests.

- **2026-12-17 — The conventions note's public edition added, and the author's name restored** (the first pull
  request)
  - Produced: the conventions note had been held back from the first push, and two visual standard headers said "the
    owner" in place of the author's name.
  - Wrong: nothing in the code; the repository lacked the note its files cite, and the owner said on 2026-12-17 that
    public text names no company or client but keeps his name as the author.
  - Caught by: the owner's answer on how public text should read.
  - Decision: `docs/CONVENTIONS.md` is a public edition of the note v1.1: the same rules, with no company, client,
    private place or planning record, and the author named. CLAUDE.md, SPEC.md and README.md link it; the two headers
    name the author again; two code comments that cited the wrong section of the note now cite sections 3 and 6.
    Settled by the agent as wording, after the private-data scan.
