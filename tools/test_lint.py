"""Tests for tools/lint.py. Standard library only: python3 -m unittest discover -s tools"""

from __future__ import annotations

import contextlib
import io
import tempfile
import textwrap
import unittest
from pathlib import Path

import lint

CHAPTER = textwrap.dedent(
    """\
    # Model

    ## 1. Input

    ![diagram]({image})
    """
)

DECK = textwrap.dedent(
    """\
    ---
    course: coding_agents
    chapter: 1
    ---
    # Model

    ## 1. Input

    ### Q: What goes in?
    id: coding_agents-01-0001
    source: 1
    kind: recall

    Tokens.
    """
)


class LintTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write("content/tags.md", "- llm: language models\n")

    def write(self, relative: str, text: str = "") -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def lint(self) -> tuple[list[str], list[str]]:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            lint.main(self.root)
        lines = out.getvalue().splitlines()
        return ([line for line in lines if line.startswith("ERROR")],
                [line for line in lines if line.startswith("WARN")])

    def add_nested_course(self) -> None:
        self.write("content/courses/agentic_engineering/coding_agents/01_model.md",
                   CHAPTER.format(image="../../../../assets/agentic_engineering/coding_agents/01_model/a.png"))
        self.write("assets/agentic_engineering/coding_agents/01_model/a.png")

    def test_course_under_a_topic_is_linted_with_its_decks(self) -> None:
        self.add_nested_course()
        self.write("content/flashcards/agentic_engineering/coding_agents/01_model.md", DECK)
        self.write("content/flashcards/agentic_engineering/coding_agents/raw/01_model.md",
                   "- Q: What goes in? <!-- id: coding_agents-01-0001 -->\n")
        self.write("content/flashcards/agentic_engineering/coding_agents/retired_ids.txt",
                   "coding_agents-01-0002\n")

        self.assertEqual(self.lint(), ([], []))

    def test_deck_ids_use_the_course_name_not_the_topic(self) -> None:
        self.add_nested_course()
        self.write("content/flashcards/agentic_engineering/coding_agents/01_model.md",
                   DECK.replace("coding_agents", "agentic_engineering"))

        errors, _ = self.lint()

        self.assertTrue(any("frontmatter course 'agentic_engineering'" in e for e in errors), errors)
        self.assertTrue(any("must match coding_agents-01-NNNN" in e for e in errors), errors)

    def test_nested_chapter_errors_are_reported(self) -> None:
        self.write("content/courses/agentic_engineering/coding_agents/01_model.md", "no title\n")

        errors, _ = self.lint()

        self.assertTrue(any("01_model.md: expected exactly one" in e for e in errors), errors)

    def test_directory_inside_a_course_is_an_error(self) -> None:
        self.add_nested_course()
        self.write("content/courses/agentic_engineering/coding_agents/extra/02_tools.md", "# Tools\n")

        errors, _ = self.lint()

        self.assertTrue(any("coding_agents/extra: a course directory holds chapters" in e for e in errors), errors)

    def test_course_names_must_be_unique_across_topics(self) -> None:
        self.add_nested_course()
        self.write("content/courses/other/coding_agents/01_model.md", "# Model\n\n## 1. Input\n")

        errors, _ = self.lint()

        self.assertTrue(any("course name 'coding_agents' is also used" in e for e in errors), errors)

    def test_images_must_live_in_the_chapters_assets_directory(self) -> None:
        self.write("content/courses/agentic_engineering/coding_agents/01_model.md",
                   CHAPTER.format(image="../../../../assets/agentic_engineering/01_model/a.png"))
        self.write("assets/agentic_engineering/01_model/a.png")

        errors, _ = self.lint()

        self.assertTrue(any("is outside assets/agentic_engineering/coding_agents/01_model/" in e for e in errors),
                        errors)

    def test_decks_left_behind_after_moving_a_course_are_reported(self) -> None:
        self.add_nested_course()
        self.write("content/flashcards/coding_agents/01_model.md", DECK)

        errors, _ = self.lint()

        self.assertTrue(any("move this directory to content/flashcards/agentic_engineering/coding_agents" in e
                            for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
