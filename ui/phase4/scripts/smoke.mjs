import { chromium } from "playwright-core";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";

const executablePath =
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const artifacts = resolve(process.cwd(), "..", "..", "artifacts");
await mkdir(artifacts, { recursive: true });

const browser = await chromium.launch({
  executablePath,
  headless: true,
});
const page = await browser.newPage({
  viewport: { width: 1440, height: 960 },
  deviceScaleFactor: 1,
});
const browserErrors = [];

page.on("console", (message) => {
  if (message.type() === "error") browserErrors.push(message.text());
});
page.on("pageerror", (error) => browserErrors.push(error.message));

await page.goto("http://127.0.0.1:8000", { waitUntil: "networkidle" });
await page.locator(".hero-title").waitFor();
await page.getByLabel("Resume Memory").uncheck();
await page.getByLabel("Planner offline").check();
await page.getByRole("button", { name: "Chạy Autonomous Plan" }).click();
await page.getByText("Kế hoạch đang sống").waitFor({ timeout: 30_000 });
await page.getByText("Grounded roadmap").waitFor({ timeout: 30_000 });
await page.locator("#planning").scrollIntoViewIfNeeded();
await page.waitForTimeout(900);
await page.locator("#execution").scrollIntoViewIfNeeded();
await page.waitForTimeout(900);
await page.locator("#roadmap").scrollIntoViewIfNeeded();
await page.waitForTimeout(900);
await page.locator("#top").scrollIntoViewIfNeeded();
await page.waitForTimeout(350);

const desktopOverflow = await page.evaluate(
  () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
);
if (desktopOverflow > 1) {
  throw new Error(`Desktop horizontal overflow: ${desktopOverflow}px`);
}
await page.screenshot({
  path: resolve(artifacts, "phase4-ui-desktop.png"),
  fullPage: true,
});

await page.setViewportSize({ width: 390, height: 844 });
await page.waitForTimeout(250);
const mobileOverflow = await page.evaluate(
  () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
);
if (mobileOverflow > 1) {
  throw new Error(`Mobile horizontal overflow: ${mobileOverflow}px`);
}
await page.screenshot({
  path: resolve(artifacts, "phase4-ui-mobile.png"),
  fullPage: true,
});

const result = {
  title: await page.title(),
  status: await page.locator(".runtime-state").innerText(),
  planningTasks: await page.locator(".plan-slice").count(),
  traceCards: await page.locator(".trace-card").count(),
  desktopOverflow,
  mobileOverflow,
  browserErrors,
};

console.log(JSON.stringify(result, null, 2));
await browser.close();

if (browserErrors.length) process.exitCode = 1;
