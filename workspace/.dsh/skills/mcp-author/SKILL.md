---
name: mcp-author
description: "Write and register an MCP server for this workspace: a stdlib JSON-RPC server over stdio that exposes read-only tools to the agent, registered in opencode.jsonc. Use when the task is to give the agent a new data source (mail, tickets, chain RPC, a database view) without a vendor SDK, or to debug an MCP server that starts but whose tools never appear."
status: active
language: any
---

# MCP author

An MCP server is a process that speaks newline-delimited JSON-RPC on stdin/stdout.
No SDK is required; the protocol surface needed here is four methods.

## When this fires

- "connect this data source to the agent", "add an MCP tool for X".
- An MCP entry exists in `opencode.jsonc` but the tools do not show up.

## Protocol (minimum)

```python
# initialize  -> {"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{...}}
# tools/list  -> {"tools":[{"name":"x_status","description":"...","inputSchema":{...}}]}
# tools/call  -> {"content":[{"type":"text","text":"..."}],"isError":false}
# ping        -> {}
```

Rules that matter in practice:

1. One JSON object per line on stdout. Any log line printed to stdout corrupts the
   stream; log to stderr.
2. `tools/call` must return `isError: true` with a plain message on refusal, never
   raise. A traceback is not a tool result.
3. Ids are echoed, not regenerated. A null id is a notification, and a notification
   gets no response.
4. Credentials live in a file with mode 600 outside the repo; the config names the
   command, never the secret.

## Registration

```jsonc
"mcp": {
  "name": {
    "type": "local",
    "command": ["python3", "/root/SMART_CONTRACT_AUDIT/scripts/name_mcp.py"],
    "enabled": true
  }
}
```

Absolute path: the MCP host does not inherit the project cwd.

## Procedure

1. Write the server with a `<domain>_status` tool: one status tool, narrow
   read-only queries with a `limit`, no write tool unless the operator asks.
2. Self-test without the host:

   ```bash
   printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
     '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
     | python3 scripts/name_mcp.py
   ```

   Two responses, both `"jsonrpc":"2.0"`.
3. Add the entry to `opencode.jsonc`, restart the session, then call the tool. A
   config that is never called is not installed.
4. Record the receipt (server, mode read-only, test output) in `docs/`.

## Refusals

- No MCP tool that sends mail, moves funds, or writes to a target.
- No secret in the repo, in a prompt, or in a tool description.
- No wildcard tool ("query anything"); a tool with a fixed question is auditable.

## Sources

- `/root/SMART_CONTRACT_AUDIT/scripts/targets_mcp.py` (measured working server in
  this repo: `target_list`, `audit_runs`, `map_status`; the self-test above returns
  four responses including `isError: true` for an unknown tool).
- `opencode.jsonc` `mcp` block (measured registration shape: `type`, `command`,
  `enabled`; the existing entry is `context-mode`).

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
