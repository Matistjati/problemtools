import os
import threading
from pathlib import Path

import pytest

from problemtools import problem2html, problem2pdf
from problemtools.checks import check_statements
from problemtools.model import Problem, load_problem
from tests.conftest import RecordingDiagnostics, example_directory


def _load(name: str) -> Problem:
    return load_problem(example_directory(name), RecordingDiagnostics())


def _check(problem: Problem, work_dir: Path, diag: RecordingDiagnostics) -> None:
    check_statements(problem.statements, problem.metadata, problem.format_version, problem.files, work_dir, diag)


def test_statements_render(tmp_path: Path, diag: RecordingDiagnostics) -> None:
    _check(_load('oddecho'), tmp_path, diag)
    assert diag.messages == []
    # Each statement gets its own directory, so that they don't overwrite each other
    assert {path.parent.name for path in tmp_path.glob('html/*/index.html')} == {'problem.en.tex', 'problem.sv.md'}


@pytest.mark.skipif((os.cpu_count() or 1) < 2, reason='needs multiple cores')
def test_pdfs_render_in_parallel(tmp_path: Path, diag: RecordingDiagnostics, monkeypatch: pytest.MonkeyPatch) -> None:
    barrier = threading.Barrier(2, timeout=10)  # Only passable if both languages render at the same time

    def convert(options: object, file: Path) -> bool:
        barrier.wait()
        return True

    monkeypatch.setattr(problem2pdf, 'convert', convert)
    monkeypatch.setattr(problem2html, 'convert', lambda *args: None)
    _check(_load('hello'), tmp_path, diag)
    assert diag.messages == []


def test_render_errors_are_reported(tmp_path: Path, diag: RecordingDiagnostics, monkeypatch: pytest.MonkeyPatch) -> None:
    def convert(options: object, file: Path) -> bool:
        if '.sv.' in file.name:
            raise RuntimeError('some failure')
        return False

    monkeypatch.setattr(problem2pdf, 'convert', convert)
    monkeypatch.setattr(problem2html, 'convert', lambda *args: None)
    _check(_load('hello'), tmp_path, diag)
    errors = sorted(message for _, message in diag.messages)
    assert len(errors) == 2
    assert 'Could not compile problem statement for language "en"' in errors[0]
    assert 'some failure' in errors[1]
