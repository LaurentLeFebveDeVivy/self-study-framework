# The Harness

## Table of Contents

- [1. Harness Anatomy](#1-harness-anatomy)
  - [1.1 High-Level Architecture](#11-high-level-architecture)
  - [1.2 The Core Components](#12-the-core-components)
- [2. Agentic Loop Implementation](#2-agentic-loop-implementation)
  - [2.1 High-Level Control Flow](#21-high-level-control-flow)
  - [2.2 Formal Representation of the Agentic Loop](#22-formal-representation-of-the-agentic-loop)
  - [2.3 Termination Conditions](#23-termination-conditions)
- [3. State and Session Management](#3-state-and-session-management)
  - [3.1 Agent State vs. Model Context](#31-agent-state-vs-model-context)
  - [3.2 Organizational Hierarchy](#32-organizational-hierarchy)
  - [3.3 Categories of Agent State](#33-categories-of-agent-state)
  - [3.4 State Storage](#34-state-storage)
  - [3.5 Session Persistence](#35-session-persistence)
- [4. Context Orchestration](#4-context-orchestration)
- [5. Tool Orchestration](#5-tool-orchestration)
- [6. Rules and Instructions](#6-rules-and-instructions)


## 1. Harness Anatomy

While the model is responsible for reasoning, generating responses and proposing actions, the harness is responsible for **orchestrating, executing, controlling and maintaining state of these actions**.

### 1.1 High-Level Architecture

![Harness Architecture](../../../../assets/agentic_engineering/coding_agents/04_harness/harness_architecture.png)


### 1.2 The Core Components

The **agent runtime / controller** is the central orchestration unit of the harness. It owns the *agentic loop* and coordinates the other components throughout the execution of a task. Conceptually, it implements a control loop that alternates between model inference and environment interactions, until a termination condition is reached. We will look at this more in-depth later on.

The **context manager** determines what information is supplied to the model during each inference request. Its tasks include:
- Assembling system instructions and conversation history.
- Discovering and injecting project-specific instructions.
- Retrieving relevant information from external sources.
- Incorporating tool results.
- Managing token budgets.
- Perform context compaction when necessary.
The context manager selects and transforms the information that is relevant to the current inference request. It does not supply the entire state of the agent to the model. 

The **model gateway** provides an interface between the harness and the underlying inference providers. It allows the harness to interact with different providers by providing provider-agnostic abstractions. Its responsibilities include:
- Request serialization and response parsing.
- Model selection and routing. 
- Streaming response handling.
- Authentication to the provider.
- Rate-limit handling, retries and fallback models.

The **tool manager** is responsible for exposing tools to the model and coordinating their execution. It maintains the relationship between model-facing definitions and their executable implementations. Its responsibilities include:
- Tool registration and discovery.
- Validating the arguments coming from the model.
- Dispatching the tool calls.
- Integration with external tool providers, such as MCP servers.

The **state manager** maintains the information necessary for the agent to operate continuously across multiple inference requests or even across multiple sessions. 
Type of states:
- *Conversation state*: User messages, model responses, tool calls.
- *Task state*: Current objective, subtasks completion status.
- *Execution state*: Running processes, pending tool calls.
- *Environment state*: Working directory, repository.
- *Permission state*: Approved commands, granted capabilities.
- *Persistent state*: Checkpoints, session history, stored memories.

Note that certain parts of this state can be held in memory, on disk, or even on remote machines. 

The **execution environment manager** provides and manages the computational environment. This may include:
- A local or remote filesystem
- A terminal and shell
- Installed programming languages and dependencies
- Git repositories and worktrees
- Containers or VMs
- Network access

The execution environment can be the user's actual machine, an isolated local sandbox or a remote cloud environment. 

The **policy engine** determines which actions the agent is allowed to perform under which conditions. It decouples the model's wish to execute an action from the authority to execute that action. 

The **extension manager** provides and manages mechanisms through which developers can extend or customize agent behavior. Common mechanisms include:
- *Skills*: Reusable, specialized capabilities and knowledge.
- *Worfklows*: Reusable execution procedures.
- *Hooks*: Custom logic at specific lifecycle events.
- *Subagents*: Delegate tasks to independently orchestrated agent instances. 


## 2. Agentic Loop Implementation

The fundamental principle is that each **model invocation can produce actions whose results become inputs for the subsequent model invocation**.
This enables the agent to adapt to observations from its environment instead trying to solve a task in a single inference request. 

### 2.1 High-Level Control Flow

Conceptually, an agentic loop looks as follows:
![Agentic Loop Control Flow](../../../../assets/agentic_engineering/coding_agents/04_harness/agentic_loop_control_flow.png)

In each iteration:
1. the harness assembles the agent state into context the model consumes.
2. the model produces a set of tool calls.
3. the harness validates and dispatches the tool calls.
4. the harness collects the tool results and updates the agent state

The agentic loop breaks when the model no longer emits a tool call. At this point, a summary of the performed actions is provided to the user in natural language.

### 2.2 Formal Representation of the Agentic Loop

The agentic loop can be interpreted as an iterative state-transition process.

The harness **constructs the model context**:
$$
C_t = \text{Assemble}(S_t, D_t, R_t, I)
$$

where 
- $S_t$ is the agent state at iteration $t$.
- $D_t$ are the available tool definitions at iteration $t$.
- $R_t$ is the retrieved information at iteration $t$.
- $I$ are the applicable instructions. 

The **model generates an output** based on the context:
$$
A_t \sim \pi_\theta(\cdot | C_t)
$$

$A_t$ may represent tool calls and natural language.

If the model output contains tool calls, we perform **environment interactions**:

$$
(E_{t+1}, O_t) = T(E_t, A_t)
$$

where 
- $T$ is the tool execution and environment transition.
- $E_{t+1}$ is the resulting environment state.
- $O_t$ are the observations returned by the tool calls.

Finally, the harness **updates the internal agent state**:
$$
S_{t+1} = \text{Update}(S_t, A_t, O_t)
$$

The updated state becomes the basis for the next context construction. 

### 2.3 Termination Conditions

**Model-driven termination** is the most common termination mechanism. The model generates a final response and does not emit any new tool calls, which informs the harness that it can terminate the agentic loop. 
```py
if response.is_final and not response.tool_calls:
    return response.text
```
This relies on the model's ability to assess correctly when a task is completed successfully.

**Programmatic termination** is when the harness explicitly terminates the agentic loop. Potential reasons are:
- Iteration limit. E.g., no more than 50 iterations.
- Cost/Token budget exceeded.
- Execution timeout. E.g., no more than 30 minutes for a single loop.
- User cancelation.
- Policy violation. 

In **verification-based termination**, the harness enforces explicit completion criteria, such as:
- Passed test suite.
- Successful project compilation.
- Static analysis reports no errors.
- Task-specific acceptance criteria are satisfied.

## 3. State and Session Management

### 3.1 Agent State vs. Model Context

![State into Context](../../../../assets/agentic_engineering/coding_agents/04_harness/state_vs_context.png)

The model context is essentially a subset of the agent state. This means that **information can exist within the agent state without the model being aware of it**.

### 3.2 Organizational Hierarchy

The hierarchy is

$$
\text{Session} > \text{Run} >\text{Iteration} > \text{Tool Call} 
$$

A **session**:
- represents a logical container of related interactions.
- is a persistent conversation or execution workspace.
- typically lasts from a few minutes up to months.
- consists of one or more runs.

A **run**:
- represents a particular execution of the runtime to pursue an objective. I.e., one agentic loop.
- typically lasts seconds to hours.
- consists of one or more iterations. 

A **task**:
- represents an objective the agent is trying to accomplish.
- can outlive individual runs or even entire sessions. At the same time, a single run may solve multiple tasks.

An **iteration**: 
- represents a single turn of the agentic loop. This includes model inference and subsequent actions on the harness' side. 
- can (and often does) contain multiple tool calls.

### 3.3 Categories of Agent State

**Conversation state** maintains the interaction history between user, model, and tools. 
```py
conversation = [
    {
        "role": "user",
        "content": "Fix the failing authentication tests."
    },
    {
        "role": "assistant",
        "tool_calls": [
            {
                "id": "call_001",
                "name": "run_command",
                "arguments": {
                    "command": "pytest tests/auth/"
                }
            }
        ]
    },
    {
        "role": "tool",
        "tool_call_id": "call_001",
        "content": "12 passed, 1 failed"
    }
]
```

**Task state** represents the agent's understanding of its current objective and progress.  
```json
{
    "objective": "Implement JWT authentication",
    "status": "in_progress",
    "tasks": [
        {
            "id": "task_1",
            "description": "Inspect existing architecture",
            "status": "completed"
        },
        {
            "id": "task_2",
            "description": "Implement JWT validation",
            "status": "completed"
        },
        {
            "id": "task_3",
            "description": "Implement token refresh",
            "status": "in_progress"
        },
        {
            "id": "task_4",
            "description": "Write tests",
            "status": "pending"
        }
    ]
}
```

The **harness exposes dedicated tools for task state management**, that allow the model to create, update, or read the current task state. This means that the harness maintains the task state mechanically, while the model manages it semantically. 

The **execution state** represents the operational state of the agent runtime. It includes things such as
- *Current lifecycle state*: What the agent is currently working on. E.g., `EXECUTING_TOOLS`.
- *Pending tool calls*: Which tool calls the harness is waiting on. E.g., `[call_012, call_013]`
- *Active processes*: E.g., a test execution process.
- *Last checkpoint*: E.g., ``checkpoint_004`.

The **environment state** concerns the external environment in which the agent operations. For a coding agent this includes, repository, filesystem, Git state, running processes, installed dependencies and so on. The harness may maintain metadata describing this environment:
```json
{
    "workspace_id": "workspace_456",
    "working_directory": "/workspace/backend",
    "git_branch": "feature/authentication",
    "base_commit": "a8f92cd",
    "sandbox_id": "sandbox_789",
    "modified_files": [
        "src/auth.py",
        "tests/test_auth.py"
    ]
}
```
This metadata may become stale when another user or process modifies the workspace outside the agent. Importantly, the harness does not maintain a copy of the environment itself. It interacts with it.

The **permission state** records capabilities granted to the agent. 
```json
{
    "filesystem": {
        "read": "workspace",
        "write": "workspace"
    },
    "network": "restricted",
    "approved_commands": [
        "pytest",
        "ruff check"
    ],
    "pending_approvals": [
        {
            "id": "approval_001",
            "tool": "run_command",
            "command": "pip install pyjwt"
        }
    ]
}
```

### 3.4 State Storage
There are two fundamental storage categories: 
**Volatile state**:
- In-memory state within the harness process.
- Useful for frequently accessed and short-lived data.
- Lost when the harness process terminates.
- Cannot be used to persist across sessions.
- Includes examples such as currently assembled context and references to active processes-

**Durable state**:
- Used to persist state across sessions.
- This can either be local (directly in the filesystem) or remote.

### 3.5 Session Persistence

**Session persistence** is the act of preserving state of an existing session so that it can be resumed later. For a conventional local coding agent (Claude Code or Antigravity), session persistence is **handled locally by the coding agent harness**. For a remote coding agent, the storage may be handled remotely. In any case. there is a storage for session state in, for example, JSONL files.  

```
~/.claude/projects/
└── <project-directory>/
    ├── <session-id-1>.jsonl
    ├── <session-id-2>.jsonl
    └── <session-id-3>.jsonl
```

As single session JSONL includes:
- *session configuration* such as
  ```json
  {
    "type": "permission-mode",
    "permissionMode": "bypassPermissions",
    "sessionId": "9bcbbbd4-..."
  }
  ```
- *conversational history* such as
  ```json
  {
    "type": "assistant",
    "uuid": "message-002",
    "parentUuid": "message-001",
    "sessionId": "9bcbbbd4-...",
    "timestamp": "...",
    "isSidechain": false,
    "message": {
        "model": "claude-sonnet-4-6",
        "role": "assistant",
        "content": [
            {
                "type": "text",
                "text": "I will inspect the repository."
            }
        ]
    }
  }
  ```
- *conversational structure*: Elements have parents, which helps the harness reconstruct the conversation structure.

  ![Conversation Structure](../../../../assets/agentic_engineering/coding_agents/04_harness/conversation_structure.png)
- other session metadata

We can think of a persisted session as the following logical data structure:
```py
class SessionState:
    session_id: str
    working_directory: str

    # Conversation state
    messages: list[Message]
    attachments: list[Attachment]

    # Execution state
    mode: str
    permission_mode: str

    # Task state (if maintained separately)
    tasks: list[Task]

    # Environment state
    file_history: list[FileSnapshot]

    # Delegated execution
    subagent_sessions: list[SessionReference]

    # Metadata
    last_prompt: str
    created_at: datetime
    updated_at: datetime
```

**These persisted session JSONL's can be used to resume or restore a previous session**. For example,
```bash
claude --resume
```
will open a menu in which we can select a previous session we'd like to resume.


## 4. Context Orchestration

The harness is also responsible for **context orchestration**, which means it must decide
1. what goes into the context consumed by the model.
2. how the context is assembled and structured.   


![Context Sources To Model Inference Pipeline](../../../../assets/agentic_engineering/coding_agents/04_harness/context_sources_to_model_inference.png)

We've covered a lot of these topics in Section 2 already, so we will simply give an high-level reminder here.

**Context assembly** can be seen as 
$$
C_t(I_t, H_t, S_t, R_t, T_t, E_t)
$$
where 
- $I_t$ are the applicable system and project instructions 
- $H_t$ is the conversation history
- $S_t$ is the current task and session state
- $R_t$ is the retrieved information
- $T_t$ are the available tool definitions
- $E_T$ is the relevant environment state

```py
context = {
    "system_instructions": BASE_AGENT_INSTRUCTIONS,

    "project_instructions": [
        root_agents_md,
        backend_agents_md
    ],

    "environment": {
        "working_directory": "/workspace/backend",
        "git_branch": "feature/jwt-auth",
        "operating_system": "linux"
    },

    "task_state": {
        "objective": "Implement JWT authentication",
        "current_task": "Implement token refresh"
    },

    "memory": relevant_project_memories,

    "conversation": session.messages,

    "tools": tool_registry.get_active_definitions()
}
```

## 5. Tool Orchestration
We have already looked at tool orchestration in Section 3. Here's a high-level architecture:
![High-Level Tool Orchestration Architecture](../../../../assets/agentic_engineering/coding_agents/04_harness/tool_orchestration_architecture.png)

The harness' tool orchestrator is responsible for
- matching tool calls coming from model responses with the actual tools that are registered in the harness.
- checking whether the tool exists and the supplied arguments are valid.
- checking whether we have the required permissions to execute the tool calls.
- invoke a handler function to actually execute the tool implementation. 
- process the results coming tool invocations.
- manage dependencies among tasks. Which tasks are independent and can thus be executed in parallel? Which tasks require a previous task to be finished first?  

## 6. Rules and Instructions

We already covered instruction files in Section 2. Hence, we will only briefly review and then extend it here: 
- There are different **levels of instructions**, and they are typically inserted at different parts of the context. The instruction levels include:
  - *provider*: Model-provider's system instructions.
  - *harness*: Instructions explaining things such as how to use tools and report results. They are determined by the harness provider.
  - *organization*: Organization-wide engineering standards. Potentially injected through some retrieval mechanism.
  - *user/global*: Instructions defining personal preferences across projects. They are stored in the harness' user-level configuration directory, such as `~/.gemini/GEMINI.md`.
  - *project*: These are instruction files stored at the root of a project repository.
  - *directory*: These are instruction files stored in specific directories in a project repository.
- **Instruction files** have a specific name, such as `AGENT.md`, and there exists a mechanism with which the harness discovers them. 
- Instruction files contain instructions and rules. These are guidelines to instruct and provide constraints to the model. They are behavioral guidelines in natural language. Note that this does not prevent a model from doing the opposite. An instruction saying `Do not modify .db files directly` does not mean the agent will deterministically never do that. Explicit prevention mechanisms live in code. 
