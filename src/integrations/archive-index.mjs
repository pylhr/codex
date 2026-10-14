// Astro integration: validate archive metadata and emit the client search index.
//
// Runs on `astro:config:done` so that both `astro dev` and `astro build`
// validate the archive before doing any work. A validation failure throws and
// aborts the command with a clear error.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildSearchIndex } from '../lib/archive.mjs';

export default function archiveIndex() {
  let done = false;
  return {
    name: 'codex-archive-index',
    hooks: {
      'astro:config:done': ({ config }) => {
        if (done) return;
        done = true;
        const root = config.root instanceof URL ? fileURLToPath(config.root) : config.root || process.cwd();
        const index = buildSearchIndex(root);
        const out = path.join(root, 'public', 'search-index.json');
        fs.mkdirSync(path.dirname(out), { recursive: true });
        fs.writeFileSync(out, `${JSON.stringify(index, null, 2)}\n`, 'utf8');
        // eslint-disable-next-line no-console
        console.log(`[codex] validated ${index.count} public entries, wrote public/search-index.json`);
      },
    },
  };
}
