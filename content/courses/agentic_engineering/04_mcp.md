---
course: agentic_engineering
chapter: 4
title: Model Context Protocol
tags: [mcp, agents, agentic-engineering, networking, python]
prerequisites: [1, 3]
status: reviewed
last_revised: 2026-10-19
---

# Model Context Protocol

## Learning Objectives
- Explain the host-client-server architecture's isolation guarantees and why they matter operationally, not just as a diagram.
- Trace the full MCP session lifecycle (initialization, capability negotiation, operation, shutdown) and explain precisely what a declared capability unlocks.
- Write and run a minimal MCP server and client in Python, and explain what the `@mcp.tool()` decorator mechanically generates from a function's type hints.
- Read and produce the exact JSON-RPC 2.0 messages MCP uses for tools, resources, and prompts, and distinguish protocol errors from tool-execution errors.
- Compare the stdio and Streamable HTTP transports mechanically, and explain why MCP is built on JSON-RPC over these transports rather than gRPC.
- Trace, step by step, how a server's tool definition becomes an actual invoked function call and a result the model can read, in both a host-managed and a provider-managed (Anthropic MCP connector) session.
- Evaluate the production trade-offs of tool-schema context cost, session resumability, and transport choice between local and remote MCP servers.

## Table of Contents
- [1. Why MCP Exists](#1-why-mcp-exists)
  - [1.1 The N-by-M Integration Problem, Made Concrete](#11-the-n-by-m-integration-problem-made-concrete)
  - [1.2 What Existed Before MCP, and Why It Didn't Generalize](#12-what-existed-before-mcp-and-why-it-didnt-generalize)
  - [1.3 What MCP Standardizes vs. Leaves to the Host](#13-what-mcp-standardizes-vs-leaves-to-the-host)
- [2. The Host-Client-Server Architecture](#2-the-host-client-server-architecture)
  - [2.1 Host: Consent, Orchestration, Context Aggregation](#21-host-consent-orchestration-context-aggregation)
  - [2.2 Clients: One Isolated Session Per Server](#22-clients-one-isolated-session-per-server)
  - [2.3 Servers: Tools, Resources, Prompts, Local or Remote](#23-servers-tools-resources-prompts-local-or-remote)
  - [2.4 Progressive Feature Negotiation as a Design Principle](#24-progressive-feature-negotiation-as-a-design-principle)
- [3. The Session Lifecycle](#3-the-session-lifecycle)
  - [3.1 The initialize Request and Response, Field by Field](#31-the-initialize-request-and-response-field-by-field)
  - [3.2 Capability Negotiation: What a Declared Capability Unlocks](#32-capability-negotiation-what-a-declared-capability-unlocks)
  - [3.3 The initialized Notification and Ordering Constraints](#33-the-initialized-notification-and-ordering-constraints)
  - [3.4 Shutdown, Per Transport](#34-shutdown-per-transport)
- [4. Building a Server and Client in Python](#4-building-a-server-and-client-in-python)
  - [4.1 A Minimal Server: MCPServer and the tool Decorator](#41-a-minimal-server-mcpserver-and-the-tool-decorator)
  - [4.2 A Minimal Client: Discovering and Calling the Tool](#42-a-minimal-client-discovering-and-calling-the-tool)
  - [4.3 What the Decorator Actually Generates: Type Hints to JSON Schema](#43-what-the-decorator-actually-generates-type-hints-to-json-schema)
- [5. The Wire Format: JSON-RPC 2.0](#5-the-wire-format-json-rpc-20)
  - [5.1 Requests, Responses, and Notifications](#51-requests-responses-and-notifications)
  - [5.2 A Full Annotated Trace](#52-a-full-annotated-trace)
  - [5.3 Protocol Errors vs. Tool Execution Errors](#53-protocol-errors-vs-tool-execution-errors)
- [6. Transports: stdio and Streamable HTTP](#6-transports-stdio-and-streamable-http)
  - [6.1 stdio: Subprocess and Newline-Delimited JSON](#61-stdio-subprocess-and-newline-delimited-json)
  - [6.2 Streamable HTTP: POST, GET, SSE, and Session Management](#62-streamable-http-post-get-sse-and-session-management)
  - [6.3 Why JSON-RPC Over HTTP and SSE Instead of gRPC](#63-why-json-rpc-over-http-and-sse-instead-of-grpc)
- [7. From Tool Definition to Real Call: Two Mechanical Paths](#7-from-tool-definition-to-real-call-two-mechanical-paths)
  - [7.1 Host-Managed Session: What Claude Code Does](#71-host-managed-session-what-claude-code-does)
  - [7.2 Provider-Managed Session: Anthropic's MCP Connector](#72-provider-managed-session-anthropics-mcp-connector)
  - [7.3 Side by Side: Execution, Visibility, and Enforcement](#73-side-by-side-execution-visibility-and-enforcement)
- [8. Resources and Prompts in Depth](#8-resources-and-prompts-in-depth)
  - [8.1 Resources: List, Read, Templates, Subscriptions](#81-resources-list-read-templates-subscriptions)
  - [8.2 Prompts: List, Get, Arguments, and Message Expansion](#82-prompts-list-get-arguments-and-message-expansion)
  - [8.3 Three Interaction Models, Not One](#83-three-interaction-models-not-one)
- [9. Production Considerations and Trade-offs](#9-production-considerations-and-trade-offs)
  - [9.1 The Context Cost of Tool Discovery at Scale](#91-the-context-cost-of-tool-discovery-at-scale)
  - [9.2 Session Resumability vs. stdio's Simplicity](#92-session-resumability-vs-stdios-simplicity)
  - [9.3 Explicitly Out of Scope](#93-explicitly-out-of-scope)

## 1. Why MCP Exists
<!-- tags: mcp, agentic-engineering -->

Tool use already lets an agent call a function: a JSON Schema describes the tool, and the model emits a structured call when it applies. The **Model Context Protocol** (MCP) standardizes everything upstream of that single call — how a tool gets discovered, how the call reaches a real process that might live on a different machine entirely, and how many different agent frameworks can talk to many different tool providers without bespoke glue code for every pair, turning an N-agent-framework × M-tool integration problem into N+M. This chapter unpacks that mechanism in full: the exact architecture, the real wire bytes, working code, and the precise mechanical path a tool definition travels to become an actual function call and back.

### 1.1 The N-by-M Integration Problem, Made Concrete

Picture three agent harnesses you might actually use — Claude Code, Cursor, and a custom LangChain-based internal tool — each wanting to call three external capabilities: a GitHub integration, a Postgres integration, and a Slack integration. Without a shared protocol, each harness needs its own adapter code for each capability, because each harness has its own internal representation of "a tool" and each external system has its own API shape (GitHub's REST API, a Postgres driver, Slack's Web API):

```text
                  GitHub        Postgres        Slack
Claude Code       adapter 1     adapter 2       adapter 3
Cursor            adapter 4     adapter 5       adapter 6
LangChain agent   adapter 7     adapter 8       adapter 9
```

Three harnesses times three tools is nine bespoke adapters — and every new harness or every new tool multiplies the grid, not adds to it. This is the **N×M problem**: $N$ consumers, $M$ providers, $N \times M$ integration points, each one custom-written and separately maintained. MCP's bet is that if every harness speaks one client protocol, and every tool provider implements one server protocol, the grid collapses to a line: $N$ clients plus $M$ servers, $N + M$ total artifacts, and any client can talk to any server it's never seen before.

### 1.2 What Existed Before MCP, and Why It Didn't Generalize

Before MCP (announced by Anthropic in November 2024), "tool use" already existed and worked: a JSON Schema describes a tool, sent in a `tools` array with every request, and the model is trained to emit a structured `tool_use` block instead of free text when a tool applies. OpenAI's function-calling API (2023) and Anthropic's own tool-use API both do exactly this, and they still do — MCP does not replace this mechanism; it's still exactly how a single tool call works underneath MCP, as this chapter's second half makes precise.

What function-calling APIs leave unstandardized is *everything upstream of the schema*: who defines the schema, how a client discovers what schemas exist, how the actual function gets invoked once the model asks for it, and how that invocation reaches a process that might be local, remote, written in a different language, or run by a different company. Before MCP, every agent framework answered these questions for itself. A LangChain "tool" and a Claude Code "tool" and a custom internal harness's "tool" were three different Python (or TypeScript, or Go) objects with three different registration APIs, even when all three ultimately wanted to call the same GitHub API. Integrating a new external system meant writing glue code three times, once per framework, in whatever shape that framework happened to expect. This is precisely the adapter grid described above — not a hypothetical, but the actual state of agent tooling through 2024.

### 1.3 What MCP Standardizes vs. Leaves to the Host

MCP's scope is narrower than it might sound, and the narrowness is deliberate. It standardizes:
- A **wire protocol** (JSON-RPC 2.0) and two standard **transports** for how a client and a server exchange messages.
- A **session lifecycle** for how a client and server agree on what each side supports before doing anything else.
- Three **primitives** — tools, resources, prompts — as the vocabulary a server uses to describe what it offers.

It does *not* standardize how a host decides which servers to trust, how a human approves a risky action, or how the model itself is invoked. Those stay the host's job: MCP governs the *protocol* between client and server; a host like Claude Code separately layers its own permission rules (allow/ask/deny) and sandboxing on top of whatever an MCP server exposes, because MCP itself has no opinion on whether a given tool call should be allowed to run.

## 2. The Host-Client-Server Architecture

The official specification is precise about what each of the three roles is actually responsible for, and it's worth reading closely because the responsibilities explain *why* the protocol is shaped the way it is.

> "The Model Context Protocol (MCP) follows a client-host-server architecture where each host can run multiple client instances. ... Built on JSON-RPC, MCP provides a stateful session protocol focused on context exchange and sampling coordination between clients and servers." — [MCP specification, Architecture](https://modelcontextprotocol.io/specification/2025-11-25/architecture)

```mermaid
graph LR
    subgraph HostApp["Application Host Process"]
        H[Host]
        C1[Client 1]
        C2[Client 2]
        C3[Client 3]
        H --> C1
        H --> C2
        H --> C3
    end
    subgraph Local["Local machine"]
        S1["Server 1<br/>Files and Git"]
        S2["Server 2<br/>Database"]
        R1[("Local Resource A")]
        R2[("Local Resource B")]
        C1 --> S1
        C2 --> S2
        S1 <--> R1
        S2 <--> R2
    end
    subgraph Net["Internet"]
        S3["Server 3<br/>External APIs"]
        R3[("Remote Resource C")]
        C3 --> S3
        S3 <--> R3
    end
```

### 2.1 Host: Consent, Orchestration, Context Aggregation

The **host** is the application you actually run — Claude Code, Claude Desktop, or any other agent harness. Per the spec, it:
- Creates and manages multiple client instances.
- Controls client connection permissions and lifecycle.
- Enforces security policies and consent requirements.
- Handles user authorization decisions.
- Coordinates AI/LLM integration and sampling.
- Manages context aggregation across clients.

The last point is the one easy to miss: the host, not any individual client, is the thing that decides what finally reaches the model's context window. If three MCP servers each return a resource, the host — not the servers, not the model — decides whether all three get aggregated into one request or trimmed down.

### 2.2 Clients: One Isolated Session Per Server

A **client** is a connector the host creates, and the spec is explicit that *"a host application creates and manages multiple clients, with each client having a 1:1 relationship with a particular server."* Each client:
- Establishes one stateful session per server.
- Handles protocol negotiation and capability exchange.
- Routes protocol messages bidirectionally.
- Manages subscriptions and notifications.
- Maintains security boundaries between servers.

That last bullet is a specific, checkable design decision, not a vague aspiration — the spec states it as a numbered design principle:

> "Servers should not be able to read the whole conversation, nor 'see into' other servers. ... Full conversation history stays with the host. Each server connection maintains isolation. Cross-server interactions are controlled by the host." — [MCP specification, Architecture](https://modelcontextprotocol.io/specification/2025-11-25/architecture)

Concretely: if your host has a GitHub MCP server and a Postgres MCP server both connected, the GitHub server's process never receives your Postgres queries, and neither server receives the full chat transcript — each only receives whatever specific request the host's client decided to forward to it. This is a genuine security boundary, not merely an implementation convenience: a compromised or malicious GitHub server cannot exfiltrate your database credentials simply by being connected to the same host, because there is no channel between the two sessions for it to do so through.

### 2.3 Servers: Tools, Resources, Prompts, Local or Remote

A **server** exposes some combination of three primitives — tools, resources, prompts — and either runs as a local subprocess or a remote service. Per the spec, servers:
- Expose resources, tools, and prompts via MCP primitives.
- Operate independently with focused responsibilities.
- Request sampling through client interfaces (asking the client to run an LLM completion on the server's behalf — out of scope for this chapter, noted here only so the term doesn't surprise you elsewhere).
- Must respect security constraints.
- Can be local processes or remote services.

### 2.4 Progressive Feature Negotiation as a Design Principle

The spec names four design principles, three of which are implicit in what's already been described above: servers should be **easy to build** (a server only has to implement the specific primitives it wants to expose, nothing more), **highly composable** (the one-client-per-server isolation already covered is exactly what lets a host plug in any number of independent servers without them interfering with each other), and **isolated** (each server connection is its own sandboxed session, as just described). The fourth governs how the protocol itself evolves without breaking existing implementations:

> "Features can be added to servers and clients progressively. ... Core protocol provides minimal required functionality. Additional capabilities can be negotiated as needed. ... Backwards compatibility is maintained." — [MCP specification, Architecture](https://modelcontextprotocol.io/specification/2025-11-25/architecture)

Mechanically, this is why the initialization handshake exists at all: rather than every client and server having to support every possible feature, each side declares *which* features it supports, and both sides agree only to use what was mutually declared. A minimal server that only implements tools never has to know that resource subscriptions exist; a client that never asks for sampling never has to implement it. The protocol's core (JSON-RPC request/response/notification) is fixed; everything above that is opt-in and discovered at session start.

## 3. The Session Lifecycle

Every MCP session, regardless of transport, goes through the same three phases: **initialization** (capability negotiation), **operation** (normal use), and **shutdown**.

```mermaid
sequenceDiagram
    participant Client
    participant Server
    Note over Client,Server: Initialization Phase
    Client->>+Server: initialize request
    Server-->>Client: initialize response
    Client--)Server: initialized notification
    Note over Client,Server: Operation Phase
    rect rgb(200, 220, 250)
        note over Client,Server: Normal protocol operations
    end
    Note over Client,Server: Shutdown
    Client--)-Server: Disconnect
```

### 3.1 The initialize Request and Response, Field by Field

I captured this handshake exactly as it actually happens by driving a real MCP server over stdio myself, line by line, with no SDK client wrapper in between — just raw JSON written to the subprocess's stdin and read from its stdout (the server's own code appears later in this chapter; this trace is the literal output of running it):

```text
>>> {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "raw-wire-demo", "version": "0.1.0"}}}
<<< {"jsonrpc":"2.0","id":1,"result":{"capabilities":{"prompts":{"listChanged":false},"resources":{"listChanged":false,"subscribe":false},"tools":{"listChanged":false}},"protocolVersion":"2025-11-25","serverInfo":{"name":"demo-weather","version":""}}}
```

Field by field, on the request:
- `protocolVersion`: the *latest* version this client supports (here, `2025-11-25`, the spec version this chapter is written against).
- `capabilities`: what the client itself can do — empty here, because this minimal demo client doesn't support sampling, roots, or elicitation.
- `clientInfo`: identifies the client implementation for logging/debugging, not for authorization.

And on the response, the server echoes back the agreed protocol version and states its own `capabilities` — note `listChanged: false` on all three primitives, because this demo server never changes its tool/resource/prompt list at runtime and so never declared support for list-change notifications. The full specification example for `initialize` additionally shows fields this minimal demo didn't exercise — client-side `roots`, `sampling`, and `elicitation` capabilities, and richer `clientInfo`/`serverInfo` (title, description, icons, `websiteUrl`) purely for display purposes in a host UI:

```json
{
  "jsonrpc": "2.0", "id": 1, "method": "initialize",
  "params": {
    "protocolVersion": "2025-11-25",
    "capabilities": { "roots": { "listChanged": true }, "sampling": {}, "elicitation": { "form": {}, "url": {} } },
    "clientInfo": { "name": "ExampleClient", "title": "Example Client Display Name", "version": "1.0.0" }
  }
}
```

*(Source: [MCP specification, Lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle).)*

### 3.2 Capability Negotiation: What a Declared Capability Unlocks

The capability table below is a curated subset of the spec's full table — it omits `tasks`, `completions`, and `experimental` on both sides, which exist but aren't needed for anything else in this chapter:

| Side | Capability | Unlocks |
|---|---|---|
| Client | `roots` | Providing filesystem roots to the server |
| Client | `sampling` | Server can ask the client to run an LLM completion |
| Client | `elicitation` | Server can ask the client to collect user input |
| Server | `prompts` | `prompts/list` and `prompts/get` become valid |
| Server | `resources` | `resources/list` and `resources/read` become valid |
| Server | `tools` | `tools/list` and `tools/call` become valid |
| Server | `logging` | Server may emit structured log messages |

*(Source: [MCP specification, Lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle).)*

Sub-capabilities refine this further: `listChanged` on any of `prompts`/`resources`/`tools` means the server will proactively notify the client when that list changes (so the client doesn't have to re-poll `tools/list` speculatively); `subscribe` on `resources` means the client can additionally ask to be notified when one *specific* resource's contents change. Capability negotiation is a hard boundary, not a suggestion — the spec requires both sides to "only use capabilities that were successfully negotiated" during the operation phase. A client that never declared `sampling` support will simply never receive a sampling request, because the server knows, from the negotiated capabilities, that the client wouldn't know what to do with one.

### 3.3 The initialized Notification and Ordering Constraints

After receiving the `initialize` response, the client sends an `initialized` **notification** — a JSON-RPC message with no `id` and therefore no response:

```json
{"jsonrpc": "2.0", "method": "notifications/initialized"}
```

This is the handshake's third leg, and the ordering around it is strict: the client **should not** send any request other than a ping before it receives the `initialize` response, and the server **should not** send any request other than a ping or a log message before it receives this `initialized` notification. The practical effect: a server cannot try to call back into the client (for a sampling or elicitation request) until the client has explicitly confirmed it's ready, which prevents a race where the server assumes capabilities the client hasn't actually finished declaring.

### 3.4 Shutdown, Per Transport

MCP defines no dedicated shutdown message — termination is signaled through the transport itself, and the mechanics differ by transport:

- **stdio**: the client closes the subprocess's stdin first, then waits for the server to exit on its own; if it doesn't exit in a reasonable time, the client sends `SIGTERM`, and if that still doesn't work, `SIGKILL` as a last resort. The server itself may also initiate shutdown by closing its stdout and exiting.
- **HTTP**: shutdown is simply closing the associated HTTP connection(s) — there's no subprocess to signal.

## 4. Building a Server and Client in Python

Everything so far has been protocol-level. This section is working code — the official Python SDK (`pip install mcp`), version 2.3.0 as installed and verified while writing this chapter. One concrete warning, found the hard way while preparing this chapter: a lot of MCP tutorial content online (and some of my own prior training knowledge) refers to a class called `FastMCP` from `mcp.server.fastmcp`. As of this SDK's v2.x line, that class was **renamed** to `MCPServer`, importable from `mcp.server.mcpserver`. Importing the old path now fails with an explicit migration error pointing at the new one — the SDK maintainers clearly anticipated this exact confusion. If you see `FastMCP` in an external tutorial, read `MCPServer` and adjust the import.

### 4.1 A Minimal Server: MCPServer and the tool Decorator

```python
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("demo-weather")

@mcp.tool()
def get_weather(location: str) -> str:
    """Get current weather information for a location."""
    fake_db = {"zurich": "9C, overcast", "new york": "22C, partly cloudy"}
    return fake_db.get(location.lower(), f"no data for {location}")

if __name__ == "__main__":
    mcp.run()
```

`mcp.run()` defaults to the stdio transport — exactly what you want for a server launched as a local subprocess by a host. Swapping to `mcp.run_streamable_http_async()` (or `mcp.run(transport="streamable-http")`) is the only change needed to serve the same tool remotely over HTTP instead — the tool definition itself, and everything about how `tools/list` and `tools/call` behave, is identical regardless of transport. Transport is a separable concern from what a server exposes.

### 4.2 A Minimal Client: Discovering and Calling the Tool

```python
import asyncio
from mcp import Client, StdioServerParameters

server_params = StdioServerParameters(command="python3", args=["mcp_demo/server.py"])

async def main() -> None:
    async with Client(server_params) as client:
        tools = await client.list_tools()
        print("Discovered tools:", [t.name for t in tools.tools])
        print("Input schema:", tools.tools[0].input_schema)

        result = await client.call_tool("get_weather", {"location": "Zurich"})
        print("Tool result content:", result.content)

asyncio.run(main())
```

Running this script against the server above actually prints:

```text
Discovered tools: ['get_weather']
Input schema: {'type': 'object', 'properties': {'location': {'title': 'Location', 'type': 'string'}}, 'required': ['location'], 'title': 'get_weatherArguments'}
Tool result content: [TextContent(type='text', text='9C, overcast', annotations=None, meta=None)]
```

`Client` here is the SDK's high-level convenience wrapper: give it a `StdioServerParameters` (launch a subprocess), a URL string (connect over HTTP), or an in-process `MCPServer` object, and it handles session setup, the `initialize`/`initialized` handshake, and request/response plumbing underneath `async with`. One naming detail worth flagging explicitly because it cost a debugging cycle while verifying this chapter: the wire format uses `inputSchema` (camelCase, MCP's own JSON-RPC convention), but the Python SDK's parsed object exposes it as `input_schema` (snake_case) — the SDK's internal models rename the field to match Python convention; the two refer to the exact same data.

### 4.3 What the Decorator Actually Generates: Type Hints to JSON Schema

`@mcp.tool()` is doing real work, not just registering a name. It inspects `get_weather`'s signature and docstring and derives, via Pydantic, a complete JSON Schema — automatically, with no schema written by hand. You can see exactly what it produced by asking the running server directly, bypassing the SDK client and reading the raw `tools/list` response:

```json
{
  "name": "get_weather",
  "description": "Get current weather information for a location.",
  "inputSchema": {
    "type": "object",
    "properties": { "location": { "title": "Location", "type": "string" } },
    "required": ["location"],
    "title": "get_weatherArguments"
  },
  "outputSchema": {
    "type": "object",
    "properties": { "result": { "title": "Result", "type": "string" } },
    "required": ["result"],
    "title": "get_weatherOutput"
  }
}
```

Three concrete transformations happened: the Python parameter `location: str` became a JSON Schema property of `"type": "string"`; the absence of a default value made it `"required"`; and the function's docstring ("Get current weather information for a location.") became the tool's `description` — the exact natural-language text the model will read when deciding whether this tool is relevant. Tool descriptions are not decoration; they're the model's only information about what a tool does. Less obviously: the `-> str` return-type annotation generated an `outputSchema` too, even though I never asked for one — the SDK infers it from the return type the same way it infers the input schema from parameters, wrapping a bare scalar return value in a synthetic `{"result": ...}` object shape, useful for a client that wants a typed result rather than parsing text out of a string.

## 5. The Wire Format: JSON-RPC 2.0

Both of MCP's standard transports carry the same underlying message format: **JSON-RPC 2.0**, a lightweight remote-procedure-call protocol predating MCP by over a decade. MCP adds no envelope of its own on top of it — every example in this chapter so far has, in fact, already been JSON-RPC.

### 5.1 Requests, Responses, and Notifications

Three message shapes, distinguished by the presence or absence of two fields:

| Message | Has `id`? | Has `method`? | Has `result`/`error`? | Expects a reply? |
|---|---|---|---|---|
| Request | Yes | Yes | No | Yes |
| Notification | No | Yes | No | No |
| Response | Yes (matches request) | No | Yes | — (it *is* the reply) |

A **request** asks the other side to do something and expects exactly one matching **response**, correlated by `id`. A **notification** is fire-and-forget — `notifications/initialized` is one; nobody replies to it, and the sender doesn't wait. A **response** carries either a `result` (success) or an `error` (failure, covered next) — never both.

### 5.2 A Full Annotated Trace

Here is a complete session, captured by hand-driving a `subprocess.Popen` running the weather server built above — writing each JSON-RPC message to its stdin and reading its stdout, with no client-library abstraction hiding what actually crossed the pipe:

```text
>>> {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "raw-wire-demo", "version": "0.1.0"}}}
<<< {"jsonrpc":"2.0","id":1,"result":{"capabilities":{"prompts":{"listChanged":false},"resources":{"listChanged":false,"subscribe":false},"tools":{"listChanged":false}},"protocolVersion":"2025-11-25","serverInfo":{"name":"demo-weather","version":""}}}
>>> {"jsonrpc": "2.0", "method": "notifications/initialized"}
>>> {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
<<< {"jsonrpc":"2.0","id":2,"result":{"tools":[{"description":"Get current weather information for a location.","inputSchema":{"properties":{"location":{"title":"Location","type":"string"}},"required":["location"],"type":"object","title":"get_weatherArguments"},"name":"get_weather","outputSchema":{"properties":{"result":{"title":"Result","type":"string"}},"required":["result"],"type":"object","title":"get_weatherOutput"}}]}}
>>> {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_weather", "arguments": {"location": "Zurich"}}}
<<< {"jsonrpc":"2.0","id":3,"result":{"content":[{"text":"9C, overcast","type":"text"}],"isError":false,"structuredContent":{"result":"9C, overcast"}}}
```

Walking through it, in order: line 1 is the `initialize` **request** (`id: 1`); line 2 is its matching response. Line 3 is the `initialized` **notification** — no `id`, and correspondingly, no response line follows it on the wire. Lines 4 and 6 are the `tools/list` and `tools/call` **requests** (`id: 2` and `id: 3` respectively), and lines 5 and 7 are their matching responses. `tools/call`'s response has `isError: false` and both an unstructured `content` array (a `TextContent` block, the thing the model actually reads) and a `structuredContent` object (the typed JSON matching the tool's declared output schema) — the server automatically populated both from the single string `get_weather` returned, which is exactly the "backward compatibility" behavior the tools specification requires: *"a tool that returns structured content SHOULD also return the serialized JSON in a TextContent block."*

### 5.3 Protocol Errors vs. Tool Execution Errors

MCP deliberately separates two failure channels that are easy to conflate:

**Protocol errors** are standard JSON-RPC errors — the request itself was malformed, or asked for something that doesn't exist:

```json
{"jsonrpc": "2.0", "id": 3, "error": {"code": -32602, "message": "Unknown tool: invalid_tool_name"}}
```

**Tool execution errors** are reported inside a *successful* JSON-RPC response, with `isError: true` — the request was well-formed, the tool *ran*, and the tool itself failed:

```json
{"jsonrpc": "2.0", "id": 4, "result": {"content": [{"type": "text", "text": "Invalid departure date: must be in the future."}], "isError": true}}
```

*(Source: [MCP specification, Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).)*

The distinction matters because a model can productively react to natural-language feedback about *why* its attempt failed — the same self-correction mechanism behind iterative agent debugging generally. "Invalid departure date: must be in the future" is something a model can read and correct — pick a different date, retry. A bare JSON-RPC protocol error like "Unknown tool" usually means the *client's* request construction was wrong, not something the model's next attempt can fix by trying different arguments. The spec states this directly: tool execution errors carry "actionable feedback that language models can use to self-correct and retry," while protocol errors "are less likely to result in successful recovery" — which is why a well-built client surfaces tool execution errors to the model as a matter of course, but may or may not bother surfacing raw protocol errors.

## 6. Transports: stdio and Streamable HTTP

A **transport** is how the JSON-RPC bytes described above physically move between client and server. MCP defines two standard ones.

### 6.1 stdio: Subprocess and Newline-Delimited JSON

In **stdio**, the client launches the server as a local subprocess (exactly what `StdioServerParameters(command=..., args=...)` does) and the two talk over the subprocess's standard streams: the server reads JSON-RPC messages from its `stdin` and writes them to its `stdout`, one complete JSON object per line, newlines forbidden *inside* a message. `stderr` is reserved for logging and explicitly not meant to signal errors — the spec states the client "SHOULD NOT assume `stderr` output indicates error conditions," since a server might just be writing debug logs there.

```mermaid
sequenceDiagram
    participant Client
    participant Server Process
    Client->>+Server Process: Launch subprocess
    loop Message Exchange
        Client->>Server Process: Write to stdin
        Server Process->>Client: Write to stdout
        Server Process--)Client: Optional logs on stderr
    end
    Client->>Server Process: Close stdin, terminate subprocess
```

This is the default transport for a locally-installed MCP server, and it's the one the spec recommends by default: *"Clients SHOULD support stdio whenever possible."* It requires no network exposure at all — the server process only exists for as long as the client keeps it running, and only the client that spawned it can talk to it.

### 6.2 Streamable HTTP: POST, GET, SSE, and Session Management

**Streamable HTTP** is the transport for a server that isn't a local subprocess — one running as an independent, possibly long-lived process serving multiple clients at once, reachable over a network. It replaced an earlier "HTTP+SSE" transport design (protocol version 2024-11-05); the current spec keeps a careful backward-compatibility path for clients that need to speak to older servers, but the mechanics below describe the current version.

The server exposes exactly **one HTTP endpoint** (e.g. `https://example.com/mcp`) that handles both methods:
- **POST**, for the client to send any JSON-RPC message. If the body is a request (expects a reply), the server responds either with a single `application/json` object, or by opening a `text/event-stream` (Server-Sent Events) stream that eventually carries the JSON-RPC response — the client must support both, since the server chooses per request.
- **GET**, for the client to optionally open a standing SSE stream so the *server* can push requests or notifications to the client without the client having POSTed anything first.

```mermaid
sequenceDiagram
    participant Client
    participant Server
    note over Client, Server: initialization
    Client->>+Server: POST InitializeRequest
    Server->>-Client: InitializeResponse<br/>MCP-Session-Id: 1868a90c...
    Client->>+Server: POST InitializedNotification<br/>MCP-Session-Id: 1868a90c...
    Server->>-Client: 202 Accepted
    note over Client, Server: client requests
    Client->>+Server: POST request<br/>MCP-Session-Id: 1868a90c...
    alt single HTTP response
        Server->>Client: response
    else server opens SSE stream
        loop while connection remains open
            Server-)Client: SSE messages from server
        end
        Server-)Client: SSE event: response
    end
    deactivate Server
```

*(Source: [MCP specification, Transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).)*

Three mechanics worth naming precisely, because they're exactly the kind of thing that's easy to gloss over as "just HTTP" when it isn't quite:

- **Session IDs.** The server may assign a cryptographically random `MCP-Session-Id` in the HTTP header of the `initialize` response. The client must then echo that header on every subsequent request. If the server later terminates the session, it responds `404 Not Found` to any request still carrying that ID, which tells the client to start over with a fresh `initialize`.
- **Resumability.** Because an SSE connection can drop (a proxy timeout, a flaky network), the server can attach a globally-unique `id` to each SSE event it sends. If the connection drops mid-stream, the client reconnects with a `GET` request carrying a `Last-Event-ID` header, and the server replays whatever it would have sent after that point on that specific stream — a sequencing cursor, not a full session replay.
- **Protocol version header.** Every HTTP request after `initialize` must carry `MCP-Protocol-Version: 2025-11-25` (the version negotiated during initialization), so the server can respond correctly even for clients that negotiated an older version in a prior session.

Security-wise, the spec is blunt about one specific risk: a server using Streamable HTTP **must** validate the `Origin` header on every request to prevent DNS-rebinding attacks (a malicious web page in the user's browser tricking their own browser into making requests to a local MCP server listening on `localhost`) — and a locally-run server **should** bind to `127.0.0.1` rather than `0.0.0.0` specifically to limit what can reach it at all.

### 6.3 Why JSON-RPC Over HTTP and SSE Instead of gRPC

You already know gRPC and Protocol Buffers from prior coursework, which makes this a useful comparison to make precisely rather than vaguely. Both JSON-RPC-over-HTTP and gRPC solve "structured request/response plus server-initiated streaming between two processes" — but they make opposite bets on the same three axes:

| | MCP (JSON-RPC + HTTP/SSE) | gRPC |
|---|---|---|
| Wire encoding | Text (JSON) | Binary (Protobuf) |
| Schema | Discovered at runtime (`tools/list`) | Compiled ahead of time (`.proto` + codegen) |
| Debuggability | Readable with `curl`, a browser, or a hand-written script with no library at all | Requires a gRPC-aware client/proxy to decode |
| Streaming model | SSE: server pushes text events over a long-lived HTTP response | Native HTTP/2 bidirectional streaming, binary-framed |
| Infra compatibility | Works through any standard HTTP proxy/load balancer | Needs HTTP/2 and gRPC-aware infrastructure end to end |

The deciding asymmetry is the schema row, and it follows directly from what MCP is actually trying to achieve. gRPC's entire value proposition depends on both sides sharing a compiled `.proto` contract *before* any connection happens — which is exactly backwards for MCP's actual use case: a host like Claude Code is supposed to be able to connect to an MCP server it has never seen before, discover its tools at runtime via `tools/list`, and use them immediately, with zero code generation or shared build artifacts. A protocol built around compile-time schemas would directly conflict with "servers should be extremely easy to build" and with the N+M integration promise this chapter opened with — if every new server required every client to regenerate stubs against its `.proto` file, you'd be most of the way back to bespoke integration work. JSON's verbosity and lack of compile-time type safety are real costs MCP accepts in exchange — but they buy exactly the properties MCP's design principles ask for: servers debuggable with a text editor and `curl`, discoverable without a build step, and transportable over whatever generic HTTP infrastructure already exists.

## 7. From Tool Definition to Real Call: Two Mechanical Paths

The MCP session itself — a client and a server talking JSON-RPC — is now covered in full. This section is the mechanical core of the whole chapter: once an MCP server has told a client "here is a tool named `get_weather` with this schema," how does that textual definition actually turn into the model emitting a call, and that call reaching the real function? There are two genuinely different mechanical answers, both of which Anthropic ships today.

### 7.1 Host-Managed Session: What Claude Code Does

This is the same tool-use loop already covered — the model emits a `tool_use` block, the harness executes it, the result returns as a `tool_result` — with one MCP-specific step added in the middle. When Claude Code connects to an MCP server (a GitHub server, a Postgres server — *not* its own built-in `Read`/`Edit`/`Bash`, which are plain client-executed tools that never touch MCP at all), the harness itself opens and owns the MCP session:

```mermaid
sequenceDiagram
    participant Model as Claude (Messages API)
    participant Harness as Claude Code (host + client)
    participant Server as MCP Server

    Harness->>Server: tools/list
    Server-->>Harness: [{name, description, inputSchema}, ...]
    Note over Harness: convert each MCP Tool into an<br/>Anthropic tools-array entry:<br/>inputSchema -> input_schema
    Harness->>Model: Messages API request, tools=[...]
    Model-->>Harness: content: [{type: "tool_use", name, input}]
    Harness->>Server: tools/call {name, arguments: input}
    Server-->>Harness: {content, isError}
    Harness->>Model: next request, tool_result block
```

The schema conversion in the middle is close to a direct copy, not a rewrite: an MCP `Tool` object's `name`, `description`, and `inputSchema` map almost one-to-one onto an entry in the Messages API's own `tools` array — the only mechanical change is the field name itself, `inputSchema` (camelCase, MCP's JSON-RPC convention) becoming `input_schema` (snake_case, Anthropic's Messages API convention). Everything else — the actual JSON Schema describing valid arguments — passes through unchanged. Anthropic's own SDK ships a helper, `async_mcp_tool`, that does exactly this conversion for you; the pattern (illustrative — this uses a live Anthropic API key and I did not execute it while writing this chapter, unlike the server/client code built earlier in this chapter, which I did run) looks like:

```python
# illustrative: connects to a live MCP server and a real Anthropic API key
from anthropic.lib.tools.mcp import async_mcp_tool
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

async def main() -> None:
    server_params = StdioServerParameters(command="mcp-server")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as mcp_client:
            await mcp_client.initialize()
            tools_result = await mcp_client.list_tools()
            runner = client.beta.messages.tool_runner(
                model="claude-opus-5-5", max_tokens=1024,
                messages=[{"role": "user", "content": "What tools do you have available?"}],
                tools=[async_mcp_tool(tool, mcp_client) for tool in tools_result.tools],
            )
            final_message = await runner.until_done()
```

*(Source: [Anthropic, MCP connector — client-side helpers](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector).)*

Once the model emits an ordinary `tool_use` block (nothing about the block itself is MCP-specific), the harness is the thing that remembers "this tool name came from my already-open MCP session with this server" and dispatches a `tools/call` on that session, then wraps the MCP result's `content` back into a standard Anthropic `tool_result` block for the next request. The model itself never knows MCP was involved at any point — as far as it can tell from the transcript, this was an ordinary tool call.

### 7.2 Provider-Managed Session: Anthropic's MCP Connector

The second path exists because "the harness itself opens and owns the MCP session" is work you can also hand off to Anthropic's own infrastructure. The **MCP connector** feature lets a single Messages API request name a remote MCP server directly, and Anthropic's servers do the `tools/list`/`tools/call` round trips themselves:

```json
{
  "model": "claude-opus-5-5",
  "max_tokens": 1000,
  "messages": [{"role": "user", "content": "What tools do you have available?"}],
  "mcp_servers": [
    {"type": "url", "url": "https://example-server.modelcontextprotocol.io/sse", "name": "example-mcp", "authorization_token": "YOUR_TOKEN"}
  ],
  "tools": [{"type": "mcp_toolset", "mcp_server_name": "example-mcp"}]
}
```

*(Source: [Anthropic, MCP connector](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector).)* Note the limitation this implies, stated directly in Anthropic's docs: *"The server must be publicly exposed through HTTP ... Local STDIO servers cannot be connected directly."* The host-managed approach above is the only option for a local stdio server; the connector only works for remote, network-reachable servers.

With this path, the response's content blocks are a different, MCP-specific pair — not the ordinary `tool_use`/`tool_result` used in the host-managed path above:

```json
{"type": "mcp_tool_use", "id": "mcptoolu_014Q35RayjACSWkSj4X2yov1", "name": "echo", "server_name": "example-mcp", "input": {"param1": "value1"}}
```
```json
{"type": "mcp_tool_result", "tool_use_id": "mcptoolu_014Q35RayjACSWkSj4X2yov1", "is_error": false, "content": [{"type": "text", "text": "Hello"}]}
```

*(Source: [Anthropic, MCP connector — response content types](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector).)* Two small details that reveal the architecture, if you compare this closely against the raw JSON-RPC wire trace shown earlier: the id prefix is `mcptoolu_` (not `toolu_`, the prefix an ordinary client-executed tool call gets), and the error field is `is_error` (snake_case, matching Anthropic's own API conventions) rather than the MCP wire format's `isError` (camelCase) — Anthropic's servers performed the actual `tools/call` against the MCP server on your behalf and then re-encoded the result into Anthropic's own content-block vocabulary before it ever reaches you.

### 7.3 Side by Side: Execution, Visibility, and Enforcement

| | 7.1 Host-managed (Claude Code) | 7.2 Provider-managed (MCP connector) |
|---|---|---|
| Who opens the MCP session | Your harness | Anthropic's infrastructure |
| Who calls `tools/list` / `tools/call` | Your harness | Anthropic's servers |
| Transport constraint | Any (stdio or HTTP) | Remote/HTTP only |
| Content block shape | Ordinary `tool_use` / `tool_result` | `mcp_tool_use` / `mcp_tool_result` |
| Who sees the intermediate network call | You (it's your process making it) | Not you — it happens inside Anthropic's infrastructure |

That last row is the one with real operational consequences. A `PreToolUse` permission hook in a host like Claude Code can inspect, deny, or ask for confirmation on a tool call precisely *because* the harness is the thing making the call — the enforcement point sits in your own process, in the loop, before anything happens. In the provider-managed path, by construction, your code is never in that loop at all: the tool call happens inside Anthropic's own infrastructure, and the first you see of it is the `mcp_tool_result` already sitting in the response. This isn't a flaw in the connector — some tools (Anthropic's own server-executed `web_search` or `code_execution`, for instance) are already legitimately executed outside your own process — but it is a real design choice with a real consequence: if your threat model requires a per-call, dynamic human-reviewable gate (a `PreToolUse` hook deciding case by case), that gate has to live in the host-managed architecture above — the connector only offers the coarser, static control of the `mcp_toolset`'s `enabled`/`defer_loading` allowlist and denylist decided up front, not a per-invocation review.

## 8. Resources and Prompts in Depth

Tools are **model-controlled** — the model decides when to call one, based on its description, exactly as traced above. Resources and prompts are different primitives entirely, governed by different interaction models, and MCP is explicit that this is a deliberate three-way split, not an oversight.

### 8.1 Resources: List, Read, Templates, Subscriptions

A **resource** is data the server makes available — a file, a database schema, an API response — each identified by a URI. Discovery and reading are two separate requests:

```json
{"jsonrpc": "2.0", "id": 1, "method": "resources/list", "params": {}}
```
```json
{"jsonrpc": "2.0", "id": 1, "result": {"resources": [{"uri": "file:///project/src/main.rs", "name": "main.rs", "mimeType": "text/x-rust"}]}}
```
```json
{"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {"uri": "file:///project/src/main.rs"}}
```
```json
{"jsonrpc": "2.0", "id": 2, "result": {"contents": [{"uri": "file:///project/src/main.rs", "mimeType": "text/x-rust", "text": "fn main() {\n    println!(\"Hello world!\");\n}"}]}}
```

*(Source: [MCP specification, Resources](https://modelcontextprotocol.io/specification/2025-11-25/server/resources).)* Resource content is either `text` (as above) or, for binary data, a base64-encoded `blob` field with a `mimeType`. A server can also expose **resource templates** — parameterized URIs like `file:///{path}`, discovered via `resources/templates/list` — so a client can construct a valid resource URI for an argument it chooses, rather than needing every possible resource pre-enumerated. Finally, a client that declared the `subscribe` sub-capability during initialization can send `resources/subscribe` for a specific URI and receive a `notifications/resources/updated` push whenever that resource's contents change — useful for, say, a file the server is actively watching on disk.

### 8.2 Prompts: List, Get, Arguments, and Message Expansion

A **prompt** is a reusable, parameterized template that expands into one or more actual messages. Discovery works the same two-step shape as resources:

```json
{"jsonrpc": "2.0", "id": 1, "method": "prompts/get", "params": {"name": "code_review", "arguments": {"code": "def hello():\n    print('world')"}}}
```
```json
{"jsonrpc": "2.0", "id": 1, "result": {"description": "Code review prompt", "messages": [{"role": "user", "content": {"type": "text", "text": "Please review this Python code:\ndef hello():\n    print('world')"}}]}}
```

*(Source: [MCP specification, Prompts](https://modelcontextprotocol.io/specification/2025-11-25/server/prompts).)* The server did the substitution itself — the client sent a prompt name and an argument, and got back fully-formed `PromptMessage` objects with the `role`/`content` shape ready to append directly to a conversation. This is a server-side templating mechanism, not a client-side string-formatting convenience: the server controls the exact wording, and a server can change its prompt's phrasing without any client needing to update.

### 8.3 Three Interaction Models, Not One

The specification assigns each primitive a distinct, named interaction model, and the distinction is about *who decides when the primitive gets used*:

| Primitive | Interaction model | Who decides to invoke it |
|---|---|---|
| Tools | **Model-controlled** | The model, based on the tool's description and the task at hand |
| Resources | **Application-driven** | The host application — via a UI picker, a search, or an automatic-inclusion heuristic it implements |
| Prompts | **User-controlled** | The human user, typically by explicitly invoking something like a slash command |

This is not a technicality. A tool exists specifically so the model can decide, autonomously, mid-task, that it needs one — exactly the reasoning-and-acting autonomy that makes an agent dynamic rather than a fixed pipeline, and MCP deliberately gives tools that autonomy while withholding it from the other two primitives. A resource is explicitly *not* supposed to be something the model requests by name through a tool-like mechanism by default — the host decides what context to aggregate, though a host is always free to additionally expose "fetch this resource" as a tool if it wants model-driven access. A prompt is explicitly meant to be something a human reaches for on purpose (the spec's own example is literally a slash command), not something a model silently expands into the conversation on its own initiative.

## 9. Production Considerations and Trade-offs

### 9.1 The Context Cost of Tool Discovery at Scale

Everything in an agent's context — the system prompt, every prior turn, every tool schema — gets resent in full on every single request; that's the basic growth mechanic any context budget has to reckon with. Tool schemas from `tools/list` are no exception, and the cost compounds across *servers*, not just across turns. Suppose a Claude Code session is connected to 5 MCP servers, each exposing roughly 8 tools, each tool's full JSON Schema definition (name, description, `inputSchema`) averaging around 150 tokens once serialized:

$$
\text{schema tokens per turn} \approx 5 \times 8 \times 150 = 6{,}000 \text{ tokens}
$$

Unlike a growing conversation transcript, which gets larger turn by turn, this 6,000-token cost doesn't grow with turn count — it's a flat tax paid on *every single request* for the life of the session, because the full `tools` array is sent fresh each time regardless of how long the conversation has gotten. Layered on top of a separate worked example of an 8-turn agentic task costing roughly 74,400 tokens from transcript growth alone, these 5 connected servers add roughly:

$$
8 \text{ turns} \times 6{,}000 \text{ tokens/turn} = 48{,}000 \text{ additional tokens}
$$

— a roughly 65% increase over that same task's original 74,400-token cost, purely from schema injection, before a single one of those MCP tools was ever actually called. This is not a hypothetical: Claude Code users have reported exactly this class of problem in practice — the `/context` command's accounting folds MCP tool-schema cost into a generic "Messages" bucket rather than attributing it per connected server, making it hard to audit which server is actually responsible for the budget consumed (tracked publicly as [anthropics/claude-code#50061](https://github.com/anthropics/claude-code/issues/50061)). Anthropic's own mitigation, available through the MCP connector and conceptually applicable to the host-managed path as well, is `defer_loading`: a tool's full schema is withheld from the model's context until the model specifically searches for and needs it, via a dedicated "Tool search tool" — trading a small amount of extra latency (one more round trip to look up a schema on demand) for not paying the fixed per-turn tax on every tool you've connected but aren't currently using.

### 9.2 Session Resumability vs. stdio's Simplicity

Streamable HTTP's resumability mechanism (`Last-Event-ID`, session IDs) exists because a remote HTTP connection can drop for reasons entirely outside either side's control — a proxy timeout, a mobile network handoff, a load balancer rotating connections. stdio has no equivalent failure mode to resume from in the first place: the "connection" is just a subprocess's pipes, and if it dies, there is no partial state to recover — the client simply restarts the subprocess and re-initializes from scratch. This is a real trade-off, not a strict ordering of "better" and "worse": stdio buys simplicity and the complete absence of network-layer failure modes, at the cost of being inherently single-machine; Streamable HTTP buys the ability to run a server once and serve many remote clients, at the cost of needing that same resumability machinery to handle the failure modes that come bundled with "it's now a network service." A production system with many users talking to one shared tool server (say, a company-wide internal API) has no choice but to accept HTTP's complexity, because stdio's one-subprocess-per-client model doesn't scale to that shape at all; a single developer's local Claude Code session talking to a locally-installed Git tool has no reason to accept HTTP's complexity, because there's only ever one client and one machine involved.

### 9.3 Explicitly Out of Scope

This chapter deliberately did not cover MCP's **authorization** model — OAuth 2.1 for remote servers, how an `authorization_token` is actually obtained and refreshed (the earlier connector example used one without explaining where it comes from), the **confused-deputy problem** (a malicious server tricking a client into misusing its own legitimate credentials against a third party), or risks specific to tool descriptions themselves being untrusted text — including the general warning that tool descriptions and annotations must be treated as untrusted content unless the server itself is trusted, and the possibility of a server's tool description containing content crafted to manipulate the model reading it, sometimes called tool-description or prompt injection. These are substantial, security-specific topics in their own right, not an afterthought to this chapter's protocol-mechanics focus, and are left for a future chapter rather than compressed into a closing paragraph here.

## Key Takeaways
- MCP standardizes the wire protocol, session lifecycle, and three primitives (tools, resources, prompts) between a client and a server — it does not replace the underlying function-calling mechanism (a JSON Schema plus a `tool_use` block) that already existed before MCP, and it does not standardize host-side policy decisions like permissions or consent.
- The host-client-server architecture's defining property is session isolation: each client maintains exactly one 1:1 session per server, and a server can see neither the full conversation nor any other connected server's traffic — a genuine security boundary enforced by the host, not a convenience.
- Every MCP session goes through the same lifecycle — `initialize` request/response (capability negotiation), an `initialized` notification, then operation strictly bounded by whatever capabilities were actually negotiated, then transport-specific shutdown.
- The current Python SDK (v2.3.0) exposes a decorator-based server (`MCPServer`, successor to the now-renamed `FastMCP`) that auto-derives both `inputSchema` and `outputSchema` from a function's type hints and docstring via Pydantic — verified by running a real server and reading its actual `tools/list` response.
- Every MCP message is JSON-RPC 2.0: a request (has `id`, expects a response), a notification (no `id`, no response), or a response (`result` or `error`, never both) — verified here with a hand-captured, no-library wire trace rather than copied from documentation.
- MCP defines two standard transports — stdio (subprocess, newline-delimited JSON, local-only) and Streamable HTTP (POST/GET with optional SSE, session IDs, `Last-Event-ID` resumability, remote-capable) — and deliberately chose JSON-RPC-over-these instead of gRPC specifically because gRPC's compile-time `.proto` contracts conflict with MCP's goal of runtime-discoverable tools between parties that have never met before.
- A tool definition becomes a real call via one of two distinct mechanical paths: a host-managed session (Claude Code converts `inputSchema` to `input_schema` and dispatches `tools/call` itself, producing ordinary `tool_use`/`tool_result` blocks) or a provider-managed session (Anthropic's MCP connector performs the round trip inside its own infrastructure, producing distinct `mcp_tool_use`/`mcp_tool_result` blocks) — and only the first path leaves room for a host-side permission hook to intercept the call before it happens.
- Tools, resources, and prompts have three deliberately different interaction models (model-controlled, application-driven, user-controlled respectively) governing who decides to invoke each one, not just three different wire formats.
- Tool-schema injection is a flat per-turn token cost that scales with the number of connected servers, not with conversation length — a real, measured production problem that Anthropic's `defer_loading`/Tool Search mechanism exists specifically to mitigate.

## References
- Model Context Protocol. *Architecture*. https://modelcontextprotocol.io/specification/2025-11-25/architecture
- Model Context Protocol. *Lifecycle*. https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle
- Model Context Protocol. *Transports*. https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
- Model Context Protocol. *Tools*. https://modelcontextprotocol.io/specification/2025-11-25/server/tools
- Model Context Protocol. *Resources*. https://modelcontextprotocol.io/specification/2025-11-25/server/resources
- Model Context Protocol. *Prompts*. https://modelcontextprotocol.io/specification/2025-11-25/server/prompts
- Anthropic. *MCP connector*. https://platform.claude.com/docs/en/agents-and-tools/mcp-connector
- `mcp` Python package, version 2.3.0 (installed and inspected directly: `pip show mcp`, `python3 -c "import mcp; ..."`, and the `ModuleNotFoundError` migration message for `mcp.server.fastmcp`).
- GitHub. *`/context` under-reports MCP tool schema token consumption*, anthropics/claude-code#50061. https://github.com/anthropics/claude-code/issues/50061
