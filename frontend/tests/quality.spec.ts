import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page, type TestInfo } from "@playwright/test";
import { loadDemoMission } from "./helpers";

const ROUTE_BUDGET_MS = 4_000;
const DEMO_LOAD_BUDGET_MS = 8_000;

async function disableMotion(page: Page): Promise<void> {
  await page.addStyleTag({
    content: `
      *, *::before, *::after {
        animation-duration: 0s !important;
        animation-delay: 0s !important;
        transition-duration: 0s !important;
        transition-delay: 0s !important;
        scroll-behavior: auto !important;
      }
    `,
  });
}

async function assertNoHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(overflow).toBe(false);
}

async function assertNamedControls(page: Page): Promise<void> {
  const unnamedControls = await page
    .locator("button, [role='button'], input, select, textarea")
    .evaluateAll((elements) =>
      elements
        .filter((element) => {
          const aria = element.getAttribute("aria-label") ?? "";
          const labelledBy = element.getAttribute("aria-labelledby") ?? "";
          const title = element.getAttribute("title") ?? "";
          const text = element.textContent ?? "";
          const placeholder = element.getAttribute("placeholder") ?? "";
          return !`${aria}${labelledBy}${title}${text}${placeholder}`.trim();
        })
        .map((element) => element.outerHTML.slice(0, 140)),
    );

  expect(unnamedControls).toEqual([]);
}

async function assertA11y(page: Page): Promise<void> {
  const results = await new AxeBuilder({ page })
    .exclude(".react-flow__renderer")
    .analyze();

  expect(results.violations).toEqual([]);
}

async function attachVisualEvidence(
  page: Page,
  testInfo: TestInfo,
  name: string,
): Promise<void> {
  const screenshot = await page.screenshot({ fullPage: false });
  expect(screenshot.length).toBeGreaterThan(20_000);
  await testInfo.attach(`${name}.png`, { body: screenshot, contentType: "image/png" });
}

async function timedRoute(
  page: Page,
  navName: string,
  readyText: RegExp | string,
): Promise<number> {
  const started = Date.now();
  await page.locator("nav").getByText(navName).click();
  await expect(page.getByText(readyText)).toBeVisible({ timeout: ROUTE_BUDGET_MS });
  return Date.now() - started;
}

test("cross-browser operator surface meets visual, a11y, and render budgets", async ({
  page,
}, testInfo) => {
  const started = Date.now();
  await loadDemoMission(page);
  const demoLoadMs = Date.now() - started;
  expect(demoLoadMs).toBeLessThan(DEMO_LOAD_BUDGET_MS);
  await disableMotion(page);

  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await assertNoHorizontalOverflow(page);
  await assertNamedControls(page);
  await assertA11y(page);
  await attachVisualEvidence(page, testInfo, "mission");

  const worldMs = await timedRoute(page, "World", "Entity Types");
  expect(worldMs).toBeLessThan(ROUTE_BUDGET_MS);
  await assertNoHorizontalOverflow(page);
  await assertNamedControls(page);
  await assertA11y(page);
  await attachVisualEvidence(page, testInfo, "world");

  const graphMs = await timedRoute(page, "Graph", /\d+ nodes/);
  expect(graphMs).toBeLessThan(ROUTE_BUDGET_MS);
  await expect(page.getByText(/\d+ edges/)).toBeVisible();
  await expect(page.getByPlaceholder("Search nodes...")).toBeVisible();
  await expect(page.locator(".react-flow__node")).not.toHaveCount(0);
  await expect(page.locator(".react-flow__edge")).not.toHaveCount(0);
  const graphBounds = await page.locator(".react-flow").boundingBox();
  expect(graphBounds?.width ?? 0).toBeGreaterThan(400);
  expect(graphBounds?.height ?? 0).toBeGreaterThan(300);
  await assertNoHorizontalOverflow(page);
  await assertNamedControls(page);
  await assertA11y(page);
  await attachVisualEvidence(page, testInfo, "graph");

  const timelineMs = await timedRoute(page, "Timeline", "Replay");
  expect(timelineMs).toBeLessThan(ROUTE_BUDGET_MS);
  await expect(page.getByLabel("Replay position")).toBeVisible();
  await expect(page.getByTestId("timeline-replay-counter")).toContainText("/");
  await assertNoHorizontalOverflow(page);
  await assertNamedControls(page);
  await assertA11y(page);
  await attachVisualEvidence(page, testInfo, "timeline");
});
