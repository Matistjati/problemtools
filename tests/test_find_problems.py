from pathlib import Path

from problemtools.verifyproblem import find_problems


def _make_problem(path: Path) -> Path:
    path.mkdir(parents=True)
    (path / 'problem.yaml').touch()
    return path


def test_problem_package_is_only_itself(tmp_path: Path) -> None:
    problem = _make_problem(tmp_path / 'a')
    _make_problem(problem / 'attachments' / 'nested')
    assert find_problems(problem) == [problem]


def test_finds_problems_recursively_in_sorted_order(tmp_path: Path) -> None:
    c = _make_problem(tmp_path / 'c')
    b = _make_problem(tmp_path / 'contest' / 'day1' / 'b')
    a = _make_problem(tmp_path / 'a')
    (tmp_path / 'notaproblem').mkdir()
    assert find_problems(tmp_path) == [a, c, b]


def test_skips_hidden_directories_and_symlinks(tmp_path: Path) -> None:
    a = _make_problem(tmp_path / 'a')
    _make_problem(tmp_path / '.git' / 'hidden')
    (tmp_path / 'link').symlink_to(a, target_is_directory=True)
    assert find_problems(tmp_path) == [a]


def test_no_problems_returns_directory_itself(tmp_path: Path) -> None:
    assert find_problems(tmp_path) == [tmp_path]
    assert find_problems(tmp_path / 'missing') == [tmp_path / 'missing']
