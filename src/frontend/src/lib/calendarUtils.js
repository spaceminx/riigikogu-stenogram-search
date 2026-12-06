import { toRoman } from "./toRoman.js";

export const WEEKDAYS = ["E", "T", "K", "N", "R", "L", "P"];
export const MONTHS = [
  "jaanuar",
  "veebruar",
  "märts",
  "aprill",
  "mai",
  "juuni",
  "juuli",
  "august",
  "september",
  "oktoober",
  "november",
  "detsember",
];
export const currentYear = new Date().getFullYear();
// First day of the XIII Riigikogu, where the archive starts (config.START_DATE in the backend)
export const ARCHIVE_START_DATE = "2015-03-30";
export const FIRST_MEMBERSHIP = 13;
const FIRST_YEAR = Number(ARCHIVE_START_DATE.slice(0, 4));
export const YEARS = Array.from(
  { length: Math.max(8, currentYear - FIRST_YEAR + 2) },
  (_, index) => FIRST_YEAR + index
);
export const CALENDAR_MIN_MONTH = new Date(FIRST_YEAR, 0, 1);
export const CALENDAR_MAX_MONTH = new Date(currentYear + 1, 11, 1);
export const QUICK_PRESETS = [
  { id: "xv", label: "XV Riigikogu (2023–praegu)" },
  { id: "xiv", label: "XIV Riigikogu (2019–2023)" },
  { id: "xiii", label: "XIII Riigikogu (2015–2019)" },
  { id: "year", label: "Viimane aasta" },
  { id: "archive", label: "Kogu arhiiv" },
];

export function clampMonth(date) {
  if (date < CALENDAR_MIN_MONTH) return CALENDAR_MIN_MONTH;
  if (date > CALENDAR_MAX_MONTH) return CALENDAR_MAX_MONTH;
  return date;
}

export function toDateKey(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

// A real calendar day as YYYY-MM-DD (rejects 2026-02-30 and 2026-13-45)
export function isValidDateKey(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [year, month, day] = value.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return (
    date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day
  );
}

export function fromDateKey(value) {
  if (!value) return null;
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}

export function shiftMonth(date, amount) {
  return new Date(date.getFullYear(), date.getMonth() + amount, 1);
}

/**
 * The day a key moves the calendar focus to (YYYY-MM-DD), or null for any other key: arrows move
 * a day or a week, Home and End to the week's Monday and Sunday, Page Up and Page Down a month
 * (to the same day, or the month's last day when it is shorter).
 */
export function dateKeyAfterKey(dateKey, key) {
  const date = fromDateKey(dateKey);
  if (!date) return null;
  const steps = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
  if (key in steps) {
    date.setDate(date.getDate() + steps[key]);
  } else if (key === "Home" || key === "End") {
    const weekday = (date.getDay() + 6) % 7;
    date.setDate(date.getDate() + (key === "Home" ? -weekday : 6 - weekday));
  } else if (key === "PageUp" || key === "PageDown") {
    const target = shiftMonth(date, key === "PageUp" ? -1 : 1);
    const lastDay = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
    target.setDate(Math.min(date.getDate(), lastDay));
    return toDateKey(target);
  } else {
    return null;
  }
  return toDateKey(date);
}

export function formatDate(value) {
  if (!value) return "";
  const [year, month, day] = value.split("-");
  return `${day}.${month}.${year}`;
}

export function getMonthDays(month) {
  const first = new Date(month.getFullYear(), month.getMonth(), 1);
  const mondayOffset = (first.getDay() + 6) % 7;
  const gridStart = new Date(first);
  gridStart.setDate(first.getDate() - mondayOffset);
  return Array.from({ length: 42 }, (_, index) => {
    const date = new Date(gridStart);
    date.setDate(gridStart.getDate() + index);
    return date;
  });
}

export function monthTitle(date) {
  return `${MONTHS[date.getMonth()]} ${date.getFullYear()}`;
}

// Riigikogu's days are Tallinn days: "today" is the date in Tallinn wherever the reader is, so
// every view opens on the same membership on the first day of a new one (RV-57 of the
// 2026-12-05 audit)
export function tallinnToday(now = new Date()) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Tallinn",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
}

