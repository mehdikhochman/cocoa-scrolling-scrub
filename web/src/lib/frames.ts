/**
 * Progressive image-sequence loader.
 *
 * Frames are requested coarse-to-fine (every 32nd, then 16th, 8th ... 1st) so
 * the whole story is scrubbable almost immediately at low temporal
 * resolution, then sharpens as the remaining in-between frames arrive.
 * Every frame is kept compressed (a few MB in total). Only a window of frames
 * around the playhead is decoded, ahead of time and off the main thread, into
 * ImageBitmaps: decoded, all 559 desktop frames would need ~4.6 GB, so the
 * browser would drop some and re-decode them synchronously mid-scroll (jank).
 */

/** Story time is counted in frames of the 30 fps film: 0 .. FILM_FRAMES - 1. */
export const FILM_FRAMES = 280;
/** Images per film frame: 2 with the rendered in-betweens (60 fps sequence). */
export const SUB = 2;
/** Images in the sequence. */
export const FRAME_COUNT = (FILM_FRAMES - 1) * SUB + 1;

export type FrameVariant = "desktop" | "mobile";

export function frameUrl(variant: FrameVariant, index: number) {
  const n = String(index + 1).padStart(4, "0");
  return variant === "desktop" ? `/frames/frame_${n}.webp` : `/frames/mobile/frame_${n}.webp`;
}

export function pickVariant(): FrameVariant {
  if (typeof window === "undefined") return "desktop";
  const nav = navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } };
  const slow = nav.connection?.saveData || /(^|-)2g$/.test(nav.connection?.effectiveType ?? "");
  const small = Math.min(window.innerWidth, window.innerHeight) < 700 || window.innerWidth < 900;
  return slow || small ? "mobile" : "desktop";
}

export function progressiveOrder(count: number, first: number[] = []) {
  const seen = new Set<number>();
  const out: number[] = [];
  const push = (i: number) => {
    if (i >= 0 && i < count && !seen.has(i)) {
      seen.add(i);
      out.push(i);
    }
  };
  first.forEach(push);
  push(count - 1);
  for (const stride of [32, 16, 8, 4, 2, 1]) {
    for (let i = 0; i < count; i += stride) push(i);
  }
  return out;
}

/** Decoded frames kept around the playhead, in the direction of travel
 *  (~0.7 s ahead at 60 images/s). */
const AHEAD = 40;
const BEHIND = 12;
const DECODERS = 4;

export class FrameStore {
  private readonly blobs: (Blob | null)[];
  private readonly bitmaps = new Map<number, ImageBitmap>();
  private readonly decoding = new Set<number>();
  private center = 0;
  private dir = 1;
  private cancelled = false;
  loaded = 0;
  /** Fires when a frame inside the window has been decoded. */
  onDecoded: (() => void) | null = null;

  constructor(
    readonly variant: FrameVariant,
    readonly count = FRAME_COUNT,
  ) {
    this.blobs = new Array(count).fill(null);
  }

  private async loadOne(i: number) {
    try {
      const res = await fetch(frameUrl(this.variant, i));
      if (!res.ok) return; // missing frame: nearest() covers the gap
      const blob = await res.blob();
      if (this.cancelled) return;
      this.blobs[i] = blob;
      this.loaded++;
      this.pump();
    } catch {
      /* network error: nearest() covers the gap */
    }
  }

  /**
   * Downloads frames in `order` with limited concurrency.
   * `onProgress(loaded, total)` fires after each frame.
   */
  async load(order: number[], concurrency: number, onProgress?: (done: number, total: number) => void) {
    let cursor = 0;
    let done = 0;
    const worker = async () => {
      while (!this.cancelled && cursor < order.length) {
        const i = order[cursor++];
        if (!this.blobs[i]) await this.loadOne(i);
        done++;
        onProgress?.(done, order.length);
      }
    };
    await Promise.all(Array.from({ length: concurrency }, worker));
  }

  private inWindow(i: number) {
    const d = (i - this.center) * this.dir;
    return d >= -BEHIND && d <= AHEAD;
  }

  /** Moves the decode window to frame `i`; frees bitmaps that fell out. */
  focus(i: number) {
    if (i === this.center) return;
    this.dir = i > this.center ? 1 : -1;
    this.center = i;
    for (const [k, bmp] of this.bitmaps) {
      if (!this.inWindow(k)) {
        bmp.close();
        this.bitmaps.delete(k);
      }
    }
    this.pump();
  }

  /** Starts decoding the closest missing frames of the window. */
  private pump() {
    if (this.cancelled) return;
    for (let d = 0; d <= AHEAD && this.decoding.size < DECODERS; d++) {
      for (const i of d === 0 ? [this.center] : [this.center + d * this.dir, this.center - d * this.dir]) {
        if (this.decoding.size >= DECODERS) break;
        if (i < 0 || i >= this.count || !this.inWindow(i)) continue;
        if (this.bitmaps.has(i) || this.decoding.has(i) || !this.blobs[i]) continue;
        this.decode(i);
      }
    }
  }

  private decode(i: number) {
    this.decoding.add(i);
    createImageBitmap(this.blobs[i]!)
      .then((bmp) => {
        if (this.cancelled || !this.inWindow(i)) bmp.close();
        else {
          this.bitmaps.set(i, bmp);
          this.onDecoded?.();
        }
      })
      .catch(() => {
        this.blobs[i] = null; // undecodable: treat as missing
      })
      .finally(() => {
        this.decoding.delete(i);
        this.pump();
      });
  }

  /** Decoded image `i`, if it is ready. */
  at(i: number): ImageBitmap | null {
    return this.bitmaps.get(i) ?? null;
  }

  /** Closest decoded frame to `i` (prefers the frame just behind on ties). */
  nearest(i: number): ImageBitmap | null {
    const hit = this.bitmaps.get(i);
    if (hit) return hit;
    let best: ImageBitmap | null = null;
    let bestD = Infinity;
    for (const [k, bmp] of this.bitmaps) {
      const d = Math.abs(k - i) + (k > i ? 0.5 : 0);
      if (d < bestD) {
        bestD = d;
        best = bmp;
      }
    }
    return best;
  }

  cancel() {
    this.cancelled = true;
    for (const bmp of this.bitmaps.values()) bmp.close();
    this.bitmaps.clear();
  }
}
