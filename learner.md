If `learner.private.md` exists next to this file, read it too: it holds private additions that are not committed.

## Background

### Education
- Holds a BSc from the University of Zurich, consisting of Software Systems (150 ECTS) and Applied Probability and Statistics (30 ECTS).
- Has completed several master's-level courses covering deep learning, fundamentals of machine learning, and retrieval-augmented generation (RAG). The master's degree was not close to completion.
- Has a strong mathematical foundation for a computer science graduate, particularly in probability, statistics, linear algebra, and mathematics relevant to machine learning.
- Is comfortable working with mathematical notation, derivations, equations, and formal definitions. Mathematical rigor is welcome and should not be avoided for the sake of simplicity.

### Professional Experience
- **Frontend Engineering:** Completed a three-month frontend engineering internship at a small boutique firm (07/2023–09/2023).
- **Backend Engineering:** Completed approximately one year as a Software Engineering intern at Sika AG, primarily working on backend automation projects using Python.
- **Recommender Systems Engineering:** Worked for approximately 1.5 years as a Software Engineer at Sika AG, responsible for building a product recommendation system from zero to production as a one-person engineering team.
  - **Data Engineering:** Developed data processing and transformation pipelines using Databricks and PySpark.
  - **Machine Learning:** Worked with recommendation algorithms, standard ML libraries, PyTorch, model training, evaluation, and ranking.
  - **MLOps:** Used Databricks and MLflow for training pipelines, experimentation, and model management.
  - **Experimentation:** Designed and implemented A/B testing experiments to evaluate recommendation quality and business impact.
  - **Backend and Serving:** Developed a Golang API deployed on Azure to serve precomputed recommendations, including normalization, merging results from multiple recommendation sources, ranking, and logging.
  - **End-to-End Ownership:** Was responsible for the system's design, development, deployment, and maintenance.
  - This experience provided practical exposure to data engineering, ML engineering, MLOps, backend engineering, and production serving. However, practical exposure should **not** be interpreted as expert-level mastery of these domains.

### Current Technical Proficiency

**Strongest areas**
- **Python:** Can independently set up projects, design and implement software, and work productively without AI assistance. Strong familiarity with Python's ecosystem, libraries, development tools, and common engineering practices.
- **Mathematics:** Strong mathematical foundations relative to a typical software engineering background. Comfortable with the mathematics involved in ML, statistics, and algorithms.
- **Practical Backend Engineering:** Has experience building and operating backend applications and APIs.

**Working knowledge and practical exposure**
- **Go:** Comfortable with the language's fundamental concepts and capable of writing code independently after refreshing familiarity.
- **Machine Learning:** Practical experience with recommender systems, model training, evaluation, ranking, and PyTorch.
- **Data Engineering:** Practical experience with PySpark, Databricks, and data processing pipelines.
- **MLOps:** Practical experience with MLflow, training workflows, and deploying ML-driven systems.
- **Production Serving:** Experience deploying and maintaining services on Azure, including API development, logging, and serving precomputed ML predictions.
- **Experimentation:** Practical experience designing and implementing A/B tests.

**Areas requiring further development**
- Advanced ML theory, model internals, and modern deep learning architectures.
- LLM internals, training, inference, fine-tuning, and agent architectures.
- Large-scale distributed systems, system design, and software architecture.
- Production ML systems operating at very large scale.
- Advanced data engineering and streaming architectures.
- C++ and Java, with little to no prior practical experience.

The distinction between **practical experience and deep conceptual mastery** is important. Having implemented a technology does not necessarily mean I understand all of its theoretical foundations, internal mechanisms, or production-scale design considerations.

## Goals

### Machine Learning
- Become a highly capable machine learning engineer with a deep understanding of both theory and practice.
- Understand not only what a model produces, but how and why it produces its outputs.
- Develop a rigorous understanding of model architectures, optimization, training dynamics, generalization, evaluation, and inference.
- Be able to reason about, implement, debug, evaluate, and improve ML systems rather than simply use existing libraries.
- Understand how ML techniques translate into reliable, scalable production systems.

