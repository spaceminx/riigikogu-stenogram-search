import fs from "node:fs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import middleware, {
  config,
  injectOpenGraphTags,
  LIST_PAGES,
  isBotUserAgent,
  isValidSittingDate,
  parseRouteInfo,
  resolveListPageMetadata,
  resolveOgMetadata,
} from "../middleware.js";

describe("Open Graph middleware helpers", () => {
  describe("isBotUserAgent", () => {
    it("identifies social media bots and search engine crawlers", () => {
      assert.strictEqual(
        isBotUserAgent("facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)"),
        true
      );
      assert.strictEqual(isBotUserAgent("Twitterbot/1.0"), true);
      assert.strictEqual(
        isBotUserAgent("Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)"),
        true
      );
      assert.strictEqual(isBotUserAgent("LinkedInBot/1.0"), true);
      assert.strictEqual(
        isBotUserAgent("Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"),
        true
      );
      assert.strictEqual(isBotUserAgent("TelegramBot (like TwitterBot)"), true);
      assert.strictEqual(
        isBotUserAgent("Mozilla/5.0 (compatible; redditbot/1.0; +http://www.reddit.com/feedback)"),
        true
      );
      assert.strictEqual(
        isBotUserAgent("http.rb/5.1.1 (Mastodon/4.3.0; +https://mstdn.ee/)"),
        true
      );
      assert.strictEqual(isBotUserAgent("Mozilla/5.0 (compatible; Bluesky Cardyb/1.1)"), true);
      assert.strictEqual(isBotUserAgent("Mozilla/5.0 (compatible; Embedly/0.2)"), true);
    });

    it("rejects normal browser user agents", () => {
      assert.strictEqual(
        isBotUserAgent(
          "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        false
      );
      assert.strictEqual(
        isBotUserAgent(
          "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        ),
        false
      );
      assert.strictEqual(isBotUserAgent(""), false);
      assert.strictEqual(isBotUserAgent(null), false);
    });
  });

  describe("isValidSittingDate", () => {
    it("accepts valid YYYY-MM-DD dates", () => {
      assert.strictEqual(isValidSittingDate("2026-10-14"), true);
      assert.strictEqual(isValidSittingDate("2024-02-29"), true); // leap year
      assert.strictEqual(isValidSittingDate("2019-01-01"), true);
    });

    it("rejects invalid or non-date strings", () => {
      assert.strictEqual(isValidSittingDate("2023-02-29"), false); // not leap year
      assert.strictEqual(isValidSittingDate("2026-13-01"), false); // invalid month
      assert.strictEqual(isValidSittingDate("2026-00-10"), false);
      assert.strictEqual(isValidSittingDate("2026-05-32"), false);
      assert.strictEqual(isValidSittingDate("invalid-date"), false);
      assert.strictEqual(isValidSittingDate("../attack"), false);
      assert.strictEqual(isValidSittingDate(""), false);
      assert.strictEqual(isValidSittingDate(null), false);
    });
  });

  describe("parseRouteInfo", () => {
    it("extracts routeType and id for supported entities", () => {
      assert.deepStrictEqual(parseRouteInfo("/saadik/test-uuid-123"), {
        routeType: "saadik",
        id: "test-uuid-123",
      });
      assert.deepStrictEqual(parseRouteInfo("/kone/550405"), {
        routeType: "kone",
        id: "550405",
      });
      assert.deepStrictEqual(parseRouteInfo("/eelnou/draft-uuid-456/"), {
        routeType: "eelnou",
        id: "draft-uuid-456",
      });
      assert.deepStrictEqual(parseRouteInfo("/haaletus/vote-uuid-789"), {
        routeType: "haaletus",
        id: "vote-uuid-789",
      });
      assert.deepStrictEqual(parseRouteInfo("/istung/2024-03-15"), {
        routeType: "istung",
        id: "2024-03-15",
      });
    });

    it("returns null for non-supported paths", () => {
      assert.strictEqual(parseRouteInfo("/"), null);
      assert.strictEqual(parseRouteInfo("/otsing"), null);
      assert.strictEqual(parseRouteInfo("/kohalolek"), null);
      assert.strictEqual(parseRouteInfo("/andmed"), null);
    });
  });

  describe("resolveOgMetadata", () => {
    it("resolves saadik with the site's own image, never the member's photo", () => {
      const meta = resolveOgMetadata("saadik", "uuid-1", {
        full_name: "Kaja Kallas",
        photo_url: "https://api.riigikogu.ee/photo.jpg",
      });
      assert.strictEqual(meta.title, "Kaja Kallas — Riigivaade");
      assert.strictEqual(meta.type, "profile");
      assert.strictEqual(meta.url, "https://www.riigivaade.me/saadik/uuid-1");
      // link cards keep a copy, which the Riigikogu photo terms do not allow (audit RV-18)
      assert.strictEqual(meta.image, null);
    });

    it("does NOT include og:image for other entity types", () => {
      const speechMeta = resolveOgMetadata("kone", "123", {
        speaker: "Jüri Ratas",
        date: "2024-02-10",
        text: "Austatud esimees! Head kolleegid!",
      });
      assert.strictEqual(speechMeta.image, null);

      const voteMeta = resolveOgMetadata("haaletus", "v-1", {
        description: "Seaduseelnõu lõpphääletus",
      });
      assert.strictEqual(voteMeta.image, null);
      assert.strictEqual(voteMeta.title, "Seaduseelnõu lõpphääletus — Riigivaade");

      const draftVoteMeta = resolveOgMetadata("haaletus", "v-2", {
        description: "Lõpphääletus",
        related_document: { reference: "855", title: "Relvaseaduse muutmise seadus" },
      });
      assert.strictEqual(
        draftVoteMeta.title,
        "Lõpphääletus: Relvaseaduse muutmise seadus — Riigivaade"
      );

      const draftMeta = resolveOgMetadata("eelnou", "d-1", {
        title: "Riigieelarve seadus",
      });
      assert.strictEqual(draftMeta.image, null);

      const markedDraftMeta = resolveOgMetadata("eelnou", "d-2", {
        title: "Taimekaitseseaduse muutmise seadus",
        mark: 919,
        type_code: "SE",
      });
      assert.strictEqual(
        markedDraftMeta.description,
        "Riigikogu eelnõu 919 SE „Taimekaitseseaduse muutmise seadus“ lugemised ja hääletused."
      );

      const sessionMeta = resolveOgMetadata("istung", "2024-02-10", null);
      assert.strictEqual(sessionMeta.image, null);
      assert.strictEqual(sessionMeta.title, "Istung 10.02.2024 — Riigivaade");
    });
  });

  describe("injectOpenGraphTags", () => {
    const baseHtml = `<!doctype html><html><head><title>Orig</title></head><body><div id="root"></div></body></html>`;

    it("injects og tags before </head>", () => {
      const meta = {
        title: "Kaja Kallas — Riigivaade",
        description: "Kaja Kallase profiil",
        url: "https://www.riigivaade.me/saadik/uuid-1",
        type: "profile",
        image: "https://api.riigikogu.ee/photo.jpg",
      };

      const out = injectOpenGraphTags(baseHtml, meta);
      assert.ok(out.includes('<meta property="og:title" content="Kaja Kallas — Riigivaade" />'));
      assert.ok(out.includes('<meta property="og:description" content="Kaja Kallase profiil" />'));
      assert.ok(
        out.includes('<meta property="og:url" content="https://www.riigivaade.me/saadik/uuid-1" />')
      );
      assert.ok(out.includes('<meta property="og:type" content="profile" />'));
      assert.ok(out.includes('<meta property="og:site_name" content="Riigivaade" />'));
      assert.ok(
        out.includes('<meta property="og:image" content="https://api.riigikogu.ee/photo.jpg" />')
      );
      assert.ok(out.indexOf('<meta property="og:title"') < out.indexOf("</head>"));
    });

    it("escapes quotes and special characters in metadata", () => {
      const meta = {
        title: 'Hääletus "Maksuseadus & muudatused" <1> — Riigivaade',
        description: 'Kirjeldus "jutumärkidega"',
        url: "https://www.riigivaade.me/haaletus/1",
        type: "article",
      };

      const out = injectOpenGraphTags(baseHtml, meta);
      assert.ok(out.includes("&quot;Maksuseadus &amp; muudatused&quot; &lt;1&gt;"));
      assert.ok(out.includes("&quot;jutumärkidega&quot;"));
      assert.ok(!out.includes('<meta property="og:image"'));
    });

    it("keeps $ replacement patterns in API text literal", () => {
      const out = injectOpenGraphTags(baseHtml, {
        title: "Hind $& ja $' — Riigivaade",
        description: "Kulu 5$` eurot",
      });
      assert.ok(out.includes('content="Hind $&amp; ja $&#39; — Riigivaade"'));
      assert.ok(out.includes('content="Kulu 5$` eurot"'));
      assert.strictEqual(out.match(/<\/head>/g).length, 1);
      assert.ok(out.endsWith("</html>"));
    });

    it("replaces the site-wide defaults from index.html instead of duplicating them", () => {
      const indexHtml = fs.readFileSync(new URL("../index.html", import.meta.url), "utf8");
      const count = (html, property) =>
        (html.match(new RegExp(`property="${property}"`, "g")) || []).length;

      const speech = injectOpenGraphTags(indexHtml, {
        title: "Kõneleja, 21.10.2026 — Riigivaade",
        description: "Kõne algus...",
        url: "https://www.riigivaade.me/kone/1",
        type: "article",
        image: null,
      });
      for (const property of ["og:title", "og:description", "og:url", "og:type", "og:site_name"]) {
        assert.strictEqual(count(speech, property), 1, property);
      }
      assert.ok(speech.includes('content="Kõneleja, 21.10.2026 — Riigivaade"'));
      assert.ok(speech.includes('content="https://www.riigivaade.me/og-image.png"'));

      const person = injectOpenGraphTags(indexHtml, {
        title: "Kaja Kallas — Riigivaade",
        image: "https://api.riigikogu.ee/photo.jpg",
      });
      assert.strictEqual(count(person, "og:image"), 1);
      assert.strictEqual(count(person, "og:image:width"), 0);
      assert.ok(person.includes('content="https://api.riigikogu.ee/photo.jpg"'));
    });

    it("ships a 1200 × 630 preview image", () => {
      const png = fs.readFileSync(new URL("../public/og-image.png", import.meta.url));
      assert.strictEqual(png.readUInt32BE(16), 1200);
      assert.strictEqual(png.readUInt32BE(20), 630);
    });

    it("replaces the page title and description for previews", () => {
      const html = `<!doctype html><html><head>
    <meta
      name="description"
      content="Üldine kirjeldus"
    />
    <title>Riigivaade — üldine</title>
  </head><body></body></html>`;
      const out = injectOpenGraphTags(html, {
        title: "Kaja Kallas — Riigivaade",
        description: "Kaja Kallase profiil",
      });
      assert.ok(out.includes("<title>Kaja Kallas — Riigivaade</title>"));
      assert.ok(out.includes('<meta name="description" content="Kaja Kallase profiil" />'));
      assert.ok(!out.includes("Üldine kirjeldus"));
      assert.ok(!out.includes("Riigivaade — üldine"));
    });
  });

  describe("list pages", () => {
    it("every list page runs the middleware and is an SPA route", () => {
      const vercel = JSON.parse(
        fs.readFileSync(new URL("../vercel.json", import.meta.url), "utf8")
      );
      const rewrites = vercel.rewrites.map((r) => r.source);
      for (const path of Object.keys(LIST_PAGES)) {
        assert.ok(config.matcher.includes(path), path);
        assert.ok(rewrites.includes(path), path);
      }
    });

    it("gives a list page its own address and title, keeping the filters", () => {
      const meta = resolveListPageMetadata("/kohalolek", "?koosseis=15");
      assert.strictEqual(meta.title, "Kohalolek — Riigivaade");
      assert.strictEqual(meta.url, "https://www.riigivaade.me/kohalolek?koosseis=15");
      assert.strictEqual(
        resolveListPageMetadata("/kohalolek/", "").url,
        "https://www.riigivaade.me/kohalolek"
      );
      assert.strictEqual(resolveListPageMetadata("/", ""), null);
      assert.strictEqual(resolveListPageMetadata("/saadik/x", ""), null);
    });

    it("names the search query in a shared search", () => {
      const meta = resolveListPageMetadata("/otsing", "?q=eelarve");
      assert.strictEqual(meta.title, "eelarve — otsing — Riigivaade");
      assert.strictEqual(resolveListPageMetadata("/otsing", "").title, "Otsing — Riigivaade");
    });

    it("the shell has no fixed og:url, so an unhandled page is not shared as the home page", () => {
      const indexHtml = fs.readFileSync(new URL("../index.html", import.meta.url), "utf8");
      assert.ok(!indexHtml.includes('property="og:url"'));
    });
  });

  describe("middleware execution", () => {
    const originalFetch = globalThis.fetch;

    it("serves a list page to a preview bot with its own tags and no API call", async () => {
      const fetchCalls = [];
      const indexHtml = fs.readFileSync(new URL("../index.html", import.meta.url), "utf8");
      globalThis.fetch = async (url) => {
        fetchCalls.push(String(url));
        return new Response(indexHtml, { status: 200, headers: { "content-type": "text/html" } });
      };
      try {
        const req = new Request("https://www.riigivaade.me/kohalolek?koosseis=15", {
          headers: { "user-agent": "facebookexternalhit/1.1" },
        });
        const resp = await middleware(req);
        assert.strictEqual(resp.status, 200);
        const body = await resp.text();
        assert.ok(
          body.includes(
            '<meta property="og:url" content="https://www.riigivaade.me/kohalolek?koosseis=15" />'
          )
        );
        assert.ok(body.includes("<title>Kohalolek — Riigivaade</title>"));
        assert.strictEqual((body.match(/property="og:title"/g) || []).length, 1);
        assert.deepStrictEqual(fetchCalls, ["https://www.riigivaade.me/index.html"]);
      } finally {
        globalThis.fetch = originalFetch;
      }
    });

    // index.html, the list of sitting dates and 404.html; anything else fails the test
    function sittingFetch(calls, datesResponse) {
      return async (url) => {
        const urlStr = String(url);
        calls.push(urlStr);
        if (urlStr.endsWith("/index.html")) {
          return new Response("<html><head><title>App</title></head><body></body></html>", {
            status: 200,
            headers: { "content-type": "text/html" },
          });
        }
        if (urlStr.endsWith("/sessions/dates")) return datesResponse();
        if (urlStr.endsWith("/404.html")) {
          return new Response("<html><body>Page not found</body></html>", { status: 200 });
        }
        throw new Error(`Unexpected fetch call: ${urlStr}`);
      };
    }
    const datesList = () =>
      new Response(JSON.stringify({ dates: ["2026-10-15", "2026-10-14"] }), { status: 200 });
    const sittingRequest = (date) =>
      new Request(`https://www.riigivaade.me/istung/${date}`, {
        headers: { "user-agent": "facebookexternalhit/1.1" },
      });

    it("serves /istung/:date for a sitting date, reading only the date list", async () => {
      const calls = [];
      globalThis.fetch = sittingFetch(calls, datesList);
      try {
        const resp = await middleware(sittingRequest("2026-10-14"));
        assert.strictEqual(resp.status, 200);
        assert.strictEqual(resp.headers.get("x-robots-tag"), "all");
        const body = await resp.text();
        assert.ok(
          body.includes('<meta property="og:title" content="Istung 14.10.2026 — Riigivaade" />')
        );
        // Never the heavy /sessions/{date}
        assert.deepStrictEqual(calls.sort(), [
          "https://api.riigivaade.me/sessions/dates",
          "https://www.riigivaade.me/index.html",
        ]);
      } finally {
        globalThis.fetch = originalFetch;
      }
    });

    it("returns 404 with noindex for a valid date without a sitting", async () => {
      globalThis.fetch = sittingFetch([], datesList);
      try {
        const resp = await middleware(sittingRequest("2026-11-21"));
        assert.strictEqual(resp.status, 404);
        assert.strictEqual(resp.headers.get("x-robots-tag"), "noindex");
        assert.ok((await resp.text()).includes("Page not found"));
      } finally {
        globalThis.fetch = originalFetch;
      }
    });

    it("serves the sitting page with noindex when the date list cannot be read", async () => {
      globalThis.fetch = sittingFetch([], () => new Response("{}", { status: 503 }));
      try {
        const resp = await middleware(sittingRequest("2026-10-14"));
        assert.strictEqual(resp.status, 200);
        assert.strictEqual(resp.headers.get("x-robots-tag"), "noindex");
      } finally {
        globalThis.fetch = originalFetch;
      }
    });

    it("returns 404 with 404.html when API returns 404 for saadik", async () => {
      globalThis.fetch = async (url) => {
        const urlStr = String(url);
        if (urlStr.includes("/index.html")) {
          return new Response("<html><head></head><body></body></html>", { status: 200 });
        }
        if (urlStr.includes("/persons/non-existent-uuid")) {
          return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
        }
        if (urlStr.includes("/404.html")) {
          return new Response(
            "<html><head><title>404</title></head><body>Page not found</body></html>",
            {
              status: 200,
            }
          );
        }
        throw new Error(`Unexpected fetch: ${urlStr}`);
      };

      try {
        const req = new Request("https://www.riigivaade.me/saadik/non-existent-uuid", {
          headers: { "user-agent": "Twitterbot/1.0" },
        });

        const resp = await middleware(req);
        assert.ok(resp);
        assert.strictEqual(resp.status, 404);

        const body = await resp.text();
        assert.ok(body.includes("Page not found"));
        // Ensure no OG tags were injected into 404 response
        assert.ok(!body.includes('property="og:title"'));
      } finally {
        globalThis.fetch = originalFetch;
      }
    });

    it("returns 404 when the API rejects a malformed id with 422", async () => {
      globalThis.fetch = async (url) => {
        const urlStr = String(url);
        if (urlStr.includes("/index.html")) {
          return new Response("<html><head></head><body></body></html>", { status: 200 });
        }
        if (urlStr.includes("/speeches/abc")) {
          return new Response(JSON.stringify({ detail: [] }), { status: 422 });
        }
        if (urlStr.includes("/404.html")) {
          return new Response("<html><body>Page not found</body></html>", { status: 200 });
        }
        throw new Error(`Unexpected fetch: ${urlStr}`);
      };

      try {
        const req = new Request("https://www.riigivaade.me/kone/abc", {
          headers: { "user-agent": "Twitterbot/1.0" },
        });
        const resp = await middleware(req);
        assert.strictEqual(resp.status, 404);
        assert.ok((await resp.text()).includes("Page not found"));
      } finally {
        globalThis.fetch = originalFetch;
      }
    });

    it("returns 404 with 404.html for invalid sitting date format", async () => {
      globalThis.fetch = async (url) => {
        const urlStr = String(url);
        if (urlStr.includes("/404.html")) {
          return new Response(
            "<html><head><title>404</title></head><body>Page not found</body></html>",
            {
              status: 200,
            }
          );
        }
        throw new Error(`Unexpected fetch: ${urlStr}`);
      };

      try {
        const req = new Request("https://www.riigivaade.me/istung/invalid-date", {
          headers: { "user-agent": "Slackbot 1.0" },
        });

        const resp = await middleware(req);
        assert.ok(resp);
        assert.strictEqual(resp.status, 404);
        const body = await resp.text();
        assert.ok(body.includes("Page not found"));
      } finally {
        globalThis.fetch = originalFetch;
      }
    });
  });
});
