/**
 * dsh-audit-preset — a composition bundle, not a tool host.
 *
 * Its whole content is cordis.patch.yml: one `@deepseek-ai/dsh-agent-preset` row named `audit`
 * (the shipped `standard` composition plus the workspace bundles) and the registry default that
 * selects it for a new session. This file exists so the package has an entry point; it registers
 * nothing, because the preset is loaded by the agent-preset registry from the patch.
 */

export const name = "audit-preset";
export const inject = [];

export function apply() {
    // No runtime surface: the patch carries the preset and the registry default.
}
