import { realpath } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { runWorkflowMap } from '../plugins/acp/workflow-map/serve.mjs';

export { createWorkflowServer } from '../plugins/acp/workflow-map/serve.mjs';

if (process.argv[1] && (await realpath(process.argv[1]).catch(() => null)) === fileURLToPath(import.meta.url)) {
  await runWorkflowMap(process.argv.slice(2));
}
