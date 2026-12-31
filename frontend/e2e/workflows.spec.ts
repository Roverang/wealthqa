import { expect, test, type Page } from "@playwright/test";

const shot = (page: Page, name: string) =>
  page.screenshot({ path: `../docs/screenshots/${name}.png`, fullPage: true });

const money = (value: string) =>
  Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

test.describe.configure({ mode: "serial" });

test("overview shows AUM that matches the API", async ({ page, request }) => {
  const summary = await (await request.get("/api/dashboard/summary")).json();
  await page.goto("/");
  await expect(page.getByTestId("aum")).toHaveText(money(summary.aum));
  await expect(page.getByRole("cell", { name: "WQ-EQ" })).toBeVisible();
  await shot(page, "01-overview");
});

test("onboard a client, pass KYC and open a portfolio", async ({ page }) => {
  await page.goto("/#/clients");
  await page.getByLabel("Full name").fill("Nia Browsertest");
  await page.getByLabel("Email").fill("nia@example.test");
  await page.getByLabel("Date of birth").fill("1991-03-04");
  await page.getByRole("button", { name: "Create client" }).click();
  await expect(page.getByRole("status")).toContainText("KYC pending");

  const row = page.getByRole("row", { name: /Nia Browsertest/ });
  await row.getByRole("button", { name: "Run KYC" }).click();
  await expect(row).toContainText("VERIFIED");
  await row.getByRole("button", { name: "Open portfolio" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Opened portfolio" })).toBeVisible();
  await shot(page, "02-onboarding");
});

test("publish NAV and settle the pending subscription", async ({ page }) => {
  await page.goto("/#/funds");
  await expect(page.getByRole("img", { name: "NAV per unit over time" })).toBeVisible();
  await page.getByRole("img", { name: "NAV per unit over time" }).hover();
  await shot(page, "03-nav-history");
  await page.getByRole("button", { name: "Publish" }).click();
  await expect(page.getByRole("status")).toContainText("for 2026-10-01");

  await page.getByRole("link", { name: "Transactions" }).click();
  await page.getByLabel("Status").selectOption("PENDING");
  await page.getByRole("button", { name: "Settle" }).click();
  await expect(page.getByRole("status")).toContainText("is now SETTLED");
  await page.getByLabel("Status").selectOption("");
  await expect(page.getByRole("cell", { name: "TXN-SEED-0001", exact: true })).toBeVisible();
  await shot(page, "04-transactions");
});

test("redemption beyond holdings is refused, a valid one is accepted", async ({ page }) => {
  await page.goto("/#/portfolios");
  await expect(page.getByTestId("portfolio-value")).not.toHaveText("…");
  await page.getByLabel("Type").selectOption("REDEMPTION");
  await page.getByLabel("Trade date").fill("2026-10-02");
  await page.getByLabel("Amount (USD) or units to redeem").fill("999999999");
  await page.getByRole("button", { name: "Submit instruction" }).click();
  await expect(page.getByRole("alert")).toContainText("units are available");
  await shot(page, "05-insufficient-holdings");

  await page.getByLabel("Amount (USD) or units to redeem").fill("1");
  await page.getByRole("button", { name: "Submit instruction" }).click();
  await expect(page.getByRole("status")).toContainText("is PENDING");
});

test("reconciliation finds the injected breaks and a clean baseline", async ({ page }) => {
  await page.goto("/#/reconciliation");
  await page.getByRole("button", { name: "Reconcile DEMO_DISCREPANCY" }).click();
  await expect(page.getByTestId("exception-count")).toHaveText("7");
  await expect(page.getByRole("cell", { name: "DUPLICATE_IN_CUSTODIAN" })).toBeVisible();
  await shot(page, "06-reconciliation-exceptions");

  await page.getByRole("button", { name: "Reconcile BASELINE" }).click();
  await expect(page.getByText("No exceptions: ledger and custodian agree")).toBeVisible();
});

test("QA page reports only recorded results", async ({ page, request }) => {
  const qa = await (await request.get("/api/qa/summary")).json();
  await page.goto("/#/qa");
  if (qa.available) {
    await expect(page.getByRole("cell", { name: qa.suites[0].name })).toBeVisible();
    await shot(page, "07-qa-results");
  } else {
    await expect(page.getByText("No results yet")).toBeVisible();
  }
});
