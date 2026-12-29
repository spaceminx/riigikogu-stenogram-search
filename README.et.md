# Riigivaade – Riigikogu stenogrammide otsing

[![CI](https://github.com/spaceminx/riigikogu-stenogram-search/actions/workflows/ci.yml/badge.svg)](https://github.com/spaceminx/riigikogu-stenogram-search/actions/workflows/ci.yml)

[English README](README.md)

[Riigivaade](https://www.riigivaade.me) on erapooletu avalik leht Riigikogu kohta: täiskogu stenogrammide täistekstotsing, istungid, saadikute aktiivsus ja kohalolek, hääletused, eelnõud ja fraktsioonid. Andmed pärinevad Riigikogu avaandmete API-st (CC BY-SA), hõlmavad XIII, XIV ja XV koosseisu (alates 2015. aasta märtsist) ning uuenevad iga päev.

---

## Mis lehel on

Iga pilt avab sama lehe päris saidil. Piltidel on Riigikogu andmed ([api.riigikogu.ee](https://api.riigikogu.ee), CC BY-SA 3.0) ja pildid on sama litsentsi all.

### Avaleht

[![Avaleht arhiivi kokkuvõtte, otsingufiltrite, kuiste sõnavõttude graafiku ja aktiivseimate kõnelejatega](docs/images/dashboard.webp)](https://www.riigivaade.me/)

Arhiivi koondarvud, otsingufiltrid, näiteteemad, sõnavõtud kuude kaupa, viimased istungid, kõige aktiivsemad kõnelejad ja kalender, kust saab avada mis tahes istungi.

### Kõneotsing

[![Kõneotsing sõnale „eelarve“ koos ajajoone ja kõnelejatega](docs/images/search.webp)](https://www.riigivaade.me/otsing?q=eelarve)

Otsib sõnade algvormide (lemmade) järgi, nii et „eelarve“ leiab ka „eelarvest“. Ühe ploki sõnad peavad kõik esinema, plokid on alternatiivid (`+ JA`, `+ VÕI`) ja mitmesõnaline plokk on täpne fraas. Filtrid: koosseis, fraktsioon, kuupäevad, esineja ja sõnavõtu liik, soovi korral ilma istungi juhatajata või ilma liitsõnadeta. Lisapaneelid näitavad mainimisi ajas (päev, nädal või kuu; arv või osakaal) ja saadikuid, kes teemat kõige rohkem mainivad. Iga tulemuse saab avada istungi kontekstis ja tulemused saab alla laadida CSV või JSON failina.

### Muud lehed

- **Istung** (`/istung/<kuupäev>`) ja **kõne** (`/kone/<id>`): kogu stenogramm järjekorras, hääletused, videod ja püsilingid.
- **Saadik** (`/saadik/<uuid>`) ja **saadikute nimekiri** (`/saadikud`): sõnavõtud rolliti, kohalolek, hääletamine fraktsiooni enamusega ja fraktsioonide ajalugu.
- **Kohalolek** (`/kohalolek`): registreerumine ja hääletustel osalemine saadikute või fraktsioonide kaupa.
- **Hääletused** (`/haaletused`, `/haaletus/<uuid>`): kõik täiskogu hääletused koos fraktsioonide ja saadikute tulemustega.
- **Eelnõud** (`/eelnoud`, `/eelnou/<uuid>`): XIII–XV koosseisu eelnõude loend filtritega ning lugemised ja arutelud.
- **Fraktsioonid** (`/fraktsioonid`): koalitsiooni ja opositsiooni kohad, juhid ja endised liikmed.
- **Andmed ja privaatsus** (`/andmed`): kes lehte haldab, mida ja mis alusel külastajate kohta kogutakse ning avaandmete allalaadimised; erapooletuse osa lingib metoodikale, mis on avatav igalt lehelt.

Kõigi vaadete ekraanipildid ja kirjeldused: [docs/views.et.md](docs/views.et.md).

### Avaandmed

Andmed avaldatakse ka igakuise avaandmete väljalaskena [GitHub Releasesis](https://github.com/spaceminx/riigikogu-stenogram-search/releases) (vt [docs/open-data.md](docs/open-data.md)).

---

## Tehniliselt

- **Lemmaindeks:** kõned lemmatiseeritakse EstNLTK-ga; otsing kasutab lemmaindeksit koos päringu laiendamise ja fraasiotsinguga.
- **Igapäevane andmetoru:** serveri töö laeb uued stenogrammid, hääletused, kohaloleku ja päevakorra, kontrollib neid Riigikogu API vastu, varundab Backblaze B2-sse ja uuendab andmebaasi ühe luku all.
- **Püsilingid:** kõnedel on stabiilsed võtmed ja aliased, nii et lingid töötavad ka pärast seda, kui Riigikogu stenogrammi toimetab.
- **Läbipaistvus:** `/system/status` näitab andmete värskust ning metoodika selgitab, kuidas kohalolekut, sõnavõtu liike ja toimetamata stenogramme arvestatakse.

---

## Tehnoloogiline virn

| Kiht | Tehnoloogiad |
| :--- | :--- |
| **Frontend** | React 19, Vite, Recharts, ESLint 10, Prettier |
| **Backend & API** | Python 3.13+, FastAPI, Uvicorn, SQLAlchemy, SQLite |
| **Keeletöötlus (NLP)** | EstNLTK, NLTK |
| **Andmetorud & pilv** | Serveri cron, Backblaze B2, Requests, GitHub Actions |
| **Paigaldus & konteinerid** | Docker, Docker Compose, Cloudflare Tunnel |
| **Koodikvaliteet & CI** | Ruff (Python), ESLint + Prettier (JS/React), Pytest, Dependabot, GitHub Actions CI |

---

## Dokumentatsioon

- [Lehe vaated](docs/views.et.md): kõigi lehtede ekraanipildid ja kirjeldused

Tehniline dokumentatsioon on inglise keeles:

- [Arendus](docs/development.md): kohalik käivitamine, testid, koodikontroll, Pythoni sõltuvuste uuendamine, E2E testid, live ja upstream API kontrollid
- [Paigaldus ja käitus](docs/operations.md): paigaldus, skeemimuudatused, serveri igapäevane andmetoru, cron, andmebaasi varundus
- [Andmete hooldus](docs/data-maintenance.md): andmebaasi uuesti ehitamine, ajaloo tagasitäitmine, hääletuste esmane laadimine, UUID parandused, B2 sünkroniseerimine
- [Avaandmed](docs/open-data.md): väljalaske ehitamine, avaldamine ja igakuine väljalase
- [API](docs/api.md): peamised endpointid
- [Disainiotsused](docs/design/): lühikesed märkmed tehniliste otsuste kohta (nt [0001-lemma-links.md](docs/design/0001-lemma-links.md))

---

## Projekti struktuur

```text
riigikogu-stenogram-search/
├── .github/            # CI, paigalduse, live API kontrolli, töökindluse ja varu-andmetoru töövood; Dependabot
├── docs/               # Vaated, arenduse/käituse/hoolduse/API juhendid, disainiotsused ja pildid
├── scripts/            # Andmetoru, allalaadijad, B2 sünkroniseerimine, parandused, väljalasked, varundus
├── src/
│   ├── api/            # FastAPI rakendus, marsruudid, otsingu ja kohaloleku päringud
│   ├── data/           # Staatilised viiteandmed (valitsused)
│   ├── fetch_models/   # Pydantic mudelid Riigikogu API vastustele
│   ├── load/           # SQLAlchemy mudelid, migratsioonid, indeksid, JSONL laadija
│   ├── transform/      # EstNLTK lemmatiseerija ja terminiindeksi ehitaja
│   └── frontend/       # React + Vite kasutajaliides (Vercel)
│       ├── e2e/        # Playwright testid ja salvestatud API vastused
│       ├── src/        # Komponendid, vaated, abiteegid, stiilid
│       └── test/       # Ühiktestid (node --test)
├── tests/              # Pytesti backendi, API ja andmetoru testid
├── config.py           # Globaalsed seadistused ja dünaamilised koosseisude kuupäevad
├── docker-compose.yml  # Backendi ja ühekordse andmetoru konteinerid
├── Dockerfile          # Mitmeastmeline tootmise backendi tõmmis
├── requirements.in     # Pythoni otsesed sõltuvused
├── requirements.txt    # Lukustatud Pythoni sõltuvused (uv genereerib)
└── requirements-dev.txt
```

---

## Litsents

Kood on [MIT litsentsi](LICENSE) all. Andmed ja kaustas `docs/images/` olevad pildid on [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/deed.et) litsentsi all, allikas: Riigikogu.

Nimi „Riigivaade“ ja selle märk (ikoonid ja pildid kaustas `src/frontend/public/`: `mark.png`, `favicon.ico`, `apple-touch-icon.png`, `og-image.png`) ei kuulu MIT ega CC litsentsi alla. Koodi koopia või fork peab kasutama oma nime ja märki ega tohi esineda Riigivaatena.
