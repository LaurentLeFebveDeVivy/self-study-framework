---
course: agentic_engineering
chapter: 3
title: Context
tags: [llm, agents, agentic-engineering, tooling, performance]
prerequisites: [1]
status: reviewed
last_revised: 2026-10-19
---

# Context

## Learning Objectives
- Explain precisely what "context" refers to at inference time, and trace how structured API fields become the single token sequence a model's forward pass conditions on.
- Explain what a token is, how a byte-pair-encoding tokenizer produces one, and why a token budget is not a word or character budget.
- Explain what a context window bounds, and why its size differs across models in terms of attention cost, KV-cache memory, positional encoding, and tokenizer efficiency.
- Identify every component of a real, assembled context, grounded in an officially published system prompt and in artifacts directly observable in a live Claude Code session.
- Trace the full context lifecycle within a session: append-only growth and its quadratic token cost, compaction, prompt caching, and token accounting.
- Predict which actions in a Claude Code session invalidate the prompt cache and which keep it, from the prefix-matching rule alone.
- Describe exactly what Claude Code persists to disk across sessions, and design a reliable cross-session handoff workflow from it.
- Apply the core context-engineering techniques (budgeting, placement, just-in-time loading, isolation, externalized state) and recognize the four common context failure modes.

## Table of Contents
- [1. What Context Actually Is](#1-what-context-actually-is)
  - [1.1 The Literal Answer: Context Is the Complete Input](#11-the-literal-answer-context-is-the-complete-input)
  - [1.2 From Structured Fields to One Token Sequence](#12-from-structured-fields-to-one-token-sequence)
  - [1.3 What Context Is Not: No Hidden State Between Calls](#13-what-context-is-not-no-hidden-state-between-calls)
  - [1.4 Tokens: What the Sequence Is Made Of](#14-tokens-what-the-sequence-is-made-of)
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
  - [4.3 Prompt Caching: Reusing the Unchanged Prefix](#43-prompt-caching-reusing-the-unchanged-prefix)
  - [4.4 Token Accounting: Seeing What You're Actually Spending](#44-token-accounting-seeing-what-youre-actually-spending)
  - [4.5 What Invalidates the Cache in Claude Code, and What Doesn't](#45-what-invalidates-the-cache-in-claude-code-and-what-doesnt)
- [5. Preserving Context Across Sessions](#5-preserving-context-across-sessions)
  - [5.1 What Actually Gets Persisted to Disk, and Where](#51-what-actually-gets-persisted-to-disk-and-where)
  - [5.2 Two Continuity Strategies: Resume vs. Start Fresh](#52-two-continuity-strategies-resume-vs-start-fresh)
  - [5.3 Hands-On: The Friday-to-Monday Handoff](#53-hands-on-the-friday-to-monday-handoff)
  - [5.4 Trade-offs: When to Resume vs. When to Start Fresh](#54-trade-offs-when-to-resume-vs-when-to-start-fresh)
- [6. Context Engineering: Deciding What Goes In](#6-context-engineering-deciding-what-goes-in)
  - [6.1 Context as a Budget with Diminishing Returns](#61-context-as-a-budget-with-diminishing-returns)
  - [6.2 Placement: Stable First, Volatile Last](#62-placement-stable-first-volatile-last)
  - [6.3 Just-in-Time Loading vs. Pre-loading](#63-just-in-time-loading-vs-pre-loading)
  - [6.4 Isolation: Sub-agents and Forks as Context Boundaries](#64-isolation-sub-agents-and-forks-as-context-boundaries)
  - [6.5 Externalizing State: Notes, Memory Files, and Handoffs](#65-externalizing-state-notes-memory-files-and-handoffs)
  - [6.6 Four Failure Modes: Poisoning, Distraction, Confusion, Clash](#66-four-failure-modes-poisoning-distraction-confusion-clash)

## 1. What Context Actually Is
<!-- tags: llm, agents -->

A model has no state other than the token sequence in front of it at the moment it generates. This section makes that precise: yes, context really is the full text given to the LLM, with one important nuance about what "text" means at the point the model actually sees it, and one more about what a "token" is.

### 1.1 The Literal Answer: Context Is the Complete Input

**Context** is the complete set of tokens the model conditions on to produce its next output — nothing more, nothing less. At the engineering level you work at (the Messages API, or any provider's equivalent), this means: the system prompt, every prior turn of the conversation, every tool definition offered, every tool result returned, and anything else explicitly included in the request — concatenated, in full, every single time. There is no separate "memory" the model consults, no server-side session the provider maintains between your calls, no partial context the model remembers from last time unless you resend it. If a fact isn't literally present in the tokens of this request, the model does not know it, full stop.

This is not a simplification for teaching purposes — it is the actual contract of a stateless inference API. An agentic loop's message list grows monotonically, with nothing removed mid-loop, precisely because the entire list — not a reference to it — is what gets resent on every single turn. Claude Code's own documentation states the same contract from the harness's side: *"The model doesn't remember anything between requests, so Claude Code re-sends the full context: the system prompt, your project context, every prior message and tool result, and your new message."* *(Source: [Claude Code, How Claude Code uses prompt caching](https://code.claude.com/docs/en/prompt-caching).)*

### 1.2 From Structured Fields to One Token Sequence

The context you *construct* (a `system` string, a `messages` array with `role`/`content` pairs, a `tools` array of JSON schemas) is not literally what the transformer's attention mechanism operates over. Before the forward pass — the single computation that produces the next output, conditioned on everything before it — all of that structured JSON has to be **serialized into one flat sequence of tokens**, with some mechanism marking where one role's turn ends and the next begins.

Anthropic does not publicly disclose the exact serialization format current Claude models use internally; it is treated as an implementation detail, and reasonably so, since publishing it would mostly give adversarial prompt engineering a head start. But the general mechanism is not speculative. Anthropic's **legacy Text Completions API** (still documented, deprecated, with no new models being made compatible with it) required *you* to perform this serialization by hand, as a plain string. Here is the API reference's own example, request and response:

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

*(Source: [Anthropic, Create a Text Completion](https://platform.claude.com/docs/en/api/completions/create).)* That `prompt` field is public proof of the underlying mechanism: a multi-turn conversation really is, underneath any structured wrapper, one string with role-delimiting markers (`\n\nHuman:` / `\n\nAssistant:`), and the model is trained to continue it correctly from wherever that string leaves off. The modern Messages API does this serialization *for* you — you supply structured `role`/`content` objects, and the provider's infrastructure performs the equivalent flattening before the tokens ever reach the model — but the mechanism it's doing on your behalf is the same one that `prompt` string makes visible by hand. Tool definitions, tool calls, and tool results are serialized the same way: as text in a format the model was trained to recognize, not as some separate channel into the network.

```mermaid
flowchart LR
    A["Request JSON<br/>system / tools / messages"] -->|"serialize with<br/>role markers"| B["One flat string"]
    B -->|"tokenize"| C["Token id sequence<br/>t₁ t₂ … tₙ"]
    C -->|"forward pass"| D["Distribution over<br/>next token"]
    D -->|"sample, append,<br/>repeat"| C
```

### 1.3 What Context Is Not: No Hidden State Between Calls

Three things people reasonably assume exist but don't, given the resend-everything contract above:

- **It is not a database the model can query.** A tool result that was in turn 3's context is still there in turn 4 only because the harness resent it as part of turn 4's request — the model did not "look it up" a second time.
- **It is not server-side memory that persists automatically between separate API calls.** Two independent Messages API requests, even from the same user seconds apart, share nothing unless your own code carried the first request's messages into the second. (Prompt caching, covered later, reuses *computation* for an identical prefix; it does not add anything to a request you didn't send.)
- **Even product features that feel like persistent memory are this mechanism automated, not an exception to it.** Anthropic's published system prompt for claude.ai lists, among its toggleable features, "Search and reference past chats" and "generate memory from chat history." Mechanically, both are the product's own infrastructure retrieving old conversation text and inserting it into a *new* context — the same resend-everything contract, just automated well enough to feel like the model "remembers." Claude Code's `CLAUDE.md` and auto-memory files are the same idea: text on disk that the harness reads and inserts at the start of every session.

### 1.4 Tokens: What the Sequence Is Made Of

Everything in this chapter is counted in tokens, so it is worth being exact about what one is. A **token** is an entry in the model's fixed vocabulary — a short byte string, typically a word, a word fragment, a punctuation mark, or a run of whitespace — and the **tokenizer** is the deterministic function that splits an input string into a sequence of vocabulary ids. The model never sees characters; it sees ids, each mapped to a learned embedding vector. The vocabulary is fixed at training time, and the context window is a bound on the *number of ids*, not on characters or words.

The dominant algorithm is **byte-pair encoding** (BPE): start with single bytes (or characters) as the vocabulary, repeatedly find the most frequent adjacent pair of symbols in a training corpus, merge it into a new symbol, and record the merge. Encoding a new string replays the recorded merges in order. Here is a toy trainer, run for this chapter, on a five-word corpus (the `_` marks the end of a word so merges never cross word boundaries):

```python
from collections import Counter

corpus = "low lower lowest newer newest".split()
words = {tuple(w) + ("_",): 1 for w in corpus}

def pair_counts(words):
    counts = Counter()
    for sym, freq in words.items():
        for a, b in zip(sym, sym[1:]):
            counts[(a, b)] += freq
    return counts

merges = []
for step in range(6):
    (a, b), freq = pair_counts(words).most_common(1)[0]
    merges.append((a, b))
    words = {tuple(" ".join(sym).replace(f"{a} {b}", a + b).split()): f for sym, f in words.items()}
    print(f"step {step + 1}: merge {a!r}+{b!r} (count {freq}) -> vocab now has {a + b!r}")

def encode(word):
    sym = list(word) + ["_"]
    for a, b in merges:                       # apply merges in training order
        i = 0
        while i < len(sym) - 1:
            if sym[i] == a and sym[i + 1] == b:
                sym[i:i + 2] = [a + b]
            else:
                i += 1
    return sym
```

The run prints the merge sequence and then the encoding of three words, one of them never seen in training:

```text
step 1: merge 'w'+'e' (count 4) -> vocab now has 'we'
step 2: merge 'l'+'o' (count 3) -> vocab now has 'lo'
step 3: merge 'lo'+'we' (count 2) -> vocab now has 'lowe'
step 4: merge 'r'+'_' (count 2) -> vocab now has 'r_'
step 5: merge 's'+'t' (count 2) -> vocab now has 'st'
step 6: merge 'st'+'_' (count 2) -> vocab now has 'st_'
encode 'lowest':          ['lowe', 'st_']
encode 'newer':           ['n', 'e', 'we', 'r_']
encode 'slowest' (unseen): ['s', 'lowe', 'st_']
```

Three things this tiny example already shows, all of which hold for production tokenizers with vocabularies of 100K+ entries:

- **Frequent strings become single tokens; rare strings fragment.** `lowest` is 2 tokens, `newer` is 4, because the corpus had more `low`-prefixed words. In a real tokenizer, common English words and common code idioms (`def `, `return`, `    ` as indentation) are single tokens; a rare identifier like `fn_metadata_v2` is several. Code, JSON, and non-English text therefore cost more tokens per character than English prose.
- **Unseen input never fails.** `slowest` was not in the corpus, but BPE falls back to smaller pieces (`s` + `lowe` + `st_`). Production tokenizers start from raw bytes, so *any* byte string is encodable; there is no "unknown token."
- **The tokenizer is part of the model.** The same string tokenizes differently under different vocabularies, which is why "1M tokens" means different amounts of text for different models. Anthropic documents exactly this: *"1M tokens is roughly 555k words or 2.5M Unicode characters on the current tokenizer (introduced with Claude Opus 4.7); models before it fit about 750k words in 1M tokens."* *(Source: [Anthropic, Models overview](https://platform.claude.com/docs/en/models/overview).)* The newer tokenizer needs more tokens per English word, so the same advertised window holds about 26% fewer English words than it did before.

Practically: the rule of thumb "a token is about three quarters of an English word" is a rough estimate that fails badly for code and data. When the number matters (budgeting a prompt, checking whether a document fits), use the provider's token-counting endpoint on the real model rather than estimating from characters.

## 2. The Context Window

### 2.1 What a Context Window Actually Bounds

The **context window** is the maximum number of tokens a single forward pass can attend over. Concretely, it's a hard ceiling on how much of that complete input a given model can accept before truncation or an outright error. Providers differ in a detail worth naming precisely: whether input and output tokens draw from one **shared** budget or two **separate** ones.

- **Claude** (every current model, per Anthropic's model-comparison table) states a **1M-token context window** and a **128K-token max output** as two separate numbers — your input can use the full 1M, and output is budgeted on top of that, not carved out of it. *(Source: [Anthropic, Models overview](https://platform.claude.com/docs/en/models/overview).)* The Models API exposes the two limits programmatically as `max_input_tokens` and `max_tokens`.
- **Gemini 4 Argon**, by contrast, is explicit that its token limit is *unified*: *"Context window (unified input and output token limit): 1,048,576"* — input, the model's own internal thinking tokens, and output all draw from the same single pool. *(Source: [Google AI, Gemini 4 Argon](https://ai.google.dev/gemini-api/docs/models/gemini-4-argon).)*

This is a real product design choice with real consequences, not a cosmetic difference: on a shared-budget model, a long, detailed final answer directly eats into how much input you could have sent in the same request; on a separate-budget model, it doesn't. Note also that the window bounds a *request*, not a *session*: an agent that has accumulated 950K tokens of transcript is 50K tokens from an error on its next request, regardless of how little the next turn adds — which is the problem compaction exists to solve.

### 2.2 Why Size Differs by Model

Four separate engineering constraints — not one — determine how large a context window a provider can offer, and they explain why this number varies both across providers and across a single provider's own model generations.

**Attention compute scales quadratically in sequence length.** The original Transformer paper's complexity comparison states self-attention's per-layer cost as $O(n^2 \cdot d)$ for a sequence of length $n$ and hidden dimension $d$ — every token attends to every other token, so doubling $n$ roughly quadruples the compute for that layer, holding $d$ fixed. *(Source: Vaswani, A. et al. (2017). [Attention Is All You Need](https://arxiv.org/abs/1706.03762).)* Two refinements matter for agents specifically. First, this quadratic cost is paid during **prefill** — processing the input prompt — while each subsequent generated token costs only $O(n \cdot d)$ attention, because the new token attends to $n$ cached keys and values rather than recomputing all pairs. A request with a 500K-token input and a 500-token output is dominated by prefill, which is why long-context requests feel slow before the first token appears and fast afterwards. Second, memory-efficient attention kernels (FlashAttention and its successors) avoid ever materializing the $n \times n$ attention matrix, bringing attention *memory* down to linear in $n$; the *compute* stays quadratic. *(Source: Dao, T. et al. (2022). [FlashAttention](https://arxiv.org/abs/2205.14135).)*

**KV-cache memory scales linearly in sequence length, but the constant is large.** During autoregressive generation, each new token's attention computation reuses the Key and Value projections computed for every prior token — recomputing them every step would be wasteful, so they're cached. That cache's size is linear in context length, but the per-token constant depends on the model's own width and depth. Per layer, you store one key and one value vector per KV head:

$$
\text{bytes/token} = \underbrace{2}_{K,\,V} \times L \times H_{kv} \times d_{head} \times \text{bytes per value}
$$

Anthropic does not publish layer count, head count, or head dimension for Claude models, so here is the arithmetic for a public architecture with similar scale, Llama 3 70B: 80 layers, head dimension 128, 64 query heads but only **8 KV heads**, stored in 2-byte bf16. *(Source: Grattafiori, A. et al. (2024). [The Llama 3 Herd of Models](https://arxiv.org/abs/2407.21783).)*

| Configuration | Bytes per token | KV cache at 1M tokens |
|---|---|---|
| Llama 3 70B as shipped (grouped-query attention, 8 KV heads) | $2 \times 80 \times 8 \times 128 \times 2 = 327{,}680$ ≈ 320 KiB | ≈ 328 GB |
| Same model with one KV head per query head (64 KV heads) | $2 \times 80 \times 64 \times 128 \times 2 = 2{,}621{,}440$ ≈ 2.5 MiB | ≈ 2.6 TB |

The 8× gap between the rows is **grouped-query attention** (GQA): several query heads share one key/value head, cutting KV-cache memory by the sharing factor at a small quality cost. *(Source: Ainslie, J. et al. (2023). [GQA: Training Generalized Multi-Query Transformer Models from Multi-Head Checkpoints](https://arxiv.org/abs/2305.13245).)* It is the single most important reason million-token windows became servable at all. Even so, 328 GB *per in-flight request* is far more than one accelerator holds, which is why "support a 1M-token window" is a serving-infrastructure investment — KV-cache quantization, paged attention (allocating cache in fixed-size blocks so fragmentation doesn't waste memory), offloading to host memory, sharding across accelerators — and not a configuration flag. A production service handles many concurrent requests, and the KV cache is what competes for the memory the model weights don't already occupy.

**Positional encoding has an effective trained range.** A transformer needs some mechanism to tell tokens apart by position, not just by content. Many public architectures (LLaMA, Mistral, and others) use **Rotary Position Embeddings** (RoPE), which encode position as a rotation applied to query and key vectors so that the attention score between two tokens depends on their relative distance. *(Source: Su, J. et al. (2021/2023). [RoFormer](https://arxiv.org/abs/2104.09864).)* RoPE generalizes somewhat beyond the lengths a model was actually trained on, but accuracy degrades past that range — which is why extending context typically requires a deliberate technique such as position interpolation (rescaling positions so a longer sequence maps into the trained range) plus fine-tuning on long sequences, not just "let it run longer." *(Source: Chen, S. et al. (2023). [Extending Context Window of Large Language Models via Positional Interpolation](https://arxiv.org/abs/2306.15595).)* Anthropic has not disclosed Claude's positional-encoding scheme; the mechanism above is public-literature knowledge about *why* context extension tends to be announced as a separately-engineered capability rather than an automatic side effect of training on more data.

**Tokenizer efficiency changes what a fixed token budget is actually worth.** The 555k-vs-750k-words fact from the previous section is this constraint: a 1M-token window is not automatically a bigger window in terms of actual content if the tokenizer underneath it changed. Anthropic doesn't state why the newer tokenizer is less English-efficient; a plausible but unconfirmed explanation is a vocabulary rebalanced toward broader multilingual or code coverage — flagged explicitly as speculation.

### 2.3 The Field Today: A Grounded Comparison

Figures below are current as of this chapter's revision (October 2026). The Claude row was re-verified against Anthropic's model-comparison table during revision; the other rows were taken from each vendor's own documentation when the chapter was first written and have not been re-verified since — treat them as a snapshot, not a spec.

| Model | Context window | Max output | Budget structure |
|---|---|---|---|
| Claude (current lineup: Fable 5.1, Opus 5.5, Sonnet 5.5, Haiku 5.5) | 1,000,000 tokens | 128,000 tokens | Separate |
| GPT-5.5 | 1,050,000 tokens | 128,000 tokens | Separate, with a pricing penalty above 272K input tokens (2× input / 1.5× output) |
| GPT-5 | 400,000 tokens | 128,000 tokens | Separate |
| Gemini 3 | 1,000,000 tokens | up to 64,000 tokens | Separate |
| Gemini 4 Argon | 1,048,576 tokens | 65,536 (default) / up to 1,048,576 (long decode) | **Unified** — input, thinking, and output share one pool |

*(Sources: [Anthropic, Models overview](https://platform.claude.com/docs/en/models/overview); [OpenAI, GPT-5.5](https://developers.openai.com/api/docs/models/gpt-5.5) and GPT-5 model pages; [Google AI, Gemini 4 Argon](https://ai.google.dev/gemini-api/docs/models/gemini-4-argon).)* The GPT-5.5 pricing-penalty detail is worth dwelling on: it's direct evidence that "context window" isn't a free, flat-rate resource even strictly *within* the advertised limit — a provider can, and does, charge progressively more as a single request's context grows, independent of whether you hit the hard ceiling. Anthropic's current pricing is flat across the whole 1M window for every current model except Haiku 5.5, which costs more on prompts longer than 100K tokens. *(Source: [Claude Code, Model configuration](https://code.claude.com/docs/en/model-config).)*

### 2.4 Effective vs. Advertised Context: Lost in the Middle

A model accepting a 1M-token request is not the same claim as a model *reliably using* everything in that request. The foundational empirical result: performance on tasks requiring the model to find and use a specific piece of information degrades substantially when that information sits in the *middle* of a long context, even for models explicitly designed for long contexts — recall is strongest when the needed fact is near the **start** or **end** of the context, and weakest in the middle, producing a U-shaped accuracy curve as a function of position. *(Source: Liu, N. F. et al. (2023/2024). [Lost in the Middle: How Language Models Use Long Contexts](https://arxiv.org/abs/2307.03172). TACL.)*

```text
accuracy on "find the relevant document and answer"
  ^
  |  *                                         *
  |    *                                     *
  |      *                                 *
  |         *   *   *   *   *   *   *   *
  +--------------------------------------------> position of the relevant document
    start                middle               end
```

Two refinements since that paper. First, newer models flatten the curve considerably — simple "needle in a haystack" retrieval is close to solved for current frontier models — but the degradation reappears as tasks get harder: when the model must *combine* several facts scattered across a long context, or when distractors resemble the target. Second, there is a more general effect practitioners call **context rot**: as the number of tokens grows, the model's ability to use any particular one of them declines, even without an adversarial placement. Anthropic's engineering guidance frames this as an **attention budget**: every token added depletes a finite capacity for attending accurately to the others, so context "must be treated as a finite resource with diminishing marginal returns." *(Source: [Anthropic, Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents).)*

This has a direct, practical consequence for how you should *build* a long context, not just how you should evaluate one: if a fact is critical, don't bury it in the middle of a 500K-token dump and hope attention finds it — put it where the model's demonstrated reliability is highest, near the beginning (as standing instructions) or the end (as the most recent turn). And if a block of tokens is no longer useful, its continued presence is not free: it costs money on every request *and* dilutes attention on everything else.

## 3. Anatomy of a Real Context

### 3.1 The Components, Named Precisely

A real, assembled context for an agentic session like Claude Code is built from these distinct pieces, each with a different source, a different reason for being there, and a different rate of change:

| Component | What it is | Where it comes from | Changes when |
|---|---|---|---|
| System prompt | Identity, behavioral policy, tone, tool-use instructions, plus the schemas of the tools loaded upfront | Fixed by the harness build; a real one is shown below | The harness is upgraded, or the set of loaded tool definitions changes |
| Project context | `CLAUDE.md` hierarchy, auto-memory index (`MEMORY.md`), unscoped `.claude/rules/` files | Files on disk, read at session start | Session start, `/clear`, `/compact` |
| Dynamic session metadata | cwd, platform, shell, git branch and status, recent commits, the date | Assembled from live machine state at session start | Session start |
| Rosters of on-demand items | One-line descriptions of skills, sub-agent types, and deferred tools (names only) | Harness configuration | Session start |
| Conversation history | Every prior user and assistant turn this session | Accumulated turn by turn | Every turn |
| Tool results | Output of every tool call made so far | Appended as they happen | Every tool call |
| On-demand instructions | Full skill bodies, deferred tool schemas, path-scoped rules, nested `CLAUDE.md` files | Injected into the *conversation* at the moment they become relevant | When invoked or triggered |

Claude Code's documentation names the first three rows as the layers it deliberately orders by rate of change, *"so content that rarely changes between turns comes first"*: the **system prompt** layer (core instructions, tool definitions), the **project context** layer (CLAUDE.md, auto memory, unscoped rules), and the **conversation** layer (messages, responses, tool results). *(Source: [Claude Code, How Claude Code uses prompt caching](https://code.claude.com/docs/en/prompt-caching).)* The reason for that ordering is prompt caching, covered in section 4; for now the point is that a context is not a bag of text but a *layered* structure with stable material at the front and volatile material at the back.

The dynamic-metadata row is confirmed by Claude Code's own CLI help text for a flag called `--exclude-dynamic-system-prompt-sections`, described as moving "per-machine sections (cwd, env info, memory paths, git status) from the system prompt into the first user message." The existence of a flag to *relocate* these sections is itself confirmation that they are assembled dynamically, per session, rather than being part of a fixed static template — and the reason anyone would want to relocate them is, again, caching: a system prompt that embeds a machine-specific path cannot share a cache entry across machines.

For a sense of proportion, Claude Code's documentation walks through a representative session with these startup sizes: system prompt about 4,200 tokens, auto memory 680, environment info 280, MCP tool names (deferred, schemas not loaded) 120, skill descriptions 450, user-level `CLAUDE.md` 320, project `CLAUDE.md` 1,800 — roughly 8K tokens before you type anything, after which a single file read (2,400 tokens for one source file in their example) is the biggest single item. *(Source: [Claude Code, Explore the context window](https://code.claude.com/docs/en/context-window). The numbers are the documentation's illustrative figures, not measurements of a specific session.)*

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

*(Source: [Anthropic, Claude Sonnet 5 system prompts](https://platform.claude.com/docs/en/release-notes/system-prompts/claude-sonnet-5), June 30, 2026 revision.)* Beyond `product_information`, the full published prompt continues through sections tagged `refusal_handling`, `legal_and_financial_advice`, `tone_and_formatting`, `proactivity`, `user_wellbeing`, `anthropic_reminders`, `evenhandedness`, `responding_to_mistakes_and_criticism`, `knowledge_cutoff`, and `conversational_register` — each governing a distinct behavioral concern, structured with XML-style tags rather than written as one undifferentiated paragraph. That structure is itself a context-engineering decision: the model can locate "the section about formatting" by its tag, and the authors can revise one concern without touching the others. This chapter doesn't reproduce those sections in full; the full text is linked above.

One line is worth pulling out on its own, from the `knowledge_cutoff` section, because it's direct proof that a context is assembled fresh per request, not static:

```text
Claude's reliable knowledge cutoff, past which it can't answer reliably, is the end of Jan 2026. It answers the way a highly informed individual in Jan 2026 would if talking to someone from {{currentDateTime}}, and can say so when relevant.
```

`{{currentDateTime}}` is a literal template placeholder in Anthropic's own published prompt — even a "system prompt" is not one fixed string reused byte-for-byte across every request; at least this field is substituted with the actual current date and time at the moment each request is assembled.

### 3.3 What's Literally in This Conversation's Context Right Now

Rather than speculate about what an agentic harness's context looks like, here is what was directly observable in the Claude Code session that produced this revision of the chapter — both from the model's side (what appeared in context) and from the disk side (the session transcript file Claude Code writes, inspected while the session was running).

From the model's side, the first user turn did not arrive alone. It was preceded and followed by a series of tagged blocks:

- A **`claudeMd`** block containing this project's `CLAUDE.md`, labeled "project instructions, checked into the codebase". The documentation confirms the general rule: every `CLAUDE.md` and `CLAUDE.local.md` from the working directory up to the filesystem root is *concatenated* into context, root first, so the file closest to where you launched is read last; subdirectory files are loaded only once a file in that subdirectory is read or edited. *(Source: [Claude Code, How Claude remembers your project](https://code.claude.com/docs/en/memory).)*
- Short, single-purpose blocks for **`userEmail`** and **`gitStatus`** (branch, working-tree status, git user, recent commits), plus the date — small, clearly-scoped facts injected as isolated units rather than folded invisibly into the system prompt.
- A block listing **deferred tools by name only** (`CronCreate`, `WebFetch`, `WebSearch`, …), explicitly stating that their schemas are not loaded and must be fetched with a dedicated tool-search call before use. Later in the session, when `WebFetch` was needed, that call returned the full JSON schema, which only then entered the context. Schemas are large enough, and not every available tool is relevant to every turn, that loading all of them upfront would spend a meaningful slice of the window on tools that end up unused.
- A roster of **sub-agent types** and a roster of **skills**, each as a name plus a one-line description — enough for the model to decide *whether* to invoke one, with the full instructions loaded only on invocation.
- A notice that a configured **MCP server** ("claude.ai Claude Docs") had **failed to connect**, with the error text and an instruction to treat it as a connection failure rather than a missing capability — a live example of the harness injecting operational state, not just instructions, into context.
- The three files the user referenced with `@` in their prompt (`03_context.md`, `04_mcp.md`, `learner.md`), each attached in full as a tagged block immediately after the prompt.

From the disk side, Claude Code's transcript for this session (one JSON object per line) recorded every one of those blocks as a separate event of type `attachment`, each with its own subtype — in order: `file` (×3), `environment`, `model`, `deferred_tools_delta`, `agent_listing_delta`, `skill_listing`, `instructions` (the `CLAUDE.md` content), `session_context` (the email and git status), `date`, and `prompt_snapshot` (the system prompt as sent). The transcript therefore makes the layered structure of section 3.1 literally visible: these attachments are the material the harness assembles around the user's prompt before the first API request, and they are stored as distinct records rather than as prose glued into the prompt text.

None of this is unique to this particular session — it's the general shape of how a modern agentic harness assembles context: a mix of always-present pieces (system prompt, project context, core tool schemas) and on-demand pieces (skills, deferred tool schemas, MCP server instructions, file attachments) loaded only once they become relevant, precisely so the finite context window isn't spent upfront on everything that *might* matter.

### 3.4 Assembling One Full, Literal Context Payload

Here is one complete, literal example of what a Messages API request body — the actual thing transmitted to the model — looks like for a small agentic turn. Two honesty notes before reading it: (1) Claude Code's own exact system prompt is not published the way claude.ai's is, so the `system` text below is illustrative in *content* but accurate in *shape*; (2) Claude Code's debug logging (`claude --debug api --debug-file <path>`) deliberately redacts prompt content from its logs, which is why this example is constructed rather than captured live. The `CLAUDE.md` excerpt is real content from this repository, and the `cache_control` markers show where a harness like Claude Code places cache breakpoints (the documentation states it marks the system-context block it appends mid-conversation for caching; the exact placement of the others is illustrative).

```json
{
  "model": "claude-sonnet-5-5",
  "max_tokens": 16000,
  "system": [
    {
      "type": "text",
      "text": "You are Claude Code, Anthropic's official CLI for Claude... [identity, tone, and tool-use policy -- illustrative]",
      "cache_control": {"type": "ephemeral"}
    }
  ],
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
      "content": [
        {
          "type": "text",
          "text": "<system-reminder>\n# claudeMd\nContents of .../CLAUDE.md (project instructions, checked into the codebase):\n\n# Self-Study Framework\n\nThis repository is a personal study framework. Every session, skill or not, follows two documents:\n- `study_framework.md`: the spec. ...\n- `learner.md`: who the learner is ...\n\n[... rest of CLAUDE.md ...]\n\n# gitStatus\nCurrent branch: main\n...\n</system-reminder>"
        },
        {
          "type": "text",
          "text": "What does total() do in billing.py?",
          "cache_control": {"type": "ephemeral"}
        }
      ]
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

Everything inside that one JSON object — the identity text, the tool's full schema, the `CLAUDE.md` and git status folded into the first user turn as a tagged reminder block, and every prior turn including the already-executed tool call and its result — is, together, the entire context for whatever the model generates next. There is nothing else. The next assistant turn, `"total() sums i.price across items."`, is produced by conditioning on exactly this payload and nothing more. Note where the project context sits: in the first *user* message, not in `system`. That placement is deliberate, and section 4.5 explains why it matters.

## 4. Context Management and Lifecycle

### 4.1 Growth: What Gets Appended, and How Fast

Every tool result, file read, and command output becomes tokens appended to the message list and resent in full on every subsequent request. That is the core growth dynamic, and it has a precise cost structure worth deriving once.

Let $B$ be the stable prefix (system prompt, tool schemas, project context) and $k$ the average number of tokens each turn appends (the model's own output plus the tool result it triggers). The input to turn $t$ is $B + (t-1)k$, so the total input tokens processed over $N$ turns are

$$
\sum_{t=1}^{N} \big(B + (t-1)k\big) = N B + k\,\frac{N(N-1)}{2}.
$$

The second term is quadratic in $N$: resending a linearly growing transcript costs quadratically in the number of turns. Chapter 1's worked example ($B$ folded into $k = 2{,}000$, $N = 8$, 300 output tokens per turn) came to about 74,400 tokens; with realistic agent numbers — $B = 20{,}000$, $k = 3{,}000$, $N = 30$ — the sum is $30 \times 20{,}000 + 3{,}000 \times 435 = 1{,}905{,}000$ input tokens for a session whose final context is only 107,000 tokens. The last turn alone resends everything the first 29 produced.

That is the model. Here is the real thing: the per-request token usage Claude Code recorded in its transcript file for the first six API requests of the session that revised this chapter, taken from the `usage` object the API returns with every response:

| Request | Read from cache | Written to cache | Uncached | Total input | Output (of which thinking) |
|---|---|---|---|---|---|
| 1 | 24,075 | 58,607 | 2 | 82,684 | 5,068 (4,808) |
| 2 | 82,682 | 12,416 | 32 | 95,130 | 1,709 (420) |
| 3 | 95,098 | 10,996 | 32 | 106,126 | 2,232 (839) |
| 4 | 106,094 | 4,402 | 32 | 110,528 | 3,074 (393) |
| 5 | 110,496 | 43,212 | 32 | 153,740 | 4,940 (2,960) |
| 6 | 153,708 | 34,920 | 32 | 188,660 | 3,310 (1,956) |

Read down the "Total input" column: that is the context growing — 82K at the first request (three attached files and the system prompt account for most of it), 189K by the sixth, with the two big jumps (requests 5 and 6) corresponding to turns that read large files and fetched documentation pages. Read across any row: almost all of each request was *read from cache* (the previous request's total, minus a few tokens), a small slice was *written* (what the last turn appended), and the uncached remainder is tiny. Request 1 read 24,075 tokens from cache before this session had sent anything — the system prompt and tool definitions were still cached from an earlier session in the same directory. This table is section 4.3's mechanism in numbers, before the mechanism has been explained; keep it in mind.

Three details about *what* grows, each with a practical consequence:

- **Tool results dominate, and the harness bounds them.** A file read or a command's stdout is usually larger than anything the model writes. Claude Code caps individual results: an MCP tool result over 25,000 tokens by default (`MAX_MCP_OUTPUT_TOKENS`) is cut, and a successful text result over 50,000 characters is written to a file under the session's `tool-results/` directory and replaced in the conversation by a path and a short preview. *(Source: [Claude Code, Connect to tools with MCP](https://code.claude.com/docs/en/mcp).)* The same mechanism fired twice while preparing this chapter for the built-in Bash tool: a 35 KB command output came back as "Output too large … Full output saved to …" plus the first 2 KB, and the model had to read the file selectively. The consequence is that a tool that returns too much does not fill the context — it loses the data until the model fetches it piecemeal.
- **The model's own reasoning does not accumulate the way its answers do.** With extended thinking enabled, the thinking blocks of earlier assistant turns are stripped from the context the API processes on later turns and are not billed as input again; only the most recent turn's reasoning is kept while a tool-use sequence is in progress. *(Source: [Anthropic, Extended thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking).)* In the table above, the thinking tokens are counted under output, not carried forward as input.
- **Edits don't rewrite history.** If a file the model read earlier changes on disk, the earlier read stays in the transcript unchanged (rewriting it would break the cache prefix). Claude Code instead appends a `<system-reminder>` noting that the file changed, and the model re-reads it if needed. *(Source: [Claude Code, How Claude Code uses prompt caching](https://code.claude.com/docs/en/prompt-caching).)* The stale read and the fresh read then *both* sit in context, which is one of the failure modes section 6.6 names.

### 4.2 Compaction, Precisely

Growth is unbounded; the window is not. **Compaction** is the operation that reconciles them: the harness replaces the conversation history with a model-written summary of it, so that the next request is short again. In Claude Code it runs automatically when the context approaches the limit (**auto-compaction**), on demand with `/compact`, and, on the one-hour cache lifetime, shortly before an idle conversation's cache would expire (idle compaction, controllable with the `idleCompaction` setting). *(Sources: [Claude Code, How Claude Code uses prompt caching](https://code.claude.com/docs/en/prompt-caching); [Claude Code, Explore the context window](https://code.claude.com/docs/en/context-window).)*

The mechanism, as documented, is not magic and not free. To produce the summary, *"Claude Code sends a separate request with the same system prompt, tools, and history as your conversation, plus a summarization instruction appended as a final user message."* The model answers that request with the summary; the harness then discards the message history and starts the next request with the summary in its place. Two consequences follow directly. First, compaction is a model call over the entire context, so its *cost* is the full context size — reduced to a fraction while the prompt cache is warm, since the summarization request reads the same prefix the conversation had been reading, but paid in full if the cache has expired, which is why compacting a session resumed after a long break is the most expensive case. Second, the summary is **lossy by construction**: it is whatever the model chose to keep under the summarization instruction, and anything it dropped is gone from the model's view (though not from the transcript on disk).

```mermaid
sequenceDiagram
    participant H as Harness (Claude Code)
    participant M as Model
    Note over H: context near the auto-compact window
    H->>M: same system prompt + tools + full history<br/>+ "summarize this conversation" as final user message
    M-->>H: structured summary (one assistant turn)
    Note over H: discard message history;<br/>re-read CLAUDE.md, memory, git status from disk
    H->>M: next request: system prompt + fresh project context<br/>+ summary + re-read recent files + new user turn
```

What survives compaction is defined by *how each piece was loaded*, which is the key to predicting it:

| Content | After compaction |
|---|---|
| System prompt and output style | Still apply (they were never part of the history) |
| Project-root `CLAUDE.md`, unscoped rules, auto memory | **Re-injected from disk** |
| Git status snapshot | Read fresh from the repository |
| Files the model read or edited | Up to five re-read, most recently modified first; a file over 5,000 tokens comes back as a path reference only |
| Invoked skill bodies | Re-injected, capped at 5,000 tokens per skill and 25,000 total, oldest dropped first |
| Path-scoped rules, nested `CLAUDE.md` files | Summarized away with the history; reloaded on demand when their trigger file is touched again |
| Context that hooks added earlier | Summarized with the rest |
| Background commands and sub-agents | Keep running; the model is reminded which are still active |

*(Source: [Claude Code, Explore the context window](https://code.claude.com/docs/en/context-window).)* The design principle behind this table: anything that lives on disk is re-read, verbatim, rather than reconstructed from the summary. That is why `CLAUDE.md` is a reliable place for standing instructions and the conversation is not — an instruction given in chat is subject to lossy compression at every compaction; an instruction in `CLAUDE.md` is re-read from the file every time.

The trigger. For models with a native 1M-token window, Claude Code compacts *"before the window fills, at about 967K tokens by default"*; the threshold can be lowered per model with `/autocompact 500k`, globally with the `autoCompactWindow` setting, or per launch with `--autocompact`. *(Source: [Claude Code, Model configuration](https://code.claude.com/docs/en/model-config).)* A debug log captured while the first version of this chapter was written showed `autocompact: … effectiveWindow=947000` on one build, so treat the exact number as build-dependent and "roughly 95% of the window" as the stable fact. Compacting is a distinct mechanism from **tool-result clearing**, in which Claude Code drops old tool results from what it sends without summarizing the conversation; the session statistics in `/usage` count both as an "expected rebuild" of the cache, which is how the documentation reveals that both exist. *(Source: [Claude Code, Manage costs effectively](https://code.claude.com/docs/en/costs).)*

Steering it. The summary is produced by a model under an instruction, so the instruction can be shaped: `/compact focus on the auth bug fix` keeps what you name, and a `# Compact instructions` section in `CLAUDE.md` applies standing guidance to every compaction. `/rewind` with "Summarize from here" compacts only part of the history. And compaction is not the only way to shrink context: `/clear` starts a fresh conversation at zero cost (nothing to summarize), and `/rewind` truncates the history back to an earlier turn — which, unlike compaction, lands on a prefix that is *already cached*.

Production framing: compaction is a lossy checkpoint of working memory, scheduled by a threshold. Like any checkpointing policy it has a cost (one full-context call), a quality risk (what the summary drops), and a tuning knob (when to trigger it). The documentation's advice is to trigger it yourself at natural task boundaries, when the discarded detail is detail you no longer need, rather than letting the threshold fire in the middle of a task.

### 4.3 Prompt Caching: Reusing the Unchanged Prefix

Append-only growth has a useful structural property: a large *prefix* of the context (system prompt, project context, tool definitions, and every turn except the newest) is **byte-identical** between one request and the next in the same session — only a suffix changed. **Prompt caching** exploits exactly this: if an identical prefix was processed recently, the provider skips reprocessing it and charges a fraction of the normal rate instead.

**Mechanism.** Anthropic does not document the server-side implementation, but the semantics it documents are exactly those of KV-cache reuse, which is how open inference engines (vLLM's prefix caching, for instance) implement the same feature: the key and value tensors computed for the prefix during one request's prefill are kept in memory, and a later request whose token sequence begins with the same tokens skips prefill for that span and starts computing from the first differing token. This single idea explains every rule below:

- The match is on the **exact token prefix**. Attention at position $i$ depends on every token before $i$, so cached K/V for position $i$ are valid only if positions $1..i-1$ are identical. One changed byte at position $j$ invalidates everything from $j$ onward — there is no per-segment reuse. The documentation says this directly: *"The match is exact, so a change anywhere in the prefix recomputes everything after it. There is no per-file or per-segment caching."*
- The prefix is built in a **fixed order**, `tools`, then `system`, then `messages`, and *"changes at each level invalidate that level and all subsequent levels."* Changing a tool definition invalidates everything; changing only the newest message invalidates nothing before it.
- **Cache breakpoints** (`cache_control` on a block) mark where you want an entry written; you may set up to four. Cache *reads* look backward from each breakpoint over at most 20 content blocks for an entry a prior request wrote, so you don't need a breakpoint at every position where the prefix could match.
- A prefix shorter than a model-specific minimum is not cached at all (512 tokens on the current 5.x models; 1,024 or more on older ones) — the bookkeeping isn't worth it below that.
- Entries live for a **TTL** of 5 minutes by default or 1 hour on request, measured from the start of the request that wrote or read them, and every read refreshes the timer at no cost. An idle gap longer than the TTL means the next request pays full price to rebuild.

*(Source: [Anthropic, Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).)*

```text
request t:    [ tools ][ system ][ msg 1 ][ msg 2 ] ... [ msg t-1 ][ msg t ]
              \_______________ identical to request t-1 _______________/ \ new /
                              read from cache (K/V reused)               prefill
request t+1:  [ tools ][ system ][ msg 1 ][ msg 2 ] ... [ msg t-1 ][ msg t ][ msg t+1 ]
              \____________________ identical to request t ____________________/ \ new  /
```

**Pricing.** Against the base input price, a 5-minute cache write costs 1.25×, a 1-hour write costs 2×, and a cache read costs 0.1× on most models — and less on the newest ones: 0.05× on Opus 5.5 and Sonnet 5.5, 0.025× on Fable 5.1. *(Sources: [Anthropic, Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching); [Anthropic, Models overview](https://platform.claude.com/docs/en/models/overview).)* The write premium is the price of storing the K/V tensors; the read discount is the compute the provider didn't have to do.

**Worked example.** Take the 30-turn session from section 4.1 ($B = 20{,}000$, $k = 3{,}000$) on Sonnet 5.5 at $2 per million input tokens. Uncached, the 1,905,000 input tokens cost

$$
1{,}905{,}000 \times \frac{\$2}{10^6} = \$3.81.
$$

With caching and a breakpoint on the last message of every request, turn 1 writes the 20,000-token prefix, and each later turn writes the 3,000 tokens the previous turn appended and reads everything before them:

$$
\underbrace{20{,}000 \times \frac{\$2.50}{10^6}}_{\text{write, turn 1}}
+ \underbrace{29 \times 3{,}000 \times \frac{\$2.50}{10^6}}_{\text{writes, turns 2–30}}
+ \underbrace{1{,}798{,}000 \times \frac{\$0.10}{10^6}}_{\text{reads, turns 2–30}}
= \$0.050 + \$0.218 + \$0.180 = \$0.45
$$

(the read total is $\sum_{t=2}^{30}(20{,}000 + 3{,}000(t-2)) = 1{,}798{,}000$). Roughly 8.5× cheaper, and the ratio improves with every additional turn because the quadratic term — the repeated resending — is exactly the part that lands on the discounted rate. Latency improves for the same reason: prefill over the cached prefix is skipped, so time-to-first-token on turn 30 is governed by the 3,000 new tokens, not by 107,000.

**What Claude Code does with this.** It orders every request by rate of change (section 3.1's three layers), places the project context in the first user message rather than the system prompt so that a `CLAUDE.md` change doesn't invalidate the tool-definition layer, injects skills and plan-mode instructions as *conversation messages* so the prefix stays intact, and requests the 1-hour TTL for the main conversation on a subscription (5 minutes on an API key, configurable with `promptCacheTtl`). The `usage` rows in section 4.1 show the result: `ephemeral_1h_input_tokens` on every write, and read-to-write ratios of 10:1 and better. Where the cache lives follows from where the request is served — Anthropic's infrastructure, a cloud provider's, or wherever a gateway forwards to — and whether it survives a gateway depends on the gateway forwarding the `cache_control` markers unchanged. *(Source: [Claude Code, How Claude Code uses prompt caching](https://code.claude.com/docs/en/prompt-caching).)*

### 4.4 Token Accounting: Seeing What You're Actually Spending

Every Messages API response carries a `usage` object, and with caching involved, its fields are precise enough to reconstruct exactly what happened to your context. Here is the real `usage` object from request 5 in section 4.1's table:

```json
{
  "input_tokens": 32,
  "cache_creation_input_tokens": 43212,
  "cache_read_input_tokens": 110496,
  "output_tokens": 4940,
  "output_tokens_details": {"thinking_tokens": 2960},
  "cache_creation": {"ephemeral_1h_input_tokens": 43212, "ephemeral_5m_input_tokens": 0},
  "service_tier": "standard"
}
```

The subtlety worth internalizing: `input_tokens` does **not** mean "all input tokens" — the documentation defines it as the *"number of input tokens which were not read from or used to create a cache (that is, tokens after the last cache breakpoint)."* The full picture requires summing three fields:

$$
\text{total input} = \text{cache\_read\_input\_tokens} + \text{cache\_creation\_input\_tokens} + \text{input\_tokens} = 110{,}496 + 43{,}212 + 32 = 153{,}740.
$$

Of those 153,740 tokens, only 43,244 were freshly processed (and 43,212 of them written to the 1-hour cache); the other 110,496 were served from the cache at the discounted rate. The 32 uncached tokens are what sits after the last breakpoint — in Claude Code's case, a trailing block it leaves uncached on purpose so the breakpoint lands on stable content. *(Source: [Anthropic, Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).)*

In a live session, `/context` is the user-facing breakdown of what currently occupies the window, by category, and `/usage` summarizes the session: per-model token counts, an estimated cost, and a `Prompt cache (main)` line reporting the request count, the share of input tokens served from cache, the number of misses with their likely cause, and whether the cache is currently warm. A high and stable share of cached input (90%+ in a normal session) is what healthy caching looks like; a miss on every turn means something in the prefix is changing, and the next section lists the usual suspects. *(Source: [Claude Code, Manage costs effectively](https://code.claude.com/docs/en/costs).)*

### 4.5 What Invalidates the Cache in Claude Code, and What Doesn't

Everything in this table follows from one rule — the cache matches an exact prefix, built as tools, then system, then messages — applied to how Claude Code assembles its requests. Predicting the "Cache" column from the "Why" column is a good test of whether the mechanism has landed.

| Action | Cache | Why |
|---|---|---|
| New user turn, new tool result | Kept | Appends to the end of `messages` |
| Reading or editing a file in the repo | Kept | The earlier read stays as is; a change notice is appended |
| Editing `CLAUDE.md` mid-session | Kept, but the edit **does not apply** until `/clear`, `/compact`, or restart | Project context is read once at session start and held in memory |
| Invoking a skill or command | Kept | Instructions are injected as a user message at the point of invocation |
| Changing permission mode | Kept | Neither the system prompt nor the tool definitions change |
| `/rewind` to an earlier turn | Kept (hits the earlier entry) | The remaining history is a prefix the cache was built from |
| Spawning a sub-agent | Parent kept | The sub-agent has its own system prompt and its own cache; its result appends to the parent |
| Switching models with `/model` | **Invalidated** | Each model has its own cache; identical content, different cache |
| Connecting or removing an MCP server with tools loaded upfront | **Invalidated** | Tool definitions sit in the first layer; with tool search deferring MCP tools (the default), the tool list is frozen at the first request and the cache survives |
| Denying an entire tool (`Bash`) with tool search off | **Invalidated** | The definition is removed from the first layer |
| Compaction | **Invalidated** (conversation layer) | The history is replaced by a summary; system layer reused, project context cache-hits only if the files are unchanged |
| Accumulating many images | **Invalidated** from the first removed image onward | Claude Code drops a batch of the oldest images when a request would exceed the image limit |
| Upgrading Claude Code | **Invalidated** for new conversations | The system prompt or tool definitions changed |
| Idle gap longer than the TTL | Expired | Nothing to match against; the next request rebuilds at full price |

*(Source: [Claude Code, How Claude Code uses prompt caching](https://code.claude.com/docs/en/prompt-caching).)* The practical reading: pick model and effort at the start of a session, connect MCP servers before the first prompt, and save `/compact` for breaks between tasks. The two rows most people get wrong are the `CLAUDE.md` edit (cache-safe precisely *because* the edit is ignored until the next reload) and the sub-agent (cache-safe because isolation means a separate cache, not a shared one — and a *fork*, which copies the parent's history, is the opposite case: it starts by reading the parent's cache).

## 5. Preserving Context Across Sessions

### 5.1 What Actually Gets Persisted to Disk, and Where

Claude Code does not discard a session's context when the terminal closes. Inspecting `~/.claude/projects/` shows the mechanism: each working directory gets its own subdirectory (named from a slugified version of the path), and inside it, each session is one JSON-Lines file named by session UUID — `<session-id>.jsonl` — plus a same-named directory holding `tool-results/` (the full outputs that were too large to keep inline, from section 4.1) and, when sub-agents ran, their own transcripts. Each line of the transcript is one event with a `type`. Reading the transcript of the session that produced this revision, while it was running, gave this census of event types:

```text
attachment ×20   user ×5   assistant ×3   file-history-snapshot ×2
mode ×3   permission-mode ×3   last-prompt ×2   ai-title ×2   ...
```

and this set of keys across events:

```text
cwd, entrypoint, gitBranch, isSidechain, message, parentUuid, promptId, requestId,
sessionId, timestamp, type, userType, uuid, version, attachment, toolUseResult, ...
```

Three details matter beyond "it's saved somewhere." First, `message` on `user` and `assistant` events carries the actual turn content — so the persisted file *is*, line by line, the literal growing message list, not a lossy summary of it — and `assistant` events carry the `usage` object, which is where section 4.1's table came from. Second, the `attachment` events record every context block the harness assembled (section 3.3), so the file preserves not just what was said but what the model was shown. Third, `parentUuid` links each event to the one before it, forming a **tree** rather than a flat list — the structural feature that makes it possible to resume a session at a specific earlier point and branch, rather than being limited to one linear history per file:

```mermaid
flowchart BT
    L0["turn 0 (uuid A)"] --> L1["turn 1 (uuid B, parent A)"]
    L1 --> L2["turn 2 (uuid C, parent B)"]
    L2 --> L3a["turn 3 (uuid D, parent C)<br/>— original continuation"]
    L2 --> L3b["turn 3' (uuid E, parent C)<br/>— --fork-session branch"]
```

A fork is simply a new line whose `parentUuid` points back to an earlier node instead of the most recent one — the original branch (`D`) is left untouched on disk, exactly the safety property `--fork-session` is for. The transcript is also what `/rewind` walks back along, and what `/resume` reloads.

### 5.2 Two Continuity Strategies: Resume vs. Start Fresh

The entire transcript survives on disk. That creates a genuine choice, not just one obvious continuation mechanism:

- **Resume the literal transcript.** Reload the exact saved message list and continue where it left off — full fidelity, nothing lost. The documentation is precise about the cost: *"Claude Code sends the whole conversation again, and the request reads from the cache whatever part of its prefix is unchanged and still within the cache lifetime."* After a weekend, nothing is within the cache lifetime, so the first request back pays full price for the entire transcript, and if the transcript is near the auto-compact window, the very first turn may be a compaction — the most expensive kind, since it runs cold. *(Source: [Claude Code, How Claude Code uses prompt caching](https://code.claude.com/docs/en/prompt-caching).)*
- **Start fresh from a durable note.** Begin an empty session in the same project directory and let it load only what's *designed* to persist cheaply — the `CLAUDE.md` hierarchy and the auto-memory index (`MEMORY.md`, first 200 lines or 25 KB) — rather than the raw transcript. Cheap and clean, but only as good as whatever you actually wrote down; anything that lived only in the old transcript's reasoning and was never distilled into a note is genuinely gone.

Neither is strictly better — which one wins depends on how much has changed in the gap, made precise below.

### 5.3 Hands-On: The Friday-to-Monday Handoff

Concretely, using Claude Code's documented CLI flags (`claude --help`, verified on version 2.1.296):

**Before you stop on Friday:**
1. Give the session a memorable name as you go, or when invoking it: `claude --name "chapter-3-context-draft"` (or `/rename` inside the session) — this label shows up in the `/resume` picker, which matters once you have more than one session to choose from on Monday.
2. Ask the agent (or do it yourself) to write down where things stand — a short addition to this project's `CLAUDE.md`, an auto-memory note, or a plain `HANDOFF.md` in the repo: what's done, what's half-done, what the next step was going to be, and any decision you don't want re-litigated. This is the artifact the "start fresh" strategy depends on — it doesn't exist unless something explicitly writes it.

**On Monday, pick one:**
- **Same exact thread:** `claude --continue` (`-c`) in the same project directory reloads the single most recent session automatically — zero setup, full fidelity, at the cold-cache cost described above.
- **A specific older thread:** `claude --resume` (`-r`) opens an interactive picker across all saved sessions for this directory — this is where Friday's `--name` pays off, since you're choosing by label rather than by guessing which UUID is which. Claude Code runs a background job that summarizes saved conversations so the picker can show what each was about. *(Source: [Claude Code, Manage costs effectively](https://code.claude.com/docs/en/costs).)*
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

One more documented flag worth knowing even though it's not Friday-Monday-specific: `--no-session-persistence` disables saving to disk entirely for that run — confirming, by the existence of an explicit opt-out, that persistence really is the default behavior.

### 5.4 Trade-offs: When to Resume vs. When to Start Fresh

The deciding factor is **gap length**, because gap length drives both costs at once:

- **Resuming** risks a particular kind of error accumulation: the agent keeps reasoning on top of state it never re-validated. If the repository changed since Friday — your own manual edits over the weekend, a teammate's merged PR, a dependency update — a resumed transcript doesn't know that automatically; it's still reasoning from whatever it last observed, and every file read in the transcript is now a potentially stale read. The cost is also immediate and mechanical: the full transcript reloads verbatim into a cold cache, so a stale, large session is expensive to resume before a single new token of useful work happens.
- **Starting fresh** forces exactly the re-validation resuming skips — a new session re-reads files as it needs them, always from the live, current state, so it can't be fooled by state that has since moved on. The cost is that anything not captured in your handoff note is gone — a fresh session has no access to *why* a particular approach was chosen Thursday unless that reasoning made it into the note, not just the code.

A short gap (the same day, or overnight) rarely has enough drift for staleness to matter, and resuming's full fidelity is worth more than the reload cost — use `--continue`. A long gap (a weekend, a week, anything where the codebase or your own thinking could plausibly have moved) raises real staleness risk that resuming cannot detect on its own — write the handoff note before you close the laptop, and start fresh. Between the two: resume, then immediately `/compact` with instructions naming what to keep, which trades the stale detail for a summary while preserving the decisions.

## 6. Context Engineering: Deciding What Goes In
<!-- tags: agentic-engineering, agents -->

Everything so far describes what context *is* and what happens to it. This section is about the design discipline built on top: **context engineering**, which Anthropic's applied-AI team defines as *"the set of strategies for curating and maintaining the optimal set of tokens (information) during LLM inference."* *(Source: [Anthropic, Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents).)* It is the successor to prompt engineering for a specific reason: a prompt is written once, but an agent's context is assembled *continuously*, turn after turn, from tool results and files and notes the model itself chose to fetch — so the engineering question shifts from "what should I write" to "what should be present, when, and what should not."

### 6.1 Context as a Budget with Diminishing Returns

Every token in the window has three costs: it is paid for on every subsequent request (section 4.1), it takes up space that will eventually force a lossy compaction (section 4.2), and it competes for the model's attention with every other token (section 2.4). The last cost is the one people forget, because it is invisible in the bill: a 300K-token context that contains the answer can still produce a worse answer than a 30K-token context that contains the same answer, because the other 270K tokens are not neutral — they are distractors with a small but non-zero claim on attention each.

The consequence is a rule that sounds obvious and is routinely violated: **find the smallest set of high-signal tokens that maximizes the likelihood of the desired outcome.** Not "give the model everything that might help." Every item added to a context should earn its place against the question "does this change what the model will do?" — and the answer for a 2,000-line file read in full to answer a question about one function is usually no.

The system prompt is the clearest case. Anthropic's guidance is to write it at the **right altitude**: specific enough to guide behavior effectively, general enough not to be a brittle list of hardcoded if-then rules — two failure modes at opposite ends. A prompt that enumerates every edge case is long, fragile, and invites the model to pattern-match on the rules rather than the goal; a prompt that says "be helpful" provides no signal. Organizing it into tagged or headed sections (background, instructions, tool guidance, output format) lets the model locate what it needs and lets the author revise one concern at a time — exactly the structure of the published claude.ai prompt in section 3.2. Tools follow the same principle: a tool set with overlapping tools creates ambiguous decision points; each tool's description is the *only* information the model has about when to use it, and should be written as such. And the `CLAUDE.md` guidance in the Claude Code docs is the same budget logic applied to a file: keep it under 200 lines, put only what every session needs, and move everything else to skills or path-scoped rules that load on demand. *(Source: [Claude Code, How Claude remembers your project](https://code.claude.com/docs/en/memory).)*

### 6.2 Placement: Stable First, Volatile Last

Two independent mechanisms reward the same ordering. Prompt caching (section 4.3) requires that stable content precede volatile content, because a change at any position invalidates everything after it. Attention (section 2.4) is most reliable at the start and the end of the context. Together they give a layout rule:

```text
[ identity & policy ][ tool schemas ][ project context ][ ...history... ][ newest turn ]
  stable, cached        stable          per-session        growing          most attended
  ← strongest recall at the start                         strongest recall at the end →
```

Standing instructions go at the front (cached, well-attended). The current task, the latest tool result, and anything the model must act on *now* go at the end (never cached, best-attended). The middle is where things get lost, and it is also where old tool results accumulate — which is one argument for clearing or summarizing them rather than letting them sit. A corollary for anyone building their own harness: never put a timestamp, a request id, or any per-request value in the system prompt. Claude Code's own `--exclude-dynamic-system-prompt-sections` flag exists precisely to move per-machine facts out of the cached layer.

### 6.3 Just-in-Time Loading vs. Pre-loading

The traditional retrieval design (classic RAG) decides *before* inference what context to include: embed the query, fetch the top-k chunks, prepend them. The agentic alternative is **just-in-time** loading: keep lightweight identifiers in context (file paths, tool names, skill descriptions, resource URIs) and let the model fetch the full content with a tool call when, and only when, it decides it needs it. The agent then discovers context *incrementally* — reading a directory listing, then one file, then the function it imports — and each step's result informs what to fetch next, the way an engineer navigates a codebase rather than reading all of it. The cost is latency (each fetch is a round trip) and the risk that the model fails to fetch something it needed; the benefit is that only the content actually used enters the window.

Claude Code is built around this pattern end to end, and every example in this chapter is an instance of it:

| Lightweight identifier in context | Full content loaded when |
|---|---|
| Skill name + one-line description | The skill is invoked |
| Deferred tool name | A tool-search call fetches its schema |
| MCP server name + instructions | A specific tool is searched for and used |
| Path-scoped rule (`paths:` frontmatter) | A matching file is read, written, or edited |
| Nested `CLAUDE.md` in a subdirectory | A file in that subdirectory is touched |
| File path (from a listing or a grep hit) | The model reads it |
| MCP resource URI | Referenced with `@server:uri` in a prompt |

The practical guidance that follows is counter-intuitive until the budget is understood: a CLI tool the model can call through Bash (`gh`, `gcloud`, `sentry-cli`) is often *more* context-efficient than an MCP server for the same system, because a CLI adds nothing to the context until it's used, while an MCP server adds at least its name and instructions at session start and its full schemas when loaded. *(Source: [Claude Code, Manage costs effectively](https://code.claude.com/docs/en/costs).)* The hybrid design — pre-load the small, always-needed material (`CLAUDE.md`, rosters), fetch everything else on demand — is what current harnesses converge on.

### 6.4 Isolation: Sub-agents and Forks as Context Boundaries

The context window is one shared budget. A task that needs to read ten large files to extract one fact from each would spend most of that budget on content that is irrelevant the moment the fact is extracted. A **sub-agent** solves this structurally: a separate agent instance with its own fresh context window reads the files and returns only its final report — typically a few hundred to a couple of thousand tokens — to the parent. The parent's context grows by the report, not by the files. Chapter 2 covers the orchestration patterns this opens up; what matters here is the context accounting:

- The sub-agent's context starts from its own system prompt, `CLAUDE.md`, and the task string — not a copy of the parent's history. Its reads, tool calls, and reasoning never enter the parent's window.
- It has its own prompt cache (its prefix differs from the parent's), and the parent's cache is untouched by its existence.
- A **fork** is the opposite trade: it copies the parent's full history, so it starts with everything the parent knows (and reads the parent's cache), at the cost of carrying the parent's whole context forward.

The Claude Code documentation's own walkthrough quantifies the typical saving: a research sub-agent that read 6,100 tokens of files returned a 420-token summary to the parent. *(Source: [Claude Code, Explore the context window](https://code.claude.com/docs/en/context-window).)* The cost is the one chapter 2 names — shared background has to be paid for once per worker — and the design question is whether the subtask is separable enough that a summary is all the parent needs.

### 6.5 Externalizing State: Notes, Memory Files, and Handoffs

Compaction keeps a session going; it does not make anything *durable*, and it is lossy. The durable alternative is to move state out of the window and onto disk, deliberately, in a form designed to be re-read: **structured note-taking**. Anthropic's guidance describes agents maintaining a `NOTES.md` or to-do file across a long task — progress, decisions, dependencies — so that after a compaction or a fresh session the agent re-reads the notes instead of relying on a summary of a summary. The published illustration is Claude playing Pokémon across thousands of game steps while keeping tallies and maps in notes that persisted across context resets. *(Source: [Anthropic, Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents).)*

Claude Code gives this three concrete homes, which differ in who writes them and what they are for:

| Mechanism | Written by | Holds | Loaded |
|---|---|---|---|
| `CLAUDE.md` (and `.claude/rules/`) | You | Standing instructions, conventions, commands | Every session, start |
| Auto memory (`MEMORY.md` + topic files) | The agent | Corrections, preferences, learned project facts | Every session, first 200 lines / 25 KB of the index; topic files on demand |
| A handoff note or plan file | Either | Where a specific piece of work stands | When you or the agent reads it |

*(Source: [Claude Code, How Claude remembers your project](https://code.claude.com/docs/en/memory).)* The design principle from section 4.2 applies to all three: files are re-read verbatim, so they survive compaction and session boundaries by construction; conversational instructions do not. A rule that keeps getting re-explained in chat belongs in `CLAUDE.md`; a decision that would otherwise be re-litigated after a compaction belongs in a note. The cost is that nothing lands on disk unless something writes it — which is why "write the handoff note before you close the laptop" is a step, not a default.

### 6.6 Four Failure Modes: Poisoning, Distraction, Confusion, Clash

A useful practitioner taxonomy names four distinct ways a context goes wrong, each with a different cause and a different fix. *(Source: Breunig, D. (2025). [How Long Contexts Fail](https://www.dbreunig.com/2025/06/22/how-contexts-fail-and-how-to-fix-them.html).)* They are worth keeping separate because "the context is too long" is only one of them.

**Context poisoning.** An error enters the context and is then treated as fact on every subsequent turn. The canonical agentic case is a hallucinated or stale tool result: a file read that happened before an edit (section 4.1's "both reads sit in context"), a test output misread as passing, a wrong assumption written into a plan. Because the model re-reads the whole transcript every turn, a poisoned fact is re-asserted every turn; it does not fade. Fix: verify before acting on state (re-read the file, re-run the test), and prefer `/rewind` to an earlier turn over trying to "talk the model out of" a poisoned fact — the rewind removes it from the context; the argument adds more tokens that mention it.

**Context distraction.** The context is so long that the model leans on the accumulated history instead of reasoning freshly — repeating earlier actions, following its own past pattern rather than the current instruction. This is context rot in its purest form, and it is the failure that compaction and sub-agent isolation exist to prevent. Fix: compact at task boundaries, delegate verbose work to sub-agents, and `/clear` between unrelated tasks.

**Context confusion.** Superfluous content influences the output: a tool that doesn't apply gets called because its schema is present, an instruction meant for a different file type is followed because its rule loaded. This is the cost of over-loading tools and rules, and it is why deferred tool loading and path-scoped rules exist. Fix: load on demand (section 6.3); fewer, sharper tool descriptions; rules scoped to the paths they govern.

**Context clash.** Two parts of the context contradict each other — an early tool result and a later one, a `CLAUDE.md` rule and a chat instruction, two rules files written by different teams. The model has no principled way to resolve the conflict and may pick arbitrarily, which the Claude Code documentation warns about explicitly for contradictory `CLAUDE.md` instructions. Fix: when state changes, make the new state replace the old (re-read after edit, summarize away the obsolete version) rather than appending beside it; audit standing instructions for contradictions (Claude Code's `/doctor prompt-audit` does this).

```mermaid
flowchart LR
    P["Poisoning<br/>wrong fact persists"] -->|"fix"| P2["verify state;<br/>rewind, don't argue"]
    D["Distraction<br/>too much history"] -->|"fix"| D2["compact at boundaries;<br/>isolate in sub-agents"]
    C["Confusion<br/>irrelevant tools/rules"] -->|"fix"| C2["just-in-time loading;<br/>scoped rules"]
    X["Clash<br/>contradictions"] -->|"fix"| X2["replace, don't append;<br/>audit instructions"]
```

The thread through all four: the model treats everything in its window as equally real and equally current, because it has no other notion of truth. Context engineering is the discipline of making sure that what is in the window *deserves* that trust — present when needed, absent when not, and never contradicting itself.

## Key Takeaways
- Context is literally the complete input a model's forward pass conditions on — nothing persists between calls unless it's explicitly resent, and even product features that feel like persistent memory (claude.ai's "generate memory from chat history", Claude Code's `CLAUDE.md` and auto memory) are this same resend-everything mechanism, automated.
- Structured API fields (system, messages, tools) are serialized into one flat, role-delimited token sequence before the model sees them — visible historically in the legacy Text Completions API's hand-written `\n\nHuman:`/`\n\nAssistant:` format — and the tokens themselves come from a byte-pair-encoding vocabulary in which frequent strings are single tokens and rare ones fragment, so a token budget is neither a word nor a character budget.
- A context window's size is shaped by four distinct constraints — quadratic attention compute (paid at prefill), linear-but-large KV-cache memory (cut by grouped-query attention), positional encoding's trained range, and tokenizer efficiency — and whether input and output share one budget is a provider-specific choice.
- Advertised windows are not uniformly *reliable*: recall is strongest at the start and end of a context and degrades in the middle, and every added token dilutes attention on the rest — context is a budget with diminishing returns.
- A real assembled context is layered by rate of change — system prompt and tool schemas, then project context, then the growing conversation — with on-demand pieces (skills, deferred tool schemas, path-scoped rules, file attachments) injected into the conversation only when they become relevant; Claude Code's transcript records every such piece as a separate attachment event.
- Resending a linearly growing transcript costs quadratically in turns; prompt caching turns that quadratic term into cache reads at a fraction of the input price, because the cache reuses the computation for an exact, ordered prefix (tools, system, messages) — which is also why any change in the prefix, from a model switch to a tool-definition change, invalidates everything after it.
- Compaction is a separate model call over the full context whose summary replaces the history; it is lossy by construction, and what survives is exactly what lives on disk and is re-read verbatim — the reason standing instructions belong in files, not in chat.
- Claude Code persists every session's full transcript, including usage figures and assembled attachments, as a tree-structured JSONL file that `--continue`, `--resume`, `--fork-session`, and `/rewind` operate on; resuming a cold session reprocesses the whole transcript, and cannot detect drift that happened outside the session.
- Context engineering is the discipline of keeping the window small and high-signal: stable content first and volatile content last, just-in-time loading over pre-loading, sub-agents as context boundaries, state externalized into re-readable files, and vigilance against the four failure modes — poisoning, distraction, confusion, and clash.

## References
- Anthropic. *Create a Text Completion*. https://platform.claude.com/docs/en/api/completions/create
- Anthropic. *Claude Sonnet 5 system prompts*. https://platform.claude.com/docs/en/release-notes/system-prompts/claude-sonnet-5
- Anthropic. *Models overview*. https://platform.claude.com/docs/en/models/overview
- Anthropic. *Prompt caching*. https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- Anthropic. *Extended thinking*. https://platform.claude.com/docs/en/build-with-claude/extended-thinking
- Anthropic. *Effective context engineering for AI agents*. https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Claude Code. *How Claude Code uses prompt caching*. https://code.claude.com/docs/en/prompt-caching
- Claude Code. *Explore the context window*. https://code.claude.com/docs/en/context-window
- Claude Code. *How Claude remembers your project*. https://code.claude.com/docs/en/memory
- Claude Code. *Manage costs effectively*. https://code.claude.com/docs/en/costs
- Claude Code. *Model configuration*. https://code.claude.com/docs/en/model-config
- Claude Code. *Connect to tools with MCP*. https://code.claude.com/docs/en/mcp
- OpenAI. *GPT-5.5*. https://developers.openai.com/api/docs/models/gpt-5.5
- Google AI. *Gemini 4 Argon*. https://ai.google.dev/gemini-api/docs/models/gemini-4-argon
- Vaswani, A. et al. (2017). *Attention Is All You Need*. [arXiv:1706.03762](https://arxiv.org/abs/1706.03762)
- Dao, T. et al. (2022). *FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness*. [arXiv:2205.14135](https://arxiv.org/abs/2205.14135)
- Grattafiori, A. et al. (2024). *The Llama 3 Herd of Models*. [arXiv:2407.21783](https://arxiv.org/abs/2407.21783)
- Ainslie, J. et al. (2023). *GQA: Training Generalized Multi-Query Transformer Models from Multi-Head Checkpoints*. [arXiv:2305.13245](https://arxiv.org/abs/2305.13245)
- Su, J. et al. (2021/2023). *RoFormer: Enhanced Transformer with Rotary Position Embedding*. [arXiv:2104.09864](https://arxiv.org/abs/2104.09864)
- Chen, S. et al. (2023). *Extending Context Window of Large Language Models via Positional Interpolation*. [arXiv:2306.15595](https://arxiv.org/abs/2306.15595)
- Liu, N. F. et al. (2023/2024). *Lost in the Middle: How Language Models Use Long Contexts*. TACL. [arXiv:2307.03172](https://arxiv.org/abs/2307.03172)
- Breunig, D. (2025). *How Long Contexts Fail*. https://www.dbreunig.com/2025/06/22/how-contexts-fail-and-how-to-fix-them.html
- Claude Code CLI help text (`claude --help`, version 2.1.296), the `~/.claude/projects/` transcript of the revising session (event types, keys, and per-request `usage`), and the toy BPE script, all run or inspected directly while revising this chapter.
