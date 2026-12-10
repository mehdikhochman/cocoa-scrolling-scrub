"use client";

import { useEffect, useRef, useState } from "react";
import gsap from "gsap";

/** The wordmark over a hairline that fills as the film loads, then fades away. */
export default function Loader({ progress, done }: { progress: number; done: boolean }) {
  const root = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  const [gone, setGone] = useState(false);
  const shown = useRef({ v: 0 });
  const [pct, setPct] = useState(0);

  // ease the bar so it never jumps
  useEffect(() => {
    const tw = gsap.to(shown.current, {
      v: done ? 1 : progress * 0.96,
      duration: done ? 0.4 : 0.8,
      ease: "power2.out",
      onUpdate: () => {
        const v = shown.current.v;
        if (bar.current) bar.current.style.transform = `scaleX(${v})`;
        setPct(Math.round(v * 100));
      },
    });
    return () => {
      tw.kill();
    };
  }, [progress, done]);

  useEffect(() => {
    if (!done || !root.current) return;
    const tw = gsap.to(root.current, {
      autoAlpha: 0,
      duration: 0.9,
      delay: 0.45,
      ease: "power2.inOut",
      onComplete: () => setGone(true),
    });
    return () => {
      tw.kill();
    };
  }, [done]);

  if (gone) return null;

  return (
    <div
      ref={root}
      className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-paper"
      role="status"
      aria-live="polite"
      aria-label={`Chargement, ${pct} %`}
    >
      <p className="mark text-[clamp(1.4rem,2.6vw,2rem)] text-ink" aria-hidden="true">
        OR IVOIRE
      </p>
      <div className="mt-8 h-px w-[min(12rem,40vw)] bg-line" aria-hidden="true">
        <div ref={bar} className="h-full origin-left scale-x-0 bg-ink" />
      </div>
    </div>
  );
}
