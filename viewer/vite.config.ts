import { defineConfig } from "vitest/config";

export default defineConfig({
  build: {
    outDir: "contract_viewer",
    lib: {
      entry: "src/index.ts",
      // Dash looks a component up as window.<Python package>.<component>.
      formats: ["iife"],
      name: "contract_viewer",
      fileName: () => "contract_viewer.min.js",
      cssFileName: "contract_viewer",
    },
    rolldownOptions: {
      // Every Dash page already has React as a global, so the bundle does not bring its own.
      external: ["react"],
      output: { globals: { react: "React" } },
    },
  },
  test: {
    environment: "jsdom",
    coverage: {
      include: ["src/**/*.{ts,tsx}"],
      reporter: ["text", ["text", { file: "coverage.txt" }]],
    },
  },
});
