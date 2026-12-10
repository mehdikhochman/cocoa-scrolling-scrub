import Experience from "@/components/Experience";

const COLLECTION = [
  {
    no: "I",
    name: "Noir 72 %",
    origin: "Soubré",
    notes: "Fruits rouges, cacao torréfié, bois précieux.",
    img: "/collection/tablette.webp",
    alt: "Tablette de chocolat noir OR IVOIRE dans son étui noir et or",
  },
  {
    no: "II",
    name: "Éclats de fèves",
    origin: "Daloa",
    notes: "Grué torréfié, miel de forêt, note terreuse.",
    img: "/collection/feves.webp",
    alt: "Fèves de cacao torréfiées en spirale et ruban de chocolat fondu",
  },
  {
    no: "III",
    name: "Cabosse d’or",
    origin: "San-Pédro",
    notes: "Coffret de dégustation des trois terroirs.",
    img: "/collection/cabosse.webp",
    alt: "Cabosse de cacao dorée sous un faisceau de lumière",
  },
];

export default function Home() {
  return (
    <main>
      <Experience />

      <section
        id="collection"
        aria-labelledby="collection-title"
        className="px-6 pb-28 pt-32 md:px-[6vw] md:pb-40 md:pt-44"
      >
        <div className="grid gap-5 md:grid-cols-12 md:items-end">
          <h2
            id="collection-title"
            className="text-[clamp(1.85rem,2.9vw,3rem)] font-normal leading-[1.08] tracking-[-0.02em] md:col-span-6"
          >
            La collection
          </h2>
          <p className="max-w-[26rem] text-bark md:col-span-5 md:col-start-8">
            Trois tablettes, trois régions cacaoyères de Côte d’Ivoire. Des fèves fermentées six jours, séchées au
            soleil et torréfiées lentement.
          </p>
        </div>

        <ul className="mt-14 grid gap-x-[3vw] gap-y-14 md:mt-20 md:grid-cols-3">
          {COLLECTION.map((p) => (
            <li key={p.no}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={p.img}
                alt={p.alt}
                loading="lazy"
                decoding="async"
                className="aspect-[4/5] w-full object-cover"
              />
              <div className="mt-5 flex items-baseline justify-between gap-4">
                <h3 className="text-[1.25rem] font-normal tracking-[-0.01em]">{p.name}</h3>
                <p className="text-[0.875rem] text-bark">{p.origin}</p>
              </div>
              <p className="mt-1 text-[0.9375rem] text-bark">{p.notes}</p>
            </li>
          ))}
        </ul>
      </section>

      <footer className="border-t border-line px-6 py-10 md:px-[6vw]">
        <div className="flex flex-col gap-4 text-[0.875rem] text-bark md:flex-row md:items-baseline md:justify-between">
          <p>
            <span className="mark mr-4 text-[0.9rem] text-ink">OR IVOIRE</span>
            De notre terre à l’excellence.
          </p>
          <p>© 2026 OR IVOIRE. Marque fictive, images de synthèse réalisées avec Blender.</p>
        </div>
      </footer>
    </main>
  );
}
