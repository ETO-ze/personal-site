import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { expect, test } from "@playwright/test";

const previewDirectory = fileURLToPath(new URL("../dist/preview/", import.meta.url));
const scales = ["100%", "50%", "25%"] as const;
const layers = [
  { key: "boundary", number: "01", element: "#boundary-svg" },
  { key: "index", number: "02", element: "#index-svg" },
  { key: "rain", number: "03", element: "#rain-svg" },
  { key: "router", number: "04", element: "#router-svg" },
  { key: "structure", number: "05", element: "#structure-svg" },
  { key: "glass", number: "06", element: "#glass-svg" },
  { key: "kernel", number: "07", element: "#kernel-svg" },
  { key: "ports", number: "08", element: "#ports-svg" },
  { key: "full", number: "full", element: "#full-svg" }
] as const;
const viewports = [
  { name: "desktop", width: 1440, height: 1000 },
  { name: "mobile", width: 390, height: 844 }
] as const;

test("Static Rain Core layers render at all review sizes", async ({ page }) => {
  await mkdir(previewDirectory, { recursive: true });

  for (const layer of layers) {
    for (const viewport of viewports) {
      await page.setViewportSize({ width: viewport.width, height: viewport.height });
      await page.goto(`/rain-core/?layer=${layer.key}`);
      await expect(page.locator(layer.element)).toHaveAttribute("viewBox", "0 0 1000 1000");

      for (const scale of scales) {
        await page.getByRole("button", { name: scale }).click();
        await expect(page.locator(".boundary-canvas")).toHaveAttribute("data-scale", scale === "100%" ? "1" : scale === "50%" ? "0.5" : "0.25");
        await page.screenshot({ path: join(previewDirectory, `${layer.key}-${viewport.name}-${scale.replace("%", "")}.png`), fullPage: true });
      }
    }

    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto(`/rain-core/?layer=${layer.key}`);
    const outputName = layer.key === "boundary" ? "boundary" : layer.key === "index" ? "index-ring" : layer.key === "rain" ? "rain-vector" : layer.key === "structure" ? "structural-frame" : layer.key === "full" ? "full" : layer.key;
    await page.screenshot({ path: join(previewDirectory, `${layer.number}-${outputName}-dark.png`), fullPage: true });
    for (const background of ["Grid", "Light"]) {
      await page.getByRole("button", { name: background }).click();
      await page.screenshot({ path: join(previewDirectory, `${layer.key}-desktop-${background.toLowerCase()}-100.png`), fullPage: true });
    }

    await page.getByRole("button", { name: "Dark" }).click();
    const stageBox = await page.locator(".boundary-stage").boundingBox();
    if (!stageBox) {
      throw new Error("Layer stage is unavailable for the transparent export.");
    }
    await page.screenshot({
      path: join(previewDirectory, `${layer.number}-${outputName}-transparent.png`),
      omitBackground: true,
      clip: stageBox,
      style: "html, body, .lab-shell, .boundary-stage { background: transparent !important; } .boundary-stage { border-color: transparent !important; } .stage-status { visibility: hidden !important; }"
    });
  }
});

test("Full assembly synchronises its transformation to scroll and respects reduced motion", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/rain-core/?layer=full");
  const fullSvg = page.locator("#full-svg");
  await expect(fullSvg).toHaveAttribute("data-motion", "active");
  const indexLayer = fullSvg.locator("#index-layer");
  const before = await indexLayer.evaluate((element) => (element as SVGElement).style.transform);
  await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight * 0.58, behavior: "instant" }));
  await page.waitForTimeout(350);
  const after = await indexLayer.evaluate((element) => (element as SVGElement).style.transform);
  expect(after).not.toBe(before);
  await expect(page.locator("[data-layer-status]")).toContainText("SCROLL");

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/rain-core/?layer=full");
  await expect(page.locator("#full-svg")).toHaveAttribute("data-motion", "reduced");
});

test("V2 spatial scene synchronises eight states, the blueprint mode, and chapter controls", async ({ page }) => {
  const errors: Error[] = [];
  page.on("pageerror", (error) => errors.push(error));
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/rain-core/v2/");

  await expect(page.getByRole("heading", { name: "Dormant Core" })).toBeVisible();
  await expect(page.locator(".spatial-canvas")).toBeVisible();
  await page.screenshot({ path: join(previewDirectory, "v2-desktop-dormant.png") });

  await page.evaluate(() => {
    const story = document.querySelector<HTMLElement>("[data-story]");
    if (!story) throw new Error("Spatial story unavailable");
    window.scrollTo({ top: story.offsetTop + (story.offsetHeight - window.innerHeight) * 0.55, behavior: "instant" });
  });
  await expect(page.getByRole("heading", { name: "Orbital Reveal" })).toBeVisible();
  await expect(page.locator("[data-scene-status]")).toContainText("DEPTH REVEAL");
  await page.screenshot({ path: join(previewDirectory, "v2-desktop-orbit.png") });

  await page.evaluate(() => {
    const story = document.querySelector<HTMLElement>("[data-story]");
    if (!story) throw new Error("Spatial story unavailable");
    window.scrollTo({ top: story.offsetTop + (story.offsetHeight - window.innerHeight) * 0.69, behavior: "instant" });
  });
  await expect(page.getByRole("heading", { name: "Blueprint Audit" })).toBeVisible();
  await expect(page.locator("[data-stage]")).toHaveAttribute("data-mode", "blueprint");
  await page.screenshot({ path: join(previewDirectory, "v2-desktop-blueprint.png") });

  await page.evaluate(() => {
    const story = document.querySelector<HTMLElement>("[data-story]");
    if (!story) throw new Error("Spatial story unavailable");
    window.scrollTo({ top: story.offsetTop + (story.offsetHeight - window.innerHeight) * 0.82, behavior: "instant" });
  });
  await expect(page.getByRole("heading", { name: "Exploded Audit" })).toBeVisible();
  await expect(page.locator("[data-scene-spec]")).toContainText("12.4 UNITS OF DEPTH");
  await page.screenshot({ path: join(previewDirectory, "v2-desktop-exploded.png") });

  await page.getByRole("button", { name: /ROUTE/ }).click();
  await expect(page.getByRole("heading", { name: "Route Trace" })).toBeVisible();
  await expect(page.getByRole("button", { name: /ROUTE/ })).toHaveAttribute("aria-current", "step");
  expect(errors).toEqual([]);
});

test("V2 keeps its narrative controls and engineering view legible on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/rain-core/v2/");
  await expect(page.getByRole("heading", { name: "Dormant Core" })).toBeVisible();

  await page.evaluate(() => {
    const story = document.querySelector<HTMLElement>("[data-story]");
    if (!story) throw new Error("Spatial story unavailable");
    window.scrollTo({ top: story.offsetTop + (story.offsetHeight - window.innerHeight) * 0.69, behavior: "instant" });
  });
  await expect(page.getByRole("heading", { name: "Blueprint Audit" })).toBeVisible();
  await expect(page.getByRole("button", { name: /BLUEPRINT/ })).toHaveAttribute("aria-current", "step");
  await page.screenshot({ path: join(previewDirectory, "v2-mobile-blueprint.png") });
});
