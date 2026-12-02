# Report format and identifiers (CVE / CWE / CVSS)

## Identifiers

Every finding carries standard identifiers so it can be compared and triaged outside this workspace.

- **CWE is required.** One or more weakness ids (`CWE-<number>`). Put them in `report.json` as `cwe`
  (a string or a list).
- **CVSS is required.** A CVSS v3 vector (`CVSS:3.1/AV:N/...`) or a numeric score, in `report.json`
  as `cvss`.
- **CVE is optional.** Add `cve` only when a real CVE id is known; never invent one for an unreported
  finding.

Rules:

- `report_generator.py` renders the three fields in the report header and rejects a malformed CWE or
  CVSS (fail closed, like an invalid category).
- A missing CWE or CVSS is a gap, not a pass: state it in the run handoff.
- The base data is `solodit.db`, which carries Solodit tags and impact, not CWE/CVSS. The tag-to-CWE
  bridge is `docs/cwe-map.json` (`python3 scripts/cwe_map.py --tag "<Solodit tag>"`); ground the CWE in
  the finding's own mechanism, not the tag alone.
- The hacken severity formula stays the workspace's own ranking; CVE/CWE/CVSS are the external-facing
  identifiers and must not replace it.

## Format (Immunefi)

```
# [SEVERITY] Title

**Report severity:** HIGH
**Category:** <from 38 valid categories>
**Target:** <address or URL>
**Target path:** <GitHub URL to specific contract>
**Impact:** <concrete impacts>
**CWE:** CWE-<number>
**CVSS:** CVSS:3.1/<vector>
**CVE:** <CVE-id, optional>
**Receipt:** `hash`

## Summary
## Root Cause
## Vulnerability Details
## Impact
## Proof of Concept
## Output
## Recommended Mitigation
## References
```

## Generation

Prepare `report.json`, then:

```bash
python ./scripts/report_generator.py --report report.json --poc poc.sol --poc-output output.txt
python ./scripts/audit_brain.py validate --report report.json --evidence evidence.json --target-root <target-repo>
python ./scripts/audit_brain.py verify-receipt --report report.json
```

`report.md` is never hand-written. Package location and PoC code rules: `docs/FINDING-PACKAGE.md`;
the evidence bar: `docs/POC-EVIDENCE.md`.
