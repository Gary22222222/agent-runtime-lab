import { mkdir } from "node:fs/promises";
import { chromium } from "@playwright/test";
import { preview } from "vite";

const target = process.argv[2];
if (!target) throw new Error("Pass an output directory for the screenshots.");
await mkdir(target, { recursive: true });
const server = await preview({ preview: { host: "127.0.0.1", port: 4178, strictPort: true } });
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, reducedMotion: "reduce" });
  await page.goto("http://127.0.0.1:4178/");
  await page.getByText("620 credits [update].").waitFor();
  await page.screenshot({ path: `${target}/01-home.png` });
  await page.getByRole("button", { name: "Jump to first difference" }).click();
  await page.screenshot({ path: `${target}/02-difference.png` });
  await page.getByLabel("Scenario").selectOption("approval");
  await page.getByText("The request was declined.").waitFor();
  await page.getByLabel("Event type").selectOption("approval");
  await page.locator(".events summary").click();
  await page.locator("#explorer").scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${target}/03-approval.png` });
  await page.getByRole("link", { name: "Evaluation", exact: true }).click();
  await page.screenshot({ path: `${target}/04-evaluation.png` });
} finally {
  await browser.close();
  await new Promise((resolve, reject) => server.httpServer.close((error) => error ? reject(error) : resolve()));
}
