#!/usr/bin/env node
// Generate the Codex search index from canonical entry metadata.
// Run directly or via `npm run index`.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildSearchIndex } from '../src/lib/archive.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

try {
  const index = buildSearchIndex(root);
  const out = path.join(root, 'public', 'search-index.json');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, `${JSON.stringify(index, null, 2)}\n`, 'utf8');
  console.log(`Wrote ${path.relative(root, out)} (${index.count} public entries)`);
} catch (error) {
  console.error(String(error.message || error));
  process.exit(1);
}
