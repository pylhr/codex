#!/usr/bin/env node
// Validate archive metadata and duplicate slugs. Exits non-zero on failure.

import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadEntries } from '../src/lib/archive.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const { entries, publicEntries, errors } = loadEntries(root);

if (errors.length) {
  console.error('Archive validation failed:');
  for (const error of errors) console.error(`  - ${error}`);
  process.exit(1);
}

console.log(`Archive is valid: ${entries.length} entry(ies), ${publicEntries.length} public.`);
