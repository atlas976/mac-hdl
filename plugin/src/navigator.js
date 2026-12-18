const vscode = require('vscode');

const sections = {
    'Project Manager': [
        ['settings', 'Project Settings', 'settings-gear'],
        ['sources', 'Add Sources', 'new-file'],
        ['bench', 'Add Simulation Sources', 'beaker'],
        ['top', 'Set Design Top', 'symbol-module'],
        ['simulation-top', 'Set Simulation Top', 'symbol-module']
    ],
    'Simulation': [
        ['compile', 'Compile', 'tools'],
        ['stop-time', 'Set Simulation Time', 'watch'],
        ['simulate', 'Run Behavioral Simulation', 'play'],
        ['open-rtl', 'Open Simulation Waveforms', 'pulse']
    ],
    'RTL Analysis': [
        ['rtl', 'Run RTL Analysis', 'play'],
        ['rtl-svg', 'Open RTL Schematic', 'circuit-board'],
        ['lint', 'Run Linting', 'checklist']
    ],
    'Synthesis': [
        ['synth', 'Run Synthesis', 'play'],
        ['synth-svg', 'Open Synthesized Design', 'circuit-board'],
        ['report', 'Report Utilization', 'graph'],
        ['post-sim', 'Run Post-Synthesis Functional Simulation', 'play'],
        ['open-synthesis', 'Open Post-Synthesis Waveforms', 'pulse']
    ],
    'Utilities': [
        ['plugin-settings', 'Plugin Settings', 'settings-gear'],
        ['logs', 'Open Logs', 'output'],
        ['clean', 'Clean Build', 'trash']
    ]
};

class Navigator {
    constructor() {
        this.events = new vscode.EventEmitter();
        this.onDidChangeTreeData = this.events.event;
        this.groups = Object.keys(sections).map(label =>
            new vscode.TreeItem(label, vscode.TreeItemCollapsibleState.Expanded));
        this.actions = Object.values(sections).flat().map(([id, label, icon]) => {
            const item = new vscode.TreeItem(label);
            item.id = id;
            if (id === 'post-sim') {
                item.tooltip = 'Simulate the generic Yosys netlist without FPGA-specific timing delays.';
            }
            item.iconPath = new vscode.ThemeIcon(icon);
            item.command = { command: 'macHdl.run', title: label, arguments: [id] };
            return item;
        });
    }

    getTreeItem(item) { return item; }

    getChildren(group) {
        if (!group) return this.groups;
        return (sections[group.label] || []).map(([id]) => this.actions.find(a => a.id === id));
    }

    status(item, state) {
        item.description = state;
        this.events.fire(item);
    }
}

module.exports = Navigator;
