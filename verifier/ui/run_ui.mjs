import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const WEB = (process.env.VERIFIER_WEB_URL || "").replace(/\/$/, "");
const SHOTS = process.env.VERIFIER_SHOT_DIR || "ui-shots";
if (!WEB) {
  console.error("[UI] VERIFIER_WEB_URL is required");
  process.exit(2);
}
fs.mkdirSync(SHOTS, { recursive: true });

async function apiRaw(pathname, options) {
  const response = await fetch(WEB + "/api/v1" + pathname, options);
  const text = await response.text();
  let body;
  try { body = JSON.parse(text); } catch (error) { body = text; }
  return { status: response.status, body: body };
}

async function apiJson(pathname, options) {
  const result = await apiRaw(pathname, options);
  if (result.status >= 400) throw new Error("api " + pathname + " -> " + result.status + " " + JSON.stringify(result.body));
  return result.body;
}

async function launch() {
  try {
    return await chromium.launch();
  } catch (error) {
    try { return await chromium.launch({ channel: "msedge" }); } catch (again) { return await chromium.launch({ channel: "chrome" }); }
  }
}

function check(condition, message) {
  if (!condition) throw new Error(message);
}

async function waitText(page, testId, expected, timeoutMs = 8000) {
  const started = Date.now();
  let last = null;
  while (Date.now() - started < timeoutMs) {
    try { last = await page.getByTestId(testId).first().textContent({ timeout: 500 }); } catch (error) { last = null; }
    if (last === expected) return;
    await page.waitForTimeout(150);
  }
  throw new Error("text of [" + testId + "] is " + JSON.stringify(last) + " (expected " + JSON.stringify(expected) + ")");
}

const results = [];

async function scenario(name, fn) {
  try {
    await fn();
    results.push({ name: name, status: "PASS" });
    console.log("[UI] PASS " + name);
  } catch (error) {
    const detail = String(error && error.message ? error.message : error).split("\n")[0];
    results.push({ name: name, status: "FAIL", detail: detail });
    console.log("[UI] FAIL " + name + " :: " + detail);
  }
}

async function scenarioDoubleClick() {
  const pageRoasts = await apiJson("/roasts?status=ROASTING&limit=50");
  const roast = pageRoasts.items[0];
  const rid = roast.id;
  const browser = await launch();
  const context = await browser.newContext();
  const page = await context.newPage();
  let posts = 0;
  page.on("request", function (req) {
    if (req.method() === "POST" && req.url().includes("/api/v1/roasts/" + rid + "/complete")) posts += 1;
  });
  await page.goto(WEB + "/roasts");
  await page.getByTestId("open-complete-" + rid).click();
  await page.getByTestId("complete-output-kg").fill("0.200");
  await page.getByTestId("complete-by").fill("验收员");
  await page.getByTestId("complete-confirm").dblclick();
  await page.waitForTimeout(1200);
  check(posts === 1, "double click sent " + posts + " POST requests (expected 1)");
  await waitText(page, "roast-status-" + rid, "COMPLETED");
  const detail = await apiJson("/roasts/" + rid);
  check(detail.roast.roastedLotId !== null, "roast detail has no roasted lot");
  const newLot = detail.roastedLot.id;
  await page.getByTestId("nav-roasted").click();
  await waitText(page, "roasted-available-" + newLot, "200 g");
  const ledger = await apiJson("/ledger?roastId=" + rid + "&entryType=ROAST_OUTPUT");
  check(ledger.total === 1, "ROAST_OUTPUT ledger count is " + ledger.total + " (expected 1)");
  await page.screenshot({ path: path.join(SHOTS, "ui-1-double-click.png"), fullPage: true });
  await browser.close();
}

