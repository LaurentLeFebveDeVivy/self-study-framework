import { Marked } from "marked";
import markedKatex from "marked-katex-extension";
import { useMemo } from "react";
import "katex/dist/katex.min.css";

// GFM plus LaTeX math: inline $...$ and display $$...$$.
const marked = new Marked({ gfm: true, breaks: false, async: false });
marked.use(markedKatex({ throwOnError: false, nonStandard: true }));

/** Renders card text. Decks are written in this repository, so their HTML is trusted. */
export function Markdown({ text, className = "" }: { text: string; className?: string }) {
  const html = useMemo(() => marked.parse(text) as string, [text]);
  return <div className={`markdown ${className}`} dangerouslySetInnerHTML={{ __html: html }} />;
}
