# DB governance & retrieval logic — measured state (2026-11-06)

Jawaban atas dua pertanyaan: bagaimana AI mengambil data dari DB, dan apa yang salah
dalam pengelolaannya. Semua angka diukur dari script resmi, bukan perkiraan.

## 1. Store yang ada

| store | ukuran | isi | gap terukur |
|---|---|---|---|
| `solodit.db` | 1,4 GB | 73.863 findings, 73.863 FTS rows, 29 vulnerability term, 90.310 tag link, 370 checklist item tertanam | **20.455 findings tanpa tag (27,7 %)**; 6.565 C/H/M tanpa tag (20,2 %) |
| `cards.db` | 9,8 MB | 3.262 cards | beku (terakhir 11 Okt), **tidak ada script pengelola** |
| `analysis.db` | 7,3 MB | graph_results, graph_edges, flow_patterns, hypotheses, analyzer_results, analysis_runs | tidak ada kebijakan retensi/link ke korpus |
| `checklist/` | **kosong / terkarantina** | — | `corpus_forge.py:122`: "imported knowledge/ and checklist/ trees are quarantined, not used" |
| `knowledge/` | 2 file (4,9 KB) | web digest saja | praktis kosong |
| `docs/corpus-checklist.json` | 29 tag | 29 requirement, tiap requirement dikutip ke id korpus | **`read: 232` dari 90.310 tag-link = 0,26 %** |

## 2. Logika retrieval — dua jalur dengan cakupan berbeda

`audit_brain.py` punya dua jalur, dan cakupannya **tidak sama**:

| jalur | filter | cakupan | konsekuensi |
|---|---|---|---|
| `lookup` | **tag-filtered** | 72,3 % findings | 20.455 findings tanpa tag **tidak akan pernah** dikembalikan; C/H/M tanpa tag 6.565 |
| `prior-art` | **tanpa tag**, full FTS | 100 % baris FTS | cakupan penuh, tetapi **lexical** — tidak mengklasifikasi duplikat semantik, validitas, atau novelty |
| `route` | memilih istilah dari sinyal | — | hanya penunjuk, bukan bukti |
| `finding` / `corpus-batch` | per id | — | pengambilan body |

Aturan yang mengikat: `lookup` mengembalikan bundel top-N yang dibatasi, **bukan sensus**. Dan
`no match` pada `prior-art` hanya berarti `not_observed_in_scope`, **bukan bukti novelty**
(`GAPS.md`).

## 3. Jadi apa yang "setengah"

1. **27,7 % korpus tidak terjangkau jalur tag.** `lookup` buta terhadapnya; hanya `prior-art` yang bisa menyentuhnya, dan itu lexical.
2. **Pengetahuan turunan dibaca 0,26 %.** `corpus_forge` menyentuh 232 dari 90.310 tag-link. Checklist dan knowledge praktis kosong, jadi jaminan "tiap mekanisme punya ≥3 body" tidak punya sumber.
3. **`cards.db` tidak bisa disegarkan.** Tidak ada script; 3.262 card beku sejak 11 Okt.
4. **`checklist/` terkarantina oleh desain** (`corpus_forge.py:122`), sementara `checklist_plan` mengharapkan dokumen checklist lokal — jadi rencananya berdiri di atas direktori kosong.
5. **`solodit.db` read-only.** Tidak ada subcommand `ingest`/`import` di `audit_brain.py`; menulis SQL mentah dilarang AGENTS.md. Jadi menambah baris ke korpus **tidak mungkin** lewat jalur yang sah saat ini.

## 4. Pengelolaan yang benar (usulan konkret)

1. **Ukur, jangan asumsikan**: jalankan `audit_brain.py stats` + `gaps` + `corpus_forge.py` setiap kali, dan simpan hasilnya sebagai receipt. `GAPS.md` sudah begitu untuk tag; tambahkan bagian checklist/knowledge.
2. **Pakai dua jalur retrieval, sadar cakupannya**: untuk klaim "tidak ada analog", wajib `prior-art` (100 % lexical), bukan `lookup`.
3. **Naikkan pembacaan turunan** dari 0,26 % ke target nyata: `corpus_forge` dijalankan per tag sampai setiap tag punya ≥3 body dibaca dan id-nya dikutip; gap per tag dilaporkan.
4. **Ganti atau segarkan `cards.db`**: karena tidak ada pengelola, card sebaiknya diturunkan dari korpus yang terkelola (mis. tabel `findings`/`doc_fts` di `prior-art.db`) dengan skema berversi dan `verify()`.
5. **Korpus baru terkelola**: `prior-art/cantina-programs/corpus/prior-art.db` (schema_version, ingest_runs, idempoten, verify, provenance sha256) sebagai pola yang benar untuk store baru.
6. **Jangan campur**: `solodit.db`, `cards.db`, `analysis.db` tetap read-only; penambahan data masuk ke store baru yang punya tata kelola, bukan disuntik ke DB beku.
