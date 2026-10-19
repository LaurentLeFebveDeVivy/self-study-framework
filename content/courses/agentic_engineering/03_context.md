---
course: agentic_engineering
chapter: 3
title: Context
tags: [llm, agents, agentic-engineering, tooling]
prerequisites: [1]
status: reviewed
last_revised: 2026-10-19
---

# Context

## Learning Objectives
- Explain precisely what "context" refers to at inference time, and trace how structured API fields become the single token sequence a model's forward pass conditions on.
- Explain what a context window bounds, and why its size differs across models in terms of attention cost, KV-cache memory, positional encoding, and tokenizer efficiency.
- Identify every component of a real, assembled context, grounded in an officially published system prompt and in artifacts directly observable in a live session.
- Construct a complete, literal example of a context payload as it would actually be sent to an LLM.
- Trace the full context lifecycle within a session: growth, compaction, prompt caching, and token accounting.
- Describe exactly what Claude Code persists to disk across sessions, and design a reliable cross-session handoff workflow from it.
- Evaluate the trade-offs between resuming a prior session's transcript and starting fresh from a durable summary.

## Table of Contents
- [1. What Context Actually Is](#1-what-context-actually-is)
  - [1.1 The Literal Answer: Context Is the Complete Input](#11-the-literal-answer-context-is-the-complete-input)
  - [1.2 From Structured Fields to One Token Sequence](#12-from-structured-fields-to-one-token-sequence)
  - [1.3 What Context Is Not: No Hidden State Between Calls](#13-what-context-is-not-no-hidden-state-between-calls)
- [2. The Context Window](#2-the-context-window)
  - [2.1 What a Context Window Actually Bounds](#21-what-a-context-window-actually-bounds)
  - [2.2 Why Size Differs by Model](#22-why-size-differs-by-model)
  - [2.3 The Field Today: A Grounded Comparison](#23-the-field-today-a-grounded-comparison)
  - [2.4 Effective vs. Advertised Context: Lost in the Middle](#24-effective-vs-advertised-context-lost-in-the-middle)
- [3. Anatomy of a Real Context](#3-anatomy-of-a-real-context)
  - [3.1 The Components, Named Precisely](#31-the-components-named-precisely)
  - [3.2 A Real, Published System Prompt, Annotated](#32-a-real-published-system-prompt-annotated)
  - [3.3 What's Literally in This Conversation's Context Right Now](#33-whats-literally-in-this-conversations-context-right-now)
  - [3.4 Assembling One Full, Literal Context Payload](#34-assembling-one-full-literal-context-payload)
- [4. Context Management and Lifecycle](#4-context-management-and-lifecycle)
  - [4.1 Growth: What Gets Appended, and How Fast](#41-growth-what-gets-appended-and-how-fast)
  - [4.2 Compaction, Precisely](#42-compaction-precisely)
  - [4.3 Prompt Caching, Briefly](#43-prompt-caching-briefly)
  - [4.4 Token Accounting: Seeing What You're Actually Spending](#44-token-accounting-seeing-what-youre-actually-spending)
- [5. Preserving Context Across Sessions](#5-preserving-context-across-sessions)
  - [5.1 What Actually Gets Persisted to Disk, and Where](#51-what-actually-gets-persisted-to-disk-and-where)
  - [5.2 Two Continuity Strategies: Resume vs. Start Fresh](#52-two-continuity-strategies-resume-vs-start-fresh)
  - [5.3 Hands-On: The Friday-to-Monday Handoff](#53-hands-on-the-friday-to-monday-handoff)
  - [5.4 Trade-offs: When to Resume vs. When to Start Fresh](#54-trade-offs-when-to-resume-vs-when-to-start-fresh)

## 1. What Context Actually Is
<!-- tags: llm, agents -->

A model has no state other than the token sequence in front of it at the moment it generates. This section makes that precise enough to answer your exact question — yes, context really is the full text given to the LLM, with one important nuance about what "text" means at the point the model actually sees it.

### 1.1 The Literal Answer: Context Is the Complete Input

**Context** is the complete set of tokens the model conditions on to produce its next output — nothing more, nothing less. At the engineering level you work at (the Messages API, or any provider's equivalent), this means: the system prompt, every prior turn of the conversation, every tool definition offered, every tool result returned, and anything else explicitly included in the request — concatenated, in full, every single time. There is no separate "memory" the model consults, no server-side session the provider maintains between your calls, no partial context the model remembers from last time unless you resend it. If a fact isn't literally present in the tokens of this request, the model does not know it, full stop.

This is not a simplification for teaching purposes — it is the actual contract of a stateless inference API. An agentic loop's message list grows monotonically, with nothing removed mid-loop, precisely because the entire list — not a reference to it — is what gets resent on every single turn.

### 1.2 From Structured Fields to One Token Sequence

The context you *construct* (a `system` string, a `messages` array with `role`/`content` pairs, a `tools` array of JSON schemas) is not literally what the transformer's attention mechanism operates over. Before that one forward pass — the single computation that produces the next output, conditioned on everything before it — all of that structured JSON has to be **serialized into one flat sequence of tokens**, with some mechanism marking where one role's turn ends and the next begins.

Anthropic does not publicly disclose the exact serialization format current Claude models use internally — this is treated as an implementation detail, and reasonably so, since publishing it would mostly just give adversarial prompt-engineering a head start. But the general mechanism is not speculative: Anthropic's own **legacy Text Completions API** (still documented today as deprecated, with no further new models or features being made compatible with it — the specific EOL dates you'll see on that page belong to individual *models*, like Claude Sonnet 4.5's November 30, 2026 retirement, not to the API itself) required *you* to perform this exact serialization by hand, as a plain string. Here is the API reference's own real example, request and response:

```bash
curl https://api.anthropic.com/v1/complete \
    -H 'Content-Type: application/json' \
    -H 'anthropic-version: 2023-06-01' \
    -H "X-Api-Key: $ANTHROPIC_API_KEY" \
    -d '{
          "max_tokens_to_sample": 256,
          "model": "claude-2.1",
          "prompt": "\n\nHuman: Hello, world!\n\nAssistant:",
          "temperature": 1
        }'
```
```json
{"id": "compl_018CKm6gsux7P8yMcwZbeCPw", "completion": " Hello! My name is Claude.", "model": "claude-2.1", "stop_reason": "stop_sequence", "type": "completion"}
```

*(Source: [Anthropic, Create a Text Completion](https://platform.claude.com/docs/en/api/completions/create).)* That `prompt` field is public proof of the underlying mechanism: a multi-turn conversation really is, underneath any structured wrapper, one string with role-delimiting markers (`\n\nHuman:` / `\n\nAssistant:`), and the model is trained to continue it correctly from wherever that string leaves off. The modern Messages API does this serialization *for* you — you supply structured `role`/`content` objects, and the provider's infrastructure performs the equivalent flattening before the tokens ever reach the model — but the mechanism it's doing on your behalf is the same one that `prompt` string makes visible by hand.

### 1.3 What Context Is Not: No Hidden State Between Calls

Three things people reasonably assume exist but don't, given the resend-everything contract above:

- **It is not a database the model can query.** A tool result that was in turn 3's context is still there in turn 4 only because the harness resent it as part of turn 4's request — the model did not "look it up" a second time.
- **It is not server-side memory that persists automatically between separate API calls.** Two independent Messages API requests, even from the same user seconds apart, share nothing unless your own code carried the first request's messages into the second.
- **Even product features that feel like persistent memory are this mechanism automated, not an exception to it.** Anthropic's own published system prompt for claude.ai literally lists, among its toggleable features, "Search and reference past chats" and "generate memory from chat history." Mechanically, both are the product's own infrastructure retrieving old conversation text and inserting it into a *new* context — the same resend-everything contract, just automated well enough to feel like the model "remembers."

## 2. The Context Window

### 2.1 What a Context Window Actually Bounds

The **context window** is the maximum number of tokens a single forward pass can attend over. Concretely, it's a hard ceiling on how much of that complete input a given model can accept before truncation or an outright error. Providers differ in a detail worth naming precisely: whether input and output tokens draw from one **shared** budget or two **separate** ones.

- **Claude** (every current model, per Anthropic's own model-comparison tables) states a **1M-token context window** and a **128K-token max output** as two separate, additive numbers — your input can use the full 1M, and output is budgeted on top of that, not carved out of it.
- **Gemini 4 Argon**, by contrast, is explicit that its token limit is *unified*: *"Context window (unified input and output token limit): 1,048,576"* — input, the model's own internal thinking tokens, and output all draw from the same single pool. *(Source: [Google AI, Gemini 4 Argon](https://ai.google.dev/gemini-api/docs/models/gemini-4-argon).)*

This is a real product design choice with real consequences, not a cosmetic difference: on a shared-budget model, a long, detailed final answer directly eats into how much input you could have sent in the same request; on a separate-budget model, it doesn't.

### 2.2 Why Size Differs by Model

Four separate engineering constraints — not one — determine how large a context window a provider can offer, and they explain why this number varies both across providers and across a single provider's own model generations.

**Attention compute scales quadratically in sequence length.** The original Transformer paper's own complexity comparison states self-attention's per-layer cost as $O(n^2 \cdot d)$ for a sequence of length $n$ and hidden dimension $d$ — every token attends to every other token, so doubling $n$ roughly quadruples the compute for that layer, holding $d$ fixed. *(Source: Vaswani, A. et al. (2017). [Attention Is All You Need](https://arxiv.org/abs/1706.03762).)* This is the baseline cost any "longer context" feature has to pay for, before any provider-specific optimization.

**KV-cache memory scales linearly in sequence length, but the constant is large.** During autoregressive generation, each new token's attention computation reuses the Key and Value projections computed for every prior token — recomputing them from scratch every step would be wasteful, so they're cached. That cache's size is linear in context length, but the per-token constant depends on the model's own width and depth. Illustrative math, using generic large-model parameters (**not** Claude's actual, undisclosed architecture — Anthropic does not publish layer count, head count, or head dimension for current models): a hypothetical 80-layer model with 64 key/value heads of dimension 128, cached in 2-byte (bf16) precision, costs

$$
\text{bytes/token} = 2 \times L \times H_{kv} \times d_{head} \times \text{bytes} = 2 \times 80 \times 64 \times 128 \times 2 = 2{,}621{,}440 \text{ bytes} \approx 2.5\text{ MB/token}
$$

At a 1M-token context, that's $2.5\text{ MB} \times 1{,}000{,}000 \approx 2.6\text{ TB}$ of KV-cache memory for a *single* request in flight. This is the concrete reason "support a 1M-token window" is a serving-infrastructure investment (cache quantization, offloading to cheaper memory tiers, paged attention, sharding across many accelerators) and not simply a configuration flag — the number above is per request, and a production service handles many concurrent requests.

**Positional encoding has an effective trained range.** A transformer needs some mechanism to tell tokens apart by position, not just by content. Many public architectures (LLaMA, Mistral, and others) use **Rotary Position Embeddings** (RoPE), which encode position as a rotation applied to query and key vectors. *(Source: Su, J. et al. (2021/2023). [RoFormer: Enhanced Transformer with Rotary Position Embedding](https://arxiv.org/abs/2104.09864).)* RoPE generalizes somewhat beyond the lengths a model was actually trained on, but accuracy degrades past that range — which is why extending context typically requires a deliberate technique such as position interpolation, not just "let it run longer." *(Source: Chen, S. et al. (2023). [Extending Context Window of Large Language Models via Positional Interpolation](https://arxiv.org/abs/2306.15595).)* Anthropic has not disclosed Claude's specific positional-encoding scheme; the mechanism above is general public-literature knowledge about *why* "context extension" tends to be announced as a distinct, separately-engineered capability rather than an automatic side effect of training on more data.

**Tokenizer efficiency changes what a fixed token budget is actually worth.** This one is Anthropic's own documented, slightly counterintuitive fact: *"1M tokens is roughly 555k words ... on the current tokenizer (introduced with Claude Opus 4.7); models before it fit about 750k words in 1M tokens."* *(Source: [Anthropic, Models overview](https://platform.claude.com/docs/en/models/overview).)* The newer tokenizer needs *more* tokens per English word than the older one did — a 1M-token window is not automatically a bigger window in terms of actual content, if the tokenizer underneath it changed. Anthropic doesn't state why; a plausible (unconfirmed) explanation is a vocabulary rebalanced toward broader multilingual or code coverage at some cost to English-specific efficiency — flagged here explicitly as speculation, not fact.

### 2.3 The Field Today: A Grounded Comparison

Figures below are current as of this chapter's writing (October 2026), sourced directly from each provider's own documentation rather than aggregator sites:

| Model | Context window | Max output | Budget structure |
|---|---|---|---|
| Claude (current lineup: Fable 5.1, Opus 5.5, Sonnet 5.5, Haiku 5.5; legacy Sonnet 5 / Opus 5) | 1,000,000 tokens | 128,000 tokens | Separate, additive |
| GPT-5.5 | 1,050,000 tokens | 128,000 tokens | Separate, with a pricing penalty above 272K input tokens (2x input / 1.5x output) |
| GPT-5 | 400,000 tokens | 128,000 tokens | Separate |
| Gemini 3 | 1,000,000 tokens | up to 64,000 tokens | Separate |
| Gemini 4 Argon | 1,048,576 tokens | 65,536 (default) / up to 1,048,576 (long decode) | **Unified** — input, thinking, and output share one pool |

*(Sources: [Anthropic, Models overview](https://platform.claude.com/docs/en/models/overview) and [Claude Sonnet 5](https://platform.claude.com/docs/en/models/sonnet-5/overview); [OpenAI, GPT-5.5](https://developers.openai.com/api/docs/models/gpt-5.5) and GPT-5 model pages; [Google AI, Gemini 4 Argon](https://ai.google.dev/gemini-api/docs/models/gemini-4-argon).)* The GPT-5.5 pricing-penalty detail is worth dwelling on: it's direct evidence that "context window" isn't a free, flat-rate resource even strictly *within* the advertised limit — a provider can, and does, charge progressively more as a single request's context grows, independent of whether you hit the hard ceiling at all.

### 2.4 Effective vs. Advertised Context: Lost in the Middle

A model accepting a 1M-token request is not the same claim as a model *reliably using* everything in that request. The relevant empirical result: performance on tasks requiring the model to find and use a specific piece of information degrades substantially when that information sits in the *middle* of a long context, even for models explicitly designed for long contexts — recall is reliably strongest when the needed fact is near the **start** or **end** of the context, and weakest in the middle, producing a U-shaped accuracy curve as a function of position. *(Source: Liu, N. F. et al. (2023/2024). [Lost in the Middle: How Language Models Use Long Contexts](https://arxiv.org/abs/2307.03172). TACL.)*

This has a direct, practical consequence for how you should build a long context, not just how you should evaluate one: if a fact is critical, don't bury it in the middle of a 500K-token dump and hope attention finds it — put it where the model's demonstrated reliability is actually highest, near the beginning (as instructions) or the end (as the most recent, most-attended-to turn).

## 3. Anatomy of a Real Context

### 3.1 The Components, Named Precisely

A real, assembled context for an agentic session like Claude Code is built from these distinct pieces, each with a different source and a different reason for being there:

| Component | What it is | Where it comes from |
|---|---|---|
| System prompt | Identity, behavioral policy, tone, tool-use instructions | Fixed by the provider/harness; a real one is shown below |
| `CLAUDE.md` content | Project- and user-level standing instructions | Files on disk, re-read fresh every session |
| Tool definitions | JSON Schema for every available tool | The harness's own tools plus any connected external tool servers |
| Skills / on-demand instructions | Longer procedural instructions, loaded only when invoked | Injected into context at the moment a skill is called, not upfront |
| Conversation history | Every prior user/assistant turn this session | Accumulated turn by turn |
| Tool results | Output of every tool call made so far | Appended as they happen |
| Dynamic session metadata | cwd, git branch/status, environment facts, memory file paths | Assembled fresh per session from live machine state |

That last row is not a guess — it's named explicitly in Claude Code's own CLI help text for a flag called `--exclude-dynamic-system-prompt-sections`, described as moving "per-machine sections (cwd, env info, memory paths, git status) from the system prompt into the first user message." The existence of a flag to *relocate* these sections is itself confirmation that they are assembled dynamically, per session, rather than being part of some fixed static template.

### 3.2 A Real, Published System Prompt, Annotated

Most of a production system prompt is proprietary. One genuine exception: Anthropic publishes the literal system prompt used for Claude on claude.ai and the Claude mobile apps, as part of its public release notes. Here is the opening section, quoted exactly as published:

```text
<claude_behavior>
<product_information>
Here is some information about Claude and Anthropic's products in case the person asks:

This iteration of Claude is Claude Sonnet 5.

Claude is accessible via this web-based, mobile, or desktop chat interface. If the person asks, Claude can tell them about the following products which also allow access to Claude.

Claude is accessible via an API and Claude Platform. The most recent models are Claude Opus 4.8, Claude Sonnet 5, and Claude Haiku 4.5, with model strings 'claude-opus-4-8', 'claude-sonnet-5', and 'claude-haiku-4-5-20251001'.
[...]
Claude is accessible through Claude Code, an agentic coding tool that lets developers delegate coding tasks to Claude from the command line, desktop app, or mobile app, and through Claude Cowork, an agentic knowledge-work desktop app for non-developers. Both can be accessed remotely through the Claude mobile app.
[...]
Claude can mention settings and features the person might benefit from. Toggleable in-conversation or under "settings": web search, deep research, Code Execution and File Creation, Artifacts, Search and reference past chats, generate memory from chat history. Personal tone, formatting, or feature preferences go in "user preferences"; writing style is customized via the style feature.
</product_information>
```

*(Source: [Anthropic, Claude Sonnet 5 system prompts](https://platform.claude.com/docs/en/release-notes/system-prompts/claude-sonnet-5), June 30, 2026 revision.)* Beyond `product_information`, the full published prompt continues through sections tagged `refusal_handling`, `legal_and_financial_advice`, `tone_and_formatting`, `proactivity`, `user_wellbeing`, `anthropic_reminders`, `evenhandedness`, `responding_to_mistakes_and_criticism`, `knowledge_cutoff`, and `conversational_register` — each governing a distinct behavioral concern, structured with XML-style tags rather than written as one undifferentiated paragraph. This chapter doesn't reproduce those in full (most concern safety-sensitive handling of self-harm, child safety, and weapons content, which adds nothing to a lesson about what context *is*); the full text is linked above for anyone who wants it.

One line is worth pulling out on its own, from the `knowledge_cutoff` section, because it's direct proof that a context is assembled fresh per request, not static:

```text
Claude's reliable knowledge cutoff, past which it can't answer reliably, is the end of Jan 2026. It answers the way a highly informed individual in Jan 2026 would if talking to someone from {{currentDateTime}}, and can say so when relevant.
```

`{{currentDateTime}}` is a literal template placeholder in Anthropic's own published prompt — proof that even a "system prompt" is not one fixed string reused byte-for-byte across every request; at least this field is substituted with the actual current date and time at the moment each request is assembled.

### 3.3 What's Literally in This Conversation's Context Right Now

Rather than speculate about what an agentic harness's context looks like, here is what is directly, verifiably true of *this specific conversation*, observed while writing this chapter:

- A **`gitStatus`** block appeared once, early in the session, stating the current branch, working-tree status, git user, and recent commit log — dynamic session metadata, assembled fresh from the live repository rather than baked into any fixed template.
- A **`claudeMd`** block appeared containing the *concatenation* of two separate files — the user-level `~/.claude/CLAUDE.md` and this project's own `CLAUDE.md` — labeled explicitly as "user's private global instructions for all projects" and "project instructions, checked into the codebase" respectively. This is direct, observed confirmation that CLAUDE.md scopes are concatenated, not overridden by specificity.
- Short, single-purpose blocks for `userEmail` and `currentDate` appeared as their own tagged sections (e.g. `# currentDate\nToday's date is 2026-10-18.`) — small, clearly-scoped facts injected as isolated units rather than folded invisibly into the system prompt.
- When the `/add-chapter` skill was invoked (the very mechanism producing this chapter), a `<command-message>`, `<command-name>`, and `<command-args>` block appeared, immediately followed by the *entire* contents of that skill's instruction file — multiple hundred words of step-by-step procedure that were **not present in context before the skill was invoked**. This is on-demand loading: the procedure for running a skill is not standing context carried in every single turn of every conversation — it's loaded at the moment it becomes relevant.
- A system-reminder listed available tools by **name only**, explicitly marked as "deferred" — their full JSON Schema is not in context until a dedicated tool-search call actually fetches it. Schemas are large enough, and not every available tool is relevant to every turn, that loading all of them upfront would spend a meaningful slice of the finite context window on tools that end up unused.
- An external tool server (the "claude.ai Claude Docs" server, reached over a protocol built specifically for connecting agents to external tool and data providers) injected its own usage-instructions block directly into context — a live example of a connected server contributing real content to what the model sees, not just a callable endpoint.

None of this is unique to this particular session — it's the general shape of how a modern agentic harness assembles context: a mix of always-present pieces (system prompt, CLAUDE.md, core tools) and on-demand pieces (skills, deferred tool schemas, MCP server instructions) loaded only once they become relevant, precisely so the finite context window isn't spent upfront on everything that *might* matter.

### 3.4 Assembling One Full, Literal Context Payload

Here is one complete, literal example of what a Messages API request body — the actual thing transmitted to the model — looks like for a small agentic turn. Two honesty notes before reading it: (1) Claude Code's own exact system prompt is not published the way claude.ai's is, so the `system` string below is illustrative in *content* but structurally accurate in *shape*; (2) I confirmed directly, while researching this chapter, that Claude Code's own debug logging (`claude --debug api --debug-file <path>`) deliberately **redacts** actual prompt content from its logs — the endpoint, model ID, and billing headers are logged, but the literal request body is not, which is why this example is constructed rather than captured live. The `CLAUDE.md` excerpt is real content from this repository; the conversation turn (reading `billing.py`'s `total()` function) is a deliberately familiar one, so the shape is easy to follow.

```json
{
  "model": "claude-sonnet-5",
  "system": "You are Claude Code, Anthropic's official CLI for Claude... [identity, tone, and tool-use policy -- illustrative, not Claude Code's real undisclosed system prompt]\n\ncwd: /Users/laurentlefebvedevivy/projects/self-study-framework\ngit branch: main",
  "tools": [
    {
      "name": "Read",
      "description": "Reads a file from the local filesystem...",
      "input_schema": {
        "type": "object",
        "properties": {"file_path": {"type": "string"}},
        "required": ["file_path"]
      }
    }
  ],
  "messages": [
    {
      "role": "user",
      "content": "# claudeMd\nContents of .../CLAUDE.md (project instructions, checked into the codebase):\n\n# Self-Study Framework\n\nThis repository is a personal study framework. Every session, skill or not, follows two documents:\n- `study_framework.md`: the spec. ...\n- `learner.md`: who the learner is ...\n\nRead both before creating or editing anything under `content/` or `hands_on_coding/`.\n\n[... rest of CLAUDE.md ...]\n\nWhat does total() do in billing.py?"
    },
    {
      "role": "assistant",
      "content": [
        {"type": "tool_use", "id": "toolu_01A1b2C3d4E5f6", "name": "Read", "input": {"file_path": "billing.py"}}
      ]
    },
    {
      "role": "user",
      "content": [
        {"type": "tool_result", "tool_use_id": "toolu_01A1b2C3d4E5f6", "content": "def total(items):\n    return sum(i.price for i in items)\n"}
      ]
    }
  ]
}
```

Everything inside that one JSON object — the identity text, the CLAUDE.md content folded directly into the first user turn, the tool's full schema, and every prior turn including the already-executed tool call and its result — is, together, the entire context for whatever the model generates next. There is nothing else. The next assistant turn, `"total() sums i.price across items."`, is produced by conditioning on exactly this payload and nothing more — which is the concrete, literal answer to the question this chapter opened with.

## 4. Context Management and Lifecycle

### 4.1 Growth: What Gets Appended, and How Fast

Every tool result, file read, and command output becomes tokens appended to the message list, resent in full on every subsequent request — that's the core growth dynamic. This section is about what happens once that growth starts approaching the context window's ceiling.

### 4.2 Compaction, Precisely

Claude Code's **auto-compaction** is staged: drop old tool *outputs* first, summarize the broader conversation only if more headroom is still needed, then re-inject `CLAUDE.md` fresh from disk regardless. The commonly-cited trigger threshold is "roughly 967K tokens" on 1M-context models. While researching this chapter, I captured the actual, real-time value directly, by running Claude Code with verbose API-category debug logging enabled (`claude --debug api --debug-file <path>`) and reading the resulting log:

```text
autocompact: tokens=[REDACTED] level=ok effectiveWindow=947000
```

The specific token *count* at that moment is deliberately redacted by Claude Code's own logging, but the **threshold** itself — `effectiveWindow=947000` — is not. This doesn't contradict the roughly-967K figure; it corroborates its order of magnitude while showing the exact number is **build-dependent**, not a fixed constant to memorize — the debug log's own attribution header reported the specific client build (`cc_version=2.1.212.34c`) that produced this particular number. Treat both figures as "roughly 95% of the 1M window," not as a spec to hard-code against.

The same debug session surfaced two further facts, confirming what gets included at session start and what doesn't:

```text
Dynamic tool loading: 0/19 deferred tools included
Sending 20 skills via attachment (initial)
```

Nineteen built-in tools existed, zero of which needed their full schema loaded upfront for that particular session — direct, measured evidence of deferred tool loading in practice. Twenty skills were sent as a separate "attachment" rather than inlined into the system prompt text itself — confirming that skills are a structurally distinct context component, not prose baked into a static prompt.

### 4.3 Prompt Caching, Briefly

Append-only growth has a useful structural property: a large *prefix* of the context (the system prompt, `CLAUDE.md`, the tool definitions, and every turn except the newest) is often **identical** between one request and the very next one in the same session — only a small suffix actually changed. **Prompt caching** exploits exactly this: you mark a cache breakpoint in your request, and if an identical prefix up to that point was processed recently, the provider skips reprocessing it and charges a small fraction of the normal rate instead.

Claude Sonnet 5's real published rates make this concrete: base input is $2/MTok, but a **cache read** is $0.20/MTok — exactly 10% of the base rate — while writing a new cache entry costs more upfront ($2.50/MTok for a 5-minute TTL, $4/MTok for a 1-hour TTL). *(Source: [Claude Sonnet 5](https://platform.claude.com/docs/en/models/sonnet-5/overview).)* Worked example: a session with a stable 50,000-token prefix (system prompt + CLAUDE.md + tool schemas) reused across 10 turns. Without caching:

$$
10 \times 50{,}000 \times \frac{\$2}{1{,}000{,}000} = \$1.00
$$

With caching (one write, nine reads):

$$
\underbrace{50{,}000 \times \frac{\$2.50}{1{,}000{,}000}}_{\text{write, turn 1}} + \underbrace{9 \times 50{,}000 \times \frac{\$0.20}{1{,}000{,}000}}_{\text{reads, turns 2–10}} = \$0.125 + \$0.090 = \$0.215
$$

— roughly $4.7\times$ cheaper for this one stable prefix, growing more favorable the more turns share it. This is the direct production payoff of most of a growing context staying unchanged turn to turn: caching charges you once for staying still and a fraction of that for every turn you don't move.

### 4.4 Token Accounting: Seeing What You're Actually Spending

Every Messages API response carries a `usage` object, and with caching involved, its fields are precise enough to reconstruct exactly what happened to your context:

```json
{
  "usage": {
    "input_tokens": 2048,
    "cache_read_input_tokens": 1800,
    "cache_creation_input_tokens": 248,
    "output_tokens": 503,
    "cache_creation": {
      "ephemeral_5m_input_tokens": 148,
      "ephemeral_1h_input_tokens": 100
    }
  }
}
```

*(Source: [Anthropic, Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).)* The subtlety worth internalizing: `input_tokens` here does **not** mean "all input tokens" — it means only the tokens *after* the last cache breakpoint. The full picture requires summing three fields: $\text{total input} = \text{cache\_read\_input\_tokens} + \text{cache\_creation\_input\_tokens} + \text{input\_tokens}$ — in this example, $1800 + 248 + 2048 = 4096$ total input tokens, only 2048 of which were freshly processed. Claude Code's own `/context` command is the user-facing summary of this same accounting for a live session.

## 5. Preserving Context Across Sessions

### 5.1 What Actually Gets Persisted to Disk, and Where

Claude Code does not discard a session's context when the terminal closes. Inspecting `~/.claude/projects/` directly shows the real mechanism: each working directory gets its own subdirectory (named from a slugified version of the path), and inside it, each session is one JSON-Lines file named by session UUID — `<session-id>.jsonl`. Each line is one event; a representative line's keys, read directly from a real file:

```text
cwd, entrypoint, gitBranch, isSidechain, message, parentUuid, promptId, sessionId, timestamp, type, userType, uuid, version
```

Two details matter beyond "it's saved somewhere." First, `message` carries the actual turn content — so the persisted file *is*, line by line, the literal growing message list, not a lossy summary of it. Second, `parentUuid` links each line to the one before it, forming a **tree** rather than a flat list — which is exactly the structural feature that makes it possible to resume a session at a specific earlier point and branch, rather than being limited to one single linear history per session file:

```mermaid
flowchart BT
    L0["turn 0 (uuid A)"] --> L1["turn 1 (uuid B, parent A)"]
    L1 --> L2["turn 2 (uuid C, parent B)"]
    L2 --> L3a["turn 3 (uuid D, parent C)<br/>— original continuation"]
    L2 --> L3b["turn 3' (uuid E, parent C)<br/>— --fork-session branch"]
```

A fork is simply a new line whose `parentUuid` points back to an earlier node instead of the most recent one — the original branch (`D`) is left untouched on disk, exactly the safety property `--fork-session` is for. Alongside the transcript, a same-named subdirectory holds `tool-results/` (full tool outputs, stored separately from the compact summaries that may appear inline) and `subagents/` (any sub-agent dispatches, each with its own isolated transcript).

### 5.2 Two Continuity Strategies: Resume vs. Start Fresh

The entire transcript survives on disk. That creates a genuine choice, not just one obvious continuation mechanism:

- **Resume the literal transcript.** Reload the exact saved message list and continue exactly where it left off — full fidelity, nothing lost, but the growth problem applies immediately and in full: a multi-day-old transcript could already be large, and reloading it is itself one big context-growth event, potentially triggering compaction on the very first turn back.
- **Start fresh from a durable note.** Begin an empty session in the same project directory and let it load only what's *designed* to persist cheaply — `CLAUDE.md` (re-read fresh from disk every session) and auto-memory's `MEMORY.md` index — rather than the raw transcript. Cheap and clean, but only as good as whatever you actually wrote down; anything that lived only in the old transcript's reasoning and was never distilled into a note is genuinely gone.

Neither is strictly better — which one wins depends on how much has changed in the gap, made precise below.

### 5.3 Hands-On: The Friday-to-Monday Handoff

Concretely, using Claude Code's actual, documented CLI flags (`claude --help`):

**Before you stop on Friday:**
1. Give the session a memorable name as you go, or when invoking it: `claude --name "chapter-3-context-draft"` — this label shows up in the `/resume` picker, which matters once you have more than one session to choose from on Monday.
2. Ask the agent (or do it yourself) to write down where things stand — a short addition to this project's `CLAUDE.md`, a dedicated memory note, or even just a plain `HANDOFF.md` in the repo: what's done, what's half-done, what the next step was going to be, and any decision you don't want re-litigated. This is the artifact the "start fresh" strategy actually depends on — it doesn't exist unless something explicitly writes it.

**On Monday, pick one:**
- **Same exact thread:** `claude --continue` (`-c`) in the same project directory reloads the single most recent session automatically — zero setup, full fidelity, at the resume cost described below.
- **A specific older thread:** `claude --resume` (`-r`) opens an interactive picker across all saved sessions for this directory — this is where Friday's `--name` pays off, since you're choosing by label rather than by guessing which UUID is which.
- **Continue without risking the original:** `claude --resume --fork-session` reloads a chosen session's history into a **new** session ID rather than mutating the original — useful if you want to experiment Monday without the possibility of corrupting Friday's saved state.
- **Clean start, cheap load:** plain `claude` (no `--continue`/`--resume`) in the same directory starts an empty session that still automatically loads `CLAUDE.md` and the auto-memory index — the same "start fresh" idea, now using whatever you wrote in step 2.

```mermaid
flowchart TD
    Q["Monday: how long was the gap,<br/>and did anything change underneath it?"]
    Q -->|"short gap, nothing else touched the repo"| C["claude --continue<br/>(same thread, full fidelity)"]
    Q -->|"long gap, want a specific older thread"| R["claude --resume<br/>(picker, by --name)"]
    Q -->|"want to continue history but not risk it"| F["claude --resume --fork-session<br/>(new id, original untouched)"]
    Q -->|"long gap, repo likely drifted"| N["plain claude<br/>(fresh session + handoff note)"]
```

One more real, documented flag worth knowing even though it's not Friday-Monday-specific: `--no-session-persistence` disables saving to disk entirely for that run — confirming, by the existence of an explicit opt-out, that persistence really is the default behavior.

### 5.4 Trade-offs: When to Resume vs. When to Start Fresh

The deciding factor is **gap length**:

- **Resuming** risks a particular kind of error accumulation: the agent keeps reasoning on top of state it never re-validated. If the actual repository changed since Friday — your own manual edits over the weekend, a teammate's merged PR, a dependency update — a resumed transcript doesn't know that automatically; it's still reasoning from whatever it last observed. The cost is also immediate and mechanical: the full transcript reloads verbatim, so a stale, large session is expensive to resume before a single new token of useful work happens.
- **Starting fresh** forces exactly the re-validation resuming skips — a new session re-reads files as it needs them, always from the live, current state, so it can't be fooled by state that's since moved on. The cost is that anything not captured in your handoff note is gone — a fresh session has no access to *why* a particular approach was chosen Thursday unless that reasoning made it into the note, not just the code.

A short gap (the same day, or overnight) rarely has enough drift for staleness to matter, and resuming's full fidelity is worth more than the modest reload cost — use `--continue`. A long gap (a weekend, a week, anything where the codebase or your own thinking could plausibly have moved) raises real staleness risk that resuming cannot detect on its own — write the handoff note before you close the laptop, and start fresh.

## Key Takeaways
- Context is literally the complete input a model's forward pass conditions on — nothing persists between calls unless it's explicitly resent, and even product features that feel like persistent memory (claude.ai's own "generate memory from chat history") are this same resend-everything mechanism, automated.
- Structured API fields (system, messages, tools) get serialized into one flat, role-delimited token sequence before the model ever sees them — a mechanism made directly visible, historically, by Anthropic's own legacy Text Completions API's hand-written `\n\nHuman:`/`\n\nAssistant:` format.
- A context window's size is shaped by four distinct engineering constraints — quadratic attention compute, linear-but-large KV-cache memory, positional encoding's effective trained range, and tokenizer efficiency — and whether input/output tokens share one budget or two separate ones is a real, provider-specific design choice with real consequences.
- Context windows are large (1M+ tokens across Claude, GPT-5.5, and Gemini 3/4 as of October 2026) but not uniformly *reliable*: the "lost in the middle" effect means recall degrades for information buried mid-context regardless of the advertised maximum, so critical instructions belong near the start or end.
- A real, assembled context is a mix of always-present components (system prompt, CLAUDE.md, core tool schemas) and on-demand components (skills, deferred tool schemas, MCP server instructions) loaded only when they become relevant — directly observable, not merely theoretical, in this very session's own system-reminder blocks.
- Context management within a session (growth, staged compaction) is complemented by prompt caching, which exploits the fact that most of a growing context is unchanged turn to turn, charging a small fraction of the base rate for a reused prefix instead of reprocessing it from scratch.
- Claude Code persists every session's full transcript to disk as a tree-structured JSONL file (via `parentUuid`), which is what makes `--continue`/`--resume`/`--fork-session` possible — but reloading that transcript is a real cost, and the transcript cannot detect state drift that happened outside the session.
- The choice between resuming a session and starting fresh is a trade-off calibrated to gap length: short gaps favor resuming's full fidelity; longer gaps favor a written handoff note plus a fresh session's automatic re-validation of current repository state.

## References
- Anthropic. *Create a Text Completion*. https://platform.claude.com/docs/en/api/completions/create
- Anthropic. *Claude Sonnet 5 system prompts*. https://platform.claude.com/docs/en/release-notes/system-prompts/claude-sonnet-5
- Anthropic. *Models overview*. https://platform.claude.com/docs/en/models/overview
- Anthropic. *Claude Sonnet 5*. https://platform.claude.com/docs/en/models/sonnet-5/overview
- Anthropic. *Prompt caching*. https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- OpenAI. *GPT-5.5*. https://developers.openai.com/api/docs/models/gpt-5.5
- Google AI. *Gemini 4 Argon*. https://ai.google.dev/gemini-api/docs/models/gemini-4-argon
- Vaswani, A. et al. (2017). *Attention Is All You Need*. [arXiv:1706.03762](https://arxiv.org/abs/1706.03762)
- Su, J. et al. (2021/2023). *RoFormer: Enhanced Transformer with Rotary Position Embedding*. [arXiv:2104.09864](https://arxiv.org/abs/2104.09864)
- Chen, S. et al. (2023). *Extending Context Window of Large Language Models via Positional Interpolation*. [arXiv:2306.15595](https://arxiv.org/abs/2306.15595)
- Liu, N. F. et al. (2023/2024). *Lost in the Middle: How Language Models Use Long Contexts*. TACL. [arXiv:2307.03172](https://arxiv.org/abs/2307.03172)
- Claude Code CLI help text (`claude --help`) and debug logging (`claude --debug api --debug-file <path>`), directly inspected while preparing this chapter.
- `~/.claude/projects/` session transcript files, directly inspected for structure while preparing this chapter.
