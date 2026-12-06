/**
 * Faction names as the site shows them, and the one order it lists them in (RV-93 of the
 * 2026-12-05 audit): alphabetical by the shown name in Estonian order, those in no faction last,
 * as the brand book asks. Seat counts are shown as numbers beside the names, not as an order.
 */

export const NO_FACTION = "Fraktsiooni mittekuuluvad Riigikogu liikmed";

export function formatFactionName(name) {
  if (!name) return "";
  const nameMap = {
    "Eesti Reformierakonna fraktsioon": "Reformierakond",
    "Eesti Keskerakonna fraktsioon": "Keskerakond",
    "Eesti Konservatiivse Rahvaerakonna fraktsioon": "EKRE",
    "Eesti 200 fraktsioon": "Eesti 200",
    "Isamaa fraktsioon": "Isamaa",
    // Went on as the Isamaa faction from 2018-07-31, so both are shown as one faction
    "Isamaa ja Res Publica Liidu fraktsioon": "Isamaa",
    "Eesti Vabaerakonna fraktsioon": "Vabaerakond",
    "Sotsiaaldemokraatliku Erakonna fraktsioon": "Sotsiaaldemokraadid",
    "Fraktsiooni mittekuuluvad Riigikogu liikmed": "Fraktsiooni mittekuuluvad",
  };
  if (nameMap[name]) return nameMap[name];

  const clean = name.replace(/ fraktsioon$/i, "").replace(/ fraktsiooni$/i, "");
  const fallbackMap = {
    "Eesti Reformierakonna": "Reformierakond",
    "Eesti Reformierakond": "Reformierakond",
    "Eesti Keskerakonna": "Keskerakond",
    "Eesti Keskerakond": "Keskerakond",
    "Eesti Konservatiivse Rahvaerakonna": "EKRE",
    "Eesti Konservatiivne Rahvaerakond": "EKRE",
    "Sotsiaaldemokraatliku Erakonna": "Sotsiaaldemokraadid",
    "Sotsiaaldemokraatlik Erakond": "Sotsiaaldemokraadid",
  };
  return fallbackMap[clean] || clean;
}

export function isNoFaction(name) {
  return name === NO_FACTION || formatFactionName(name) === "Fraktsiooni mittekuuluvad";
}

/**
 * Compare two faction names (full, as the API gives them) for a list: by `shown(name)`,
 * the short name by default, in Estonian order; no faction last.
 */
export function compareFactionNames(a, b, shown = formatFactionName) {
  const noA = isNoFaction(a);
  const noB = isNoFaction(b);
  if (noA !== noB) return noA ? 1 : -1;
  return String(shown(a) ?? "").localeCompare(String(shown(b) ?? ""), "et");
}

/** A copy of `items` in that order; `nameOf` gives an item's full faction name. */
export function sortFactions(items, nameOf = (x) => x, shown = formatFactionName) {
  return [...(items ?? [])].sort((x, y) => compareFactionNames(nameOf(x), nameOf(y), shown));
}
