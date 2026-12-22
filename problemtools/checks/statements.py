"""Checks for a problem package's statements."""

from __future__ import annotations

import os
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import problem2html, problem2pdf
from ..diagnostics import Diagnostics, pluralize
from ..formatversion import FormatVersion
from ..metadata import Metadata
from ..model import EntryKind, Files, Statements


def check_statements(
    statements: Statements,
    metadata: Metadata,
    format_version: FormatVersion,
    files: Files,
    work_dir: Path,
    diag: Diagnostics,
) -> None:
    """Run all checks on a problem's statements."""
    diag.msg(f'Checking problem statements in {pluralize(len(statements.by_language), "language")}')

    for path in files.listdir(files.root / 'data' / 'sample', EntryKind.FILE):
        if path.suffix != '.interaction':
            continue
        ifilename = path.relative_to(files.root)
        if not metadata.is_interactive() and not metadata.is_multi_pass():
            diag.error(f'Problem is not interactive, but there is an interaction sample {ifilename}')
        with open(path, 'r') as interaction:
            for i, line in enumerate(interaction):
                valid_new_pass = metadata.is_multi_pass() and line.strip() == '---'
                if len(line) == 0 or (line[0] != '<' and line[0] != '>' and not valid_new_pass):
                    diag.error(
                        f'Interaction {ifilename}: line {i + 1} does not start with < or > {"or ---" if metadata.is_multi_pass() else ""}'
                    )
                    break

    if not statements.by_language:
        if format_version is FormatVersion.LEGACY:
            allowed_statements = ', '.join(
                f'problem.{ext}, problem.<language>.{ext}' for ext in format_version.statement_extensions
            )
        else:
            allowed_statements = ', '.join(f'problem.<language>.{ext}' for ext in format_version.statement_extensions)

        diag.error(
            f'No problem statements found (expected file of one of following forms in directory {format_version.statement_directory}/: {allowed_statements})'
        )

    def _latex_heuristic(name: str) -> bool:
        return '\\' in name or '$' in name

    for lang, statement_files in statements.by_language.items():
        if len(statement_files) > 1:
            diag.error(
                f'Found multiple statements in the same language {lang}: {", ".join(file.name for file in statement_files)}'
            )

        if lang not in metadata.name:
            diag.error(f'No problem name given in language {lang}')
        elif not metadata.name[lang]:
            diag.error(f'Problem name in language {lang} is empty')
        elif not metadata.name[lang].strip():
            diag.error(f'Problem name in language {lang} contains only whitespace')
        elif format_version is FormatVersion.LEGACY and _latex_heuristic(metadata.name[lang]):
            diag.warning(f'Problem name in language {lang} looks like LaTeX. Consider using plainproblemname.')

    _check_rendering(statements, files.root, work_dir, diag)


def _check_rendering(statements: Statements, problem_root: Path, work_dir: Path, diag: Diagnostics) -> None:
    """Check that all statements can be rendered to both PDF and HTML."""
    to_render = [(lang, file) for lang, statement_files in statements.by_language.items() for file in statement_files]
    if not to_render:
        return

    # LaTeX is slow, but runs in a separate process per statement. Hence, always render PDFs in
    # parallel, regardless of the number of threads used for judging (nothing is being timed yet).
    diag.ttymsg(f'Compiling {pluralize(len(to_render), "statement")} to pdf...')
    with ThreadPoolExecutor(max_workers=min(len(to_render), os.cpu_count() or 1)) as executor:
        futures = [executor.submit(_render_pdf, lang, file, problem_root) for lang, file in to_render]
    pdf_errors = [future.result() for future in futures]

    # HTML has to be rendered sequentially, and not at the same time as the PDFs: plasTeX relies on
    # global state, and on changing the working directory. Luckily, it is fast.
    for (lang, file), pdf_error in zip(to_render, pdf_errors, strict=True):
        if pdf_error is not None:
            diag.error(pdf_error)
        diag.ttymsg(f'Compiling statement for language "{lang}" to html...')
        _check_html(lang, file, problem_root, work_dir / 'html' / file.name, diag)
    diag.ttymsg('')


def _render_pdf(lang: str, file: Path, problem_root: Path) -> str | None:
    """Render a statement to PDF, discarding the result. Returns an error message, or None on success."""
    try:
        options = problem2pdf.get_parser().parse_args([''])
        options.problem = problem_root
        options.language = lang
        options.nopdf = True
        options.quiet = True
        if problem2pdf.convert(options, file):
            return None
        return f'Could not compile problem statement for language "{lang}".  Run problem2pdf --language {lang} on the problem to diagnose.'
    except Exception as e:
        return f'Error raised when checking problem statement for language {lang}:\n{e}\n{traceback.format_exc()}'


def _check_html(lang: str, file: Path, problem_root: Path, dest_dir: Path, diag: Diagnostics) -> None:
    """Render a statement to HTML in dest_dir, reporting any problems to diag."""
    try:
        options = problem2html.get_parser().parse_args([''])
        options.problem = problem_root
        options.destdir = str(dest_dir)
        options.language = lang
        problem2html.convert(options, diag, file)
    except Exception as e:
        diag.error(
            f'Could not convert problem statement to html for language "{lang}".  Run problem2html --language {lang} on the problem to diagnose.\n{e}\n{traceback.format_exc()}'
        )
