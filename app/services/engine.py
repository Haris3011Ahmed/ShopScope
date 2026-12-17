"""Runs ssengine, ShopScope's C++ engine (sources in app/engine/).

The binary is built at deploy time by scripts/build_engine.sh. It is never
compiled at runtime: Vercel functions have no compiler and a read-only disk.
Every module reads input files and writes output files in a temporary folder.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parents[1] / "engine"
EXIT_OK, EXIT_VALIDATION_FAILED = 0, 1


class EngineUnavailableError(RuntimeError):
    """The engine binary is missing or crashed."""


@dataclass
class EngineResult:
    code: int
    output: str
    errors: list[str]


def engine_path() -> Path:
    override = os.getenv("SSENGINE_PATH")
    if override:
        return Path(override)
    return ENGINE_DIR / ("ssengine.exe" if os.name == "nt" else "ssengine")


def run(module: str, *args: str, input_name: str, input_bytes: bytes, with_errors: bool = True,
        timeout: int = 60) -> EngineResult:
    """Write the input file, run one engine module, and read back its output files.

    The engine is called as: ssengine <module> [args...] <input> <output> [<errors>]
    """
    binary = engine_path()
    if not binary.exists():
        raise EngineUnavailableError(
            "The ShopScope engine is not built. Run scripts/build_engine.sh (or build_engine.bat on Windows).")
    with tempfile.TemporaryDirectory(prefix="ssengine-") as folder:
        folder = Path(folder)
        source, output, errors = folder / input_name, folder / "output.tsv", folder / "errors.txt"
        source.write_bytes(input_bytes)
        command = [str(binary), module, *args, str(source), str(output)]
        if with_errors:
            command.append(str(errors))
        try:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise EngineUnavailableError(f"The ShopScope engine could not run ({exc}).") from None
        if completed.returncode not in (EXIT_OK, EXIT_VALIDATION_FAILED):
            detail = completed.stderr.strip() or f"exit code {completed.returncode}"
            raise EngineUnavailableError(f"The ShopScope engine failed: {detail}")
        error_lines = []
        if with_errors and errors.exists():
            error_lines = [line for line in errors.read_text(encoding="utf-8").splitlines() if line.strip()]
        if completed.returncode == EXIT_VALIDATION_FAILED and not error_lines:
            error_lines = [completed.stderr.strip() or "The engine rejected its input."]
        text = output.read_text(encoding="utf-8") if output.exists() else ""
        return EngineResult(completed.returncode, text, error_lines)


def tsv_rows(text: str) -> list[list[str]]:
    return [line.split("\t") for line in text.splitlines() if line]
