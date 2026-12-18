import { expect, test } from "@playwright/test";

// Needs the backend running on NEXT_PUBLIC_API_URL (default http://127.0.0.1:8000/api/v1)
// with the default developer account. Playwright starts the dashboard itself.
const USERNAME = process.env.GENESIS_E2E_USER ?? "developer";
const PASSWORD = process.env.GENESIS_E2E_PASSWORD ?? "devpassword";

test.describe("Genesis dashboard end-to-end", () => {
  test("signs in, compiles the sample spec and opens every run view", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Username").fill(USERNAME);
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("button", { name: "Sign In" }).click();
    await page.waitForURL("**/dashboard");

    await page.goto("/compiler");
    await page.getByRole("button", { name: /Run Compiler/ }).click();
    await expect(page.getByText(/Compilation complete/)).toBeVisible({ timeout: 120_000 });

    await page.getByRole("link", { name: /View latest known Run/ }).click();
    await expect(page).toHaveURL(/\/projects\/[^/]+\/runs\/[^/]+$/);
    const runUrl = page.url();

    await page.goto(`${runUrl}/report`);
    await expect(page.getByText(/Rule Engine/).first()).toBeVisible();

    await page.goto(`${runUrl}/architecture`);
    await expect(page.getByText(/graph/i).first()).toBeVisible();

    await page.goto(`${runUrl}/workspace`);
    await expect(page.getByText("frontend").first()).toBeVisible();

    await page.goto(`${runUrl}/artifacts`);
    const bundleLink = page.getByRole("link", { name: /Download deployment_bundle\.zip/ });
    await expect(bundleLink).toBeVisible();

    const download = page.waitForEvent("download");
    await bundleLink.click();
    expect((await download).suggestedFilename()).toBe("deployment_bundle.zip");
  });
});