async function scenarioSlowRetry() {
  const pageRoasts = await apiJson("/roasts?status=ROASTING&limit=50");
  const roast = pageRoasts.items[0];
  const rid = roast.id;
  const browser = await launch();
  const context = await browser.newContext();
  const page = await context.newPage();
  const bodies = [];
  let posts = 0;
  await page.route("**/api/v1/roasts/" + rid + "/complete", async function (route) {
    if (route.request().method() !== "POST") return route.continue();
    posts += 1;
    try { bodies.push(route.request().postDataJSON()); } catch (error) { bodies.push(null); }
    if (posts === 1) {
      await route.fetch();
      await route.abort("failed");
    } else {
      await route.continue();
    }
  });
  await page.goto(WEB + "/roasts");
  await page.getByTestId("open-complete-" + rid).click();
  await page.getByTestId("complete-output-kg").fill("0.180");
  await page.getByTestId("complete-by").fill("验收员");
  await page.getByTestId("complete-confirm").click();
  await page.getByTestId("complete-error").waitFor({ timeout: 10000 });
  const errorText = await page.getByTestId("complete-error").textContent();
  check(errorText && errorText.length > 0, "no error shown after failed response");
  check(await page.getByTestId("complete-dialog").isVisible(), "dialog closed even though response failed");
  await page.getByTestId("complete-confirm").click();
  await page.getByTestId("complete-dialog").waitFor({ state: "detached", timeout: 10000 });
  await page.waitForTimeout(500);
  check(posts === 2, "expected 2 POST attempts, got " + posts);
  check(bodies.length === 2 && bodies[0] && bodies[0].commandId && bodies[0].commandId === bodies[1].commandId, "retry did not reuse commandId: " + JSON.stringify(bodies));
  const ledger = await apiJson("/ledger?roastId=" + rid + "&entryType=ROAST_OUTPUT");
  check(ledger.total === 1, "ROAST_OUTPUT ledger count is " + ledger.total + " (expected 1 after replay)");
  check(ledger.items[0].qtyGrams === 180, "ledger output grams is " + ledger.items[0].qtyGrams + " (expected 180)");
  const lots = await apiJson("/roasted-lots?roastId=" + rid);
  check(lots.total === 1, "roasted lot count is " + lots.total + " (expected 1)");
  await page.screenshot({ path: path.join(SHOTS, "ui-2-slow-retry.png"), fullPage: true });
  await browser.close();
}

async function scenarioReservationRefresh() {
  const pageLots = await apiJson("/roasted-lots?status=ACTIVE&limit=200");
  let lot = pageLots.items.filter(function (item) { return item.availableGrams >= 1400; })[0];
  if (!lot) lot = pageLots.items.slice().sort(function (a, b) { return b.availableGrams - a.availableGrams; })[0];
  const lid = lot.id;
  const before = lot.availableGrams;
  const qty = 300;
  const browser = await launch();
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto(WEB + "/roasted");
  await waitText(page, "roasted-available-" + lid, before + " g");
  await page.getByTestId("open-reserve-" + lid).click();
  await waitText(page, "reserve-available", before + " g");
  await page.getByTestId("reserve-order").fill("SO-UI-" + lid);
  await page.getByTestId("reserve-qty").fill(String(qty));
  await page.getByTestId("reserve-confirm").click();
  await page.getByTestId("reserve-dialog").waitFor({ state: "detached", timeout: 10000 });
  await waitText(page, "roasted-available-" + lid, (before - qty) + " g");
  await page.getByTestId("roasted-link-" + lid).click();
  await waitText(page, "detail-available", (before - qty) + " g");
  await page.getByTestId("open-reserve-detail").click();
  await waitText(page, "reserve-available", (before - qty) + " g");
  await page.screenshot({ path: path.join(SHOTS, "ui-3-reservation-refresh.png"), fullPage: true });
  await browser.close();
}

