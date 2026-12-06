import React, { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import useSWR from "swr";
import { fetchAttendance, fetchFactionAttendance, fetchFactionsList } from "../lib/api";
import { NO_FACTION } from "../lib/factionsUtils";
import { formatFactionName, sortAttendanceItems } from "../lib/formatters";
import AttendanceMembersTable from "../components/AttendanceMembersTable";
import AttendanceFactionsTable from "../components/AttendanceFactionsTable";
import { usePageMeta } from "../lib/usePageMeta";
import { archiveStartYear } from "../lib/calendarUtils";

export function AttendanceView({
  memberships = [],
  membershipsLoading = false,
  onOpenMethodology,
}) {
  usePageMeta(
    "Kohalolek — Riigivaade",
    "Riigikogu saadikute ja fraktsioonide kohalolekukontrollide ja hääletusel osalemise statistika."
  );

  const [searchParams, setSearchParams] = useSearchParams();

  const attendanceTab = searchParams.get("att_tab") || "members";
  const todayStr = useMemo(() => new Date().toISOString().slice(0, 10), []);
  const defaultMembership = useMemo(() => {
    if (!memberships || memberships.length === 0) return null;
    const started = memberships.find((m) => m.start_date && m.start_date <= todayStr);
    return started ? String(started.id) : String(memberships[0].id);
  }, [memberships, todayStr]);
  const attParam = searchParams.get("att_membership");
  const attendanceMembership = attParam || defaultMembership || "";
  const selectedFaction = searchParams.get("att_faction") || "";
  const selectedRole = searchParams.get("role") || "";
  const isCurrentMembership = Boolean(
    defaultMembership && attendanceMembership === defaultMembership
  );
  // On by default for the current membership; att_active=0 in the URL turns it off
  const activeParam = searchParams.get("att_active");
  const activeOnly = isCurrentMembership && activeParam !== "0" && activeParam !== "false";
  const noInfotund = searchParams.get("no_infotund") === "1";

  const updateParam = (key, value) => {
    const next = new URLSearchParams(searchParams);
    if (value === null || value === undefined || value === "" || value === false) {
      next.delete(key);
    } else if (value === true) {
      next.set(key, "1");
    } else {
      next.set(key, String(value));
    }
    setSearchParams(next, { replace: true });
  };

  const setAttendanceTab = (tab) => updateParam("att_tab", tab === "members" ? null : tab);
  const setSelectedFaction = (f) => {
    const next = new URLSearchParams(searchParams);
    if (!f) {
      next.delete("att_faction");
    } else {
      next.set("att_faction", f);
      if (f === NO_FACTION) {
        next.delete("role");
      }
    }
    setSearchParams(next, { replace: true });
  };
  const setSelectedRole = (r) => updateParam("role", r || null);
  const setActiveOnly = (a) => updateParam("att_active", a ? null : "0");
  const setNoInfotund = (val) => updateParam("no_infotund", val || null);

  const handlePeriodChange = (newPeriod) => {
    const next = new URLSearchParams(searchParams);
    if (defaultMembership && String(newPeriod) === defaultMembership) {
      next.delete("att_membership");
    } else {
      next.set("att_membership", String(newPeriod));
      next.delete("att_active");
    }
    next.delete("att_faction");
    setSearchParams(next, { replace: true });
  };

  const reqMembership =
    attParam || (membershipsLoading ? undefined : defaultMembership || undefined);

  const {
    data: attendanceStats = [],
    error: statsError,
    isLoading: statsLoading,
  } = useSWR(
    reqMembership
      ? [
          "attendance-stats",
          reqMembership,
          selectedFaction || "",
          activeOnly ? "1" : "0",
          noInfotund ? "1" : "0",
          selectedRole || "",
        ]
      : null,
    () =>
      fetchAttendance({
        membership: reqMembership,
        faction: selectedFaction || null,
        activeOnly,
        excludeInfotund: noInfotund,
        role: selectedRole || null,
      }),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );

  const {
    data: factionStats = [],
    error: factionsError,
    isLoading: factionsLoading,
  } = useSWR(
    reqMembership
      ? [
          "attendance-factions",
          reqMembership,
          activeOnly ? "1" : "0",
          noInfotund ? "1" : "0",
          selectedRole || "",
        ]
      : null,
    () =>
      fetchFactionAttendance({
        membership: reqMembership,
        activeOnly,
        excludeInfotund: noInfotund,
        role: selectedRole || null,
      }),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );

  const {
    data: attendanceFactionsList = [],
    error: factionsListError,
    isLoading: factionsListLoading,
  } = useSWR(
    reqMembership ? ["factions-list", reqMembership] : null,
    () => fetchFactionsList(reqMembership),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );

  const loading = statsLoading || factionsLoading || factionsListLoading || membershipsLoading;
  const error = statsError || factionsError || factionsListError;

  // Alphabetical by default: sorting by participation would read as a ranking
  const [sortConfig, setSortConfig] = useState({
    key: "member_name",
    direction: "ascending",
  });
  const [factionSortConfig, setFactionSortConfig] = useState({
    key: "faction",
    direction: "ascending",
  });

  const requestSort = (key) => {
    let direction = "ascending";
    if (sortConfig.key === key && sortConfig.direction === "ascending") {
      direction = "descending";
    }
    setSortConfig({ key, direction });
  };

  const requestFactionSort = (key) => {
    let direction = "ascending";
    if (factionSortConfig.key === key && factionSortConfig.direction === "ascending") {
      direction = "descending";
    }
    setFactionSortConfig({ key, direction });
  };

  const handleSelectFactionDrilldown = (factionName) => {
    const next = new URLSearchParams(searchParams);
    next.set("att_faction", factionName);
    if (factionName === NO_FACTION) {
      next.delete("role");
    }
    next.delete("att_tab");
    setSearchParams(next, { replace: true });
  };

  const sortedStats = useMemo(
    () => sortAttendanceItems(attendanceStats, sortConfig),
    [attendanceStats, sortConfig]
  );

  const sortedFactionStats = useMemo(
    () => sortAttendanceItems(factionStats, factionSortConfig),
    [factionStats, factionSortConfig]
  );

  if (membershipsLoading && (!memberships || memberships.length === 0)) {
    return (
      <div className="glass-panel" style={{ marginTop: "0.5rem" }}>
        <p className="sidebar-empty-state">Laen koosseisude andmeid…</p>
      </div>
    );
  }

  return (
    <div className="glass-panel" style={{ marginTop: "0.5rem" }}>
      <div className="chart-header" style={{ marginBottom: "0.5rem" }}>
        <h2 style={{ margin: 0 }}>
          Kohaloleku statistika{" "}
          {(() => {
            const m = memberships.find((x) => String(x.id) === String(attendanceMembership));
            if (m) {
              const startYear = m.start_date ? m.start_date.slice(0, 4) : "";
              const endYear = m.is_current ? "praegu" : m.end_date ? m.end_date.slice(0, 4) : "";
              const years = startYear && endYear ? `, ${startYear}–${endYear}` : "";
              return `(${m.name}${years})`;
            }
            return attendanceMembership === "all"
              ? `(${archiveStartYear(memberships)}–praegu)`
              : "";
          })()}
        </h2>
      </div>

      <p className="attendance-page-intro">
        Kohalolekut näidatakse kahe eraldi mõõdikuna: registreerumine kohalolekukontrollides ning
        osalemine avalikel hääletustel.{" "}
        {onOpenMethodology && (
          <button type="button" className="attendance-intro-link" onClick={onOpenMethodology}>
            Loe metoodika kohta
          </button>
        )}
      </p>

      <div className="attendance-filter-bar">
        <div className="segmented-control">
          <button
            type="button"
            aria-pressed={attendanceTab === "members"}
            className={`segmented-btn ${attendanceTab === "members" ? "active" : ""}`}
            onClick={() => setAttendanceTab("members")}
          >
            Saadikute vaade
          </button>
          <button
            type="button"
            aria-pressed={attendanceTab === "factions"}
            className={`segmented-btn ${attendanceTab === "factions" ? "active" : ""}`}
            onClick={() => setAttendanceTab("factions")}
          >
            Fraktsioonide koond
          </button>
        </div>

        <div className="attendance-controls-row">
          <div className="attendance-select-group">
            <label htmlFor="period-select" className="attendance-label">
              Periood:
            </label>
            <select
              id="period-select"
              className="attendance-select"
              value={attendanceMembership}
              onChange={(e) => handlePeriodChange(e.target.value)}
            >
              {memberships.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name || `${m.id}. Riigikogu`}
                </option>
              ))}
              <option value="all">Kõik kokku ({archiveStartYear(memberships)}–praegu)</option>
            </select>
          </div>

          {attendanceTab === "members" && (
            <div className="attendance-select-group">
              <label htmlFor="faction-select" className="attendance-label">
                Fraktsioon:
              </label>
              <select
                id="faction-select"
                className="attendance-select"
                value={selectedFaction}
                onChange={(e) => setSelectedFaction(e.target.value)}
              >
                <option value="">Kõik fraktsioonid</option>
                {attendanceFactionsList.map((fac, idx) => (
                  <option key={idx} value={fac}>
                    {formatFactionName(fac)}
                  </option>
                ))}
              </select>
            </div>
          )}

          {selectedFaction !== NO_FACTION && (
            <div className="attendance-select-group">
              <label htmlFor="role-select" className="attendance-label">
                Roll:
              </label>
              <select
                id="role-select"
                className="attendance-select"
                value={selectedRole}
                onChange={(e) => setSelectedRole(e.target.value)}
              >
                <option value="">Kõik</option>
                <option value="coalition">Koalitsioonis</option>
                <option value="opposition">Opositsioonis</option>
              </select>
            </div>
          )}

          {isCurrentMembership && (
            <label className="attendance-checkbox-label">
              <input
                type="checkbox"
                checked={activeOnly}
                onChange={(e) => setActiveOnly(e.target.checked)}
              />
              <span>
                {attendanceTab === "factions"
                  ? "Ainult praegused aktiivsed saadikud (101 liiget)"
                  : "Ainult praegu aktiivsed Riigikogu liikmed (101 liiget)"}
              </span>
            </label>
          )}

          <label className="attendance-checkbox-label">
            <input
              type="checkbox"
              checked={noInfotund}
              onChange={(e) => setNoInfotund(e.target.checked)}
            />
            <span>Jäta infotunnid välja</span>
          </label>
        </div>
      </div>

      {error && (
        <div className="error-banner" role="alert" style={{ margin: "1rem 0" }}>
          <div className="error-content">
            <span className="error-icon">!</span>
            <span>{error?.message || "Kohaloleku andmete laadimine ebaõnnestus."}</span>
          </div>
        </div>
      )}

      {!loading && (
        <div className="att-bar-legend" aria-hidden="true">
          <span className="att-bar-legend-item">
            <span className="att-bar-legend-swatch vote-bar-voted" />
            Osales hääletustel
          </span>
          <span className="att-bar-legend-item">
            <span className="att-bar-legend-swatch vote-bar-present" />
            Registreerus kontrollides
          </span>
          <span className="att-bar-legend-item">
            <span className="att-bar-legend-swatch vote-bar-none" />
            Ei hääletanud
          </span>
          <span className="att-bar-legend-item">
            <span className="att-bar-legend-swatch vote-bar-absent" />
            Puudus / ei registreerunud
          </span>
        </div>
      )}

      {loading ? (
        <div className="empty-state" style={{ padding: "3rem 1rem" }}>
          <p>Laadin kohaloleku andmeid...</p>
        </div>
      ) : attendanceTab === "members" ? (
        <AttendanceMembersTable
          sortedStats={sortedStats}
          sortConfig={sortConfig}
          requestSort={requestSort}
        />
      ) : (
        <>
          <AttendanceFactionsTable
            sortedFactionStats={sortedFactionStats}
            factionSortConfig={factionSortConfig}
            requestFactionSort={requestFactionSort}
            onSelectFaction={handleSelectFactionDrilldown}
            role={selectedRole}
          />
          <p className="att-table-note">
            <em>Saadikuid</em> –{" "}
            {activeOnly
              ? "praegused Riigikogu liikmed, kes on arvestatud oma viimase fraktsiooni alla valitud perioodil ja rollis. Kõik nende selle perioodi kontrollid ja hääletused arvestatakse selle fraktsiooni juurde, ka need, mis toimusid eelmise fraktsiooni liikmena."
              : "erinevad inimesed, kes kuulusid valitud perioodil vähemalt ühe kohalolekukontrolli ajal sellesse fraktsiooni, sh asendusliikmed. Fraktsiooni vahetanud saadik on arvestatud igas fraktsioonis, kuhu ta kuulus. Fraktsiooni vastuvõtmist ootav uus liige on arvestatud fraktsiooni juurde, kuhu ta astus. See ei ole fraktsiooni kohtade arv."}
          </p>
        </>
      )}
    </div>
  );
}

export default AttendanceView;
