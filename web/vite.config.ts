import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { readdirSync, readFileSync } from "node:fs";
import type { Plugin } from "vite";
import { VitePWA } from "vite-plugin-pwa";
import { defineConfig } from "vitest/config";

const api = "http://127.0.0.1:19551";

/** Image decoders and base fonts that pdf.js fetches by name. Its script engine is deliberately not among them. */
function pdfFiles(): Plugin {
  const root = "node_modules/pdfjs-dist";
  const files = new Map<string, string>([
    ...["jbig2.wasm", "openjpeg.wasm", "qcms_bg.wasm"].map((name) => [`wasm/${name}`, `${root}/wasm/${name}`] as const),
    ...readdirSync(`${root}/standard_fonts`).map((name) => [`fonts/${name}`, `${root}/standard_fonts/${name}`] as const),
  ]);
  return {
    name: "pdf-files",
    configureServer(server) {
      server.middlewares.use("/pdfjs", (request, response, next) => {
        const file = files.get((request.url ?? "").slice(1));
        if (!file) return next();
        if (file.endsWith(".wasm")) response.setHeader("content-type", "application/wasm");
        response.end(readFileSync(file));
      });
    },
    generateBundle() {
      for (const [name, file] of files) this.emitFile({ type: "asset", fileName: `pdfjs/${name}`, source: readFileSync(file) });
    },
  };
}

export default defineConfig({
  resolve: { tsconfigPaths: true },
  plugins: [
    react(),
    tailwindcss(),
    pdfFiles(),
    VitePWA({
      strategies: "injectManifest",
      srcDir: "src/pwa",
      filename: "sw.ts",
      registerType: "prompt",
      injectRegister: false,
      injectManifest: {
        // The shell and its fonts only. Scenes, 3D and page readers arrive when someone opens them.
        globPatterns: ["index.html", "theme-init.js", "icons/*.png", "assets/{index,app}-*.{js,css}", "assets/{ar,en,router}-*.js", "assets/*.woff2"],
        maximumFileSizeToCacheInBytes: 1_500_000,
      },
      manifest: {
        id: "/",
        name: "ASCEND STUDY",
        short_name: "ASCEND",
        description: "مساحة مذاكرة عربية بتوضّح اللي أتقنته فعلًا، واللي لسه محتاج مراجعة.",
        lang: "ar",
        dir: "rtl",
        start_url: "/",
        scope: "/",
        display: "standalone",
        background_color: "#E8ECE3",
        theme_color: "#344E41",
        categories: ["education"],
        icons: [
          { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
          { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
        shortcuts: [
          { name: "مراجعة اليوم", url: "/memory/review" },
          { name: "جلسة مذاكرة", url: "/study" },
        ],
      },
    }),
  ],
  server: { host: "127.0.0.1", port: 19550, strictPort: true, proxy: { "/api": api } },
  preview: { host: "127.0.0.1", port: 19550, strictPort: true, proxy: { "/api": api } },
  build: { target: "es2023", chunkSizeWarningLimit: 900, assetsInlineLimit: 0 },
  test: { environment: "jsdom", include: ["src/**/*.test.{ts,tsx}"], setupFiles: ["src/test-setup.ts"], css: false },
});
