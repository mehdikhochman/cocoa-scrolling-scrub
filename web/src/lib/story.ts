/**
 * Story beats, expressed in frame numbers of the 280-frame Blender sequence
 * (0-based). Text animations are placed on the same timeline as the frame
 * scrub, so every headline lands on a precise moment of the 3D film.
 */

export type Chapter = {
  id: string;
  index: string;
  label: string;
  title: string;
  body: string;
  /** frame where the chapter's text starts entering / is fully gone */
  inAt: number;
  outAt: number;
  /** hero frame shown when the user prefers reduced motion */
  still: number;
  /** desktop placement of the text block */
  align: "left" | "right" | "center";
};

export const CHAPTERS: Chapter[] = [
  {
    id: "origine",
    index: "01",
    label: "L'origine",
    title: "Tout commence avec la terre.",
    body: "Sous la canopée de Soubré, chaque cabosse mûrit lentement, nourrie de soleil, de pluie tropicale et d'une terre rouge d'une rare générosité.",
    inAt: 0,
    outAt: 54,
    still: 39,
    align: "left",
  },
  {
    id: "tresor",
    index: "02",
    label: "Le trésor",
    title: "Un trésor né en Côte d'Ivoire.",
    body: "Ouverte à la main, la cabosse révèle ses fèves nacrées, enveloppées d'une pulpe douce : la promesse de tous les arômes à venir.",
    inAt: 66,
    outAt: 110,
    still: 91,
    align: "center",
  },
  {
    id: "transformation",
    index: "03",
    label: "La transformation",
    title: "La maîtrise sublime la nature.",
    body: "Six jours de fermentation, un séchage au soleil, une torréfaction lente. Le geste du maître chocolatier révèle des notes de fruits rouges et de bois précieux.",
    inAt: 120,
    outAt: 166,
    still: 149,
    align: "left",
  },
  {
    id: "excellence",
    index: "04",
    label: "L'excellence",
    title: "L'excellence prend forme.",
    body: "Conché soixante-douze heures, tempéré au degré près, chaque carré porte l'empreinte de la maison.",
    inAt: 178,
    outAt: 224,
    still: 204,
    align: "right",
  },
  {
    id: "signature",
    index: "05",
    label: "La signature",
    title: "OR IVOIRE",
    body: "De notre terre à l'excellence.",
    inAt: 240,
    outAt: 999,
    still: 279,
    align: "left",
  },
];

/** Frame at which each chapter "starts" (for the progress rail & nav jumps). */
export const CHAPTER_STARTS = [0, 56, 112, 168, 224];

/** How many viewport heights of scroll the pinned film lasts. */
export const SCROLL_VH = 9;
