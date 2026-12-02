---
name: plugin-author
description: "Add or change a tool, hook or command in this workspace's OpenCode plugin (harness-v2). Use when the task is to register a new agent-facing tool, gate a shell command, add a permission rule, add a slash command, or debug a plugin that loads but whose tool returns wrong paths or a Promise that never settles."
status: active
language: move
---

# Plugin author

The plugin is `/.opencode/plugins/harness-v2/index.ts`. It is loaded by OpenCode
at session start; a syntax error there removes every tool it registers.

## When this fires

- "add a tool", "make a command", "gate this shell command", "the tool returns `python3: can't open file '/root/...'`".
- A tool must be callable by an agent instead of a shell wrapper.

## Shape

```ts
import type { Plugin } from "@opencode/plugin"

export default Plugin.define({
  id: "workspace.name",
  async setup(ctx) {
    const root = () => ctx.location?.directory ?? process.cwd()
    await ctx.tool.transform((editor) => editor.add({
      name: "my_tool",
      description: "one sentence: what it answers, not what it does",
      input: { type: "object", properties: { run: { type: "string" } } },
      async execute(args) {
        const p = Bun.spawn(["python3", `${root()}/scripts/x.py`, args.run], { stdout: "pipe" })
        return `${await new Response(p.stdout).text()}\nexit=${await p.exited}`
      },
    }))
  },
})
```

## Rules

1. Resolve the project root from `ctx.location.directory`, never `process.cwd()` —
   the host process starts in `/root` and every relative path breaks.
2. One tool = one question. A tool that "runs the audit" cannot be graded; a tool
   that returns `rows/problems/exit` can.
3. Return the exit code in the text. A tool that hides a non-zero exit turns a
   refusal into a success.
4. Hooks fail **open** only for their own errors; the script they call fails
   closed. A hook that silently rewrites a command is worse than no hook.
5. `ctx.shell.hook("create.before")` sees the command string, not its effect. Parse
   hosts from the command and compare against the active run's `SCOPE.txt`; on a
   parse failure, continue rather than block the workspace.
6. Do not register a tool that duplicates an existing one. `grep -n "name:" index.ts`
   first; duplicate names make one unreachable.
7. After editing, the tool can only be verified by calling it in a new program.
   TypeScript compiling is not proof: a wrong `cwd` type compiles and fails at run.

## Procedure

1. `grep -n "editor.add" .opencode/plugins/harness-v2/index.ts | tail` to see the
   current tool list and naming style.
2. Add the smallest handler; keep the script logic in `scripts/`, not in TS.
3. Call the tool once with a valid input and once with an invalid input; record
   both outputs (the invalid one must end `exit=2` or `exit=1`).
4. If the tool is a gate, add it to the `AGENTS.md` command list so a later session
   finds it.

## Refusals

- Never write a tool that deletes data without an explicit `--confirm` and an
  operator request.
- Never add a tool that reads `known_issues.py`, `eval.py` or `truth.json` into a
  sandbox — that is judge leakage.
- Never edit the plugin to make a failing gate pass; fix the run, not the gate.

## Sources

- `/root/SMART_CONTRACT_AUDIT/.opencode/plugins/harness-v2/index.ts` (measured tool
  and hook surface: `ctx.tool.transform`, `ctx.shell.hook`, `ctx.permission.hook`,
  `ctx.command.transform`, `ctx.session.prompt`).
- Measured failure in this workspace: plugin tools returned
  `python3: can't open file '/root/scripts/coverage.py'` because `process.cwd()` was
  `/root`; the fix was `ctx.location.directory`.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
