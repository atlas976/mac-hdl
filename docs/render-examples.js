// Run rtl, simulate and post-sim in each example first. This renderer only
// handles the VCD formats and top-level signals used in the two README examples.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { tmpdir } = require('node:os');
const { pathToFileURL } = require('node:url');

function trace(file, names) {
    const data = fs.readFileSync(file, 'utf8');
    const unit = data.match(/\$timescale\s+1\s*(fs|ns)\s/)[1];
    const signals = names.map(name => {
        const id = data.match(new RegExp('\\$var\\s+\\w+\\s+\\d+\\s+(\\S+)\\s+' + name + '\\b'))[1];
        return { name, id, changes: [] };
    });
    let time = 0;
    for (const line of data.split('\n')) {
        if (line.startsWith('#')) time = Number(line.slice(1)) / (unit === 'fs' ? 1000000 : 1);
        const change = line.match(/^(?:b([01UX]+) |([01UX]))(\S+)$/);
        if (!change) continue;
        const signal = signals.find(s => s.id === change[3]);
        if (signal) signal.changes.push([time, change[1] || change[2]]);
    }
    return { end: time, rows: signals.map(({ name, changes }) => ({ name, changes })) };
}

function draw({ end, rows }, step, outputs) {
    const width = 1000, height = 60 + rows.length * 48;
    const x = t => Math.round(124 + t * 840 / end);
    const svg = [
        `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">`,
        '<rect width="100%" height="100%" fill="#101925" rx="8"/>',
        '<g font-family="ui-monospace,Menlo,monospace" font-size="16" fill="#b9c9de">',
        '<text x="20" y="28">Time (ns)</text>'
    ];
    for (let t = 0; t <= end; t += step) {
        svg.push(`<text x="${x(t)}" y="28" text-anchor="middle">${t}</text>`,
            `<path d="M${x(t)} 38V${height-16}" stroke="#344558" stroke-dasharray="3 4"/>`);
    }
    rows.forEach(({ name, changes }, index) => {
        const color = outputs.includes(name) ? '#62e4b7' : '#89bdff';
        const y = 65 + index * 48;
        svg.push(`<text x="20" y="${y+5}" fill="${color}">${name === 'count' ? 'count[3:0]' : name}</text>`);
        const parts = [];
        for (const [i, [time, bits]] of changes.entries()) {
            const start = x(time), finish = x(changes[i+1]?.[0] ?? end);
            if (bits.length === 1) {
                parts.push(`${i ? 'V' : 'M'+start+' '}${y+(bits === '1' ? -11 : 11)}H${finish}`);
            } else {
                const value = /^[01]+$/.test(bits) ? parseInt(bits, 2).toString(16).toUpperCase() : 'U';
                parts.push(`M${start} ${y}l4 -13H${finish-4}l4 13 -4 13H${start+4}Z`);
                svg.push(`<text x="${(start+finish)/2}" y="${y+5}" text-anchor="middle" fill="#edf6ff">${value}</text>`);
            }
        }
        svg.push(`<path d="${parts.join(' ')}" fill="none" stroke="${color}" stroke-width="2"/>`);
    });
    return [...svg, '</g></svg>', ''].join('\n');
}

// VS Code rejects inline SVG images in extension READMEs. Chrome is only
// needed to regenerate these previews, never for setup or simulation.
function preview(name, svg) {
    const [, w, h] = svg.match(/viewBox="0[.0]* 0[.0]* ([\d.]+) ([\d.]+)"/);
    const width = 1000, height = Math.ceil(width * Number(h) / Number(w));
    const dir = fs.mkdtempSync(path.join(tmpdir(), 'mac-hdl-preview-'));
    try {
        const html = path.join(dir, 'preview.html');
        const data = Buffer.from(svg).toString('base64');
        fs.writeFileSync(html, `<!doctype html><body style="margin:0"><img width="${width}" src="data:image/svg+xml;base64,${data}">`);
        const screenshot = path.join(dir, 'preview.png');
        const result = spawnSync(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', [
            '--headless', '--disable-background-networking', '--no-first-run', '--hide-scrollbars',
            '--disable-gpu', '--disable-gpu-vsync', '--disable-extensions', '--no-default-browser-check',
            '--run-all-compositor-stages-before-draw', '--virtual-time-budget=1000',
            '--user-data-dir=' + dir, '--force-device-scale-factor=1', `--window-size=${width},${height}`,
            '--screenshot=' + screenshot, pathToFileURL(html).href
        ], { timeout: 6000, stdio: 'ignore' });
        // Chrome can linger on shutdown after writing the screenshot on a headless Mac.
        if (!fs.existsSync(screenshot)) throw result.error || new Error('No screenshot for ' + name);
        const png = fs.readFileSync(screenshot);
        assert.equal(png.readUInt32BE(16), width);
        assert.equal(png.readUInt32BE(20), height);
        assert.equal(png.toString('ascii', png.length - 8, png.length - 4), 'IEND');
        fs.writeFileSync(path.join(__dirname, name + '.png'), png);
    } finally {
        fs.rmSync(dir, { recursive: true, force: true, maxRetries: 3 });
    }
}

function render(language, inputs, outputs, step) {
    const build = path.join(__dirname, '../examples', language, 'build');
    const signals = [...inputs, ...outputs];
    const rtl = trace(path.join(build, 'rtl/rtl.vcd'), signals);
    assert.deepEqual(trace(path.join(build, 'synthesis/synthesis.vcd'), signals), rtl);
    preview(language + '-wave', draw(rtl, step, outputs));
    for (const stage of ['rtl', 'synthesis']) {
        const graph = fs.readFileSync(path.join(build, stage, stage + '.svg'), 'utf8');
        assert.doesNotMatch(graph, /\/Users\/|\/private\/|\/var\/|xlink:href/);
        if (stage === 'rtl') preview(language + '-rtl', graph);
        else fs.writeFileSync(path.join(__dirname, language + '-synthesis.svg'), graph);
    }
}

render('vhdl', ['clk', 'reset'], ['count'], 20);
render('verilog', ['a', 'b', 'cin'], ['sum', 'cout'], 10);
