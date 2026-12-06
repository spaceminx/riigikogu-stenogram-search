import { test, expect } from "@playwright/test";
import { setupApiMock } from "./support/api.js";

test.describe("Theme toggle and contrast check", () => {
  test("persists dark mode in localStorage and keeps it across reloads", async ({ page }) => {
    const mock = await setupApiMock(page);

    await page.goto("/");
    await page.waitForLoadState("domcontentloaded");

    // Initial theme should be light
    const html = page.locator("html");
    await expect(html).toHaveAttribute("data-theme", "light");

    // Open the header menu details dropdown
    const menuTrigger = page.locator(".header-menu-trigger");
    await menuTrigger.click();

    // Click theme toggle
    const themeBtn = page.locator("button.menu-action[aria-pressed]");
    await themeBtn.click();

    // Should now be dark
    await expect(html).toHaveAttribute("data-theme", "dark");

    // Check localStorage
    const savedTheme = await page.evaluate(() => localStorage.getItem("theme"));
    expect(savedTheme).toBe("dark");

    // Reload and assert dark remains
    await page.reload();
    await page.waitForLoadState("domcontentloaded");
    await expect(html).toHaveAttribute("data-theme", "dark");

    mock.verifyNoErrors();
  });

  test("switches every element's colors at once, without per-element transitions", async ({
    page,
  }) => {
    const mock = await setupApiMock(page);

    await page.goto("/otsing?q=kliima");
    const select = page.locator(".filter-select").first();
    await expect(select).toBeVisible();

    await page.locator(".header-menu-trigger").click();
    await page.locator("button.menu-action[aria-pressed]").click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    // Read right after the switch, then again once any transition would have ended
    const readColors = () =>
      select.evaluate((el) => {
        const style = window.getComputedStyle(el);
        return [style.backgroundColor, style.color, style.borderTopColor];
      });
    const right = await readColors();
    await page.waitForTimeout(500);
    expect(right).toEqual(await readColors());
    // Hover transitions come back after the switch
    await expect(page.locator("html")).not.toHaveClass(/theme-switching/);
    expect(await select.evaluate((el) => window.getComputedStyle(el).transitionDuration)).not.toBe(
      "0s"
    );

    mock.verifyNoErrors();
  });

  // Both themes and the main pages, not four elements on one dark page (RV-94 of the 2026-12-05
  // audit). Each selector must exist: a missing one used to skip its assertion silently.
  const CONTRAST_PAGES = [
    {
      path: "/kohalolek",
      ready: ".attendance-table th",
      selectors: [
        "h1",
        ".page-titlebar span",
        ".nav-btn:not(.active)",
        ".nav-btn.active",
        ".attendance-table th",
      ],
    },
    {
      path: "/fraktsioonid",
      ready: ".faction-card-title",
      selectors: ["h1", ".faction-card-title", ".faction-card-count"],
    },
    {
      path: "/haaletused",
      ready: ".voting-row-time",
      selectors: ["h1", ".voting-row-time"],
    },
  ];

  for (const theme of ["dark", "light"]) {
    for (const { path, ready, selectors } of CONTRAST_PAGES) {
      test(`${theme} theme ${path} passes WCAG AA contrast (>= 4.5, or >= 3 for large/bold text)`, async ({
        page,
      }) => {
        await page.addInitScript((t) => {
          localStorage.setItem("theme", t);
        }, theme);

        const mock = await setupApiMock(page);

        await page.goto(path);
        await page.waitForLoadState("domcontentloaded");

        // Wait for the theme and disable transitions/animations to prevent timing flakes
        await page.waitForSelector(`html[data-theme="${theme}"]`);
        await page.addStyleTag({
          content: "* { transition: none !important; animation: none !important; }",
        });

        // Helper to evaluate element contrast against its effective background
        const getElementContrast = async (selector) => {
          return await page.evaluate((sel) => {
            const el = document.querySelector(sel);
            if (!el) return null;

            function getLuminance(r, g, b) {
              const [rs, gs, bs] = [r, g, b].map((c) => {
                const s = c / 255;
                return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
              });
              return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
            }

            function parseRgb(colorStr) {
              const m = colorStr.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
              return m ? [parseInt(m[1], 10), parseInt(m[2], 10), parseInt(m[3], 10)] : null;
            }

            const style = window.getComputedStyle(el);
            const color = parseRgb(style.color);
            if (!color) return null;

            // Traverse up to find first non-transparent background
            let bgEl = el;
            let bgColor = null;
            while (bgEl) {
              const bgStyle = window.getComputedStyle(bgEl);
              const bg = parseRgb(bgStyle.backgroundColor);
              if (bg && bgStyle.backgroundColor !== "rgba(0, 0, 0, 0)") {
                bgColor = bg;
                break;
              }
              bgEl = bgEl.parentElement;
            }

            if (!bgColor) {
              // The page ground of each theme: #0f172a dark, white light
              bgColor =
                document.documentElement.dataset.theme === "dark" ? [15, 23, 42] : [255, 255, 255];
            }

            const l1 = getLuminance(...color);
            const l2 = getLuminance(...bgColor);
            const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);

            const fontSize = parseFloat(style.fontSize);
            const isBold = parseInt(style.fontWeight, 10) >= 700 || style.fontWeight === "bold";
            const isLarge = fontSize >= 24 || (fontSize >= 18.66 && isBold);

            return {
              ratio,
              isLarge,
              color: style.color,
              bgColor,
            };
          }, selector);
        };

        await expect(page.locator(ready).first()).toBeVisible();
        for (const selector of selectors) {
          const info = await getElementContrast(selector);
          expect(info, `${selector} on ${path}`).not.toBeNull();
          expect(info.ratio, `${selector} contrast on ${path} (${theme})`).toBeGreaterThanOrEqual(
            info.isLarge ? 3.0 : 4.5
          );
        }

        mock.verifyNoErrors();
      });
    }
  }
});
