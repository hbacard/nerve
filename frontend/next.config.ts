import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Tailwind: lets Turbopack turn the Tailwind classes into real CSS.
  // (create-next-app put this here; without it no styles apply.)
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
      },
    },
  },

  // Forward /api/chat from the browser to FastAPI.
  // The browser only ever talks to Next.js, so no CORS setup is needed.
  async rewrites() {
    return [{ source: "/api/chat", destination: "http://localhost:8000/chat" }];
  },
};

export default nextConfig;
