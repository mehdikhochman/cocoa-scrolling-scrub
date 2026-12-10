"use client";

import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import { FILM_FRAMES, FRAME_COUNT, FrameStore, SUB, pickVariant, progressiveOrder } from "@/lib/frames";
import { CHAPTERS, CHAPTER_STARTS, SCROLL_VH } from "@/lib/story";
import Nav from "./Nav";
import Loader from "./Loader";

const LAST = FILM_FRAMES - 1; // story time, in film frames
const BG = "#F2EADB"; // must match post.py BG_EDGE

/** Horizontal focal point of the product per frame, for portrait screens that
 *  only show the central part of the 16:9 film. */
function focalX(frame: number) {
  const t = Math.min(1, Math.max(0, (frame - 228) / 40));
  return 0.5 + 0.13 * t * t * (3 - 2 * t);
}

/** Desktop framing of the film, keyed by frame: scale (relative to fitting the
 *  viewport height) and offset (fraction of the viewport). Each chapter moves
 *  the product clear of its text block; the moves happen in the quiet frames
 *  between chapters. Measured against the rendered alpha on 8 viewport sizes. */
const FRAMING: [frame: number, k: number, ox: number, oy: number][] = [
  [0, 1, 0.1, 0],
  [54, 1, 0.1, 0],
  [64, 0.88, 0.2, -0.04], // le trésor: text left, open pod to the right
  [110, 0.88, 0.2, -0.04],
  [122, 1, 0.18, 0],
  [166, 1, 0.18, 0],
  [178, 0.9, 0, -0.09], // l'excellence: text bottom right, bar higher
  [226, 0.9, 0, -0.09],
  [240, 0.85, 0.08, 0], // la signature: wordmark left, bar and sleeve right
  [LAST, 0.85, 0.08, 0],
];

function framing(frame: number) {
  let i = 0;
  while (i < FRAMING.length - 2 && frame > FRAMING[i + 1][0]) i++;
  const [f0, k0, x0, y0] = FRAMING[i];
  const [f1, k1, x1, y1] = FRAMING[i + 1];
  const t = Math.min(1, Math.max(0, (frame - f0) / (f1 - f0 || 1)));
  const e = t * t * (3 - 2 * t);
  return { k: k0 + (k1 - k0) * e, ox: x0 + (x1 - x0) * e, oy: y0 + (y1 - y0) * e };
}

function chapterAt(frame: number) {
  let c = 0;
  for (let i = 0; i < CHAPTER_STARTS.length; i++) if (frame >= CHAPTER_STARTS[i] - 2) c = i;
  return c;
}

function Words({ text, wordClassName = "" }: { text: string; wordClassName?: string }) {
  return (
    <span aria-label={text} role="text">
      {text.split(" ").map((w, i) => (
        <span key={i} aria-hidden="true">
          <span className="line-mask">
            <span className={`word ${wordClassName}`}>{w}</span>
          </span>{" "}
        </span>
      ))}
    </span>
  );
}

