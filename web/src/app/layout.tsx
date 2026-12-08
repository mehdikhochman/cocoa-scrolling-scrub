import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

const display = localFont({
  src: [
    { path: "./fonts/BodoniModa-Variable.woff2", weight: "400 900", style: "normal" },
    { path: "./fonts/BodoniModa-Italic.woff2", weight: "400", style: "italic" },
  ],
  variable: "--font-display",
  display: "swap",
});

const inter = localFont({
  src: [
    { path: "./fonts/Inter-Light.woff2", weight: "300", style: "normal" },
    { path: "./fonts/Inter-Regular.woff2", weight: "400", style: "normal" },
    { path: "./fonts/Inter-Medium.woff2", weight: "500", style: "normal" },
  ],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL("https://or-ivoire.example"),
  title: "OR IVOIRE — De notre terre à l'excellence",
  description:
    "OR IVOIRE, chocolat noir grand cru de Côte d'Ivoire. De la cabosse dorée à la tablette signée : une expérience immersive.",
  openGraph: {
    title: "OR IVOIRE — De notre terre à l'excellence",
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
    <html lang="fr" className={`${display.variable} ${inter.variable}`}>
      <body>{children}</body>
    </html>
  );
}
