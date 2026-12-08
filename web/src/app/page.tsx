import Experience from "@/components/Experience";

const COLLECTION = [
  {
    no: "I",
    name: "Noir 72 %",
    origin: "Soubré",
    notes: "Fruits rouges · cacao torréfié · bois précieux",
    img: "/collection/tablette.webp",
    alt: "Tablette de chocolat noir OR IVOIRE dans son étui noir et or",
  },
  {
    no: "II",
    name: "Éclats de fèves",
    origin: "Daloa",
    notes: "Grué torréfié · miel de forêt · note terreuse",
    img: "/collection/feves.webp",
    alt: "Fèves de cacao torréfiées en spirale et ruban de chocolat fondu",
  },
  {
    no: "III",
    name: "Cabosse d'or",
    origin: "San-Pédro",
    notes: "Coffret dégustation · trois terroirs ivoiriens",
    img: "/collection/cabosse.webp",
    alt: "Cabosse de cacao dorée sous un faisceau de lumière",
  },
];

export default function Home() {
  return (
    <main>
      <Experience />

      <section id="collection" aria-labelledby="collection-title" className="relative px-6 pb-28 pt-36 md:px-[7vw] md:pb-40 md:pt-48">
        <div className="hairline absolute inset-x-[7vw] top-0" />
        <div className="flex flex-col justify-between gap-10 md:flex-row md:items-end">
          <div>
            <p className="eyebrow mb-6">La collection</p>
            <h2 id="collection-title" className="font-serif text-[clamp(2.6rem,6vw,5.5rem)] font-light leading-[0.95] text-ink">
              Trois terroirs,
              <br />
              <em className="gold-text not-italic">une seule exigence.</em>
            </h2>
          </div>
          <p className="max-w-sm text-[0.95rem] font-light leading-relaxed text-ink/60">
            Chaque tablette est façonnée à partir de fèves sélectionnées dans les régions cacaoyères de Côte d&apos;Ivoire,
            fermentées et torréfiées avec patience.
          </p>
        </div>

        <ul className="mt-20 grid gap-px bg-ink/10 md:grid-cols-3">
          {COLLECTION.map((p) => (
            <li key={p.no} className="group relative bg-paper">
              <div className="relative aspect-[4/5] overflow-hidden">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={p.img}
                  alt={p.alt}
                  loading="lazy"
                  decoding="async"
                  className="h-full w-full object-cover transition-transform duration-[1.6s] ease-[cubic-bezier(0.22,1,0.36,1)] group-hover:scale-[1.04]"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-paper via-transparent to-transparent" />
                <span className="absolute left-6 top-6 font-serif text-xl italic text-gold-deep">{p.no}</span>
              </div>
              <div className="flex items-end justify-between gap-6 p-6 pt-2 md:p-8 md:pt-2">
                <div>
                  <h3 className="font-serif text-3xl font-light text-ink">{p.name}</h3>
                  <p className="mt-2 text-[0.8rem] font-light text-ink/55">{p.notes}</p>
                </div>
                <span className="eyebrow shrink-0 text-[0.6rem]">{p.origin}</span>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section aria-label="Manifeste" className="px-6 pb-32 md:px-[7vw] md:pb-44">
        <blockquote className="mx-auto max-w-4xl text-center">
          <p className="font-serif text-[clamp(1.7rem,3.4vw,3rem)] font-light italic leading-snug text-ink/85">
            « Nous ne faisons pas du chocolat ailleurs avec le cacao d&apos;ici. Nous faisons, ici, le chocolat que notre terre
            mérite. »
          </p>
          <footer className="eyebrow mt-10">La maison OR IVOIRE · Abidjan</footer>
        </blockquote>
      </section>

      <footer className="border-t border-ink/10 px-6 py-14 md:px-[7vw]">
        <div className="flex flex-col gap-10 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="font-serif text-3xl font-medium tracking-[0.32em] text-ink">
              OR <span className="text-gold-deep">IVOIRE</span>
            </p>
            <p className="mt-3 font-serif text-lg italic text-ink/55">De notre terre à l&apos;excellence.</p>
          </div>
          <ul className="flex flex-wrap gap-x-10 gap-y-3 text-[0.65rem] uppercase tracking-[0.28em] text-ink/50">
            <li>Abidjan</li>
            <li>Paris</li>
            <li>Contact</li>
            <li>Mentions légales</li>
          </ul>
        </div>
        <p className="mt-12 text-[0.7rem] text-ink/30">
          © 2026 OR IVOIRE — marque fictive, projet de démonstration. Images de synthèse réalisées avec Blender.
        </p>
      </footer>
    </main>
  );
}
