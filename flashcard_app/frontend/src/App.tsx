import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { BrowseView } from "./BrowseView";
import { DeckList } from "./DeckList";
import { StudyView } from "./StudyView";
import type { ChapterInfo, Stats, StudyScope } from "./types";

type View = { name: "decks" } | { name: "browse" } | { name: "study"; scope: StudyScope };

export default function App() {
  const [view, setView] = useState<View>({ name: "decks" });
  const [chapters, setChapters] = useState<ChapterInfo[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    Promise.all([api.chapters(), api.stats()])
      .then(([ch, st]) => { setChapters(ch); setStats(st); setError(null); })
      .catch((e) => setError(`Cannot reach the backend (is it running on :8000?): ${e}`));
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const exitStudy = () => { setView({ name: "decks" }); refresh(); };

  return (
    <div className="app">
      <header>
        <h1>⚡ Flashcards</h1>
        <nav>
          <button
            className={view.name === "decks" ? "active" : ""}
            onClick={() => { setView({ name: "decks" }); refresh(); }}
          >
            Decks
          </button>
          <button
            className={view.name === "browse" ? "active" : ""}
            onClick={() => setView({ name: "browse" })}
          >
            Browse
          </button>
        </nav>
        {stats && (
          <span className="stats-bar">
            {stats.due} due · {stats.new} new · {stats.reviews_today} reviews today
            {stats.reviews_today > 0 &&
              ` (${Math.round((100 * stats.correct_today) / stats.reviews_today)}% recalled)`}
            {stats.open_change_requests > 0 && (
              <span title="Apply them with /update-flashcards"> · {stats.open_change_requests} open change requests</span>
            )}
          </span>
        )}
      </header>

      {error && <p className="error banner">{error}</p>}

      {view.name === "decks" && (
        <DeckList
          chapters={chapters}
          onStudy={(scope) => setView({ name: "study", scope })}
          onIngested={refresh}
        />
      )}
      {view.name === "browse" && <BrowseView chapters={chapters} onChanged={refresh} />}
      {view.name === "study" && <StudyView scope={view.scope} onExit={exitStudy} onChanged={refresh} />}
    </div>
  );
}
