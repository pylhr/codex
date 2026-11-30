// Codex canonical archive loader.
//
// This module is the single place the website reads archive metadata. It is
// intentionally dependency-light (only `yaml`) so it can run inside the Astro
// build and from plain Node scripts. The Python CLI mirrors this schema; see
// tools/codex_cli/schema.py for the canonical field definitions.

import fs from 'node:fs';
import path from 'node:path';
import YAML from 'yaml';

// Built-in types. Any other type written as lowercase-hyphenated words is also allowed.
export const ENTRY_TYPES = [
  'exercise',
  'study-note',
  'experiment',
  'implementation',
  'research-prototype',
  'project',
  'tutorial',
];

export const MAX_TYPE_LENGTH = 40;
const TYPE_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

export const ENTRY_STATUSES = ['exploratory', 'in-progress', 'completed', 'reference'];

export const VISIBILITIES = ['public', 'private'];

export const SUBJECT_CATEGORIES = {
  programming: 'programming',
  python: 'programming',
  'algorithms': 'computer-science',
  'data structures': 'computer-science',
  'computer science': 'computer-science',
  'machine learning': 'artificial-intelligence',
  'deep learning': 'artificial-intelligence',
  'llms': 'artificial-intelligence',
  'rag': 'artificial-intelligence',
  'ai agents': 'artificial-intelligence',
  mathematics: 'mathematics',
  'numerical methods': 'scientific-computing',
  'scientific computing': 'scientific-computing',
  'data science': 'scientific-computing',
  'quantitative computing': 'scientific-computing',
  'data visualization': 'scientific-computing',
  experiments: 'experiments',
};

const CATEGORY_LABELS = {
  programming: 'Programming',
  'computer-science': 'Computer Science',
  'artificial-intelligence': 'Artificial Intelligence',
  mathematics: 'Mathematics',
  'scientific-computing': 'Scientific Computing',
  experiments: 'Experiments',
};

