import { marked } from "marked";
import markedKatex from "marked-katex-extension";
import { useMemo } from "react";
import "katex/dist/katex.min.css";

// GFM markdown plus LaTeX math: inline $...$ and display $$...$$.
marked.use(markedKatex({ throwOnError: false, nonStandard: true }));
marked.setOptions({ gfm: true, breaks: false });

/** Renders trusted local markdown (our own flashcard files) as HTML. */
export function Markdown({ text, className }: { text: string; className?: string }) {
  const html = useMemo(() => marked.parse(text) as string, [text]);
  return <div className={`markdown ${className ?? ""}`} dangerouslySetInnerHTML={{ __html: html }} />;
}
