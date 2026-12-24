---
name: review-chapter
description: Review one of the learner's hand-written chapters and report only what is clearly inconsistent, factually wrong, or missing (information the chapter's own scope requires but does not contain), each with its section, a quote, and evidence. Not a style or nit-pick review, and never edits the chapter. Use when the learner runs /review-chapter or asks to check a chapter for errors or gaps.
argument-hint: @content/courses/<course>/NN_<chapter>.md [sections]
---

# Review a chapter

Read `study_framework.md` (Chapters) and `learner.md`. The learner wrote this chapter by hand and will fix it by hand. Your job is to find the few things that really need fixing, with enough evidence that the learner can act on each one without redoing your research. **You never edit the chapter.**

The argument is a chapter `content/courses/<course>/NN_<chapter>.md`, optionally followed by section numbers to limit the review to. Read the chapter completely, in parts if it is long, even when the review is limited to some sections: an inconsistency often spans sections.

## 1. What counts as a finding

Exactly three kinds, and nothing else:

1. **Inconsistent.** The chapter contradicts itself: two sections disagree, a symbol or term changes meaning, a worked example does not match the formula it illustrates, numbers that do not add up, a figure described differently from what the text claims, a "therefore" that does not follow. Recompute every worked example and check every derivation step.
2. **Wrong.** A statement that is factually incorrect: a wrong definition, formula, number, behaviour, API, or causal claim. Before you report one, verify it against an authoritative source (official documentation, the original paper, a standard textbook) using web search, and cite it. Where a code block or a computation can be checked by running it, run it in the scratchpad. Your own memory alone is not evidence.
3. **Missing.** Information the chapter's own scope clearly requires, without which the learner would understand something wrongly or get stuck: a term used but never defined, a step whose omission hides the key idea of a derivation, a condition or caveat without which a stated rule is false in practice (for example, an ordering guarantee stated without saying it only holds within a partition), a concept the chapter relies on in later sections but never introduces. Judge "requires" against what the chapter sets out to cover, its headings and the course it belongs to, and against the learner's goals in `learner.md`, not against everything that could be said about the topic.

## 2. What is not a finding

Do not report: style, tone, wording, structure, or ordering preferences; typos and grammar, unless they change the meaning; formatting; "could also mention", "consider adding an example", "a diagram would help"; depth you would have chosen differently; simplifications that are standard for the level and not misleading; anything you are unsure about.

Sections with a heading but no body yet are drafts in progress, not missing content. Mention them once at the end, in a single line listing the section numbers, and nothing more.

**The bar for every finding:** a knowledgeable expert reviewer would flag it as a real error or gap, and the learner would believe or recall something wrong, or be unable to follow, without the fix. If a finding does not clearly pass, drop it. Fewer, certain findings are the goal; a review with no findings is a valid outcome and you say so plainly.

## 3. Procedure

1. Read the chapter and note candidate findings with their section and the exact sentence.
2. For a long chapter you may split the checking of candidates across sub-agents by section; you own the final filtering.
3. Try to refute each candidate before keeping it: re-read the surrounding text (the chapter may define or qualify it elsewhere), check whether the statement is a deliberate, labelled simplification, and verify wrong-statement candidates against sources. Keep only what survives.
4. If the chapter has a deck at `content/flashcards/<course>/NN_<chapter>.md`, find the cards whose `source` lies in a section with a finding.

## 4. Report

Group the findings under **Inconsistent**, **Wrong**, and **Missing**, most important first within each group; leave a group out when it is empty. For each finding:

- **Section** `N.M` and a short quote of the exact text (for Missing: where the information belongs and what in the chapter needs it),
- **Problem**: what is inconsistent, wrong, or missing, in one or two sentences,
- **Evidence**: the conflicting passage, the recomputation, or the source link,
- **Fix**: what would make it right, in one sentence. The learner writes the fix.

Then, only if applicable:

- **Could not verify**: at most three suspected serious errors you could not confirm or refute, each with what you checked. Omit trivial suspicions entirely.
- **Affected flashcards**: card ids grounded in sections with findings. They can be regenerated after the fix with `/create-flashcards @content/flashcards/<course>/raw/NN_<chapter>.md <ids>`.
- **Unwritten sections**: the one-line list of headings without a body.
