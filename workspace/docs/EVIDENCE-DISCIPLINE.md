# Evidence discipline

- Separate **observation** (tool output, file line, command result) from **inference** (what you
  conclude) and **unknown** (what no tool has verified).
- Every claim cites a `file:line`, an Evidence ID, or an exact command output.
- A bounded negative search is reported as "not observed in this scope", never as proof of absence or
  novelty.
- A user-reported defect is a lead. Classify it `confirmed`, `refuted`, `not_reproduced`, or
  `unresolved` with exact evidence.
- A tool result without the `(build <sha1-12>)` marker means the session runs older code; one
  `plugin_manager` operation reloads a linked plugin.
- Before re-running a build, test or codegen for the same project, delete that project's previous
  artefacts (`out`, `cache`, `dist`, `build`, `target`, `node_modules/.cache`, `_poc/**/output.txt`):
  a stale artefact reports the last run, not this one. Never delete inside `targets/` source,
  `audits/` evidence or `.state/`.
