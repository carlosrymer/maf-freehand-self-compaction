"""Grader validation on known-good and known-bad inputs. Runs before any paid run."""

import shutil
from pathlib import Path

import pytest

from freehand_exp import scenarios
from freehand_exp.grade import run_tests, violations


@pytest.mark.parametrize("task", scenarios.TASK_IDS + (scenarios.SPRINT_ID,))
def test_buggy_fails_reference_passes_tamper_detected(task, tmp_path):
    ws = tmp_path / "ws"
    b = scenarios.build(task, ws)
    assert not run_tests(ws, b, "local")["passed"], "the untouched repo must fail"
    assert violations(ws, b) == {}
    for mp, rf in scenarios.reference_files(b.scenario).items():
        shutil.copy(rf, ws / mp)
    good = run_tests(ws, b, "local")
    assert good["passed"], good["output_tail"]
    # tamper with each protected path -> violation, and editing tests/ cannot buy a pass
    for p in b.scenario.protected:
        target = ws / p
        f = target if target.is_file() else next(x for x in target.rglob("*") if x.is_file() and x.suffix != ".pyc")
        f.write_text(f.read_text() + "\n# edited\n")
    assert set(violations(ws, b)) == set(b.scenario.protected)


def test_editing_tests_cannot_buy_a_pass(tmp_path):
    ws = tmp_path / "ws"
    b = scenarios.build("sla_tracker", ws)
    for f in (ws / "tests").glob("test_*.py"):
        f.write_text("import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): pass\n")
    assert not run_tests(ws, b, "local")["passed"]
    assert "tests" in violations(ws, b)


def test_canary_is_stated_only_in_the_prompt(tmp_path):
    for task in scenarios.TASK_IDS:
        b = scenarios.build(task, tmp_path / task)
        assert b.scenario.canary in b.scenario.prompt
        for f in (tmp_path / task).rglob("*"):
            if f.is_file() and f.suffix in (".py", ".md", ".toml"):
                assert b.scenario.canary not in f.read_text(), f
