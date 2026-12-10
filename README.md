# OR IVOIRE — immersive scroll-driven 3D website

A scroll-scrubbed 3D film for **OR IVOIRE**, a fictional luxury chocolate brand from
Côte d'Ivoire. Tagline: *« De notre terre à l'excellence. »*

The story runs from a golden cocoa pod to a finished bar in black and gold packaging:

| # | Chapitre | Frames | What happens |
|---|----------|--------|--------------|
| 01 | L'origine | 1–56 | The pod comes out of the shadow and slowly turns |
| 02 | Le trésor | 57–112 | The pod splits into two shells and the pulp-coated beans burst out in an exploded view |
| 03 | La transformation | 113–168 | The beans spiral, roast, then melt into a ribbon of dark chocolate |
| 04 | L'excellence | 169–224 | The ribbon lays down and turns into segments; the embossed *OR IVOIRE* plaque appears |
| 05 | La signature | 225–280 | The bar turns, the black and gold-foil sleeve assembles around it, beans float |

![Scene previews](blender/renders/stills/light_preview_sheet.png)

## Repository layout

```
blender/
  or_ivoire.blend          editable scene, full animation baked as keyframes
  scripts/
    build_scene.py         procedural modelling, PBR shaders, lights, camera, animation bake
    gen_textures.py        packaging gold-foil artwork (Ivorian-inspired motifs)
    render.py              resumable frame renderer
    post.py                grade: ivory studio backdrop, warm shadows, WebP export (desktop + mobile)
    contact.py             contact sheets for review
    make_assets.py         collection cards (products on flat paper) + Open Graph image
  textures/                packaging masks + Poly Haven HDRI (CC0, "Studio Small 09")
  fonts/                   OFL fonts used in Blender
  renders/stills/          review stills and previews
web/                       Next.js 16 + TypeScript + Tailwind 4 + GSAP ScrollTrigger + Lenis
  public/frames/           frame_0001.webp … frame_0559.webp (1920×1080, 60 fps: 280 film frames + 279 in-betweens)
  public/frames/mobile/    lighter 1024×576 sequence
```

All 3D assets are made procedurally in Python. Nothing is a placeholder primitive:

- ridged, warty cocoa pod with cut faces and a cavity
- four bean variants
- a pulp → fermented → roasted bean shader
- a NURBS chocolate ribbon
- a bevelled segmented bar with lozenge motifs and embossed text
- a folding sleeve with gold hot-foil

## Rebuild the 3D sequence

You need Blender 5.3 (CPU Cycles works; a GPU is much faster) and Python with `numpy` and `pillow` for grading.

```bash
cd blender
blender -b --factory-startup -P scripts/build_scene.py      # rebuilds or_ivoire.blend
blender -b or_ivoire.blend -P scripts/render.py -- --frames 1-280 --samples 48 --gpu
blender -b or_ivoire.blend -P scripts/render.py -- --frames 1-279 --samples 48 --gpu --half
python scripts/post.py --seq60 --src renders/raw --dst ../web/public/frames --mobile ../web/public/frames/mobile
python scripts/make_assets.py --raw renders/raw --frames ../web/public/frames --web ../web/public
```

`--gpu` uses the first GPU Blender finds (OptiX/CUDA, HIP, Metal or oneAPI) and falls back to the CPU.
Existing frames are skipped, so you can stop and resume at any time.
Use `--frames 133-280` to render only part of the film.
`--half` renders the in-between of each frame and the next (subframe 0.5, written as
`frame_NNNNh.png`). `post.py --seq60` interleaves both into the 559-image 60 fps sequence;
without `--seq60` it grades the 280 whole frames only (30 fps, set `SUB = 1` in `web/src/lib/frames.ts`).

Renders are transparent PNGs with a shadow-catcher backdrop. `post.py` composites them
over the ivory studio paper. The frame edges equal the page colour `#F2EADB`, so the
canvas blends seamlessly into the site.

## Run the website

```bash
cd web
npm install
npm run dev        # http://localhost:3000
npm run build      # static export in web/out/
```

The site provides:

- a pinned fullscreen canvas
- constant-speed playback: inside the film, any gesture (wheel, trackpad, touch, keys), soft or
  hard, plays the film at one constant speed (60 images/s) for as long as it goes on, straight
  through the chapters, and eases to a halt shortly after it stops; the end of the film hands over
  to the page below, which scrolls normally (Lenis). Reduced motion keeps plain scrolling.
- frame scrubbing driven by GSAP ScrollTrigger
- progressive coarse-to-fine frame loading (1/32 → 1/1) with nearest-frame fallback; frames stay
  compressed and only a window around the playhead is decoded, off the main thread, into ImageBitmaps
- canvas resolution capped at the film's own detail (no 2x canvas on Retina screens)
- a minimal loading screen: the wordmark over a filling hairline
- headline reveals synced to exact frames (`web/src/lib/story.ts`)
- a minimal design: one sans-serif family (Instrument Sans), the wordmark in Cinzel as embossed
  on the bar in the film, a header with a single link, no decoration around the film
- per-chapter framing on desktop: the film slides and scales so each product stays clear of
  its headline (`FRAMING` in `Experience.tsx`, measured against the render alpha on 8 screen sizes)
- a lighter frame set on mobile, with focal-point cropping for portrait screens
- reduced motion support: chapter stills, no smoothing, no transforms

## Credits

- HDRI: *Studio Small 09* by Sergej Majboroda, [Poly Haven](https://polyhaven.com) (CC0)
- Fonts: Instrument Sans, Cinzel (site); Cinzel, Cormorant Garamond, Inter (Blender) (SIL Open Font License)
- OR IVOIRE is a fictional brand created for this demo.
