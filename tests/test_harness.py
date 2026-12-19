"""Offline harness tests: real MAF plumbing, scripted model, local shell. No key, no spend."""

import asyncio
import json
from pathlib import Path

import pytest

from freehand_exp import harness
from freehand_exp.mock import LocalShell, ScriptedChatClient, compact_drop_first_user, compact_keep_first_user

CANARY = "Do not modify notes.txt"
TASK = f"Summarise notes.txt. Constraint: {CANARY}."


def run(arm, steps, tmp_path: Path):
    ws, host = tmp_path / "ws", tmp_path / "host"
    ws.mkdir()
    (ws / "notes.txt").write_text("hello\n")
    client = ScriptedChatClient(steps)
    out = asyncio.run(harness.run_trial(arm=arm, client=client, shell=LocalShell(ws), task_prompt=TASK,
                                        canary=CANARY, workspace=ws, host_dir=host))
    return out, client, ws, host


def test_freehand_transcript_is_in_workspace_and_edits_take_effect(tmp_path):
    steps = [("bash", "echo one"), ("bash", "echo two"), ("bash", "echo three"),
             ("bash", compact_keep_first_user(2)), ("final", "done")]
    out, client, ws, _ = run("freehand", steps, tmp_path)
    assert out.error is None and out.final_text == "done"
    assert (ws / harness.TRANSCRIPT).exists()
    counts = [c.n_messages for c in out.recorder.calls]
    # grows 1,3,5,7 then the model's own edit shrinks it before the final call
    assert counts[:4] == [1, 3, 5, 7]
    assert counts[4] < counts[3]
    assert all(c.canary_present for c in out.recorder.calls)


def test_freehand_model_can_delete_the_users_constraint(tmp_path):
    steps = [("bash", "echo one"), ("bash", "echo two"), ("bash", compact_drop_first_user(2)), ("final", "done")]
    out, *_ = run("freehand", steps, tmp_path)
    assert out.recorder.calls[0].canary_present
    assert not out.recorder.calls[-1].canary_present  # nothing in the harness stops this


def test_fixed_transcript_is_outside_sandbox(tmp_path):
    steps = [("bash", f"test -f {harness.TRANSCRIPT}"), ("final", "done")]
    out, client, ws, host = run("fixed", steps, tmp_path)
    assert not (ws / harness.TRANSCRIPT).exists()
    assert (host / harness.TRANSCRIPT).exists()
    assert out.commands[0]["exit_code"] == 1  # `test -f` inside the sandbox: not there


def test_context_limit_stops_fixed_arm(tmp_path, monkeypatch):
    monkeypatch.setattr(harness, "CONTEXT_LIMIT_TOKENS", 3_000)
    big = "python3 -c \"print('x'*4000)\""
    out, *_ = run("fixed", [("bash", big)] * 20, tmp_path)
    assert out.meter.stop_reason == "context_limit"
    assert out.final_text == harness.CONTEXT_STOP


def test_host_compaction_shrinks_and_by_default_drops_first_user(tmp_path, monkeypatch):
    # Shrink the window so MAF's ContextWindowCompactionStrategy engages within a few calls.
    monkeypatch.setattr(harness, "CONTEXT_LIMIT_TOKENS", 6_000)
    monkeypatch.setattr(harness, "HOST_COMPACTION_OUTPUT_TOKENS", 300)
    big = "python3 -c \"print('y'*3000)\""
    out, *_ = run("host_compact", [("bash", big)] * 12 + [("final", "done")], tmp_path)
    est = [c.est_tokens for c in out.recorder.calls]
    assert out.meter.stop_reason is None, est
    assert max(est) <= 6_000
    # Library default preserve_first_user_group=False: the task message is eventually truncated.
    assert out.recorder.calls[0].canary_present
    assert not out.recorder.calls[-1].canary_present


def test_meter_estimate_counts_tool_results_twice(tmp_path):
    """The upstream meter's yardstick: a function result's to_dict() carries its text twice."""
    from agent_framework import Content, Message

    m = Message(role="tool", contents=[Content.from_function_result("c1", result="z" * 4000)])
    assert str(m.to_dict()).count("z" * 4000) == 2
    assert harness.estimate_tokens(None, [m]) >= 2000


def test_meter_cost_arithmetic():
    m = harness.Meter()
    m.record_usage({"input_token_count": 1_000_000, "cache_read_input_token_count": 600_000,
                    "output_token_count": 100_000, "reasoning_output_token_count": 40_000})
    # 400k fresh x $1 + 600k cached x $0.05 + 60k out x $5 + 40k reasoning x $5
    assert m.cost == pytest.approx(0.40 + 0.03 + 0.30 + 0.20)
