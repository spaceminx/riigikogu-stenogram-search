# Lehe vaated

Iga pilt avab sama lehe päris saidil. Piltidel on Riigikogu andmed ([api.riigikogu.ee](https://api.riigikogu.ee), CC BY-SA 3.0) ja pildid on sama litsentsi all.

## Avaleht

[![Avaleht arhiivi kokkuvõtte, otsingufiltrite, kuiste sõnavõttude graafiku ja aktiivseimate kõnelejatega](images/dashboard.webp)](https://www.riigivaade.me/)

Arhiivi koondarvud, otsingufiltrid, näiteteemad, sõnavõtud kuude kaupa, viimased istungid, kõige aktiivsemad kõnelejad ja kalender, kust saab avada mis tahes istungi.

## Kõneotsing

[![Kõneotsing sõnale „eelarve“ koos ajajoone ja kõnelejatega](images/search.webp)](https://www.riigivaade.me/otsing?q=eelarve)

Otsib sõnade algvormide (lemmade) järgi, nii et „eelarve“ leiab ka „eelarvest“. Ühe ploki sõnad peavad kõik esinema, plokid on alternatiivid (`+ JA`, `+ VÕI`) ja mitmesõnaline plokk on täpne fraas. Filtrid: koosseis, fraktsioon, kuupäevad, esineja ja sõnavõtu liik, soovi korral ilma istungi juhatajata või ilma liitsõnadeta. Lisapaneelid näitavad mainimisi ajas (päev, nädal või kuu; arv või osakaal) ja saadikuid, kes teemat kõige rohkem mainivad. Iga tulemuse saab avada istungi kontekstis ja tulemused saab alla laadida CSV või JSON failina.

## Istung

[![26. oktoobri 2026 istungi stenogramm](images/sitting.webp)](https://www.riigivaade.me/istung/2026-10-26)

Istungi kogu stenogramm järjekorras, istungi hääletused, iga kõne video ja link allikale. Igal kõnel on ka oma leht püsilingiga (`/kone/<id>`).

## Saadik

[![Riigikogu esimehe Lauri Hussari leht](images/member.webp)](https://www.riigivaade.me/saadik/64c0141f-371b-4520-8a50-09e65231f775)

Aktiivsus ja osalus, kõned saadiku, ministri või istungi juhatajana, kohalolek ja hääletamine koalitsioonis ja opositsioonis olles, kõned aastate kaupa, kohalolek koosseisude kaupa, kui sageli saadik hääletas fraktsiooni enamusega (koos erinevate hääletustega) ning saadiku kõned.

## Kohalolek

[![XV Riigikogu kohalolek fraktsioonide kaupa](images/attendance.webp)](https://www.riigivaade.me/kohalolek?att_tab=factions)

Kohalolekukontrollides registreerumine ja hääletustel osalemine saadikute või fraktsioonide kaupa, koosseisu, fraktsiooni ja rolli järgi, soovi korral ilma infotunnita.

## Hääletused

[![Taimekaitseseaduse muutmise seaduse lõpphääletus](images/vote.webp)](https://www.riigivaade.me/haaletus/f00ae6f6-bc70-4be6-8e1f-9e000b5d4f0f)

Kõik täiskogu hääletused, otsitavad pealkirja või eelnõu järgi ja filtreeritavad kuupäeva ning liigi järgi. Hääletuse lehel on tulemus, iga fraktsiooni tulemus ja iga saadiku hääl; salajastel hääletustel ainult koondtulemus.

## Eelnõud

[![Eelnõude nimekiri koosseisu, seisu, liigi ja juhtivkomisjoni filtritega](images/bills.webp)](https://www.riigivaade.me/eelnoud)

XIII, XIV ja XV koosseisu kõik eelnõud (`/eelnoud`), otsitavad pealkirja või numbri järgi (nt 919 SE) ja filtreeritavad koosseisu, menetluse seisu, liigi ja juhtivkomisjoni järgi.

[![Taimekaitseseaduse muutmise seaduse eelnõu lugemised](images/bill.webp)](https://www.riigivaade.me/eelnou/1fdf1be7-b35c-44bf-9ed8-ab5d309838fd)

Eelnõu lehel on liik, menetlusetapp ja juhtivkomisjon ning lugemised ja arutelud koos hääletuste ja sõnavõttudega.

## Fraktsioonid

[![XV Riigikogu fraktsioonid](images/factions.webp)](https://www.riigivaade.me/fraktsioonid)

Iga fraktsiooni liikmed koosseisude kaupa, kohad koalitsioonis ja opositsioonis, esimehed ja aseesimehed ning endised liikmed.

## Lisaks

- **Saadikute nimekiri** (`/saadikud`): otsitav loend praegustest ja endistest saadikutest koos fraktsiooni ajaloo ja valimisringkonnaga.
- **Andmed ja privaatsus** (`/andmed`): kes lehte haldab, mida ja mis alusel külastajate kohta kogutakse ning avaandmete allalaadimised; erapooletuse osa lingib metoodikale, mis on avatav igalt lehelt.
