import os
import subprocess
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Timer

import pytest

from problemtools.languages import Language
from problemtools.model.includes import LanguageIncludes
from problemtools.model.paths import relpath
from problemtools.model.program_files import ProgramFile, ProgramFiles
from problemtools.run import BuildRun, Program, SourceCode

NAME = 'fft.py'


def _source_code(output: str) -> Program:
    language = Language(
        'python',
        {
            'name': 'Python',
            'priority': 1,
            'files': '*.py',
            'compile': 'python3 -m py_compile "{mainfile}"',
            'run': 'python3 "{mainfile}"',
        },
    )
    source = ProgramFile(relpath(Path(NAME)), f'print("{output}")'.encode(), False)
    return SourceCode(NAME, ProgramFiles([source]), language, LanguageIncludes())


def _build_run(output: str) -> Program:
    build = f'#!/bin/sh\nprintf "#!/bin/sh\\necho {output}\\n" > run\nchmod +x run\n'
    return BuildRun(NAME, ProgramFiles([ProgramFile(relpath(Path('build')), build.encode(), True)]))


@pytest.mark.parametrize('make_program', [_source_code, _build_run])
def test_concurrent_compiles_with_same_name(
    make_program: Callable[[str], Program], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Programs sharing a name, e.g., accepted/fft.py and wrong_answer/fft.py, get separate build directories."""
    outputs = ['accepted', 'wrong_answer']
    programs = [make_program(output) for output in outputs]

    # Make both threads reach the creation of the build directory before either gets to create it
    barrier = Barrier(2, timeout=10)
    mkdir = Path.mkdir

    def synchronized_mkdir(self: Path, mode: int = 0o777, parents: bool = False, exist_ok: bool = False) -> None:
        if self == tmp_path / NAME and not exist_ok:
            barrier.wait()
        mkdir(self, mode, parents, exist_ok)

    monkeypatch.setattr(Path, 'mkdir', synchronized_mkdir)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda program: program.compile(tmp_path), programs))

    for result, output in zip(results, outputs, strict=True):
        assert result.executable is not None, result.errmsg
        assert subprocess.check_output(result.executable.get_runcmd(), text=True).strip() == output


def test_build_script_temporarily_busy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """If another thread forks while we write the build script, the child briefly keeps it open for writing."""
    materialize = ProgramFiles.materialize

    def materialize_and_keep_open(self: ProgramFiles, dest: Path) -> None:
        materialize(self, dest)
        fd = os.open(dest / 'build', os.O_WRONLY)
        Timer(0.1, os.close, [fd]).start()

    monkeypatch.setattr(ProgramFiles, 'materialize', materialize_and_keep_open)
    result = _build_run('ok').compile(tmp_path)
    assert result.executable is not None, result.errmsg