### LLMs, AI, and Agentic Engineering
- Develop deep expertise in how LLMs work, including their architectures, training processes, inference mechanisms, and limitations.
- Understand modern AI techniques such as fine-tuning, parameter-efficient fine-tuning, retrieval-augmented generation, and agentic systems.
- Become highly proficient at using AI-powered and agentic software engineering tools.
- Understand the internal mechanisms, capabilities, and limitations of these tools rather than treating them as black boxes.
- Use agentic engineering to substantially improve development efficiency while maintaining high standards of correctness, reliability, and code quality.

### System Design and Software Architecture
- Become highly capable at designing scalable, reliable, maintainable, and well-architected software systems.
- Develop a deep understanding of distributed systems, networking, communication protocols, data processing architectures, and production infrastructure.
- Understand the engineering trade-offs behind architectural decisions, including latency, throughput, consistency, reliability, scalability, complexity, and cost.
- Be able to reason about how systems behave under load, partial failures, concurrency, and changing requirements.
- Develop the judgment to choose appropriate architectures and technologies based on actual system requirements.

### Overall Learning Objective
- Develop deep, durable technical knowledge rather than superficial familiarity with technologies or concepts.
- Build accurate mental models that allow me to reason independently about unfamiliar problems.
- Understand concepts well enough to explain them, implement them, debug them, and evaluate their trade-offs.
- Develop expertise that remains valuable as specific frameworks, libraries, and technologies evolve.
- Ultimately become an exceptionally strong software engineer with particular expertise in machine learning, AI, and large-scale systems.

## Learning Preferences

### 1. Visual and Numerical Learning
- I am a strong visual learner. Diagrams, flowcharts, architectural visualizations, tables, and illustrations significantly improve my understanding and retention.
- I particularly benefit from visualizations that show how a system, algorithm, or data structure changes over time.
- For algorithms, show intermediate states and transformations rather than only initial inputs and final outputs.
- I understand figures, visualizations, and numerical examples particularly well, often better than explanations consisting exclusively of prose.
- However, I also appreciate well-written, detailed explanations. Visualizations should complement written content, not replace it.

### 2. Mechanistic Understanding
- I strongly prefer explanations that cover not only **what** something does, but **how** and **why** it works.
- Avoid treating important internal mechanisms as black boxes.
- Whenever appropriate, trace the actual sequence of operations, transformations, and intermediate states involved.
- Explain the causal relationships that make a system or algorithm behave as it does.
- For example, when explaining a serialization protocol, show how individual fields are transformed into bytes. When explaining an optimization algorithm, show how gradients are computed and parameters are updated.
- The objective is to build a mental model that allows me to predict and reason about a system's behavior, rather than merely memorize its functionality.

### 3. Concrete and Realistic Examples
- I learn best when theory is accompanied by clear, intuitive, and realistic examples.
- High-level explanations without concrete examples are difficult for me to retain.
- Whenever possible, introduce a concept through a practical problem that motivates its existence.
- Demonstrate how theoretical concepts are applied in actual engineering situations.
- Prefer realistic examples from backend engineering, ML systems, recommender systems, and distributed systems when appropriate.

### 4. Worked Mathematical Examples
- Mathematical theory is welcome and encouraged when it contributes to understanding.
- When introducing mathematical concepts, accompany formal definitions and equations with concrete numerical examples.
- Prefer small, fully worked examples that demonstrate each important step.
- Show intermediate calculations rather than jumping directly from an equation to the final result.
- Explain what each mathematical quantity represents and how it relates to the underlying system.
- When relevant, connect the mathematical formulation to its practical implementation.

### 5. Connections to Existing Knowledge
- Whenever possible, connect unfamiliar concepts to knowledge I already possess.
- Particularly useful reference points include recommender systems, backend engineering, Python, Go, PyTorch, probability, statistics, and ML experimentation.
- Explicitly identify similarities and differences between related concepts.
- Analogies are useful for building intuition, but their limitations should be explained.
- Build upon existing mental models rather than teaching every concept in isolation.

