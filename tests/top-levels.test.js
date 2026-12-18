const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const findTopLevels = require('../plugin/src/top-levels');

async function project(t, files) {
    const root = await fs.mkdtemp(path.join(os.tmpdir(), 'mac-hdl-tops-'));
    t.after(() => fs.rm(root, { recursive: true, force: true }));
    for (const [file, source] of Object.entries(files))
        await fs.writeFile(path.join(root, file), source);
    return root;
}

test('VHDL ranks the testbench wrapper above its instantiated stimulus entity', async t => {
    const root = await project(t, {
        'stimulus.vhd': 'entity RAM_tb is end entity;',
        'wrapper.vhd': `-- entity fake is
            entity RAM_tle is end entity;
            architecture structural of RAM_tle is begin
                tb: entity work.RAM_tb(behavioral);
                uut: entity work.RAM;
            end architecture;`,
        'ram.vhd': 'entity RAM is end entity;',
        'package.vhd': 'package widths is end package;'
    });
    const design = await findTopLevels(root, 'vhdl', ['ram.vhd', 'package.vhd']);
    assert.deepEqual(design.map(unit => unit.name), ['ram']);
    const simulation = await findTopLevels(root, 'vhdl', ['stimulus.vhd', 'wrapper.vhd']);
    assert.deepEqual(simulation.map(unit => [unit.name, unit.isRoot]), [
        ['ram_tle', true], ['ram_tb', false]
    ]);
});

test('VHDL recognizes component instantiation and case-insensitive unit names', async t => {
    const root = await project(t, {
        'design.vhd': `entity A is end;
            architecture rtl of A is begin
                u: component B port map (clk => clk);
            end;
            entity B is end;
            entity C is end;`
    });
    const candidates = await findTopLevels(root, 'vhdl', ['design.vhd']);
    assert.deepEqual(candidates.map(unit => [unit.name, unit.isRoot]), [
        ['a', true], ['c', true], ['b', false]
    ]);
});

test('SystemVerilog preserves case and recognizes parameterized instances', async t => {
    const root = await project(t, {
        'design.sv': `/* module Fake; */
            module Top;
                Leaf #(.WIDTH($clog2(16))) dut();
            endmodule
            module Leaf #(parameter WIDTH=4) (); endmodule
            module leaf; endmodule`
    });
    const candidates = await findTopLevels(root, 'systemverilog', ['design.sv']);
    assert.deepEqual(new Set(candidates.filter(unit => unit.isRoot).map(unit => unit.name)),
        new Set(['Top', 'leaf']));
    assert.equal(candidates.at(-1).name, 'Leaf');
});
