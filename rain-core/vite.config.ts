import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";

export default defineConfig(({ mode }) => {
  const v4Only = mode === "v4";
  const input: Record<string, string> = v4Only
    ? { index: fileURLToPath(new URL("./preview/v4/index.html", import.meta.url)) }
    : {
        main: fileURLToPath(new URL("./preview/index.html", import.meta.url)),
        "v2/index": fileURLToPath(new URL("./preview/v2/index.html", import.meta.url)),
        "v3/index": fileURLToPath(new URL("./preview/v3/index.html", import.meta.url)),
        "v4/index": fileURLToPath(new URL("./preview/v4/index.html", import.meta.url))
      };
  return {
    // V4 is served beneath its own route. Its assets must resolve from that
    // directory rather than from the older /rain-core/ route.
    base: v4Only ? "/rain-core/v4/" : "/rain-core/",
    root: fileURLToPath(new URL(v4Only ? "./preview/v4" : "./preview", import.meta.url)),
    publicDir: fileURLToPath(new URL("./public", import.meta.url)),
    build: {
      // V4 is built into its own target so publishing its work never rewrites
      // the existing V2/V3 static artifacts.
      outDir: fileURLToPath(new URL(v4Only ? "../site/rain-core/v4" : "../site/rain-core", import.meta.url)),
      emptyOutDir: true,
      rollupOptions: {
        input
      }
    }
  };
});
