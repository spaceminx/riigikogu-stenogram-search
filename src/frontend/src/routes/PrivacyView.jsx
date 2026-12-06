import React from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, ShieldCheck } from "lucide-react";
import { CONTROLLER_NAME, CONTACT_EMAIL } from "../lib/siteInfo";
import { usePageMeta } from "../lib/usePageMeta";

export function PrivacyView({ onOpenMethodology }) {
  usePageMeta(
    "Andmed ja privaatsus — Riigivaade",
    "Teave Riigivaate andmeallikate, privaatsuspõhimõtete ja avaandmete litsentside kohta."
  );

  return (
    <div style={{ maxWidth: "800px", margin: "1rem auto 2rem" }}>
      <div className="glass-panel" style={{ padding: "2rem" }}>
        <div style={{ marginBottom: "1.5rem" }}>
          <Link
            to="/"
            className="back-nav-btn"
            style={{
              textDecoration: "none",
              display: "inline-flex",
              alignItems: "center",
              gap: "0.5rem",
            }}
          >
            <ArrowLeft size={16} /> Tagasi avalehele
          </Link>
        </div>

        <div
          style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1.5rem" }}
        >
          <ShieldCheck size={28} color="var(--color-accent)" />
          <h1 style={{ margin: 0, fontSize: "1.75rem" }}>Andmed ja privaatsus</h1>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "1.75rem", lineHeight: 1.6 }}>
          <section>
            <h2 style={{ fontSize: "1.15rem", marginBottom: "0.5rem" }}>Kes haldab</h2>
            <p style={{ margin: 0, color: "var(--color-text-muted)" }}>
              Riigivaate veebilehte haldab {CONTROLLER_NAME}. Küsimused, parandusettepanekud ja
              vastuväited:{" "}
              <a
                href={`mailto:${CONTACT_EMAIL}`}
                style={{ color: "var(--color-accent)", textDecoration: "underline" }}
              >
                {CONTACT_EMAIL}
              </a>
              .
            </p>
          </section>

          <section>
            <h2 style={{ fontSize: "1.15rem", marginBottom: "0.5rem" }}>Külastajate andmed</h2>
            <p style={{ margin: 0, color: "var(--color-text-muted)" }}>
              Riigivaade ei kogu külastajate isikuandmeid ega kasuta küpsiseid. Lehevaatamisi
              loendatakse ainult anonüümsete koondarvudena: tund, leht ja lingi utm_source-märgis,
              kui lingis see on. IP-aadressi, eelmist lehte ega seadmeandmeid ei salvestata.
              Brauserisse salvestatakse ainult valitud teema (hele või tume) ja, kui avad lingi,
              mille aadressis on ignore_hits=1, märge, et selle brauseri vaatamisi ei loendata
              (saidi haldaja enda vaatamiste jaoks). Veebilehte ja API-t vahendavad Vercel ja
              Cloudflare, kes töötlevad turvalisuse ja töökindluse tagamiseks tehnilisi logisid (sh
              IP-aadressi). Saadikute fotod laaditakse Riigikogu serverist. Kõne video vaatamiseks
              laaditakse alles sinu klõpsu peale Riigikogu YouTube'i kanali video
              (youtube-nocookie.com); seejärel saab Google sinu IP-aadressi ja võib salvestada
              andmeid sinu brauserisse.
            </p>
          </section>

          <section>
            <h2 style={{ fontSize: "1.15rem", marginBottom: "0.5rem" }}>
              Riigikogu liikmete andmed
            </h2>
            <p style={{ margin: 0, color: "var(--color-text-muted)" }}>
              Riigivaade avaldab Riigikogu liikmete kohta avalikest allikatest pärit andmeid (nimi,
              sünniaasta, foto, fraktsioon, valimisringkond, kõned, hääletused ja kohalolek).
              Andmeid töödeldakse parlamendi töö läbipaistvuse ja avalikkuse teavitamise eesmärgil.
              Kui leiate vea või soovite esitada vastuväite, kirjutage{" "}
              <a
                href={`mailto:${CONTACT_EMAIL}`}
                style={{ color: "var(--color-accent)", textDecoration: "underline" }}
              >
                {CONTACT_EMAIL}
              </a>
              . Vigased andmed parandatakse.
            </p>
          </section>

          {/* GDPR art 14: the members' data is not collected from them (RV-66 of the 2026-12-05
              audit). A draft for the owner to check; not reviewed by a lawyer */}
          <section>
            <h2 style={{ fontSize: "1.15rem", marginBottom: "0.5rem" }}>
              Õiguslik alus, säilitamine ja sinu õigused
            </h2>
            <ul style={{ margin: 0, paddingLeft: "1.25rem", color: "var(--color-text-muted)" }}>
              <li>
                Õiguslik alus: Riigikogu liikmete andmeid töödeldakse isikuandmete kaitse üldmääruse
                artikli 6 lõike 1 punkti f alusel. Õigustatud huvi on parlamendi töö läbipaistvus ja
                avalikkuse teavitamine.
              </li>
              <li>
                Allikas: andmed pärinevad Riigikogu avaandmetest (api.riigikogu.ee) ja Riigikogu
                veebilehelt; liikmetelt endilt andmeid ei koguta.
              </li>
              <li>
                Säilitamine: kõned, hääletused ja kohalolek on parlamendi töö arhiiv ja neid
                hoitakse seni, kuni Riigivaade töötab. Lehevaatamiste koondarvud ei ole isikuandmed.
                Vercel ja Cloudflare hoiavad tehnilisi logisid oma tingimuste järgi.
              </li>
              <li>
                Sinu õigused: võid küsida, milliseid andmeid sinu kohta avaldatakse, nõuda vigaste
                andmete parandamist, esitada töötlemise vastu vastuväite ning seaduses ettenähtud
                juhtudel nõuda töötlemise piiramist või andmete kustutamist. Kirjuta{" "}
                <a
                  href={`mailto:${CONTACT_EMAIL}`}
                  style={{ color: "var(--color-accent)", textDecoration: "underline" }}
                >
                  {CONTACT_EMAIL}
                </a>
                .
              </li>
              <li>
                Kaebeõigus: kui leiad, et sinu andmeid töödeldakse valesti, võid pöörduda
                Andmekaitse Inspektsiooni poole (
                <a
                  href="https://www.aki.ee"
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{ color: "var(--color-accent)", textDecoration: "underline" }}
                >
                  www.aki.ee
                </a>
                ).
              </li>
            </ul>
          </section>

          <section>
            <h2 style={{ fontSize: "1.15rem", marginBottom: "0.5rem" }}>
              Andmeallikad ja litsentsid
            </h2>
            <p style={{ margin: 0, color: "var(--color-text-muted)" }}>
              Stenogrammid, hääletused, kohalolek ja saadikute andmed: Riigikogu avaandmed
              (api.riigikogu.ee), litsents CC BY-SA 3.0. Saadikute fotod: Riigikogu. Videod:
              Riigikogu YouTube&apos;i kanal, litsents CC BY-SA. Riigivaate töödeldud andmed on
              samuti CC BY-SA litsentsi all. Kirjatüübid Source Serif 4, Source Sans 3 ja Source
              Code Pro (Adobe) on SIL Open Font License 1.1 litsentsi all ja need laaditakse
              Riigivaate enda serverist, mitte välisest teenusest.
            </p>
          </section>

          <section>
            <h2 style={{ fontSize: "1.15rem", marginBottom: "0.5rem" }}>Avaandmed</h2>
            <p style={{ margin: 0, color: "var(--color-text-muted)" }}>
              Kogu Riigivaate andmestik (kõned, hääletused, kohalolek, päevakorrapunktid, eelnõud ja
              saadikute põhiandmed) avaldatakse perioodiliselt masinloetaval kujul (tihendatud JSONL
              failidena) vabaks taaskasutuseks litsentsi{" "}
              <a
                href="https://creativecommons.org/licenses/by-sa/3.0/"
                target="_blank"
                rel="noopener noreferrer"
                style={{ color: "var(--color-accent)", textDecoration: "underline" }}
              >
                CC BY-SA 3.0
              </a>{" "}
              alusel. Väljalasked sisaldavad saadikute sünniaastaid, kuid ei sisalda täpseid
              sünnikuupäevi ega e-posti aadresse.
            </p>
            <div style={{ marginTop: "0.75rem" }}>
              <a
                href="https://github.com/spaceminx/riigikogu-stenogram-search/releases"
                target="_blank"
                rel="noopener noreferrer"
                style={{
                  color: "var(--color-accent)",
                  textDecoration: "underline",
                  fontWeight: 500,
                }}
              >
                Laadi alla andmestik (GitHub Releases)
              </a>
            </div>
          </section>

          <section>
            <h2 style={{ fontSize: "1.15rem", marginBottom: "0.5rem" }}>Erapooletus</h2>
            <p style={{ margin: 0, color: "var(--color-text-muted)" }}>
              Kuidas andmeid arvutatakse, vaata{" "}
              <button
                type="button"
                onClick={onOpenMethodology}
                style={{
                  background: "none",
                  border: "none",
                  color: "var(--color-accent)",
                  textDecoration: "underline",
                  cursor: "pointer",
                  font: "inherit",
                  padding: 0,
                }}
              >
                metoodikast
              </button>
              .
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}

export default PrivacyView;
