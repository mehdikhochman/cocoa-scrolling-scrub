"use client";

import { useEffect, useRef, useState } from "react";
import gsap from "gsap";

const WORD = "OR IVOIRE";

export default function Loader({ progress, done }: { progress: number; done: boolean }) {
  const root = useRef<HTMLDivElement>(null);
  const [gone, setGone] = useState(false);
  const shown = useRef(0);
  const [pct, setPct] = useState(0);

  // ease the displayed percentage so it never jumps
  useEffect(() => {
    const target = done ? 100 : Math.floor(progress * 96);
    const obj = { v: shown.current };
    const tw = gsap.to(obj, {
      v: target,
      duration: done ? 0.5 : 0.8,
      ease: "power2.out",
      onUpdate: () => {
        shown.current = obj.v;
        setPct(Math.round(obj.v));
      },
    });
    return () => {
      tw.kill();
    };
  }, [progress, done]);

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        ".ld-letter",
        { yPercent: 120, autoAlpha: 0 },
        { yPercent: 0, autoAlpha: 1, duration: 1.4, stagger: 0.07, ease: "power4.out", delay: 0.15 },
      );
      gsap.fromTo(".ld-tag", { autoAlpha: 0 }, { autoAlpha: 1, duration: 1.2, delay: 0.9 });
    }, el);
    return () => ctx.revert();
  }, []);

  useEffect(() => {
    if (!done || !root.current) return;
    const el = root.current;
    const tl = gsap.timeline({ delay: 0.55, onComplete: () => setGone(true) });
    tl.to(el.querySelectorAll(".ld-letter"), { yPercent: -110, duration: 0.9, stagger: 0.035, ease: "power3.in" })
      .to(el.querySelectorAll(".ld-fade"), { autoAlpha: 0, duration: 0.6 }, 0)
      .to(el, { clipPath: "inset(0% 0% 100% 0%)", duration: 1.1, ease: "power4.inOut" }, 0.55);
    return () => {
      tl.kill();
    };
  }, [done]);

  if (gone) return null;

  return (
    <div
      ref={root}
      className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-paper"
      style={{ clipPath: "inset(0% 0% 0% 0%)" }}
      role="status"
      aria-live="polite"
      aria-label={`Chargement de l'expérience, ${pct} %`}
    >
      <div className="flex overflow-hidden font-serif text-[clamp(2.6rem,7vw,5.5rem)] font-light tracking-[0.22em]" aria-hidden="true">
        {WORD.split("").map((ch, i) => (
          <span key={i} className={`ld-letter inline-block ${i >= 3 ? "gold-text" : "text-ink"}`} style={{ opacity: 0 }}>
            {ch === " " ? " " : ch}
          </span>
        ))}
      </div>
      <p className="ld-tag ld-fade mt-4 font-serif text-lg italic text-ink/60" style={{ opacity: 0 }}>
        De notre terre à l&apos;excellence.
      </p>

      <div className="ld-fade absolute bottom-[12vh] flex w-[min(320px,70vw)] flex-col items-center gap-4">
        <div className="relative h-px w-full bg-ink/10">
          <div className="absolute inset-y-0 left-0 bg-gold-deep transition-[width] duration-300" style={{ width: `${pct}%` }} />
        </div>
        <div className="flex w-full justify-between text-[0.6rem] uppercase tracking-[0.3em] text-ink/45">
          <span>Côte d&apos;Ivoire</span>
          <span className="tabular-nums text-gold-deep">{String(pct).padStart(3, "0")}</span>
        </div>
      </div>
    </div>
  );
}
