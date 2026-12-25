import { defineConfig } from "vite";

export default defineConfig({
  base: "/pipeproof/", // where GitHub Pages serves this repository
  build: { target: "es2022", modulePreload: { polyfill: false } },
  worker: { format: "es" },
});
