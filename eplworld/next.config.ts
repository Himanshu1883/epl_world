import type { NextConfig } from "next";
import { resolve } from "node:path";

const config: NextConfig = {
  poweredByHeader: false,
  devIndicators: false,
  async redirects() {
    return [
      { source: "/", destination: "/ar", permanent: false },
      { source: "/help", destination: "/ar/faq", permanent: false },
      { source: "/:lang(ar|en)/help", destination: "/:lang/faq", permanent: true },
      { source: "/:lang(ar|en)/teams", destination: "/:lang/top-teams-tickets", permanent: true },
      { source: "/sell", destination: "/ar/sell", permanent: false },
      { source: "/matches/:id", destination: "/ar/matches/:id", permanent: false },
    ];
  },
  turbopack: { root: resolve(__dirname) },
};

export default config;
