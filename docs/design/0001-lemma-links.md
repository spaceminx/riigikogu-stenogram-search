# 0001. Relational `lemma_links` Table for Search Expansion

- **Status:** Accepted and implemented (2026-10-19)
- **Code:** `src/transform/lemma_links.py`, `src/transform/lemma_aliases.csv`, migration `0004_lemma_links`

## Context

Search runs on EstNLTK lemmas stored in `lemmas` and `speech_terms`. Exact lemma matching misses two common cases:

1. **Compound words:** searching `eelarve` misses speeches that only contain `riigieelarve` or `lisaeelarve`.
2. **Inflected proper names:** EstNLTK's proper-name guesser turns genitive/object forms like `Seederi`, `Michali` or `Hussari` into separate nominative lemmas (`seederi`, `michali`, `hussari`).
3. **Name variants:** e.g. `Rail Baltic` vs `Rail Baltica`.

Naive last-token splitting is unsafe because Vabamorf splits fossilized compounds too deeply (e.g. `eelarve` -> `['eel', 'arve']`, which would link `eelarve` under `arve`).

## Decision

Add a relational `lemma_links(lemma_id, target_lemma_id, kind)` table computed over unique lemmas instead of re-indexing every speech:

- `compound_head`: links compound lemmas to their valid head lemma (skipping capitalized person-name queries).
- `name_form`: links `-i` / inflected surname variants to the member's base lemma.
- `alias`: manual pairs from `src/transform/lemma_aliases.csv` (e.g. `baltic` -> `baltica`).

Rebuild the table atomically in a single transaction during `scripts/sync_database.py` and `scripts/build_full_database.py`. When `expand=true` (default), search expands the SQL `IN` list through `lemma_links`; `expand=false` keeps exact lemma matching.

## Consequences

- **Low cost:** builds in ~9 seconds over ~137k unique lemmas and adds ~3.5–5 MB instead of re-lemmatizing 200k+ speeches.
- **Easy maintenance and rollback:** rules and aliases change without touching `speech_terms` or B2 archives.
