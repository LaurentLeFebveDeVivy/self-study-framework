---
course: agentic_engineering
chapter: 2
---
# Multi-Agent Systems

## 1. From Single Agent to Multi-Agent: Why Split the Work?

### Q: Explain the three reasons for splitting work across multiple agents, and why they're worth keeping conceptually separate.
id: agentic_engineering-02-0001
source: 1.2
kind: explain
tags: agents

- **Context isolation at scale:** delegate "read this and extract X" to a worker so only the extracted fact — not the whole file — returns to the orchestrator's shared context budget.
- **Parallelization:** independent sub-questions run concurrently; wall-clock cost tracks the slowest worker, not the sum of all of them.
- **Specialization:** distinct task phases (plan, implement, review) get their own configuration — instructions, tools, even model — instead of one generalist context-switching between modes.
- Worth separating because each has a different associated cost: parallelization's is coordination overhead, specialization's is really the workflow-vs-agent question one level up. Conflating them hides which cost a given system is actually paying for.

## 2. Hierarchical Orchestration: Orchestrator-Worker

### Q: What are the orchestrator's three responsibilities in hierarchical orchestration?
id: agentic_engineering-02-0002
source: 2.1
kind: recall
tags: agents

**Decompose** the task into (ideally independent) subtasks; **dispatch** each to a worker — in parallel where the decomposition allows it, each with its own fresh, isolated context; **synthesize** the workers' individual reports into one coherent final answer or action.

### Q: In Claude Code's Agent tool, how does the orchestrator know which sub-agent types exist, and what does the structured result returned actually contain?
id: agentic_engineering-02-0003
source: 2.2
kind: recall
tags: agents, agentic-engineering

Discovery is description-matching, not run-time directory browsing: each sub-agent is a Markdown file with `name`/`description` frontmatter, and only the `description` fields are injected into the orchestrator's context as a roster it reasons over, the same way it reasons over a tool's schema. The result returned is a structured object, not just free text: `{"type": "agent_result", "agent_id": ..., "agent_type": ..., "output": "<final report>", "partial": false, "is_cut_off": false}` — only `output` re-enters the orchestrator's context, `agent_id` makes the sub-agent resumable, and `partial: true` flags a report cut short by a turn limit.

## 3. Sequential Pipelines

### Q: In what sense is a pipeline of specialized agents both a workflow and a set of agents at the same time?
id: agentic_engineering-02-0004
source: 3.1
kind: explain
tags: agents

"Agent" and "workflow" are properties of a *level* of control flow, not of a whole system. Each stage (e.g. plan/code/review) is internally an agent: it runs its own loop and decides, turn by turn, what to do. But the *sequence of which stage runs next* is fixed by the orchestrating code, not decided dynamically by any model — which is exactly the definition of a workflow. Both labels correctly apply simultaneously, one to each level.

## 4. Decentralized Coordination: Peer-to-Peer, Blackboard, and Debate

### Q: Mechanically, what is a handoff, and what carries forward to the receiving agent by default?
id: agentic_engineering-02-0005
source: 4.1
kind: recall
tags: agents

A handoff is an ordinary tool call (e.g. `transfer_to_refund_agent`) that the runtime interprets specially: it switches which agent's system prompt and tool set are active for the next step of the same underlying loop. By default the full prior conversation history carries forward (an explicit input filter can restrict this) — unlike a sub-agent's deliberately fresh, isolated context.

### Q: Why is "decentralized" a misleading word for peer-to-peer handoff if taken to mean there's no central runtime?
id: agentic_engineering-02-0006
source: 4.1
kind: explain
tags: agents

There is still exactly one centralized runtime loop driving the whole conversation — a handoff doesn't spawn a new process or a new loop, it just reassigns which agent's configuration is currently plugged into that one loop (holding the shared history and an "active agent" pointer). What's actually decentralized is the *agent definitions*: there's no fixed hierarchy dictating which agent must call which — any agent can hand off to any other it's been pre-configured with, and the handoff can happen on any turn, not only at some designated phase boundary.

### Q: What are the three components of the blackboard architecture, and what is knowledge sources' one defining communication constraint?
id: agentic_engineering-02-0007
source: 4.2
kind: recall
tags: agents

(1) The **blackboard**: structured shared global state. (2) **Knowledge sources**: independent, specialized modules that read from and write to the blackboard. (3) A **control component**: decides which knowledge source acts next, given the blackboard's current state. Constraint: knowledge sources never communicate with each other directly — only through what they post to and read from the blackboard.

### Q: In a blackboard system, what single thing determines "who acts next," and how does this differ from the handoff pattern?
id: agentic_engineering-02-0008
source: 4.2
kind: explain
tags: agents

Only the control component's rules, evaluated against the blackboard's current state, decide which knowledge source activates next — no knowledge source ever chooses who acts after it; each one only reads the blackboard and writes back its own findings. This is the precise contrast with peer-to-peer handoff (§4.1), where the *currently active agent itself* chooses who to hand off to next.

## 5. Protocols for Agent-to-Agent Communication

### Q: What are A2A's three core primitives, and what does each one represent?
id: agentic_engineering-02-0009
source: 5.2
kind: recall
tags: agents

**Agent Card**: a published, machine-readable capability advertisement for discovery. **Task**: the unit of work exchanged, with an explicit lifecycle/state (e.g. submitted → working → completed) rather than an opaque message. **Artifact**: the structured output or deliverable a completed task produces.
