import fs from 'node:fs';
import path from 'node:path';

export interface EntryFile {
  rel: string;
  name: string;
  ext: string;
  size: number;
  language: string;
  shiki: string;
  binary: boolean;
  isNotebook: boolean;
  isImage: boolean;
  isMedia: boolean;
}

const LANGUAGE_BY_EXTENSION: Record<string, string> = {
  '.py': 'Python', '.pyi': 'Python', '.ipynb': 'Jupyter Notebook', '.md': 'Markdown',
  '.txt': 'Text', '.json': 'JSON', '.jsonl': 'JSON', '.yaml': 'YAML', '.yml': 'YAML',
  '.toml': 'TOML', '.csv': 'CSV', '.tsv': 'TSV', '.ts': 'TypeScript', '.tsx': 'TypeScript',
  '.js': 'JavaScript', '.jsx': 'JavaScript', '.mjs': 'JavaScript', '.cjs': 'JavaScript',
  '.html': 'HTML', '.css': 'CSS', '.scss': 'SCSS', '.sql': 'SQL', '.r': 'R', '.jl': 'Julia',
  '.m': 'MATLAB', '.cpp': 'C++', '.cc': 'C++', '.c': 'C', '.h': 'C', '.hpp': 'C++',
  '.java': 'Java', '.go': 'Go', '.rs': 'Rust', '.rb': 'Ruby', '.sh': 'Shell', '.bat': 'Batch',
  '.ps1': 'PowerShell', '.tex': 'TeX', '.svg': 'SVG',
};

const SHIKI_BY_EXTENSION: Record<string, string> = {
  '.py': 'python', '.pyi': 'python', '.ipynb': 'json', '.md': 'markdown', '.txt': 'text',
  '.json': 'json', '.jsonl': 'json', '.yaml': 'yaml', '.yml': 'yaml', '.toml': 'toml',
  '.csv': 'csv', '.tsv': 'tsv', '.ts': 'typescript', '.tsx': 'tsx', '.js': 'javascript',
  '.jsx': 'jsx', '.mjs': 'javascript', '.cjs': 'javascript', '.html': 'html', '.css': 'css',
  '.scss': 'scss', '.sql': 'sql', '.r': 'r', '.jl': 'julia', '.m': 'matlab', '.cpp': 'cpp',
  '.cc': 'cpp', '.c': 'c', '.h': 'c', '.hpp': 'cpp', '.java': 'java', '.go': 'go',
  '.rs': 'rust', '.rb': 'ruby', '.sh': 'bash', '.bat': 'bat', '.ps1': 'powershell',
  '.tex': 'latex', '.svg': 'xml',
};

const IMAGE_EXTENSIONS = new Set(['.svg', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif']);
const MEDIA_EXTENSIONS = new Set(['.mp4', '.webm', '.mov']);

export function languageFor(ext: string): string {
  return LANGUAGE_BY_EXTENSION[ext.toLowerCase()] ?? ext.replace('.', '').toUpperCase();
}

export function shikiFor(ext: string): string {
  return SHIKI_BY_EXTENSION[ext.toLowerCase()] ?? 'text';
}

export function isImageExt(ext: string): boolean {
  return IMAGE_EXTENSIONS.has(ext.toLowerCase());
}

export function isMediaExt(ext: string): boolean {
  return MEDIA_EXTENSIONS.has(ext.toLowerCase());
}

/** A self-contained visual explanation exported by Palimpsest (format "palimpsest-explanation"). */
export interface EntryExplanation {
  rel: string;          // folder relative to the entry, POSIX separators
  title: string;
  description: string;
}

const EXPLANATION_FORMAT = 'palimpsest-explanation';
const EXPLANATION_VERSION = 1;

/** Folder is an explanation only if its manifest names the format and a supported version and index.html exists. */
function readExplanation(dir: string, rel: string): EntryExplanation | null {
  try {
    if (!fs.existsSync(path.join(dir, 'index.html'))) return null;
    const manifest = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8'));
    if (manifest?.format !== EXPLANATION_FORMAT || manifest?.formatVersion !== EXPLANATION_VERSION) return null;
    return {
      rel,
      title: typeof manifest.title === 'string' ? manifest.title : 'Visual explanation',
      description: typeof manifest.description === 'string' ? manifest.description : '',
    };
  } catch {
    return null;
  }
}

export function listExplanations(entryDir: string): EntryExplanation[] {
  const base = path.join(process.cwd(), entryDir);
  if (!fs.existsSync(base)) return [];
  const found: EntryExplanation[] = [];
  const walk = (dir: string) => {
    for (const name of fs.readdirSync(dir).sort()) {
      const full = path.join(dir, name);
      if (!fs.statSync(full).isDirectory()) continue;
      const rel = path.relative(base, full).split(path.sep).join('/');
      const explanation = readExplanation(full, rel);
      if (explanation) found.push(explanation);
      else walk(full);
    }
  };
  walk(base);
  return found;
}

/**
 * Files of an entry. Explanation folders are skipped by default (they are rendered as an embedded
 * viewer, not as source listings); the static file route passes includeExplanations to serve them.
 */
export function listEntryFiles(entryDir: string, options: { includeExplanations?: boolean } = {}): EntryFile[] {
  const base = path.join(process.cwd(), entryDir);
  if (!fs.existsSync(base)) return [];
  const files: EntryFile[] = [];
  const explanationDirs = options.includeExplanations ? [] : listExplanations(entryDir).map((e) => e.rel);
  const walk = (dir: string) => {
    for (const name of fs.readdirSync(dir).sort()) {
      const full = path.join(dir, name);
      const stat = fs.statSync(full);
      if (stat.isDirectory()) {
        const rel = path.relative(base, full).split(path.sep).join('/');
        if (!explanationDirs.includes(rel)) walk(full);
        continue;
      }
      if (name === 'entry.md') continue;
      const ext = path.extname(name);
      files.push({
        rel: path.relative(base, full).split(path.sep).join('/'),
        name,
        ext,
        size: stat.size,
        language: languageFor(ext),
        shiki: shikiFor(ext),
        binary: isImageExt(ext) || isMediaExt(ext) || ext.toLowerCase() === '.pdf',
        isNotebook: ext.toLowerCase() === '.ipynb',
        isImage: isImageExt(ext),
        isMedia: isMediaExt(ext),
      });
    }
  };
  walk(base);
  return files;
}

export function readEntryFile(entryDir: string, rel: string): string {
  const full = path.join(process.cwd(), entryDir, rel);
  return fs.readFileSync(full, 'utf8');
}

export function readEntryBytes(entryDir: string, rel: string): Buffer {
  return fs.readFileSync(path.join(process.cwd(), entryDir, rel));
}
