#!/usr/bin/env node
process.env.SCA_RUNNER = process.env.SCA_RUNNER || "antigravity";
await import("/root/SMART_CONTRACT_AUDIT/bin/sca-stage.mjs");
