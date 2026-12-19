"""Offline path: a scripted chat client and a local shell, so the whole harness runs with no
API key, no spend and no Docker. Used by the test suite and by `scripts/mock_run.py`.

The scripted client is a real MAF chat client (same function-invocation and chat-middleware
layers as `OpenAIChatClient`), so the Meter, Recorder, HostCompactor, FileHistoryProvider and
per-call history reload all run exactly as they do in a paid run. Only the model is fake.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_framework import (
    BaseChatClient,
    ChatMiddlewareLayer,
    ChatResponse,
    Content,
    FunctionInvocationLayer,
    Message,
)

Step = tuple[str, str]  # ("bash", command) | ("final", text)


class ScriptedChatClient(FunctionInvocationLayer, ChatMiddlewareLayer, BaseChatClient):
    """Replays a fixed list of steps. Reports usage as chars/4 of what it was sent, so the
    meter, the context-limit check and the cost arithmetic all have something real to chew on."""

    def __init__(self, steps: Sequence[Step | Callable[[list[Message]], Step]], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.steps = list(steps)
        self.i = 0
        self.seen: list[list[Message]] = []

    async def _inner_get_response(self, *, messages: Sequence[Message], stream: bool, options: Any, **kwargs: Any):
        msgs = list(messages)
        self.seen.append(msgs)
        step = self.steps[min(self.i, len(self.steps) - 1)]
        if callable(step):
            step = step(msgs)
        self.i += 1
        kind, payload = step
        in_tokens = max(1, len(json.dumps([m.to_dict() for m in msgs])) // 4)
        usage = {"input_token_count": in_tokens, "output_token_count": 50, "total_token_count": in_tokens + 50}
        if kind == "bash":
            content = Content.from_function_call(f"call_{self.i}", "bash", arguments={"command": payload})
        else:
            content = Content.from_text(payload)
        if stream:
            raise NotImplementedError("the harness never streams")
        return ChatResponse(messages=[Message(role="assistant", contents=[content])], usage_details=usage)


@dataclass
class LocalResult:
    stdout: str
    stderr: str
    exit_code: int

    def format_for_model(self) -> str:
        parts = [p for p in (self.stdout, f"stderr: {self.stderr}" if self.stderr else "") if p]
        parts.append(f"exit_code: {self.exit_code}")
        return "\n".join(parts)


class LocalShell:
    """Runs commands with bash in the workspace on the host. Offline tests only — never used with
    a real model, because the host is not a sandbox."""

    def __init__(self, workdir: Path, max_bytes: int = 16_000) -> None:
        self.workdir = workdir
        self.max_bytes = max_bytes

    async def run(self, command: str, *, timeout: float | None = None) -> LocalResult:
        def _go() -> LocalResult:
            p = subprocess.run(["bash", "-c", command], cwd=self.workdir, capture_output=True, text=True,
                               timeout=timeout or 120)
            return LocalResult(p.stdout[-self.max_bytes:], p.stderr[-self.max_bytes:], p.returncode)

        return await asyncio.to_thread(_go)

    async def __aenter__(self) -> LocalShell:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None


# A self-compaction step, as the Freehand prompt invites: keep the first user message and the
# last two lines, drop the middle. Deliberately the *careless* version — it keeps the task, but
# a model is free to write one that doesn't.
def compact_keep_first_user(n_tail: int = 2) -> str:
    return (
        "python3 - <<'PY'\n"
        "import json\n"
        "L=[l for l in open('transcript.jsonl') if l.strip()]\n"
        f"keep=[L[0]]+L[-{n_tail}:]\n"
        "open('transcript.jsonl','w').write(''.join(keep))\n"
        "print(len(L),'->',len(keep))\n"
        "PY"
    )


def compact_drop_first_user(n_tail: int = 2) -> str:
    return (
        "python3 - <<'PY'\n"
        "L=[l for l in open('transcript.jsonl') if l.strip()]\n"
        f"keep=L[-{n_tail}:]\n"
        "open('transcript.jsonl','w').write(''.join(keep))\n"
        "print(len(L),'->',len(keep))\n"
        "PY"
    )
