import fs from "node:fs";
import path from "node:path";
import { test, expect, type Page } from "@playwright/test";
import { loadDemoMission } from "./helpers";

const screenshotsDir = path.resolve(process.cwd(), "../assets/ui");

function screenshotPath(name: string): string {
  fs.mkdirSync(screenshotsDir, { recursive: true });
  return path.join(screenshotsDir, name);
}

async function stabilizeReleaseRendering(page: Page): Promise<void> {
  await page.addStyleTag({
    content: `
      *, *::before, *::after {
        animation: none !important;
        caret-color: transparent !important;
        transition: none !important;
      }
      .react-flow__edge path,
      .react-flow__edge .react-flow__edge-path {
        animation: none !important;
        stroke-dashoffset: 0 !important;
      }
      .react-flow__edge.animated path,
      .react-flow__edge.animated .react-flow__edge-path {
        stroke-dasharray: none !important;
      }
    `,
  });
}

async function captureReleaseScreenshot(page: Page, name: string): Promise<void> {
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(1_000);
  await page.evaluate(() => {
    document.querySelectorAll<SVGPathElement>(".react-flow__edge-path").forEach((path) => {
      path.style.animation = "none";
      path.style.strokeDasharray = "none";
      path.style.strokeDashoffset = "0";
    });
    document
      .querySelectorAll<SVGElement>(".react-flow__edge-text, .react-flow__edge-textbg")
      .forEach((label) => {
        label.style.display = "none";
      });
    document.querySelectorAll<SVGElement>(".react-flow__edges").forEach((edges) => {
      edges.style.display = "none";
    });
  });
  await page.screenshot({
    path: screenshotPath(name),
    fullPage: true,
    animations: "disabled",
    mask: [page.locator('[data-release-volatile="true"]')],
    maskColor: "#090a0c",
  });
}

test.describe("Release screenshots", () => {
  test("captures mission control, world model, and causal graph", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await loadDemoMission(page);
    await stabilizeReleaseRendering(page);

    await expect(page.getByText("Squad")).toBeVisible();
    await captureReleaseScreenshot(page, "mission-control.png");

    await page.locator("nav").getByText("World").click();
    await expect(page.getByText("Entity Types")).toBeVisible();
    await captureReleaseScreenshot(page, "world-model.png");

    await page.locator("nav").getByText("Graph").click();
    await expect(page.getByText(/\d+ nodes/)).toBeVisible();
    await captureReleaseScreenshot(page, "causal-graph.png");
  });
});
