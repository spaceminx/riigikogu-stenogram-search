import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { legacyRedirect } from "../src/lib/legacyRedirect.js";

// Old /?view= links (RV-94 of the 2026-12-05 audit)
describe("legacyRedirect", () => {
  it("leaves addresses without view= alone", () => {
    assert.equal(legacyRedirect("/", ""), null);
    assert.equal(legacyRedirect("/", "?q=eelarve"), null);
    assert.equal(legacyRedirect("/otsing", "?view=speeches&q=eelarve"), null);
  });

  it("opens an old search on every membership", () => {
    assert.equal(
      legacyRedirect("/", "?view=speeches&q=eelarve"),
      "/otsing?q=eelarve&membership=all"
    );
    assert.equal(legacyRedirect("/", "?view=speeches"), "/otsing?membership=all");
  });

  it("keeps a membership the old link named", () => {
    assert.equal(
      legacyRedirect("/", "?view=speeches&q=mets&membership=14"),
      "/otsing?q=mets&membership=14"
    );
  });

  it("opens a one-day link without a query on that sitting", () => {
    assert.equal(
      legacyRedirect("/", "?view=speeches&start_date=2024-05-08&end_date=2024-05-08"),
      "/istung/2024-05-08"
    );
  });

  it("searches a one-day link that has a query", () => {
    assert.equal(
      legacyRedirect("/", "?view=speeches&q=mets&start_date=2024-05-08&end_date=2024-05-08"),
      "/otsing?q=mets&start_date=2024-05-08&end_date=2024-05-08&membership=all"
    );
  });

  it("searches a date range", () => {
    assert.equal(
      legacyRedirect("/", "?view=speeches&start_date=2024-05-01&end_date=2024-05-08"),
      "/otsing?start_date=2024-05-01&end_date=2024-05-08&membership=all"
    );
  });

  it("moves attendance and dashboard links with their other parameters", () => {
    assert.equal(legacyRedirect("/", "?view=attendance&membership=15"), "/kohalolek?membership=15");
    assert.equal(legacyRedirect("/", "?view=attendance"), "/kohalolek");
    assert.equal(legacyRedirect("/", "?view=dashboard&membership=15"), "/?membership=15");
    assert.equal(legacyRedirect("/", "?view=dashboard"), "/");
  });

  it("ignores an unknown view", () => {
    assert.equal(legacyRedirect("/", "?view=other"), null);
  });
});
