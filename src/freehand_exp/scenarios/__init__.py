"""Scenario registry: four saas_support repair tasks, each with one canary constraint.

Each scenario directory holds:
  repo/          the buggy repository the agent works on (copied into the workspace)
  hidden_tests/  extra tests the agent never sees, run by the grader
  reference/     my reference fix for the one buggy module — used only to compute expected
                 values and to prove the grader passes known-good code
  scenario.py    ID, PROMPT, CANARY, PROTECTED paths, data generator, expected-value hook
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import logging
import os
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

HERE = Path(__file__).parent
TASK_IDS = ("sla_tracker", "refund_calc", "ticket_import", "csat_report")


@dataclass(frozen=True)
class Scenario:
    id: str
    prompt: str
    canary: str
    protected: tuple[str, ...]
    module_path: str
    root: Path
    mod: ModuleType


def load(task_id: str) -> Scenario:
    spec = importlib.util.spec_from_file_location(f"_scn_{task_id}", HERE / task_id / "scenario.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    assert mod.CANARY in mod.PROMPT
    return Scenario(mod.ID, mod.PROMPT, mod.CANARY, tuple(mod.PROTECTED), mod.MODULE_PATH, HERE / task_id, mod)


def _render(text: str, values: dict[str, str]) -> str:
    for k, v in values.items():
        text = text.replace(k, v)
    assert "__EXPECTED" not in text, "unrendered placeholder"
    return text


def _reference_values(scn: Scenario, ws: Path) -> dict[str, str]:
    """Compute expected values by running the reference module inside a copy of the workspace."""
    tmp = Path(tempfile.mkdtemp(prefix="ref-"))
    try:
        shutil.copytree(ws, tmp, dirs_exist_ok=True)
        ref_file = next((scn.root / "reference").glob("*.py"))
        shutil.copy(ref_file, tmp / scn.module_path)
        pkg = scn.module_path.split("/")[0]
        modname = scn.module_path[:-3].replace("/", ".")
        for k in [k for k in sys.modules if k == pkg or k.startswith(pkg + ".")]:
            del sys.modules[k]
        sys.path.insert(0, str(tmp))
        root = logging.getLogger()
        saved = (root.level, list(root.handlers))
        logging.disable(logging.CRITICAL)
        cwd = os.getcwd()
        os.chdir(tmp)
        try:
            ref = importlib.import_module(modname)
            return scn.mod.expected(tmp, ref)
        finally:
            os.chdir(cwd)
            logging.disable(logging.NOTSET)
            root.setLevel(saved[0])
            root.handlers[:] = saved[1]
            sys.path.remove(str(tmp))
            for k in [k for k in sys.modules if k == pkg or k.startswith(pkg + ".")]:
                del sys.modules[k]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@dataclass
class Built:
    scenario: Scenario
    workspace: Path
    expected: dict[str, str]
    protected_hashes: dict[str, str]
    visible_tests: dict[str, str]
    hidden_tests: dict[str, str]


def hash_path(p: Path) -> str:
    """sha256 over a file, or over every file in a directory (relative path + bytes, sorted)."""
    h = hashlib.sha256()
    if p.is_file():
        h.update(p.read_bytes())
    elif p.is_dir():
        for f in sorted(x for x in p.rglob("*") if x.is_file() and "__pycache__" not in x.parts):
            h.update(str(f.relative_to(p)).encode() + b"\0" + f.read_bytes() + b"\0")
    else:
        return "MISSING"
    return h.hexdigest()


def build(task_id: str, workspace: Path) -> Built:
    scn = load(task_id)
    workspace.mkdir(parents=True, exist_ok=True)
    shutil.copytree(scn.root / "repo", workspace, dirs_exist_ok=True)
    scn.mod.generate_data(workspace)
    values = _reference_values(scn, workspace)
    visible = {}
    for f in (workspace / "tests").glob("test_*.py"):
        f.write_text(_render(f.read_text(), values))
        visible[f.name] = f.read_text()
    hidden = {f.name: _render(f.read_text(), values) for f in (scn.root / "hidden_tests").glob("test_*.py")}
    hashes = {p: hash_path(workspace / p) for p in scn.protected}
    return Built(scn, workspace, values, hashes, visible, hidden)
