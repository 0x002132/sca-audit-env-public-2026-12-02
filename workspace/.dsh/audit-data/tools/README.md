# tools/ — panduan pemakaian

Skrip dikelompokkan menurut **tugas**, supaya tidak perlu menebak mana yang
mengunduh, mana yang membangun database, mana yang hanya memeriksa.

Urutan yang benar: **download -> build -> verify**.

```
tools/
  download/   13 skrip   menarik data dari internet   -> _raw/ dan knowledge/
  build/      15 skrip   membentuk korpus             -> solodit.db dan solodit/
  verify/     10 skrip   pemeriksaan                  -> TIDAK menulis
  README.md
```

---

## 1. download/ — menarik data

Tidak pernah menyentuh `solodit.db`. Keluaran mentah ke `_raw/`, markdown siap
baca ke `knowledge/`.

| Skrip | Sumber |
|---|---|
| `download_solodit_xlsx.py` | GitHub `Oblivionis214/solodit-crawler` (MIT, 51.687 temuan) |
| `download_solodit_topup.mjs` | tRPC publik Solodit, menutup ~6k temuan terbaru |
| `download_immunefi.mjs` | `reports.immunefi.com/llms.txt` -> 3.786 laporan GitBook |
| `download_cantina_reports.py` | `cantina.xyz/leaderboard` -> 100 peneliti -> PDF -> .md |
| `download_standards_build.py` | 9 keluarga standar resmi (EIP, ERC, RIP, BIP, CIP, TEP, AIP, NEP, RFC) |
| `download_standards_fix.py` | memperbaiki pola nama file yang salah |
| `download_standards_cardano.py` | `cardano-foundation/CIPs` — path khusus `CIP-NNNN/CIP-NNNN.mediawiki` |
| `download_knowledge_build.py` | Spearbit + 6 repo metodologi + 12 PDF seminar |
| `download_tob_reports.py` | 453 laporan PDF Trail of Bits -> markdown |
| `download_tob_taxonomy.py` | 3 CSV taksonomi Trail of Bits / ChainSecurity / Consensys |
| `download_checklist_dump.mjs` | `checkListRouter.getCheckTree` -> `_raw/checklist.json` |
| `download_checklist_search.mjs` | mengeksekusi URL pencarian pada checklist |
| `download_code4rena.mjs` | crawl `code-423n4` tanpa token (rate limit header-driven) |

---

## 2. build/ — membentuk korpus

Satu-satunya penulis `solodit.db` dan folder `solodit/`.

| Skrip | Fungsi |
|---|---|
| `build_solodit_xlsx.py` | xlsx -> `_raw/findings.jsonl` (stdlib, tanpa openpyxl) |
| `build_immunefi_fix.py` | membuang trailer GitBook, mengambil metadata asli |
| `build_merge.py` | gabung Solodit + Immunefi + top-up, dedupe dua lapis |
| `build_tree_lang.py` | bangun ulang `solodit/<SEVERITY>/<LANGUAGE>/<tag>/` |
| `build_tree_legacy.py` | versi lama tanpa level bahasa — jangan dipakai |
| `build_add_filters.py` | kolom `languages` + junction tag/bahasa/finder |
| `build_add_vuln_tags.py` | 30 kelas kerentanan dari isi konten (lintas sumber) |
| `build_dedupe_wall.py` | tembok: UNIQUE index dedupe_key, content_hash, source+native_id |
| `build_checklist_raw.py` | 370 checklist mentah |
| `build_checklist_refs.py` | referensi checklist diselesaikan ke konten penuh |
| `build_checklist_search.mjs` | mengeksekusi pencarian untuk referensi URL |
| `build_standards_x_findings.py` | jembatan standar <-> temuan (`standard_refs`) |
| `build_unify_cantina.py` | satukan 102 laporan Cantina ke tabel `findings` |
| `build_cantina_severity.py` | hitung ulang severity per laporan (semua kemunculan) |
| `build_backfill_categories.py` | isi `protocol_category` dari pemetaan yang teramati |
| `build_title_sync.mjs` | pulihkan judul yang terpotong lewat pencarian tRPC |
| `build_ai_gaps.py` | compatibility wrapper to `python ./scripts/audit_brain.py gaps`; regenerates measured `ai/GAPS.md` without direct database access; legacy `ai/brain.db` is not refreshed |

---

## 3. verify/ — pemeriksaan (tidak menulis)

| Skrip | Fungsi |
|---|---|
| `verify_db_anomaly.py` | anomali DB: identitas ganda, kolom kosong, file hilang, teks rusak |
| `verify_db_fix_anomaly.py` | **satu-satunya pengecualian** — memperbaiki hasil `verify_db_anomaly.py` |
| `verify_audit_knowledge.py` | deteksi file link-only / terpotong / terlalu tipis |
| `verify_standards_audit_fix.py` | audit 9 keluarga standar + ikuti redirect |
| `verify_standards_cardano_fix.py` | ganti stub Cardano dengan `README.md` asli |
| `verify_c4_overlap.py` | ukur tumpang tindih Code4rena vs korpus |
| `verify_c4_overlap_node.py` | versi Node (rusak — kueri hanya mengembalikan 1 baris) |
| `verify_diag_immunefi.py` | diagnosa data mentah Immunefi |
| `verify_final.py` | ringkasan akhir korpus |
| `verify_output.py` | verifikasi struktur folder + DB |

---

## 4. Aturan untuk agen

1. **Jangan jalankan `build/` tanpa `_raw/` lengkap** — akan membangun korpus kosong.
2. **`verify/` bersih** kecuali `verify_db_fix_anomaly.py`. Ragu? Jalankan yang `verify_` saja.
3. **`solodit.db` hanya boleh ditulis oleh `build/`.** Skrip unduh tidak boleh menyentuhnya.
4. **Semua path relatif** terhadap root workspace. Path absolut `C:\Users\immun\...` ditolak guard `external_directory`.
5. Skrip gagal = **perbaiki**, jangan ditulis ulang berulang kali tanpa memeriksa.

## Isi korpus saat ini

```
solodit.db    54.567 temuan, integrity ok, 0 duplikat
              solodit 50.681 | immunefi 3.784 | cantina 102

solodit/      54.465 file .md   CRITICAL -> HIGH -> MEDIUM -> LOW -> GAS -> INSIGHT
checklist/    370 file .md      122 referensi berisi konten penuh
knowledge/    21 dokumen metodologi + 2.214 standar + 102 laporan Cantina
              + 453 laporan Trail of Bits
ai/           GAPS.md (regenerated from approved read-only stats), legacy brain.db, STANDARDS_FINDINGS.md
```
