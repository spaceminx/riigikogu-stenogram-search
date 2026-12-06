// Old single-page links (/?view=speeches&q=…) and where they open now. Returns the new address,
// or null when the address is not an old link. Kept apart from App.jsx so it can be tested
// without a browser (RV-94 of the 2026-12-05 audit).
export function legacyRedirect(pathname, search) {
  if (pathname !== "/") return null;
  const searchParams = new URLSearchParams(search);
  const view = searchParams.get("view");
  if (!view) return null;

  const nextParams = new URLSearchParams(searchParams);
  nextParams.delete("view");
  const q = searchParams.get("q");
  const startDate = searchParams.get("start_date");
  const endDate = searchParams.get("end_date");
  const withQuery = (path) => {
    const qs = nextParams.toString();
    return `${path}${qs ? `?${qs}` : ""}`;
  };

  if (view === "speeches") {
    if (startDate && startDate === endDate && !q) return `/istung/${startDate}`;
    // Old links searched every membership; the search now opens on the current one
    if (!nextParams.has("membership")) nextParams.set("membership", "all");
    return withQuery("/otsing");
  }
  if (view === "attendance") return withQuery("/kohalolek");
  if (view === "dashboard") return withQuery("/");
  return null;
}
