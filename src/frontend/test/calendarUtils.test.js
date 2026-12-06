import { describe, it } from "node:test";
import assert from "node:assert/strict";
import {
  archiveStartYear,
  currentMembershipId,
  dateKeyAfterKey,
  getQuickPresets,
  getPresetRange,
  isValidDateKey,
  QUICK_PRESETS,
  rangeWithinMembership,
  visibleMemberships,
} from "../src/lib/calendarUtils.js";

describe("calendar quick presets", () => {
  it("builds presets for current and ended memberships", () => {
    const memberships = [
      { id: "15", number: 15, start_date: "2023-04-10", end_date: "2027-02-25" },
      { id: "14", number: 14, start_date: "2019-04-04", end_date: "2023-04-09" },
      { id: "13", number: 13, start_date: "2015-03-30", end_date: "2019-04-03" },
    ];
    const today = "2024-06-01";
    const presets = getQuickPresets(memberships, today);

    assert.strictEqual(presets.length, 5);

    // Current membership
    assert.strictEqual(presets[0].id, "15");
    assert.strictEqual(presets[0].label, "XV Riigikogu (2023–praegu)");
    assert.strictEqual(presets[0].startDate, "2023-04-10");
    assert.strictEqual(presets[0].endDate, "2024-06-01");

    // Ended membership
    assert.strictEqual(presets[1].id, "14");
    assert.strictEqual(presets[1].label, "XIV Riigikogu (2019–2023)");
    assert.strictEqual(presets[1].startDate, "2019-04-04");
    assert.strictEqual(presets[1].endDate, "2023-04-09");

    // Every covered membership gets a preset, the archive start included
    assert.strictEqual(presets[2].id, "13");
    assert.strictEqual(presets[2].label, "XIII Riigikogu (2015–2019)");
    assert.strictEqual(presets[2].startDate, "2015-03-30");
    assert.strictEqual(presets[2].endDate, "2019-04-03");

    // Standard presets
    assert.strictEqual(presets[3].id, "year");
    assert.strictEqual(presets[3].label, "Viimane aasta");
    assert.strictEqual(presets[4].id, "archive");
    assert.strictEqual(presets[4].label, "Kogu arhiiv");

    // getPresetRange tests
    const range15 = getPresetRange("15", [], memberships, today);
    assert.deepStrictEqual(range15, { startDate: "2023-04-10", endDate: "2024-06-01" });

    const range14 = getPresetRange("14", [], memberships, today);
    assert.deepStrictEqual(range14, { startDate: "2019-04-04", endDate: "2023-04-09" });
  });

  it("excludes future memberships that have not started yet", () => {
    const memberships = [
      { id: "16", number: 16, start_date: "2027-03-30", end_date: "2031-03-31" },
      { id: "15", number: 15, start_date: "2023-04-10", end_date: "2027-02-25" },
      { id: "14", number: 14, start_date: "2019-04-04", end_date: "2023-04-09" },
    ];
    const today = "2026-10-18";
    const presets = getQuickPresets(memberships, today);

    assert.strictEqual(presets.length, 4);
    assert.strictEqual(presets[0].id, "15");
    assert.strictEqual(presets[0].label, "XV Riigikogu (2023–praegu)");
    assert.strictEqual(presets[1].id, "14");
    assert.strictEqual(presets[1].label, "XIV Riigikogu (2019–2023)");
    assert.ok(!presets.some((p) => p.id === "16"));
  });

  it("falls back to hard-coded presets when memberships are not loaded", () => {
    const fallbackNull = getQuickPresets(null);
    assert.deepStrictEqual(fallbackNull, QUICK_PRESETS);

    const fallbackEmpty = getQuickPresets([]);
    assert.deepStrictEqual(fallbackEmpty, QUICK_PRESETS);

    const fallbackUndefined = getQuickPresets(undefined);
    assert.deepStrictEqual(fallbackUndefined, QUICK_PRESETS);

    // Fallback getPresetRange
    const rangeXv = getPresetRange("xv", [], null, "2026-10-18");
    assert.deepStrictEqual(rangeXv, { startDate: "2023-04-10", endDate: "2026-10-18" });

    const rangeXiv = getPresetRange("xiv", [], null, "2026-10-18");
    assert.deepStrictEqual(rangeXiv, { startDate: "2019-04-04", endDate: "2023-04-09" });

    const rangeXiii = getPresetRange("xiii", [], null, "2026-10-18");
    assert.deepStrictEqual(rangeXiii, { startDate: "2015-03-30", endDate: "2019-04-03" });

    const rangeArchive = getPresetRange("archive", [], null, "2026-10-18");
    assert.deepStrictEqual(rangeArchive, { startDate: "2015-03-30", endDate: "2026-10-18" });
  });

  it("leaves out memberships before the archive start", () => {
    const memberships = [
      { id: "13", number: 13, start_date: "2015-03-30", end_date: "2019-04-03" },
      { id: "12", number: 12, start_date: "2011-04-04", end_date: "2015-03-29" },
    ];
    const ids = getQuickPresets(memberships, "2026-10-18").map((p) => p.id);
    assert.deepStrictEqual(ids, ["13", "year", "archive"]);
  });
});

