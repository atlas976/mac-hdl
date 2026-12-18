const vscode = require('vscode');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

async function check() {
    const extension = vscode.extensions.getExtension('atlas976.mac-hdl');
    await extension.activate();
    const run = action => vscode.commands.executeCommand('macHdl.run', action);
    const root = vscode.workspace.workspaceFolders[0].uri.fsPath;
    assert.ok(fs.existsSync(path.join(root, ".mac-hdl-test")));
    await vscode.commands.executeCommand('macHdl.navigator.focus');
    const manifest = path.join(root, 'hdl.json');
    const config = JSON.parse(fs.readFileSync(manifest, 'utf8'));
    const wrapper = path.join(root, 'wrapper.vhd');
    fs.writeFileSync(wrapper, `entity wrapper is end entity;
architecture structural of wrapper is
begin
    stimulus: entity work.tb;
end architecture;`);
    fs.writeFileSync(manifest, JSON.stringify({
        ...config,
        top: 'invalid_design',
        testbench: { top: 'tb', sources: [...config.testbench.sources, 'wrapper.vhd'] }
    }));
    async function selectSuggested(action) {
        const pending = run(action);
        await new Promise(resolve => setTimeout(resolve, 750));
        await vscode.commands.executeCommand('workbench.action.acceptSelectedQuickOpenItem');
        let timer;
        try {
            await Promise.race([pending, new Promise((_, reject) => {
                timer = setTimeout(() => reject(new Error('Top picker did not finish: ' + action)), 5000);
            })]);
        } finally {
            clearTimeout(timer);
        }
    }
    await selectSuggested('top');
    assert.equal(JSON.parse(fs.readFileSync(manifest, 'utf8')).top, 'counter');
    await selectSuggested('simulation-top');
    assert.equal(JSON.parse(fs.readFileSync(manifest, 'utf8')).testbench.top, 'wrapper');
    fs.writeFileSync(manifest, JSON.stringify(config));
    await run('rtl-svg');
    await run('synth-svg');
    for (const stage of ['rtl', 'synthesis']) {
        assert.ok(vscode.window.tabGroups.all.some(group => group.tabs.some(tab =>
            tab.input?.uri?.fsPath.endsWith('/' + stage + '.svg') &&
            tab.input.viewType === 'imagePreview.previewEditor')));
    }
    await run('simulate');
    await run('post-sim');
    await run('simulate');
    await run('open-rtl');
    for (const stage of ['rtl', 'synthesis']) {
        const tab = vscode.window.tabGroups.all.flatMap(group => group.tabs)
            .find(tab => tab.input?.uri?.fsPath.endsWith('/' + stage + '.vcd'));
        assert.ok(tab, stage);
        assert.equal(tab.input.viewType, 'surfer.waveformViewer');
        assert.equal(tab.isPreview, false);
    }
    const source = path.join(root, 'tb.vhd');
    fs.writeFileSync(source, 'invalid vhdl');
    await run('compile');
    const diagnostics = () => vscode.languages.getDiagnostics(vscode.Uri.file(source));
    for (let i = 0; i < 20 && !diagnostics().length; i++)
        await new Promise(resolve => setTimeout(resolve, 100));
    assert.equal(diagnostics()[0]?.source, 'mac-hdl',
        JSON.stringify(vscode.languages.getDiagnostics().map(([uri]) => uri.fsPath)));
    assert.equal(diagnostics()[0].range.start.line, 0);
    await run('clean');
    assert.ok(!fs.existsSync(path.join(root, 'build/rtl/rtl.vcd')));
    fs.writeFileSync(path.join(root, ".passed"), "ok");
};

exports.run = async () => {
    try {
        await check();
    } catch (error) {
        const root = vscode.workspace.workspaceFolders[0].uri.fsPath;
        const tabs = vscode.window.tabGroups.all.flatMap(g => g.tabs.map(t => [t.label, t.input?.viewType]));
        fs.writeFileSync(path.join(root, '.error'), error.stack + '\n' + JSON.stringify(tabs));
        throw error;
    }
};
