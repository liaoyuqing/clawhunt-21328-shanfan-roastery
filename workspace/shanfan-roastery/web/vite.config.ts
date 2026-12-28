import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const apiOrigin = process.env.SHANFAN_API_ORIGIN || "";
const proxy = apiOrigin ? { "/api": { target: apiOrigin, changeOrigin: true } } : undefined;

export default defineConfig({
  plugins: [react()],
  logLevel: "silent",
  server: { port: 5173, strictPort: false, proxy: proxy },
  preview: { port: 4173, strictPort: false, proxy: proxy },
});
