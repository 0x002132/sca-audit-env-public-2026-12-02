# Cantina ended opportunities — digest + area audit turunan (2026-11-06)

Sumber: panel browser langsung ke `https://cantina.xyz/opportunities/ended`.
Status situs: total **144 ended**, agregat "Payouts available $58.9M", "Total paid out $56.8M",
"Vulnerabilities found 8,260", "Researchers 24,964".

## 1. Yang terbaca langsung (kartu teratas)
| slug | protokol | hadiah | tipe | berakhir |
|---|---|---|---|---|
| eigenlayer-contracts | Eigenlayer | $2,500,000 USDC | Competition | 29 Mar 2025 |
| uniswap-v4 | Uniswap Labs | $2,350,000 USDC | Competition | 1 Oct 2024 |
| PumpSwap | pump.fun | $2,010,000 USDC | Private Competition | 5 Apr 2025 |
| lodestar / nimbus-eth2 / teku / lighthouse / reth | Ethereum Foundation | $2,000,000 masing-masing | Competition | 27 Mar 2025 |

Catatan teknis ekstraksi: halaman adalah Next.js SPA. `ingest_url` hanya menerima shell (1,5 KB).
Payload RSC `/opportunities/ended` 418.535 byte hanya memuat deskripsi halaman pertama.
Daftar 144 sisanya dimuat client-side; paginasi tidak terjangkau lewat fetch RSC polos.

## 2. Kesenjangan yang harus ditutup manual (jika daftar penuh diperlukan)
Ambil manual dari halaman dengan filter, atau dari endpoint data internal Cantina yang belum teridentifikasi
(`/api/*` mengembalikan 404). Simpan sebagai knowledge, bukan row DB.

## 3. Implikasi untuk audit v4lend (target: lending ERC4626 + Uniswap v4 hook + transformer)
Kontes Cantina yang paling relevan dengan bentuk target kita: **uniswap-v4** (hook, custom accounting,
callback delta) dan keluarga DeFi lending. Kelas yang berulang di arsip Cantina dan cocok dengan 49 file
in-scope:

| area hunt | mengapa relevan | file target | kelas | CWE | dampak (skala target) |
|---|---|---|---|---|---|
| Hook custom-accounting delta | uniswap-v4 adalah kontes terbesar kedua; kelas delta/callback berulang | `RevertHookSwapActions.sol`, `RevertHookCallbacks.sol`, `RevertHookActionBase.sol` | Akuntansi LP | CWE-682 | LP pool; sampai TVL pool |
| Reentrancy lintas-likuidasi | terbukti pada H-V3-01 kita (write-off di-skip) | `V4Vault.sol:911-914,1500-1528` | Reentrancy | CWE-841, CWE-667 | lender; 13,75%/event |
| ERC4626 custody & share valuation | kelas Cork/Resupply (dari data insiden kita) | `RevertHookAutoLendActions.sol`, `V4Oracle.getValue` | Valuasi jaminan | CWE-682 | posisi pihak ketiga |
| Kebocoran fee/diskon lelang & sewa | arsip Cantina penuh kelas ekonomi fee | `HookAuctionController.sol`, `HookLeaseController.sol` | Fee | CWE-682 | LP pool kecil |
| Transformer/authorization | pola Cork (callback tanpa auth) | `LeverageTransformer.sol:735`, `V4Utils.sol` | Access control | CWE-862 | posisi pihak ketiga |
| Escrow/refund integritas | pola umum di kontes AMM | `LiquidationEscrow.sol` | Akuntansi | CWE-682 | kredit pemilik posisi |

## 4. Aturan kerja
- Data ini **knowledge**, bukan row `solodit.db`. Tidak ada jalur ingest resmi ke `solodit.db`;
  menulis SQL mentah dilarang. Untuk grounding, pakai `audit_brain.py prior-art` pada korpus yang ada.
- Setiap kandidat temuan tetap wajib: `file:line` kedua sisi, PoC `forge -vvvv`, negative control,
  tabel materialitas, CWE + CVSS.
