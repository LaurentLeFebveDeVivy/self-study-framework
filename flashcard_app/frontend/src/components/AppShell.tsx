import type { ReactNode } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router";
import { SyncStatusIndicator } from "./SyncStatusIndicator";
import { UpdatePrompt } from "./UpdatePrompt";

const LINKS = [
  // The study tab covers the deck screens below it too.
  {
    to: "/",
    label: "Study",
    matches: (path: string) => path === "/" || path.startsWith("/decks/"),
  },
  { to: "/browse", label: "Browse", matches: (path: string) => path.startsWith("/browse") },
  { to: "/settings", label: "Settings", matches: (path: string) => path.startsWith("/settings") },
];

function navClass(active: boolean) {
  return `flex min-h-12 min-w-0 flex-1 items-center justify-center rounded-lg text-sm font-medium md:flex-none md:justify-start md:px-3 md:text-base ${
    active ? "text-accent md:bg-field" : "text-muted"
  }`;
}

/** The frame of every screen except a study session, which uses the whole screen. */
export function AppShell() {
  const { pathname } = useLocation();
  return (
    <div className="flex min-h-dvh flex-col md:flex-row">
      <nav
        aria-label="Main"
        className="pb-safe fixed inset-x-0 bottom-0 z-30 flex border-t border-line bg-surface px-2 md:static md:w-52 md:flex-col md:gap-1 md:border-t-0 md:border-r md:p-3"
      >
        <p className="hidden px-3 py-2 text-lg font-semibold md:block">Flashcards</p>
        {LINKS.map((link) => {
          const active = link.matches(pathname);
          return (
            <Link
              key={link.to}
              to={link.to}
              aria-current={active ? "page" : undefined}
              className={navClass(active)}
            >
              {link.label}
            </Link>
          );
        })}
      </nav>
      <div className="pt-safe flex min-w-0 flex-1 flex-col pb-24 md:pb-6">
        <div className="mx-auto w-full max-w-3xl">
          <Outlet />
          <UpdatePrompt />
        </div>
      </div>
    </div>
  );
}

interface ScreenHeaderProps {
  title: string;
  /** Where the back button leads, or "history" for the previous screen. Top-level screens have none. */
  back?: { to: string; label: string } | "history";
  action?: ReactNode;
}

const BACK_CLASS =
  "-ml-2 flex size-11 shrink-0 items-center justify-center rounded-lg text-2xl text-accent";

export function ScreenHeader({ title, back, action }: ScreenHeaderProps) {
  const navigate = useNavigate();
  return (
    <header className="flex min-h-14 items-center gap-1 px-3">
      {back === "history" && (
        <button
          type="button"
          aria-label="Back"
          onClick={() => void navigate(-1)}
          className={BACK_CLASS}
        >
          ‹
        </button>
      )}
      {back && back !== "history" && (
        <Link to={back.to} aria-label={`Back to ${back.label}`} className={BACK_CLASS}>
          ‹
        </Link>
      )}
      <h1
        className={`min-w-0 flex-1 font-bold ${title.length > 24 ? "line-clamp-2 py-1 text-xl leading-tight" : "truncate text-2xl"}`}
      >
        {title}
      </h1>
      {action}
      <SyncStatusIndicator />
    </header>
  );
}
