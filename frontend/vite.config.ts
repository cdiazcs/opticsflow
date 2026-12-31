import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default defineConfig({
  plugins: [react(), tailwind()],
  server: {
    fs: {
      deny: [
        ".env",
        ".env.*",
        "*.{crt,pem}",
        "**/.git/**",
        "**/Logo/**",
        "**/private_samples/**",
      ],
    },
    port: 5173,
    strictPort: true,
    proxy: {
      "^/(api/|session$|health/)": {
        target: process.env.API_TARGET || "http://127.0.0.1:8000",
        changeOrigin: true,
        headers: { host: "127.0.0.1" },
      },
    },
  },
  test: { environment: "jsdom", include: ["src/**/*.test.tsx"] },
});