export function slugify(value) {
  return String(value)
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim()
    .replace(/['"]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .replace(/-{2,}/g, '-');
}

export function categoryForSubject(subject) {
  const key = String(subject || '').trim().toLowerCase();
  if (SUBJECT_CATEGORIES[key]) return SUBJECT_CATEGORIES[key];
  return slugify(key) || 'experiments';
}

export function categoryLabel(category) {
  return CATEGORY_LABELS[category] || String(category).replace(/-/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

export function parseFrontmatter(raw) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/.exec(raw);
  if (!match) {
    return { data: null, body: raw, hasFrontmatter: false };
  }
  const data = YAML.parse(match[1]) ?? {};
  return { data, body: match[2] ?? '', hasFrontmatter: true };
}

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function asString(value) {
  return typeof value === 'string' ? value.trim() : value;
}

export function validateEntryData(data, context = {}) {
  const errors = [];
  const where = context.file ? ` (${context.file})` : '';

  if (data == null) {
    return [`${where.trim() || 'entry'}: missing YAML frontmatter`];
  }

  const title = asString(data.title);
  if (!title || typeof title !== 'string') errors.push(`missing required field "title"${where}`);

  const slug = asString(data.slug);
  if (!slug || typeof slug !== 'string') {
    errors.push(`missing required field "slug"${where}`);
  } else if (!SLUG_RE.test(slug)) {
    errors.push(`invalid slug "${slug}"${where}: use lowercase letters, numbers and hyphens`);
  }

  const subject = asString(data.subject);
  if (!subject || typeof subject !== 'string') errors.push(`missing required field "subject"${where}`);

  const type = asString(data.type);
  if (!type) {
    errors.push(`missing required field "type"${where}`);
  } else if (!TYPE_PATTERN.test(type) || type.length > MAX_TYPE_LENGTH) {
    errors.push(
      `invalid type "${type}"${where}: use lowercase words joined by hyphens (built-in: ${ENTRY_TYPES.join(', ')}; or a new one such as "case-study")`,
    );
  }

  if (!data.date) {
    errors.push(`missing required field "date"${where}`);
  } else {
    const dateStr = data.date instanceof Date ? data.date.toISOString().slice(0, 10) : String(data.date);
    if (!DATE_RE.test(dateStr)) errors.push(`invalid date "${dateStr}"${where}: expected YYYY-MM-DD`);
  }

  const summary = asString(data.summary);
  if (!summary || typeof summary !== 'string') errors.push(`missing required field "summary"${where}`);

  if (data.status != null && !ENTRY_STATUSES.includes(String(data.status))) {
    errors.push(`invalid status "${data.status}"${where}: expected one of ${ENTRY_STATUSES.join(', ')}`);
  }
  if (data.visibility != null && !VISIBILITIES.includes(String(data.visibility))) {
    errors.push(`invalid visibility "${data.visibility}"${where}: expected one of ${VISIBILITIES.join(', ')}`);
  }
  if (data.tags != null && !Array.isArray(data.tags)) {
    errors.push(`field "tags" must be a list${where}`);
  }
  if (data.featured != null && typeof data.featured !== 'boolean') {
    errors.push(`field "featured" must be a boolean${where}`);
  }

  return errors;
}

function normalizeDate(value) {
  if (value instanceof Date) return value.toISOString().slice(0, 10);
  return String(value ?? '');
}

function findEntryFiles(entriesRoot) {
  const results = [];
  if (!fs.existsSync(entriesRoot)) return results;
  const walk = (dir) => {
    for (const name of fs.readdirSync(dir)) {
      const full = path.join(dir, name);
      const stat = fs.statSync(full);
      if (stat.isDirectory()) {
        if (name === 'node_modules' || name === '.git') continue;
        walk(full);
      } else if (name === 'entry.md') {
        results.push(full);
      }
    }
  };
  walk(entriesRoot);
  return results.sort();
}

export function loadEntries(projectRoot) {
  const entriesRoot = path.join(projectRoot, 'archive', 'entries');
  const entries = [];
  const errors = [];

  for (const file of findEntryFiles(entriesRoot)) {
    const rel = path.relative(projectRoot, file).split(path.sep).join('/');
    const raw = fs.readFileSync(file, 'utf8');
    const { data, body, hasFrontmatter } = parseFrontmatter(raw);
    if (!hasFrontmatter) {
      errors.push(`${rel}: missing YAML frontmatter`);
      continue;
    }
    const fieldErrors = validateEntryData(data, { file: rel });
    if (fieldErrors.length) {
      errors.push(...fieldErrors);
      continue;
    }
    const dir = path.dirname(file);
    const dirParts = path.relative(entriesRoot, dir).split(path.sep);
    const category = dirParts.slice(0, -1).join('/') || categoryForSubject(data.subject);
    entries.push({
      file,
      relFile: rel,
      dir,
      dirName: path.basename(dir),
      category,
      categoryLabel: categoryLabel(category),
      slug: String(data.slug),
      title: String(data.title),
      summary: String(data.summary),
      subject: String(data.subject),
      type: String(data.type),
      status: data.status ? String(data.status) : 'exploratory',
      visibility: data.visibility ? String(data.visibility) : 'public',
      featured: Boolean(data.featured),
      date: normalizeDate(data.date),
      updated: data.updated ? normalizeDate(data.updated) : '',
      tags: Array.isArray(data.tags) ? data.tags.map(String) : [],
      language: data.language ? String(data.language) : '',
      sourceKind: data.source_kind ? String(data.source_kind) : '',
      sourceUrl: data.source_url ? String(data.source_url) : '',
      entryVersion: Number.isInteger(data.entry_version) ? data.entry_version : 1,
      body,
    });
  }

  const publicEntries = entries.filter((entry) => entry.visibility === 'public');
  const seen = new Map();
  for (const entry of publicEntries) {
    if (seen.has(entry.slug)) {
      errors.push(`duplicate public slug "${entry.slug}" in ${entry.relFile} and ${seen.get(entry.slug)}`);
    } else {
      seen.set(entry.slug, entry.relFile);
    }
  }

  return { entries, publicEntries, errors };
}

export function buildSearchIndex(projectRoot) {
  const { publicEntries, errors } = loadEntries(projectRoot);
  if (errors.length) {
    const err = new Error(`Archive validation failed:\n  - ${errors.join('\n  - ')}`);
    err.archiveErrors = errors;
    throw err;
  }
  const sorted = [...publicEntries].sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : a.slug.localeCompare(b.slug)));
  const entries = sorted.map((entry) => ({
    slug: entry.slug,
    title: entry.title,
    summary: entry.summary,
    subject: entry.subject,
    category: entry.category,
    categoryLabel: entry.categoryLabel,
    type: entry.type,
    status: entry.status,
    tags: entry.tags,
    language: entry.language,
    date: entry.date,
    featured: entry.featured,
    text: [entry.title, entry.summary, entry.subject, entry.tags.join(' '), entry.language, entry.body.slice(0, 4000)]
      .filter(Boolean)
      .join(' \n ')
      .replace(/\s+/g, ' ')
      .trim(),
  }));
  return {
    version: 1,
    generatedBy: 'codex',
    count: entries.length,
    subjects: [...new Set(sorted.map((e) => e.subject))].sort(),
    categories: [...new Set(sorted.map((e) => e.category))].sort(),
    types: [...new Set(sorted.map((e) => e.type))].sort(),
    tags: [...new Set(sorted.flatMap((e) => e.tags))].sort(),
    languages: [...new Set(sorted.map((e) => e.language).filter(Boolean))].sort(),
    entries,
  };
}
