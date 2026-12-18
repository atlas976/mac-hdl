const fs = require('node:fs/promises');
const path = require('node:path');
const vscode = require('vscode');
const findTopLevels = require('./top-levels');

async function loadProject(file) {
    let source;
    try {
        source = await fs.readFile(file, 'utf8');
    } catch (error) {
        if (error.code !== 'ENOENT') throw error;
    }
    if (source?.trim()) return parseProject(source);

    const language = await vscode.window.showQuickPick(['vhdl', 'systemverilog'],
        { title: 'Create hdl.json' });
    if (language) return { language, top: 'top', sources: [] };
}

function parseProject(source) {
    let project;
    try {
        project = JSON.parse(source);
    } catch (error) {
        throw new Error('Invalid hdl.json. Open Project Settings to fix the JSON. ' + error.message);
    }
    if (!project || typeof project !== 'object' || Array.isArray(project))
        throw new Error('hdl.json must contain a JSON object. Open Project Settings.');
    return project;
}

async function readProject(root) {
    try {
        return parseProject(await fs.readFile(path.join(root, 'hdl.json'), 'utf8'));
    } catch (error) {
        if (error.code === 'ENOENT')
            throw new Error('Missing hdl.json. Open the project folder or use Project Settings to create it.');
        throw error;
    }
}

async function selectTop(project, target, root, simulation, addingSources = false) {
    const title = simulation ? 'Select Simulation Top' : 'Select Design Top';
    const candidates = await findTopLevels(root, project.language, target.sources || []);
    const current = project.language === 'vhdl' ? target.top?.toLowerCase() : target.top;
    if (addingSources && !simulation && candidates.some(candidate => candidate.name === current)) return true;

    if (!candidates.length) {
        vscode.window.showInformationMessage(
            simulation ? 'Add simulation sources containing a top-level entity or module.'
                : 'Add design sources containing a top-level entity or module.');
        // Allow package-only source sets to be added before their top-level source.
        return addingSources;
    }

    const selection = await vscode.window.showQuickPick(candidates.map(candidate => {
        const description = [
            candidate.isRoot ? 'Suggested top' : 'Instantiated unit',
            candidate.name === current ? 'Current' : ''
        ].filter(Boolean).join(' · ');
        return { label: candidate.name, description, detail: candidate.file, candidate };
    }), { title, placeHolder: 'Choose a declared entity or module', matchOnDetail: true });
    if (!selection) return false;
    target.top = selection.candidate.name;
    return true;
}

async function edit(root, action) {
    const file = path.join(root, 'hdl.json');
    if (action === 'settings') {
        // Open existing configurations directly, including JSON that needs correction.
        const existing = await fs.readFile(file, 'utf8').catch(error => {
            if (error.code !== 'ENOENT') throw error;
        });
        if (existing?.trim()) return vscode.window.showTextDocument(vscode.Uri.file(file));
    }
    const project = await loadProject(file);
    if (!project) return;

    if (action === 'stop-time') {
        if (!project.testbench) {
            throw new Error('Add simulation sources before setting the simulation time.');
        }
        const time = await vscode.window.showInputBox({
            title: 'Simulation time',
            prompt: 'Maximum simulated time for behavioral and functional netlist runs (default 100us)',
            value: String(project.testbench.stopTime ?? '100us'),
            validateInput: value => /^[1-9][0-9]*\s*(fs|ps|ns|us|ms)$/i.test(value.trim())
                ? null : 'Enter a positive duration such as 500ns or 2us.'
        });
        if (!time) return;
        project.testbench.stopTime = time.replace(/\s/g, '').toLowerCase();
    }

    if (action === 'top' || action === 'simulation-top') {
        const simulation = action === 'simulation-top';
        const target = simulation ? project.testbench : project;
        if (!target) {
            vscode.window.showInformationMessage('Add simulation sources first.');
            return;
        }
        if (!await selectTop(project, target, root, simulation)) return;
    }
    if (action === 'sources' || action === 'bench') {
        const files = await vscode.window.showOpenDialog({
            canSelectMany: true, defaultUri: vscode.Uri.file(root),
            filters: { HDL: project.language === 'vhdl' ? ['vhd', 'vhdl'] : ['sv', 'v'] }
        });
        if (!files) return;
        const simulation = action === 'bench';
        const target = simulation ? (project.testbench ??= { sources: [] }) : project;
        target.sources = [...new Set([...target.sources, ...files.map(f => path.relative(root, f.fsPath))])];
        if (!await selectTop(project, target, root, simulation, true)) return;
    }
    await fs.writeFile(file, JSON.stringify(project, null, 2) + '\n');
    await vscode.window.showTextDocument(vscode.Uri.file(file));
}

module.exports = { edit, readProject };
