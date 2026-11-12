"""The copied DeepSWE verifier must retain pytest's collection option."""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from inspect_swallow.deep_swe.pytest_options import add_collection_option_to_test_script


def test_inline_override_keeps_collection_option_when_shell_runs() -> None:
    original = (
        b'#!/bin/bash\n'
        b'PYTEST_ADDOPTS="-p no:cacheprovider --junitxml=base.xml" '
        b"bash -c 'printf %s \"$PYTEST_ADDOPTS\"'\n"
    )
    adjusted = add_collection_option_to_test_script(original)
    env = {**os.environ, "PYTEST_ADDOPTS": "--continue-on-collection-errors"}

    def run(script: bytes) -> str:
        return subprocess.run(
            ["bash", "-c", script.decode()],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    assert run(original) == "-p no:cacheprovider --junitxml=base.xml"
    assert run(adjusted) == (
        "--continue-on-collection-errors -p no:cacheprovider "
        "--junitxml=base.xml"
    )
    assert add_collection_option_to_test_script(adjusted) == adjusted
    assert add_collection_option_to_test_script(b"python -m pytest tests/\n") == (
        b"python -m pytest tests/\n"
    )


def test_pytest_runs_collected_tests_after_another_file_fails_collection(
    tmp_path: Path,
) -> None:
    (tmp_path / "test_good.py").write_text("def test_good():\n    assert True\n")
    (tmp_path / "test_bad.py").write_text("import nonexistent_deepswe_test_module\n")
    env = {**os.environ, "PYTEST_ADDOPTS": "--continue-on-collection-errors"}

    def run(script: bytes, report: Path) -> int:
        result = subprocess.run(
            ["bash", "-c", script.decode()],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert report.exists(), result.stdout + result.stderr
        return len(ET.parse(report).getroot().findall(".//testcase"))

    original = (
        f'PYTEST_ADDOPTS="--junitxml={tmp_path / "original.xml"}" '
        f'{sys.executable} -m pytest -q test_bad.py test_good.py\n'
    ).encode()
    adjusted = (
        f'PYTEST_ADDOPTS="--junitxml={tmp_path / "adjusted.xml"}" '
        f'{sys.executable} -m pytest -q test_bad.py test_good.py\n'
    ).encode()
    assert run(original, tmp_path / "original.xml") == 1
    assert run(add_collection_option_to_test_script(adjusted), tmp_path / "adjusted.xml") == 2
