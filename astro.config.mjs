// @ts-check
import { defineConfig } from 'astro/config';
import archiveIndex from './src/integrations/archive-index.mjs';

// URL configuration.
//
// Local development uses "/" so the preview server works at the root.
// GitHub Actions sets CODEX_SITE / CODEX_BASE for the repository Pages URL,
// e.g. CODEX_SITE=https://USERNAME.github.io CODEX_BASE=/codex
function normalizeBase(value) {
  let base = value && value.trim() ? value.trim() : '/';
  if (!base.startsWith('/')) base = `/${base}`;
  if (!base.endsWith('/')) base = `${base}/`;
  return base;
}

const base = normalizeBase(process.env.CODEX_BASE);
const site = process.env.CODEX_SITE || 'https://example.github.io';

export default defineConfig({
  site,
  base,
  trailingSlash: 'ignore',
  integrations: [archiveIndex()],
  markdown: {
    shikiConfig: {
      theme: 'github-light',
      wrap: false,
    },
  },
  devToolbar: { enabled: false },
  server: {
    host: true,
    allowedHosts: ['.monkeycode-ai.live', '.monkeycode-ai.online'],
  },
  vite: {
    server: {
      allowedHosts: ['.monkeycode-ai.live', '.monkeycode-ai.online'],
    },
  },
});
