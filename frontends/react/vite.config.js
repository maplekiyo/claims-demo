// React案の画面。ビルド結果は app/static_react/ に出し、FastAPI が /react/ で配信する。
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  base: "/react/",
  build: { outDir: "../../app/static_react", emptyOutDir: true },
  server: {
    // npm run dev のときは API を FastAPI(8000番)へ回す
    proxy: { "/api": "http://localhost:8000" },
    fs: { allow: ["../.."] },
  },
});
