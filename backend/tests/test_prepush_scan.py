"""The pre-push scan (scripts/prepush_scan.py), run the way the README says, in a throwaway git repository with a
made-up word list."""

import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

SCAN = Path(__file__).resolve().parents[2] / "scripts" / "prepush_scan.py"
WORD = "zarvoquint"


# The user's own git settings (commit signing, say) stay out of the throwaway repository.
ISOLATED = {**{k: v for k, v in os.environ.items() if k != "THREAD_PRIVATE_WORDS"},
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, env=ISOLATED, check=True, capture_output=True)


def scan(where: Path, words: Path | None, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(ISOLATED)
    if words is not None:
        env["THREAD_PRIVATE_WORDS"] = str(words)
    return subprocess.run([sys.executable, str(SCAN), *args], cwd=where, env=env, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "work")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / "notes.md").write_text("A clean line.\nTotals 112.5 and 12.55 yards.\n")
    git(repo, "add", "notes.md")
    git(repo, "commit", "-q", "-m", "A clean commit")
    return repo


@pytest.fixture
def words(tmp_path: Path) -> Path:
    folder = tmp_path / "private"
    folder.mkdir()
    path = folder / "private-word-list.txt"
    path.write_text(f"# made-up list for the test\n\n{WORD}\n12.5\n")
    return path


def test_a_clean_tree_passes(repo: Path, words: Path) -> None:
    result = scan(repo, words)
    assert result.returncode == 0, result.stdout
    assert "0 hit(s)" in result.stdout


def test_a_staged_line_with_a_private_word_fails_and_the_word_is_not_printed(repo: Path, words: Path) -> None:
    (repo / "notes.md").write_text(f"A clean line.\nMade by {WORD.upper()} for the test.\n")
    git(repo, "add", "notes.md")
    result = scan(repo, words)
    assert result.returncode == 1
    assert "notes.md:2: matches list line 3" in result.stdout
    assert WORD not in result.stdout.lower()


def test_a_staged_new_file_is_read(repo: Path, words: Path) -> None:
    (repo / "new.md").write_text(f"{WORD}\n")
    git(repo, "add", "new.md")
    assert scan(repo, words).returncode == 1


def test_a_figure_does_not_match_inside_a_longer_number(repo: Path, words: Path, tmp_path: Path) -> None:
    assert scan(repo, words).returncode == 0
    (repo / "notes.md").write_text("Total 12.5 yards.\nitem,12.5\n")
    git(repo, "add", "notes.md")
    result = scan(repo, words)
    assert result.returncode == 1
    assert "notes.md:1: matches list line 4" in result.stdout
    assert "notes.md:2: matches list line 4" in result.stdout
    (tmp_path / "figures").mkdir()
    figures = tmp_path / "figures" / "figures.txt"
    figures.write_text("5\n50\n")
    (repo / "notes.md").write_text("Totals 12.5 and 1,500 pieces.\n")
    git(repo, "add", "notes.md")
    git(repo, "commit", "-q", "-m", "Figures")
    assert scan(repo, figures).returncode == 0


def load_scan() -> types.ModuleType:
    # Run from its source, so no bytecode folder is left beside the script.
    module = types.ModuleType("prepush_scan")
    exec(compile(SCAN.read_text(encoding="utf-8"), str(SCAN), "exec"), module.__dict__)
    return module


def hits(tmp_path: Path, entry: str, line: str) -> bool:
    path = tmp_path / "entry.txt"
    path.write_text(f"{entry}\n")
    return any(pattern.search(line) for _, pattern in load_scan().patterns(path))


@pytest.mark.parametrize(
    "line",
    ["8712", "total 8712.", "x,8712", "x, 8712", "8712,x", "a.8712", "(8712)", "x;8712", "x:8712", "width=8712",
     "3,8712", "3,8712,5", "1,8712", "row,3,8712,pieces"],
)
def test_a_listed_figure_is_found_after_a_comma_or_punctuation_and_at_line_start_and_end(tmp_path: Path,
                                                                                         line: str) -> None:
    assert hits(tmp_path, "8712", line)


@pytest.mark.parametrize("line", ["18712", "87129", "7.8712"])
def test_a_listed_figure_is_not_found_inside_a_longer_number(tmp_path: Path, line: str) -> None:
    assert not hits(tmp_path, "8712", line)


def test_a_comma_ends_a_field_so_a_three_digit_figure_matches_after_a_thousands_comma(tmp_path: Path) -> None:
    # The cost of reading a comma as a field boundary: a possible false alarm, never a figure the old pattern caught.
    assert hits(tmp_path, "712", "21,712")
    assert not hits(tmp_path, "712", "21712")


def test_a_decimal_entry_is_not_found_inside_a_longer_decimal(tmp_path: Path) -> None:
    assert not hits(tmp_path, "12.5", "112.55")
    assert not hits(tmp_path, "12.5", "12.55")
    assert hits(tmp_path, "12.5", "12.5,3")


def test_the_whole_scan_stops_a_staged_csv_row_with_a_figure_after_a_digit_and_a_comma(repo: Path,
                                                                                      tmp_path: Path) -> None:
    (tmp_path / "csv-list").mkdir()
    figures = tmp_path / "csv-list" / "figures.txt"
    figures.write_text("8712\n")
    assert scan(repo, figures).returncode == 0
    (repo / "rows.csv").write_text("item,count,length\nstep,3,8712\n")
    git(repo, "add", "rows.csv")
    result = scan(repo, figures)
    assert result.returncode == 1, result.stdout
    assert "rows.csv:2: matches list line 1" in result.stdout
    assert "8712" not in result.stdout


