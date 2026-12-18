const vscode = require('vscode');
const path = require('node:path');
const fs = require('node:fs');
const Navigator = require('./navigator');
const { edit, readProject } = require('./project');
const execute = require('./runner');
const createSettings = require('./settings');

async function preview(file, type) {
    const uri = vscode.Uri.file(file);
    const tabs = vscode.window.tabGroups.all.flatMap(group => group.tabs);
    const existing = tabs.find(tab => tab.input?.uri?.fsPath === file);
    const column = existing?.group.viewColumn || vscode.ViewColumn.Two;
    if (existing && !existing.isDirty) await vscode.window.tabGroups.close(existing, true);
    await vscode.commands.executeCommand('vscode.openWith', uri, type, {
        viewColumn: column, preview: false
    });
}

exports.activate = context => {
    const tree = new Navigator();
    const settings = createSettings(context);
    const output = vscode.window.createOutputChannel('mac-hdl');
    const problems = vscode.languages.createDiagnosticCollection('mac-hdl');
    const bundled = context.asAbsolutePath('tools/hdl');
    const cli = fs.existsSync(bundled) ? bundled : context.asAbsolutePath('../tools/hdl');
    let busy = false;

    async function perform(root, id) {
        if (['settings', 'sources', 'bench', 'top', 'simulation-top', 'stop-time'].includes(id))
            return edit(root, id);
        const config = await readProject(root);
        if (config.buildDir !== undefined && (typeof config.buildDir !== 'string' ||
                !config.buildDir || config.buildDir.startsWith('.') || config.buildDir.includes('/')))
            throw new Error('Set buildDir in Project Settings to a single folder name, such as build.');
        const build = path.join(root, config.buildDir ?? 'build');
        if (path.dirname(build) !== root || fs.lstatSync(build, {throwIfNoEntry:false})?.isSymbolicLink())
            throw new Error('Choose a project subfolder for buildDir. Symbolic links are not supported.');
        const run = name => execute(cli, root, name, output, problems, settings.read());
        if (id === 'logs') {
            output.show();
            const file = path.join(build, 'run.log');
            if (fs.existsSync(file)) await vscode.window.showTextDocument(vscode.Uri.file(file));
            return;
        }
        if (['simulate', 'post-sim', 'open-rtl', 'open-synthesis'].includes(id)) {
            const rtl = ['simulate', 'open-rtl'].includes(id);
            const stage = rtl ? 'rtl' : 'synthesis';
            let simulate = !id.startsWith('open-');
            if (!simulate) {
                try { await run('check-' + stage); }
                catch (error) {
                    if (error instanceof vscode.CancellationError) throw error;
                    if (!/^(Missing|Stale) waveform:/.test(error.message)) throw error;
                    if (await vscode.window.showWarningMessage(error.message, 'Simulate') !== 'Simulate')
                        throw new vscode.CancellationError();
                    simulate = true;
                }
            }
            const stopTime = simulate && await run(rtl ? 'simulate' : 'post-sim');
            await preview(path.join(build, stage, stage + '.vcd'), 'surfer.waveformViewer');
            if (stopTime) return { status: 'Time limit · ' + stopTime };
            return;
        }
        if (['rtl-svg', 'synth-svg', 'report'].includes(id)) {
            const stage = id === 'rtl-svg' ? 'rtl' : 'synthesis';
            await run(stage === 'rtl' ? 'rtl' : 'synth');
            if (id === 'report')
                return vscode.window.showTextDocument(vscode.Uri.file(path.join(build, stage, 'utilization.txt')));
            return preview(path.join(build, stage, stage + '.svg'), 'imagePreview.previewEditor');
        }
        await run(id);
    }

    async function dispatch(id) {
        if (!id) id = (await vscode.window.showQuickPick(tree.actions))?.id;
        if (id === 'plugin-settings') return settings.open();
        if (busy) return vscode.window.showInformationMessage('A flow is already running.');
        const item = tree.actions.find(a => a.id === id);
        if (!item) return;
        const folders = vscode.workspace.workspaceFolders;
        if (!folders) return vscode.window.showErrorMessage('Open an HDL project folder first.');
        const folder = folders.length === 1 ? folders[0] : await vscode.window.showWorkspaceFolderPick();
        if (!folder || busy) return;
        busy = true;
        tree.status(item, 'Running');
        try {
            const dirty = vscode.workspace.textDocuments.filter(doc =>
                doc.isDirty && vscode.workspace.getWorkspaceFolder(doc.uri)?.uri.fsPath === folder.uri.fsPath);
            if (dirty.length) throw new Error(`Save ${path.basename(dirty[0].fileName)}` +
                (dirty.length > 1 ? ' and other modified files' : '') + ' before running the flow.');
            if (!['settings', 'sources', 'bench', 'top', 'simulation-top', 'stop-time', 'logs'].includes(id))
                problems.clear();
            const result = await perform(folder.uri.fsPath, id);
            tree.status(item, result?.status ?? 'Passed');
        } catch (error) {
            if (error instanceof vscode.CancellationError) {
                tree.status(item, 'Cancelled');
                return;
            }
            tree.status(item, 'Failed');
            output.appendLine(error.message);
            output.show(true);
            const actions = [];
            if (/hdl\.json|Project Settings/.test(error.message)) actions.push('Project Settings');
            if (/Plugin Settings|wall-clock timeout/.test(error.message)) actions.push('Plugin Settings');
            problems.forEach((_, entries) => {
                if (entries.length && !actions.includes('Show Problems')) actions.push('Show Problems');
            });
            vscode.window.showErrorMessage(item.label + ' — ' + error.message, ...actions)
                .then(choice => {
                    if (choice === 'Show Problems') return vscode.commands.executeCommand('workbench.actions.view.problems');
                    if (choice === 'Plugin Settings') settings.open();
                    if (choice === 'Project Settings') return dispatch('settings');
                });
        } finally {
            busy = false;
        }
    }

    context.subscriptions.push(output, problems, tree.events,
        vscode.window.registerTreeDataProvider('macHdl.navigator', tree),
        vscode.commands.registerCommand('macHdl.settings', settings.open),
        vscode.commands.registerCommand('macHdl.run', dispatch));
};
