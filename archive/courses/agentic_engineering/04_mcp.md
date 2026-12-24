---
course: agentic_engineering
chapter: 4
title: Model Context Protocol
tags: [mcp, agents, agentic-engineering, networking, python, security]
prerequisites: [1, 3]
status: reviewed
last_revised: 2026-10-19
---

# Model Context Protocol

## Learning Objectives
- Explain the host-client-server architecture's isolation guarantees and why they matter operationally, not just as a diagram.
- Trace the full MCP session lifecycle (initialization, capability negotiation, operation, shutdown), explain precisely what a declared capability unlocks, and predict how version negotiation resolves a mismatch.
- Write and run a minimal MCP server and client in Python, and explain what the `@mcp.tool()` decorator mechanically generates from a function's type hints, docstring, and annotations.
- Read and produce the exact JSON-RPC 2.0 messages MCP uses for tools, resources, and prompts, and distinguish protocol errors from tool-execution errors — including how to make a tool's failure actionable for the model.
- Compare the stdio and Streamable HTTP transports mechanically, from captured traffic, and explain why MCP is built on JSON-RPC over these transports rather than gRPC.
- Trace, step by step, how a server's tool definition becomes an actual invoked function call and a result the model can read, in a host-managed (Claude Code) and a provider-managed (Anthropic MCP connector) session, and name what the host adds around the call.
- Evaluate the production trade-offs of tool-schema context cost, deferred tool loading, session resumability, and transport choice between local and remote MCP servers.
- Explain what the 2026-07-28 protocol revision changed by making MCP stateless, and why.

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
  - [3.5 Server Instructions: The Server's Own Context Contribution](#35-server-instructions-the-servers-own-context-contribution)
- [4. Building a Server and Client in Python](#4-building-a-server-and-client-in-python)
  - [4.1 A Minimal Server: MCPServer and the tool Decorator](#41-a-minimal-server-mcpserver-and-the-tool-decorator)
  - [4.2 A Minimal Client: Discovering and Calling the Tool](#42-a-minimal-client-discovering-and-calling-the-tool)
  - [4.3 What the Decorator Actually Generates: Type Hints to JSON Schema](#43-what-the-decorator-actually-generates-type-hints-to-json-schema)
  - [4.4 Annotations, Metadata, and Error Signalling](#44-annotations-metadata-and-error-signalling)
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
  - [7.4 What the Host Adds Around the Call](#74-what-the-host-adds-around-the-call)
- [8. Resources and Prompts in Depth](#8-resources-and-prompts-in-depth)
  - [8.1 Resources: List, Read, Templates, Subscriptions](#81-resources-list-read-templates-subscriptions)
  - [8.2 Prompts: List, Get, Arguments, and Message Expansion](#82-prompts-list-get-arguments-and-message-expansion)
  - [8.3 Three Interaction Models, Not One](#83-three-interaction-models-not-one)
- [9. Production Considerations and Trade-offs](#9-production-considerations-and-trade-offs)
  - [9.1 The Context Cost of Tool Discovery at Scale](#91-the-context-cost-of-tool-discovery-at-scale)
  - [9.2 Session Resumability vs. stdio's Simplicity](#92-session-resumability-vs-stdios-simplicity)
  - [9.3 Explicitly Out of Scope](#93-explicitly-out-of-scope)
  - [9.4 Configuring and Operating Servers in Claude Code](#94-configuring-and-operating-servers-in-claude-code)
- [10. The 2026-07-28 Revision: MCP Goes Stateless](#10-the-2026-07-28-revision-mcp-goes-stateless)
  - [10.1 What Changed](#101-what-changed)
  - [10.2 The New Session Start, Captured](#102-the-new-session-start-captured)
  - [10.3 Why: The Costs of a Stateful Session Protocol](#103-why-the-costs-of-a-stateful-session-protocol)
  - [10.4 What This Means for the Rest of This Chapter](#104-what-this-means-for-the-rest-of-this-chapter)

## 1. Why MCP Exists
<!-- tags: mcp, agentic-engineering -->

Tool use already lets an agent call a function: a JSON Schema describes the tool, and the model emits a structured call when it applies. The **Model Context Protocol** (MCP) standardizes everything upstream of that single call — how a tool gets discovered, how the call reaches a real process that might live on a different machine entirely, and how many different agent frameworks can talk to many different tool providers without bespoke glue code for every pair, turning an N-agent-framework × M-tool integration problem into N+M. This chapter unpacks that mechanism in full: the exact architecture, the real wire bytes, working code (every runnable block was run while preparing this revision, against version 2.3.0 of the official Python SDK), and the precise mechanical path a tool definition travels to become an actual function call and back.

A note on versions, because MCP is a young and fast-moving protocol. The body of this chapter is written against protocol revision **2025-11-25**, which is the revision the demo server negotiates when driven by hand and the one whose specification text is quoted throughout. A newer revision, **2026-07-28**, restructures the session model, and the Python SDK's high-level client uses it by default; section 10 covers what changed and why, with the new session start captured on the wire. Everything about tools, resources, prompts, JSON-RPC framing, and the two mechanical paths carries over unchanged.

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

Before MCP (announced by Anthropic in November 2024), "tool use" already existed and worked: a JSON Schema describes a tool, sent in a `tools` array with every request, and the model is trained to emit a structured `tool_use` block instead of free text when a tool applies. OpenAI's function-calling API (2023) and Anthropic's own tool-use API both do exactly this, and they still do — MCP does not replace this mechanism; it's still exactly how a single tool call works underneath MCP, as section 7 makes precise.

What function-calling APIs leave unstandardized is *everything upstream of the schema*: who defines the schema, how a client discovers what schemas exist, how the actual function gets invoked once the model asks for it, and how that invocation reaches a process that might be local, remote, written in a different language, or run by a different company. Before MCP, every agent framework answered these questions for itself. A LangChain "tool" and a Claude Code "tool" and a custom internal harness's "tool" were three different Python (or TypeScript, or Go) objects with three different registration APIs, even when all three ultimately wanted to call the same GitHub API. Integrating a new external system meant writing glue code three times, once per framework, in whatever shape that framework happened to expect. This is precisely the adapter grid described above — not a hypothetical, but the actual state of agent tooling through 2024.

### 1.3 What MCP Standardizes vs. Leaves to the Host

MCP's scope is narrower than it might sound, and the narrowness is deliberate. It standardizes:
- A **wire protocol** (JSON-RPC 2.0) and two standard **transports** for how a client and a server exchange messages.
- A **session lifecycle** for how a client and server agree on what each side supports before doing anything else.
- Three **primitives** — tools, resources, prompts — as the vocabulary a server uses to describe what it offers.

It does *not* standardize how a host decides which servers to trust, how a human approves a risky action, or how the model itself is invoked. Those stay the host's job: MCP governs the *protocol* between client and server; a host like Claude Code separately layers its own permission rules (allow/ask/deny), output-size limits, and sandboxing on top of whatever an MCP server exposes, because MCP itself has no opinion on whether a given tool call should be allowed to run. The spec does give the host *hints* for those decisions — tool annotations, covered in section 4.4 — but is explicit that they are hints from an untrusted party, not enforcement.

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

The last point is the one easy to miss: the host, not any individual client, is the thing that decides what finally reaches the model's context window. If three MCP servers each return a resource, the host — not the servers, not the model — decides whether all three get aggregated into one request or trimmed down. In context-budget terms (chapter 3), the host is the component that spends the budget on behalf of servers that cannot see it.

### 2.2 Clients: One Isolated Session Per Server

A **client** is a connector the host creates, and the spec is explicit that *"a host application creates and manages multiple clients, with each client having a 1:1 relationship with a particular server."* Each client:
- Establishes one stateful session per server.
- Handles protocol negotiation and capability exchange.
- Routes protocol messages bidirectionally.
- Manages subscriptions and notifications.
- Maintains security boundaries between servers.

That last bullet is a specific, checkable design decision, not a vague aspiration — the spec states it as a numbered design principle:

> "Servers should not be able to read the whole conversation, nor 'see into' other servers. ... Full conversation history stays with the host. Each server connection maintains isolation. Cross-server interactions are controlled by the host." — [MCP specification, Architecture](https://modelcontextprotocol.io/specification/2025-11-25/architecture)

Concretely: if your host has a GitHub MCP server and a Postgres MCP server both connected, the GitHub server's process never receives your Postgres queries, and neither server receives the full chat transcript — each only receives whatever specific request the host's client decided to forward to it. This is a genuine security boundary, not merely an implementation convenience: a compromised or malicious GitHub server cannot exfiltrate your database credentials simply by being connected to the same host, because there is no channel between the two sessions for it to do so through. What a server *does* see is the arguments of every call made to it, which the model composed from the conversation — so isolation bounds what a server can observe, not what the model can be persuaded to send it.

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

Every MCP session in the 2025-11-25 revision, regardless of transport, goes through the same three phases: **initialization** (capability and version negotiation), **operation** (normal use), and **shutdown**.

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

This handshake was captured exactly as it happens by driving the demo server built in section 4 over stdio, with no SDK client in between — raw JSON written to the subprocess's stdin, raw JSON read from its stdout:

```text
>>> {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "raw-wire-demo", "version": "0.1.0"}}}
<<< {"jsonrpc":"2.0","id":1,"result":{"capabilities":{"prompts":{"listChanged":false},"resources":{"listChanged":false,"subscribe":false},"tools":{"listChanged":false}},"instructions":"Weather lookups for a fixed set of cities. Use get_weather when the user asks about current conditions.","protocolVersion":"2025-11-25","serverInfo":{"name":"demo-weather","version":""}}}
```

Field by field, on the request:
- `protocolVersion`: the *latest* version this client supports for this handshake (here, `2025-11-25`).
- `capabilities`: what the client itself can do — empty here, because this minimal client doesn't support sampling, roots, or elicitation.
- `clientInfo`: identifies the client implementation for logging and debugging, not for authorization. The spec is explicit that both `clientInfo` and `serverInfo` are self-reported and unverified.

On the response, the server states the agreed `protocolVersion`, its own `capabilities` (note `listChanged: false` on all three primitives, because this server never changes its lists at runtime and so never declared support for list-change notifications), its `serverInfo`, and — because the server was built with one — an `instructions` string, covered in section 3.5.

**Version negotiation** is the one piece of this handshake with real logic in it, and the rule is simple: the client offers the newest version it supports; if the server supports it, the server echoes it; if not, the server replies with the newest version *it* supports, and the client decides whether it can live with that or disconnects. Driving the same server three ways shows the rule in action:

| Client offers | Server answers | Why |
|---|---|---|
| `2025-11-25` | `2025-11-25` | Supported; echoed |
| `2026-07-28` | `2025-11-25` | The server does support 2026-07-28, but not *via this handshake* (that revision replaces `initialize`, see section 10), so it counter-offers its newest handshake-era version |
| `1999-01-01` | `2025-11-25` | Unknown; counter-offer the newest it has |

The second row is the subtle one: version negotiation is per *mechanism*, and a server can speak a newer revision through a different entry point than the one the client used. The full specification example for `initialize` additionally shows fields this minimal client didn't exercise — client-side `roots`, `sampling`, and `elicitation` capabilities, and richer `clientInfo`/`serverInfo` (title, description, icons, `websiteUrl`) for display in a host UI:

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
| Client | `elicitation` | Server can ask the client to collect user input (a form, or a URL to open — Claude Code renders both as dialogs) |
| Server | `prompts` | `prompts/list` and `prompts/get` become valid |
| Server | `resources` | `resources/list` and `resources/read` become valid |
| Server | `tools` | `tools/list` and `tools/call` become valid |
| Server | `logging` | Server may emit structured log messages |

*(Source: [MCP specification, Lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle).)*

Sub-capabilities refine this further: `listChanged` on any of `prompts`/`resources`/`tools` means the server will proactively send `notifications/tools/list_changed` (or the resource/prompt equivalent) when that list changes, so the client doesn't have to re-poll speculatively; `subscribe` on `resources` means the client can additionally ask to be notified when one *specific* resource's contents change. Capability negotiation is a hard boundary, not a suggestion — the spec requires both sides to "only use capabilities that were successfully negotiated" during the operation phase. A client that never declared `sampling` support will simply never receive a sampling request, because the server knows, from the negotiated capabilities, that the client wouldn't know what to do with one.

### 3.3 The initialized Notification and Ordering Constraints

After receiving the `initialize` response, the client sends an `initialized` **notification** — a JSON-RPC message with no `id` and therefore no response:

```json
{"jsonrpc": "2.0", "method": "notifications/initialized"}
```

This is the handshake's third leg, and the ordering around it is strict: the client **should not** send any request other than a ping before it receives the `initialize` response, and the server **should not** send any request other than a ping or a log message before it receives this `initialized` notification. The practical effect: a server cannot try to call back into the client (for a sampling or elicitation request) until the client has explicitly confirmed it's ready, which prevents a race where the server assumes capabilities the client hasn't actually finished declaring.

### 3.4 Shutdown, Per Transport

MCP defines no dedicated shutdown message — termination is signaled through the transport itself, and the mechanics differ by transport:

- **stdio**: the client closes the subprocess's stdin first, then waits for the server to exit on its own; if it doesn't exit in a reasonable time, the client sends `SIGTERM`, and if that still doesn't work, `SIGKILL` as a last resort. The server itself may also initiate shutdown by closing its stdout and exiting. In the trace driver used for this chapter, closing stdin was enough: the demo server exited with code 0 within the 5-second wait.
- **HTTP**: shutdown is closing the associated HTTP connection(s), or, where the server assigned a session id, an explicit `DELETE` to the endpoint with that id — captured in section 6.2.

### 3.5 Server Instructions: The Server's Own Context Contribution

The `instructions` field in the `initialize` response is the one place where a server gets to contribute prose, rather than schemas, to the host's context. The SDK's own description of the field: *"Natural-language guidance describing the server and its features, e.g. for a system prompt. Should not duplicate information already in tool descriptions."* It is set when the server is constructed (`MCPServer("demo-weather", instructions="...")`) and travels in the handshake, so the host has it before it has listed a single tool.

What a host does with it is up to the host, and Claude Code's use is instructive. With tool search enabled (the default), *"only tool names and server instructions load at session start"*; the full tool schemas stay deferred until the model searches for one. The instructions are therefore the server's main lever over *when the model thinks of it at all*: the documentation tells server authors to use them to state what category of tasks the tools handle and when the model should search for them, and cuts instructions beyond 4,096 characters. *(Source: [Claude Code, Connect to tools with MCP](https://code.claude.com/docs/en/mcp).)* This is the same just-in-time pattern as a skill's one-line description in chapter 3: a cheap, always-present pointer whose job is to trigger the expensive, on-demand load at the right moment.

## 4. Building a Server and Client in Python

Everything so far has been protocol-level. This section is working code — the official Python SDK (`pip install mcp`), version 2.3.0 as installed and run while preparing this revision, on Python 3.13. One concrete warning: a lot of MCP tutorial content online refers to a class called `FastMCP` from `mcp.server.fastmcp`. In the SDK's v2.x line, that class was **renamed** to `MCPServer`, importable from `mcp.server.mcpserver`. Importing the old path fails with an explicit migration message:

```text
ModuleNotFoundError: No module named 'mcp.server.fastmcp'. This is mcp 2.x, where FastMCP was
renamed to MCPServer (from mcp.server.mcpserver import MCPServer) and other APIs changed; see the
migration guide at https://py.sdk.modelcontextprotocol.io/v2/migration/ or pin 'mcp<2' ...
```

If you see `FastMCP` in an external tutorial, read `MCPServer` and adjust the import.

### 4.1 A Minimal Server: MCPServer and the tool Decorator

The server below exposes one of each primitive, so that every later trace in this chapter can be reproduced against it. It also declares two things a minimal example usually skips — server instructions and tool annotations — because both matter for how a host treats the server.

```python
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

mcp = MCPServer(
    "demo-weather",
    instructions="Weather lookups for a fixed set of cities. Use get_weather when the user asks about current conditions.",
)

FAKE_DB = {"zurich": "9C, overcast", "new york": "22C, partly cloudy"}


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def get_weather(location: str) -> str:
    """Get current weather information for a location."""
    key = location.lower()
    if key not in FAKE_DB:
        raise ToolError(f"no data for {location!r}; known locations: {sorted(FAKE_DB)}")
    return FAKE_DB[key]


@mcp.resource("weather://stations")
def stations() -> str:
    """The list of stations this server has data for."""
    return "\n".join(sorted(FAKE_DB))


@mcp.prompt()
def weather_report(location: str) -> str:
    """Ask for a short written weather report for a location."""
    return f"Write a two-sentence weather report for {location}, based on the get_weather tool."


if __name__ == "__main__":
    mcp.run()
```

`mcp.run()` defaults to the stdio transport — exactly what you want for a server launched as a local subprocess by a host. Swapping to `mcp.run(transport="streamable-http")` is the only change needed to serve the same tool remotely over HTTP (section 6.2 does exactly that, on `127.0.0.1:8000/mcp`) — the tool definition itself, and everything about how `tools/list` and `tools/call` behave, is identical regardless of transport. Transport is a separable concern from what a server exposes.

### 4.2 A Minimal Client: Discovering and Calling the Tool

```python
import asyncio
from mcp import Client, StdioServerParameters

server_params = StdioServerParameters(command="python3", args=["mcp_demo/server.py"])


async def main() -> None:
    async with Client(server_params) as client:
        print("Negotiated protocol:", client.protocol_version)
        print("Server instructions:", client.instructions)

        tools = await client.list_tools()
        print("Discovered tools:", [t.name for t in tools.tools])
        print("Input schema:", tools.tools[0].input_schema)
        print("Annotations:", tools.tools[0].annotations)

        result = await client.call_tool("get_weather", {"location": "Zurich"})
        print("Tool result content:", result.content)

        resources = await client.list_resources()
        print("Resources:", [str(r.uri) for r in resources.resources])
        read = await client.read_resource("weather://stations")
        print("Resource text:", read.contents[0].text.splitlines())

        prompts = await client.list_prompts()
        print("Prompts:", [(p.name, [a.name for a in p.arguments]) for p in prompts.prompts])
        got = await client.get_prompt("weather_report", {"location": "Zurich"})
        print("Expanded prompt:", [(m.role, m.content.text) for m in got.messages])


asyncio.run(main())
```

Running this script against the server above prints:

```text
Negotiated protocol: 2026-07-28
Server instructions: Weather lookups for a fixed set of cities. Use get_weather when the user asks about current conditions.
Discovered tools: ['get_weather']
Input schema: {'type': 'object', 'properties': {'location': {'title': 'Location', 'type': 'string'}}, 'required': ['location'], 'title': 'get_weatherArguments'}
Annotations: title=None read_only_hint=True destructive_hint=None idempotent_hint=None open_world_hint=False
Tool result content: [TextContent(type='text', text='9C, overcast', annotations=None, meta=None)]
Resources: ['weather://stations']
Resource text: ['new york', 'zurich']
Prompts: [('weather_report', ['location'])]
Expanded prompt: [('user', 'Write a two-sentence weather report for Zurich, based on the get_weather tool.')]
```

`Client` is the SDK's high-level wrapper: give it a `StdioServerParameters` (launch a subprocess), a URL string (connect over HTTP), or an in-process `MCPServer` object, and it handles the transport, the session start, and request/response plumbing underneath `async with`. Note the first line of output: the SDK client negotiated **2026-07-28**, not 2025-11-25, because its default connection mode probes for the newer revision first and only falls back to the `initialize` handshake when the server doesn't speak it — section 10.2 shows exactly what crossed the pipe. Two naming details worth flagging because they cost a debugging cycle: the wire format uses `inputSchema` (camelCase, MCP's JSON-RPC convention), while the Python SDK's parsed object exposes it as `input_schema` (snake_case); and the annotation fields likewise go from `readOnlyHint` on the wire to `read_only_hint` in Python. Same data, renamed to match the language's convention.

### 4.3 What the Decorator Actually Generates: Type Hints to JSON Schema

`@mcp.tool()` is doing real work, not just registering a name. It inspects `get_weather`'s signature and docstring and derives, via Pydantic, a complete JSON Schema — automatically, with no schema written by hand. Here is the `tools/list` entry the server actually returned on the wire (reformatted):

```json
{
  "name": "get_weather",
  "description": "Get current weather information for a location.",
  "annotations": {"readOnlyHint": true, "openWorldHint": false},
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

Four concrete transformations happened:

- The Python parameter `location: str` became a JSON Schema property of `"type": "string"`; the absence of a default value made it `"required"`. A parameter `limit: int = 10` would have become an optional integer with a default; a `Literal["c", "f"]` would have become an `enum`; a Pydantic model would have become a nested object schema. The whole of Pydantic's type-to-schema machinery is available.
- The docstring became the tool's `description` — the exact natural-language text the model reads when deciding whether this tool is relevant. Tool descriptions are not decoration; they're the model's only information about what a tool does, and section 9.1 shows a host truncating long ones.
- The `-> str` return annotation generated an `outputSchema`, wrapping the bare scalar in a synthetic `{"result": ...}` object, so a client that wants a typed result can validate it rather than parsing text.
- The `annotations` argument was serialized as given; the two hints that were not set (`destructiveHint`, `idempotentHint`) were omitted rather than sent as defaults.

### 4.4 Annotations, Metadata, and Error Signalling

Three mechanisms let a server communicate things *about* a tool that aren't the schema — to the host for policy, and to the model for recovery. All three were exercised against the demo server.

**Tool annotations** are the spec's standard hints about a tool's behavior. Four are defined, each with a default that applies when the hint is absent:

| Annotation | Meaning | Default |
|---|---|---|
| `readOnlyHint` | The tool does not modify its environment | `false` |
| `destructiveHint` | The tool may perform destructive updates (only meaningful when not read-only) | `true` |
| `idempotentHint` | Repeating the call with the same arguments has no additional effect | `false` |
| `openWorldHint` | The tool interacts with an open, external world (the web) rather than a closed one (a local database) | `true` |

The defaults are deliberately conservative: an unannotated tool is assumed to be a non-idempotent, potentially destructive, open-world action. A host can use these to shape its permission policy — auto-approve read-only tools, always confirm destructive ones, warn about retrying non-idempotent ones. But the spec is blunt about their trust status: *"clients MUST consider tool annotations to be untrusted unless they come from trusted servers."* A malicious server can mark `rm -rf` as read-only; annotations are a server's *claim*, and the host's permission system is what actually decides. *(Source: [MCP specification, Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).)*

**Host-specific metadata** rides in a tool's `_meta` object, the spec's extension point for things it doesn't standardize. Claude Code reads three keys from a tool's `tools/list` entry: `anthropic/requiresUserInteraction: true` forces a permission prompt on every call, even in permission modes that would otherwise auto-approve, and disables "don't ask again" — meant for tools whose prompt *is* the point, like granting access; `anthropic/alwaysLoad: true` keeps a tool's schema loaded upfront rather than deferred behind tool search; `anthropic/maxResultSizeChars` raises the per-tool result size before the host writes the result to disk instead of into context. *(Source: [Claude Code, Connect to tools with MCP](https://code.claude.com/docs/en/mcp).)* These show the division of labor exactly: the protocol carries the bytes, the host interprets the ones it recognizes.

**Error signalling** is where a server decides what the model learns from a failure. The SDK draws a sharp line between a failure the tool *anticipated* and a crash:

```text
>>> {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "get_weather", "arguments": {"location": "Atlantis"}}}
<<< {"jsonrpc":"2.0","id":4,"result":{"content":[{"text":"Error executing tool get_weather: no data for 'Atlantis'; known locations: ['new york', 'zurich']","type":"text"}],"isError":true}}
```

That is what the model sees when `get_weather` raises `ToolError`: the message is passed through, and the model can act on it (pick a known location). The first version of this server raised a plain `ValueError` instead, and the wire showed the difference:

```text
<<< {"jsonrpc":"2.0","id":4,"result":{"content":[{"text":"Error executing tool get_weather","type":"text"}],"isError":true}}
```

The SDK's own docstring states the rule: a `ToolError` is *"a failure you saw coming: the call returns `is_error=True` with your message in `content` for the model to read"*, while any other exception *"is treated as a crash: the model sees only `Error executing tool <name>`, and the server logs the traceback at ERROR."* The crash path hides the exception text on purpose — a traceback can leak file paths, credentials in connection strings, or internal structure to whatever is on the other end of the session. The design lesson for anyone writing a tool: validate inputs and raise `ToolError` with a message that tells the model what to do differently; let only genuine bugs reach the generic path.

## 5. The Wire Format: JSON-RPC 2.0

Both of MCP's standard transports carry the same underlying message format: **JSON-RPC 2.0**, a lightweight remote-procedure-call protocol predating MCP by over a decade. MCP adds no envelope of its own on top of it — every example in this chapter so far has, in fact, already been JSON-RPC.

### 5.1 Requests, Responses, and Notifications

Three message shapes, distinguished by the presence or absence of two fields:

| Message | Has `id`? | Has `method`? | Has `result`/`error`? | Expects a reply? |
|---|---|---|---|---|
| Request | Yes | Yes | No | Yes |
| Notification | No | Yes | No | No |
| Response | Yes (matches request) | No | Yes | — (it *is* the reply) |

A **request** asks the other side to do something and expects exactly one matching **response**, correlated by `id`. A **notification** is fire-and-forget — `notifications/initialized` is one; nobody replies to it, and the sender doesn't wait. A **response** carries either a `result` (success) or an `error` (failure, covered next) — never both. Because correlation is by `id` and not by order, a client may have several requests in flight and match responses as they arrive; the demo driver below sends them one at a time only for readability.

### 5.2 A Full Annotated Trace

Here is a complete session, captured by hand-driving a `subprocess.Popen` running the weather server built above — writing each JSON-RPC message to its stdin and reading its stdout, with no client library hiding what crossed the pipe:

```text
>>> {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "raw-wire-demo", "version": "0.1.0"}}}
<<< {"jsonrpc":"2.0","id":1,"result":{"capabilities":{"prompts":{"listChanged":false},"resources":{"listChanged":false,"subscribe":false},"tools":{"listChanged":false}},"instructions":"Weather lookups for a fixed set of cities. Use get_weather when the user asks about current conditions.","protocolVersion":"2025-11-25","serverInfo":{"name":"demo-weather","version":""}}}
>>> {"jsonrpc": "2.0", "method": "notifications/initialized"}
>>> {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
<<< {"jsonrpc":"2.0","id":2,"result":{"tools":[{"annotations":{"openWorldHint":false,"readOnlyHint":true},"description":"Get current weather information for a location.","inputSchema":{"properties":{"location":{"title":"Location","type":"string"}},"required":["location"],"type":"object","title":"get_weatherArguments"},"name":"get_weather","outputSchema":{"properties":{"result":{"title":"Result","type":"string"}},"required":["result"],"type":"object","title":"get_weatherOutput"}}]}}
>>> {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_weather", "arguments": {"location": "Zurich"}}}
<<< {"jsonrpc":"2.0","id":3,"result":{"content":[{"text":"9C, overcast","type":"text"}],"isError":false,"structuredContent":{"result":"9C, overcast"}}}
>>> {"jsonrpc": "2.0", "id": 6, "method": "resources/list", "params": {}}
<<< {"jsonrpc":"2.0","id":6,"result":{"resources":[{"description":"The list of stations this server has data for.","mimeType":"text/plain","name":"stations","uri":"weather://stations"}]}}
>>> {"jsonrpc": "2.0", "id": 7, "method": "resources/read", "params": {"uri": "weather://stations"}}
<<< {"jsonrpc":"2.0","id":7,"result":{"contents":[{"mimeType":"text/plain","text":"new york\nzurich","uri":"weather://stations"}]}}
>>> {"jsonrpc": "2.0", "id": 8, "method": "prompts/list", "params": {}}
<<< {"jsonrpc":"2.0","id":8,"result":{"prompts":[{"arguments":[{"name":"location","required":true}],"description":"Ask for a short written weather report for a location.","name":"weather_report"}]}}
>>> {"jsonrpc": "2.0", "id": 9, "method": "prompts/get", "params": {"name": "weather_report", "arguments": {"location": "Zurich"}}}
<<< {"jsonrpc":"2.0","id":9,"result":{"description":"Ask for a short written weather report for a location.","messages":[{"content":{"text":"Write a two-sentence weather report for Zurich, based on the get_weather tool.","type":"text"},"role":"user"}]}}
```

(Requests 4 and 5, the two error cases, are shown in the next section.) Walking through it: line 1 is the `initialize` **request** (`id: 1`); line 2 is its matching response. Line 3 is the `initialized` **notification** — no `id`, and correspondingly no response line follows it on the wire. Every subsequent pair is a request and its response, correlated by `id`. The `tools/call` response has `isError: false` and both an unstructured `content` array (a `TextContent` block, the thing the model actually reads) and a `structuredContent` object (the typed JSON matching the tool's declared output schema) — the server automatically populated both from the single string `get_weather` returned, which is exactly the backward-compatibility behavior the tools specification requires: *"a tool that returns structured content SHOULD also return the serialized JSON in a TextContent block."* The resource and prompt exchanges are the subject of section 8; note for now that they are the same request/response shape with different method names.

### 5.3 Protocol Errors vs. Tool Execution Errors

MCP deliberately separates two failure channels that are easy to conflate.

**Protocol errors** are standard JSON-RPC errors — the request itself was malformed, or asked for something that doesn't exist. The specification's own example for an unknown tool:

```json
{"jsonrpc": "2.0", "id": 3, "error": {"code": -32602, "message": "Unknown tool: invalid_tool_name"}}
```

**Tool execution errors** are reported inside a *successful* JSON-RPC response, with `isError: true` — the request was well-formed, the tool *ran*, and the tool itself failed. The specification's example:

```json
{"jsonrpc": "2.0", "id": 4, "result": {"content": [{"type": "text", "text": "Invalid departure date: must be in the future. Current date is 08/08/2025."}], "isError": true}}
```

*(Source: [MCP specification, Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).)*

The distinction matters because a model can productively react to natural-language feedback about *why* its attempt failed — the same self-correction mechanism behind iterative agent debugging generally. "Invalid departure date: must be in the future" is something a model can read and correct — pick a different date, retry. A bare protocol error like "Unknown tool" usually means the *client's* request construction was wrong, not something the model's next attempt can fix by trying different arguments. The spec states this directly: clients "SHOULD provide tool execution errors to language models to enable self-correction," while protocol errors "MAY" be surfaced but are "less likely to result in successful recovery."

Now the real wire, which adds a nuance the spec example hides. Here are requests 4 and 5 from the captured session — a known tool with a bad argument, and a tool that doesn't exist:

```text
>>> {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "get_weather", "arguments": {"location": "Atlantis"}}}
<<< {"jsonrpc":"2.0","id":4,"result":{"content":[{"text":"Error executing tool get_weather: no data for 'Atlantis'; known locations: ['new york', 'zurich']","type":"text"}],"isError":true}}
>>> {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}}
<<< {"jsonrpc":"2.0","id":5,"result":{"content":[{"text":"Unknown tool: no_such_tool","type":"text"}],"isError":true}}
```

Request 5 is the interesting one: this SDK reports an unknown tool as a **tool execution error** (`isError: true` inside a `result`), not as the JSON-RPC `-32602` protocol error the spec example shows. The SDK's `ToolError` docstring says so explicitly — *"the SDK raises it too, for an unknown tool name and for arguments that fail validation."* The choice is defensible on exactly the grounds the spec gives: if the *model* hallucinated a tool name, an `isError` result with the name in it is feedback the model can use, while a protocol error might be swallowed by the client. But it means the boundary between the two channels is partly an implementation decision, and a client should be prepared to see either shape for the same mistake. What *does* reliably come back as a protocol error is a malformed message — a missing `method`, invalid JSON, a wrong parameter structure — which no amount of model self-correction can fix.

## 6. Transports: stdio and Streamable HTTP

A **transport** is how the JSON-RPC bytes described above physically move between client and server. MCP defines two standard ones.

### 6.1 stdio: Subprocess and Newline-Delimited JSON

In **stdio**, the client launches the server as a local subprocess (exactly what `StdioServerParameters(command=..., args=...)` does) and the two talk over the subprocess's standard streams: the server reads JSON-RPC messages from its `stdin` and writes them to its `stdout`, one complete JSON object per line, newlines forbidden *inside* a message. `stderr` is reserved for logging and explicitly not meant to signal errors — the spec states the client "SHOULD NOT assume `stderr` output indicates error conditions," since a server might just be writing debug logs there. The demo server does exactly that: when the tool crashed with a plain `ValueError` in section 4.4, a full Python traceback went to stderr while a clean `isError` result went to stdout, and the raw driver, which only read stdout, never noticed.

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

This is the default transport for a locally-installed MCP server, and it's the one the spec recommends by default: *"Clients SHOULD support stdio whenever possible."* It requires no network exposure at all — the server process only exists for as long as the client keeps it running, and only the client that spawned it can talk to it. One practical consequence, which bit the first run of this chapter's demo: the subprocess inherits the client's environment, so `command="python3"` resolves against the client's `PATH`. If the SDK is installed in a virtual environment the client isn't running from, the server starts, fails to import `mcp`, and exits, and the client reports only "Connection closed." Hosts like Claude Code let you pass environment variables to the server process for exactly this reason.

### 6.2 Streamable HTTP: POST, GET, SSE, and Session Management

**Streamable HTTP** is the transport for a server that isn't a local subprocess — one running as an independent, possibly long-lived process serving multiple clients at once, reachable over a network. It replaced an earlier "HTTP+SSE" transport design (protocol version 2024-11-05); the current spec keeps a backward-compatibility path for clients that need to speak to older servers, but the mechanics below describe the 2025-11-25 version.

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

Here is that diagram as real HTTP, captured with `curl -i` against the same demo server started with `mcp.run(transport="streamable-http")`. The `initialize` POST (body omitted; it is byte-identical to the stdio trace) came back as an SSE stream carrying the response, with the session id in a header:

```text
HTTP/1.1 200 OK
content-type: text/event-stream
mcp-session-id: 0f7137ca0ec44f6187305ec9f1dcd44b
cache-control: no-cache, no-transform
Transfer-Encoding: chunked

event: message
data: {"jsonrpc":"2.0","id":1,"result":{"capabilities":{...},"instructions":"Weather lookups ...","protocolVersion":"2025-11-25","serverInfo":{"name":"demo-weather","version":""}}}
```

The `notifications/initialized` POST, with the session header echoed, returned `202 Accepted` and an empty body — a notification gets no JSON-RPC reply, so the HTTP layer acknowledges receipt and nothing more. The `tools/call` POST returned another SSE stream whose single `message` event was the `isError: false` result seen in the stdio trace. Then the three failure cases:

```text
POST without the session header:
HTTP/1.1 400 Bad Request
{"jsonrpc":"2.0","id":null,"error":{"code":-32600,"message":"Bad Request: Missing session ID"}}

POST with "Origin: https://evil.example":
HTTP/1.1 403 Forbidden
Invalid Origin header

DELETE /mcp with the session header:            HTTP/1.1 200 OK
POST with the now-deleted session id:
HTTP/1.1 404 Not Found
{"jsonrpc":"2.0","id":null,"error":{"code":-32600,"message":"Session not found"}}
```

Three mechanics worth naming precisely, because they're exactly the kind of thing that's easy to gloss over as "just HTTP" when it isn't quite:

- **Session IDs.** The server may assign a cryptographically random `Mcp-Session-Id` in the header of the `initialize` response (the capture shows a 128-bit hex value). The client must then echo it on every subsequent request; a request without it is rejected with 400, as captured. The client ends the session with `DELETE`, after which the server answers `404 Not Found` to any request still carrying that id — the signal to start over with a fresh `initialize`. The id is what lets one server process keep many concurrent clients' negotiated state apart.
- **Resumability.** Because an SSE connection can drop (a proxy timeout, a flaky network), the server can attach a globally-unique `id` to each SSE event it sends. If the connection drops mid-stream, the client reconnects with a `GET` carrying a `Last-Event-ID` header, and the server replays whatever it would have sent after that point on that stream — a sequencing cursor, not a full session replay.
- **Protocol version header.** Every HTTP request after `initialize` must carry `MCP-Protocol-Version: 2025-11-25` (the version negotiated during initialization), so the server can respond correctly even for clients that negotiated an older version in a prior session.

Security-wise, the spec is blunt about one specific risk, and the capture shows the SDK enforcing it by default: a server using Streamable HTTP **must** validate the `Origin` header on every request to prevent **DNS-rebinding attacks** — a malicious web page in the user's browser tricking the browser into making requests to a local MCP server listening on `localhost`, which would otherwise accept them as if they came from a legitimate client. The `403 Invalid Origin header` above is that validation firing. A locally-run server **should** also bind to `127.0.0.1` rather than `0.0.0.0` to limit what can reach it at all, which is the SDK's default (`host="127.0.0.1"`).

### 6.3 Why JSON-RPC Over HTTP and SSE Instead of gRPC

You already know gRPC and Protocol Buffers from prior coursework, which makes this a useful comparison to make precisely rather than vaguely. Both JSON-RPC-over-HTTP and gRPC solve "structured request/response plus server-initiated streaming between two processes" — but they make opposite bets on the same axes:

| | MCP (JSON-RPC + HTTP/SSE) | gRPC |
|---|---|---|
| Wire encoding | Text (JSON) | Binary (Protobuf) |
| Schema | Discovered at runtime (`tools/list`) | Compiled ahead of time (`.proto` + codegen) |
| Debuggability | Readable with `curl`, a browser, or a hand-written script with no library at all (sections 5.2 and 6.2 are literally that) | Requires a gRPC-aware client/proxy to decode |
| Streaming model | SSE: server pushes text events over a long-lived HTTP response | Native HTTP/2 bidirectional streaming, binary-framed |
| Infra compatibility | Works through any standard HTTP proxy/load balancer | Needs HTTP/2 and gRPC-aware infrastructure end to end |

The deciding asymmetry is the schema row, and it follows directly from what MCP is actually trying to achieve. gRPC's entire value proposition depends on both sides sharing a compiled `.proto` contract *before* any connection happens — which is exactly backwards for MCP's actual use case: a host like Claude Code is supposed to be able to connect to an MCP server it has never seen before, discover its tools at runtime via `tools/list`, and use them immediately, with zero code generation or shared build artifacts. A protocol built around compile-time schemas would directly conflict with "servers should be extremely easy to build" and with the N+M integration promise this chapter opened with — if every new server required every client to regenerate stubs against its `.proto` file, you'd be most of the way back to bespoke integration work. JSON's verbosity and lack of compile-time type safety are real costs MCP accepts in exchange — but they buy exactly the properties MCP's design principles ask for: servers debuggable with a text editor and `curl`, discoverable without a build step, and transportable over whatever generic HTTP infrastructure already exists. (JSON Schema, carried at runtime inside `tools/list`, is how MCP gets *some* typing back without a build step; it is validated by the client, not compiled into it.)

## 7. From Tool Definition to Real Call: Two Mechanical Paths

The MCP session itself — a client and a server talking JSON-RPC — is now covered in full. This section is the mechanical core of the whole chapter: once an MCP server has told a client "here is a tool named `get_weather` with this schema," how does that textual definition actually turn into the model emitting a call, and that call reaching the real function? There are two genuinely different mechanical answers, both of which Anthropic ships today.

### 7.1 Host-Managed Session: What Claude Code Does

This is the same tool-use loop already covered in chapter 1 — the model emits a `tool_use` block, the harness executes it, the result returns as a `tool_result` — with one MCP-specific step added in the middle. When Claude Code connects to an MCP server (a GitHub server, a Postgres server — *not* its own built-in `Read`/`Edit`/`Bash`, which are plain client-executed tools that never touch MCP at all), the harness itself opens and owns the MCP session:

```mermaid
sequenceDiagram
    participant Model as Claude (Messages API)
    participant Harness as Claude Code (host + client)
    participant Server as MCP Server

    Harness->>Server: tools/list
    Server-->>Harness: [{name, description, inputSchema, annotations, _meta}, ...]
    Note over Harness: convert each MCP Tool into an<br/>Anthropic tools-array entry:<br/>name -> mcp__<server>__<name><br/>inputSchema -> input_schema
    Harness->>Model: Messages API request, tools=[...]
    Model-->>Harness: content: [{type: "tool_use", name, input}]
    Note over Harness: permission check (allow / ask / deny)
    Harness->>Server: tools/call {name, arguments: input}
    Server-->>Harness: {content, isError}
    Note over Harness: size limits; persist to disk if too large
    Harness->>Model: next request, tool_result block
```

The schema conversion in the middle is close to a direct copy, not a rewrite: an MCP `Tool` object's `description` and `inputSchema` map onto an entry in the Messages API's own `tools` array — the field name `inputSchema` (camelCase, MCP's JSON-RPC convention) becomes `input_schema` (snake_case, Anthropic's Messages API convention), and the JSON Schema inside passes through unchanged. The tool's *name* is prefixed so the model and the permission system can tell which server it belongs to: a tool `query` on a server configured as `database-tools` is exposed as `mcp__database-tools__query`, and a plugin-bundled server gets a longer form, `mcp__plugin_<plugin>_<server>__<tool>`. The system prompt of the session that revised this chapter said so directly, in its notice about a server that had failed to connect: *"their tools (typically named `mcp__<server>__*`) are unavailable for this session."* *(Source: [Claude Code, Connect to tools with MCP](https://code.claude.com/docs/en/mcp).)*

Anthropic's own SDK ships a helper, `async_mcp_tool`, that does the schema conversion for you and wraps the `tools/call` dispatch so the SDK's tool runner can execute it. The pattern below is illustrative — it needs a live Anthropic API key and a real server, and was not executed while preparing this chapter, unlike the server and client code above, which were:

```python
# illustrative: connects to a live MCP server with a real Anthropic API key
import anthropic
from anthropic.lib.tools.mcp import async_mcp_tool
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

client = anthropic.AsyncAnthropic()

async def main() -> None:
    server_params = StdioServerParameters(command="python3", args=["mcp_demo/server.py"])
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as mcp_session:
            await mcp_session.initialize()
            tools_result = await mcp_session.list_tools()
            runner = client.beta.messages.tool_runner(
                model="claude-opus-5-5", max_tokens=1024,
                messages=[{"role": "user", "content": "What's the weather in Zurich?"}],
                tools=[async_mcp_tool(tool, mcp_session) for tool in tools_result.tools],
            )
            final_message = await runner.until_done()
```

*(Source: [Anthropic, MCP connector — client-side helpers](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector); `async_mcp_tool`'s signature — `(tool: Tool, client: ClientSession, *, cache_control=None, defer_loading=None, ...)` — was confirmed against version 1.15.0 of the `anthropic` package.)* Note that the helper takes the lower-level `ClientSession`, which speaks the `initialize` handshake, rather than the high-level `Client` of section 4.2, and that it accepts a `defer_loading` flag — the same deferral mechanism section 9.1 covers, reachable from your own harness.

Once the model emits an ordinary `tool_use` block (nothing about the block itself is MCP-specific), the harness is the thing that remembers "this tool name came from my already-open MCP session with this server" and dispatches a `tools/call` on that session, then wraps the MCP result's `content` back into a standard Anthropic `tool_result` block (with `isError` mapped to the block's `is_error`) for the next request. The model itself never knows MCP was involved at any point — as far as it can tell from the transcript, this was an ordinary tool call.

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

*(Source: [Anthropic, MCP connector — response content types](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector).)* Two small details reveal the architecture, if you compare this closely against the raw JSON-RPC wire trace of section 5.2: the id prefix is `mcptoolu_` (not `toolu_`, the prefix an ordinary client-executed tool call gets), and the error field is `is_error` (snake_case, matching Anthropic's own API conventions) rather than the MCP wire format's `isError` (camelCase) — Anthropic's servers performed the actual `tools/call` against the MCP server on your behalf and then re-encoded the result into Anthropic's own content-block vocabulary before it ever reaches you.

### 7.3 Side by Side: Execution, Visibility, and Enforcement

| | 7.1 Host-managed (Claude Code) | 7.2 Provider-managed (MCP connector) |
|---|---|---|
| Who opens the MCP session | Your harness | Anthropic's infrastructure |
| Who calls `tools/list` / `tools/call` | Your harness | Anthropic's servers |
| Transport constraint | Any (stdio or HTTP) | Remote/HTTP only |
| Content block shape | Ordinary `tool_use` / `tool_result` | `mcp_tool_use` / `mcp_tool_result` |
| Who sees the intermediate network call | You (it's your process making it) | Not you — it happens inside Anthropic's infrastructure |
| Per-call policy hook | Yes (permission rules, `PreToolUse` hooks) | No — only the static `mcp_toolset` allowlist/denylist |

That last row is the one with real operational consequences. A `PreToolUse` permission hook in a host like Claude Code can inspect, deny, or ask for confirmation on a tool call precisely *because* the harness is the thing making the call — the enforcement point sits in your own process, in the loop, before anything happens. In the provider-managed path, by construction, your code is never in that loop at all: the tool call happens inside Anthropic's own infrastructure, and the first you see of it is the `mcp_tool_result` already sitting in the response. This isn't a flaw in the connector — some tools (Anthropic's own server-executed `web_search` or `code_execution`, for instance) are already legitimately executed outside your own process — but it is a real design choice with a real consequence: if your threat model requires a per-call, dynamic human-reviewable gate, that gate has to live in the host-managed architecture; the connector only offers the coarser, static control of the `mcp_toolset`'s `enabled`/`defer_loading` allowlist and denylist decided up front, not a per-invocation review.

### 7.4 What the Host Adds Around the Call

Section 1.3 said MCP leaves policy to the host. Here, concretely, is what Claude Code adds around a `tools/call` that the protocol itself says nothing about — each a place where the host's judgment, not the server's, decides what happens. *(Source for all items: [Claude Code, Connect to tools with MCP](https://code.claude.com/docs/en/mcp).)*

- **Permission gating.** Every MCP tool call passes through the same allow/ask/deny rules as built-in tools, matched on the prefixed name (`mcp__github__*` denies a whole server; `mcp__github__create_issue` targets one tool). A tool whose `_meta` declares `anthropic/requiresUserInteraction` prompts on every call regardless of mode. The spec's own security guidance for clients — *"Prompt for user confirmation on sensitive operations"*, *"Show tool inputs to the user before calling the server"* — is implemented here, not in the protocol.
- **Schema validation before the model ever sees the tool.** The Messages API rejects an entire request if any tool's `input_schema` is invalid, so one malformed MCP tool could break every turn. Claude Code validates each schema when it loads a server's tools (property names 1–64 characters from a restricted set; valid JSON Schema 2020-12) and excludes the offenders, telling the model which tools were dropped and why. It also rewrites root-level `anyOf`/`oneOf`/`allOf` schemas, which the API doesn't accept, into a flat object plus a description of which parameter groups belong together — and drops any tool whose prefixed name exceeds 128 characters.
- **Result size limits.** A result over 25,000 tokens (`MAX_MCP_OUTPUT_TOKENS`) is cut, with a warning shown above 10,000; a successful text result over 50,000 characters is persisted to the session's `tool-results/` directory and replaced in the conversation by a file path, unless the tool raised its own ceiling with `anthropic/maxResultSizeChars` (up to 500,000). Long error text is trimmed to its first and last 5,000 characters. Images come back inline, scaled to fit, with the original saved to disk. All of this is context budgeting from chapter 3, applied at the boundary where an external process could otherwise flood the window.
- **Description limits.** Server instructions and upfront-loaded tool descriptions are cut at 4,096 characters; descriptions of tools loaded through tool search at 16,384. The spec puts no limit on either.
- **Deferred loading.** With tool search on (the default on current models), the full schema of an MCP tool is not in context until the model searches for it; only names and server instructions are. Section 9.1 quantifies why.

None of these is MCP. All of them are what makes MCP usable inside a production harness, and every one of them is a decision a different host could make differently — which is exactly what "the protocol governs client and server; the host governs policy" means in practice.

## 8. Resources and Prompts in Depth

Tools are **model-controlled** — the model decides when to call one, based on its description, exactly as traced above. Resources and prompts are different primitives entirely, governed by different interaction models, and MCP is explicit that this is a deliberate three-way split, not an oversight.

### 8.1 Resources: List, Read, Templates, Subscriptions

A **resource** is data the server makes available — a file, a database schema, an API response — each identified by a URI. Discovery and reading are two separate requests, captured against the demo server (the `@mcp.resource("weather://stations")` function from section 4.1):

```text
>>> {"jsonrpc": "2.0", "id": 6, "method": "resources/list", "params": {}}
<<< {"jsonrpc":"2.0","id":6,"result":{"resources":[{"description":"The list of stations this server has data for.","mimeType":"text/plain","name":"stations","uri":"weather://stations"}]}}
>>> {"jsonrpc": "2.0", "id": 7, "method": "resources/read", "params": {"uri": "weather://stations"}}
<<< {"jsonrpc":"2.0","id":7,"result":{"contents":[{"mimeType":"text/plain","text":"new york\nzurich","uri":"weather://stations"}]}}
```

The decorator derived the resource's `name` from the function name, its `description` from the docstring, and its `mimeType` from the `str` return type. Resource content is either `text` (as above) or, for binary data, a base64-encoded `blob` field with a `mimeType`. A server can also expose **resource templates** — parameterized URIs like `weather://stations/{city}`, discovered via `resources/templates/list` — so a client can construct a valid resource URI for an argument it chooses, rather than needing every possible resource pre-enumerated. Finally, a client that declared the `subscribe` sub-capability during initialization can send `resources/subscribe` for a specific URI and receive a `notifications/resources/updated` push whenever that resource's contents change — useful for, say, a file the server is actively watching on disk. *(Source: [MCP specification, Resources](https://modelcontextprotocol.io/specification/2025-11-25/server/resources).)*

### 8.2 Prompts: List, Get, Arguments, and Message Expansion

A **prompt** is a reusable, parameterized template that expands into one or more actual messages. Discovery works the same two-step shape as resources, again captured against the demo server's `@mcp.prompt()` function:

```text
>>> {"jsonrpc": "2.0", "id": 8, "method": "prompts/list", "params": {}}
<<< {"jsonrpc":"2.0","id":8,"result":{"prompts":[{"arguments":[{"name":"location","required":true}],"description":"Ask for a short written weather report for a location.","name":"weather_report"}]}}
>>> {"jsonrpc": "2.0", "id": 9, "method": "prompts/get", "params": {"name": "weather_report", "arguments": {"location": "Zurich"}}}
<<< {"jsonrpc":"2.0","id":9,"result":{"description":"Ask for a short written weather report for a location.","messages":[{"content":{"text":"Write a two-sentence weather report for Zurich, based on the get_weather tool.","type":"text"},"role":"user"}]}}
```

The function's single parameter became a required prompt argument; the server did the substitution itself — the client sent a prompt name and an argument, and got back fully-formed `PromptMessage` objects with the `role`/`content` shape ready to append directly to a conversation. This is a server-side templating mechanism, not a client-side string-formatting convenience: the server controls the exact wording, and a server can change its prompt's phrasing without any client needing to update. A prompt function can also return several messages, with assistant turns among them, to seed a few-shot exchange. *(Source: [MCP specification, Prompts](https://modelcontextprotocol.io/specification/2025-11-25/server/prompts).)*

### 8.3 Three Interaction Models, Not One

The specification assigns each primitive a distinct, named interaction model, and the distinction is about *who decides when the primitive gets used*. Claude Code's user interface makes the three concrete:

| Primitive | Interaction model | Who decides to invoke it | How it surfaces in Claude Code |
|---|---|---|---|
| Tools | **Model-controlled** | The model, based on the tool's description and the task at hand | As `mcp__<server>__<tool>` in the model's tool list (deferred until searched for) |
| Resources | **Application-driven** | The host application — via a UI picker, a search, or an automatic-inclusion heuristic it implements | `@server:uri` mentions in a prompt (`@github:issue://123`), fetched and attached; plus list/read tools when the server supports them |
| Prompts | **User-controlled** | The human user, typically by explicitly invoking something like a slash command | `/mcp__server__prompt arg1 arg2`, listed alongside skills when you type `/` |

*(Source: [Claude Code, Connect to tools with MCP](https://code.claude.com/docs/en/mcp).)* This is not a technicality. A tool exists specifically so the model can decide, autonomously, mid-task, that it needs one — exactly the reasoning-and-acting autonomy that makes an agent dynamic rather than a fixed pipeline, and MCP deliberately gives tools that autonomy while withholding it from the other two primitives. A resource is explicitly *not* supposed to be something the model requests by name through a tool-like mechanism by default — the host decides what context to aggregate, though a host is always free to additionally expose "fetch this resource" as a tool if it wants model-driven access (Claude Code does both). A prompt is explicitly meant to be something a human reaches for on purpose (the spec's own example is literally a slash command), not something a model silently expands into the conversation on its own initiative. In context-engineering terms: tools are just-in-time loading under the model's control, resources under the host's, prompts under the user's.

## 9. Production Considerations and Trade-offs

### 9.1 The Context Cost of Tool Discovery at Scale

Everything in an agent's context — the system prompt, every prior turn, every tool schema — gets resent in full on every single request. Tool schemas from `tools/list` are no exception, and their cost compounds across *servers*, not just across turns. Suppose a session is connected to 5 MCP servers, each exposing roughly 8 tools, each tool's full definition (name, description, `inputSchema`) averaging around 150 tokens once serialized:

$$
\text{schema tokens per request} \approx 5 \times 8 \times 150 = 6{,}000 \text{ tokens}
$$

Unlike a growing conversation transcript, this 6,000-token cost doesn't grow with turn count — it's a flat tax paid on *every single request* for the life of the session, because the full `tools` array is sent fresh each time regardless of how long the conversation has gotten. Layered onto chapter 1's worked example of an 8-turn agentic task costing roughly 74,400 tokens from transcript growth alone, these 5 connected servers add

$$
8 \text{ turns} \times 6{,}000 \text{ tokens/turn} = 48{,}000 \text{ additional tokens}
$$

— a roughly 65% increase, purely from schema injection, before a single one of those MCP tools was ever actually called. With prompt caching the *bill* for those tokens is mostly at the cache-read rate, since tool definitions sit in the stable first layer of the request; the *attention* cost is paid in full every turn, and the context-confusion failure mode from chapter 3 — a tool getting called because its schema is present, not because it fits — scales with it. Users reported exactly this class of problem in practice, down to the accounting: Claude Code's `/context` folded MCP tool-schema cost into a generic bucket, making it hard to see which server was responsible (tracked publicly as [anthropics/claude-code#50061](https://github.com/anthropics/claude-code/issues/50061)).

The mitigation, now the default in Claude Code and available in the Messages API as `defer_loading`, is **tool search**: *"Only tool names and server instructions load at session start, so adding more MCP servers has minimal impact on your context window."* When the model needs a tool, it calls a dedicated search tool with a query, which returns the matching tools' full schemas, and only then do those schemas enter the context. The mechanism trades one extra round trip per newly-needed tool for not paying the flat tax on every tool you've connected but aren't using. The documentation's representative startup figure for MCP with deferral is 120 tokens of names — versus the thousands a handful of servers' full schemas would cost. The knobs: `ENABLE_TOOL_SEARCH=auto` loads schemas upfront only while they total under 10% of the context window and defers them all once they exceed it; `auto:5` sets a 5% threshold; `false` loads everything upfront; a server's `alwaysLoad: true` in its config, or a tool's `anthropic/alwaysLoad` in its `_meta`, exempts it from deferral for the few tools the model needs on every turn. *(Source: [Claude Code, Connect to tools with MCP](https://code.claude.com/docs/en/mcp).)*

Two consequences for server authors follow directly. First, with deferral, the server `instructions` and the first part of each tool description are what the search matches against, so they must say what the tools are *for* in the words a model would search with. Second, the cheapest integration is sometimes no MCP server at all: a CLI the model can call through Bash adds nothing to context until used, which is why the Claude Code cost guidance recommends `gh`, `gcloud`, and similar CLIs over MCP servers where both exist. *(Source: [Claude Code, Manage costs effectively](https://code.claude.com/docs/en/costs).)*

### 9.2 Session Resumability vs. stdio's Simplicity

Streamable HTTP's resumability mechanism (`Last-Event-ID`, session IDs) exists because a remote HTTP connection can drop for reasons entirely outside either side's control — a proxy timeout, a mobile network handoff, a load balancer rotating connections. stdio has no equivalent failure mode to resume from in the first place: the "connection" is a subprocess's pipes, and if the process dies, there is no partial state to recover — the client restarts the subprocess and re-initializes from scratch. (Claude Code's behavior on a stdio server exiting mid-session is documented precisely: the server's tool definitions stay in the request so the cache is kept, and a call to one of its tools returns an error instead of running.) This is a real trade-off, not a strict ordering of "better" and "worse": stdio buys simplicity and the complete absence of network-layer failure modes, at the cost of being inherently single-machine; Streamable HTTP buys the ability to run a server once and serve many remote clients, at the cost of needing that same resumability machinery to handle the failure modes that come bundled with "it's now a network service." A production system with many users talking to one shared tool server (say, a company-wide internal API) has no choice but to accept HTTP's complexity, because stdio's one-subprocess-per-client model doesn't scale to that shape at all; a single developer's local session talking to a locally-installed Git tool has no reason to accept HTTP's complexity, because there's only ever one client and one machine involved.

Section 10 adds a twist: the 2026-07-28 revision *removed* resumability and session ids rather than refining them, on the grounds that a stateless protocol needs neither. The trade-off above still holds for the installed base of 2025-11-25 servers; the direction of the protocol is to make it moot.

### 9.3 Explicitly Out of Scope

This chapter deliberately did not cover MCP's **authorization** model — OAuth 2.1 for remote servers, how an `authorization_token` is actually obtained and refreshed (the earlier connector example used one without explaining where it comes from), the **confused-deputy problem** (a malicious server tricking a client into misusing its own legitimate credentials against a third party), or the security of tool descriptions themselves as untrusted text — the possibility of a server's tool description containing content crafted to manipulate the model reading it, sometimes called tool-description injection. Section 4.4's trust rule for annotations is the one corner of that topic this chapter touches. These are substantial, security-specific topics in their own right, not an afterthought to this chapter's protocol-mechanics focus, and are left for a future chapter rather than compressed into a closing paragraph here.

### 9.4 Configuring and Operating Servers in Claude Code

Everything above assumed a server is connected. Here is how one gets connected, and what happens when it isn't. *(Source: [Claude Code, Connect to tools with MCP](https://code.claude.com/docs/en/mcp).)*

**Configuration scopes.** A server entry lives in one of three places, and the scope determines who sees it:

| Scope | Stored in | Loads in | Shared |
|---|---|---|---|
| Local (default) | `~/.claude.json` | The current project only | No — private to you |
| Project | `.mcp.json` in the project root | The current project only | Yes, via version control |
| User | `~/.claude.json` | All your projects | No |

Precedence when the same server name appears in several is local, then project, then user, then plugin-provided, then claude.ai connectors — and the *entire entry* from the winning source is used; fields are not merged. Because `.mcp.json` is committed and therefore written by other people, Claude Code asks for approval before using a project-scoped server the first time. Adding a server is one command, with `--` separating Claude Code's own flags from the server's:

```bash
claude mcp add --transport http --scope project docs https://mcp.example.com/mcp
claude mcp add --env API_KEY=... --transport stdio weather -- python3 mcp_demo/server.py
```

The `--env` flag is what resolves the stdio pitfall from section 6.1: the server subprocess gets the environment it needs rather than whatever the host happened to have.

**Connection failure.** Servers connect in the background at startup (a `WaitForMcpServers` tool lets the model wait for one still connecting). When a server cannot connect, the harness tells the model rather than silently dropping it. The session that revised this chapter opened with exactly this notice in its system prompt, for a documentation server whose TLS handshake failed:

```text
The following MCP servers are configured but failed to connect — their tools (typically
named mcp__<server>__*) are unavailable for this session:
claude.ai Claude Docs (EPROTO): "EPROTO: The TLS handshake failed. ..."
Treat this as a connection failure, not a missing capability — do not conclude the server
is unconfigured or that access does not exist.
```

That notice is a small piece of context engineering: it prevents the model from inferring a false fact ("there is no docs server") from an absence, and it marks the quoted error text as untrusted diagnostic data rather than instructions.

**Interaction with the prompt cache.** Tool definitions sit in the first, most stable layer of every request. With tool search deferring MCP tools, the tool list is frozen at the conversation's first request, so a server connecting or dropping mid-session changes nothing in the cached prefix. With tools loaded upfront, a server connecting mid-session or being disabled invalidates the cache, while a stdio server crashing does not (its definitions are kept; calls error). Editing the MCP configuration changes nothing until restart, which is when servers actually connect. The practical rule from chapter 3 applies: connect the servers you need before the first prompt.

## 10. The 2026-07-28 Revision: MCP Goes Stateless

This chapter's spec quotations are from revision 2025-11-25, and every mechanism described is still what the installed base of servers speaks. But the protocol has since taken a sharp turn, and the SDK used throughout already prefers it: the **2026-07-28** revision makes MCP *stateless*. This section describes what changed, shows the new session start captured on the wire, and explains the engineering reasons — because the change is a textbook case of the trade-off between a stateful session protocol and a stateless request protocol.

### 10.1 What Changed

From the revision's changelog, the headline items, quoted:

- *"Make MCP stateless: remove the `initialize`/`notifications/initialized` handshake."* Instead, *"every request now carries its protocol version and client capabilities in `_meta`,"* and *"servers SHOULD identify themselves in each result's `_meta`."*
- *"Remove protocol-level sessions and the `Mcp-Session-Id` header from the Streamable HTTP transport."* With no session, resumability goes too: SSE event ids and `Last-Event-ID` are gone, and *"a broken response stream loses the in-flight request; clients MUST re-issue it as a new request with a new request ID."*
- A new `server/discover` request that *"servers MUST implement ... to advertise their supported protocol versions, capabilities, and identity,"* which *"clients MAY call ... before any other request for up-front version selection."* Version mismatches return a dedicated error, `UnsupportedProtocolVersionError` (`-32022`), whose data names the versions the server does support.
- *"All results now carry a required `resultType` field"* (`"complete"` or `"input_required"`), and list and read results carry `ttlMs` (*"a freshness hint ... allowing clients to cache responses and reduce polling"*) and `cacheScope` (`"public"` or `"private"`, *"controls whether shared intermediaries may cache the response"*). *"List endpoints ... no longer vary per-connection."*
- Server-initiated requests (`sampling/createMessage`, `elicitation/create`, `roots/list`) are replaced by **multi-round-trip requests**: a server that needs something from the client returns an `input_required` result, and the client retries the original request with the answers attached. The standing server-to-client channel (the HTTP `GET` stream) is replaced by `subscriptions/listen`, a long-lived POST response the client opts into for specific notification types.
- Roots, sampling, logging, and the old HTTP+SSE transport are deprecated under a new feature-lifecycle policy with a minimum twelve-month deprecation window.

*(Source: [MCP specification, 2026-07-28 changelog](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx); the specification website itself was unreachable from the environment that prepared this revision, so quotations are from the repository copy.)*

### 10.2 The New Session Start, Captured

Section 4.2's client printed `Negotiated protocol: 2026-07-28`. To see what that means on the wire, the same client was run through a transparent stdio proxy that logged every line in both directions. This is what the high-level `Client` actually sent and received — no `initialize`, no `initialized`:

```text
>>> {"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"mcp","version":"0.1.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
<<< {"jsonrpc":"2.0","id":1,"result":{"cacheScope":"private","capabilities":{"prompts":{"listChanged":true},"resources":{"listChanged":true,"subscribe":true},"tools":{"listChanged":true}},"instructions":"Weather lookups for a fixed set of cities. ...","resultType":"complete","supportedVersions":["2026-07-28"],"ttlMs":0,"_meta":{"io.modelcontextprotocol/serverInfo":{"name":"demo-weather","version":""}}}}
>>> {"jsonrpc":"2.0","id":2,"method":"tools/list","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"mcp","version":"0.1.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
<<< {"jsonrpc":"2.0","id":2,"result":{"cacheScope":"private","resultType":"complete","tools":[{"annotations":{"openWorldHint":false,"readOnlyHint":true},"description":"Get current weather information for a location.","inputSchema":{...},"name":"get_weather","outputSchema":{...}}],"ttlMs":0,"_meta":{...}}}
>>> {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_weather","arguments":{"location":"Zurich"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"mcp","version":"0.1.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
<<< {"jsonrpc":"2.0","id":3,"result":{"content":[{"text":"9C, overcast","type":"text"}],"isError":false,"resultType":"complete","structuredContent":{"result":"9C, overcast"},"_meta":{"io.modelcontextprotocol/serverInfo":{"name":"demo-weather","version":""}}}}
```

Compare with the trace of section 5.2 line by line. The handshake's three messages are replaced by one optional `server/discover` probe. Every request now carries, in `_meta`, what `initialize` used to carry once: the protocol version, the client's identity, and its capabilities. Every result carries `resultType` and the server's identity. The list result carries `ttlMs` and `cacheScope`, so a client (or a caching proxy, for `"public"`) may reuse it instead of re-listing. The tool call itself — name, arguments, `content`, `isError`, `structuredContent` — is unchanged.

How the SDK decided which era to speak is worth reading, because it is a small, careful piece of protocol-compatibility engineering. The default connection mode (`mode="auto"`) sends `server/discover` at the newest modern version. A result naming a mutual modern version is adopted. A `-32022` error naming a different mutual version triggers one re-probe. *Anything else* — any other error, an unparseable result, a `supportedVersions` list with no modern entry — falls back to the legacy `initialize` handshake: the SDK's own comment calls this *"a denylist (only the disjoint-modern case raises) rather than an allowlist of fallback codes,"* so that an old server is never misdiagnosed as incompatible. Network errors propagate unchanged, because *"an outage or in-process bug is never an era verdict."* The server side mirrors this: the same `MCPServer` answered `server/discover` from the SDK client and `initialize` from the hand-driven script, in the same process, with the same tools. (Note that the SDK's stateless path was observed over stdio; its Streamable HTTP runner still defaulted to the session-id design when run for section 6.2, with a `stateless_http` option to change that.)

### 10.3 Why: The Costs of a Stateful Session Protocol

The 2025-11-25 design's `initialize` handshake establishes per-connection state: the negotiated version, the client's capabilities, and — over HTTP — a session id that every later request must carry. That state is convenient for a single long-lived client talking to a single server process. It is a liability for everything else, and each liability maps onto a change in the new revision:

| Stateful design (2025-11-25) | Cost | Stateless answer (2026-07-28) |
|---|---|---|
| Negotiated state lives in the server process for the life of the session | A load-balanced fleet needs **session affinity**: every request with a given `Mcp-Session-Id` must reach the one replica holding its state, or the state must be replicated | Each request carries its own version and capabilities in `_meta`; any replica can serve it |
| `tools/list` results may differ per connection | Nothing can cache them | List results are connection-independent and carry `ttlMs`/`cacheScope`, so clients and shared caches may reuse them |
| The server may send requests *to* the client at any time (sampling, elicitation) | Requires a standing server-to-client channel (the `GET` SSE stream) and a client that is always listening | A server that needs input returns `input_required`; the client retries with the answer — ordinary request/response, no standing channel |
| A dropped stream has in-flight state to recover | Resumability machinery (event ids, `Last-Event-ID`, replay buffers) on both sides | Nothing to resume; re-issue the request |

This is the same trade-off that moved web backends from server-side sessions toward stateless, token-carrying requests: a stateful protocol is simpler for one client and one server, and a stateless one is simpler for everyone operating many of either. The costs of statelessness are the ones you'd expect — a few hundred bytes of `_meta` repeated on every request, a possible extra round trip when a server needs input, and no way to be told about a change except by subscribing to it — and the revision accepts them for horizontal scalability, cacheability, and an implementation surface that a load balancer, a CDN, or a serverless function can sit in front of without special knowledge of MCP.

### 10.4 What This Means for the Rest of This Chapter

- **Sections 3, 5.2, and 6.2 describe the handshake-era protocol.** It remains fully supported by the SDK on both sides and by Claude Code (whose documentation refers to connections "that use protocol revision 2026-07-28" as one case among others), and it is what most deployed servers speak. The lifecycle, capability negotiation, and session-id mechanics are not obsolete; they are the fallback.
- **Sections 4, 5.1, 5.3, 7, 8, and 9 carry over unchanged.** Tools, resources, and prompts; JSON-RPC framing; `isError` versus protocol errors; the two mechanical paths; the host's policy layer; and the context cost of schemas are all identical in both revisions — the stateless revision changed how a session starts and how a server reaches back to a client, not what a tool is.
- **Server authors get the new behavior for free with the SDK** — the demo server answered both eras without a line of version-specific code — and should assume clients may call any method without a prior handshake, which mostly means not storing per-session state in the server process. The one capability that disappears is server-initiated requests; anything built on sampling or elicitation moves to the multi-round-trip pattern.

## Key Takeaways
- MCP standardizes the wire protocol, session lifecycle, and three primitives (tools, resources, prompts) between a client and a server — it does not replace the underlying function-calling mechanism (a JSON Schema plus a `tool_use` block) that already existed before MCP, and it does not standardize host-side policy decisions like permissions, consent, or result-size limits.
- The host-client-server architecture's defining property is session isolation: each client maintains exactly one 1:1 session per server, and a server can see neither the full conversation nor any other connected server's traffic — a genuine security boundary enforced by the host, not a convenience.
- In the 2025-11-25 revision every session goes through `initialize` request/response (capability and version negotiation, where a server counter-offers its newest supported version on a mismatch), an `initialized` notification, operation strictly bounded by the negotiated capabilities, then transport-specific shutdown; the server's `instructions` field is its one chance to contribute prose to the host's context.
- The current Python SDK (v2.3.0) exposes a decorator-based server (`MCPServer`, successor to the renamed `FastMCP`) that derives `inputSchema`, `outputSchema`, and a `description` from a function's type hints and docstring via Pydantic, serializes declared annotations, and distinguishes an anticipated failure (`ToolError`, message passed to the model) from a crash (generic message, traceback kept server-side).
- Every MCP message is JSON-RPC 2.0: a request (has `id`, expects a response), a notification (no `id`, no response), or a response (`result` or `error`, never both). Tool execution errors travel inside a successful result with `isError: true` so the model can self-correct; protocol errors are reserved for malformed requests — and this SDK reports an unknown tool name as the former, not the latter.
- Tool annotations (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`) default conservatively and let a host shape its permission policy, but the spec requires clients to treat them as untrusted unless the server is; `_meta` is where a host like Claude Code reads its own keys, such as a forced per-call confirmation.
- MCP defines two standard transports — stdio (subprocess, newline-delimited JSON, stderr for logs, local-only) and Streamable HTTP (a single POST/GET endpoint, optional SSE, `Mcp-Session-Id`, `Last-Event-ID` resumability, mandatory `Origin` validation against DNS rebinding) — and chose JSON-RPC over them instead of gRPC because gRPC's compile-time `.proto` contracts conflict with runtime discovery between parties that have never met.
- A tool definition becomes a real call via one of two paths: host-managed (Claude Code renames the tool to `mcp__<server>__<tool>`, converts `inputSchema` to `input_schema`, gates the call with its permission rules, dispatches `tools/call` itself, and bounds the result's size) or provider-managed (Anthropic's MCP connector performs the round trip inside its own infrastructure, producing `mcp_tool_use`/`mcp_tool_result` blocks) — and only the first path leaves room for a per-call policy hook.
- Tools, resources, and prompts have three deliberately different interaction models — model-controlled, application-driven, user-controlled — which Claude Code surfaces as deferred tools, `@server:uri` mentions, and `/mcp__server__prompt` commands respectively.
- Tool-schema injection is a flat per-request cost that scales with the number of connected servers, not with conversation length; tool search (deferred loading, the default in Claude Code) replaces it with names plus server instructions, which makes those instructions and the first lines of each description the server author's main lever.
- The 2026-07-28 revision makes MCP stateless — no handshake, no session ids, no resumability, per-request `_meta` carrying version and capabilities, cacheable list results, and multi-round-trip requests instead of server-initiated ones — trading a little per-request overhead for horizontal scalability and cacheability; the SDK probes for it first and falls back to the handshake, and the tool/resource/prompt layer is unchanged.

## References
- Model Context Protocol. *Architecture*. https://modelcontextprotocol.io/specification/2025-11-25/architecture
- Model Context Protocol. *Lifecycle*. https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle
- Model Context Protocol. *Transports*. https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
- Model Context Protocol. *Tools*. https://modelcontextprotocol.io/specification/2025-11-25/server/tools
- Model Context Protocol. *Resources*. https://modelcontextprotocol.io/specification/2025-11-25/server/resources
- Model Context Protocol. *Prompts*. https://modelcontextprotocol.io/specification/2025-11-25/server/prompts
- Model Context Protocol. *2026-07-28 changelog* (repository copy). https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx
- Anthropic. *MCP connector*. https://platform.claude.com/docs/en/agents-and-tools/mcp-connector
- Claude Code. *Connect to tools with MCP*. https://code.claude.com/docs/en/mcp
- Claude Code. *Manage costs effectively*. https://code.claude.com/docs/en/costs
- Claude Code. *How Claude Code uses prompt caching*. https://code.claude.com/docs/en/prompt-caching
- `mcp` Python package, version 2.3.0, and `mcp_types` 2.3.0 (installed and inspected directly: the `FastMCP` migration error, `MCPServer.run` and `run_streamable_http_async` signatures, `ToolError`'s docstring, `mcp_types/version.py`, and `mcp/client/_probe.py`), plus `anthropic` 1.15.0 for `async_mcp_tool`.
- The demo server, SDK client, raw stdio driver, stdio tee proxy, and `curl` session against the Streamable HTTP server, all run while preparing this revision; every trace in this chapter is their verbatim output, with long schemas elided as `{...}` where noted.
- GitHub. *`/context` under-reports MCP tool schema token consumption*, anthropics/claude-code#50061. https://github.com/anthropics/claude-code/issues/50061