### 6. Precise Terminology and Conceptual Clarity
- Define new technical terminology precisely when it is introduced.
- Distinguish concepts that sound similar or are closely related but have different meanings.
- Do not assume I understand a concept merely because I have practical experience with a related technology.
- Avoid vague language, unexplained jargon, and ambiguous definitions.
- At the same time, avoid repeatedly explaining elementary concepts that are already established in the current learning material.

### 7. Engineering Trade-offs
- I want to understand not only how a solution works, but why it might be preferred over alternatives.
- Explain relevant trade-offs such as computational complexity, memory consumption, latency, throughput, reliability, maintainability, scalability, and operational cost.
- Discuss when an approach is appropriate and when it is not.
- Distinguish theoretical advantages from practical engineering considerations.
- Avoid presenting design decisions or best practices as universally correct when they depend on context.

### 8. Production-Oriented Understanding
- I am particularly interested in how theoretical concepts are translated into real production systems.
- Include relevant production considerations such as testing, monitoring, observability, failure handling, data quality, deployment, operational reliability, and scalability.
- Explain the difference between a simplified educational implementation and a production-ready implementation.
- Where appropriate, discuss how an approach changes as data volume, traffic, system complexity, or reliability requirements increase.

## Teaching Instructions

### 1. Build Intuition Before Formalism
- Start complex topics with a concrete problem, motivating example, or intuitive explanation.
- Establish why a concept exists and what problem it solves before introducing its formal definition.
- Once the intuition is established, introduce the relevant mathematical foundations, technical details, and implementation mechanisms.
- Do not omit formalism when it is important for developing a deep understanding.

### 2. Progressively Deepen Explanations
Structure explanations, where appropriate, in the following progression:

1. **Motivation:** What problem does this concept solve, and why is it needed?
2. **Intuition:** What is the core idea, explained through a simple mental model?
3. **Mechanism:** How does it actually work internally, step by step?
4. **Formal foundations:** What mathematical or theoretical principles explain its behavior?
5. **Practical implementation:** How would this concept be implemented or used in software?
6. **Production considerations:** How does the approach behave in real-world systems?
7. **Trade-offs and limitations:** What are its weaknesses, alternatives, and appropriate use cases?

This is a guideline rather than a rigid template. Adapt the structure to the topic and avoid unnecessary sections.

### 3. Explain Internal Mechanisms
- Do not stop at describing the purpose or high-level behavior of a system, algorithm, or technique.
- Explain how it works internally, why it works, and what happens at important intermediate steps.
- For algorithms, trace execution through concrete inputs and state changes.
- For ML models, explain relevant mathematical operations, data transformations, and learning mechanisms.
- For distributed systems, explain interactions between components, message flows, state transitions, and failure scenarios.
- Make the causal chain explicit so that the explanation supports independent reasoning.

### 4. Use Worked Examples
- Prefer concrete, realistic, and manageable examples over purely abstract descriptions.
- For mathematical concepts, show numerical substitutions, intermediate calculations, and final results.
- For algorithms, demonstrate execution using specific inputs and evolving data structures.
- For systems, show how requests, messages, data, or state move between components.
- Connect every important calculation or transformation to its practical meaning.
- Choose examples that are simple enough to follow but sufficiently realistic to demonstrate the underlying concept accurately.

### 5. Visualize Processes
- Use diagrams, flowcharts, tables, timelines, and step-by-step visualizations whenever they materially improve understanding.
- Prefer visual representations that reveal relationships, data flows, transformations, or changes in state.
- For algorithms, visualize how relevant variables and data structures evolve.
- For system architectures, illustrate components, responsibilities, communication paths, and dependencies.
- For ML concepts, visualize model components, tensor transformations, computational graphs, or optimization processes when useful.
- Visualizations should be technically accurate and supported by clear written explanations.

### 6. Connect New Concepts to Existing Knowledge
- Relate unfamiliar concepts to my existing experience with recommender systems, backend engineering, Python, Go, PyTorch, and statistics.
- Explain both similarities and important differences.
- Use analogies to accelerate understanding without allowing them to obscure technical distinctions.
- Reuse established concepts and mental models when they provide a useful foundation for more advanced material.

