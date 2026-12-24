import type { NextConfig } from "next";

// El navegador solo habla con este origen; /api se reenvía al backend.
// Así las cookies SameSite=Strict funcionan y no se necesita CORS.
const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  // Imagen Docker mínima; "next start" local no usa este modo.
  output: process.env.DOCKER_BUILD ? "standalone" : undefined,
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  devIndicators: { position: "bottom-right" },
  poweredByHeader: false,
  reactStrictMode: true,
  turbopack: { root: __dirname },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default config;