export default function Experience() {
  const stageRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const chapterRefs = useRef<(HTMLDivElement | null)[]>([]);
  const railRef = useRef<HTMLOListElement>(null);
  const barRef = useRef<HTMLDivElement>(null);
  const hintRef = useRef<HTMLDivElement>(null);
  const gotoRef = useRef<(target: number | string) => void>(() => {});
  const [loadPct, setLoadPct] = useState(0);
  const [ready, setReady] = useState(false);
  const readyRef = useRef(false);

  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const stage = stageRef.current!;
    const canvas = canvasRef.current!;
    const ctx = canvas.getContext("2d", { alpha: false })!;
    const store = new FrameStore(pickVariant());

    // ------------------------------------------------------------ canvas
    let current = 0;
    let lastA: ImageBitmap | null = null;
    let lastB: ImageBitmap | null = null;
    let lastMix = -1;
    // Blending two images per refresh is trivial for a GPU; on a device that
    // cannot hold 60 fps while the film plays, it switches itself off.
    let blend = true;
    let slowTicks = 0;
    let raf = 0;

    const draw = (force = false) => {
      // `current` is story time in film frames (fractional while playing):
      // show the two images around it, the second blended in by the fraction,
      // so motion stays fluid at the display's refresh rate.
      const target = reduced ? CHAPTERS[chapterAt(Math.round(current))].still : current;
      const pos = Math.min(FRAME_COUNT - 1, Math.max(0, target * SUB));
      const i0 = Math.floor(pos);
      let mix = pos - i0;
      store.focus(Math.round(pos));
      let img = store.at(i0);
      let next = blend && mix > 0.02 ? store.at(i0 + 1) : null;
      if (!img || (next && mix > 0.98)) {
        img = next && mix > 0.98 ? next : store.nearest(Math.round(pos));
        next = null;
      }
      if (!next) mix = 0;
      if (!img) return;
      if (!force && img === lastA && next === lastB && Math.abs(mix - lastMix) < 0.02) return;
      lastA = img;
      lastB = next;
      lastMix = mix;
      const cw = canvas.width;
      const ch = canvas.height;
      const iw = img.width;
      const ih = img.height;
      const aspect = cw / ch;
      let s: number;
      let dx: number;
      let dy: number;
      if (aspect < 1) {
        // portrait: keep the central 56% of the film's width, sit it high so
        // headlines have room below.
        s = Math.max(cw / (iw * 0.56), (ch * 0.46) / ih);
        dx = cw / 2 - iw * s * focalX(target);
        dy = ch * 0.4 - (ih * s) / 2;
      } else {
        // landscape: fit the height, then slide the film away from the text.
        // Narrow (tablet) ratios get a smaller film so the 38vw text fits.
        const fr = framing(target);
        s = (ch / ih) * fr.k * Math.min(1, Math.max(0.8, aspect / 1.6));
        dx = cw / 2 - (iw * s) / 2 + fr.ox * cw;
        dy = ch / 2 - (ih * s) / 2 + fr.oy * ch;
      }
      const dw = iw * s;
      const dh = ih * s;
      ctx.fillStyle = BG;
      ctx.fillRect(0, 0, cw, ch);
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(img, dx, dy, dw, dh);
      if (next) {
        ctx.globalAlpha = mix;
        ctx.drawImage(next, dx, dy, dw, dh);
        ctx.globalAlpha = 1;
      }
      // The film's edges are the page colour, but objects leaving the frame
      // and soft shadows can touch them: on desktop, fade any edge on screen.
      if (aspect < 1) return;
      const feather = (x0: number, y0: number, x1: number, y1: number) => {
        const g = ctx.createLinearGradient(x0, y0, x1, y1);
        g.addColorStop(0, BG);
        g.addColorStop(1, "rgba(242,234,219,0)");
        ctx.fillStyle = g;
        ctx.fillRect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0) || dw, Math.abs(y1 - y0) || dh);
      };
      const fx = dw * 0.07;
      const fy = dh * 0.09;
      if (dx > 0) feather(dx, dy, dx + fx, dy);
      if (dx + dw < cw) feather(dx + dw, dy, dx + dw - fx, dy);
      if (dy > 0) feather(dx, dy, dx, dy + fy);
      if (dy + dh < ch) feather(dx, dy + dh, dx, dy + dh - fy);
    };

    const request = (f: number) => {
      current = f;
      if (!raf)
        raf = requestAnimationFrame(() => {
          raf = 0;
          draw();
        });
    };

    // Canvas resolution: never finer than the film itself. On a Retina screen
    // a full-DPR canvas would push ~3x the pixels every frame for no extra
    // detail (the frames are 1920 or 1024 px wide); text stays sharp in the DOM.
    const resize = () => {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const [iw, ih] = store.variant === "desktop" ? [1920, 1080] : [1024, 576];
      const filmCss =
        vw / vh < 1 ? Math.max(vw / 0.56, (vh * 0.46 * iw) / ih) : vh * (iw / ih) * Math.min(1, Math.max(0.8, vw / vh / 1.6));
      const dpr = Math.max(1, Math.min(window.devicePixelRatio || 1, 2, iw / filmCss));
      canvas.width = Math.round(vw * dpr);
      canvas.height = Math.round(vh * dpr);
      draw(true);
    };
    resize();
    window.addEventListener("resize", resize);

    // a frame closer to the playhead was just decoded: redraw
    store.onDecoded = () => request(current);

    // ------------------------------------------------------------ loading
    const stills = CHAPTERS.map((c) => c.still * SUB);
    const order = reduced ? stills : progressiveOrder(FRAME_COUNT, [0, ...stills]);
    // Critical set: first frame, chapter stills and a skeleton of one film frame in 16.
    const criticalCount = reduced ? order.length : Math.ceil(FILM_FRAMES / 16) + stills.length + 2;
    const critical = order.slice(0, criticalCount);
    const rest = order.slice(criticalCount);
    let alive = true;

    store
      .load(critical, 6, (d, t) => {
        if (!alive) return;
        setLoadPct(d / t);
        if (d === 1) draw(true);
      })
      .then(() => {
        if (!alive) return;
        draw(true);
        readyRef.current = true;
        setReady(true);
        return store.load(rest, 4);
      });

    // ------------------------------------------------------------ smooth scroll
    let lenis: Lenis | null = null;
    let drive: ((dt: number) => void) | null = null;
    const tick = (time: number, delta: number) => {
      drive?.(Math.min(0.05, delta / 1000));
      lenis?.raf(time * 1000);
      if (blend && lastB) {
        slowTicks = delta > 24 ? slowTicks + 1 : Math.max(0, slowTicks - 1);
        if (slowTicks > 10) blend = false;
      }
    };
    if (!reduced) {
      lenis = new Lenis({ lerp: 0.085, smoothWheel: true, syncTouch: false, autoRaf: false });
      lenis.on("scroll", ScrollTrigger.update);
      gsap.ticker.add(tick);
      gsap.ticker.lagSmoothing(0);
      lenis.stop();
    }
    document.documentElement.style.overflow = "hidden";

    // ------------------------------------------------------------ timeline
    const state = { frame: 0 };
    let activeChapter = -1;
    const setActive = (c: number) => {
      if (c === activeChapter) return;
      activeChapter = c;
      railRef.current?.querySelectorAll("li").forEach((li, i) => li.toggleAttribute("data-active", i === c));
    };
    setActive(0);

    const tl = gsap.timeline({
      defaults: { ease: "none" },
      scrollTrigger: {
        trigger: stage,
        start: "top top",
        end: () => `+=${window.innerHeight * SCROLL_VH}`,
        pin: true,
        scrub: true, // the motion itself is eased (Lenis + chapter stepping)
        invalidateOnRefresh: true,
        onUpdate: (self) => {
          if (barRef.current) barRef.current.style.transform = `scaleX(${self.progress})`;
        },
      },
    });

    tl.to(state, {
      frame: LAST,
      duration: LAST,
      ease: "none",
      onUpdate: () => {
        request(state.frame);
        setActive(chapterAt(Math.round(state.frame)));
      },
    }, 0);

    if (hintRef.current) tl.to(hintRef.current, { autoAlpha: 0, duration: 10 }, 2);

    const rise = reduced ? 0 : 105;
    const drift = reduced ? 0 : 26;
    const blur = reduced ? "blur(0px)" : "blur(8px)";

    CHAPTERS.forEach((c, i) => {
      const el = chapterRefs.current[i];
      if (!el) return;
      const words = el.querySelectorAll(".word");
      const fades = el.querySelectorAll("[data-fade]");
      if (i > 0) {
        tl.fromTo(el, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.01 }, c.inAt);
        tl.fromTo(words, { yPercent: rise }, { yPercent: 0, duration: 9, stagger: 1.1, ease: "power3.out" }, c.inAt);
        tl.fromTo(fades, { autoAlpha: 0, y: drift * 0.6 }, { autoAlpha: 1, y: 0, duration: 8, stagger: 2.5, ease: "power2.out" }, c.inAt + 4);
      }
      if (c.outAt < LAST) {
        tl.to(el, { autoAlpha: 0, y: -drift, filter: blur, duration: 9, ease: "power2.in" }, c.outAt - 9);
      }
    });
    // keep the very end of the scroll "held" on the final composition
    tl.to({}, { duration: 14 }, LAST);

    // ------------------------------------------------------------ constant-speed playback
    // Inside the film, a gesture never moves the film by its own size: while
    // the wheel, trackpad, finger or keyboard keeps going, soft or hard, the
    // film plays on at one constant speed, through the chapters without
    // stopping, and eases to a halt shortly after the gesture ends.
    const st = tl.scrollTrigger!;
    const STOPS = [0, ...CHAPTERS.map((c) => c.still)];
    const FPS = 30; // film frames per second (60 images per second)
    const HOLD = LAST + 14;
    const span = () => st.end - st.start;
    const yOf = (frame: number) => st.start + (frame / HOLD) * span() + 1;
    const frameAt = () => ((lenis ? lenis.scroll : window.scrollY) - st.start) / span() * HOLD;
    const inFilm = () => (lenis ? lenis.scroll : window.scrollY) < st.end - 4;
    const ease = (t: number) => -(Math.cos(Math.PI * t) - 1) / 2;

    // the playhead, in film frames, and its velocity, in frames per second
    let head = 0;
    let vel = 0;
    let dir = 0;
    let driveUntil = 0;
    let driving = false;
    const push = (d: 1 | -1, ms: number) => {
      const now = performance.now();
      if (!driving) {
        head = Math.min(HOLD, Math.max(0, frameAt()));
        driving = true;
        busyToken++; // take over from a navigation glide
        busy = false;
      }
      if (d !== dir) driveUntil = 0;
      dir = d;
      driveUntil = Math.max(driveUntil, now + ms);
    };
    drive = (dt) => {
      if (!driving || !lenis) return;
      const on = performance.now() < driveUntil;
      const target = on ? dir * FPS : 0;
      // eased start (~0.15 s) and stop (~0.25 s): no jerk, no overshoot
      const tau = on ? 0.12 : 0.16;
      vel += (target - vel) * (1 - Math.exp(-dt / tau));
      if (!on && Math.abs(vel) < 0.4) {
        vel = 0;
        driving = false;
        return;
      }
      head += vel * dt;
      if (head <= 0 || head >= HOLD) {
        head = Math.min(HOLD, Math.max(0, head));
        vel = 0;
        driving = false;
      }
      lenis.scrollTo(yOf(head), { immediate: true, force: true });
    };

    let busy = false;
    let busyToken = 0;
    const glide = (y: number, duration: number) => {
      if (!lenis) return window.scrollTo({ top: y });
      driving = false;
      vel = 0;
      const token = ++busyToken;
      busy = true;
      const release = () => {
        if (token === busyToken) busy = false;
      };
      lenis.scrollTo(y, { duration, easing: ease, lock: true, force: true, onComplete: release });
      window.setTimeout(release, duration * 1000 + 600); // in case onComplete never fires
    };
    const playTo = (frame: number) => {
      const frames = Math.abs(frame - frameAt());
      glide(yOf(frame), Math.min(2.2, Math.max(0.9, frames / (FPS * 2.5))));
    };

    let lastWheel = 0;
    const onWheel = (e: WheelEvent) => {
      if (e.ctrlKey) return; // pinch-zoom
      const dy = Math.abs(e.deltaY) >= Math.abs(e.deltaX) ? e.deltaY : 0;
      // the end of the film hands over to the page below, and back
      if (!driving && !busy && !inFilm()) return;
      e.preventDefault();
      e.stopImmediatePropagation(); // keep Lenis from scrolling by the gesture's size
      if (Math.abs(dy) < 1) return;
      const now = performance.now();
      const fresh = now - lastWheel > 250;
      lastWheel = now;
      // each event keeps the film playing a moment longer; a lone wheel
      // notch plays a short, visible stretch
      push(dy > 0 ? 1 : -1, fresh ? 420 : 200);
    };
    let touchY: number | null = null;
    let touchT = 0;
    let touchV = 0;
    const onTouchStart = (e: TouchEvent) => {
      touchY = inFilm() || driving ? e.touches[0].clientY : null;
      touchT = performance.now();
      touchV = 0;
    };
    const onTouchMove = (e: TouchEvent) => {
      if (touchY === null) return;
      if (e.cancelable) e.preventDefault();
      e.stopImmediatePropagation();
      const y = e.touches[0].clientY;
      const now = performance.now();
      const d = touchY - y;
      if (Math.abs(d) < 2) return;
      touchV = d / Math.max(8, now - touchT); // px per ms
      touchY = y;
      touchT = now;
      push(d > 0 ? 1 : -1, 160);
    };
    const onTouchEnd = () => {
      if (touchY === null) return;
      touchY = null;
      // a flick carries on for a moment, at the same constant speed
      if (Math.abs(touchV) > 0.3) push(touchV > 0 ? 1 : -1, Math.min(900, Math.abs(touchV) * 500));
    };
    const onKey = (e: KeyboardEvent) => {
      if (!inFilm() || e.altKey || e.ctrlKey || e.metaKey) return;
      const el = e.target as HTMLElement | null;
      if (el?.closest("input, textarea, select, [contenteditable]")) return;
      if (e.key === " " && el?.closest("button, a")) return; // Space activates the focused control
      const arrow = e.key === "ArrowDown" || e.key === "ArrowUp";
      const down = e.key === "ArrowDown" || e.key === "PageDown" || (e.key === " " && !e.shiftKey);
      const up = e.key === "ArrowUp" || e.key === "PageUp" || (e.key === " " && e.shiftKey);
      if (!down && !up && e.key !== "Home") return;
      e.preventDefault();
      if (e.key === "Home") playTo(0);
      else push(down ? 1 : -1, arrow ? 600 : 1500);
    };
    if (lenis) {
      window.addEventListener("wheel", onWheel, { passive: false, capture: true });
      window.addEventListener("touchstart", onTouchStart, { passive: true, capture: true });
      window.addEventListener("touchmove", onTouchMove, { passive: false, capture: true });
      window.addEventListener("touchend", onTouchEnd, { capture: true });
      window.addEventListener("keydown", onKey);
    }

    // ------------------------------------------------------------ navigation
    gotoRef.current = (target) => {
      if (typeof target === "number") {
        // menu links jump to the nearest chapter still
        const f = STOPS.reduce((a, b) => (Math.abs(b - target) < Math.abs(a - target) ? b : a));
        if (lenis) playTo(f);
        else window.scrollTo({ top: yOf(f) });
        return;
      }
      const node = document.querySelector(target) as HTMLElement | null;
      if (!node) return;
      const y = node.getBoundingClientRect().top + window.scrollY;
      if (lenis) glide(y, 2.2);
      else window.scrollTo({ top: y });
    };

    const onReady = () => {
      document.documentElement.style.overflow = "";
      lenis?.start();
      ScrollTrigger.refresh();
      const first = chapterRefs.current[0];
      if (first && !reduced) {
        gsap.fromTo(first.querySelectorAll(".word"), { yPercent: 110 }, { yPercent: 0, duration: 1.6, stagger: 0.08, ease: "power4.out", delay: 0.35 });
        gsap.fromTo(first.querySelectorAll("[data-fade]"), { autoAlpha: 0, y: 18 }, { autoAlpha: 1, y: 0, duration: 1.4, stagger: 0.15, ease: "power3.out", delay: 0.8 });
        if (hintRef.current) gsap.fromTo(hintRef.current, { autoAlpha: 0 }, { autoAlpha: 1, duration: 1.2, delay: 1.6 });
      }
    };
    const poll = window.setInterval(() => {
      if (readyRef.current) {
        window.clearInterval(poll);
        onReady();
      }
    }, 50);

    return () => {
      alive = false;
      window.clearInterval(poll);
      store.cancel();
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
      tl.scrollTrigger?.kill();
      tl.kill();
      gsap.ticker.remove(tick);
      window.removeEventListener("wheel", onWheel, { capture: true });
      window.removeEventListener("touchstart", onTouchStart, { capture: true });
      window.removeEventListener("touchmove", onTouchMove, { capture: true });
      window.removeEventListener("touchend", onTouchEnd, { capture: true });
      window.removeEventListener("keydown", onKey);
      lenis?.destroy();
      document.documentElement.style.overflow = "";
    };
  }, []);

  const goto = (t: number | string) => gotoRef.current(t);

  return (
    <>
      <Loader progress={loadPct} done={ready} />
      <Nav onNavigate={goto} />

      <section aria-label="L'histoire d'OR IVOIRE, de la cabosse à la tablette" className="relative">
        <div ref={stageRef} className="relative h-[100svh] w-full overflow-hidden bg-paper">
          <canvas
            ref={canvasRef}
            className="absolute inset-0 h-full w-full"
            role="img"
            aria-label="Animation 3D : une cabosse de cacao dorée s'ouvre, ses fèves se transforment en chocolat puis en tablette OR IVOIRE."
          />

          {/* soft edge grade so overlay text always reads */}
          <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(120%_80%_at_50%_45%,transparent_55%,rgba(242,234,219,0.6)_100%)]" />

          {/* chapters */}
          {CHAPTERS.map((c, i) => {
            const isSig = c.id === "signature";
            const pos =
              c.align === "left"
                ? "md:left-[7vw] md:right-auto md:text-left md:items-start"
                : c.align === "right"
                  ? "md:right-[9vw] md:left-auto md:text-right md:items-end"
                  : "md:left-1/2 md:-translate-x-1/2 md:text-center md:items-center";
            return (
              <div
                key={c.id}
                id={`chapitre-${c.id}`}
                ref={(el) => {
                  chapterRefs.current[i] = el;
                }}
                className={`pointer-events-none absolute inset-x-6 bottom-[9svh] flex flex-col items-start text-left ${pos} ${
                  isSig ? "md:bottom-auto md:top-1/2 md:-translate-y-1/2 md:max-w-[34vw]" : "md:bottom-[11vh] md:max-w-[min(38rem,38vw)]"
                }`}
                style={i > 0 ? { visibility: "hidden", opacity: 0 } : undefined}
              >
                <p data-fade className="eyebrow mb-5 flex items-center gap-4">
                  <span className="tabular-nums">{c.index}</span>
                  <span className="inline-block h-px w-10 bg-gold-deep/70" />
                  <span>{c.label}</span>
                </p>
                {isSig ? (
                  <>
                    <h2 className="font-serif text-[clamp(2.8rem,5.4vw,5.6rem)] font-normal leading-[0.95] tracking-[0.06em]">
                      <Words text={c.title} wordClassName="gold-text" />
                    </h2>
                    <p data-fade className="mt-5 font-serif text-[clamp(1.35rem,2.4vw,2.1rem)] italic text-ink/90">
                      {c.body}
                    </p>
                    <div data-fade className="hairline mt-8 w-56" />
                    <div data-fade className="pointer-events-auto mt-9">
                      <button type="button" className="btn-gold" onClick={() => goto("#collection")}>
                        Découvrir la collection
                        <span className="arrow" aria-hidden="true">
                          →
                        </span>
                      </button>
                    </div>
                  </>
                ) : (
                  <>
                    <h2 className="font-serif text-[clamp(2.1rem,4.4vw,4.6rem)] font-normal leading-[1.02] tracking-[-0.015em] text-ink">
                      <Words text={c.title} />
                    </h2>
                    <p data-fade className="mt-6 max-w-[30rem] text-[0.95rem] font-light leading-relaxed text-ink/70 md:text-base">
                      {c.body}
                    </p>
                  </>
                )}
              </div>
            );
          })}

          {/* chapter rail */}
          <ol
            ref={railRef}
            aria-label="Chapitres"
            className="absolute right-6 top-1/2 hidden -translate-y-1/2 flex-col gap-5 md:flex"
          >
            {CHAPTERS.map((c) => (
              <li key={c.id} className="group">
                <button
                  type="button"
                  onClick={() => goto(c.still)}
                  className="flex items-center justify-end gap-3 text-[0.65rem] tracking-[0.3em] text-ink/35 transition-colors duration-500 hover:text-ink/80 group-data-[active]:text-gold-deep"
                  aria-label={`Chapitre ${c.index} — ${c.label}`}
                >
                  <span className="opacity-0 transition-opacity duration-500 group-hover:opacity-100">
                    {c.label}
                  </span>
                  <span className="tabular-nums">{c.index}</span>
                  <span className="block h-px w-4 bg-current transition-all duration-500 group-data-[active]:w-9" />
                </button>
              </li>
            ))}
          </ol>

          {/* scroll hint */}
          <div
            ref={hintRef}
            className="pointer-events-none absolute bottom-7 left-1/2 hidden -translate-x-1/2 flex-col items-center gap-3 md:flex"
            style={{ opacity: 0 }}
          >
            <span className="eyebrow text-[0.6rem] text-ink/55">Faites défiler</span>
            <span className="relative block h-10 w-px overflow-hidden bg-ink/15">
              <span className="absolute inset-x-0 top-0 h-1/2 animate-[scrollcue_2.2s_cubic-bezier(.65,0,.35,1)_infinite] bg-gold-deep" />
            </span>
          </div>

          {/* film progress */}
          <div className="absolute inset-x-0 bottom-0 h-px bg-ink/5">
            <div ref={barRef} className="h-full origin-left scale-x-0 bg-gold-deep/60" />
          </div>
        </div>
      </section>
    </>
  );
}
