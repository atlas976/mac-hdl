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
