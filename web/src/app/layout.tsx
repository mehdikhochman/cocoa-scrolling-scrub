import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

const instrument = localFont({
  src: [{ path: "./fonts/InstrumentSans-Variable.woff2", weight: "400 700", style: "normal" }],
  variable: "--font-instrument",
  display: "swap",
});

const cinzel = localFont({
  src: [{ path: "./fonts/Cinzel-Medium.woff2", weight: "500", style: "normal" }],
  variable: "--font-cinzel",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL("https://or-ivoire.example"),
  title: "OR IVOIRE, de notre terre à l'excellence",
  description:
    "OR IVOIRE, chocolat noir grand cru de Côte d'Ivoire. De la cabosse dorée à la tablette signée : une expérience immersive.",
  openGraph: {
    title: "OR IVOIRE, de notre terre à l'excellence",
    description: "Chocolat noir grand cru de Côte d'Ivoire.",
    images: ["/og.jpg"],
    locale: "fr_FR",
    type: "website",
  },
};

export const viewport: Viewport = {
  themeColor: "#F2EADB",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="fr" className={`${instrument.variable} ${cinzel.variable}`}>
      <body>{children}</body>
    </html>
  );
}
