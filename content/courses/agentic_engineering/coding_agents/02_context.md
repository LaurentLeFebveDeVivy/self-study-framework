# The Context

## Table of Contents

- [1. Context Anatomy](#1-context-anatomy)
  - [1.1 System Instructions (~4k tokens)](#11-system-instructions-4k-tokens)
  - [1.2 Tool Definitions (~0.1-60k tokens)](#12-tool-definitions-01-60k-tokens)
  - [1.3 Environment Context](#13-environment-context)
  - [1.4 Project Context](#14-project-context)
  - [1.5 User Messages](#15-user-messages)
  - [1.6 Assistant (Model) Messages](#16-assistant-model-messages)
  - [1.7 Tool Results](#17-tool-results)
  - [1.8 Injected or Retrieved Context](#18-injected-or-retrieved-context)
- [2. Context Capacity and Token Budgets](#2-context-capacity-and-token-budgets)
  - [2.1 Model-Specific Budget](#21-model-specific-budget)
  - [2.2 Token Accumulation Across Iterations](#22-token-accumulation-across-iterations)
  - [2.3 Computational Considerations](#23-computational-considerations)
- [3. Context Lifecycle](#3-context-lifecycle)
  - [3.1 Session Initialization and Session State](#31-session-initialization-and-session-state)
  - [3.2 User Turn Initialization](#32-user-turn-initialization)
  - [3.3 Context Assembly](#33-context-assembly)
  - [3.4 Context Mutation](#34-context-mutation)
  - [3.5 Formalizing the Context Lifecycle](#35-formalizing-the-context-lifecycle)
- [4. Prompt Caching](#4-prompt-caching)
  - [4.1 The Connection to KV Caching](#41-the-connection-to-kv-caching)
  - [4.2 Prefix Mechanism](#42-prefix-mechanism)
  - [4.3 Benefits of Prompt Caching](#43-benefits-of-prompt-caching)
  - [4.4 Cache Lifecycle](#44-cache-lifecycle)
  - [4.5 Cache-Aware Context Engineering](#45-cache-aware-context-engineering)
- [5. Context Compaction](#5-context-compaction)
  - [5.1 When Do We Compact?](#51-when-do-we-compact)
  - [5.2 How Do We Compact?](#52-how-do-we-compact)
- [6. Context Degradation](#6-context-degradation)
  - [6.1 Theoretical vs. Effective Context Length](#61-theoretical-vs-effective-context-length)
  - [6.2 Attention Dilution](#62-attention-dilution)
  - [6.3 Lost in the Middle](#63-lost-in-the-middle)
  - [6.4 Context Rot](#64-context-rot)
  - [6.5 Mitigation Strategies](#65-mitigation-strategies)
  - [6.6 Fundamental Context Engineering Trade-Off](#66-fundamental-context-engineering-trade-off)
- [7. Context Retrieval](#7-context-retrieval)
  - [7.1 Proactive vs. Just-in-time Retrieval](#71-proactive-vs-just-in-time-retrieval)
  - [7.2 Lexical Retrieval](#72-lexical-retrieval)
  - [7.3 Semantic Retrieval](#73-semantic-retrieval)
  - [7.4 Codebase Indexing](#74-codebase-indexing)
  - [7.5 Structural and Graph-based Retrieval](#75-structural-and-graph-based-retrieval)
  - [7.6 Agentic Search](#76-agentic-search)
- [8. Persistent Memory](#8-persistent-memory)
  - [8.1 Cross-Session Memory](#81-cross-session-memory)
  - [8.2 Instruction Files](#82-instruction-files)
  - [8.3 Task Checkpointing](#83-task-checkpointing)
  - [8.4 The Staleness Problem](#84-the-staleness-problem)


The context is the collection of information supplied to the model during a particular inference request. In a coding agent, this includes considerably more than the user's prompt.

The agent harness is responsible for collecting, organizing and serializing this information before submitting it to the model's inference API.

## 1. Context Anatomy

We have already touched on the anatomy of a context in the previous section as it is essentially the input to the model. Note that the model and its context are separate entities. The model contains learned knowledge encoded in its parameters, while context contains information supplied at inference time.

![Context Anatomy](../../../../assets/agentic_engineering/coding_agents/02_context/context_anatomy.png)

We will go over the individual context components in more detail here. 

### 1.1 System Instructions (~4k tokens)
The system instructions define the general behavior, identity, responsibilities and constraints of the agent. In a coding agent, they are typically defined by the provider and not the user.  

Example:
```
You are an autonomous software engineering agent.

- Inspect relevant source files before modifying them.
- Run relevant tests after implementing changes.
- Follow existing repository conventions.
- Never execute destructive commands without user approval.
```

The system prompt addresses topics such as tool-use rules, safety rules, and output format.

### 1.2 Tool Definitions (~0.1-60k tokens)
Tool definitions describe the tools available to the model through the harness. Each tool definition contains:
- A unique name
- A natural-language description, letting the model know what it does. 
- A structured schema of its parameters, letting the model know what it must supply in order to execute the tool.
- A description of each parameter. 

```json
{
  "name": "read_file",
  "description": "Read the contents of a source file.",
  "parameters": {
    "type": "object",
    "properties": {
      "path": {
        "type": "string"
      }
    },
    "required": ["path"]
  }
}
```

The model uses the description to understand when it may be useful or even required to call a tool. 

### 1.3 Environment Context 
The environment includes things such as:
- the repository structure
- the working directory (`/home/user/projects/backend`)
- the build system (bazel)
- the version control state (current branch, uncommitted changes)
- the IDE state (open files, active editor) 

The harness obtains by directly interacting with the local operating system, the file system, the Git repository APIs, and the IDE APIs. 

Environment context is supplied through either
- **proactive context injection**, where the model automatically collects the context for the model, or
- **on-demand context retrieval**, where the model requests environment information through a tool.

### 1.4 Project Context
Project context is provided by the developers themselves through instruction files (`AGENTS.md`, `GEMINI.md`). There may be multiple instruction files at different depths in the project. The harness has an algorithm for discovering relevant instruction files that it will then place into a context. 

![Instruction Files in Repository Visualization](../../../../assets/agentic_engineering/coding_agents/02_context/instruction_files.png)

A simple algorithm is for example to just traverse the current working directory and collect the instruction files. Then, combine their contents with the root instruction file and inject it into the context. 

### 1.5 User Messages

User messages communicate the task, requirements, preferences and subsequent clarifications. 

For example:
```
Implement a gRPC endpoint that retrieves an account's
risk score. Follow the existing service architecture
and add unit tests.
```

A user message can contain natural language, source code, images, and other supported modalities. 

### 1.6 Assistant (Model) Messages
The context also contains the model's previous outputs, including:
- Natural-language responses
- Structured tool calls the model wants to execute or has executed in the past
- Implementation plans and decisions
- Reasoning content

### 1.7 Tool Results 
Contains information returned by the tools after the harness has executed them. 

Suppose the tool call is
```json
{
  "name": "read_file",
  "arguments": {
    "path": "src/risk_service.go"
  }
}
```

The harness reads the file and adds its content to the context:
```json
{
  "name": "read_file",
  "result": {
    "content": "package service\n\n..."
  }
}
```

### 1.8 Injected or Retrieved Context
The harness may proactively retrieve and inject relevant information without requiring the model to explicitly request it.

Examples include relevant code snippets obtained through semantic search, documentation, summaries of previous conversations and persistent memories.


## 2. Context Capacity and Token Budgets

### 2.1 Model-Specific Budget 
The **context window** defines the maximum number of tokens that a model can process within a single inference sequence, measured in tokens. We denote the maximum supported context length as $L_{\max}$. Some models have a combined input and output context limit which gives the constraint
$$
\boxed{
L_{\text{input}}+L_{\text{generated}}
\leq L_{\max}
}
$$

![Context Budget Allocation](../../../../assets/agentic_engineering/coding_agents/02_context/context_budget_allocation.png)

This requires the model to allocate a fraction of the token budget to generated tokens. As the context grows, the budget for generated tokens decreases.

The generated tokens can be split into:
- **reasoning tokens**: analyze the problem, evaluate approaches, and plan implemention.
- **visible output tokens**: Final text response, generated code, or structured tool calls.

$$
\boxed{
L_{\text{generated}}
=L_{\text{reasoning}}+L_{\text{visible}}
}
$$

### 2.2 Token Accumulation Across Iterations

A critical aspect of context capacity, is that **tokens accumulate across agentic iterations**. Without compaction or removal, the context of the current iteration $t+1$ will include the context of the previous iteration $t$:
$$
\boxed{
L_{t+1}=L_t+N_{t+1}
}
$$

where $L_t$ is the input context length at iteration $t$ and $N_{t+1}$ is the new context added after iteration $t$.

![Context Growth Across Agentic Iterations](../../../../assets/agentic_engineering/coding_agents/02_context/context_growth.png)

Moreover, the input token consumption grows quadratically with the number of iterations. Suppose each iteration approximately adds $\Delta$ tokens. The $t$-th iteration's context length is then
$$
L_t = L_0 + t \Delta
$$

The total input token consumption over $N$ inference requests is:

$$
\begin{aligned}
T_{\text{input}}
&=\sum_{t=0}^{N-1}(L_0+t\Delta)\\
&=NL_0+\Delta\frac{N(N-1)}{2}
\end{aligned}
$$

### 2.3 Computational Considerations
The context length also directly affects the computational complexity of various model operations

|Property|	Scaling with sequence length $n$|
|-|-|
|Context occupancy|	$O(n)$|
|KV cache memory |	$O(n)$|
|Standard dense prefill attention|	$O(n^2)$|
|Standard dense attention per decode step|	$O(n)$|

As the size of the token sequence $n$ increases, the computational efforts of the model also increase.

## 3. Context Lifecycle

![Context Lifecycle High-Level](../../../../assets/agentic_engineering/coding_agents/02_context/context_lifecycle.png)

We distinguish three levels of execution:
- **Session**: An ongoing interaction with the coding agent.
- **User turn**: A user prompt and the agent's associated work.
- **Agentic iteration**: An individual model inference and its associated actions.

A session can contain multiple user turns, and each user turn can contain multiple agentic iterations.

### 3.1 Session Initialization and Session State

When the coding agent starts a new session, the harness initializes state for subsequent interactions. A **session state** includes things like
- **system instructions**: Provider-defined instructions
- **tools**: Built-in tools and external tools via MCP
- **project instructions**: `AGENTS.md` or `GEMINI.md`.
- **environment**: Working directory, OS, etc.
- **configuration**: User preferences, model selection, permission settings.
- **persistent memory**: Relevant knowledge retrieved from previous sessions.
- **Conversational history**: Previous messages (if resuming a session).

A (simplified) state object could look as follows:
```py
@dataclass
class SessionState:
    system_instructions: str
    tools: list[ToolDefinition]
    project_instructions: list[str]
    environment: EnvironmentContext
    history: list[Message]
    memory: list[MemoryEntry]
    task_state: TaskState
    config: AgentConfig
```

The session state is continuously updated as the session progresses.

### 3.2 User Turn Initialization

When the user submits a new prompt the harness may perform several operations:
- Append the user message to the conversation history
- Refresh environmental data
- Estimate context consumption and determine available generation budget
- Discover additional applicable project instructions (from instruction files)

This means that the session state is updated when a new user prompt comes in. The updated session state is then ready for a new agentic loop.

### 3.3 Context Assembly

In each agentic loop, we produce **assemble the context from the session state**. 

Simplified:
```py
def assemble_context(state, model_config):

    input_budget = (
        model_config.context_window
        - model_config.generation_budget
        - model_config.safety_margin
    )

    request = InferenceRequest(
        system=state.system_instructions,
        tools=state.tools,
        messages=[
            format_environment(state.environment),
            format_instructions(state.project_instructions),
            *select_relevant_memories(state.memory),
            *state.history,
        ],
    )

    if count_tokens(request) > input_budget:
        request = compact_context(request, input_budget)

    return request
```

### 3.4 Context Mutation

The context/session state is continuously updated. We will get more specific later on, but the five fundamental operations are:

![Context Mutation Fundamental Operations](../../../../assets/agentic_engineering/coding_agents/02_context/context_mutation.png)


### 3.5 Formalizing the Context Lifecycle
Each agentic iteration consists of 4 operations. Let $X_t$ be the session before the $t$-th agentic iteration. 
1. **Context Assembly**: We gather the context we transmit in an inference request.
  $$
  C_t = \operatorname{Assemble}(X_t)
  $$
2. **Model inference**: Send the inference request and receive a response $Y_t$.
  $$
  Y_t = \operatorname{Model}(C_t)
  $$
3. **Tool execution**: Execute any tool the model requested.
  $$
  R_t = \operatorname{Execute}(Y_t^{\text{tool}})
  $$
4. **Session state transition**: Update the session state with the model response and the tool calls.
  $$
  X_{t+1} = \operatorname{Update}(X_t, Y_t, R_t)
  $$

## 4. Prompt Caching

### 4.1 The Connection to KV Caching
Recall that a KV cache stores the key and value representations for already seen tokens in each layer and each head. Specifically, the entries of 

$$
K=HW_K,\qquad V=HW_V
$$

are memorized into a fast lookup. This enables caching within an inference request. **Prompt caching enables caching across inference requests**, when subsequent requests share large chunks of their context. This is often the case for coding agents. Subsequent agent iterations share system instructions, tool calls, and messages. Instead of recomputing the key and value representations of previously seen context blocks, we cache them to avoid recomputation.

![Prompt Caching vs. No Prompt Caching](../../../../assets/agentic_engineering/coding_agents/02_context/prompt_caching.png)

**Prompt caching is essentially KV caching extended across multiple inference requests**. The model infrastructure persists the key and value matrices of a single inference request. I.e., after the model finishes generation we have 
$$
K_{\text{cached}}, V_{\text{cached}}
$$

for each head.

### 4.2 Prefix Mechanism
When a new request comes in we can use parts of the cached matrices. Specifically, we can use the cached representations for as long as the prefixes of the previous and current token sequence matches. Once a mismatch occurs, all later positions must compute their representations $K_{\text{new}}$ from scratch using the standard prefill step. 

$$
K=K_{\text{cached}}\Vert K_{\text{new}}
$$

$$
V=V_{\text{cached}}\Vert V_{\text{new}}
$$

Note that multiple sessions might be using the same frontier model. The model infrastructure holds separate caches for each session.

![Prompt Caching Multiple Sessions](../../../../assets/agentic_engineering/coding_agents/02_context/prompt_caching_multiple_sessions.png)

In practice, different sessions/users can share cached representations. However, this requires their prefixes to match.

### 4.3 Benefits of Prompt Caching
Model providers frequently **charge less for cached input tokens**. E.g.,
$$
p_{\text{input}}=\$3/\text{million tokens}
$$

$$
p_{\text{cached}}=\$0.30/\text{million tokens}
$$

$$
p_{\text{output}}=\$15/\text{million tokens}
$$

Furthermore, prompt caching has obvious computational benefits, because certain intermediate representations are not recomputed each time. Suppose the total context length is $n = p+m$, where $p$ denotes the number of cached tokens.

A full attention layer computes the query-key dot product for all pairs:
$$
A_{\text{full}}=\frac{n(n+1)}{2}
$$

With caching we only compute attention between 
- cached and non-cached pairs
- non-cached and non-cached pairs
$$
\boxed{
A_{\text{cached}}
=mp+\frac{m(m+1)}{2}
}
$$

![Prompt Caching Multiple Sessions](../../../../assets/agentic_engineering/coding_agents/02_context/prompt_caching_multiple_sessions.png)

### 4.4 Cache Lifecycle


![Prompt Caching Lifecycle](../../../../assets/agentic_engineering/coding_agents/02_context/prompt_caching_lifecycle.png)

Eventually we must also remove stored key and value matrices to make room for new ones. Possible eviction policies include time to live (TTL), least recently used (LRU), or priority-based eviction.

### 4.5 Cache-Aware Context Engineering

While the harness doesn't directly have influence over the model infrastructure's prompt caching mechanism, it can define its **context construction strategy to effectively utilize the prompt cache**. This can include
- Placing stable information (that never changes), such as system instructions, before dynamic information. 
- Preferring append-only context updates. Context updates are added to the end of the context. 
- Avoid unnecessary context compaction.

## 5. Context Compaction

Context compaction is the process of reducing the number of token in the model's context while attempting to preserve the information necessary to continue solving the task. This is especially important for long-running tasks/session, because the context window limit will eventually be reached.  

### 5.1 When Do We Compact?

There are several mechanisms for triggering compaction:
- **Threshold based**: When the current context length exceeds a predefined fraction $\alpha \in (0,1)$ of the maximum content length
  $$
  L_{\text{input}} \ge \alpha L_{\max}
  $$
- **Predictive compaction**: The harness estimates the generated tokens for the next inference call. If they, in combination with the current context length, exceed $L_\max$ then we compact.
- **Manual compaction**: The user explicitly requests compaction through `/compact` or `/compress` commands. 

### 5.2 How Do We Compact?
There are various ways in which we can compact:
- **Sliding window truncation**: We retain only the $k$ most recent messages from the context, not including the stable instructions $S$. I.e., we compact
  $$
  C= [S, m_1, \dots, m_n]
  $$
  into 
  $$
  C' = [S, m_{n-k+1}, \dots, m_n]
  $$
  This approach is not great, because it does not consider how important the information is that it discards.
- **LLM-based summarization**: This is an important compaction mechanism in modern coding agents. The harness uses an LLM to produce a shorter representation of the relevant information. For example, a 140'000 token conversation history is compressed into an 8'000 token structured task summary. The harness supplies instructions describing how the summarization logic works. It declares what must be preserved and what can be removed:
  ```
  Summarize the preceding conversation so that another
  software engineering agent can continue the task.

  Preserve:

  - The original user objectives and requirements.
  - Explicit constraints and prohibited actions.
  - Relevant architectural decisions and their rationale.
  - Files inspected and modified.
  - Implementation progress.
  - Tests executed and their exact results.
  - Known errors and unsuccessful approaches.
  - Remaining tasks and proposed next steps.
  - References needed to retrieve original information.

  Remove:

  - Redundant file contents.
  - Repeated terminal output.
  - Superseded implementation details.
  - Irrelevant investigations.
  - Conversational filler.

  Do not invent information.
  Distinguish verified facts from assumptions.
  ```
- **Selective context pruning**: The harness selectively removes individual pieces of information that are less likely to still be relevant. 
  - **Tool result pruning**: Prune irrelevant parts of a tool result
  - **Observation replacement**: Suppose a file has been read and updated multiple times. We keep only the last read of the file. 
  - **Relevance-based pruning**: We estimate the relevance of $s_i=f(q, m_i, X_t)$ of each context element $m_i$, based on the current user objective $q$ and the current task state $X_t$. We then conceptually compact with a Knapsack-like approach:
    $$
    \boxed{
    \max_{z_1,\ldots,z_n}
    \sum_{i=1}^{n}s_i z_i
    }
    $$

    subject to:
    $$
    \sum_{i=1}^{n}L_i z_i\leq B
    $$

    $$
    z_i\in\{0,1\}
    $$

## 6. Context Degradation

**Context degradation** describes the deterioration of a model's ability to retrieve, interpret and reason over information as its context becomes longer, noisier or more inconsistent. There are various factors that can enable context degradation. 

### 6.1 Theoretical vs. Effective Context Length

The **theoretical context length** is the context length that a model's infrastructure can handle. The **effective context length** is the context length at which the model can still operate on effectively, for a particular task. 

A model might be able to handle $L_\text{max} = 1'000'000$ tokens, but for the given task it performs best for an effective length of $L_{\text{eff}} = 200'000$.

The type of task matters a lot for effective context length. For example, a model may successfully retrieve a specific identifier from a 500,000-token context but struggle to correctly combine ten interdependent architectural requirements distributed across a 100,000-token context.

### 6.2 Attention Dilution

Attention dilution provides a mathematical intuition as to why longer or ambiguous contexts may lead to lower performance. 

Consider the example
```go
// Actually relevant to the task
const AccountSuspensionThreshold = 0.95

// Not relevant to the task, but similar. They are distractions
const ProductRemovalThreshold = 0.85
const AccountReviewThreshold = 0.70
const LegacyAccountSuspensionThreshold = 0.90
```

Now, let $r$ be a relevant token with attention logit $s_r$, and suppose we have $N$ such distractor tokens with attention logit $s_d$ each. For simplicity, assume that all other tokens have 0 logits. The attention weight assigned to the relevant token is 

$$
\alpha_r = \frac{e^{s_r}}{e^{s_r} + Ne^{s_d}} 
$$

The more distractor tokens we have, the more likely it is that we dilute the attention towards the relevant token. 


### 6.3 Lost in the Middle

The *Lost in the Middle* paper (2024) found that models tend to perform better at their task when relevant information is given at the beginning and at the end of the context. Information in the middle tends to be lost more easily. 

![Lost in the Middle Plot](../../../../assets/agentic_engineering/coding_agents/02_context/lost_in_the_middle.png)

Lost in the middle is an empirical tendency, not a universal law. 

### 6.4 Context Rot
**Context rot** is a broader term describing the deterioration of model performance as the context grows. For coding agents, there are several mechanisms through which context rot can manifest:
- **Information accumulation**: Increasing amounts of information compete for the model's processing capacity.
- **Distractors**: Deceptively similar information makes relevant information harder to find.
- **Stale observations**: Previously corrected source code or environment information becomes outdated. For example, `RiskThreshold` has changed over the last few agentic iterations:
  ```go
  //After iteration 1
  const RiskThreshold = 0.95

  //After iteration 5
  const RiskThreshold = 0.7

  //After iteration 10
  const RiskThreshold = 0.6
  ```
  All three observations remain in the context unless the harness removes earlier ones.
- **Contradictory information**: Multiple contradictory statements exist in the context. For example, the `README.md` says the project uses Python 3.10, but the CI configuration uses Python 3.12.
- **Error accumulation**: Incorrect earlier conclusions remain in the context and influence subsequent reasoning. Suppose the agent is tasked with designing and then implementing a new model for a recommender system. In one of its earlier iterations it determines that candidates require no business logic for filtering. However, this is a wrong assumption. Not all users have access to all products. As a result future architectural decisions lean on a wrong assumption, making the entire architecture infeasible.
- **Task Drift**: The agent progressively moves away from the original user objective. Each decision may appear logically reasonable, but the over trajectory no longer serves the user's request. Example
  ```
  Original task:
  Add a risk scoring endpoint.

  Agent discovers:
  An inefficient repository implementation.

  Agent begins:
  Refactoring the repository.

  Agent discovers:
  An outdated dependency.

  Agent begins:
  Migrating the dependency.

  Original endpoint:
  Still not implemented.
  ```

### 6.5 Mitigation Strategies

- **Selective context retrieval**: Instead of providing the entire codebase, retrieve/reference files that are specifically relevant to the task. This improves context signal density.
- **Proactive context compaction**: Instead of waiting to compact context once the context window reaches capacity, we can actively compact to increase context quality. Even if the context window is only 40% full, if it contains a lot of obsolete information, compaction may be useful.
- **Context organization**: The way in which the information is organized in the context might make a difference in the quality of the response. What do we place at the beginning? What do we place at the end? Is there certain information that should appear before another specific information? E.g., maybe the reasoning should appear before a decision, because the decision is based on the reasoning. The optimal ordering depends on the model provider's serialization rules and the agent's task.
- **Context isolation through subagents**: Instead of performing the full investigation in the main agent, which would drastically increase the context length, we hand off independent work chunks to subagents. The subagents perform these tasks and return concise, summarized results that are then injected into the main agent's context.
  ![Context Isolation via Subagents](../../../../assets/agentic_engineering/coding_agents/02_context/context_isolation_subagents.png)

### 6.6 Fundamental Context Engineering Trade-Off

If we don't supply enough context, the model may not have all the information it needs to perform a task well. If we supply too much information we risk context degradation. The goal is to find a sweet spot that balances both. We want to supply the context with enough information to complete the task well, but not too much that it confuses itself.
![Context Isolation via Subagents](../../../../assets/agentic_engineering/coding_agents/02_context/context_isolation_subagents.png)

## 7. Context Retrieval 
**Context retrieval** is the process of identifying, accessing and injecting task-relevant information into the model's context from sources outside its current context window. This is incredibly important for coding agents as code bases can contain millions of lines of code of which only a small subset is relevant for the task.

A retrieval system connects information from a much larger information environment to the model's context window. The information environment include sources such as
- **Source code repository**: Files, functions classes
- **Documentation**: Internal and external knowledge
- **Version control**: Commits, diffs, history
- **Runtime environment**: Logs, tests, diagnostics
- **Persistent memory**: Decisions, previous sessions
- **External services**: APIs, MCP servers, search 

Conceptually, given a query $q$, an external information corpus $\mathcal D$, and the current agent state $X_t$, retrieval produces a set of relevant information:

$$
R_t = \operatorname{Retrieve}(q, \mathcal D, X_t)
$$

The harness then incorporates the retrieved context into the model's context:

$$
C_t = \operatorname{Assemble}(X_t, R_t)
$$

The goal of retrieval is not simply to fetch the relevant information perfectly. Instead, it is to retrieve **sufficient, precise and up-to-date information at an acceptable computational and token cost**. A retrieval system that provides the relevant information perfectly, but takes 2 minutes and 50 LLM calls is not what we're looking for. 

### 7.1 Proactive vs. Just-in-time Retrieval

**Proactive retrieval** is retrieval that is **triggered by the harness itself**. The harness automatically retrieves potentially relevant information before submitting an inference request. Suppose the user prompts

```
Implement rate limiting for the account verification API.
```

The harness might automatically:
1. embed the user prompt
2. search a codebase index
3. retrieve relevant source code
4. rank and filter the retrieved candidates
5. inject the selected code into the context/inference request

**Just-in-time retrieval** is retrieval that is **triggered by the model itself**. In an agentic loop, the model determines itself which information it needs. For example:

```py
# Iteration 1: The model calls a tool to search which files exist
search_files("account verification")


# Iteration 2: The harness makes the tool call can provides a list of the files
# As a result the model requests to read a specific file that seems to be relevant for the initial prompt regarding verification 
read_file("src/verification/service.go")
```

JIT retrieval allows the model to formulate **increasingly precise retrieval queries based on what it has already discovered**.

### 7.2 Lexical Retrieval

Lexical retrieval identifies relevant information based on matching textual terms, identifiers or patterns. 

A very basic but strong tool is **direct text search**: Check if a keyword or pattern appears in some information corpus. Direct text search can be performed on
- **filenames**: `find . -name *.proto` returns
  ```
  ./src/risk/signals/v1/signal.proto
  ./src/risk/signals/v1/entity_snapshot.proto
  ./src/risk/signals/v1/evidence_ref.proto
  ```
- **paths**: `glob("**/*risk*.go")` returns
  ```
  ./src/risk/scoring/v1/account_risk.go
  ./src/risk/scoring/v1/product_risk_model.go
  ```
- **file content**: `rg "AccountRiskScore` returns
    ```
    proto/account.proto:42: message AccountRiskScore {
    src/risk_service.go:81: func GetAccountRiskScore(
    src/risk_service_test.go:24: func TestGetAccountRiskScore(
    ```
    `rg` (ripgrep) is incredibly useful because it also provides the path and the line number of where the keyword/pattern was found. `rg` also supports regular expression search: `rg ""func.*RiskScore`
- **git**: Giving the agent access to git is incredibly useful, because it allows the agent to search in the history of the project. What changed and why? Did we go wrong at some point? Do we need to revert anything?
  - `git grep RiskRepository` searches for occurrences of `RiskRepository` in the currently tracked files.
  - `git log -S "RiskThreshold` returns all the commits that changed how often the term `RiskRepository` occurred.
    ![Git Log Example](../../../../assets/agentic_engineering/coding_agents/02_context/git_log_example.png)
    

For larger repositories, scanning every file for a search term quickly becomes inefficient. To speed this up, we build an **inverted index**, which maps words to document IDs. Each document represents a specific code chunk. The set of documents is stored in a **document store**, which maps document/chunk IDs to its relevant information. A simplified document store could look like this:
```json
{
  "D1": {
    "file_path": "src/risk/scoring.py",
    "start_line": 12,
    "end_line": 13,
    "language": "python",
    "symbol": "compute_account_risk_score",
    "content": "def compute_account_risk_score(account):\n    return account.risk_score"
  },
  "D2": {
    "file_path": "src/verification/service.py",
    "start_line": 24,
    "end_line": 25,
    "language": "python",
    "symbol": "verify_account",
    "content": "def verify_account(account):\n    return account.is_verified"
  },
  "D3": {
    "file_path": "src/risk/product.py",
    "start_line": 8,
    "end_line": 9,
    "language": "python",
    "symbol": "compute_product_risk_score",
    "content": "def compute_product_risk_score(product):\n    return product.risk_score"
  }
  ...
}
```

We have three documents: D1, D2, and D3. The inverted index then may look as follows:
```json
{
  "account": [
    {"chunk_id": "D1", "term_frequency": 3},
    {"chunk_id": "D2", "term_frequency": 3}
  ],
  "risk": [
    {"chunk_id": "D1", "term_frequency": 2},
    {"chunk_id": "D3", "term_frequency": 2}
  ],
  "score": [
    {"chunk_id": "D1", "term_frequency": 2},
    {"chunk_id": "D3", "term_frequency": 2}
  ],
  "verify": [
    {"chunk_id": "D2", "term_frequency": 1}
  ],
  "product": [
    {"chunk_id": "D3", "term_frequency": 3}
  ],
  ...
}
```

Now, suppose the agent issues the query `account risk`. The above index quickly finds that the words in the query appear in the documents D1, D2 and D3. However, a single query may find hundreds or thousands of documents that contain the query's words. We require a way to rank them, which motivates **BM25**. For a given query $q$ and a document corpus $\mathcal D = \{D_1, \dots, D_N\}$, BM25 assigns document $D_i$ a score. Using the scores, we can rank the chunks. 

For a given query word $w$, BM25 scores the document as a combination of:
- **Inverse document Frequency (IDF)**: How rare/informative is the term $w$ across the entire document corpus? Mathematically, we have
  $$
  \operatorname{IDF}(w) = \ln \left( 1 + \frac{N- n(w) + 0.5}{n(w) + 0.5} \right)
  $$
  where $N$ is the total number of documents and $n(w)$ is the number of documents containing the word $w$ at least once. 
    - When the term is extremely rare, then the fraction is a large positive number. For example, $N = 10'000$ and $n(w)=10$ gives the fraction $\frac{9900.5}{10.5} \approx 942.9$. Even after taking the logarithm this results in an IDF of approximately 6.85.
    - When the term is extremely common, the fraction is a small positive number close to 0. As a result, the IDF is close to 0.
    ![IDF Score Plot](../../../../assets/agentic_engineering/coding_agents/02_context/idf_plot.png)

- **Normalized Term Frequency (NTF)**: How strong is the presence of the word $w$ within this particular document? Mathematically, we have
  $$
  NTF(w) = \frac{f_{w,D} \cdot (k_1 +1)}{f_{w,D} + k_1(1-b + b \frac{|D|}{\text{avgdl}})}
  $$
  where 
    - $f_{w,D}$ measures how often the term $w$ appears in the document $D$.
    - $k_1$ is a term-frequency saturation parameter. It controls how quickly additional occurences of a term in the same document loose importance. Typical range is $[1.2, 2.0]$ 
    - $b$ is a length normalization parameter. It controls how strongly document length influences the score. $b=0$ means no document length normalization. $b=1$ means full document length normalization.
    ![NTF Score Plot](../../../../assets/agentic_engineering/coding_agents/02_context/ntf_plot.png)



$$
\operatorname{BM25}(q, D) = \sum_{w \in q} 
$$

### 7.3 Semantic Retrieval

Semantic retrieval focuses on meaning rather than textual overlap. An embedding model produces embeddings for the query and the candidate code chunks $c_i$:
$$
z_q = f_\theta(q) \in \mathbb R^d
$$

$$
z_{c_i} = f_\theta(c_i) \in \mathbb R^d
$$

A similarity function then measures the relevance of each chunk:
$$
\boxed{
s(q,c_i)=
\frac{z_q^\top z_i}
{\|z_q\|\|z_i\|}
}
$$

![Semantic Search in Vector Space](../../../../assets/agentic_engineering/coding_agents/02_context/semantic_vector_space.png)

The top-$K$ most similar chunks are returned:
$$
R_K(q)=
\operatorname{TopK}_{c_i\in\mathcal D}
s(q,c_i)
$$

In practice, scoring every chunk for a query may be infeasible when millions of chunks exist, because for $N$ code chunks and vector dimension $d$ an exhaustive search is $\mathcal O(Nd)$. Approximate methods (HSNW, IVF, Quantization) exist.


### 7.4 Codebase Indexing

For a coding agent to be able to use indexed retrieval, the repository must first be transformed into searchable representations. The **indexing pipeline** discovers files, parses and chunks them, and finally constructs a searchable representation that it then persists:

![Codebase Indexing Pipeline](../../../../assets/agentic_engineering/coding_agents/02_context/indexing_pipeline.png)

A critical design choice is the **code chunking strategy**: How do we split code into retrievable units. Several approaches exist:
- **File-level chunking**: Each file is a single searchable document. Simple but potentially multiple unrelated responsibilities.
- **Fixed-size chunking**: A file is split into chunks of a specified number of tokens. Potentially with overlap. Suppose a document consists of 100'000 tokens, each chunk is 1000 tokens and the overlap is 200 tokens. The chunks are then: `[0-1000], [800-1800], [1600-2600], ...`
- **Syntax-aware chunking**: Source code is divided into structural boundaries. For example, each function or class is its own chunk.

A code chunk should generally be indexed together with its metadata:
```json
{
  "chunk_id": "chunk_1829",
  "repository": "risk-platform",
  "path": "src/risk_service.go",
  "language": "go",
  "symbol": "ComputeRiskScore",
  "symbol_type": "function",
  "start_line": 81,
  "end_line": 132,
  "content_hash": "sha256:...",
  "content": "func ComputeRiskScore(...) {...}"
}
```

We've looked at the lexical index before. Words map to document/chunk IDs (inverted file index) and the IDs map to the actual chunks (document store) including the content and metadata. 

A **vector index** consists of three main components:
1. **Document store**: Same as in the lexical index. Maps chunk IDs to content and metadata.
2. **Vector store**: Associates embeddings with their corresponding chunk IDs.
  ```json
  [
    {
      "chunk_id": "chunk_1829",
      "embedding": [0.12, -0.34, 0.87, 0.21]
    },
    {
      "chunk_id": "chunk_1830",
      "embedding": [0.09, -0.29, 0.81, 0.16]
    },
    {
      "chunk_id": "chunk_1831",
      "embedding": [-0.65, 0.42, 0.11, -0.53]
    }
  ]
  ```
3. **ANN index**: Organizes the vectors into a searchable data structure that enables efficient ANN retrieval. 

When a query arrives its embedding is computed. The ANN index is used to retrieve the $K$ nearest neighbor embeddings. These are then used to retrieve the chunk IDs. Finally, we use the chunk IDs to get the actual chunks.  

### 7.5 Structural and Graph-based Retrieval

A repository can conceptually be represented as a heterogeneous code dependency graph. 

$$
G=(V,E,\mathcal T_V,\mathcal T_E)
$$

where $\mathcal T_V, \mathcal T_E$ are node and edge types. 

**Node types** can include:
- Files: `risk_service.go`
- Functions: `ComputeRiskScore()`
- Class or struct: `RiskService`
- Build target: `//src:risk_service`
- Tests: `TestComputeRiskScore`

**Edge types** can include:
- `CALLS`: Function invokes another function
- `IMPORTS`: File imports a package or another file
- `TESTS`: Test verifies a function

![Code Dependency Graph Example](../../../../assets/agentic_engineering/coding_agents/02_context/code_dependency_graph.png)

Such a graph can be used for retrieval by considering an initial set of relevant nodes and then expanding from there. For example, we may iteratively expand the neighborhood:
$$
R^{(k)} = \bigcup_{v \in R^{(k-1)}} \mathcal N(v)
$$

Obviously more sophisticated methods exist.

### 7.6 Agentic Search

**Agentic search** means that the model drives what is being searched for. Agentic search can leverage any of the mentioned retrieval approaches (direct, indexed, structural).

Suppose the user prompt is

```
Implement an account risk scoring function.
```

The model receives this prompt in its context. As a result it decides on a set of tool calls to begin retrieval:

```py
candidates = []
candidates.append(search_files("**/*risk*"))
candidates.append(rg(["risk", "account"]))
candidates.append(lexical_index(["risk", "account", "score"]))
candidates.append(semantic_index(["risk scoring function"]))

chunks = merge_and_rank(candidates)
```


Note that **a modern coding agent can be highly effective without maintaining either a lexical or a semantic codebase index**. The intelligence resides in how the model uses its retrieval tools, rather than the retrieval algorithms themselves. 

## 8. Persistent Memory

**Persistent memory** is the mechanism through which a coding agent retains information beyond the lifetime of an individual session or context window. It allows the agent to use previously acquired knowledge, establish project conventions and resume unfinished tasks across session without rediscovering the relevant information.

In general, 

### 8.1 Cross-Session Memory
**Cross-session memory** allows a coding agent to retain knowledge acquired in previous sessions.

Information worth persisting:
- **User preferences**: Coding styles, testing strategies, documentation styles.
- **Architectural knowledge**: How particular components or services interact with each other. Helps the agent understand what conceptual components and systems exist, and how they are connected, without having to scan the files over and over again.
- **Previous decisions / Design documents**: The reasoning for previous architectural decisions. This captures the developers intent for what the system is supposed to be, and why things are implemented they way they are.
- **Lessons learned**: Previously encountered problems and how they were solved. This may help the agent avoid the same solve in the future. 
- **Project-specific knowledge**: Undocumented conventions.
- **Task-specific knowledge**: Knowledge about an unfinished task.

Cross-session memory requires two fundamental operations:
- **Memory writing**: Identifying information worth preserving and persisting it. Either explicitly triggered by the user or automatically performed by the harness.
- **Memory retrieval**: Identify information relevant to the current task and inject it into the context.


![Cross-Session Memory Visualization](../../../../assets/agentic_engineering/coding_agents/02_context/cross_session_memory.png)

### 8.2 Instruction Files

**Instruction files** (`AGENTS.md`) primarily communicate how the agent should operate. They can also be viewed as persistent memory. 

Instruction files can be placed multiple directories of the repository. We always have one at the root which generally is always injected into the context. How the other instruction files are discovered and injected is the harness' responsibility. A reasonable discovery algorithm would be to inject all instruction files that are in the directories appearing in a path of an accessed file. Suppose the agent accesses `/repository/src/risk/scoring.py`. The directories in the path are `repository`, `src`, and `risk`. The harness injects `repository/AGENTS.md`, `src/AGENTS.md`, and `risk/AGENTS.md` if they are available. 

![Instruction Files Discovery Example](../../../../assets/agentic_engineering/coding_agents/02_context/instruction_files_discovery.png)

The **root instruction file** should contain:
- *Global rules* that always apply regardless of the specific task. E.g., `Always use gRPC for API endpoints.`
- *Build, test and linting commands* so that the agent can autonomously perform them.
- *Pointers to detailed documentation*. Aids the agent in retrieving relevant information.
- *Repository structure*. Helps the agent locating and understanding responsibilities of major components.
- *Coding conventions*, which ensure a consistent structure and syntax.
- *Security constraints* such as how to handle secrets, sensitive data and restricted operations.

The **nested instruction files** should contain:
- *Local architecture*: Internal design and abstractions
- *Component responsibilities*
- *Component-specific constraints* such as technical or business requirements.
- *Integration contracts*: Expectations of other components toward the local architecture.
- *Local testing commands*

### 8.3 Task Checkpointing

**Task checkpointing** is the process of persisting the state of an ongoing task so that it can be resumed in a later session. A checkpoint typically contains
- The status of the task: Signals whether the task is done, or not.
- The original task objective and requirements: Helps the agent understand what we want to achieve.
- Completed and remaining subtasks: Tells the agent what work has already been done and what work needs to be tackled next. 
- Architectural decisions, general rationale or otherwise relevant information

### 8.4 The Staleness Problem

A main challenge of persistent memory is that the persisted information can become stale: Documentation is outdated or the instruction files no longer reflect the current state of the repository. 

There are three fundamental strategies to combat stale persistent memory:
- **Prevention**: Reduce the amount of information that could become stale. Each piece of information should have a single source of truth. E.g., we shouldn't say that the project's Python version is 3.12 in five different files. 
- **Detection**: We require a mechanism that identifies when persisted memory no longer reflects reality.
- **Correction**: Update, invalidate or remove outdated information.

A clean way to address the problem is by introducing **LLM-based event-driven documentation maintenance**. For a defined set of events, a documentation maintenance agent retrieves possibly affected documentation, reviews them and proposes fixes. Such events could be file modifications, Git commits, pull requests and so on.

![Event-Driven Document Maintenance Agent Workflow](../../../../assets/agentic_engineering/coding_agents/02_context/event_driven_documentation_maintenance.png)
