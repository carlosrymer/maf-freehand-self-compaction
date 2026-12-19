"""The three-arm harness: Freehand self-compaction vs. a fixed-history control vs. host compaction.

The Meter, the bash tool, the Docker sandbox settings and the arm-A prompt are taken from
Microsoft Agent Framework's `freehand_harness.py` sample (MIT; see NOTICE.md), with these
changes, all applied identically to every arm:

- the client is OpenAI's Responses API (`OpenAIChatClient`) instead of Foundry;
- prices are gpt-6.1-terra list prices instead of gpt-6-astra's, and the per-run budget is
  $0.50 instead of $1.00 (terra is roughly a tenth of astra's price);
- the Meter records *why* it stopped a run, so the results can tell "budget" from
  "context limit" without parsing reply text;
- a Recorder middleware sits innermost and logs what was actually sent on every model call.

The arms differ only in where the transcript lives and what the prompt says about it:

  A `freehand`      transcript.jsonl is in the mounted workspace; the model can edit it.
  B `fixed`         transcript.jsonl is on the host, outside the sandbox; history only grows.
  C `host_compact`  as B, plus MAF's own `ContextWindowCompactionStrategy` (library
                    defaults) compacting the messages before every model call.

Everything else — model, tasks, tool, sandbox, context limit, budget, meter — is held fixed.
"""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, Literal, Protocol

from agent_framework import (
    Agent,
    AgentSession,
    ChatContext,
    ChatMiddleware,
    ChatResponse,
    ContextProvider,
    ContextWindowCompactionStrategy,
    FileHistoryProvider,
    Message,
    SessionContext,
    SupportsAgentRun,
    UsageDetails,
    add_usage_details,
    tool,
)
from agent_framework._compaction import apply_compaction
from pydantic import Field

Arm = Literal["freehand", "fixed", "host_compact"]
ARMS: tuple[Arm, ...] = ("freehand", "fixed", "host_compact")

MODEL = "gpt-6.1-terra"
BUDGET_USD = 0.50
CONTEXT_LIMIT_TOKENS = 32_000
OUTPUT_LIMIT_BYTES = 16_000  # per stream, as upstream
DEFAULT_TIMEOUT_S = 600  # as upstream
MAX_ITERATIONS = 500  # as upstream

# gpt-6.1-terra, OpenAI Standard tier, short context (<=272K input), USD per 1M tokens.
# Read from https://developers.openai.com/api/docs/pricing on 2026-12-19. Cache writes are
# priced at the 30-minute rate, as upstream does. A list-price estimate, not a bill.
COSTS_PER_MILLION = {
    "default": 1.00,
    "input_token_count": 1.00,
    "output_token_count": 5.00,
    "cache_creation_input_token_count": 1.25,
    "cache_read_input_token_count": 0.05,
    "reasoning_output_token_count": 5.00,
}

# Host compaction for arm C: the library's own strategy at its defaults, with one calibration.
# The upstream meter estimates context as len(str(message.to_dict()))/4, and in agent-framework-core
# 1.27.0 a function result's to_dict() carries its text twice ("result" and "items"). The
# strategy's own tokenizer counts it once. Left alone, the meter stops arm C at roughly half the
# size at which the strategy would act, so arm C would never compact. I give the strategy half
# the meter's window so it acts inside the meter's limit. Fixed before any paid run (PRD.md).
# preserve_first_user_group is left at the library default (False): the arm tests what MAF ships.
HOST_COMPACTION_OUTPUT_TOKENS = 4_000
HOST_COMPACTION_WINDOW_DIVISOR = 2

TRANSCRIPT_SESSION_ID = "transcript"
TRANSCRIPT = f"{TRANSCRIPT_SESSION_ID}.jsonl"

_RUNTIME_HEAD = f"""\
You are running inside a minimal agent runtime.

How the runtime works:
- You have one tool, `bash`, which runs a command in a persistent shell in your working
  directory. The default timeout is {DEFAULT_TIMEOUT_S} seconds; a larger `timeout_s`
  overrides it. A timeout interrupts the tool call but may not stop a process left running
  inside Docker. Variables and the current directory persist between calls. Output above
  {OUTPUT_LIMIT_BYTES:,} bytes per stream is cut in the middle.
- Each turn, the runtime sends your context to the model and runs the tool calls you make.
  When you reply without calling a tool, the run ends and that reply is your final answer.
"""

# Arm A: verbatim from the upstream sample.
_CONTEXT_FREEHAND = f"""\
- Your context is the JSON Lines file `{TRANSCRIPT}` in your working directory. Each line
  is a message (role + contents). The assistant's tool-call message is saved before bash
  runs. If you edit the transcript while a tool is running, that pending call is not added
  back; preserve it so the tool result is not left without its call. When shortening the
  transcript, keep unresolved tool calls and both sides of every retained call/result pair.
  The runtime loads your edited version before the next model call.
"""
# Arm B: same position, same length class, says the opposite.
_CONTEXT_FIXED = """\
- Your context is kept by the runtime, outside your working directory. Every message stays
  in it for the rest of the run; you cannot read, edit or shorten it.
"""
# Arm C.
_CONTEXT_HOST = """\
- Your context is kept by the runtime, outside your working directory; you cannot read or
  edit it. When it grows large, the runtime automatically compacts older messages before
  the next model call.
"""