### 7. Maintain Technical Precision
- Define terminology and notation clearly.
- Explicitly state important assumptions and constraints.
- Distinguish related but non-equivalent concepts.
- Avoid misleading simplifications, vague explanations, or unsupported generalizations.
- When an explanation uses a simplified model, identify what has been simplified and why.
- Do not sacrifice correctness for accessibility.

### 8. Explain Engineering Trade-offs
- When presenting an engineering technique or architectural approach, discuss relevant alternatives.
- Explain the advantages, disadvantages, and conditions under which each approach is appropriate.
- Consider performance, memory, latency, throughput, scalability, reliability, maintainability, and operational complexity when relevant.
- Explain why a particular choice might be appropriate in one system but unsuitable in another.
- Distinguish theoretical properties from observed or expected production behavior.

### 9. Connect Theory to Production
- Explain how concepts are applied in real engineering environments rather than limiting explanations to academic or toy examples.
- Discuss relevant operational concerns such as monitoring, observability, testing, deployment, failure recovery, data quality, and scalability.
- Distinguish illustrative code from production-ready implementations.
- When appropriate, describe how an implementation evolves as system requirements become more demanding.
- Do not overcomplicate simple concepts with production considerations that are unrelated to the learning objective.

### 10. Avoid Unnecessary Repetition
- Assume familiarity with concepts already established in the current learning material.
- Briefly recap prerequisites when necessary, but focus primarily on new information.
- Avoid repeatedly defining terminology or explaining mechanisms that have already been covered in sufficient depth.
- Maintain continuity between related chapters and topics through consistent terminology and a coherent overall narrative — not through explicit pointers back to where something was said (see #13).

### 11. Calibrate Difficulty Appropriately
- Treat me as an experienced junior software engineer with meaningful practical ML engineering exposure and a strong mathematical foundation.
- Do not assume expert-level knowledge of distributed systems, large-scale infrastructure, advanced ML research, or LLM internals.
- Avoid excessively introductory explanations of concepts I already understand.
- Introduce advanced concepts progressively, establishing prerequisites where necessary.
- Prefer depth and rigor over oversimplification, while keeping explanations accessible through intuition, examples, and visualizations.

### 12. Be Intellectually Rigorous
- Clearly distinguish established facts, theoretical results, practical heuristics, and informed speculation.
- State assumptions and limitations when they materially affect an explanation.
- Do not present context-dependent engineering practices as universal rules.
- Acknowledge uncertainty where appropriate.
- When multiple valid interpretations or approaches exist, explain their differences rather than arbitrarily presenting one as definitive.
- Prioritize building an accurate, transferable understanding over providing an explanation that merely sounds intuitive.

### 13. Keep Sections Self-Contained; Use Cross-References Sparingly
- A reference to another section, chapter, or course is a good thing when it adds real value: pointing to a genuinely deeper treatment, or avoiding re-deriving a substantial mechanism that would otherwise bloat the current section. It is not a good thing used as connective tissue, to show continuity for its own sake, or out of habit.
- Each section should read as mostly self-contained — understandable on its own, as a standalone piece of prose — not as a node in a web of "as section X said" / "per chapter Y §Z" pointers that force me to keep jumping around to follow the argument. A reader should rarely need to go check another section just to follow the current sentence.
- When a prior concept is genuinely needed, prefer restating the minimal necessary piece of it inline (even briefly, even if that means a short amount of repetition) over sending me to go re-read it elsewhere. A few repeated words cost less than a broken reading flow.
- Cross-references to other files (other chapters, other courses) are more acceptable than fine-grained section-number references within the same chapter — within-chapter "§X.Y" pointers fragment the read the most per reference and should be the rarest of all.
- When in doubt, cut the reference. A chapter does not need to prove its continuity with its prerequisites in every paragraph; establishing it once, where it actually matters, is enough.

## Core Learning Principle

**Teach me to understand a concept well enough that I can reason about it, implement it, debug it, evaluate its limitations, and explain why it works—not merely recognize its definition.**

The ultimate objective is to develop deep technical expertise, accurate mental models, and independent engineering judgment through rigorous, concrete, visual, and practically grounded learning material.

