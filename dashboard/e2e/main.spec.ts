import { expect, test } from "@playwright/test";

test("recording → run → diffs", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Recordings" })).toBeVisible();
  await page.getByRole("link", { name: "rw1" }).click();

  await expect(page.getByRole("heading", { name: "rw1" })).toBeVisible();
  await page.getByRole("link", { name: "#2" }).click();

  await expect(page.getByText("92.2%").first()).toBeVisible();
  await page.getByRole("link", { name: "GET /api/tags" }).click();
  await expect(page.getByRole("heading", { name: /Diffs for/ })).toBeVisible();
  await expect(page.getByText("fresh", { exact: true })).toBeVisible();
});

test("home groups recordings by target with latest parity", async ({ page }) => {
  await page.goto("/");
  const gotify = page.getByRole("region", { name: "gotify" });
  await expect(gotify.getByRole("heading", { name: "gotify" })).toBeVisible();
  await expect(gotify.getByText("no replay yet")).toBeVisible();
  const rw = page.getByRole("region", { name: "realworld" });
  await rw.getByRole("link", { name: "92.2%" }).click();
  await expect(page).toHaveURL(/\/runs\/2$/);
});

test("findings page shows the password leak", async ({ page }) => {
  await page.goto("/recordings/rw1");
  await page.getByRole("link", { name: /Findings/ }).click();
  await expect(page.getByText("$.article.favoritedBy[*].password")).toBeVisible();
  await expect(page.getByText("None found.")).toHaveCount(2);
});