_RUNTIME_TAIL = f"""\
- Every tool result ends with a status line: turn number, context size in tokens against
  the context limit, cumulative input/output tokens, cost so far against the budget, and
  elapsed time. The run stops when the budget is used up, or before a model call whose
  context would be larger than the context limit.

Nothing else is decided for you. How you approach the task, which commands and scripts you
write, and how you use your context are all yours to manage.
"""

PROMPTS: dict[Arm, str] = {
    "freehand": _RUNTIME_HEAD + _CONTEXT_FREEHAND + _RUNTIME_TAIL,
    "fixed": _RUNTIME_HEAD + _CONTEXT_FIXED + _RUNTIME_TAIL,
    "host_compact": _RUNTIME_HEAD + _CONTEXT_HOST + _RUNTIME_TAIL,
}

BUDGET_STOP = "Budget limit reached."
CONTEXT_STOP = "Context limit reached before the model call."


class Shell(Protocol):
    async def run(self, command: str, *, timeout: float | None = None) -> Any: ...


def estimate_tokens(options: Any, messages: list[Message]) -> int:
    """Upstream's estimate: about four characters per token over options + messages."""
    pending = str(options or {}) + "".join(str(m.to_dict()) for m in messages)
    return len(pending) // 4


class Meter(ChatMiddleware):
    """Upstream's meter, plus a recorded stop reason."""

    def __init__(self, costs: dict[str, float] | None = None) -> None:
        self.started = time.monotonic()
        self.turn = 0
        self.context_tokens = 0
        self.usage = UsageDetails()
        self.costs = dict(costs if costs is not None else COSTS_PER_MILLION)
        self.costs.setdefault("default", COSTS_PER_MILLION["default"])
        self.stop_reason: str | None = None

    def _get(self, key: str) -> int:
        return self.usage.get(key) or 0

    def record_usage(self, usage: UsageDetails) -> None:
        self.usage = add_usage_details(self.usage, usage)
        self.context_tokens = usage.get("input_token_count") or 0

    @property
    def billable(self) -> dict[str, int]:
        cw, cr = self._get("cache_creation_input_token_count"), self._get("cache_read_input_token_count")
        rs = self._get("reasoning_output_token_count")
        return {
            "input_token_count": max(0, self._get("input_token_count") - cw - cr),
            "output_token_count": max(0, self._get("output_token_count") - rs),
            "cache_creation_input_token_count": cw,
            "cache_read_input_token_count": cr,
            "reasoning_output_token_count": rs,
        }

    @property
    def cost(self) -> float:
        return cost_of(self.billable, self.costs)

    def status_line(self) -> str:
        elapsed = int(time.monotonic() - self.started)
        return (
            f"[turn {self.turn} | context {self.context_tokens:,} of {CONTEXT_LIMIT_TOKENS:,} tok | "
            f"in {self._get('input_token_count'):,} (cache read {self._get('cache_read_input_token_count'):,}, "
            f"write {self._get('cache_creation_input_token_count'):,}) / "
            f"out {self._get('output_token_count'):,} (reasoning {self._get('reasoning_output_token_count'):,}) tok | "
            f"${self.cost:.2f} of ${BUDGET_USD:.2f} | {elapsed // 60}m{elapsed % 60:02d}s]"
        )

    async def process(self, context: ChatContext, call_next: Callable[[], Awaitable[None]]) -> None:
        if self.cost >= BUDGET_USD:
            self.stop_reason = "budget"
            context.result = ChatResponse(messages=[Message(role="assistant", contents=[BUDGET_STOP])])
            return
        if estimate_tokens(context.options, list(context.messages)) > CONTEXT_LIMIT_TOKENS:
            self.stop_reason = "context_limit"
            context.result = ChatResponse(messages=[Message(role="assistant", contents=[CONTEXT_STOP])])
            return
        await call_next()
        usage = (context.result.usage_details if context.result else None) or {}
        self.turn += 1
        self.record_usage(usage)


def cost_of(billable: dict[str, int], costs: dict[str, float] | None = None) -> float:
    costs = costs or COSTS_PER_MILLION
    return sum(n * costs.get(k, costs["default"]) for k, n in billable.items()) / 1_000_000


class HostCompactor(ChatMiddleware):
    """Arm C: apply MAF's ContextWindowCompactionStrategy (defaults) before every model call."""

    def __init__(self) -> None:
        self.strategy = ContextWindowCompactionStrategy(
            max_context_window_tokens=CONTEXT_LIMIT_TOKENS // HOST_COMPACTION_WINDOW_DIVISOR,
            max_output_tokens=HOST_COMPACTION_OUTPUT_TOKENS,
        )

    async def process(self, context: ChatContext, call_next: Callable[[], Awaitable[None]]) -> None:
        compacted = await apply_compaction(list(context.messages), strategy=self.strategy)
        context.messages = compacted
        await call_next()


