# Tag Vocabulary

One tag per line, `tag: meaning`. Chapters, section comments, and flashcards may only use tags listed here. Add a line before using a new tag. Tags are lowercase, hyphen-separated.

## Domain
- trust-and-safety: commerce trust & safety concepts, lifecycle, actors, abuse types
- policy: policies, their versioning, and policy-to-enforcement mapping
- enforcement: enforcement actions, ladders, appeals, feedback loops
- human-review: human-in-the-loop systems, reviewer workflows, routing
- labels: labels, label types, label quality, ground truth
- annotation: annotation processes, agreement metrics, rater management
- adversarial: adversarial behaviour, evasion, cost-to-forge, robustness

## Machine learning
- ml-fundamentals: general ML concepts, training, generalization
- classification: supervised classifiers, logistic regression, tree models
- tree-models: decision trees, random forests, gradient boosting, their training, formats, and interpretability
- evaluation: metrics, operating points, confidence intervals, backtests
- calibration: calibration, thresholds, reliability diagrams
- class-imbalance: base rates, reweighting, sampling, focal loss
- feature-engineering: feature families, leakage, freshness, point-in-time joins
- datasets: dataset construction, schemas, train/validation/test splits, negatives, deduplication, versioning
- anomaly-detection: unsupervised and semi-supervised detection
- embeddings: representation learning, similarity, nearest neighbours
- graph-ml: graph features, community detection, GNNs, link analysis
- model-lifecycle: training pipelines, launch gates, monitoring, retraining
- serving: online scoring, latency tiers, training/serving skew

## LLMs and agents
- llm: LLM internals, inference, limitations
- prompting: prompt design, structured output, evaluation of prompts
- rag: retrieval-augmented generation
- fine-tuning: full and parameter-efficient fine-tuning
- agents: agent architectures, tools, orchestration
- agentic-engineering: AI-assisted software engineering tools and workflows
- mcp: Model Context Protocol servers and clients

## Systems
- distributed-systems: consistency, replication, partial failure, coordination
- networking: TCP, HTTP/2, transport-level behaviour
- grpc: gRPC concepts, streaming, deadlines, status codes, interceptors
- protobuf: Protocol Buffers schema, wire format, evolution
- serialization: encoding and decoding of data in general
- api-design: resource-oriented APIs, Google AIPs, versioning
- real-time: streaming and low-latency decision systems
- data-pipelines: batch and streaming data processing
- databases: storage engines, transactions, indexing
- spanner: Google Spanner specifics
- concurrency: threads, goroutines, async, synchronization
- performance: latency, throughput, profiling, optimization
- observability: logging, metrics, tracing, alerting
- reliability: SLOs, failure handling, load shedding, retries
- security: authentication, authorization, abuse of systems themselves
- testing: unit, integration, property, and load testing

## Languages and tooling
- python: Python language and ecosystem
- go: Go language and ecosystem
- cpp: C++ language, memory model, templates, abseil
- java: Java language and ecosystem
- build-systems: Bazel, CMake, dependency management
- tooling: developer tools, IDEs, CLIs, code review
