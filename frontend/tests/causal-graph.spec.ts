import { test, expect } from "@playwright/test";
import { loadDemoMission } from "./helpers";

test.describe("Causal Graph - Empty State", () => {
  test("shows no mission message", async ({ page }) => {
    await page.goto("/graph");
    await expect(page.getByText("No Mission Loaded")).toBeVisible();
  });
});

test.describe("Causal Graph - With Demo Mission", () => {
  test("renders graph with nodes and edges", async ({ page }) => {
    await loadDemoMission(page);

    await page.locator("nav").getByText("Graph").click();
    await expect(page).toHaveURL(/\/graph/);
    await expect(page.getByText(/\d+ nodes/)).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText(/\d+ edges/)).toBeVisible({ timeout: 5_000 });
  });

  test("exposes machine-readable counts and keeps route-scoped inspector history", async ({
    page,
  }) => {
    await loadDemoMission(page);

    await page.locator("nav").getByText("Graph").click();
    await expect(page.getByText(/\d+ nodes/)).toBeVisible({ timeout: 10_000 });

    const canvas = page.getByTestId("causal-graph-canvas");
    await expect(canvas).toHaveAttribute("data-node-count", /^[1-9]\d*$/);
    await expect(canvas).toHaveAttribute("data-edge-count", /^[1-9]\d*$/);
    const counts = await canvas.evaluate((element) => ({
      nodes: Number((element as HTMLElement).dataset.nodeCount),
      edges: Number((element as HTMLElement).dataset.edgeCount),
    }));
    expect(await page.locator(".react-flow__node").count()).toBe(counts.nodes);
    expect(await page.locator(".react-flow__edge").count()).toBe(counts.edges);

    await page.locator(".react-flow__node").first().click();
    await expect(page).toHaveURL(/[?&]node=/);
    await expect(page.locator("aside")).toBeVisible();

    await page.goBack();
    await expect(page).not.toHaveURL(/[?&]node=/);
    await expect(page.locator("aside")).toHaveCount(0);
  });
});
