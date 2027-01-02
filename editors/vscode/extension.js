const vscode = require('vscode');
const { execFile } = require('node:child_process');

exports.activate = context => {
  const output = vscode.window.createOutputChannel('SuiteSentry');
  const pick = title => vscode.window.showOpenDialog({
    title, canSelectMany: false, filters: { 'JUnit XML': ['xml'] }
  });
  context.subscriptions.push(output, vscode.commands.registerCommand('suitesentry.compare', async () => {
    if (!vscode.workspace.isTrusted) return;
    const baseline = await pick('Choose baseline XML');
    if (!baseline?.length) return;
    const current = await pick('Choose current XML');
    if (!current?.length) return;
    execFile('suitesentry', ['--', baseline[0].fsPath, current[0].fsPath],
      { timeout: 120000, maxBuffer: 8 * 1024 * 1024 }, (error, stdout, stderr) => {
        output.clear();
        if (error && error.code !== 1) {
          output.appendLine(stderr || error.message);
          vscode.window.showErrorMessage('Comparison failed. Check the SuiteSentry output and CLI installation.');
        } else {
          output.appendLine(error ? 'Losses detected' : 'No losses');
          output.append(stdout + stderr);
        }
        output.show(true);
      });
  }));
};
