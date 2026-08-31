import { fileURLToPath } from "node:url";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

const siteRoot = fileURLToPath(new URL("../site", import.meta.url));
const serverScript = fileURLToPath(new URL("../scripts/serve-static.ps1", import.meta.url));
const localChromium = join(process.env.LOCALAPPDATA ?? "", "ms-playwright", "chromium-1237", "chrome-win64", "chrome.exe");

export default defineConfig({
  testDir: "./tests",
  testMatch: "visual.spec.ts",
  timeout: 60_000,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:8881",
    screenshot: "off",
    launchOptions: existsSync(localChromium) ? { executablePath: localChromium } : undefined
  },
  webServer: {
    command: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File \"${serverScript}\" -Root \"${siteRoot}\" -Port 8881 -NoBrowser`,
    url: "http://127.0.0.1:8881/rain-core/",
    reuseExistingServer: false,
    timeout: 30_000
  }
});
