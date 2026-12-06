import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { compareFactionNames, sortFactions, formatFactionName } from "../src/lib/factionNames.js";
import { sortAttendanceItems } from "../src/lib/attendanceFormatters.js";

// RV-93 of the 2026-12-05 audit: one order on every page, by shown name, no faction last
const FULL = [
  "Sotsiaaldemokraatliku Erakonna fraktsioon",
  "Fraktsiooni mittekuuluvad Riigikogu liikmed",
  "Eesti Reformierakonna fraktsioon",
  "Isamaa fraktsioon",
  "Eesti Konservatiivse Rahvaerakonna fraktsioon",
  "Eesti 200 fraktsioon",
  "Eesti Keskerakonna fraktsioon",
];

describe("faction order", () => {
  it("lists factions by their shown name, those in none last", () => {
    assert.deepEqual(sortFactions(FULL).map(formatFactionName), [
      "Eesti 200",
      "EKRE",
      "Isamaa",
      "Keskerakond",
      "Reformierakond",
      "Sotsiaaldemokraadid",
      "Fraktsiooni mittekuuluvad",
    ]);
  });

  it("orders full names when those are shown", () => {
    const shown = sortFactions(
      FULL,
      (x) => x,
      (x) => x
    );
    assert.equal(shown[0], "Eesti 200 fraktsioon");
    assert.equal(shown.at(-1), "Fraktsiooni mittekuuluvad Riigikogu liikmed");
    assert.ok(compareFactionNames("Isamaa fraktsioon", "Eesti 200 fraktsioon") > 0);
  });

  it("keeps those in no faction last in the attendance table either way", () => {
    const items = FULL.map((faction) => ({ faction }));
    for (const direction of ["ascending", "descending"]) {
      const sorted = sortAttendanceItems(items, { key: "faction", direction });
      assert.equal(sorted.at(-1).faction, "Fraktsiooni mittekuuluvad Riigikogu liikmed");
    }
    const up = sortAttendanceItems(items, { key: "faction", direction: "ascending" });
    assert.deepEqual(
      up.slice(0, 2).map((i) => formatFactionName(i.faction)),
      ["Eesti 200", "EKRE"]
    );
  });
});
