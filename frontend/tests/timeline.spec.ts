import { test, expect } from "@playwright/test";
import { loadDemoMission } from "./helpers";

test.describe("Timeline - Empty State", () => {
  test("shows no mission message", async ({ page }) => {
    await page.goto("/timeline");
    await expect(page.getByText("No Mission Loaded")).toBeVisible();
  });
});

test.describe("Timeline - With Demo Mission", () => {
  test("shows events in the stream", async ({ page }) => {
    await loadDemoMission(page);

    await page.locator("nav").getByText("Timeline").click();
    await expect(page).toHaveURL(/\/timeline/);
    await expect(page.getByText(/\d+ events/)).toBeVisible({ timeout: 10_000 });
  });

  test("filters, scrubs, pauses, resumes, and preserves inspector history", async ({
    page,
  }) => {
    await loadDemoMission(page);

    await page.locator("nav").getByText("Timeline").click();
    await expect(page.getByLabel("Replay position")).toBeVisible({ timeout: 10_000 });

    await page.getByRole("button", { name: "Patches" }).click();
    await expect(page.getByText(/\d+ events/)).toBeVisible();
    await page.getByLabel("Replay position").fill("0");
    await expect(page.getByTestId("timeline-replay-counter")).toHaveText(/^0\/\d+$/);

    await page.getByRole("button", { name: "Play replay" }).click();
    await expect(page.getByTestId("timeline-replay-counter")).not.toHaveText(/^0\//, {
      timeout: 2_000,
    });

    await page.getByRole("button", { name: "Pause replay" }).click();
    const pausedCounter = await page.getByTestId("timeline-replay-counter").textContent();
    await page.waitForTimeout(700);
    await expect(page.getByTestId("timeline-replay-counter")).toHaveText(pausedCounter ?? "");

    await page.getByTestId("event-card").first().click();
    await expect(page).toHaveURL(/[?&]event=/);
    await expect(page.locator("aside")).toBeVisible();

    await page.goBack();
    await expect(page).not.toHaveURL(/[?&]event=/);
    await expect(page.locator("aside")).toHaveCount(0);
  });
});
