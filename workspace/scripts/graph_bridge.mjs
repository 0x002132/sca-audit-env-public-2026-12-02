#!/usr/bin/env node
/**
 * graph_bridge.mjs — Parse Solidity → feed System A graph tools.
 * Called by bridge_a.py. One-shot JSON I/O.
 *
 * Usage: node graph_bridge.mjs <tool_name> '<json_input>'
 * Tools: data_flow, value_flow, storage_graph, call_graph, cfg
 */
import { readFileSync } from 'fs';
import { analyzeDataFlowForContracts } from '../dist/smartcontract-audit/graph/data-flow.js';
import { analyzeValueFlowForContracts } from '../dist/smartcontract-audit/graph/value-flow.js';
import { analyzeStorage } from '../dist/smartcontract-audit/graph/storage-graph.js';
import { analyzeCalls } from '../dist/smartcontract-audit/graph/call-graph.js';
import { buildCfgsForSource } from '../dist/smartcontract-audit/graph/cfg.js';

// ── Minimal Solidity parser → System A contract format ──
function parseSolidity(source) {
    const contracts = [];
    const contractRe = /(?:abstract\s+)?contract\s+(\w+)(?:\s+is\s+[^{]+)?\s*\{/g;
    let cm;
    while ((cm = contractRe.exec(source)) !== null) {
        const name = cm[1];
        const start = cm.index + cm[0].length;
        // Find matching closing brace
        let depth = 1, end = start;
        for (let i = start; i < source.length && depth > 0; i++) {
            if (source[i] === '{') depth++;
            if (source[i] === '}') depth--;
            if (depth === 0) { end = i; break; }
        }
        const body = source.slice(start, end);

        // State variables
        const stateVars = [];
        const varRe = /^\s*(?:uint\d*|int\d*|bool|address|bytes\d*|string|mapping\s*\([^)]+\)|mapping\s*\[[^\]]+\])\s+(?:public\s+|private\s+|internal\s+)?(\w+)\s*(?:=[^;]+)?;/gm;
        let vm;
        while ((vm = varRe.exec(body)) !== null) {
            stateVars.push({ name: vm[1] });
        }

        // Functions
        const functions = [];
        const fnRe = /function\s+(\w+)\s*\(([^)]*)\)\s*([^{}]*)\{/g;
        let fm;
        while ((fm = fnRe.exec(body)) !== null) {
            const fname = fm[1];
            const paramsStr = fm[2].trim();
            const modifiers = fm[3].trim();
            const fnStart = fm.index + fm[0].length;
            let fdepth = 1, fnEnd = fnStart;
            for (let i = fnStart; i < body.length && fdepth > 0; i++) {
                if (body[i] === '{') fdepth++;
                if (body[i] === '}') fdepth--;
                if (fdepth === 0) { fnEnd = i; break; }
            }
            const fnBody = body.slice(fnStart, fnEnd);

            // Parse params
            const params = paramsStr.split(',').map(p => {
                const parts = p.trim().split(/\s+/);
                return { name: parts[parts.length - 1] || '', type: parts[0] || '' };
            }).filter(p => p.name);

            // Parse statements (line by line)
            const fnLineStart = source.slice(0, cm.index + start + fm.index).split('\n').length;
            const statements = fnBody.split('\n').map((text, idx) => ({
                text: text.trim(),
                line: fnLineStart + idx,
            })).filter(s => s.text.length > 0);

            functions.push({
                name: fname,
                params,
                statements,
                visibility: modifiers.includes('external') ? 'external' :
                           modifiers.includes('public') ? 'public' :
                           modifiers.includes('private') ? 'private' : 'internal',
                stateMutability: modifiers.includes('view') ? 'view' :
                                modifiers.includes('pure') ? 'pure' : 'nonpayable',
                modifiers: modifiers.split(/\s+/).filter(m => m && !['public','private','internal','external','view','pure','payable','virtual','override'].includes(m)),
            });
        }

        // Modifiers
        const modifiers = [];
        const modRe = /modifier\s+(\w+)\s*(?:\([^)]*\))?\s*\{/g;
        let mm;
        while ((mm = modRe.exec(body)) !== null) {
            const modStart = mm.index + mm[0].length;
            let mdepth = 1, modEnd = modStart;
            for (let i = modStart; i < body.length && mdepth > 0; i++) {
                if (body[i] === '{') mdepth++;
                if (body[i] === '}') mdepth--;
                if (mdepth === 0) { modEnd = i; break; }
            }
            const modBody = body.slice(modStart, modEnd);
            const modLineStart = source.slice(0, cm.index + start + mm.index).split('\n').length;
            modifiers.push({
                name: mm[1],
                params: [],
                statements: modBody.split('\n').map((text, idx) => ({
                    text: text.trim(),
                    line: modLineStart + idx,
                })).filter(s => s.text.length > 0),
            });
        }

        contracts.push({ name, parents: [], stateVars, functions, modifiers });
    }
    return contracts;
}

