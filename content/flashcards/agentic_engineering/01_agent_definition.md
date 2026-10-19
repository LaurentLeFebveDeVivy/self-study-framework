---
course: agentic_engineering
chapter: 1
---
# What Is an Agent?

## 1. From LLM to Agent

### Q: What are the five components of an agent, and what role does each play?
id: agentic_engineering-01-0001
source: 1.3
kind: explain
tags: agents

- **The model**: the reasoning engine; decides what to do next given everything currently in context.
- **Tools**: the agent's only way to affect or observe the world beyond generating text.
- **Control loop**: the code that calls the model, executes whatever it asks for, feeds the result back, and checks whether to continue — a mechanical check, not a reasoning decision.
- **Memory / context strategy**: what persists within a session (the context window) and across sessions (files on disk, e.g. `CLAUDE.md`, auto memory).
- **Termination condition**: how the loop knows the task is done — mechanically, the absence of a further tool call in the model's output, not an external rule like "stop after N steps."

Removing any one collapses the system: no tools = chatbot; no control loop = a single completion; no memory = falls over past the context window; no termination = loops forever or stops arbitrarily.

### Q: What distinguishes an agent from a workflow?
id: agentic_engineering-01-0002
source: 1.2
kind: explain
tags: agents

- A **workflow** is LLMs and tools orchestrated through *predefined code paths* — your code decides the sequence of calls, every time (e.g., always summarize, then classify, then draft).
- An **agent** is handed a goal and tools, and the *LLM itself* decides, turn by turn, what to do next, in what order, and when it's done — control flow is dynamic and emergent, not hard-coded.
- Both can be built from the same underlying model; "agent" vs. "workflow" is a property of who/what controls the step sequence, not a property of the model itself.
- Anthropic's own framing: "Workflows are systems where LLMs and tools are orchestrated through predefined code paths. Agents... dynamically direct their own processes and tool usage."

## 2. The Agentic Loop: Reasoning and Decision-Making

### Q: How does ReAct structure an agent's reasoning, and why interleave rather than separate reasoning from acting?
id: agentic_engineering-01-0003
source: 2.2
kind: explain
tags: agents

- ReAct interleaves a free-text **Thought** (reasoning about what to do and why), an **Act** (a concrete tool call), and an **Observation** (the environment's result) in a single prompt stream — one full cycle per step.
- Each Thought is grounded in the most recent real Observation, not a possibly-stale internal belief, which is exactly what lets the model notice and react to a contradiction (e.g., stale information) mid-task.
- This outperforms both chain-of-thought-only (no way to update beliefs with new information) and action-only (no persistent plan to handle exceptions) on tasks like ALFWorld and WebShop.
- Cost: the model re-reasons from scratch over the whole growing transcript every single step — the most token-expensive paradigm per step, but the most adaptive.

### Q: How does plan-and-solve differ from ReAct, and can the two be combined?
id: agentic_engineering-01-0004
source: 2.3
kind: explain
tags: agents

- Plan-and-Solve decomposes the task into an explicit plan *once, upfront*, then executes each step — reasoning cost is paid once, not every step.
- vs. ReAct: reasoning happens once upfront (not every step), adapts to a surprising observation only if a replan is triggered (not immediately), and has a cheaper steady-state token cost.
- The agent-architecture framing adds an explicit **Replanner** step after each execution, which can revise the remaining plan if the observation invalidated it.
- Yes, they combine: the Replanner step *is* ReAct's Thought/Observation cycle, just injected at each plan checkpoint instead of before every single action — plan-and-execute supplies the outer structure, ReAct-style reasoning supplies the adaptability.

## 4. Context and Memory Management

### Q: What is auto memory, and how does it differ from CLAUDE.md?
id: agentic_engineering-01-0005
source: 4.3
kind: recall
tags: agents, agentic-engineering

Auto memory is memory **written by Claude itself** (not by the user) as notes about a given repository, loaded automatically at the start of every conversation. It's organized as an index file, `MEMORY.md`, capped at roughly its first 200 lines / 25KB, with more detailed per-topic files loaded on demand as they become relevant. This contrasts with `CLAUDE.md`, which is human-written and concatenated across four scopes (managed, user, project, local).

### Q: What is the exact order of operations in Claude Code's auto-compaction, and how do you control it?
id: agentic_engineering-01-0006
source: 4.2
kind: recall
tags: agents, agentic-engineering

Auto-compaction is staged, not a single blunt summarization: (1) it first clears **older tool outputs** (bulky file contents / command stdout that already informed a past decision), and (2) only **summarizes the broader conversation** if more headroom is still needed after that. It triggers automatically as the context window approaches its limit. `/compact [instructions]` manually triggers compaction right now (optionally steering what to preserve); `/autocompact <token count>` is a different thing — it configures the *token threshold* at which automatic triggering happens, it does not itself trigger a compaction.

## 5. What Makes Coding Agents Different

### Q: How does Claude's Edit / text_editor tool specify a change to a file — does it use line numbers?
id: agentic_engineering-01-0007
source: 5.2
kind: recall
tags: agents, agentic-engineering, tooling

Mostly no. The dominant command, `str_replace`, takes an `old_str` and a `new_str` and matches by **exact text** (including whitespace/indentation), not by line position — e.g. `old_str: "for num in range(2, limit + 1)"` → `new_str: "for num in range(2, limit + 1):"` to fix a missing colon. The same tool's `insert` command is the real exception — it *is* line-number-based (`insert_line`), but only for adding genuinely new content, not for fixing existing lines.

### Q: Are the tests and type-checkers a coding agent runs built into the agent itself, or specified by developers?
id: agentic_engineering-01-0008
source: 5.3
kind: explain
tags: agents, agentic-engineering

- **Both, split across different halves of the problem.** The tests/type-checker themselves are ordinary, pre-existing, developer-authored artifacts in the codebase (pytest files, a mypy config, CI) — the agent doesn't invent a testing framework.
- **What the agent supplies is judgment**: discovering the right command for *this* repository (Makefile, package.json, CLAUDE.md), deciding which subset of tests is relevant to the change just made, and — when warranted — writing new tests itself via the text editor's `create` command.
- This is why a coding agent's effectiveness tracks how good a codebase's own tests and types already are, not just the model's raw capability.

### Q: What is a sub-agent — what does it return to its parent, and does it share the parent's context window?
id: agentic_engineering-01-0009
source: 5.5
kind: recall
tags: agents, agentic-engineering

A sub-agent is a separate agent instance with its own **fresh context window** (no parent conversation history, no files the parent already read), its own restricted system prompt and tool access, which does bounded work and returns **only its final report** to the parent — none of its intermediate tool calls, search results, or file reads pollute the parent's context. So: no, it does not share the parent's context window; that isolation is the entire point.
