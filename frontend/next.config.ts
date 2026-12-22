import type { NextConfig } from "next";

// Where the FastAPI backend lives. Read when the app is built (rewrites are fixed at build time).
// Local development: http://localhost:8000. Docker Compose: http://backend:8000.
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Produce a small self-contained server in .next/standalone (used by the Docker image).
  output: "standalone",

  // Tailwind: lets Turbopack turn the Tailwind classes into real CSS.
  // (create-next-app put this here; without it no styles apply.)
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
      },
    },
  },

  // Forward the API (/api/chat, /api/models, /api/conversations) from the browser to FastAPI.
  // The browser only ever talks to Next.js, so no CORS setup is needed.
  async rewrites() {
    return [
      { source: "/api/chat", destination: `${backendUrl}/chat` },
      { source: "/api/models", destination: `${backendUrl}/models` },
      { source: "/api/conversations", destination: `${backendUrl}/conversations` },
      { source: "/api/conversations/:id", destination: `${backendUrl}/conversations/:id` },
    ];
  },
};

export default nextConfig;
