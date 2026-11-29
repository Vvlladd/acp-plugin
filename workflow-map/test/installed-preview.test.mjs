import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { once } from 'node:events';
import { cp, mkdir, mkdtemp, rm, symlink } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { createInterface } from 'node:readline';
import test from 'node:test';

test('the installed plugin serves the preview from an unrelated project', { timeout: 15000 }, async () => {
  const scratch = await mkdtemp(path.join(tmpdir(), 'acp preview '));
  const plugin = path.join(scratch, 'plugin cache', 'acp');
  const project = path.join(scratch, 'customer project');
  let child;
  let closed;
  try {
    await cp(new URL('../../plugins/acp/', import.meta.url), plugin, { recursive: true });
    const pluginAlias = path.join(scratch, 'linked installation');
    await symlink(plugin, pluginAlias, 'dir');
    await mkdir(project);
    execFileSync('git', ['init', '-q', project]);
    child = spawn(process.execPath, [
      path.join(pluginAlias, 'workflow-map', 'serve.mjs'), '--repo', project, '--port', '0',
      '--state-dir', path.join(scratch, 'offline'),
    ], { cwd: project, stdio: ['ignore', 'pipe', 'pipe'] });
    closed = once(child, 'close');
    let startupError = '';
    child.stderr.setEncoding('utf8').on('data', chunk => { startupError += chunk; });
    const output = createInterface({ input: child.stdout });
    const line = await output[Symbol.asyncIterator]().next();
    output.close();
    assert.equal(line.done, false, `installed viewer failed to start: ${startupError}`);
    const url = new URL(line.value);
    assert.equal(url.hostname, '127.0.0.1');
    assert.ok(url.hash.startsWith('#key='));
    for (const asset of ['/', '/style.css', '/app.js', '/workflow-ui.mjs']) {
      const response = await fetch(new URL(asset, url));
      assert.equal(response.status, 200, asset);
      if (asset === '/') assert.match(await response.text(), /Explore example/);
    }
  } finally {
    child?.kill();
    if (closed) await closed;
    await rm(scratch, { recursive: true, force: true });
  }
});
