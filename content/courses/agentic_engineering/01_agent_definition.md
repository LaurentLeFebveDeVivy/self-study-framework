---
course: agentic_engineering
chapter: 1
title: What Is an Agent?
tags: [agents, agentic-engineering, llm, mcp, tooling]
prerequisites: []
status: reviewed
last_revised: 2026-10-19
---

# What Is an Agent?

## Learning Objectives
- Explain what distinguishes an agent from a single LLM completion, in terms of its control loop, memory, and tool access.
- Trace the agent loop step by step through a concrete worked example, including how a tool call enters and exits the context window.
- Compare the ReAct, plan-and-execute, and reflection paradigms for agent reasoning and decision-making.
- Describe the mechanics of function/tool calling and explain what problem MCP solves as a standardization layer.
- Explain how agentic systems manage a finite context window via compaction and persistent cross-session memory.
- Identify what specifically differentiates coding agents from general-purpose agents.
- Evaluate the trade-offs of agentic autonomy against simpler single-shot approaches, and recognize when an agent is the wrong tool.

## Table of Contents
- [1. From LLM to Agent](#1-from-llm-to-agent)
  - [1.1 The load-bearing LLM mechanics](#11-the-load-bearing-llm-mechanics)
  - [1.2 A pure LLM call vs. an agent](#12-a-pure-llm-call-vs-an-agent)
  - [1.3 The components of an agent](#13-the-components-of-an-agent)
- [2. The Agentic Loop: Reasoning and Decision-Making](#2-the-agentic-loop-reasoning-and-decision-making)
  - [2.1 The general loop and its termination](#21-the-general-loop-and-its-termination)
  - [2.2 ReAct: interleaving reasoning and acting](#22-react-interleaving-reasoning-and-acting)
  - [2.3 Plan-and-execute: decomposing before acting](#23-plan-and-execute-decomposing-before-acting)
  - [2.4 Reflection: verbal self-critique as a correction signal](#24-reflection-verbal-self-critique-as-a-correction-signal)
  - [2.5 Worked trace: a Claude Code turn](#25-worked-trace-a-claude-code-turn)
- [3. Tool Use: The Agent's Interface to the World](#3-tool-use-the-agents-interface-to-the-world)
  - [3.1 Function/tool calling mechanics](#31-functiontool-calling-mechanics)
  - [3.2 MCP: a standard interface between agents and tools](#32-mcp-a-standard-interface-between-agents-and-tools)
  - [3.3 Permissions and approval](#33-permissions-and-approval)
- [4. Context and Memory Management](#4-context-and-memory-management)
  - [4.1 The context window as working memory](#41-the-context-window-as-working-memory)
  - [4.2 Compaction and summarization](#42-compaction-and-summarization)
  - [4.3 Persistent memory across sessions](#43-persistent-memory-across-sessions)
- [5. What Makes Coding Agents Different](#5-what-makes-coding-agents-different)
  - [5.1 Codebase navigation as a retrieval problem](#51-codebase-navigation-as-a-retrieval-problem)
  - [5.2 Diffs and patches as the action space](#52-diffs-and-patches-as-the-action-space)
  - [5.3 Tests and type-checkers as automatic feedback](#53-tests-and-type-checkers-as-automatic-feedback)
  - [5.4 Sandboxing and stronger safety rails](#54-sandboxing-and-stronger-safety-rails)
  - [5.5 A pointer forward: sub-agents](#55-a-pointer-forward-sub-agents)
- [6. Design Space and Trade-offs](#6-design-space-and-trade-offs)
  - [6.1 Autonomy vs. control](#61-autonomy-vs-control)
  - [6.2 Cost, latency, and reliability](#62-cost-latency-and-reliability)
  - [6.3 Error accumulation and verification](#63-error-accumulation-and-verification)
  - [6.4 When an agent is the wrong tool](#64-when-an-agent-is-the-wrong-tool)

## 1. From LLM to Agent
<!-- tags: agents, llm -->

Claude Code, GitHub Copilot's agent mode, and a plain chat window with an LLM are all built on the same underlying model class. What turns "an LLM you can talk to" into "an agent that edits your codebase, runs your tests, and reports back" is not a different model — it's infrastructure wrapped around the model. This section defines precisely what that infrastructure is, before anything else in the chapter builds on it.

### 1.1 The load-bearing LLM mechanics

You already know how an LLM is trained and how attention works from prior coursework, so this is deliberately a two-paragraph recap of only the mechanics that the rest of this chapter leans on — not a full treatment of LLM internals.

An LLM is, at inference time, a function that maps a sequence of tokens to a probability distribution over the next token. **Autoregressive decoding** samples from that distribution, appends the sampled token to the sequence, and repeats — one token at a time, each one conditioned on everything before it. Crucially, the model has no state other than the token sequence in front of it. It cannot "remember" a previous conversation, "know" that a file changed, or "notice" that a command failed unless that information is literally present as tokens in its input. This single fact is the reason almost everything else in this chapter exists: if an LLM is going to act in a way that depends on the current state of the world, that state has to be serialized into tokens and placed in front of it before it generates.

The **context window** is the finite span of tokens the model can attend to in one forward pass (for Claude models, typically 200K tokens, with some models extending to 1M). It functions as the model's entire working memory: everything it "knows" about the current task is whatever fits in that window. A pure chat completion uses a tiny, static slice of this window — a system prompt and a user turn. An agent, as you'll see throughout this chapter, spends most of its engineering effort managing what goes into this finite, shared space: tool schemas, file contents, command output, prior reasoning, and conversation history all compete for the same budget.

### 1.2 A pure LLM call vs. an agent

A single LLM completion is a **stateless, one-shot function call**: tokens in, tokens out, done. Nothing in the model's own machinery decides to take a second action, inspect the result, or change course. If you want the model to "look something up and then answer," using a raw completion API, *you* write the code that notices the model wants to look something up, performs the lookup, and calls the model again with the result. The model itself never regains control over what happens next.

Anthropic draws a precise distinction here, between two systems built from the same underlying LLM:

> "Workflows are systems where LLMs and tools are orchestrated through predefined code paths. Agents, on the other hand, are systems where LLMs dynamically direct their own processes and tool usage, maintaining control over how they accomplish tasks." — Anthropic, [*Building Effective Agents*](https://www.anthropic.com/engineering/building-effective-agents)

A **workflow** might call an LLM three times in a row to summarize, then classify, then draft a reply — but *your code* decides that sequence happens, in that order, every time. An **agent** is handed a goal and a set of tools, and the LLM itself decides, turn by turn, what to do next, in what order, and when it's done. The control flow is dynamic and emergent rather than hard-coded.

Anthropic's building block for this is the **augmented LLM**: an LLM equipped with retrieval (it can generate its own search queries), tools (it can select and invoke the appropriate one), and memory (it decides what's worth retaining). An agent is what you get when you give the augmented LLM control over a loop that keeps calling it until it decides to stop.

```mermaid
flowchart LR
    subgraph single["Single LLM call (no agent)"]
        U1["User prompt"] --> M1["LLM"] --> R1["Response"]
    end
    subgraph workflow["Workflow (predefined code path)"]
        U2["Input"] --> M2a["LLM: summarize"] --> M2b["LLM: classify"] --> M2c["LLM: draft reply"] --> R2["Output"]
    end
    subgraph agent["Agent (LLM directs its own loop)"]
        U3["Goal"] --> L["Control loop"]
        L --> M3["LLM decides: act or stop"]
        M3 -- "act" --> T["Tool executes"]
        T --> L
        M3 -- "stop" --> R3["Final response"]
    end
```

The workflow's arrows are fixed at design time by whoever wrote the code. The agent's arrows (inside the loop) are decided at run time by the model itself, turn by turn — that's the entire distinction.

### 1.3 The components of an agent

Put together, an agent built on an LLM has five components, none of which is the LLM itself producing a "smarter" output — they're all infrastructure around a normal LLM call:

| Component | Role | Example in Claude Code |
|---|---|---|
| **The model** | Reasoning engine; decides what to do next given everything currently in context | Claude |
| **Tools** | The agent's only way to affect or observe the world beyond generating text | `Read`, `Edit`, `Bash`, `Grep` |
| **Control loop** | Code that calls the model, executes whatever it asks for, feeds the result back, and decides when to stop | The harness driving each turn |
| **Memory / context strategy** | What persists — within a session (context window) and across sessions (files on disk) | Context window + `CLAUDE.md` + auto memory |
| **Termination condition** | How the loop knows the task is done, or that it should give up/ask for help | Model emits a final answer with no further tool call |

```mermaid
flowchart TB
    LLM["Model<br/>(reasoning engine)"]
    Loop["Control loop<br/>(executes calls, feeds results back,<br/>checks termination)"]
    Tools["Tools<br/>(the only way to act on<br/>or observe the environment)"]
    Mem["Memory / context<br/>(context window +<br/>persistent files)"]
    Env["Environment<br/>(filesystem, shell,<br/>network, APIs)"]

    Loop -->|"1. send context"| LLM
    LLM -->|"2. emit text or tool call"| Loop
    Loop -->|"3. execute"| Tools
    Tools -->|"4. act on / observe"| Env
    Env -->|"5. result"| Tools
    Tools -->|"6. observation"| Loop
    Loop -->|"7. append to context"| Mem
    Mem -->|"8. next request includes it"| Loop
```

None of these five components is optional. Remove tools and you have a chatbot. Remove the control loop and you have a single completion. Remove memory management and the agent falls over the moment a real task exceeds its context window. Remove a termination condition and the agent either stops arbitrarily or loops forever.

## 2. The Agentic Loop: Reasoning and Decision-Making
<!-- tags: agents -->

An agent is a loop with a model inside it; this section is about *how* the model decides what to do on each turn of that loop — the actual reasoning paradigms used in practice, from the simplest form to the more elaborate ones, ending with a literal, mechanical trace of one real turn in Claude Code.

### 2.1 The general loop and its termination

Strip away any particular paradigm and every agent loop has the same shape:

```mermaid
flowchart LR
    O["Observe<br/>(current context)"] --> R["Reason<br/>(decide next step)"]
    R --> A["Act<br/>(call a tool, or stop)"]
    A -->|"tool call"| O2["Observe<br/>(tool result)"]
    O2 --> R
    A -->|"no further action needed"| End["Terminate: return final answer"]
```

Anthropic's own API documentation states the loop in exactly these terms for Claude's tool use:

1. Send a request with your tools array and the user message.
2. Claude responds with `stop_reason: "tool_use"` and one or more `tool_use` blocks.
3. Execute each requested tool.
4. Send a new request containing the original messages, the assistant's response, and a `tool_result` for each tool call.
5. Repeat from step 2 while `stop_reason` is `"tool_use"`.

(Source: [Anthropic, *How tool use works*](https://platform.claude.com/docs/en/agents-and-tools/tool-use/how-tool-use-works).)

The loop terminates when the model's `stop_reason` is no longer `tool_use` — typically `end_turn` (the model produced a final answer with nothing further to do), or less commonly `max_tokens` (hit a length limit), a configured `stop_sequence`, or `refusal`. Termination is thus not a separate mechanism bolted onto the loop — it's simply the absence of a tool call in the model's output. The model itself is the thing deciding, each turn, "do I need to act again, or am I done?" This is exactly what "the LLM dynamically directs its own process" means mechanically: there is no external rule saying "stop after 3 steps"; the stopping decision is made by the same forward pass that decides everything else.

What differs across paradigms is not this skeleton — it's *what the model is prompted and trained to put into the "reason" step*, and whether "reason" happens once per action or once for the whole task.

### 2.2 ReAct: interleaving reasoning and acting

Before ReAct, researchers had tried two separate things: **chain-of-thought** prompting, where a model reasons in free text but never touches the environment, and pure **action-only** agents, which pick actions without an explicit verbalized reasoning trace. Both fail in characteristic ways. Reasoning-only has no way to update its beliefs with new information — if its internal "knowledge" is wrong or stale, it has no mechanism to check, so it hallucinates and the errors compound silently. Acting-only has no persistent plan it's explicitly tracking, so it struggles to handle exceptions or keep goal-directed behavior coherent across many steps.

**ReAct** (Yao et al., 2022, [arXiv:2210.03629](https://arxiv.org/abs/2210.03629)) interleaves the two in a single prompt stream: the model generates a **Thought** (free-text reasoning about what to do and why), then an **Act** (a concrete action/tool call), the environment returns an **Observation**, and that observation is appended to context before the next Thought. Each reasoning step is grounded by the most recent real observation rather than an internal, possibly-stale belief.

```text
Thought 1: I need to find out who directed the film mentioned in the question.
Act 1: search("Film X")
Observation 1: Film X (2019) was directed by Jane Doe.
Thought 2: Now I need Jane Doe's most recent film.
Act 2: search("Jane Doe filmography")
Observation 2: Jane Doe's most recent film is Film Y (2023).
Thought 3: I have enough information to answer.
Act 3: finish("Film Y")
```


The empirical case for interleaving over either extreme alone is strong: on ALFWorld (a text-based embodied task), ReAct improved absolute success rate by 34 percentage points over imitation/RL baselines; on WebShop, by about 10 points — using only one or two few-shot examples. On knowledge-intensive QA tasks (HotpotQA, FEVER), ReAct reduced the hallucination and error-propagation failures that plain chain-of-thought exhibited, precisely because each reasoning step could be checked against a fresh observation rather than an unverified internal belief.

Mechanically, interleaving means the model re-reasons from scratch — conditioned on the full, growing transcript — at *every single step*. This is the most token-expensive paradigm per step but the most adaptive: if step 2's observation contradicts what step 1 assumed, step 3's Thought can react to that immediately, because the whole transcript is still right there in context.

### 2.3 Plan-and-execute: decomposing before acting

**Plan-and-Solve prompting** (Wang et al., 2023, [arXiv:2305.04091](https://arxiv.org/abs/2305.04091)) takes the opposite structural bet: decompose the task into an explicit, ordered plan *before* doing any of it, then execute each step. This separates "what should I do" (planning, done once, upfront) from "do it" (execution, done per step, without necessarily re-deriving the whole plan each time).

```mermaid
flowchart LR
    I["Task"] --> P["Planner<br/>(LLM call: decompose into steps)"]
    P --> S1["Step 1"] --> E1["Executor"] --> Re1["Replanner?"]
    Re1 --> S2["Step 2"] --> E2["Executor"] --> Re2["Replanner?"]
    Re2 --> S3["Step N"] --> E3["Executor"] --> Done["Final answer"]
```

The agent-architecture framing of this pattern — popularized by frameworks like LangChain (which predates this framing) and the BabyAGI project (itself built on top of LangChain) — adds an explicit **Replanner** step: after each execution, the agent can revise the remaining plan if the observation invalidated it, rather than treating the plan as immutable. (The PS+ variant in the original paper also adds an explicit "extract the relevant variables first" step before planning, specifically to reduce arithmetic/calculation errors in multi-step word problems — a narrower concern than the agent-architecture pattern generalizes to.) This Replanner step is, mechanically, nothing more than ReAct's Thought/Observation cycle injected at each plan checkpoint rather than before every single action — which is the direct answer to whether the two paradigms can be combined: yes, and the agent-architecture community's standard pattern already does it, using plan-and-execute for the outer structure and a ReAct-style reasoning step at each checkpoint for adaptability.

The practical trade-off versus ReAct is directly about where reasoning cost is paid:

| | ReAct | Plan-and-execute |
|---|---|---|
| Reasoning happens | Every step, re-derived from the full transcript | Once upfront (plus optional replanning) |
| Adapts to a surprising observation | Immediately, mid-step | Only if a replan step is triggered |
| Token cost pattern | Grows with every step, every step pays full reasoning cost | Cheap steady-state execution; occasional expensive replans |
| Best suited for | Tasks where each observation can genuinely change the next move (exploratory search, debugging) | Tasks whose decomposition is usually stable once correctly planned (multi-file refactor with a known shape) |

Neither is strictly better — it is an engineering choice conditioned on how much the task's structure is actually known upfront versus discovered as you go. This same choice reappears, concretely, when deciding whether a coding agent should plan a multi-file change before touching any file, or discover the shape of the change file-by-file.

### 2.4 Reflection: verbal self-critique as a correction signal

ReAct and plan-and-execute both describe how an agent behaves *within a single attempt*. **Reflexion** (Shinn et al., 2023, [arXiv:2303.11366](https://arxiv.org/abs/2303.11366)) addresses what happens *across attempts* at the same task, without ever updating the model's weights.

The mechanism: after a trial fails (a wrong answer, a failing test, an error trace), the agent generates a **verbal self-critique** in natural language describing what went wrong and what to try differently — and stores that critique in an **episodic memory** buffer. On the next attempt at the same (or a related) task, that critique is re-injected into context alongside the original task, so the model's next attempt is conditioned on its own prior failure analysis. This is sometimes loosely called "reinforcement learning," but it is reinforcement entirely at the level of *tokens placed back into context*, not gradient updates to any parameter — a meaningfully different mechanism from fine-tuning, even though the effect (performance improves with repeated attempts) looks superficially similar. Reflexion reported 91% pass@1 on HumanEval, versus GPT-4's 80% without this mechanism, at the time of publication.

This is directly relevant to coding agents: "my test failed, let me read the error and try a different fix" is exactly this mechanism — a test suite is a cheap, automatic, and unambiguous source of the "verbal" (in this case, literally textual stack-trace) feedback that reflection depends on.

### 2.5 Worked trace: a Claude Code turn

Sections 2.1–2.4 described paradigms in the abstract. Here is the literal mechanical structure of one real turn, grounded in Anthropic's tool-use API, as it would play out if you asked Claude Code: *"What does `total()` do in billing.py?"*

**Turn 1 — the model requests a tool.** The API response has `stop_reason: "tool_use"` and a content block shaped exactly like this:

```json
{
  "type": "tool_use",
  "id": "toolu_01A1b2C3d4E5f6",
  "name": "Read",
  "input": { "file_path": "billing.py" }
}
```

**The harness executes the tool locally** (this is not an API call — `Read` runs on your machine) and sends a new request. The *same* conversation now carries a `tool_result` block, which must be sent inside a message with `role: "user"`:

```json
{
  "type": "tool_result",
  "tool_use_id": "toolu_01A1b2C3d4E5f6",
  "content": "def total(items):\n    return sum(i.price for i in items)\n"
}
```

**Turn 2 — the model has what it needs and stops.** `stop_reason` is now `end_turn`, and the content block is plain text: `"total() sums i.price across items."` No further tool call means the loop exits here.

The message list itself grows monotonically — nothing is removed mid-loop:

```text
step  role        content (abridged)
----  ----------  ---------------------------------------------
0     user        "What does total() do in billing.py?"
1     assistant   tool_use: Read(file_path="billing.py")
2     user        tool_result: "def total(items): ..."
3     assistant   "total() sums i.price across items."   <- end_turn, loop exits
```

This same shape — request, `tool_use`, local execution, `tool_result`, repeat — is exactly what the minimal, runnable simulation below demonstrates with a stubbed decision function standing in for the real model call. It is not a real LLM; `decide_next_step` is scripted to return the same two steps as the trace above, so that the *loop mechanism* (growing message list, tool execution, termination check) is something you can run and inspect directly rather than take on faith:

```python
"""Minimal, runnable simulation of the generic agent control loop.
`decide_next_step` stands in for "call the model and parse its response" --
the point is the loop mechanics, not a real model.
"""
from dataclasses import dataclass


@dataclass
class ToolCall:
    name: str
    args: dict


@dataclass
class Step:
    kind: str  # "tool_call" or "final"
    tool_call: ToolCall | None = None
    text: str | None = None


def read_file(path: str) -> str:
    fake_files = {"billing.py": "def total(items):\n    return sum(i.price for i in items)\n"}
    return fake_files.get(path, f"<no such file: {path}>")


TOOLS = {"read_file": read_file}


def decide_next_step(messages: list[dict], step_index: int) -> Step:
    if step_index == 0:
        return Step(kind="tool_call", tool_call=ToolCall("read_file", {"path": "billing.py"}))
    observation = messages[-1]["content"]
    return Step(kind="final", text=f"total() sums i.price across items. Source:\n{observation}")


def run_agent_loop(user_message: str, max_steps: int = 5) -> str:
    messages = [{"role": "user", "content": user_message}]
    for step_index in range(max_steps):
        step = decide_next_step(messages, step_index)
        if step.kind == "final":
            messages.append({"role": "assistant", "content": step.text})
            return step.text
        call = step.tool_call
        messages.append({"role": "assistant", "content": f"tool_call({call.name}, {call.args})"})
        result = TOOLS[call.name](**call.args)
        messages.append({"role": "user", "content": result})
    raise RuntimeError("max_steps exceeded without a final answer")


if __name__ == "__main__":
    print(run_agent_loop("What does total() do in billing.py?"))
```

Running this script actually prints:

```text
total() sums i.price across items. Source:
def total(items):
    return sum(i.price for i in items)
```

Swap `decide_next_step`'s body for a real API call to Claude with a `tools` array, and `read_file` for the real `Read` tool, and this *is* the agent loop — not an analogy for it.

## 3. Tool Use: The Agent's Interface to the World
<!-- tags: agents, mcp -->

Deciding to act is only half the picture. This section covers the mechanics of the action itself: how a tool call is actually represented, transmitted, and executed, and the standardization layer (MCP) that has grown up around this mechanism.

### 3.1 Function/tool calling mechanics

A **tool** (also called a function, in older terminology) is defined to the model as a JSON Schema: a name, a natural-language description, and an `input_schema` describing the shape of valid arguments. This schema is included in every request sent to the model — it is not something the model was necessarily trained on for your specific tool, it's given at request time, which is how agents can define arbitrary custom tools without any fine-tuning.

What *is* trained into the model is the general skill of emitting a syntactically valid, schema-conforming structured block instead of free text, when a tool is relevant and available. This is the mechanical answer to "how is the model steered to call a tool" — it isn't prompted into producing JSON that you then regex out of a wall of text; the model is trained to end its turn with a native structured content block (`tool_use`) whose `input` field is *already parsed JSON* conforming to the schema, no extraction step needed. Anthropic's own guidance on when to reach for a tool at all makes the same point from the other direction:

> "If you're writing a regex to extract a decision from model output, that decision should have been a tool call." — Anthropic, tool use documentation

Anthropic additionally distinguishes three buckets of tools by *where execution happens*, a distinction that matters operationally even though all three look identical as `tool_use` blocks in the transcript:

| Bucket | Who executes it | Example | Note |
|---|---|---|---|
| User-defined client tools | You (your harness) | A custom `run_sql_query` tool you wrote | Fully custom schema and execution |
| Anthropic-schema client tools | You, but with Anthropic's trained-in schema | `bash`, `text_editor`, `memory` | More reliable calling because the model was specifically trained against this exact schema |
| Server-executed tools | Anthropic's infrastructure | `web_search`, `code_execution` | Has its own internal loop server-side; can hit `stop_reason: "pause_turn"` if it reaches an internal iteration cap |

Claude Code's file and shell tools (`Read`, `Edit`, `Bash`) are, mechanically, client tools executed by the harness running on your machine — Anthropic's servers never touch your filesystem. Only the *decision* to call them, and the schema describing how, comes from the model.

### 3.2 MCP: a standard interface between agents and tools

Before any standardization, every agent framework that wanted to use, say, a GitHub integration and a database integration and a Slack integration had to write custom glue code for each framework × each integration — an **N×M problem**: N agent frameworks, M tools, N×M integration points. The **Model Context Protocol** (MCP) is a standard that turns this into N+M: write one MCP server per tool, one MCP client per agent framework, and any client can talk to any server.

MCP's own specification defines a **client-host-server** architecture:

- The **host** is the coordinating application (e.g., Claude Code itself). It creates and owns one or more clients, enforces user consent and security boundaries, and aggregates context across servers before it reaches the model.
- Each **client** maintains a dedicated, isolated 1:1 session with exactly one server — negotiating protocol capabilities, routing requests, handling subscriptions.
- A **server** exposes some combination of three primitives — **tools** (actions the agent can invoke), **resources** (data the agent can read), and **prompts** (reusable prompt templates) — and can run locally as a subprocess or remotely over the network.

```mermaid
flowchart TB
    Host["Host<br/>(e.g. Claude Code)<br/>— owns consent & aggregation —"]
    C1["Client 1<br/>(1:1 isolated session)"]
    C2["Client 2<br/>(1:1 isolated session)"]
    S1["MCP Server:<br/>GitHub"]
    S2["MCP Server:<br/>Postgres"]

    Host --> C1 --> S1
    Host --> C2 --> S2
```
*(Source: [modelcontextprotocol.io, Architecture](https://modelcontextprotocol.io/specification/2025-11-25/architecture).)*

A deliberate design principle worth noting, since it's easy to miss when you only think of MCP as "solving the glue code problem": the spec explicitly isolates sessions from each other — "servers should not be able to read the whole conversation, nor 'see into' other servers." The GitHub server in the diagram above never sees your Postgres queries, and neither server sees your conversation history with the model unless the host explicitly forwards exactly the piece it needs. The N×M-to-N+M integration-cost argument is the headline reason MCP exists, but this per-server isolation is a security boundary that a naive "just give every tool access to everything" integration would not have had for free.

Transport-wise, MCP supports **stdio** (the host launches the server as a local subprocess and exchanges JSON-RPC messages over its stdin/stdout — simple, local, no network exposure) and **Streamable HTTP** (HTTP POST/GET, with optional Server-Sent Events for server-to-client streaming — for remote servers). Both carry the same JSON-RPC-based protocol, and both sides declare supported capabilities (resource subscriptions, prompt templates, sampling support, notifications, …) at session initialization, with features gated behind what was actually negotiated.

### 3.3 Permissions and approval

A tool call that reads a file is low-risk. A tool call that runs an arbitrary shell command or edits a file is not — the "blast radius" of a wrong decision is categorically larger once the agent's tools include write access to a real filesystem or shell. Claude Code's permission system handles this with three rule types evaluated in a fixed precedence: **deny** beats **ask** beats **allow** — a matching `deny` rule always wins even if a more specific `allow` rule also matches, and a matching `ask` rule always prompts even when an `allow` rule would otherwise have let it through silently.

A `PreToolUse` **hook** — a shell command the harness runs before the permission check — can add further logic on top: it can force a deny, force a prompt, or explicitly skip a prompt that would otherwise have appeared. Critically, a hook cannot *bypass* a matching deny or ask rule; hooks add a deterministic layer, they don't replace the permission system underneath.

This distinction — between what the model reasons over and what is deterministically enforced regardless of the model's reasoning — is worth making precise, because it is easy to conflate "the agent has good instructions" with "the agent is safe." `CLAUDE.md` and auto-memory are *context*: text the model reads and may be influenced by, but which it could in principle ignore or misapply, exactly as a human might misread a policy document. Permission rules and hooks are *enforcement*: code that runs independently of what the model "intends" and physically blocks or allows the action regardless of the model's own confidence that it's doing the right thing. If you've worked with any system that separates a written policy from its automated enforcement layer, the shape is familiar: a policy document shapes behavior through being read and (hopefully) followed; an enforcement mechanism constrains behavior whether or not it was read, understood, or agreed with. An agent's instructions-in-context are the former; its permission rules and hooks are the latter — and a safe agent needs both, for the same reason a safe system needs both good documentation and an access-control layer that doesn't depend on anyone having read it.

## 4. Context and Memory Management
<!-- tags: agents, llm -->

Every tool call appends at least two entries to the growing message list, and a real coding task might involve dozens of file reads, edits, and command runs. The context window is finite. This section is about what happens as that finite space fills up, and how an agent keeps working anyway.

### 4.1 The context window as working memory

Every tool result, every file read, every command's stdout becomes tokens appended to the conversation and resent, in full, on every subsequent request — because the model has no memory beyond what's literally in front of it on each forward pass. A session that reads ten files and runs five test commands is not "five actions the model remembers having taken" — it is, mechanically, five actions' worth of transcript the model re-reads from scratch every single turn. This means context consumption is not proportional to the complexity of the task alone; it's proportional to the *verbosity of everything the agent has done so far in this session*, including large file contents and noisy command output that may no longer be relevant to the next decision.

### 4.2 Compaction and summarization

As the context window approaches its limit, Claude Code triggers **auto-compaction** automatically. The strategy is staged rather than a single blunt summarization: it first clears older tool *outputs* (the bulky file contents and command stdout that already did their job informing a past decision), and only summarizes the broader conversation if more headroom is still needed after that. You can also trigger this manually with `/compact [instructions]` (optionally steering what to preserve), and configure the trigger threshold with `/autocompact <token count>` — the defaults are roughly 967K tokens on models with a 1M-token context window, versus the 200K boundary on Sonnet/Opus without extended context.

A detail with real consequences for the policy-vs-enforcement distinction: after compaction, the system prompt and output style configuration still apply, and — this is the important part — the project's `CLAUDE.md` is **re-injected fresh from disk**, not reconstructed from whatever the conversation summary happened to retain. This is precisely why `CLAUDE.md` is a reliable place to put standing instructions and a conversation summary is not: the file is re-read, verbatim, every time; the summary is a lossy compression of an arbitrarily long transcript, and lossy compression of your instructions is not a mechanism you want to depend on for something like "always run the linter before finishing."

```text
context usage over a session, schematic (not to scale)
0%   ────────────────────────────────────────────────── 100% (window limit)
     [sys prompt][CLAUDE.md][turn 1][turn 2]...[turn N]
                                                        ^
                                            auto-compact triggers here:
                                            1. drop old tool OUTPUTS first
                                            2. summarize conversation if still needed
                                            3. re-inject CLAUDE.md fresh from disk
```

### 4.3 Persistent memory across sessions

Compaction manages memory *within* a session. Claude Code also has two complementary mechanisms for memory that survives *across* sessions, both loaded automatically at the start of every conversation:

- **`CLAUDE.md` files** — written by you. Four scopes exist (managed/enterprise policy, user-level `~/.claude/CLAUDE.md`, project-level `./CLAUDE.md`, and local `./CLAUDE.local.md`), and critically they are **concatenated**, not overridden by scope specificity — all four, where present, are loaded together, ordered root-to-working-directory. (This is the exact file this course's own `CLAUDE.md` and `study_framework.md` rely on.)
- **Auto memory** — written by Claude itself, as notes about a given repository. Loaded as an index file, `MEMORY.md`, capped at roughly its first 200 lines / 25KB, with more detailed per-topic files loaded on demand as they become relevant.

The trade-off between this persistent-file memory and the conversational context window itself is a genuine engineering trade-off, not just "more memory is better": a file on disk is cheap to re-read in full every session (bounded, predictable cost) but requires an explicit write — nothing ends up there unless something, you or the agent, deliberately puts it there. Conversational context is "free" in the sense that everything that happens is automatically present, but it is bounded by the window and degrades under compaction. This is the same shape of trade-off you'd recognize from caching a derived value to disk versus recomputing it from a live, evolving upstream state: the cached copy is stable and cheap to reread but can go stale or incomplete unless something maintains it; the live state is always current but bounded and costly to recompute from scratch, and here, with compaction, outright lossy once it exceeds capacity.

## 5. What Makes Coding Agents Different
<!-- tags: agents, agentic-engineering, tooling -->

Sections 1–4 described agents generally. This section is the chapter's requested center of gravity: what specifically distinguishes a *coding* agent like Claude Code from a general-purpose agent built from the same five components.

### 5.1 Codebase navigation as a retrieval problem

A coding agent working on an unfamiliar repository faces a retrieval problem: given a task ("fix the bug in the billing flow"), find the relevant code among possibly thousands of files. You've seen one answer to "retrieval" before, from RAG coursework: precompute embeddings for chunks of the corpus, and at query time, retrieve the nearest neighbors by vector similarity. Claude Code's default answer is different — **agentic retrieval**: the model issues `grep`/`glob`/`Read` calls itself, inspects what comes back, and decides what to look at next based on that observation. "Find the billing flow" might become: glob for files with "billing" in the name, grep for a specific function name mentioned in an error message, read the file that import statement pointed to, and so on — a chain of tool calls where each one's target is chosen using the *result* of the previous one.

| | Embedding-based RAG retrieval | Agentic grep/glob/read navigation |
|---|---|---|
| Freshness | Stale until the index is rebuilt | Always current — reads the live filesystem |
| Precision | Chunk boundaries can cut a function or class in half, losing context | Reads whole files or precise line ranges; no boundary loss |
| Cost pattern | Expensive once, upfront (embed + index); cheap per query | No upfront cost; cost is paid per task, in extra tool-call round trips |
| Best suited for | Huge, relatively static corpora where upfront indexing amortizes well | Live, fast-changing repositories where an index would constantly be stale |

Neither displaces the other outright — large, mature Claude Code deployments on very large monorepos do combine agentic navigation with some retrieval tooling — but the *default* mechanism in Claude Code is agentic, not embedding-based, precisely because source code changes far faster than a static index could track, and losing a function to a chunk boundary is a much more damaging failure mode for code than it typically is for a paragraph of prose.

### 5.2 Diffs and patches as the action space

Having found the relevant code, the agent needs to change it. The naive action is "regenerate the whole file" — simple to specify, but expensive in tokens for large files and risky, because a full-file rewrite can silently drop or alter code the model didn't intend to touch, and the diff against the original is not obvious from the output alone.

Claude Code's `Edit` tool (and Anthropic's trained-in `text_editor` tool, named `str_replace_based_edit_tool` in the API) instead operates as a **targeted replace**: specify the exact old text and its exact replacement, and the tool applies that change surgically. Concretely, the model does **not** give line-number instructions like "replace lines 10–15" for this kind of edit: the tool's dominant command, `str_replace`, takes an `old_str` and a `new_str` and matches by **exact text** — including whitespace and indentation — not by position; the harness finds that exact string in the file and swaps it for the new one. (The same tool's `insert` command is the one real exception, and it *is* line-number-based — `insert_line: 0, insert_text: "..."` — but it's used only for adding genuinely new content, like a module docstring, not for fixing existing lines.)

Here is a real, documented example of `str_replace` fixing an actual bug — a missing colon ending a Python `for` statement in `primes.py`:

```json
{
  "type": "tool_use",
  "name": "str_replace_based_edit_tool",
  "input": {
    "command": "str_replace",
    "path": "primes.py",
    "old_str": "for num in range(2, limit + 1)",
    "new_str": "for num in range(2, limit + 1):"
  }
}
```

*(Source: [Anthropic, Text editor tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/text-editor-tool).)* One character changed (the added colon) — not the file, and not even the whole line as a blind overwrite; the model's output *is* this small old/new string pair, so there is nothing larger for the harness to apply in the first place. Claude Code's own `Edit` tool follows the same old-string/new-string philosophy (plus a `replace_all` option for renaming across a file) — a related but separately implemented tool, not literally this Anthropic-trained one, applying the identical underlying idea.

This has three concrete advantages that matter specifically for code: it's **token-cheap** (you pay for the changed lines, not the whole file), it's **verifiable** (a diff of "this string became that string" is trivially reviewable, in a way a full-file regeneration is not, and it composes naturally with `git diff`), and it's **reversible** (undoing a precise edit, or `git revert`ing it, is unambiguous — undoing "the model rewrote the file" requires reconstructing what was actually different). This is the action-space analogue of the observation-space argument in 5.1: precision matters more for code than for prose, on both the reading and the writing side.

### 5.3 Tests and type-checkers as automatic feedback

Anthropic's own framing of what makes agents work at all is that they "gain 'ground truth' from the environment at each step (such as tool call results or code execution) to assess its progress." For a coding agent, the single richest source of this ground truth is a **test suite** or **type-checker**: running it produces a deterministic, unambiguous pass/fail (or type-error) signal with no human in the loop required to interpret it.

A distinction worth making precise here, since "runs the tests" can read as if testing is something built into the agent: it is not, and ownership splits cleanly in two. **The tests and type-checker themselves are ordinary, developer-authored artifacts already in the codebase** — pytest files, a mypy or tsconfig setup, a CI config — exactly the "codebase's own tests and types" referenced above; nothing about the agent invents a testing framework or a type system from nothing. **What the agent supplies is the judgment call of when and how to invoke them**: discovering the right command for a given repository (reading a `Makefile`, `package.json`, or a `CLAUDE.md` instruction rather than assuming one universal command exists), deciding which subset of tests is relevant to the change just made rather than always running the entire suite, and — when asked, or when it judges a change is undertested — writing *new* tests as part of its own output, using the text editor's `create` command exactly as it would for any other file. So the honest answer is "both, for different halves of the problem": the check itself is normally a standing, human-specified artifact; deciding to run it, which one, and whether to extend it is the agent's own decision, made the same way every other tool call in this chapter's loop is made.

This is ReAct's **Observation** step and Reflexion's **verbal feedback** mechanism, specialized to code: the agent makes an edit (Act), runs the tests (environment step), reads the failure output (Observation / verbal critique), and tries a different fix informed by that specific failure — the exact "read the error, try again" loop that makes iterative debugging by an agent possible at all. Compare this to a domain without such a signal — say, "make this prose more persuasive" — where there is no equivalent of `pytest` to tell the agent, unambiguously, whether it succeeded. Coding agents are unusually well-suited to iterative self-correction precisely because so much of software has this kind of cheap, automatic, machine-checkable feedback built in — and a coding agent's effectiveness on a given codebase tracks, in practice, how good that codebase's own tests and types are, not just how capable the model is.

### 5.4 Sandboxing and stronger safety rails

Coding agents push harder on the *enforcement* side of the allow/ask/deny permission model than, say, a read-only research agent would need to, because the blast radius of a wrong shell command or a wrong file write is categorically larger than the blast radius of a wrong web search: `rm -rf`, a destructive database migration, or a credential leaked into a committed file are all one `Bash` tool call away unless something stops them. In practice this means coding agents are commonly run with tool execution inside a **sandbox** (a container or restricted execution environment) as a second, independent layer beneath the permission-rule layer — so that even a tool call that *was* approved (correctly or not) is still physically constrained in what it can reach: a contained filesystem, no unrestricted network egress, no access to credentials outside what the task actually needs. This is defense in depth applied to an agent's tools component: the permission system decides whether a call is *allowed to be attempted*; the sandbox decides what that call is *physically capable of doing* even once attempted — two independent layers, so that a failure or bypass of one doesn't automatically mean total compromise.

### 5.5 A pointer forward: sub-agents

Everything in this chapter has described a single model, inside a single loop, working in a single growing context. Claude Code can also spawn a **sub-agent**: a separate agent instance with its own fresh context window (no conversation history, no files the parent has already read) and its own restricted system prompt and tool access, which does some bounded piece of work and returns *only its final report* to the parent — none of its intermediate tool calls, search results, or file reads pollute the parent's context. The exact use case is delegation for context isolation: "use one when a side task would flood your main conversation with search results, logs, or file contents you won't reference again."

This is a second axis of the memory-management problem — instead of managing one growing context via compaction, you isolate a sub-task into a *separate* context entirely — and it's also the entry point into genuinely multi-agent systems (several sub-agents working concurrently, agents coordinating with each other). Both of those are substantial enough topics that they're deliberately out of scope here and left for a future chapter; the point to take away now is just that "an agent" need not mean "exactly one context window for the whole task."

## 6. Design Space and Trade-offs
<!-- tags: agents -->

Everything so far has described *how* agents work. This closing section is about *when you should want one* — grounding the preceding mechanics in actual engineering judgment, since an agent is a choice with real costs, not a strictly-better default over simpler alternatives.

### 6.1 Autonomy vs. control

The workflow/agent distinction is really one end of a spectrum, not a binary. A fixed pipeline has zero autonomy and maximal predictability. A fully autonomous agent — one where the LLM "maintains control over how it accomplishes tasks" — has maximal flexibility and correspondingly less predictability: you know the goal you gave it, but not the exact sequence of actions it will take to get there. The allow/ask/deny permission model is a concrete, tunable control on exactly this axis for a given agent: more `ask` rules trade autonomy (the agent must pause and wait for a human) for control (a human reviews before anything risky happens), and more `allow` rules trade the reverse. There is no universally correct point on this spectrum — a greenfield prototype and a production payments system warrant very different defaults, with the same underlying agent.

### 6.2 Cost, latency, and reliability

ReAct pays a full reasoning cost on every step, since it re-derives from the whole transcript each time. Here is that cost made concrete. Suppose each agent turn costs 2,000 input tokens of growing transcript plus 300 output tokens for the model's reasoning and tool call, and each round trip (model call + tool execution) takes about 3 seconds of wall-clock latency. A task that resolves in a single LLM call is then a baseline of one round trip: 3 seconds and 2,300 tokens. The same task, handled by an agent that takes 8 turns to find the right file, make the edit, and verify it with a test run, costs roughly:

$$
\text{latency} \approx 8 \times 3\text{s} = 24\text{s}, \qquad \text{tokens} \approx \sum_{i=1}^{8}\big(2000i + 300\big) \approx 74{,}400 \text{ tokens}
$$

The token sum grows roughly quadratically in the number of turns specifically *because* each turn resends the entire growing transcript — turn 8 alone resends roughly everything turns 1 through 7 produced, so the sum is dominated by the later, largest terms. (Prompt caching, which lets a provider reuse the unchanged prefix of a transcript across turns instead of reprocessing it from scratch, is the standard production mitigation for this specific cost — worth knowing it exists, though its mechanics are beyond this chapter's scope.) This is the numeric substance behind Anthropic's own framing: "agentic systems often trade latency and cost for better task performance" — against the single-call baseline above, an 8-turn agent is, by this estimate, $24\text{s} / 3\text{s} = 8\times$ the latency and $74{,}400 / 2{,}300 \approx 32\times$ the raw token cost of a single call that happened to get the right answer immediately — the latency ratio is linear in the number of turns, while the token ratio is driven up further by each turn resending the whole growing transcript. This is in exchange for being able to tackle tasks a single call simply cannot do correctly in one shot (because it requires information — like the actual current contents of a specific file — that a single call has no way to obtain).

### 6.3 Error accumulation and verification

Every step's output is the next step's input — the same loop structure, now viewed as a liability rather than a feature. If step 3 misreads a file and acts on a wrong assumption, step 4 inherits that wrong assumption as part of its context, and the error can silently compound rather than surface — unless something in the loop can actually catch it. Tests and type-checkers are exactly this catching mechanism for coding agents specifically: a failing test after an edit is a forcing function that makes a compounding error visible *before* the loop terminates, rather than only after a human notices in review. Anthropic's own guidance is blunt about the operational consequence: agentic systems' trade of latency and cost for capability comes with "higher costs, and the potential for compounding errors," requiring "extensive testing in sandboxed environments, along with the appropriate guardrails" — i.e., sandboxing and a permission layer are not optional hardening, they're load-bearing parts of making an autonomous multi-step loop safe to run at all.

### 6.4 When an agent is the wrong tool

Everything in this chapter has been in service of agents, but the workflow/agent distinction cuts both ways: a **workflow** — a fixed, predefined code path through one or more LLM calls — is the better choice whenever the task's structure is already fully known and doesn't depend on information only discoverable at run time. A deterministic ETL job, a fixed-format document-to-JSON extraction, or a single well-specified rewrite of one given file are all tasks where you, the engineer, already know the exact sequence of steps required — handing that sequence to an agent to *rediscover*, turn by turn, at real latency and token cost, buys you nothing but spend and a new source of error-accumulation risk for a decision that didn't need to be made dynamically in the first place. The deciding question is not "is this task hard" but "does the right sequence of actions depend on information I don't have until I'm partway through the task" — if yes, that's exactly the dynamic control-flow an agent provides; if no, a workflow gets you the same result with a fixed, predictable, cheaper, and more reviewable code path.

## Key Takeaways
- An agent is not a different or smarter model — it is five pieces of infrastructure (model, tools, control loop, memory strategy, termination condition) wrapped around an ordinary LLM, where the loop keeps calling the model until the model itself decides it's done.
- The core distinction from a plain LLM call is dynamic control flow: a workflow's sequence of steps is fixed by the code that orchestrates it; an agent's sequence is decided, turn by turn, by the model itself.
- ReAct interleaves reasoning and acting at every step, grounding each new decision in the latest real observation; plan-and-execute decomposes upfront and executes against a largely fixed plan; reflection carries a verbal self-critique forward across attempts, as context rather than as a weight update.
- A tool call is a structured, schema-conforming block the model is trained to emit (`tool_use`), executed by the harness (not by the model provider, for client-side tools), with its result serialized back into context as a `tool_result` before the loop continues.
- MCP turns an N-agent-framework × M-tool integration problem into N+M by standardizing a client-host-server protocol, while also enforcing session isolation between servers as a deliberate security property, not just a convenience.
- The context window is finite working memory; Claude Code manages its growth within a session via staged auto-compaction (drop old tool outputs, then summarize), and across sessions via persistent, disk-backed files (`CLAUDE.md`, auto memory) that are re-read fresh rather than reconstructed from a lossy summary.
- Coding agents differ from general agents in having unusually strong automatic feedback (tests, type-checkers) that closes the loop without a human, a precise and reversible action space (diffs/patches rather than full-file rewrites), and a correspondingly larger blast radius that demands sandboxing and permission enforcement as load-bearing safety mechanisms, not optional hardening.
- Agentic autonomy is a real engineering trade-off, not a free upgrade: more turns mean more latency, cost growing roughly quadratically in turns under naive context resending, and more opportunity for a single early error to compound silently before anything catches it.
- The right question when choosing between a workflow and an agent is whether the correct sequence of actions depends on information only discoverable at run time — if the sequence is already fully known upfront, a fixed workflow is strictly cheaper and more predictable.

## References
- Yao, S. et al. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models*. [arXiv:2210.03629](https://arxiv.org/abs/2210.03629)
- Wang, L. et al. (2023). *Plan-and-Solve Prompting: Improving Zero-Shot Chain-of-Thought Reasoning by Large Language Models*. [arXiv:2305.04091](https://arxiv.org/abs/2305.04091)
- Shinn, N. et al. (2023). *Reflexion: Language Agents with Verbal Reinforcement Learning*. [arXiv:2303.11366](https://arxiv.org/abs/2303.11366)
- Anthropic. *Building Effective Agents*. https://www.anthropic.com/engineering/building-effective-agents
- Anthropic. *Tool use overview*. https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview
- Anthropic. *How tool use works*. https://platform.claude.com/docs/en/agents-and-tools/tool-use/how-tool-use-works
- Anthropic. *Text editor tool*. https://platform.claude.com/docs/en/agents-and-tools/tool-use/text-editor-tool
- Model Context Protocol. *Architecture*. https://modelcontextprotocol.io/specification/2025-11-25/architecture
- Claude Code documentation. *Memory*. https://code.claude.com/docs/en/memory
- Claude Code documentation. *Context window*. https://code.claude.com/docs/en/context-window
- Claude Code documentation. *Permissions*. https://code.claude.com/docs/en/permissions
- Claude Code documentation. *Hooks*. https://code.claude.com/docs/en/hooks
- Claude Code documentation. *Sub-agents*. https://code.claude.com/docs/en/sub-agents
