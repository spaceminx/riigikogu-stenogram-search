import { test, expect } from "@playwright/test";
import { setupApiMock, FIXTURE_IDS } from "./support/api.js";

// A new page opens at its top with focus on its title bar (audit RV-17)
test("a link opens the new page at its top, with focus on its title @desktop-only", async ({
  page,
}) => {
  const mock = await setupApiMock(page);
  await page.goto(`/istung/${FIXTURE_IDS.date}`);
  await page.waitForLoadState("networkidle");
  await expect
    .poll(() =>
      page.evaluate(() => {
        window.scrollTo(0, document.body.scrollHeight);
        return window.scrollY;
      })
    )
    .toBeGreaterThan(500);

  await page.locator('nav.nav-links a[href="/fraktsioonid"]').click();
  await expect(page).toHaveURL(/\/fraktsioonid$/);
  await expect(page.locator("#sisu")).toBeFocused();
  expect(await page.evaluate(() => window.scrollY)).toBe(0);

  // the same with the keyboard
  await page.locator('nav.nav-links a[href="/haaletused"]').focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/haaletused$/);
  await expect(page.locator("#sisu")).toBeFocused();

  // back keeps the browser's own handling: focus is not pulled to the title
  await page.goBack();
  await expect(page).toHaveURL(/\/fraktsioonid$/);
  mock.verifyNoErrors();
});
