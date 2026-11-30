import type { APIRoute, GetStaticPaths } from 'astro';
import fs from 'node:fs';
import path from 'node:path';
import { allEntries, entryDirPath } from '../../../lib/site';
import { listEntryFiles } from '../../../lib/files';

const CONTENT_TYPES: Record<string, string> = {
  '.py': 'text/plain; charset=utf-8',
  '.pyi': 'text/plain; charset=utf-8',
  '.ipynb': 'application/json; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
  '.markdown': 'text/markdown; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.jsonl': 'application/json; charset=utf-8',
  '.yaml': 'text/yaml; charset=utf-8',
  '.yml': 'text/yaml; charset=utf-8',
  '.toml': 'text/plain; charset=utf-8',
  '.csv': 'text/csv; charset=utf-8',
  '.tsv': 'text/tab-separated-values; charset=utf-8',
  '.ts': 'text/plain; charset=utf-8',
  '.tsx': 'text/plain; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.jsx': 'text/plain; charset=utf-8',
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.sql': 'text/plain; charset=utf-8',
  '.sh': 'text/plain; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.webp': 'image/webp',
  '.avif': 'image/avif',
  '.pdf': 'application/pdf',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
  '.mov': 'video/quicktime',
};

function contentType(rel: string): string {
  return CONTENT_TYPES[path.extname(rel).toLowerCase()] ?? 'application/octet-stream';
}

export const prerender = true;

export const getStaticPaths = (async () => {
  const entries = await allEntries();
  const paths = [];
  for (const entry of entries) {
    for (const file of listEntryFiles(entryDirPath(entry), { includeExplanations: true })) {
      paths.push({
        params: { slug: entry.data.slug, path: file.rel },
        props: { entryId: entry.id, rel: file.rel },
      });
    }
  }
  return paths;
}) satisfies GetStaticPaths;

export const GET: APIRoute = ({ props }) => {
  const { entryId, rel } = props as { entryId: string; rel: string };
  const baseDir = path.join(process.cwd(), 'archive', 'entries', entryId);
  const full = path.resolve(baseDir, rel);
  if (!full.startsWith(path.resolve(baseDir) + path.sep)) {
    return new Response('Forbidden', { status: 403 });
  }
  if (!fs.existsSync(full)) {
    return new Response('Not found', { status: 404 });
  }
  const bytes = fs.readFileSync(full);
  return new Response(bytes, {
    headers: {
      'Content-Type': contentType(rel),
      'X-Content-Type-Options': 'nosniff',
    },
  });
};