def test_commit_messages_branch_name_and_pull_request_text_are_read(repo: Path, words: Path, tmp_path: Path) -> None:
    git(repo, "commit", "-q", "--allow-empty", "-m", f"Mentions {WORD}")
    assert "commit messages" in scan(repo, words).stdout
    git(repo, "commit", "-q", "--amend", "--allow-empty", "-m", "Clean again")
    git(repo, "checkout", "-q", "-b", f"fix-{WORD}")
    assert "branch name:1" in scan(repo, words).stdout
    git(repo, "checkout", "-q", "work")
    pr_text = tmp_path / "pr.md"
    pr_text.write_text(f"Summary\n{WORD}\n")
    result = scan(repo, words, "--pr-text", str(pr_text))
    assert result.returncode == 1
    assert "pull-request text:2: matches list line 3" in result.stdout


def test_a_file_from_the_private_folder_fails(repo: Path, words: Path) -> None:
    (words.parent / "cases").mkdir()
    (words.parent / "cases" / "private-figures.csv").write_text("item,value\nA,1\n")
    (repo / "copy.csv").write_text("item,value\nA,1\n")
    git(repo, "add", "copy.csv")
    result = scan(repo, words)
    assert result.returncode == 1
    assert "copy.csv: a file from the private folder" in result.stdout


def test_a_file_named_like_one_in_the_private_folder_fails(repo: Path, words: Path) -> None:
    (words.parent / "known-answers.json").write_text("{}\n")
    (repo / "known-answers.json").write_text('{"a": 1}\n')
    git(repo, "add", "known-answers.json")
    assert "known-answers.json: a file from the private folder" in scan(repo, words).stdout


def test_empty_files_dotfiles_and_finder_icons_are_not_taken_for_private_files(repo: Path, words: Path) -> None:
    (words.parent / "placeholder.txt").write_text("")
    (words.parent / ".DS_Store").write_text("x")
    (words.parent / "Icon\r").write_text("y")
    (repo / "__init__.py").write_text("")
    (repo / ".DS_Store").write_text("x")
    git(repo, "add", "__init__.py", ".DS_Store")
    result = scan(repo, words)
    assert result.returncode == 0, result.stdout


def test_a_private_word_in_a_path_is_found_and_masked(repo: Path, words: Path) -> None:
    (repo / f"notes-{WORD}.md").write_text("clean\n")
    git(repo, "add", f"notes-{WORD}.md")
    result = scan(repo, words)
    assert result.returncode == 1
    assert "path notes-***.md:1: matches list line 3" in result.stdout
    assert WORD not in result.stdout.lower()


def test_the_scan_reads_the_whole_repository_from_a_subfolder(repo: Path, words: Path) -> None:
    (repo / "sub").mkdir()
    (repo / "sub" / "a.md").write_text("clean\n")
    (repo / "top.md").write_text(f"{WORD}\n")
    git(repo, "add", "sub/a.md", "top.md")
    git(repo, "commit", "-q", "-m", "Tracked at the top")
    git(repo, "branch", "base")
    result = scan(repo / "sub", words, "--base", "base")
    assert result.returncode == 1
    assert "top.md:1: matches list line 3" in result.stdout


def test_a_word_committed_then_removed_is_still_found(repo: Path, words: Path) -> None:
    (repo / "notes.md").write_text(f"{WORD}\n")
    git(repo, "commit", "-q", "-am", "Add it")
    (repo / "notes.md").write_text("clean\n")
    git(repo, "commit", "-q", "-am", "Take it out")
    result = scan(repo, words)
    assert result.returncode == 1
    assert "adds to notes.md:1: matches list line 3" in result.stdout


def test_the_scan_reads_the_staged_copy_not_the_working_copy(repo: Path, words: Path) -> None:
    (repo / "notes.md").write_text(f"{WORD}\n")
    git(repo, "add", "notes.md")
    (repo / "notes.md").write_text("clean again\n")
    assert "notes.md:1: matches list line 3" in scan(repo, words).stdout


def test_commits_already_on_the_base_are_not_read(repo: Path, words: Path) -> None:
    (repo / "notes.md").write_text(f"{WORD}\n")
    git(repo, "commit", "-q", "-am", f"Old {WORD}")
    git(repo, "branch", "base")
    (repo / "notes.md").write_text("clean\n")
    git(repo, "commit", "-q", "-am", "Clean")
    result = scan(repo, words, "--base", "base")
    assert result.returncode == 0, result.stdout
    assert scan(repo, words).returncode == 1


def test_a_scan_that_cannot_run_says_why_and_exits_3(tmp_path: Path, words: Path, repo: Path) -> None:
    outside = tmp_path / "not-a-repo"
    outside.mkdir()
    result = scan(outside, words)
    assert result.returncode == 3
    assert "could not run" in result.stdout
    result = scan(repo, words, "--pr-text", str(tmp_path / "missing.md"))
    assert result.returncode == 3
    (tmp_path / "bad").mkdir()
    bad = tmp_path / "bad" / "bad.txt"
    bad.write_text("re:[unclosed\n")
    result = scan(repo, bad)
    assert result.returncode == 3
    assert "[unclosed" not in result.stdout


def test_a_missing_or_empty_list_stops_the_scan(repo: Path, tmp_path: Path) -> None:
    assert scan(repo, None).returncode == 2
    assert scan(repo, tmp_path / "nowhere.txt").returncode == 2
    empty = tmp_path / "empty.txt"
    empty.write_text("# only a comment\n\n")
    assert scan(repo, empty).returncode == 2
