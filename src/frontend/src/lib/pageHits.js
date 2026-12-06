/**
 * Which page view to count, if any (RV-52 of the 2026-12-05 audit).
 *
 * A view is a change of path. Filters, pages and search words live in the query string, and
 * changing them is a click on the same page, not a new view. `utm_source` is read from the
 * query string of the view itself, so only the arrival carries it.
 *
 * `storage` is localStorage or null; blocked storage throws, and the view is still counted
 * (RV-16): the `ignore_hits=1` opt-out only works where it can be kept.
 */
export function pageHitFor(lastPath, pathname, search, storage) {
  if (pathname === lastPath) return null;
  const params = new URLSearchParams(search);
  try {
    if (params.get("ignore_hits") === "1") storage.setItem("rv_ignore_hits", "1");
    if (storage.getItem("rv_ignore_hits")) return null;
  } catch {
    // count the view; the opt-out cannot be kept without storage
  }
  return { path: pathname, source: params.get("utm_source") || "" };
}
