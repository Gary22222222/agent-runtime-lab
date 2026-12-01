import { expect, test } from "@playwright/test";

test("switches languages and keeps the selected scenario and filter", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Original coursework tests" })).toBeVisible();
  await expect(page.getByText(/294\/294 passed/)).toBeVisible();
  await page.getByLabel("Scenario").selectOption("approval");
  await page.getByLabel("Event type").selectOption("approval");
  await page.getByRole("button", { name: "Switch to Chinese" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "zh-CN");
  await expect(page.getByRole("heading", { name: "轨迹浏览器" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "原作业测试" })).toBeVisible();
  await page.getByText("按功能查看作业测试覆盖", { exact: true }).click();
  await expect(page.getByRole("row", { name: "邮件优先级 25/25 1" })).toBeVisible();
  await expect(page.getByLabel("场景")).toHaveValue("approval");
  await expect(page.getByLabel("事件类型")).toHaveValue("approval");
  await expect(page.getByText("请求已被拒绝。")).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "轨迹浏览器" })).toBeVisible();
  await page.getByRole("button", { name: "Switch to English" }).click();
  await expect(page.getByRole("heading", { name: "Trace explorer" })).toBeVisible();
});

test("compares policy runs and downloads an offline replay", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Trace explorer" })).toBeVisible();
  await expect(page.getByText("800 credits [base].")).toBeVisible();
  await expect(page.getByText("620 credits [update].")).toBeVisible();
  const jump = page.getByRole("button", { name: "Jump to first difference" });
  await jump.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".highlight")).toBeFocused();
  await expect(page.locator(".highlight")).toContainText("revision_ids");
  const downloaded = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download related replay" }).click();
  expect((await downloaded).suggestedFilename()).toBe("replay-revision.json");
});

test("handles mobile, approval filters and a damaged trace", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  await page.goto("/");
  await page.getByLabel("Scenario").selectOption("approval");
  await expect(page.getByText("The request was declined.")).toBeVisible();
  await page.getByLabel("Event type").selectOption("approval");
  await expect(page.locator(".events")).toContainText("approval");
  await page.getByLabel("Scenario").selectOption("memory");
  await expect(page.getByText("No events match this filter.")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375);
  await page.route("**/data/protocol.json", (route) => route.fulfill({
    json: { schema_version: 9, events: [] },
  }));
  await page.getByLabel("Scenario").selectOption("protocol");
  await expect(page.getByText("This trace has an unsupported format.")).toBeVisible();
});