// ── Function-aware storage analysis (enhanced) ──
function analyzeStorageWithFunctions(contracts) {
    const edges = [];
    for (const c of contracts) {
        for (const fn of c.functions) {
            for (const stmt of fn.statements) {
                // Detect writes: `variable = ...`, `variable += ...`, `variable[...] = ...`
                const writeMatch = stmt.text.match(/\b(\w+)\s*(?:\[[^\]]*\])?\s*(?:\+=|-=|\*=|\/=|%=|=)[^=]/);
                if (writeMatch) {
                    edges.push({
                        edge_type: 'storage_access',
                        src_contract: c.name,
                        src_function: fn.name,
                        variable: writeMatch[1],
                        mode: 'write',
                        line: stmt.line,
                        detail: stmt.text.slice(0, 200),
                    });
                }
                // Detect reads: `variable[...]` or function calls on variables
                const readMatches = stmt.text.match(/\b(\w+)\[/g);
                if (readMatches) {
                    for (const rm of readMatches) {
                        const varName = rm.replace('[', '').trim();
                        if (varName && !writeMatch) {
                            edges.push({
                                edge_type: 'storage_access',
                                src_contract: c.name,
                                src_function: fn.name,
                                variable: varName,
                                mode: 'read',
                                line: stmt.line,
                                detail: stmt.text.slice(0, 200),
                            });
                        }
                    }
                }
            }
        }
    }
    return edges;
}

// ── Call graph extraction (function → function) ──
function extractCallGraph(contracts) {
    const edges = [];
    const knownFunctions = new Set();
    for (const c of contracts) {
        for (const fn of c.functions) {
            knownFunctions.add(fn.name);
        }
    }

    for (const c of contracts) {
        for (const fn of c.functions) {
            for (const stmt of fn.statements) {
                // Find function calls: `functionName(` or `Contract.functionName(`
                const callMatches = stmt.text.matchAll(/\b(\w+)\s*\(/g);
                for (const cm of callMatches) {
                    const called = cm[1];
                    // Skip language built-ins and control flow
                    if (['require', 'assert', 'revert', 'emit', 'return', 'if', 'else', 'for', 'while', 'new', 'delete', 'type'].includes(called)) continue;
                    if (called === fn.name) continue; // self-recursion
                    if (knownFunctions.has(called)) {
                        edges.push({
                            edge_type: 'call',
                            src_contract: c.name,
                            src_function: fn.name,
                            dst_contract: c.name,
                            dst_function: called,
                            line: stmt.line,
                            detail: stmt.text.slice(0, 200),
                        });
                    }
                }
            }
        }
    }
    return edges;
}

// ── Path tracing (execution paths) ──
function tracePaths(contracts) {
    const paths = [];
    for (const c of contracts) {
        for (const fn of c.functions) {
            // Build path: entry → sequence of state changes
            const path = {
                contract: c.name,
                function: fn.name,
                visibility: fn.visibility,
                entry_line: fn.statements.length > 0 ? fn.statements[0].line : 0,
                steps: [],
                state_writes: [],
                state_reads: [],
                external_calls: [],
            };

            for (const stmt of fn.statements) {
                // Detect state writes
                const writeMatch = stmt.text.match(/\b(\w+)\s*(?:\[[^\]]*\])?\s*(?:\+=|-=|\*=|\/=|%=|=)[^=]/);
                if (writeMatch) {
                    path.state_writes.push({ variable: writeMatch[1], line: stmt.line });
                    path.steps.push({ type: 'write', target: writeMatch[1], line: stmt.line });
                }

                // Detect external calls
                const extCall = stmt.text.match(/\b(\w+)\.(\w+)\s*\(/);
                if (extCall && !['require', 'assert', 'revert', 'emit'].includes(extCall[1])) {
                    path.external_calls.push({ target: extCall[1], method: extCall[2], line: stmt.line });
                    path.steps.push({ type: 'external_call', target: extCall[1], method: extCall[2], line: stmt.line });
                }

                // Detect returns
                if (stmt.text.trim().startsWith('return')) {
                    path.steps.push({ type: 'return', line: stmt.line, detail: stmt.text.slice(0, 100) });
                }
            }

            if (path.steps.length > 0) {
                paths.push(path);
            }
        }
    }
    return paths;
}

// ── Main ──
const tool = process.argv[2];
const input = JSON.parse(process.argv[3] || '{}');
const source = input.source || readFileSync(input.file || '/dev/stdin', 'utf-8');

const contracts = parseSolidity(source);

let result;
switch (tool) {
    case 'data_flow':
        result = analyzeDataFlowForContracts(contracts);
        break;
    case 'value_flow':
        result = analyzeValueFlowForContracts(contracts);
        break;
    case 'storage_graph':
        result = analyzeStorage(contracts);
        break;
    case 'call_graph':
        result = analyzeCalls({ contracts });
        break;
    case 'cfg':
        result = buildCfgsForSource(source);
        break;
    case 'storage_functions':
        result = analyzeStorageWithFunctions(contracts);
        break;
    case 'call_graph_extract':
        result = extractCallGraph(contracts);
        break;
    case 'paths':
        result = tracePaths(contracts);
        break;
    case 'full_graph':
        result = {
            storage: analyzeStorageWithFunctions(contracts),
            calls: extractCallGraph(contracts),
            paths: tracePaths(contracts),
        };
        break;
    default:
        result = { error: `Unknown tool: ${tool}`, available: ['data_flow','value_flow','storage_graph','call_graph','cfg','storage_functions','call_graph_extract','paths','full_graph'] };
}

process.stdout.write(JSON.stringify({ ok: true, tool, contracts: contracts.length, result }, null, 2));
