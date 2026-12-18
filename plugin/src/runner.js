const vscode = require('vscode');
const path = require('node:path');
const fs = require('node:fs');
const { spawn } = require('node:child_process');
const readline = require('node:readline');

function diagnostic(root, line, collection) {
    const match = line.match(/^(?:\[\d+\]\s+)?(?:%(Error|Warning|Fatal)[^:]*:\s*)?([^:]+?\.(?:vhdl?|svh?|vh?)):(\d+)(?::(\d+))?:\s*(.*)$/i);
    if (!match) return;
    const [, kind, file, row, column, message] = match;
    // macOS may resolve /var to /private/var when the CLI changes directory.
    const realRoot = fs.realpathSync(root);
    const absolute = path.resolve(realRoot, file);
    if (!fs.existsSync(absolute)) return;
    const uri = vscode.Uri.file(absolute.startsWith(realRoot + path.sep)
        ? path.join(root, path.relative(realRoot, absolute)) : absolute);
    const pos = new vscode.Position(Math.max(0, +row - 1), Math.max(0, +(column || 1) - 1));
    const detail = message.replace(/^@[^:]+:\s*/, '');
    if (/^(?:\((?:assertion|report) )?(?:note|info)\b/i.test(detail)) return;
    const warning = kind === 'Warning' || /^(?:\((?:assertion|report) )?warning\b/i.test(detail);
    const entry = new vscode.Diagnostic(new vscode.Range(pos, pos.translate(0, 1)), message,
        warning ? vscode.DiagnosticSeverity.Warning : vscode.DiagnosticSeverity.Error);
    entry.source = 'mac-hdl';
    collection.set(uri, [...(collection.get(uri) || []), entry]);
}

function execute(cli, root, action, output, problems, limits) {
    return vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: 'mac-hdl: ' + action, cancellable: true
    }, (_, token) => new Promise((resolve, reject) => {
        const args = [cli, action];
        if (action === 'simulate' || action === 'post-sim') {
            args.push('--timeout-seconds', String(limits.seconds), '--max-waveform-mb', String(limits.mb));
        }
        const child = spawn('python3', args, { cwd: root, detached: true });
        const cancel = token.onCancellationRequested(() => {
            // Let Python unwind its temporary directory while interrupting the simulator.
            if (child.pid && child.exitCode === null) {
                try { process.kill(-child.pid, 'SIGINT'); }
                catch (error) { if (error.code !== 'ESRCH') throw error; }
            }
        });
        let summary;
        let stopTime;
        for (const input of [child.stdout, child.stderr]) {
            readline.createInterface({ input }).on('line', line => {
                output.appendLine(line);
                if (input === child.stderr) summary = line.replace(/^mac-hdl:\s*/, '');
                else diagnostic(root, line, problems);
                const match = line.match(/simulation stopped by --stop-time\s+@(\S+)/i);
                if (match) stopTime = match[1];
            });
        }
        child.once('error', error => reject(error.code === 'ENOENT'
            ? new Error('Cannot start python3. Check Xcode Command Line Tools and your PATH.') : error));
        child.once('close', (code, signal) => {
            cancel.dispose();
            if (token.isCancellationRequested) reject(new vscode.CancellationError());
            else if (code === 0) resolve(stopTime);
            else reject(new Error(summary || `${action} stopped (${signal || 'exit code ' + code}). See mac-hdl output.`));
        });
    }));
}

module.exports = execute;
