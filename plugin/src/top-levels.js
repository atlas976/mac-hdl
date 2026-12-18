const fs = require('node:fs/promises');
const path = require('node:path');

const identifier = /^[a-zA-Z_][a-zA-Z0-9_]*$/;

function vhdlUnits(source) {
    const code = source.replace(/"(?:[^"]|"")*"|--[^\r\n]*/g, ' ');
    const declarations = [...code.matchAll(/\bentity\s+([a-zA-Z_]\w*)\s+is\b/gi)]
        .map(match => match[1].toLowerCase());
    const references = new Set();

    for (const match of code.matchAll(/\b\w+\s*:\s*entity\s+(?:\w+\s*\.\s*)?([a-zA-Z_]\w*)/gi))
        references.add(match[1].toLowerCase());

    // Component instantiations with a generic/port map or an explicit component keyword.
    for (const match of code.matchAll(/\b\w+\s*:\s*(?:component\s+([a-zA-Z_]\w*)\b|([a-zA-Z_]\w*)\s+(?:generic|port)\s+map\b)/gi))
        references.add((match[1] || match[2]).toLowerCase());

    return { declarations, references };
}

function systemVerilogUnits(source) {
    const code = source.replace(/"(?:\\.|[^"\\])*"|\/\/[^\r\n]*|\/\*[\s\S]*?\*\//g, ' ');
    const declarations = [...code.matchAll(/\bmodule\s+(?:(?:automatic|static)\s+)?([a-zA-Z_]\w*)\b/g)]
        .map(match => match[1]);
    const tokens = code.match(/[a-zA-Z_]\w*|[^\s]/g) || [];
    const references = new Set();

    // A module instance has a type, optional parameter overrides, an instance name and ports.
    // Balance parentheses to handle parameter expressions containing function calls.
    for (let i = 0; i < tokens.length; i++) {
        if (!identifier.test(tokens[i])) continue;
        let next = i + 1;
        if (tokens[next] === '#' && tokens[next + 1] === '(') {
            let depth = 1;
            next += 2;
            while (next < tokens.length && depth) {
                if (tokens[next] === '(') depth++;
                if (tokens[next] === ')') depth--;
                next++;
            }
        }
        if (identifier.test(tokens[next] || '') && tokens[next + 1] === '(')
            references.add(tokens[i]);
    }

    return { declarations, references };
}

async function findTopLevels(root, language, files) {
    const vhdl = language === 'vhdl';
    const extension = vhdl ? /\.(vhd|vhdl)$/i : /\.(sv|v)$/i;
    const units = new Map();
    const references = new Set();

    for (const file of files) {
        if (!extension.test(file)) continue;
        const source = await fs.readFile(path.resolve(root, file), 'utf8');
        const result = vhdl ? vhdlUnits(source) : systemVerilogUnits(source);
        for (const name of result.declarations) {
            if (!units.has(name)) units.set(name, { name, file });
        }
        for (const name of result.references) references.add(name);
    }

    return [...units.values()].map(unit => ({
        ...unit, isRoot: !references.has(unit.name)
    })).sort((a, b) => Number(b.isRoot) - Number(a.isRoot) || a.name.localeCompare(b.name));
}

module.exports = findTopLevels;
