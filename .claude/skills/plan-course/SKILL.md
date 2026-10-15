---
name: plan-course
description: Define and scope a new course through an interview with the learner, then write content/courses/<course>/plan.md and the planned chapter stubs. Use when the learner wants to start a new course or says "plan a course on X".
argument-hint: <course topic or name>
---

# Plan a course

Read `study_framework.md` (Courses, Chapters, Skills > plan-course) and `learner.md` fully before starting. The plan is the contract `/create-course` writes against, so precision here saves rework later.

## 1. Interview

Ask with AskUserQuestion, a few questions at a time, until the picture is clear. Always cover:

1. What is the learner's goal or aspiration for this course? What should they be able to do afterwards?
2. Which topics must be included at the very least?
3. Should chapters be an easy, intuitive, high-level read, or a detailed, highly technical read?
4. How strong should mathematical rigor be? (Critical for ML or statistical topics. `learner.md` says rigor is welcome; confirm for this course.)
5. Anything in `learner.md` that is unclear or insufficient for this course (e.g. prior exposure to the topic). If an answer matters for future content, propose a concrete block to add to `learner.md` and add it on approval.

The learner has gaps they cannot see. Proactively propose prerequisite or adjacent chapters they did not ask for (e.g. parameter-efficient fine-tuning for an embedding-models course) and explain why.

## 2. Chapter selection

Before detailed planning, present:
- The proposed chapters in dependency order, each with one or two sentences on what it covers and why it earns its keep.
- Chapters considered but excluded, with the reason.

Let the learner include, exclude, merge, or reorder. Iterate until agreed.

## 3. Write the plan

Create `content/courses/<course>/plan.md` (course directory in `snake_case`):

```markdown
# Plan: <Course Title>

## Learner input
<summary of the interview answers: goal, must-have topics, depth, rigor, style notes>

## Chapters
### 01 <Chapter title>
<2 to 4 sentences: scope, why it earns its keep, prerequisites>
- [ ] 1. <Section title>: <one-line description, why it earns its keep>
  - [ ] 1.1 <Subsection>: <description>
- [ ] 2. ...
- [ ] (nice-to-have) 5. <Section>: <description>
```

Every section and subsection is marked `[ ]`. Nice-to-haves are labelled. Tell the learner to mark kept sections with `[X]`.

## 4. Create stubs

For every agreed chapter create `content/courses/<course>/NN_<chapter>.md` with `status: planned`:

```markdown
---
course: <course>
chapter: <N>
title: <Chapter Title>
tags: [<from content/tags.md>]
prerequisites: [<lower chapter numbers>]
status: planned
last_revised: <today>
---
# <Chapter Title>
```

Add missing tags to `content/tags.md` first. Run `make lint` and fix anything it reports.

Finish by telling the learner to mark the plan and then run `/create-course @content/courses/<course>/plan.md`.
