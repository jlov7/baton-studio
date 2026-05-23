import { expect, test, type Page } from "@playwright/test";
import { loadDemoMission } from "./helpers";

async function mockHealthyBackend(page: Page): Promise<void> {
  await page.route("**/health", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ status: "ok", mode: "test" }),
    });
  });
}

async function assertNoHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(overflow).toBe(false);
}

test("backend loading, offline, and retry states are visible", async ({ page }) => {
  let healthAttempts = 0;
  await page.route("**/health", async (route) => {
    healthAttempts += 1;
    if (healthAttempts === 1) {
      await route.fulfill({ status: 503, body: "offline" });
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ status: "ok", mode: "test" }),
    });
  });

  await page.goto("/mission");

  await expect(page.getByText("Backend Offline")).toBeVisible();
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByText("Connecting to backend...")).toBeVisible();
  await expect(page.getByText("No Mission Loaded")).toBeVisible();
});

test("unauthorized production mission state is surfaced without clearing local mission", async ({
  page,
}) => {
  await mockHealthyBackend(page);
  await page.addInitScript(() => {
    window.localStorage.setItem("baton.currentMissionId", "mis_auth_required");
  });
  await page.route("**/missions/mis_auth_required**", async (route) => {
    await route.fulfill({
      status: 401,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Invalid or missing API key" }),
    });
  });

  await page.goto("/mission");

  await expect(page.getByRole("status")).toContainText("Authentication required");
  await expect
    .poll(() => page.evaluate(() => window.localStorage.getItem("baton.currentMissionId")))
    .toBe("mis_auth_required");
});

test("generic mission load errors are visible and retryable", async ({ page }) => {
  await mockHealthyBackend(page);
  await page.addInitScript(() => {
    window.localStorage.setItem("baton.currentMissionId", "mis_server_error");
  });
  await page.route("**/missions/mis_server_error**", async (route) => {
    await route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ detail: "database unavailable" }),
    });
  });

  await page.goto("/mission");

  await expect(page.getByRole("status")).toContainText("Mission load failed");
  await expect(page.getByRole("status")).toContainText("database unavailable");
  await expect(page.getByRole("button", { name: "Retry mission load" })).toBeVisible();
});

test("stale saved mission clears storage and explains the recovery", async ({ page }) => {
  await page.addInitScript(() => {
    window.localStorage.setItem("baton.currentMissionId", "mis_missing_after_reset");
  });

  await page.goto("/mission");

  await expect
    .poll(() => page.evaluate(() => window.localStorage.getItem("baton.currentMissionId")))
    .toBeNull();
  await expect(page.getByRole("status")).toContainText("Saved mission cleared");
});

test("mobile graph search is keyboard usable without horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await loadDemoMission(page);

  await page.locator("nav").getByText("Graph").click();
  await expect(page.getByPlaceholder("Search nodes...")).toBeVisible({ timeout: 10_000 });
  await page.getByPlaceholder("Search nodes...").focus();
  await page.keyboard.type("ev-001");
  await expect(page.getByText(/1 nodes/)).toBeVisible();

  await page.keyboard.press("Tab");
  const activeTag = await page.evaluate(() => document.activeElement?.tagName);
  expect(activeTag).toMatch(/BUTTON|INPUT/);
  await assertNoHorizontalOverflow(page);
});