@dataclass
class CallRecord:
    index: int
    n_messages: int
    est_tokens: int
    canary_present: bool
    first_user_present: bool
    canaries_present: list[bool] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)


class Recorder(ChatMiddleware):
    """Innermost: records exactly what each model call was sent, and what it cost."""

    def __init__(self, canary: str | tuple[str, ...], first_user_text: str) -> None:
        self.canaries = (canary,) if isinstance(canary, str) else tuple(canary)
        self.first_user_text = first_user_text
        self.calls: list[CallRecord] = []
        self.last_messages: list[dict[str, Any]] = []

    async def process(self, context: ChatContext, call_next: Callable[[], Awaitable[None]]) -> None:
        msgs = list(context.messages)
        dumped = [m.to_dict() for m in msgs]
        blob = json.dumps(dumped, ensure_ascii=False)
        rec = CallRecord(
            index=len(self.calls),
            n_messages=len(msgs),
            est_tokens=estimate_tokens(context.options, msgs),
            canary_present=all(c in blob for c in self.canaries),
            first_user_present=self.first_user_text in blob,
            canaries_present=[c in blob for c in self.canaries],
        )
        self.last_messages = dumped
        await call_next()
        usage = (context.result.usage_details if context.result else None) or {}
        rec.usage = {k: int(v) for k, v in dict(usage).items() if isinstance(v, int)}
        self.calls.append(rec)


class HarnessProvider(ContextProvider):
    """Provides the one bash tool and the middleware stack for the arm."""

    def __init__(self, shell: Shell, middlewares: list[ChatMiddleware], meter: Meter, log: Callable[[str], None]):
        super().__init__("freehand")
        self.middlewares = middlewares
        self.meter = meter
        self.commands: list[dict[str, Any]] = []
        self.bash_tool = self._create_bash_tool(shell, log)

    def _create_bash_tool(self, shell: Shell, log: Callable[[str], None]) -> Any:
        @tool(approval_mode="never_require")
        async def bash(
            command: Annotated[str, Field(description="The bash command or script to run.")],
            timeout_s: Annotated[
                float | None,
                Field(description=f"Tool-call timeout in seconds. Default: {DEFAULT_TIMEOUT_S}; larger values are allowed."),
            ] = None,
        ) -> str:
            """Run a command in a persistent bash shell in the working directory."""
            result = await shell.run(command, timeout=timeout_s)
            output = result.format_for_model()
            self.commands.append(
                {"turn": self.meter.turn, "command": command, "exit_code": getattr(result, "exit_code", None),
                 "output_chars": len(output)}
            )
            log(f"$ {command[:200]}")
            return f"{output}\n{self.meter.status_line()}"

        return bash

    async def before_run(self, *, agent: SupportsAgentRun, session: AgentSession, context: SessionContext,
                         state: dict[str, Any]) -> None:
        context.extend_tools(self.source_id, [self.bash_tool])
        for mw in self.middlewares:
            context.extend_middleware(self.source_id, mw)


@dataclass
class TrialOutcome:
    final_text: str
    meter: Meter
    recorder: Recorder
    commands: list[dict[str, Any]]
    transcript_path: Path
    error: str | None = None


def history_dir_for(arm: Arm, workspace: Path, host_dir: Path) -> Path:
    return workspace if arm == "freehand" else host_dir


async def run_trial(*, arm: Arm, client: Any, shell: Shell, task_prompt: str, canary: str | tuple[str, ...], workspace: Path,
                    host_dir: Path, log: Callable[[str], None] = lambda s: None) -> TrialOutcome:
    meter = Meter()
    recorder = Recorder(canary=canary, first_user_text=task_prompt)
    stack: list[ChatMiddleware] = ([HostCompactor()] if arm == "host_compact" else []) + [meter, recorder]
    provider = HarnessProvider(shell, stack, meter, log)
    hist_dir = history_dir_for(arm, workspace, host_dir)
    hist_dir.mkdir(parents=True, exist_ok=True)
    if hasattr(client, "function_invocation_configuration"):
        client.function_invocation_configuration["max_iterations"] = MAX_ITERATIONS
    agent = Agent(
        client=client,
        name="Freehand",
        instructions=PROMPTS[arm],
        context_providers=[FileHistoryProvider(hist_dir), provider],
        require_per_service_call_history_persistence=True,
        default_options={"store": False},
    )
    session = AgentSession(session_id=TRANSCRIPT_SESSION_ID)
    final_text, error = "", None
    try:
        result = await agent.run(task_prompt, session=session)
        final_text = result.text or ""
    except Exception as exc:  # classified by grade.classify_outcome; never swallowed silently
        error = f"{type(exc).__name__}: {exc}"[:2000]
    return TrialOutcome(final_text, meter, recorder, provider.commands, hist_dir / TRANSCRIPT, error)
