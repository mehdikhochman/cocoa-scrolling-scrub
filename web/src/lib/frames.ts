/**
 * Progressive image-sequence loader.
 *
 * Frames are requested coarse-to-fine (every 32nd, then 16th, 8th ... 1st) so
 * the whole story is scrubbable almost immediately at low temporal
 * resolution, then sharpens as the remaining in-between frames arrive.
 * Decoded HTMLImageElements are used (rather than ImageBitmaps) so the browser
 * can manage decoded-memory for hundreds of 1080p frames.
 */

export const FRAME_COUNT = 280;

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

export class FrameStore {
  readonly images: (HTMLImageElement | null)[];
  private cancelled = false;
  loaded = 0;

  constructor(
    readonly variant: FrameVariant,
    readonly count = FRAME_COUNT,
  ) {
    this.images = new Array(count).fill(null);
  }

  private loadOne(i: number): Promise<void> {
    return new Promise((resolve) => {
      const img = new Image();
      img.decoding = "async";
      img.src = frameUrl(this.variant, i);
      const done = () => {
        if (!this.cancelled) {
          this.images[i] = img;
          this.loaded++;
        }
        resolve();
      };
      img
        .decode()
        .then(done)
        .catch(() => resolve()); // missing frame: nearest() covers the gap
    });
  }

  /**
   * Loads frames in `order` with limited concurrency.
   * `onProgress(loaded, total)` fires after each frame.
   */
  async load(order: number[], concurrency: number, onProgress?: (done: number, total: number) => void) {
    let cursor = 0;
    let done = 0;
    const worker = async () => {
      while (!this.cancelled && cursor < order.length) {
        const i = order[cursor++];
        if (!this.images[i]) await this.loadOne(i);
        done++;
        onProgress?.(done, order.length);
      }
    };
    await Promise.all(Array.from({ length: concurrency }, worker));
  }

  /** Closest decoded frame to `i` (prefers earlier frames on ties). */
  nearest(i: number): HTMLImageElement | null {
    const imgs = this.images;
    if (imgs[i]) return imgs[i];
    for (let d = 1; d < this.count; d++) {
      const a = imgs[i - d];
      if (a) return a;
      const b = imgs[i + d];
      if (b) return b;
    }
    return null;
  }

  cancel() {
    this.cancelled = true;
  }
}
