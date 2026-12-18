const vscode = require('vscode');
const fs = require('node:fs');
const { randomBytes } = require('node:crypto');

const key = 'simulationLimits';
const defaults = { seconds: 60, mb: 500 };

function valid(value) {
    return Number.isInteger(value) && value > 0 && value <= 2147483647;
}

module.exports = function createSettings(context) {
    let panel;

    function read() {
        const saved = context.globalState.get(key);
        return valid(saved?.seconds) && valid(saved?.mb) ? saved : defaults;
    }

    async function apply(message) {
        if (message?.action === 'reset') {
            await context.globalState.update(key, undefined);
            return 'Defaults restored.';
        }
        if (message?.action !== 'save' || !valid(message.seconds) || !valid(message.mb))
            throw new Error('Enter positive whole numbers up to 2147483647.');
        const { seconds, mb } = message;
        const current = read();
        if (seconds > Math.max(defaults.seconds, current.seconds) || mb > Math.max(defaults.mb, current.mb)) {
            const answer = await vscode.window.showWarningMessage(
                'Raise simulation limits for all projects?', {
                    modal: true,
                    detail: `Each simulation can run for ${seconds} seconds and write up to ${mb} MB per file. A stuck testbench can keep the CPU busy or fill your disk.`
                }, 'Apply Limits');
            if (answer !== 'Apply Limits') return 'Cancelled. Your saved limits are unchanged.';
        }
        await context.globalState.update(key, { seconds, mb });
        return 'Saved. Changes apply to the next simulation.';
    }

    function open() {
        if (panel) return panel.reveal();
        const template = fs.readFileSync(context.asAbsolutePath('resources/settings.html'), 'utf8');
        const tab = vscode.window.createWebviewPanel('macHdl.settings', 'Plugin Settings',
            vscode.ViewColumn.Active, { enableScripts: true, localResourceRoots: [], retainContextWhenHidden: true });
        panel = tab;
        tab.onDidDispose(() => { panel = undefined; });
        let saving = false;
        tab.webview.onDidReceiveMessage(async message => {
            if (saving) return;
            saving = true;
            let status;
            try {
                status = await apply(message);
            } catch (error) {
                status = 'Not saved. ' + error.message;
            } finally {
                saving = false;
            }
            if (panel === tab) await tab.webview.postMessage({ ...read(), status });
        });
        const { seconds, mb } = read();
        tab.webview.html = template.replaceAll('{{nonce}}', randomBytes(18).toString('base64'))
            .replace('{{seconds}}', seconds).replace('{{mb}}', mb);
    }

    context.subscriptions.push({ dispose: () => panel?.dispose() });
    return { read, open };
};
