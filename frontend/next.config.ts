import type { NextConfig } from "next";
import path from "node:path";

const backendUrl = (
  process.env.BACKEND_URL ??
  "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const nextConfig: NextConfig = {
  output:
    process.env.BUILD_STANDALONE === "1"
      ? "standalone"
      : undefined,

  cacheComponents: true,
  partialPrefetching: true,

  turbopack: {
    root: path.resolve(__dirname),

    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },

  async rewrites() {
    return [
      {
        source: "/api/backend/health",
        destination: `${backendUrl}/health`,
      },
    ];
  },
};

export default nextConfig;
