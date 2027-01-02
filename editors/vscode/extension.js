const vscode = require('vscode');
const { execFile } = require('node:child_process');

exports.activate = context => {
  const output = vscode.window.createOutputChannel('SuiteSentry');
  const register = (command, folders) => vscode.commands.registerCommand(command, async () => {
    if (!vscode.workspace.isTrusted) return;
    const pick = side => vscode.window.showOpenDialog({
      title: 'Choose ' + side + (folders ? ' report folder' : ' XML'),
      canSelectMany: false, canSelectFiles: !folders, canSelectFolders: folders,
      ...(folders ? {} : { filters: { 'JUnit XML': ['xml'] } })
    });
    const baseline = await pick('baseline');
    if (!baseline?.length) return;
    const current = await pick('current');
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
  });
  context.subscriptions.push(output, register('suitesentry.compare', false),
    register('suitesentry.compareFolders', true));
};
