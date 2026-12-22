"""Pre-push private-data scan.

Looks for private words and figures in what a push publishes: the staged copy of every file git tracks or has staged,
their paths, the lines the commits from --base to HEAD add (so a word added and later removed is still found), the
commit messages, the branch name and, optionally, the pull-request text. It also stops a push that carries a file
from the private folder (the folder that holds the word list, its subfolders included), found by its name or its
content. The word list is private and is not in this repository; give its path in THREAD_PRIVATE_WORDS. Run it from
anywhere in the repository:

    THREAD_PRIVATE_WORDS=/path/outside/the/repo/words.txt backend/.venv/bin/python scripts/prepush_scan.py \
        [--base origin/main] [--pr-text <file>]

The list holds one entry per line; blank lines and lines starting with # are skipped. An entry is matched without
regard to case. An entry that starts with a digit or a symbol must not touch another digit on either side, nor follow
a digit and a decimal point, so "12.5" does not match inside "112.55" or "12.55", and "8712" not inside "7.8712". A
comma always ends a field, so on either side of one it matches, also right after a digit, as in a CSV row ("3,8712",
"3,8712,5") or "item,12.5". The cost is false alarms: an entry whose first group is three digits ("500", "500.5")
also matches after a thousands comma ("1,500", "1,500.5"), any entry matches after a decimal comma ("8712" in
"3,8712" written for 3.8712), and a whole-number entry matches before a decimal point ("500" in "500.25"). Each stops a push that may be clean; the scan finds everything it found before this
rule. A line starting with "re:" is a Python regular expression. When --base does not exist (no remote yet), every
commit on HEAD is read.

Each hit is printed as its place (file and line, commit, branch name) and the list's line number; any list word in a
place's name is masked, so the output never shows a listed word. Exit code 0 when clean, 1 on a hit, 2 when the list
is missing or empty, 3 when the scan could not run (its cause is printed without any list content).
"""

import argparse
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

SKIPPED_IN_FOLDER = {"Icon\r"}


def git(root: Path | None, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def patterns(path: Path) -> list[tuple[int, re.Pattern]]:
    found = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.startswith("re:"):
            found.append((number, re.compile(entry[3:], re.IGNORECASE)))
        elif entry[0].isalnum() and not entry[0].isdigit():
            found.append((number, re.compile(re.escape(entry), re.IGNORECASE)))
        else:
            found.append((number, re.compile(r"(?<!\d)(?<!\d\.)" + re.escape(entry) + r"(?!\d)", re.IGNORECASE)))
    return found


def private_files(folder: Path) -> tuple[set[str], set[str]]:
    """Names and content hashes of the files in the private folder, skipping empty files, dotfiles and Finder icons."""
    names, hashes = set(), set()
    for path in folder.rglob("*"):
        if not path.is_file() or path.name.startswith(".") or path.name in SKIPPED_IN_FOLDER:
            continue
        data = path.read_bytes()
        if data:
            names.add(path.name)
            hashes.add(hashlib.sha256(data).hexdigest())
    return names, hashes


def staged_blobs(root: Path, names: list[str]) -> dict[str, bytes]:
    """The staged (index) copy of each file, read in one git call."""
    request = "".join(f":{name}\n" for name in names).encode("utf-8")
    out = subprocess.run(["git", "cat-file", "--batch"], cwd=root, input=request, check=True, capture_output=True).stdout
    blobs, at = {}, 0
    for name in names:
        end = out.index(b"\n", at)
        header = out[at:end].decode("utf-8", "replace").split()
        at = end + 1
        if len(header) == 3 and header[1] == "blob":
            size = int(header[2])
            blobs[name] = out[at:at + size]
            at += size + 1
    return blobs


def decode(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def added_lines(root: Path, rev_range: str) -> list[tuple[str, str]]:
    """The lines each commit in the range adds, labelled by commit and file."""
    texts: list[tuple[str, str]] = []
    log = git(root, "log", "-p", "--no-color", "--no-ext-diff", "--format=commit %h", rev_range)
    commit, path, lines = "", "", []
    for line in log.splitlines() + ["commit end"]:
        if line.startswith("commit ") or line.startswith("+++ "):
            if lines:
                texts.append((f"commit {commit} adds to {path}", "\n".join(lines)))
            lines = []
            if line.startswith("commit "):
                commit = line[7:]
            else:
                path = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+"):
            lines.append(line[1:])
    return texts


def scan(args: argparse.Namespace) -> int:
    where = os.environ.get("THREAD_PRIVATE_WORDS")
    if not where or not Path(where).is_file():
        print("Set THREAD_PRIVATE_WORDS to the private word list (kept outside this repository).")
        return 2
    words = patterns(Path(where))
    if not words:
        print("The private word list is empty.")
        return 2
    folder_names, folder_hashes = private_files(Path(where).resolve().parent)

    root = Path(git(None, "rev-parse", "--show-toplevel").strip())
    files = set(git(root, "ls-files", "-z").split("\0")) | set(git(root, "diff", "--cached", "--name-only", "-z").split("\0"))
    names = sorted(f for f in files if f)
    blobs = staged_blobs(root, names)
    texts: list[tuple[str, str]] = []
    from_folder: list[str] = []
    for name in names:
        texts.append(("path " + name, name))
        data = blobs.get(name)
        if data is None:
            continue
        if data and (Path(name).name in folder_names or hashlib.sha256(data).hexdigest() in folder_hashes):
            from_folder.append(name)
        texts.append((name, decode(data)))
    texts.append(("branch name", git(root, "branch", "--show-current")))
    has_base = subprocess.run(["git", "rev-parse", "--verify", "-q", args.base], cwd=root,
                              capture_output=True).returncode == 0
    rev_range = f"{args.base}..HEAD" if has_base else "HEAD"
    texts.append(("commit messages", git(root, "log", "--format=%B", rev_range)))
    texts += added_lines(root, rev_range)
    if args.pr_text:
        texts.append(("pull-request text", Path(args.pr_text).read_text(encoding="utf-8")))

    def masked(label: str) -> str:
        for _, pattern in words:
            label = pattern.sub("***", label)
        return label

    hits = 0
    for name in from_folder:
        hits += 1
        print(f"{masked(name)}: a file from the private folder")
    for label, text in texts:
        for line_number, line in enumerate(text.splitlines(), 1):
            for list_line, pattern in words:
                if pattern.search(line):
                    hits += 1
                    print(f"{masked(label)}:{line_number}: matches list line {list_line}")
    print(f"{hits} hit(s) in {len(texts)} texts against {len(words)} list entries.")
    return 1 if hits else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--pr-text")
    args = parser.parse_args()
    try:
        return scan(args)
    except subprocess.CalledProcessError as error:
        print(f"The scan could not run: git {error.cmd[1]} failed (exit {error.returncode}).")
    except re.error as error:
        print(f"The scan could not run: a re: entry on the list is not a valid expression ({error.msg}).")
    except (OSError, UnicodeDecodeError) as error:
        print(f"The scan could not run: a file could not be read ({type(error).__name__}).")
    return 3


if __name__ == "__main__":
    sys.exit(main())
