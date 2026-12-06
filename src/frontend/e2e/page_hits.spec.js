import { test, expect } from "@playwright/test";
import { setupApiMock } from "./support/api.js";

// The page-view count goes to the API host; the site's own host has no /api (audit RV-11)
test("a page view is counted at the API, with the link's source", async ({ page }) => {
  const mock = await setupApiMock(page);

  await page.goto("/fraktsioonid?utm_source=fb_reel");
  await expect.poll(() => mock.hits).toEqual([{ path: "/fraktsioonid", source: "fb_reel" }]);
  mock.verifyNoErrors();
});
