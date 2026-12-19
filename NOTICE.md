# Third-party notices

This project builds on **Microsoft Agent Framework** (`microsoft/agent-framework`), © Microsoft
Corporation, MIT License. It is installed as dependencies at `agent-framework-core==1.27.0`,
`agent-framework-openai==1.18.2` and `agent-framework-tools==1.0.0b261218`. It is not vendored or forked.

`src/freehand_exp/harness.py` adapts code from that repository's sample
`python/samples/02-agents/harness/freehand_harness.py`: the `Meter` class, the bash tool, the
Docker sandbox settings, and the runtime prompt (copied word for word for arm A). The changes are
listed in the module's docstring. The upstream MIT license is reproduced at
`LICENSES/agent-framework-MIT.txt`.

The Freehand harness design comes from "Freehand: The Bitter Lesson Comes to Agent Harnesses"
(arXiv:2612.02442; https://microsoft.github.io/FreeHand/). I cite it; I don't use its code.

The experiment design, the arm B and arm C variants, the Recorder, the four `saas_support`
scenarios with their data generators, hidden tests and reference fixes, the grader, the runner,
the analysis, the verifier and the site are my own work.
