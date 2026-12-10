"use client";

/** Wordmark and one link: the film is the navigation. */
export default function Nav({ onNavigate }: { onNavigate: (t: number | string) => void }) {
  return (
    <header className="pointer-events-none fixed inset-x-0 top-0 z-40">
      <nav
        aria-label="Navigation principale"
        className="flex h-20 items-center justify-between px-6 md:h-24 md:px-[6vw]"
      >
        <button
          type="button"
          onClick={() => onNavigate(0)}
          className="mark pointer-events-auto text-[0.95rem] text-ink md:text-[1.05rem]"
          aria-label="OR IVOIRE, retour au début"
        >
          OR IVOIRE
        </button>
        <button
          type="button"
          onClick={() => onNavigate("#collection")}
          className="link pointer-events-auto text-[0.9375rem]"
        >
          Collection
        </button>
      </nav>
    </header>
  );
}
