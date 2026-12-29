# Site Views

Each screenshot opens the same page on the live site. The screenshots show data of the Riigikogu ([api.riigikogu.ee](https://api.riigikogu.ee), CC BY-SA 3.0) and are shared under the same licence.

## Dashboard

[![Dashboard with archive summary, search filters, monthly speech activity and top speakers](images/dashboard.webp)](https://www.riigivaade.me/)

Archive totals, quick search filters, example topics, speeches per month, the latest sittings, the most active speakers and a calendar for opening any sitting.

## Speech search

[![Speech search for "eelarve" with the timeline and the top speakers](images/search.webp)](https://www.riigivaade.me/otsing?q=eelarve)

Searches base word forms (lemmas), so "eelarve" also finds "eelarvest". Words in one block must all occur, blocks are alternatives (`+ JA`, `+ VÕI`) and a multi-word block is an exact phrase. Filters: membership, faction, dates, speaker and speech type, optionally without the chair of the sitting or without compound words. Optional panels show mentions over time (day, week or month; count or share) and the members who mention the topic most. Every result opens in the context of its sitting; results download as CSV or JSON.

## Sitting

[![The stenogram of the sitting of 26 October 2026](images/sitting.webp)](https://www.riigivaade.me/istung/2026-10-26)

The whole stenogram of a sitting in order, with its votes, the video of each speech and a link to the source. A single speech also has its own page with a permanent link (`/kone/<id>`).

## Member

[![The page of Lauri Hussar, Speaker of the Riigikogu](images/member.webp)](https://www.riigivaade.me/saadik/64c0141f-371b-4520-8a50-09e65231f775)

Activity and participation, speeches as a member, minister or chair, attendance and voting while in the coalition and in opposition, speeches per year, attendance per membership, how often the member voted with the faction majority (with the votes that differed) and the member's speeches.

## Attendance

[![Attendance per faction in the XV Riigikogu](images/attendance.webp)](https://www.riigivaade.me/kohalolek?att_tab=factions)

Registration in attendance checks and participation in votes per member or per faction, by membership, faction and role, optionally without question time.

## Votes

[![The final vote on the Plant Protection Act amendment](images/vote.webp)](https://www.riigivaade.me/haaletus/f00ae6f6-bc70-4be6-8e1f-9e000b5d4f0f)

Every plenary vote, searchable by title or bill and filterable by date and type. A vote shows the result, the result of each faction and every member's vote; secret votes show only the totals.

## Bills

[![Bills list with membership, status, type and committee filters](images/bills.webp)](https://www.riigivaade.me/eelnoud)

Every bill of the XIII, XIV and XV Riigikogu (`/eelnoud`), searchable by title or number (e.g. 919 SE) and filterable by membership, stage of proceedings, type and leading committee.

[![The readings of the Plant Protection Act amendment](images/bill.webp)](https://www.riigivaade.me/eelnou/1fdf1be7-b35c-44bf-9ed8-ab5d309838fd)

A bill's page has its type, stage and leading committee, and its readings and debates with their votes and speeches.

## Factions

[![The factions of the XV Riigikogu](images/factions.webp)](https://www.riigivaade.me/fraktsioonid)

The members of each faction per membership, the seats in the coalition and in opposition, the chairs and vice-chairs, and the former members.

## Also

- **Members list** (`/saadikud`): searchable directory of current and past members with faction history and constituency.
- **Data and privacy** (`/andmed`): who runs the site, what is collected about visitors and on what grounds, and the open data downloads; its impartiality part links to the methodology, which is available from every page.
