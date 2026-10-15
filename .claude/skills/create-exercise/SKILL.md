---
name: create-exercise
description: Create a self-contained hands-on coding exercise for a chapter (README, exercise.md, Makefile with setup/test/run/clean, tests, reference solution, data), verified by running the solution against the tests. Use when the learner wants to practice a chapter's theory in code.
argument-hint: @content/courses/<course>/NN_<chapter>.md [<section>, <section> ...]
---

# Create a hands-on exercise

Read `study_framework.md` (Hands-on Coding Exercises) and `learner.md` (practical, production-oriented, API decisions left to the learner). Read the whole chapter; the exercise practices its theory, optionally only the given sections.

## 1. Design

Decide and state before writing:
- **What is built**: an end-to-end, realistic implementation (a small service, pipeline, model, protocol implementation), not isolated one-liners. Sub-exercises build on each other.
- **Language**: Python, Go, C++, or Java, whichever matches the chapter (gRPC chapter: Go or Python with a protobuf toolchain; C++ chapter: C++ with CMake).
- **What is given vs. decided by the learner**: give skeletons only where designing the interface teaches nothing; otherwise the learner designs the API and the tests exercise behaviour through a thin, documented entry point.
- **Data**: if needed, a populated SQLite `.db` with a proper data model (or CSV plus ingest script when direct population is impossible). Curated and clean; generate it with a script that is kept in the directory.

If the chapter admits several very different exercises, offer two or three options with AskUserQuestion.

## 2. Build `hands_on_coding/<course>/NN_<chapter>/`

- `README.md`: what the exercise is, prerequisites (chapter sections), setup, how to run tests and the program, directory layout, and a note that `solution/` is for after finishing.
- `exercise.md`: the task and sub-exercises in order, each with the chapter sections it practices, acceptance criteria, and hints that do not give the design away.
- `Makefile`: `setup` (creates the local environment and installs everything into the directory: venv, go mod download, cmake build dir), `test`, `run`, `clean`. No system-wide installs. Optionally `test-solution` to run the tests against `solution/`.
- `tests/`: the tests the learner runs; they are the definition of done. Readable, named by sub-exercise.
- `solution/`: a complete reference implementation that passes the tests.
- Learner workspace: a `src/` (or language-appropriate) directory with the agreed skeleton or an empty package.
- `.gitignore` for the environment and build artefacts.

## 3. Verify

Run `make setup`, then the tests against `solution/`, then `make clean`, inside the exercise directory. Fix until green. If the sandbox lacks a toolchain, say exactly which step could not be verified instead of claiming success.

## 4. Finish

Run `make lint` from the repository root and fix what it reports. Summarize the exercise, the sub-exercises, and the verification result.
