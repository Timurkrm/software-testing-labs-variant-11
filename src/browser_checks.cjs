"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const url = process.argv[2] || "http://127.0.0.1:8000/";
const executables = process.argv.slice(3);
const screens = process.env.BROWSER_SCREENSHOTS;
const failures = [];
const reports = [];

const compact = (value) => value.replace(/\s+/g, " ").trim();

async function exercise(executable, index) {
  const name = executable ? path.basename(executable, ".exe") : "chromium";
  const browser = await chromium.launch({ executablePath: executable, headless: true });
  const errors = [];
  const page = await browser.newPage({ locale: "ru-RU", viewport: { width: 1200, height: 900 } });
  page.on("pageerror", (error) => errors.push(error.message));
  const result = page.locator("#result");
  const total = page.locator("#total");
  const alert = page.getByRole("alert");
  const submit = page.getByRole("button", { name: "Рассчитать" });
  const rows = [];

  async function check(id, expected, run) {
    try {
      const observed = await run();
      assert.deepEqual(observed, expected);
      rows.push({ id, expected, observed, passed: true });
    } catch (error) {
      rows.push({ id, expected, observed: error.message, passed: false });
      failures.push(name + " " + id);
    }
  }

  async function calculate(expectedStatus) {
    const responsePromise = page.waitForResponse((response) =>
      response.url().endsWith("/api/calculate") && response.request().method() === "POST",
      { timeout: 5000 });
    await submit.click({ timeout: 5000 });
    const response = await responsePromise;
    assert.equal(response.status(), expectedStatus);
    return response.json();
  }

  try {
    await check("WEB-01", "200; Расчёт стоимости поездки; результат скрыт", async () => {
      const response = await page.goto(url, { timeout: 8000 });
      assert.equal(await result.isVisible(), false);
      return response.status() + "; " + await page.title() + "; результат скрыт";
    });
    await check("WEB-02", "479,50 ₽; Шаттл → Такси → Минивэн", async () => {
      await calculate(200);
      await result.waitFor({ timeout: 5000 });
      const names = await page.locator("#comparison dt").allTextContents();
      const observed = compact(await total.textContent()) + "; " + names.join(" → ");
      if (screens && index === 0) await page.screenshot({ path: path.join(screens, "web-default.png") });
      return observed;
    });
    await check("WEB-03", "1 059,50 ₽; Шаттл → Минивэн", async () => {
      await page.locator("#km").fill("19,5");
      await page.locator("#pax").fill("6");
      await page.locator("#mode").selectOption("van");
      await page.locator("#channel").selectOption("web");
      await calculate(200);
      await result.waitFor({ timeout: 5000 });
      const names = await page.locator("#comparison dt").allTextContents();
      return compact(await total.textContent()) + "; " + names.join(" → ");
    });
    await check("WEB-04", "422; Такси: максимум 4 пассажиров; результат скрыт", async () => {
      await page.locator("#mode").selectOption("taxi");
      await calculate(422);
      await alert.waitFor({ timeout: 5000 });
      assert.equal(await result.isVisible(), false);
      if (screens && index === 0) await page.screenshot({ path: path.join(screens, "web-error.png") });
      return "422; " + compact(await alert.textContent()) + "; результат скрыт";
    });
    await check("WEB-05", "12,5; 3; taxi; desk; сообщение и результат скрыты", async () => {
      await page.getByRole("button", { name: "Сбросить" }).click({ timeout: 5000 });
      const values = await Promise.all(["#km", "#pax", "#mode", "#channel"].map(
        (selector) => page.locator(selector).inputValue()));
      assert.equal(await alert.isVisible(), false);
      assert.equal(await result.isVisible(), false);
      return values.join("; ") + "; сообщение и результат скрыты";
    });
    await check("WEB-06", "375×800; ширина документа 375 px; 479,50 ₽", async () => {
      await page.setViewportSize({ width: 375, height: 800 });
      await calculate(200);
      await result.waitFor({ timeout: 5000 });
      const width = await page.evaluate(() => document.documentElement.scrollWidth);
      if (screens && index === 0) {
        await page.screenshot({ path: path.join(screens, "web-narrow.png"), fullPage: true });
      }
      return "375×800; ширина документа " + width + " px; " + compact(await total.textContent());
    });
    await check("WEB-07", [], async () => errors);
    reports.push({ name, version: browser.version(), rows });
  } finally {
    await browser.close();
  }
}

async function main() {
  if (screens) fs.mkdirSync(screens, { recursive: true });
  for (const [index, exe] of (executables.length ? executables : [undefined]).entries()) {
    await exercise(exe, index);
  }
  console.log(JSON.stringify(reports, null, 2));
  if (failures.length) process.exitCode = 1;
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});

