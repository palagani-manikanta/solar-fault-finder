import { randomUUID } from "node:crypto";

import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "a long password";

async function register(page: Page): Promise<string> {
  const email = `${randomUUID()}@example.com`;
  await page.goto("/");
  await page.getByRole("button", { name: "Create an account" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Your solar systems" })).toBeVisible();
  return email;
}

async function addSystem(page: Page, name: string) {
  await page.getByLabel("New system name").fill(name);
  await page.getByRole("button", { name: "Add system" }).click();
  await expect(page.getByRole("heading", { name })).toBeVisible();
}

test("a new user finds the shaded days in the example", async ({ page }) => {
  await register(page);
  await addSystem(page, "Test roof");
  await page.getByRole("button", { name: "Try the example" }).click();
  await expect(page.getByRole("heading", { name: "16 of 31 sunny days look faulty" })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("row", { name: /16 Mar 2022.*Fault.*low voltage/ })).toBeVisible();

  const chart = page.getByRole("group", { name: /Bars by day/ });
  await page.mouse.move(0, 0); // Otherwise the arrow key continues from the day under the mouse.
  await chart.focus();
  await chart.press("ArrowRight");
  await expect(page.getByText(/^8 Feb 2022: fault/)).toBeVisible();

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});

test("a file that cannot be used says why", async ({ page }) => {
  await register(page);
  await addSystem(page, "Test roof");
  await page.getByLabel("CSV file").setInputFiles({
    name: "bad.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("timestamp,irradiance\n2026-01-01 10:00,500\n"),
  });
  await page.getByLabel("First day").fill("2026-01-01");
  await page.getByLabel("Last day").fill("2026-01-02");
  await page.getByRole("button", { name: "Check for faults" }).click();
  await expect(page.getByText("The file needs voltage and current columns.")).toBeVisible({ timeout: 20_000 });
});

test("signing out closes the pages, and the password opens them again", async ({ page }) => {
  const email = await register(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.goto("/systems");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("the wrong password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Wrong email or password.")).toBeVisible();
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Your solar systems" })).toBeVisible();
});

test("deleting a system asks first", async ({ page }) => {
  await register(page);
  await addSystem(page, "Old roof");
  await page.getByRole("button", { name: "Delete this system" }).click();
  await page.getByRole("button", { name: "Delete system" }).click();
  await expect(page.getByText("Add your first system")).toBeVisible();
});
