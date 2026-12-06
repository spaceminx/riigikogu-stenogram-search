import { test, expect } from "@playwright/test";
import { setupApiMock } from "./support/api.js";

// A browser that blocks site data throws on every localStorage access (Firefox may give null):
// the site must still render and count the view (audit RV-16)
for (const [name, script] of [
  [
    "throws",
    () =>
      Object.defineProperty(window, "localStorage", {
        get() {
          throw new DOMException("Access is denied for this document.", "SecurityError");
        },
      }),
  ],
  ["is null", () => Object.defineProperty(window, "localStorage", { get: () => null })],
]) {
  test(`the site renders when localStorage ${name}`, async ({ page }) => {
    const mock = await setupApiMock(page);
    await page.addInitScript(script);

    await page.goto("/andmed?ignore_hits=1");
    await expect(page.locator("h1")).toHaveText("Andmed ja privaatsus");
    await expect.poll(() => mock.hits).toEqual([{ path: "/andmed", source: "" }]);
    mock.verifyNoErrors();
  });
}