async function scenarioOversell() {
  const pageLots = await apiJson("/roasted-lots?status=ACTIVE&limit=200");
  const lot = pageLots.items.filter(function (item) { return item.availableGrams >= 500 && item.availableGrams <= 900; })[0];
  check(!!lot, "no ACTIVE lot with available between 500 and 900 found");
  const lid = lot.id;
  const before = lot.availableGrams;
  const qtyA = before - 100;
  const browser = await launch();
  const contextA = await browser.newContext();
  const contextB = await browser.newContext();
  const pageA = await contextA.newPage();
  const pageB = await contextB.newPage();
  await pageA.goto(WEB + "/roasted");
  await pageB.goto(WEB + "/roasted");
  await waitText(pageA, "roasted-available-" + lid, before + " g");
  await waitText(pageB, "roasted-available-" + lid, before + " g");
  await pageA.getByTestId("open-reserve-" + lid).click();
  await pageA.getByTestId("reserve-order").fill("SO-UI-A-" + lid);
  await pageA.getByTestId("reserve-qty").fill(String(qtyA));
  await pageA.getByTestId("reserve-confirm").click();
  await pageA.getByTestId("reserve-dialog").waitFor({ state: "detached", timeout: 10000 });
  await waitText(pageA, "roasted-available-" + lid, "100 g");
  await pageB.getByTestId("open-reserve-" + lid).click();
  await waitText(pageB, "reserve-available", before + " g");
  await pageB.getByTestId("reserve-order").fill("SO-UI-B-" + lid);
  await pageB.getByTestId("reserve-qty").fill("400");
  await pageB.getByTestId("reserve-confirm").click();
  await pageB.getByTestId("reserve-error").waitFor({ timeout: 10000 });
  const errorText = await pageB.getByTestId("reserve-error").textContent();
  check(errorText.includes("INSUFFICIENT_STOCK"), "error text is " + errorText);
  await waitText(pageB, "reserve-available", "100 g");
  check(await pageB.getByTestId("reserve-dialog").isVisible(), "dialog should stay open after 409");
  await pageB.screenshot({ path: path.join(SHOTS, "ui-4-oversell-error.png"), fullPage: true });
  await browser.close();
}

async function scenarioReportsRefresh() {
  const pageRoasts = await apiJson("/roasts?status=ROASTING&limit=50");
  const roast = pageRoasts.items[0];
  const rid = roast.id;
  const before = await apiJson("/reports/daily?date=2026-06-15");
  const c0 = before.days[0].completedCount;
  const browser = await launch();
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto(WEB + "/reports");
  await waitText(page, "report-count-2026-06-15", String(c0));
  await page.getByTestId("nav-roasts").click();
  await page.getByTestId("open-complete-" + rid).click();
  await page.getByTestId("complete-output-kg").fill("0.200");
  await page.getByTestId("complete-by").fill("验收员");
  await page.getByTestId("complete-confirm").click();
  await page.getByTestId("complete-dialog").waitFor({ state: "detached", timeout: 10000 });
  await page.getByTestId("nav-reports").click();
  await waitText(page, "report-count-2026-06-15", String(c0 + 1));
  await page.screenshot({ path: path.join(SHOTS, "ui-5-reports-refresh.png"), fullPage: true });
  await browser.close();
}

console.log("[UI] scenarios: 5 (double-click, slow-retry, reservation-refresh, oversell-error, reports-refresh)");
await scenario("double-click-completes-once-and-invalidates", scenarioDoubleClick);
await scenario("slow-response-retry-reuses-command-id", scenarioSlowRetry);
await scenario("reservation-refreshes-list-detail-dialog", scenarioReservationRefresh);
await scenario("stale-dialog-oversell-shows-error-and-refreshes", scenarioOversell);
await scenario("reports-refresh-after-completion", scenarioReportsRefresh);

const failed = results.filter(function (item) { return item.status !== "PASS"; });
fs.writeFileSync(path.join(SHOTS, "ui-results.json"), JSON.stringify({ results: results, failed: failed.length }, null, 2));
console.log("[UI] RESULT: " + (failed.length === 0 ? "PASS" : "FAIL") + " (passed=" + (results.length - failed.length) + ", failed=" + failed.length + ")");
process.exit(failed.length === 0 ? 0 : 1);
