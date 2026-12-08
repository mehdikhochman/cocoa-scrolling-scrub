import type { NextConfig } from "next";

// Single-page scroll experience: exported as static files so it can be
// hosted on any CDN. (Cache Components is not supported with static export.)
const nextConfig: NextConfig = {
  output: "export",
  images: { unoptimized: true },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
