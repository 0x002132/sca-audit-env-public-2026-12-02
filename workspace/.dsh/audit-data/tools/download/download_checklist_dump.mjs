#!/usr/bin/env node
// Dump the Solodit audit checklist to _raw/checklist.json.
// Node can evaluate the devalue/uneval payload directly, which avoids
// re-implementing the parser; bigint ids are stringified for JSON safety.

import { writeFileSync } from "node:fs";

const ORIGIN = "https://solodit.cyfrin.io";
const URL_ = ORIGIN + "/api/trpc/checkListRouter.getCheckTree,trialRouter.get?batch=1&input=" +
  encodeURIComponent(JSON.stringify({ "0": "-1", "1": "-1" }));

const res = await fetch(URL_, {
  headers: { Origin: ORIGIN, Referer: ORIGIN + "/", accept: "application/json" },
});
if (res.status !== 200) {
  console.error("HTTP", res.status);
  process.exit(1);
}
const env = await res.json();
const payload = (0, eval)("(" + env[0].result.data + ")");
const safe = JSON.parse(JSON.stringify(payload, (k, v) => (typeof v === "bigint" ? v.toString() : v)));

writeFileSync("_raw/checklist.json", JSON.stringify(safe, null, 1));

let nodes = 0, leaves = 0;
const walk = (a) => {
  for (const n of a || []) {
    nodes++;
    if (n.is_leaf) leaves++;
    walk(n.other_checklists_checkitem);
  }
};
walk(safe.checkTreeItems);
console.log(`checklist dumped: ${nodes} nodes, ${leaves} leaf checks -> _raw/checklist.json`);
