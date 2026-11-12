import type { Ref } from "react";
import type { CardRecord } from "../db/types";
import { Markdown } from "./Markdown";

function Chip({ children, strong = false }: { children: React.ReactNode; strong?: boolean }) {
  return (
    <span
      className={`rounded-full px-2 py-0.5 text-xs ${strong ? "bg-accent text-on-accent" : "bg-field text-muted"}`}
    >
      {children}
    </span>
  );
}

export function CardMeta({ card }: { card: CardRecord }) {
  return (
    <div className="flex flex-wrap gap-1.5" aria-label="Card details">
      <Chip strong={card.kind === "explain"}>{card.kind}</Chip>
      {card.source && <Chip>§{card.source}</Chip>}
      {card.section && <Chip>{card.section}</Chip>}
      {card.tags.map((tag) => (
        <Chip key={tag}>{tag}</Chip>
      ))}
    </div>
  );
}

interface CardContentProps {
  card: CardRecord;
  revealed: boolean;
  answerRef?: Ref<HTMLDivElement>;
}

export function CardContent({ card, revealed, answerRef }: CardContentProps) {
  return (
    <article className="flex flex-col gap-4">
      <CardMeta card={card} />
      <Markdown text={card.question} className="text-lg font-medium" />
      {card.kind === "explain" && !revealed && (
        <p className="text-sm text-muted">
          Explain it in your own words, then compare with the points on the back.
        </p>
      )}
      {revealed && (
        <div ref={answerRef} className="scroll-mt-4 border-t border-line pt-4">
          <h2 className="sr-only">Answer</h2>
          <Markdown text={card.answer} />
        </div>
      )}
    </article>
  );
}