// Memberships the site covers (XIII onwards) that have already convened. A newly elected
// membership is listed upstream before it convenes and must not show up in filters yet.
export function visibleMemberships(memberships, today = new Date()) {
  if (!Array.isArray(memberships)) return [];
  const todayKey = typeof today === "string" ? today : tallinnToday(today);
  return memberships.filter(
    (m) => m.number >= FIRST_MEMBERSHIP && m.start_date && m.start_date <= todayKey
  );
}

// The membership sitting now (the latest one that has convened), as the id the filters use.
// The search and drafts lists open on it; null while the memberships are not known.
export function currentMembershipId(memberships) {
  const started = (memberships || []).filter((m) => m.start_date || m.startDate);
  if (started.length === 0) return null;
  const latest = started.reduce((a, b) =>
    Number(b.number || b.id) > Number(a.number || a.id) ? b : a
  );
  return String(latest.id || latest.number);
}

// Whether a date range lies inside a membership's term; an open end counts as inside
export function rangeWithinMembership(range, membership) {
  if (!membership) return true;
  const start = membership.start_date || membership.startDate;
  const end = membership.end_date || membership.endDate;
  const { startDate, endDate } = range || {};
  if (startDate && start && startDate < start) return false;
  if (endDate && end && endDate > end) return false;
  if (startDate && end && startDate > end) return false;
  if (endDate && start && endDate < start) return false;
  return true;
}

// Year the archive starts, from the first covered membership ("alates 2015")
export function archiveStartYear(memberships) {
  const starts = (memberships || [])
    .map((m) => m.start_date || m.startDate)
    .filter(Boolean)
    .sort();
  return (starts[0] || ARCHIVE_START_DATE).slice(0, 4);
}

export function getQuickPresets(memberships, today = new Date()) {
  const todayKey = typeof today === "string" ? today : toDateKey(today);
  if (!memberships || memberships.length === 0) {
    return QUICK_PRESETS;
  }
  const started = memberships.filter((m) => {
    const start = m.start_date || m.startDate;
    return Number(m.number || m.id) >= FIRST_MEMBERSHIP && Boolean(start && start <= todayKey);
  });
  if (started.length === 0) {
    return QUICK_PRESETS;
  }
  const sorted = [...started].sort((a, b) => Number(b.number || b.id) - Number(a.number || a.id));
  const presets = sorted.map((m, index) => {
    const start = m.start_date || m.startDate;
    const end = m.end_date || m.endDate;
    const startYear = start ? start.slice(0, 4) : "";
    const endYear = end ? end.slice(0, 4) : "";
    const num = m.number || m.id;
    const roman = toRoman(num);
    const isCurrent = index === 0 && (!end || end >= todayKey);
    const label = isCurrent
      ? `${roman} Riigikogu (${startYear}–praegu)`
      : `${roman} Riigikogu (${startYear}–${endYear})`;
    const startDate = start;
    const endDate = end && end < todayKey ? end : todayKey;
    return {
      id: String(m.id || num),
      label,
      startDate,
      endDate,
    };
  });

  return [
    ...presets,
    { id: "year", label: "Viimane aasta" },
    { id: "archive", label: "Kogu arhiiv" },
  ];
}

export function getPresetRange(presetId, dates, memberships = null, today = new Date()) {
  const todayKey = typeof today === "string" ? today : toDateKey(today);

  if (memberships && memberships.length > 0) {
    const presets = getQuickPresets(memberships, today);
    const match = presets.find((p) => p.id === presetId);
    if (match && match.startDate && match.endDate) {
      return { startDate: match.startDate, endDate: match.endDate };
    }
  }

  if (presetId === "xv") return { startDate: "2023-04-10", endDate: todayKey };
  if (presetId === "xiv") return { startDate: "2019-04-04", endDate: "2023-04-09" };
  if (presetId === "xiii") return { startDate: ARCHIVE_START_DATE, endDate: "2019-04-03" };
  if (presetId === "year") {
    const yearDate = typeof today === "string" ? fromDateKey(today) : new Date(today);
    const yearAgo = new Date(yearDate);
    yearAgo.setFullYear(yearAgo.getFullYear() - 1);
    return { startDate: toDateKey(yearAgo), endDate: todayKey };
  }
  const orderedDates = [...(dates || [])].sort();
  return {
    startDate: orderedDates[0] || ARCHIVE_START_DATE,
    endDate: orderedDates.at(-1) || todayKey,
  };
}
