import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { pageHitFor } from "../src/lib/pageHits.js";

function memoryStorage() {
  const data = new Map();
  return {
    getItem: (k) => (data.has(k) ? data.get(k) : null),
    setItem: (k, v) => data.set(k, String(v)),
  };
}

describe("pageHitFor (RV-52)", () => {
  it("counts the arrival with its source and a new path, not query string changes", () => {
    const storage = memoryStorage();
    let last = null;
    const hits = [];
    const visit = (pathname, search) => {
      const hit = pageHitFor(last, pathname, search, storage);
      last = pathname;
      if (hit) hits.push(hit);
    };
    visit("/fraktsioonid", "?utm_source=x");
    visit("/fraktsioonid", "?role=a");
    visit("/fraktsioonid", "?role=b&page=2");
    visit("/otsing", "?q=kliima");
    visit("/otsing", "?q=eelarve");
    assert.deepEqual(hits, [
      { path: "/fraktsioonid", source: "x" },
      { path: "/otsing", source: "" },
    ]);
  });

  it("keeps the opt-out and counts nothing after it", () => {
    const storage = memoryStorage();
    assert.equal(pageHitFor(null, "/", "?ignore_hits=1", storage), null);
    assert.equal(pageHitFor("/", "/otsing", "", storage), null);
  });

  it("still counts when storage is blocked", () => {
    const blocked = {
      getItem() {
        throw new Error("blocked");
      },
      setItem() {
        throw new Error("blocked");
      },
    };
    assert.deepEqual(pageHitFor(null, "/", "", blocked), { path: "/", source: "" });
    assert.deepEqual(pageHitFor(null, "/", "", null), { path: "/", source: "" });
  });
});

it("the privacy text names what is stored and counted (RV-92 of the 2026-12-05 audit)", async () => {
  const { readFile } = await import("node:fs/promises");
  const page = await readFile(new URL("../src/routes/PrivacyView.jsx", import.meta.url), "utf8");
  const text = page.replace(/\s+/g, " ");
  assert.match(text, /utm_source-märgis/);
  assert.match(text, /ignore_hits=1/);
  assert.doesNotMatch(text, /viiteallikas/);
});
