---
course: agentic_engineering
chapter: 2
title: Multi-Agent Systems
tags: [agents, agentic-engineering, mcp, tooling]
prerequisites: [1]
status: reviewed
last_revised: 2026-10-19
---

# Multi-Agent Systems

## Learning Objectives
- Explain why and when splitting work across multiple agent loops helps, in terms of context isolation, parallelization, and specialization.
- Trace the mechanics of hierarchical orchestrator-worker systems, including Claude Code's sub-agent dispatch and Anthropic's multi-agent Research architecture.
- Compare hierarchical orchestration, sequential pipelines, peer-to-peer handoff, and blackboard coordination as distinct multi-agent topologies.
- Describe multi-agent debate and ensemble voting as a reconciliation-based pattern distinct from the above.
- Contrast MCP (tool-to-agent) and A2A (agent-to-agent) as two different standardization layers in the agentic stack.
- Quantify the cost and latency overhead multi-agent systems introduce relative to a single agent, and identify their characteristic failure modes.
- Evaluate when a task's structure justifies a multi-agent system versus when it's better served by a single agent with full context.

## Table of Contents
- [1. From Single Agent to Multi-Agent: Why Split the Work?](#1-from-single-agent-to-multi-agent-why-split-the-work)
  - [1.1 Recap: sub-agents as context isolation](#11-recap-sub-agents-as-context-isolation)
  - [1.2 Three reasons to split work](#12-three-reasons-to-split-work)
  - [1.3 A taxonomy preview](#13-a-taxonomy-preview)
- [2. Hierarchical Orchestration: Orchestrator-Worker](#2-hierarchical-orchestration-orchestrator-worker)
  - [2.1 Orchestrator mechanics: decomposition, dispatch, synthesis](#21-orchestrator-mechanics-decomposition-dispatch-synthesis)
  - [2.2 Claude Code's sub-agent dispatch](#22-claude-codes-sub-agent-dispatch)
  - [2.3 Case study: Anthropic's multi-agent Research system](#23-case-study-anthropics-multi-agent-research-system)
- [3. Sequential Pipelines](#3-sequential-pipelines)
  - [3.1 Fixed-sequence composition](#31-fixed-sequence-composition)
  - [3.2 When a clean stage boundary beats dynamic orchestration](#32-when-a-clean-stage-boundary-beats-dynamic-orchestration)
- [4. Decentralized Coordination: Peer-to-Peer, Blackboard, and Debate](#4-decentralized-coordination-peer-to-peer-blackboard-and-debate)
  - [4.1 Peer-to-peer handoff](#41-peer-to-peer-handoff)
  - [4.2 Blackboard coordination](#42-blackboard-coordination)
  - [4.3 Multi-agent debate and ensemble voting](#43-multi-agent-debate-and-ensemble-voting)
- [5. Protocols for Agent-to-Agent Communication](#5-protocols-for-agent-to-agent-communication)
  - [5.1 Recap: what MCP does and doesn't solve](#51-recap-what-mcp-does-and-doesnt-solve)
  - [5.2 A2A: capability discovery and task exchange between agents](#52-a2a-capability-discovery-and-task-exchange-between-agents)
- [6. Production Reality: Cost and Failure Modes](#6-production-reality-cost-and-failure-modes)
  - [6.1 The cost multiplier](#61-the-cost-multiplier)
  - [6.2 Coordination overhead](#62-coordination-overhead)
  - [6.3 Failure modes](#63-failure-modes)
  - [6.4 When multi-agent is the wrong tool](#64-when-multi-agent-is-the-wrong-tool)

## 1. From Single Agent to Multi-Agent: Why Split the Work?
<!-- tags: agents -->

A single agent is one model, one control loop, one growing context window. This chapter is about what changes, mechanically and economically, when a task is handled by *more than one* agent loop at once — multiple agents, each with its own context, coordinating toward a shared goal.

### 1.1 Recap: sub-agents as context isolation

A **sub-agent** is a separate agent instance with its own fresh context window, its own restricted system prompt and tools, which does bounded work and returns only its final report to the parent — none of its intermediate tool calls or search results pollute the parent's context. Sub-agents are often introduced narrowly, as a way to manage memory (isolate instead of compact). This chapter treats the *general case* that observation opens onto: once an agent can delegate to another agent, you have a design space of how multiple agents coordinate, not just a memory trick.

### 1.2 Three reasons to split work

A single agent with a single context window is, holding capability fixed, always *simpler* — fewer moving parts, one transcript to read, one failure surface. Splitting work into multiple agents is a deliberate complexity trade that only pays for itself for one of three concrete reasons:

- **Context isolation at scale.** A single agent's context window is one shared budget across everything it has read or done. A task that genuinely needs to read ten large files just to extract one fact each would spend that whole budget on now-irrelevant detail. Delegating "read this file and extract fact X" to a sub-agent means only the fact — not the file — returns to the parent's context. Ten sub-agents, each reading one large file, keep the parent's context ten files lighter than a single agent that read all ten itself.
- **Parallelization.** A single agent's wall-clock latency is roughly the number of turns times the per-turn round trip, because a single control loop is inherently sequential — turn 2 cannot start until turn 1's result is back. If three independent sub-questions can be investigated at the same time, by three agents running concurrently, the wall-clock cost is roughly the *slowest* one, not the sum of all three.
- **Specialization.** A single agent's system prompt and tool access are one configuration serving the entire task. A task with genuinely distinct phases (plan, implement, review) can give each phase an agent configured specifically for it — different instructions, different (and more tightly restricted) tools, different models even — rather than one generalist configuration asked to context-switch between modes.

These three reasons are independent and often overlap in a real system, but it's worth keeping them conceptually separate: a system justified purely by parallelization has a different failure mode (coordination overhead between concurrent workers) than one justified purely by specialization (closer to a question of whether the sequence of specialized stages should be fixed or dynamically decided).

### 1.3 A taxonomy preview

"Multi-agent system" is not one architecture — it's a family, differing in exactly one structural question: **who talks to whom, and who decides what happens next?**

```mermaid
flowchart TB
    subgraph H["Hierarchical"]
        O1["Orchestrator"] --> W1["Worker"]
        O1 --> W2["Worker"]
        O1 --> W3["Worker"]
    end
    subgraph P["Pipeline"]
        A1["Agent A"] --> A2["Agent B"] --> A3["Agent C"]
    end
    subgraph D["Peer-to-peer"]
        X1["Agent X"] -->|"handoff"| X2["Agent Y"]
        X2 -->|"handoff"| X3["Agent Z"]
    end
    subgraph B["Blackboard"]
        BB["Shared blackboard"]
        K1["Agent"] <--> BB
        K2["Agent"] <--> BB
        K3["Agent"] <--> BB
    end
```

Hierarchical orchestration has one agent that decides decomposition and owns synthesis; workers never talk to each other. A pipeline is a fixed chain — simpler than hierarchical because no agent dynamically decides who runs next. Peer-to-peer handoff has no fixed hierarchy of control, but, as you'll see, still runs inside a single centralized process. Blackboard coordination replaces direct agent-to-agent communication entirely with a shared piece of state. Debate and voting are a fifth pattern again, where agents don't coordinate *during* the work at all — only a reconciliation step afterward combines independently produced results.

## 2. Hierarchical Orchestration: Orchestrator-Worker
<!-- tags: agents, agentic-engineering -->

This is the dominant multi-agent pattern in production coding and research agents today. This section covers the actual mechanics in depth.

### 2.1 Orchestrator mechanics: decomposition, dispatch, synthesis

A hierarchical system has one **orchestrator** (sometimes called a lead agent) and one or more **workers** (sub-agents). The orchestrator's job, in three steps, is:

1. **Decompose** the task into subtasks that are (ideally) independent of each other — each one answerable without needing the result of another.
2. **Dispatch** each subtask to a worker, in parallel where the decomposition allows it, each worker getting its own fresh context containing only what it needs for its specific subtask.
3. **Synthesize** the workers' individual reports into one coherent final answer or action.

The latency argument above is concrete enough to run and time. This minimal simulation dispatches three stubbed "sub-agents" (each a sleep call standing in for a real agent's LLM-plus-tool loop) concurrently with a thread pool, then synthesizes their results:

```python
"""Minimal, runnable simulation of orchestrator-worker fan-out/fan-in.
`run_subagent` stands in for a real sub-agent's full loop (LLM calls +
tool use); it's a sleep here so the point -- parallel dispatch collapses
wall-clock time to roughly the SLOWEST worker, not the sum of all of
them -- is something you can time and see, not take on faith.
"""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed


def run_subagent(subtask: str, work_seconds: float) -> str:
    start = time.time()
    time.sleep(work_seconds)  # stands in for a real sub-agent's LLM+tool loop
    return f"[{subtask}] done in {time.time() - start:.2f}s"


def orchestrate(subtasks: dict[str, float]) -> str:
    results = {}
    with ThreadPoolExecutor(max_workers=len(subtasks)) as pool:
        futures = {pool.submit(run_subagent, name, secs): name for name, secs in subtasks.items()}
        for future in as_completed(futures):
            name = futures[future]
            results[name] = future.result()
    ordered = [results[name] for name in subtasks]
    return "SYNTHESIS: " + " | ".join(ordered)


if __name__ == "__main__":
    subtasks = {"pricing model": 0.3, "competitor X": 0.5, "competitor Y": 0.2}
    wall_clock_start = time.time()
    print(orchestrate(subtasks))
    elapsed = time.time() - wall_clock_start
    print(f"wall-clock: {elapsed:.2f}s (vs. {sum(subtasks.values()):.2f}s if run sequentially)")
```

Running this script actually prints:

```text
SYNTHESIS: [pricing model] done in 0.31s | [competitor X] done in 0.51s | [competitor Y] done in 0.21s
wall-clock: 0.51s (vs. 1.00s if run sequentially)
```


### 2.2 Claude Code's sub-agent dispatch

Claude Code's `Agent` tool (also referred to as the Task tool) implements exactly this pattern, with specific, documented mechanical limits worth knowing before you rely on them:

- **Parallel dispatch is real, not just conceptual**: a parent turn can spawn multiple sub-agents that run concurrently, each investigating an independent piece of the task.
- **Default execution is in the background**: the parent doesn't block synchronously waiting on a sub-agent; results return as a completion notification in a later turn, and the parent reports them once that notification arrives.
- **A concurrency limit of 20** sub-agents by default (configurable via `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`) — attempting to exceed it surfaces an explicit "concurrent subagent limit reached" error rather than silently queuing.
- **Nesting is allowed but bounded**: a sub-agent can itself spawn further sub-agents, up to 3 layers deep below the main conversation by default (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`; set to 1 to disable nesting entirely). At the depth limit, the `Agent` tool itself is withheld from further sub-agents, which is a hard structural guard against runaway recursive delegation rather than a soft convention.

(Source: [Claude Code documentation, *Sub-agents*](https://code.claude.com/docs/en/sub-agents).)

The bullets above describe *limits*; here is the mechanism itself — how the orchestrator knows a given sub-agent type exists, how it actually spawns one, what the sub-agent receives, and what comes back.

**Discovery: how the orchestrator knows which sub-agent types exist.** Sub-agents are defined as Markdown files with YAML frontmatter (in `.claude/agents/` for a project, `~/.claude/agents/` across all projects, or supplied by a plugin), each with at minimum a `name` and a `description`:

```yaml
---
name: code-reviewer
description: Reviews code for quality, correctness, and best practices
tools: Read, Grep, Glob, Bash
model: sonnet
---
<the sub-agent's own system prompt, as Markdown body>
```

These `description` fields — not the full system prompt bodies — are injected into the orchestrator's own context as a roster of "agents I could delegate to." The orchestrator doesn't browse a directory at run time; it reasons over this roster exactly like it reasons over any tool's schema, matching the current task against whichever description looks most relevant, which is why writing a precise, distinguishing `description` is the whole lever a configuration author has over when a given sub-agent actually gets used.

**Dispatch: what's actually passed.** The orchestrator calls an `Agent` tool whose parameters work exactly like any other tool call's structured arguments, applied here to delegation: a `subagent_type` naming which configuration to instantiate, a `task` string that is the delegation prompt (the specific instructions for this invocation, not the sub-agent's standing system prompt), and optional overrides (`model`, `effort`, `isolation`). On startup, the sub-agent's own context is assembled from several sources at once: its own frontmatter-defined system prompt (not the orchestrator's), the `task` string as its first message, the full `CLAUDE.md` hierarchy unless explicitly suppressed, a snapshot of git status, and the tools listed in its `tools` field — a deliberately smaller, independent context of its own, not a copy of or a view into the orchestrator's.

**Return: what actually comes back.** The result is not free text alone — it's a structured object:

```json
{
  "type": "agent_result",
  "agent_id": "agt-abc123xyz",
  "agent_type": "code-reviewer",
  "output": "Found 3 security issues: 1) Missing input validation on the login endpoint...",
  "partial": false,
  "is_cut_off": false
}
```

`output` is the sub-agent's final free-text report — the only thing that actually re-enters the orchestrator's context; everything the sub-agent read or tried along the way stays behind. `partial: true` marks a report that was cut short by the sub-agent's own turn limit rather than a clean finish, and `agent_id` makes the sub-agent resumable — the orchestrator can send it a follow-up via a message addressed to that id, rather than only ever being able to re-run it from scratch. Foreground sub-agents return this object synchronously as the tool's result; background ones (the default) deliver the same object later, wrapped in a completion notification rather than blocking the orchestrator's current turn.

### 2.3 Case study: Anthropic's multi-agent Research system

Anthropic's own engineering writeup on the multi-agent system behind Claude's Research feature is a rare, detailed, real-production description of exactly this pattern at scale.

The architecture: a **lead agent** receives the user's query, develops a research strategy, and spawns **subagents** to explore different aspects of it simultaneously. Each subagent is given, explicitly, its own context window plus an objective, an expected output format, guidance on which tools/sources to use, and clear boundaries on what it is and isn't responsible for — i.e., the decomposition step is not left implicit; each subagent's prompt makes its slice of the task precise enough to execute independently. The lead agent doesn't fix the number of subagents in advance — it scales dispatch to task complexity, with prompted guidance roughly like: simple fact-finding needs one agent making a handful of tool calls, a direct comparison might warrant two to four subagents, and genuinely complex, open-ended research might use more than ten.

After the subagents report back, the lead agent **synthesizes** their results into a single answer — and then, as a further specialization step, hands the synthesized answer to a dedicated **CitationAgent** whose sole job is to locate and attach citations, rather than asking the lead agent to do both synthesis and citation-finding in the same pass.

On error handling: the system uses retry logic and regular checkpoints, so a failure partway through resumes from the point of failure rather than restarting the entire research task from scratch, and tool failures are surfaced back to the model as part of its context so it can adapt its strategy rather than the failure being silently swallowed or crashing the whole run.

## 3. Sequential Pipelines
<!-- tags: agents -->

Hierarchical orchestration has one agent dynamically deciding decomposition and dispatch at run time. A **pipeline** removes that dynamism: a fixed, predetermined sequence of agents, each one specialized for its stage, where stage $i$'s output becomes stage $i+1$'s input.

### 3.1 Fixed-sequence composition

A plan agent (figures out what changes are needed and in what order) feeds a code agent (writes the actual diffs), which feeds a review agent (checks the diffs against the plan and the codebase's conventions) — three agents, each configured with its own system prompt, its own tool access (the plan agent might not need `Edit` at all; the review agent might be read-only by design, not just by convention), and critically, a fixed order that doesn't change based on what any of them finds.

This raises a question the **workflow vs. agent** distinction doesn't resolve on its own: a workflow is a fixed, predefined sequence of steps decided by code, while an agent is a loop where the model itself decides, turn by turn, what happens next — so *is a pipeline of agents a workflow, or an agent?* The answer is **both, at two different levels of the system**. Each individual stage — the plan agent, the code agent, the review agent — is internally an agent exactly as just defined: each one runs its own loop, decides turn by turn what tool calls to make, and terminates on its own. But the *sequence in which the stages run* is fixed by the orchestrating code, not decided dynamically by any model — which is precisely the definition of a workflow. "Agent" and "workflow" are not properties of a whole system; they are properties of a specific level of control flow, and a pipeline is the clearest case where both labels correctly apply simultaneously, one to each level.

```mermaid
flowchart LR
    T["Task"] --> PA["Plan agent<br/>(own loop, own tools)"]
    PA --> CA["Code agent<br/>(own loop, own tools)"]
    CA --> RA["Review agent<br/>(own loop, read-only tools)"]
    RA --> Out["Final result"]
```

### 3.2 When a clean stage boundary beats dynamic orchestration

A pipeline is the right choice exactly when the workflow-vs-agent question resolves in favor of "workflow" *at the level of which agent runs next* — i.e., when the sequence of specialized stages a task needs is already known upfront and doesn't depend on information only discoverable mid-task. "Plan, then implement, then review" is a stable sequence for most coding tasks; a pipeline encodes that stability directly, which buys the same benefits a fixed workflow has over a dynamic agent generally: predictability, cheaper (no orchestrator LLM call just to decide "what agent should run next," since that's fixed), and easier to review and test stage-by-stage.

The trade-off is exactly the mirror image: if a task's shape genuinely isn't known upfront — the right next specialized agent to invoke depends on what an earlier stage actually found — a fixed pipeline either can't express that dynamism at all, or has to special-case it with conditional logic bolted onto the fixed sequence, at which point you've reinvented a (worse, ad hoc) version of a hierarchical orchestrator, whose entire purpose is making exactly that kind of dynamic routing decision natively.

## 4. Decentralized Coordination: Peer-to-Peer, Blackboard, and Debate
<!-- tags: agents -->

The patterns covered so far both have a clear locus of control: an orchestrator that owns decomposition and synthesis, or a fixed sequence baked into the orchestrating code. This section covers three patterns that are often lumped together as "decentralized" but coordinate in three genuinely different ways — worth distinguishing precisely, because they fail in different ways.

### 4.1 Peer-to-peer handoff

The peer-to-peer or **handoff** pattern — the model popularized by OpenAI's Agents SDK, a production evolution of OpenAI's earlier experimental "Swarm" framework — gives agents symmetric standing: no agent is designated the permanent orchestrator, and control can pass from any agent to any other agent it's been configured to hand off to.

Mechanically, a handoff is **literally a tool call**: handing off to a "Refund Agent" is exposed to the currently active agent as an ordinary tool, named something like `transfer_to_refund_agent`. Invoking it doesn't trigger a side effect the way `Read` or `Bash` would — instead, the runtime interprets that specific tool call specially: it switches which agent's system prompt and tool set are active for the next step of the *same* underlying loop.

This mechanical detail corrects a real misconception the word "decentralized" invites: there is still exactly **one centralized runtime loop** driving the conversation — "handoffs stay within a single run." What's decentralized is the *agent definitions*: there's no fixed hierarchy saying agent A always calls agent B; any agent can hand off to any other agent it's configured with. By default, the agent receiving a handoff sees the *entire* prior conversation history (an explicit `input_filter` can restrict or transform what carries forward) — so unlike a sub-agent's deliberately fresh, isolated context, a handoff by default shares the full context rather than isolating it. This is the precise way peer-to-peer handoff differs from hierarchical orchestration: hierarchical workers get a clean, isolated slice of context chosen by the orchestrator; peer-to-peer handoff, by default, keeps everything, trading context isolation for simpler continuity of conversation.

```mermaid
flowchart LR
    U["User"] --> X["Triage agent<br/>(active)"]
    X -->|"tool call: transfer_to_refund_agent<br/>(full history carries forward by default)"| Y["Refund agent<br/>(now active)"]
    Y -->|"tool call: transfer_to_triage_agent"| X
```

A concrete scenario makes this worth having: a customer writes *"My order arrived. I want a refund. Also, there's another purchase in my account I don't recognize."* — one message, two unrelated problems, neither of which the general-purpose triage agent is configured to resolve itself. Hierarchical orchestration would dispatch both as parallel sub-tasks to isolated workers and synthesize their reports; handoff instead passes the *entire conversation* forward, serially, to whichever specialized agent should own the next problem — first to a refund agent, then, once that's resolved, to a fraud agent, each one seeing everything said so far rather than a curated slice of it.

Three points the question of "how does this actually work" collapses to, concretely:

- **Who knows which agents exist to hand off to?** Unlike Claude Code's sub-agents, where the orchestrator *dynamically* matches a task against a roster of descriptions at run time, an Agents-SDK-style agent is **pre-wired** with an explicit list of the specific agents it's allowed to transfer to, fixed by whoever configured it — the triage agent's code lists `handoffs=[refund_agent, fraud_agent]` directly; there is no run-time discovery step at all, only a run-time *choice* among a fixed, known set.
- **When does a handoff happen, and is this still the same control loop?** Yes — nothing new is introduced here mechanically. A handoff is just an ordinary tool call, so it can happen on any turn the currently active agent's model chooses to make that specific call, not only at some designated "end of my part" boundary. The triage agent in the example above hands off on its very first turn, having done no work of its own at all — handoff is a routing choice available every turn, like any other tool, not a phase transition that happens only once.
- **What is "the runtime" here, mechanically?** It's the single process executing that one control loop — the thing holding the shared message history and a pointer to which agent's system prompt and tools are currently "plugged in." A handoff tool call doesn't spawn a new process, a new loop, or a new conversation; it just reassigns that pointer before the loop's next iteration reads it.

This toy simulation makes the mechanism, including the fixed handoff lists and the full-history default, something you can run rather than take on faith — `decide` stands in for a real model call, scripted to this exact scenario:

```python
"""Minimal, runnable simulation of OpenAI Agents-SDK-style handoff.
Unlike Claude Code's sub-agent discovery (matched dynamically from
descriptions), each agent here is pre-wired with an explicit list of
agents it's allowed to hand off to -- the developer decides the handoff
graph upfront, not the model at run time.
"""
from dataclasses import dataclass, field


@dataclass
class Agent:
    name: str
    handoffs: list[str] = field(default_factory=list)


def decide(agent_name: str, history: list[dict]) -> dict:
    if agent_name == "triage":
        return {"handoff": "refund"}
    if agent_name == "refund":
        if "refund_issued" not in [m.get("event") for m in history]:
            return {"tool": "issue_refund", "note": "refunding the arrived order"}
        return {"handoff": "fraud"}
    if agent_name == "fraud":
        return {"final": "Refund issued for the arrived order. Flagged the unrecognized purchase for fraud review."}
    raise ValueError(agent_name)


def run(user_message: str, agents: dict[str, Agent], start: str = "triage") -> str:
    history = [{"role": "user", "content": user_message}]
    active = start
    for _ in range(10):
        step = decide(active, history)
        if "final" in step:
            return step["final"]
        if "tool" in step:
            history.append({"role": "assistant", "agent": active, "tool_call": step["tool"]})
            history.append({"role": "tool", "event": "refund_issued", "content": step["note"]})
            continue
        target = step["handoff"]
        assert target in agents[active].handoffs, f"{active} isn't configured to hand off to {target}"
        history.append({"role": "assistant", "agent": active, "tool_call": f"transfer_to_{target}"})
        active = target
    raise RuntimeError("handoff loop did not terminate")


if __name__ == "__main__":
    agents = {
        "triage": Agent("triage", handoffs=["refund", "fraud"]),
        "refund": Agent("refund", handoffs=["fraud", "triage"]),
        "fraud": Agent("fraud", handoffs=["triage"]),
    }
    msg = "My order arrived. I want a refund. Also, there's another purchase in my account I don't recognize."
    print(run(msg, agents))
```

Running this script actually prints:

```text
Refund issued for the arrived order. Flagged the unrecognized purchase for fraud review.
```

The triage agent hands off on turn 1 with zero work of its own done, the refund agent calls a real tool before handing off again, and the fraud agent is the one that finally terminates the loop with no further handoff — exactly the single-centralized-loop-with-a-switching-pointer mechanism described above, not an analogy for it.

### 4.2 Blackboard coordination

The **blackboard architecture** predates LLM-based agents by five decades — it was devised for the Hearsay-II speech understanding system, built at Carnegie Mellon between 1971 and 1976, and later generalized to other domains (vehicle tracking, protein structure inference, sonar interpretation) — but maps directly onto a coordination pattern that recurs in modern agent systems: multiple agents reading and writing a **shared workspace** instead of passing messages to each other directly. (Source: Lesser and Erman, [*A Retrospective View of the Hearsay-II Architecture*](https://www.ijcai.org/Proceedings/77-2/Papers/055.pdf), IJCAI 1977.)

Three components define it:
- The **blackboard**: a structured piece of shared global state — in a modern system, this might be a shared document, a database, or a task board, rather than a literal chalkboard.
- **Knowledge sources**: independent, specialized agents, each with its own internal logic, that read from and write to the blackboard but — this is the defining property — **never communicate with each other directly**, only through what they post to and read from the blackboard.
- A **control component**: logic that decides, given the blackboard's current state, which knowledge source should act next.

```mermaid
flowchart TB
    BB["Blackboard<br/>(shared state)"]
    K1["Agent A<br/>(knowledge source)"]
    K2["Agent B<br/>(knowledge source)"]
    K3["Agent C<br/>(knowledge source)"]
    Ctrl["Control component<br/>(decides who acts next)"]

    K1 <-->|"read/write"| BB
    K2 <-->|"read/write"| BB
    K3 <-->|"read/write"| BB
    Ctrl -->|"activates"| K1
    Ctrl -->|"activates"| K2
    Ctrl -->|"activates"| K3
    BB -.->|"informs"| Ctrl
```

The structural contrast with the peer-to-peer handoff pattern just described is exact and worth stating precisely: in a handoff system, agent A's output goes *directly* to agent B because A chose to hand off to B. In a blackboard system, agent A's output goes onto the blackboard, and whether or in what form agent B ever sees it depends entirely on what agent B happens to read from the blackboard later — there is no direct channel between A and B at all, only the shared state and whatever the control component decides to activate next. A concrete modern instance: several agents each independently appending findings to a shared research document, with a control step periodically deciding which gap in the document still needs an agent dispatched to fill it.

**Worked example.** A commerce Trust & Safety system deciding whether to flag a merchant for investigation is a natural fit: no single agent has all the relevant evidence, and findings from one knowledge source routinely trigger the need for another. Three knowledge sources are available — a **graph agent** (merchant relationship/address data), a **website agent** (crawls and analyzes storefronts), and a **policy agent** (maps evidence to actual policy violations) — plus a control component applying a small, fixed set of rules against the blackboard's current state. The blackboard starts nearly empty:

```json
{
  "merchant_id": "M123",
  "domain": "luxurywatchdeals.com",
  "risk_signals": [],
  "related_merchants": [],
  "policy_findings": [],
  "status": "investigating"
}
```

The control component's rules, checked in order against the current blackboard, are what take the place of a human (or an orchestrator) deciding what happens next:

| Rule (checked in order) | Condition on the blackboard | Knowledge source activated |
|---|---|---|
| 1 | A `risk_signal` references another `merchant_id` not yet in `related_merchants` | Graph agent (look up that merchant) |
| 2 | `related_merchants` contains a merchant with `status: "suspended"` and the website hasn't been crawled yet | Website agent |
| 3 | `risk_signals` is non-empty and `related_merchants` has at least one entry | Policy agent |
| 4 | `policy_findings` is non-empty | Terminate: set `status` accordingly |

**Iteration 1 — graph agent** (control picks it first since the blackboard is empty but the task itself names a merchant and domain to start from) finds a shared address with another merchant and writes:

```json
{
  "risk_signals": [{"type": "address_match", "value": "ADDR_92", "linked_to": "M077"}],
  "related_merchants": [],
  "policy_findings": [],
  "status": "investigating"
}
```

**Iteration 2** — Rule 1 fires (`M077` is referenced but not yet in `related_merchants`): the graph agent runs again, this time looking up `M077` specifically, and appends:

```json
{
  "related_merchants": [{"merchant_id": "M077", "status": "suspended", "reason": "counterfeit watches, suspended 2026-03-01"}]
}
```

**Iteration 3** — Rule 2 now fires (a suspended related merchant, website not yet crawled): the website agent crawls `luxurywatchdeals.com` and finds it shares a storefront template with `M077`'s site, appending a second risk signal:

```json
{
  "risk_signals": [
    {"type": "address_match", "value": "ADDR_92", "linked_to": "M077"},
    {"type": "content_similarity", "value": "same storefront template/CSS as M077", "linked_to": "M077"}
  ]
}
```

**Iteration 4** — Rule 3 fires (risk signals and a related merchant both present, policy agent hasn't run yet): the policy agent maps the accumulated evidence to an actual policy, writing the final two fields:

```json
{
  "merchant_id": "M123",
  "domain": "luxurywatchdeals.com",
  "risk_signals": [
    {"type": "address_match", "value": "ADDR_92", "linked_to": "M077"},
    {"type": "content_similarity", "value": "same storefront template/CSS as M077", "linked_to": "M077"}
  ],
  "related_merchants": [{"merchant_id": "M077", "status": "suspended", "reason": "counterfeit watches, suspended 2026-03-01"}],
  "policy_findings": [{"policy": "counterfeit-goods", "violation": "confirmed", "evidence": ["address_match:ADDR_92->M077", "content_similarity:same_template_as_M077"]}],
  "status": "flagged_for_enforcement"
}
```

Rule 4 now fires and the control component terminates the loop. Notice what none of the three knowledge sources ever did: the graph agent never told the website agent to go crawl anything, and the website agent never told the policy agent anything either — each one only ever read the blackboard's current state and wrote its own findings back to it. The *control component's rules* are the only place "what should happen next" is decided, which is precisely the structural contrast with the handoff pattern described earlier: no knowledge source here ever chose who acts next, unlike the triage agent explicitly choosing to transfer to the refund agent.

### 4.3 Multi-agent debate and ensemble voting

Both patterns above have agents coordinating *during* the work — either by direct handoff or via a shared blackboard. **Debate** and **voting** are different again: multiple agent instances work entirely independently, and coordination happens only in a reconciliation step *after* the independent work is done.

**Multi-agent debate** (Du, Li, Torralba, Tenenbaum, and Mordatch, 2023, [arXiv:2305.14325](https://arxiv.org/abs/2305.14325)) has multiple language model instances each propose an answer, then — this is the part that distinguishes it from pure voting — see each other's answers and reasoning, and critique or revise their own position over several rounds before arriving at a shared final answer.

**Self-consistency** (Wang, Wei, Schuurmans, Narang, Chowdhery, and Zhou, 2022, [arXiv:2203.11171](https://arxiv.org/abs/2203.11171)) is the mechanically simpler, zero-communication variant commonly called ensemble **voting**: sample many diverse reasoning paths independently (via randomized sampling rather than always taking the single most likely continuation), then pick the final answer by majority vote across the samples — with no agent ever seeing another's output, let alone revising its own in response.

The mechanistic distinction matters for cost and complexity, not just terminology: debate requires $N$ agents to each see $N{-}1$ other transcripts across $R$ rounds (context and token cost scaling with both $N$ and $R$), while voting requires $N$ fully independent samples and one cheap aggregation step at the end — no agent-to-agent communication at all, so no round-trip cost beyond the $N$ independent runs themselves. Voting is the right choice when independent samples are likely to be *differently wrong* in ways a majority vote cancels out; debate is the right choice specifically when seeing another agent's reasoning is what corrects an error no amount of independent resampling would have caught (e.g., one agent made an assumption the others can directly point out as wrong).

## 5. Protocols for Agent-to-Agent Communication
<!-- tags: agents, mcp -->

The previous sections described coordination *mechanisms*. This section is about the standardized *protocol* layer underneath agent-to-agent communication specifically — the same kind of standardization problem that exists for tools, one level up the stack.

### 5.1 Recap: what MCP does and doesn't solve

**MCP** (Model Context Protocol) is a standard that solves the N-agent-framework × M-tool integration problem, letting any MCP-compatible agent talk to any MCP-compatible tool server without custom glue code per pairing. Its host–client–server architecture governs how a single agent reaches its tools and data sources. What it does **not** standardize is how two *agents* — potentially built on different frameworks, by different vendors, with no shared host — talk to *each other*. That is a structurally different problem: MCP's session isolation is specifically designed so a tool server can't see the whole conversation or other servers; agent-to-agent communication, by contrast, is precisely about two autonomous loops needing to exchange enough context to collaborate on a shared task.

### 5.2 A2A: capability discovery and task exchange between agents

**A2A** (Agent2Agent) is Google's answer to that second problem — originally announced by Google in April 2025 and, since June 2025, governed by the Linux Foundation (the `a2a-protocol.org` specification) rather than remaining a single-vendor standard, which matters for a protocol whose entire point is cross-vendor interoperability.

A2A defines three core primitives:
- An **Agent Card**: a machine-readable description an agent publishes advertising what it can do, so another agent (or an orchestrator) can discover its capabilities without hard-coded knowledge of it in advance.
- A **Task**: the unit of work exchanged between agents, with an explicit lifecycle (submitted, in progress, completed, failed, …) rather than an opaque message.
- An **Artifact**: the structured output or deliverable a task produces.

The A2A specification is explicit that this is not a competing standard to MCP but a complementary layer addressing a different edge of the system, in close to these words: *MCP is for agent-to-tool communication — equipping a single agent with the tools and data it needs to do its job; A2A is for agent-to-agent communication — letting that specialized agent securely collaborate with other agents, including ones built on entirely different frameworks.* Concretely, inside any one of the hierarchical, pipeline, peer-to-peer, or blackboard systems from Sections 2–4, each individual agent still reaches its own tools via something like MCP; A2A is the layer that would let, say, a Claude-Code-based agent and a separately-built agent from another vendor negotiate a task and exchange results without either needing bespoke integration code for the other — the direct cross-vendor analogue of what MCP did for tool integrations. This is intentionally as far as this chapter goes into A2A: a worked case study exercising this protocol against a concrete second harness is left for a future chapter rather than described in the abstract here.

**Worked example (illustrative — field names follow the spec, but this exchange is constructed for the chapter, not reproduced from a real transcript).** A travel-booking agent (built by one vendor) needs to charge a customer's card and doesn't implement payments itself; it delegates to a separately-built payments agent it has no prior integration with.

**Step 1 — discovery.** The payments agent publishes an **Agent Card**: a machine-readable capability advertisement the travel agent can fetch and reason over, the A2A equivalent of a tool's schema, but describing an entire agent rather than one function:

```json
{
  "name": "payments-agent",
  "description": "Processes and reconciles customer card payments",
  "version": "1.2.0",
  "capabilities": { "streaming": true, "pushNotifications": false },
  "defaultInputModes": ["application/json"],
  "defaultOutputModes": ["application/json"],
  "skills": [
    {
      "id": "charge-card",
      "name": "Charge a card",
      "description": "Charges a specified amount to a card on file for a given booking",
      "tags": ["payments", "billing"]
    }
  ]
}
```

**Step 2 — task creation.** The travel agent creates a **Task** — the unit of work exchanged, with an explicit, named lifecycle state rather than a free-text request:

```json
{
  "id": "task-7f3a",
  "contextId": "booking-9981",
  "status": { "state": "TASK_STATE_SUBMITTED" },
  "history": [{ "role": "requester", "content": "Charge $450 to the card on file for booking-9981" }],
  "artifacts": [],
  "metadata": { "amount": 450, "currency": "USD" }
}
```

As the payments agent picks it up and processes it, the same task's `status.state` transitions — `TASK_STATE_SUBMITTED` → `TASK_STATE_WORKING` → a terminal state — rather than the requester having to infer progress from an ad hoc message.

**Step 3 — the result.** On success, the task reaches `TASK_STATE_COMPLETED`, and an **Artifact** — the structured deliverable — is attached to it:

```json
{
  "artifactId": "art-5521",
  "name": "payment-receipt",
  "parts": [
    { "kind": "text", "text": "Payment of $450.00 USD confirmed. Transaction ID: txn_c83f2a." }
  ],
  "metadata": { "transactionId": "txn_c83f2a" }
}
```

The travel agent reads the artifact off the completed task and continues its own work (confirming the booking) with no bespoke payments-agent integration code of its own — the same reduction in per-pair integration effort MCP provides for agent-to-tool connections, here one level up, for agent-to-agent ones.

## 6. Production Reality: Cost and Failure Modes
<!-- tags: agents -->

This closing section grounds the preceding mechanics in engineering judgment about when the overhead is actually worth it — the same kind of question worth asking of a single agent, now one level up: multi-agent systems compound both the cost and the failure surface of a single agent, and the architectural choices covered in this chapter have real, measured consequences.

### 6.1 The cost multiplier

A single agent already costs more tokens than a single LLM call, roughly in proportion to how many turns its loop takes, because each turn resends a growing transcript. Multi-agent systems add a second multiplier on top: $N$ workers each paying their own context cost, run concurrently rather than sequentially.

Anthropic's own reported numbers from its multi-agent Research system are the real-production version of this: a single agent typically uses about **4×** the tokens of an ordinary chat interaction (a single agent's own loop overhead, measured in production), and a full **multi-agent** system — the lead agent plus its dispatched subagents — uses about **15×** the tokens of a chat interaction. That 15× is not simply "4× times a handful of workers" — it is the lead agent's own overhead *plus* the summed cost of however many subagents it decided to dispatch, which is why Anthropic's own scaling guidance ties subagent count directly to task complexity rather than always maximizing parallelism: dispatching ten subagents for a question one agent could answer in three tool calls would multiply cost for no corresponding gain in either quality or wall-clock time. Anthropic also reported this cost was justified, in their case, by a **90.2%** improvement over a single Claude Opus 4 agent on their internal research evaluation — a concrete instance of the general principle that agentic systems trade cost for capability, here with capability actually measured, not assumed.

### 6.2 Coordination overhead

- **Fan-in latency**: the orchestrator cannot synthesize until every dispatched worker has returned, so one unusually slow or stuck worker (an API retry, a large file, a flaky tool) delays the entire result, not just its own piece. The system's latency floor is set by its *slowest* component, exactly as the timed demo earlier in this chapter showed — but a real system has to handle the case where that slowest component doesn't finish at all.
- **Duplicated background context**: if every worker needs the same background information to do its job (the overall task description, relevant conventions, shared constraints), that information is paid for — in tokens — once per worker, not once total. This is a direct consequence of sub-agent context isolation: isolation is exactly what prevents a worker from seeing what a sibling worker already established, which is the point for true independence, but it also means genuinely shared context can't be amortized across workers the way it would be if they shared one context window.

### 6.3 Failure modes

Each coordination pattern covered in this chapter fails in a way that follows directly from how it coordinates:

- **Cascading errors across agents** (hierarchical, pipeline, peer-to-peer): if a worker, an earlier pipeline stage, or an agent mid-handoff produces a subtly wrong result, every downstream consumer of that result inherits the error as unquestioned input — this is the same error-accumulation problem a single agent has, except the inheriting agent often has no way to see *how* the upstream agent arrived at its answer, only the final report, which makes the error harder to catch than it would be within one agent's own visible transcript.
- **Race conditions in shared-state coordination** (blackboard): if the control component ever activates two knowledge sources concurrently against the same blackboard region, their writes can race — a problem single-agent systems and strictly sequential pipelines never have, because a solitary control loop or a fixed sequence by construction provides a natural write ordering.
- **Harder observability and debugging**: a single agent's transcript is, however long, one linear trace a human can read start to end. A multi-agent system has $N$ concurrent transcripts, an orchestrator's synthesis logic, and possibly a shared blackboard's full write history — diagnosing "why did this produce the wrong final answer" requires reconstructing which of several parallel, interleaved traces actually caused it, a qualitatively harder debugging problem than reading one transcript top to bottom.

### 6.4 When multi-agent is the wrong tool

The question of whether a task's structure justifies an agent at all, versus a fixed workflow, has an equivalent one level up: the **decomposability test**. Does this task actually split into subtasks that are largely independent of each other — answerable without needing each other's intermediate results — or is it tightly coupled, where progress on one part constantly depends on context accumulated while working on another?

A literature review genuinely decomposes (the Research-system case study above is a real example): "what does source A say" and "what does source B say" don't depend on each other, so hierarchical dispatch is close to free parallelism. A tightly coupled refactor across a codebase's type system typically does not decompose this cleanly: understanding how to fix one call site correctly often depends on a design decision made while fixing a different one, so splitting the work across isolated workers (context isolation working against you here) risks exactly the kind of inconsistent, cascading result described above — each worker making a locally reasonable but mutually inconsistent choice, with no shared context to catch the conflict until a human reviews the merged result. The question to ask before reaching for any of these patterns is not "is this task big" but "would a single agent with full context actually do worse than several agents with partial, isolated context" — multi-agent systems win decisively when the answer is yes, and add pure overhead (the token multiplier, the coordination cost, the expanded failure surface) with no offsetting benefit when it's no.

## Key Takeaways
- Splitting work across multiple agent loops is a deliberate complexity trade justified by exactly three reasons — context isolation at scale, parallelization, and specialization — and a real system should be able to name which one(s) justify it.
- Hierarchical orchestration (one agent decomposes, dispatches workers in parallel, synthesizes their reports) is the dominant production pattern; Claude Code supports it natively with documented limits (20 concurrent sub-agents by default, nesting bounded to 3 levels), and Anthropic's own multi-agent Research system is a detailed, real-production instance of the same pattern at larger scale.
- A pipeline of specialized agents is simultaneously a workflow (the fixed stage sequence) and a collection of agents (each stage's own internal loop) — "workflow" and "agent" are properties of a level of control flow, not a whole system.
- Peer-to-peer handoff is mechanically a tool call that switches which agent's prompt and tools are active inside one still-centralized runtime loop, carrying the full conversation forward by default — a materially different trade-off from a sub-agent's deliberately isolated, fresh context.
- Blackboard coordination routes all communication through shared state rather than direct agent-to-agent channels; debate and self-consistency voting remove coordination during the work entirely, reconciling independently produced results only afterward, with debate adding cross-agent critique that voting's majority-vote aggregation does not.
- MCP standardizes agent-to-tool communication; A2A standardizes agent-to-agent communication across vendors and frameworks via Agent Cards (capability discovery), Tasks (units of work with a lifecycle), and Artifacts (outputs) — the two protocols are explicitly complementary, not competing.
- Multi-agent systems compound a single agent's token overhead with an additional per-worker multiplier: Anthropic reported roughly 4x the tokens of a chat interaction for a single agent and roughly 15x for a full multi-agent system, justified in their case by a measured 90.2% quality improvement, not assumed.
- Each coordination pattern fails in a way that follows from how it coordinates: cascading errors across hierarchical/pipeline/handoff systems, race conditions in shared-state blackboard systems, and a strictly harder debugging problem than a single agent's one linear transcript.
- The decomposability test — does the task split into genuinely independent subtasks, or is it tightly coupled — is the deciding question for whether a multi-agent system's overhead buys anything; tightly coupled tasks are often better served by one agent with full, shared context.

## References
- Anthropic. *How we built our multi-agent research system*. https://www.anthropic.com/engineering/multi-agent-research-system
- Claude Code documentation. *Sub-agents*. https://code.claude.com/docs/en/sub-agents
- OpenAI. *Agents SDK: Handoffs*. https://openai.github.io/openai-agents-python/handoffs/
- Wikipedia. *Blackboard (design pattern)*. https://en.wikipedia.org/wiki/Blackboard_(design_pattern)
- Lesser, V. R. and Erman, L. D. (1977). *A Retrospective View of the Hearsay-II Architecture*. IJCAI 1977. https://www.ijcai.org/Proceedings/77-2/Papers/055.pdf
- Du, Y., Li, S., Torralba, A., Tenenbaum, J. B., and Mordatch, I. (2023). *Improving Factuality and Reasoning in Language Models through Multiagent Debate*. [arXiv:2305.14325](https://arxiv.org/abs/2305.14325)
- Wang, X., Wei, J., Schuurmans, D., Narang, S., Chowdhery, A., and Zhou, D. (2022). *Self-Consistency Improves Chain of Thought Reasoning in Language Models*. [arXiv:2203.11171](https://arxiv.org/abs/2203.11171)
- A2A Project (Linux Foundation). *Agent2Agent (A2A) Protocol Specification*. https://a2a-protocol.org/latest/specification/
