# DB governance — what was fixed (2026-11-06)

Tindak lanjut `knowledge/db-governance.md`. Semua angka diukur sebelum/sesudah.

## 1. Cakupan pembacaan korpus dinaikkan 100x

| metrik | sebelum | sesudah |
|---|---|---|
| tag-links dibaca | 232 | **24.213** |
| coverage | **0,26 %** | **26,81 %** |
| body per tag (dikutip) | 2 | **30** |
| tag dengan 100 % coverage | 0 | First Depositor (682/682); lain ≥16 % |

Perintah: `FORGE_READ_PER_TAG=3000 FORGE_BODY_PER_TAG=30 python3 scripts/corpus_forge.py`.
Output: `docs/corpus-checklist.json` (29 requirement, tiap requirement dikutip ke id korpus),
`knowledge/corpus/*.md` (29 file, dengan sha256 di `_manifest.json`), `docs/self-gap.md` (tabel per tag).

Pembaca `tag-findings` membatasi 1.000 baris per tag, jadi 26,81 % adalah batas cap per-tag, bukan kegagalan.

## 2. Store card baru menggantikan `cards.db` yang beku

`cards.db` (3.262 card, beku sejak 11 Okt, tanpa script pengelola) **dihapus** setelah dicadangkan di
`.state/backup-db-20261106/cards.db` (sha256 `45954b6e...`).

Pengganti: `prior-art/cantina-programs/corpus/cards-v2.db` — **686 card, 5.688 baris evidence, verify PASS**.

| jenis card | jumlah | evidence |
|---|---|---|
| `tag-obligation` (dari solodit, via corpus_forge) | 29 | **30 tiap card** |
| `corpus-mechanism` (klaster judul temuan dari korpus Cantina) | 657 | sampai 40 dokumen |

Skema: `schema_version`, `card_runs`, `cards`, `card_evidence`, `card_fts` (FTS5).
`build` idempoten (INSERT OR REPLACE), `verify` memisahkan korupsi dari gap cakupan.

## 3. Dua jalur retrieval korpus — aturan pemakaian

| jalur | cakupan | aturan |
|---|---|---|
| `audit_brain lookup` | tag-filtered, 72,3 % | **jangan** dipakai untuk klaim "tidak ada analog" |
| `audit_brain prior-art` | 100 % baris FTS, lexical | wajib untuk klaim negatif; `no match` = `not_observed_in_scope`, bukan novelty |
| `cards-v2 query` | 686 card + evidence | untuk memilih mekanisme dan buktinya |
| `prior-art.db search/finding/symbol/program` | 2.890 dokumen Cantina | provenance `repo/path/sha256` |

## 4. Yang tidak bisa diperbaiki di sini (jujur)

- `solodit.db` tetap **read-only**; `audit_brain.py` tidak punya subcommand `ingest`, dan menulis SQL mentah dilarang. Jadi 20.455 findings tanpa tag **tidak bisa** dilabeli dari sini.
- Akibatnya, `lookup` tetap buta 27,7 %. Mitigasi: selalu pasangkan dengan `prior-art`.
- `protocol_category` tidak tersedia offline (butuh API key Solodit), sesuai `manifest.json`.
