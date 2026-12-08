"use client";

import { useEffect, useState } from "react";

const LINKS: { label: string; target: number | string }[] = [
  { label: "L'origine", target: 0 },
  { label: "Savoir-faire", target: 132 },
  { label: "La tablette", target: 204 },
  { label: "Collection", target: "#collection" },
];

export default function Nav({ onNavigate }: { onNavigate: (t: number | string) => void }) {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const go = (t: number | string) => {
    setOpen(false);
    onNavigate(t);
  };

  return (
    <header
      className={`fixed inset-x-0 top-0 z-40 transition-[background-color,backdrop-filter] duration-700 ${
        scrolled ? "bg-paper/35 backdrop-blur-md" : "bg-transparent"
      }`}
    >
      <nav aria-label="Navigation principale" className="mx-auto flex h-20 items-center justify-between px-6 md:px-[7vw]">
        <button type="button" onClick={() => go(0)} className="group flex items-baseline gap-3" aria-label="OR IVOIRE — retour au début">
          <span className="font-serif text-[1.35rem] font-medium tracking-[0.32em] text-ink">
            OR <span className="text-gold-deep">IVOIRE</span>
          </span>
        </button>

        <ul className="hidden items-center gap-10 md:flex">
          {LINKS.map((l) => (
            <li key={l.label}>
              <button
                type="button"
                onClick={() => go(l.target)}
                className="relative text-[0.68rem] uppercase tracking-[0.28em] text-ink/60 transition-colors duration-500 hover:text-ink after:absolute after:-bottom-2 after:left-0 after:h-px after:w-full after:origin-right after:scale-x-0 after:bg-gold-deep after:transition-transform after:duration-500 hover:after:origin-left hover:after:scale-x-100"
              >
                {l.label}
              </button>
            </li>
          ))}
        </ul>

        <button
          type="button"
          onClick={() => go("#collection")}
          className="hidden border border-gold-deep/50 px-5 py-2.5 text-[0.65rem] uppercase tracking-[0.28em] text-ink/85 transition-colors duration-500 hover:border-gold-deep hover:text-gold-deep md:inline-flex"
        >
          Boutique
        </button>

        <button
          type="button"
          className="flex h-10 w-10 flex-col items-end justify-center gap-[6px] md:hidden"
          aria-expanded={open}
          aria-controls="menu-mobile"
          aria-label={open ? "Fermer le menu" : "Ouvrir le menu"}
          onClick={() => setOpen((v) => !v)}
        >
          <span className={`block h-px bg-ink transition-all duration-500 ${open ? "w-6 translate-y-[3.5px] rotate-45" : "w-6"}`} />
          <span className={`block h-px bg-ink transition-all duration-500 ${open ? "w-6 -translate-y-[3.5px] -rotate-45" : "w-4"}`} />
        </button>
      </nav>

      <div
        id="menu-mobile"
        className={`fixed inset-0 top-20 bg-paper/96 backdrop-blur-xl transition-opacity duration-500 md:hidden ${
          open ? "opacity-100" : "pointer-events-none opacity-0"
        }`}
      >
        <ul className="flex flex-col gap-2 px-6 pt-10">
          {LINKS.map((l, i) => (
            <li key={l.label} className="border-b border-ink/10">
              <button
                type="button"
                onClick={() => go(l.target)}
                className="flex w-full items-baseline justify-between py-5 font-serif text-4xl font-light text-ink"
              >
                {l.label}
                <span className="font-sans text-[0.65rem] tracking-[0.3em] text-gold-deep">0{i + 1}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </header>
  );
}
