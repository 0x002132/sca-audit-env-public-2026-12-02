# Prior-art corpus: M/H/C findings separated (v2 extractor)

Sumber: 2.890 PDF audit yang diunduh dari repo GitHub 157 program Cantina (3,5 GB).
Teks: 2.879 dokumen diekstrak `pdftotext -layout`. Store: `corpus/prior-art.db`.

## Hasil pemisahan (v2)

| severity | findings |
|---|---|
| critical | 940 |
| high | 1.397 |
| medium | 3.502 |
| **M/H/C total** | **5.839** |
| low | 7.420 |
| informational | 3.232 |
| **unlabelled** | **13.741** |

Keyakinan label: **high 11.293** (prefix ID C/H/M/L/I), **medium 5.198** (kata severity eksplisit),
none 13.741. Dari 5.839 M/H/C: 4.170 high-confidence, 1.669 medium-confidence.

Artefak: `corpus/MHC.jsonl` (tiap baris: fid, doc_id, page, ident, severity, confidence, title,
snippet, repo, path, sha256, year) dan tabel `findings_v2` + `finding_v2_fts` di `prior-art.db`.

## Kenapa v1 salah (dan bagaimana diperbaiki)

| cacat v1 | perbaikan v2 |
|---|---|
| severity dari pencarian kata bebas | **prefix ID menang**: C=critical, H=high, M=medium, L=low, I=informational |
| "unknown" 11.596 padahal banyak ber-ID `M-02`, `M-04` | prefix ID mengisi label yang benar |
| "critical" 3.559 termasuk sampah (`Disclaimer`, `Risk assessment`, boilerplate) | filter boilerplate + judul harus ≥8 char & ≥3 kata |
| header bagian ikut masuk (`8.1 Medium Findings`) | daftar boilerplate diperluas ke `<severity> findings?` |
| entri daftar isi ikut masuk (titik-titik) | baris dengan dotted leader ditolak |
| tanpa keyakinan | kolom `confidence`; yang tanpa bukti severity masuk **unlabelled**, tidak ditebak |

Efek: critical turun 3.559 → **940** (bukan karena hilang, tapi karena sampah dibuang);
unlabelled naik 11.596 → **13.741** (jujur, bukan tebakan).

## Cara AI memakainya

```
python3 extract_findings.py query --severity high --term liquidation --limit 20
python3 extract_findings.py query --term reserve --limit 20        # default = M/H/C saja
```
Setiap baris membawa `repo, path, sha256, year` sehingga klaim bisa dilacak ke berkas dan hash.

## Batas
- 13.741 findings tetap **unlabelled** (tidak ada severity di teks); jangan diperlakukan sebagai aman.
- 5.005 judul unik dari 5.839 baris: satu temuan bisa muncul di beberapa laporan vendor (duplikat lintas-dokumen, bukan galat).
- Ekstraksi berbasis teks; PDF hasil pindai tanpa layer teks tidak terbaca (9 dokumen).
