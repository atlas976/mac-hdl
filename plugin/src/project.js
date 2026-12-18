const fs = require('node:fs/promises');
const path = require('node:path');
const vscode = require('vscode');

async function edit(root, action) {
    const file = path.join(root, 'hdl.json');
    if (action === 'settings' && require('node:fs').existsSync(file))
        return vscode.window.showTextDocument(vscode.Uri.file(file));
    let project;
    try {
        project = JSON.parse(await fs.readFile(file, 'utf8'));
    } catch (error) {
        if (error.code !== 'ENOENT') throw error;
        const language = await vscode.window.showQuickPick(['vhdl', 'systemverilog'],
            { title: 'Create hdl.json' });
        if (!language) return;
        project = { language, top: 'top', sources: [] };
    }
    if (action === 'top') {
        const name = await vscode.window.showInputBox({
            title: 'Design top', value: project.top,
            validateInput: s => /^[A-Za-z_][A-Za-z0-9_]*$/.test(s) ? null : 'Enter an HDL identifier'
        });
        if (!name) return;
        project.top = name;
    }
    if (action === 'sources' || action === 'bench') {
        const files = await vscode.window.showOpenDialog({
            canSelectMany: true, defaultUri: vscode.Uri.file(root),
            filters: { HDL: project.language === 'vhdl' ? ['vhd', 'vhdl'] : ['sv', 'v'] }
        });
        if (!files) return;
        let target = project;
        if (action === 'bench') {
            const top = await vscode.window.showInputBox({
                title: 'Testbench top', value: project.testbench?.top || 'tb'
            });
            if (!top) return;
            target = project.testbench ??= { sources: [] };
            target.top = top;
        }
        target.sources = [...new Set([...target.sources, ...files.map(f => path.relative(root, f.fsPath))])];
    }
    await fs.writeFile(file, JSON.stringify(project, null, 2) + '\n');
    await vscode.window.showTextDocument(vscode.Uri.file(file));
}

module.exports = edit;
