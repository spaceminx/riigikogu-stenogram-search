import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "vite";

// formatters.jsx has JSX, so it loads through Vite as SearchView does in searchView.test.js
// (RV-94 of the 2026-12-05 audit: no unit test imported it)
let server;
let f;

before(async () => {
  server = await createServer({ server: { middlewareMode: true }, appType: "custom" });
  f = await server.ssrLoadModule("src/lib/formatters.jsx");
});

after(async () => {
  await server?.close();
});

// The highlighted text as a string, marks in brackets
const shown = (parts) =>
  typeof parts === "string"
    ? parts
    : parts.map((p) => (typeof p === "string" ? p : `[${p.props.children}]`)).join("");

describe("highlightKeywords", () => {
  it("returns empty text and text without keywords as it is", () => {
    assert.equal(f.highlightKeywords("", [["eelarve"]]), "");
    assert.equal(f.highlightKeywords("Tere", []), "Tere");
    assert.equal(f.highlightKeywords("Tere", [["a"]], "b"), "Tere");
  });

  it("marks whole words only, in any case, keeping the text's own case", () => {
    const parts = f.highlightKeywords("Eelarve ja eelarvestrateegia, EELARVE.", [["eelarve"]]);
    assert.equal(shown(parts), "[Eelarve] ja eelarvestrateegia, [EELARVE].");
    const marks = parts.filter((p) => typeof p !== "string");
    assert.ok(marks.every((m) => m.type === "mark" && m.props.className === "keyword-highlight"));
  });

  it("counts Estonian letters as part of a word", () => {
    assert.equal(shown(f.highlightKeywords("Isamaa maa", [["maa"]])), "Isamaa [maa]");
    assert.equal(shown(f.highlightKeywords("töö öö", [["öö"]])), "töö [öö]");
  });

  it("prefers the longer term, so a phrase is one mark", () => {
    assert.equal(
      shown(f.highlightKeywords("riigi eelarve ja riigi raha", [["riigi"], ["riigi eelarve"]])),
      "[riigi eelarve] ja [riigi] raha"
    );
  });

  it("marks the matched word forms and the extra term", () => {
    assert.equal(
      shown(f.highlightKeywords("eelarvet ei ole, mets on", [["eelarve"]], "mets", ["eelarvet"])),
      "[eelarvet] ei ole, [mets] on"
    );
  });

  it("treats regex characters in a term as text", () => {
    assert.equal(shown(f.highlightKeywords("c++ keel ja cpp", [["c++"]])), "[c++] keel ja cpp");
  });
});

describe("getSnippet", () => {
  const filler = (n) => "sõna ".repeat(n);

  it("returns empty and short text as it is", () => {
    assert.equal(f.getSnippet("", ["mets"]), "");
    assert.equal(f.getSnippet("lühike mets", ["mets"]), "lühike mets");
  });

  it("starts at the beginning when the term is early or missing", () => {
    const text = `mets ${filler(200)}`;
    const snippet = f.getSnippet(text, ["mets"]);
    assert.ok(snippet.startsWith("mets "));
    assert.ok(snippet.endsWith("..."));
    assert.ok(f.getSnippet(filler(200), ["puudub"]).startsWith("sõna "));
  });

  it("opens near the first match further in", () => {
    const text = `${filler(100)}metsaseadus ${filler(100)}`;
    const snippet = f.getSnippet(text, [], [["metsaseadus"]]);
    assert.ok(snippet.startsWith("..."));
    assert.ok(snippet.endsWith("..."));
    assert.ok(snippet.includes("metsaseadus"));
    assert.ok(snippet.length <= 380 + 6);
  });
});

describe("small formatters", () => {
  it("formatDuration", () => {
    assert.equal(f.formatDuration(65), "1:05");
    assert.equal(f.formatDuration(600), "10:00");
    assert.equal(f.formatDuration(0), null);
    assert.equal(f.formatDuration("65"), null);
  });

  it("normalizeSourceUrl adds the language to old stenogram links only", () => {
    assert.equal(
      f.normalizeSourceUrl("https://stenogrammid.riigikogu.ee/202405081000#PKP-1"),
      "https://stenogrammid.riigikogu.ee/et/202405081000#PKP-1"
    );
    const current = "https://stenogrammid.riigikogu.ee/et/202405081000";
    assert.equal(f.normalizeSourceUrl(current), current);
    assert.equal(f.normalizeSourceUrl(null), null);
  });

  it("formatDateTime", () => {
    assert.equal(f.formatDateTime("2024-05-08", "1000"), "8. mai 2024 kell 10:00");
    assert.equal(f.formatDateTime("2024-05-08", "10:05:00"), "8. mai 2024 kell 10:05");
    assert.equal(f.formatDateTime("2024-05-08", ""), "8. mai 2024");
    assert.equal(f.formatDateTime("", ""), "");
  });

  it("formatWeekTooltip across a month and a year", () => {
    assert.equal(f.formatWeekTooltip("2024-05-06"), "nädal 6.–12. mai 2024");
    assert.equal(f.formatWeekTooltip("2024-04-29"), "nädal 29. aprill – 5. mai 2024");
    assert.equal(f.formatWeekTooltip("2024-12-30"), "nädal 30. detsember 2024 – 5. jaanuar 2025");
  });

  it("formatSyncTime shows Tallinn time in winter and summer", () => {
    assert.equal(f.formatSyncTime("2024-01-15T10:00:00Z"), "15.01.2024 12:00");
    assert.equal(f.formatSyncTime("2024-07-01T21:30:00Z"), "02.07.2024 00:30");
    assert.equal(f.formatSyncTime("not a date"), "");
  });

  it("formatFactionNameBreakable breaks long names at the compound", () => {
    assert.equal(
      f.formatFactionNameBreakable("Eesti Reformierakonna fraktsioon"),
      "Reformi­erakond"
    );
    assert.equal(f.formatFactionNameBreakable("Isamaa fraktsioon"), "Isamaa");
  });
});