describe("visible memberships", () => {
  const api = [
    { id: "16", number: 16, start_date: "2027-03-30", end_date: "2099-12-31" },
    { id: "15", number: 15, start_date: "2023-04-10", end_date: "2027-03-29" },
    { id: "14", number: 14, start_date: "2019-04-04", end_date: "2023-04-09" },
    { id: "13", number: 13, start_date: "2015-03-30", end_date: "2019-04-03" },
    { id: "12", number: 12, start_date: "2011-04-04", end_date: "2015-03-29" },
  ];

  it("hides a newly elected membership until it convenes", () => {
    const ids = visibleMemberships(api, "2027-03-29").map((m) => m.id);
    assert.deepStrictEqual(ids, ["15", "14", "13"]);
    // The XV preset stays "current" right up to the day before XVI convenes
    const presets = getQuickPresets(visibleMemberships(api, "2027-03-29"), "2027-03-29");
    assert.strictEqual(presets[0].label, "XV Riigikogu (2023–praegu)");
  });

  it("shows it from the convening day", () => {
    const ids = visibleMemberships(api, "2027-03-30").map((m) => m.id);
    assert.deepStrictEqual(ids, ["16", "15", "14", "13"]);
  });

  it("handles missing data", () => {
    assert.deepStrictEqual(visibleMemberships(undefined), []);
    assert.deepStrictEqual(visibleMemberships(null), []);
  });

  it("gives the archive start year from the first covered membership", () => {
    assert.equal(archiveStartYear(visibleMemberships(api, "2026-10-18")), "2015");
    assert.equal(archiveStartYear([{ number: 15, start_date: "2023-04-10" }]), "2023");
    // Before the memberships load
    assert.equal(archiveStartYear(undefined), "2015");
  });
});

describe("date keys", () => {
  it("accepts real calendar days", () => {
    for (const value of ["2026-10-21", "2024-02-29", "2019-04-04"]) {
      assert.equal(isValidDateKey(value), true, value);
    }
  });

  it("rejects impossible days and other formats", () => {
    for (const value of [
      "2026-13-45",
      "2026-02-29",
      "2026-04-31",
      "2026-00-10",
      "2026-1-5",
      "21.10.2026",
      "abc",
      "",
      null,
      undefined,
    ]) {
      assert.equal(isValidDateKey(value), false, String(value));
    }
  });
});

describe("current membership", () => {
  const memberships = [
    { id: "14", number: 14, start_date: "2019-04-04", end_date: "2023-04-09" },
    { id: "15", number: 15, start_date: "2023-04-10", end_date: null },
    { id: "13", number: 13, start_date: "2015-03-30", end_date: "2019-04-03" },
  ];

  it("is the latest membership whatever the order", () => {
    assert.equal(currentMembershipId(memberships), "15");
  });

  it("is unknown before the memberships load", () => {
    assert.equal(currentMembershipId([]), null);
    assert.equal(currentMembershipId(undefined), null);
  });
});

