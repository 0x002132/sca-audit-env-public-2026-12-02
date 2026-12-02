# AI research index (2026)

Three files, one purpose: every external claim used in this workspace is a row, and every row is checkable.

| file | what it holds |
|---|---|
| `prompt-length-and-audit-agents-2026-evidence.md` | the evidence note: sections A (prompt length and competing context), B (audit and review agents), C2 (frontier API-served models), C3 (GitHub repositories), D (context and memory), E (training failure modes), F (finding → existing workspace control), G (this session's own receipt), H (limits) |
| `ai-research-registry.tsv` | 74 rows, one per source: 42 papers, 9 industry posts, 23 repositories |
| `check_registry.py` | the gate: schema, uniqueness and note↔registry coverage |

## Registry schema

`id  date  kind  topic  finding  number  url  repo  stars  http  used_in  status`

- `kind` is `paper`, `industry` or `repo`.
- `finding` is one line, and `number` carries the measurement the finding rests on.
- `used_in` names the note section that cites the row (`A`, `B`, `C2`, `C3`, `D`, `E`, `D/F`, `B/F`, ...).
- `status` is `adopted` when the finding is mapped to a control in note section F, `reference` for repositories.
- A repository row carries the API status in `http` (`200`, or `301` for a renamed default branch) and the star count
  read on `date`.

Rules for a new source: it enters as a row, not as a sentence in a note. A row without `date`, `url` and `used_in`
fails the check, and a URL cited in the note but absent from the registry fails the coverage half of the same check.

## Check and query

```bash
python3 docs/ai-engineering/check_registry.py        # exit 0 on the current set: 74 rows, 0 violations
awk -F'\t' 'NR>1 && $4=="harness-agent" {print $1, $2, $5}' docs/ai-engineering/ai-research-registry.tsv
awk -F'\t' 'NR>1 && $3=="repo" {print $9, $8}' docs/ai-engineering/ai-research-registry.tsv | sort -rn | head
awk -F'\t' 'NR>1 && $11 ~ /F/ {print $1, $5}' docs/ai-engineering/ai-research-registry.tsv
```

Coverage of the current set, from the check: `paper 42`, `industry 9`, `repo 23`; topics `harness-agent 13`,
`prompt-context 9`, `eval-design 7`, `audit-capability 7`, `verification 4`, `instruction-conflict 4`, `memory 4`,
`training-failure 3`, `benchmark 5`, `reference 7`, `static-analysis 3`, plus single-row repository topics.

## Gaps

- `unknown: a MetaVul repository and an ExpertCrowd-SWE repository; neither exists under its paper name on GitHub
  as of 2026-11-16; settles with each paper's artifact appendix`.
- `unknown: the body of the OpenAI GPT-6 Cyber article and the three other openai.com index pages; the site returns
  HTTP 403 to scripted fetches, so those rows quote the RSS summary`.
- `unknown: whether the attention-mass explanation (AR-004, AR-005) holds on Claude, GPT-class and DeepSeek models at
  production context lengths; settles with a per-model retrieval sweep that reports attention mass on the evidence`.
- The registry records what was read in this session. It is not a survey of all 2026 work: `arXiv` was queried by
  topic and sorted by submission date, so a paper that uses none of the queried terms is absent.