describe("date range inside a membership", () => {
  const xiv = { start_date: "2019-04-04", end_date: "2023-04-09" };
  const xv = { start_date: "2023-04-10", end_date: null };

  it("accepts no dates and dates inside the term", () => {
    assert.equal(rangeWithinMembership({ startDate: "", endDate: "" }, xiv), true);
    assert.equal(
      rangeWithinMembership({ startDate: "2020-01-01", endDate: "2020-12-31" }, xiv),
      true
    );
    assert.equal(
      rangeWithinMembership({ startDate: "2024-01-01", endDate: "2026-11-24" }, xv),
      true
    );
  });

  it("rejects dates partly or wholly outside the term", () => {
    assert.equal(
      rangeWithinMembership({ startDate: "2019-01-01", endDate: "2020-01-01" }, xiv),
      false
    );
    assert.equal(
      rangeWithinMembership({ startDate: "2020-01-01", endDate: "2024-01-01" }, xiv),
      false
    );
    assert.equal(
      rangeWithinMembership({ startDate: "2019-04-04", endDate: "2023-04-09" }, xv),
      false
    );
    assert.equal(rangeWithinMembership({ startDate: "2024-01-01", endDate: "" }, xiv), false);
  });

  describe("dateKeyAfterKey", () => {
    it("moves a day with the side arrows and a week with up and down, across months", () => {
      assert.equal(dateKeyAfterKey("2026-11-30", "ArrowRight"), "2026-12-01");
      assert.equal(dateKeyAfterKey("2026-12-01", "ArrowLeft"), "2026-11-30");
      assert.equal(dateKeyAfterKey("2026-12-29", "ArrowDown"), "2027-01-05");
      assert.equal(dateKeyAfterKey("2026-11-03", "ArrowUp"), "2026-10-27");
    });

    it("goes to the week's Monday and Sunday with Home and End", () => {
      // 2026-11-25 is a Wednesday
      assert.equal(dateKeyAfterKey("2026-11-25", "Home"), "2026-11-23");
      assert.equal(dateKeyAfterKey("2026-11-25", "End"), "2026-11-29");
    });

    it("moves a month with Page Up and Down, keeping the day where the month has it", () => {
      assert.equal(dateKeyAfterKey("2026-11-25", "PageDown"), "2026-12-25");
      assert.equal(dateKeyAfterKey("2026-03-31", "PageUp"), "2026-02-28");
    });

    it("ignores other keys", () => {
      assert.equal(dateKeyAfterKey("2026-11-25", "Enter"), null);
      assert.equal(dateKeyAfterKey("2026-11-25", "a"), null);
    });
  });
});

describe("today in Tallinn (RV-57)", () => {
  it("is the Tallinn date whatever the reader's zone", async () => {
    const { tallinnToday, visibleMemberships } = await import("../src/lib/calendarUtils.js");
    // 00:30 in Tallinn on the first day of a new membership is still the day before in UTC
    const justAfterMidnight = new Date("2027-04-05T21:30:00Z");
    assert.equal(tallinnToday(justAfterMidnight), "2027-04-06");
    const api = [
      { id: 16, number: 16, start_date: "2027-04-06" },
      { id: 15, number: 15, start_date: "2023-04-10" },
    ];
    assert.deepEqual(
      visibleMemberships(api, justAfterMidnight).map((m) => m.id),
      [16, 15]
    );
  });

  it("shows the update time in Tallinn time", async () => {
    const { createServer } = await import("vite");
    const server = await createServer({ server: { middlewareMode: true }, appType: "custom" });
    try {
      const { formatSyncTime } = await server.ssrLoadModule("src/lib/formatters.jsx");
      assert.equal(formatSyncTime("2026-12-05T04:10:00+00:00"), "05.12.2026 06:10");
      assert.equal(formatSyncTime("2026-07-05T21:10:00Z"), "06.07.2026 00:10");
      assert.equal(formatSyncTime("nope"), "");
    } finally {
      await server.close();
    }
  });
});
