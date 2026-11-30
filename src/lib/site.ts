import { getCollection, type CollectionEntry } from 'astro:content';

export type Entry = CollectionEntry<'entries'>;

export const COLLECTION_BASE = 'archive/entries';

export const TYPE_LABELS: Record<string, string> = {
  'exercise': 'Exercise',
  'study-note': 'Study note',
  'experiment': 'Experiment',
  'implementation': 'Implementation',
  'research-prototype': 'Research prototype',
  'project': 'Project',
  'tutorial': 'Tutorial',
};

export const STATUS_LABELS: Record<string, string> = {
  exploratory: 'Exploratory',
  'in-progress': 'In progress',
  completed: 'Completed',
  reference: 'Reference',
};

const CATEGORY_LABELS: Record<string, string> = {
  programming: 'Programming',
  'computer-science': 'Computer Science',
  'artificial-intelligence': 'Artificial Intelligence',
  mathematics: 'Mathematics',
  'scientific-computing': 'Scientific Computing',
  experiments: 'Experiments',
};

export function slugify(value: string): string {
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

export function entryCategory(entry: Entry): string {
  if (entry.data.category) return entry.data.category;
  const parts = entry.id.split('/');
  return parts.length >= 2 ? parts.slice(0, -1).join('/') : 'experiments';
}

export function entryCategoryLabel(category: string): string {
  return CATEGORY_LABELS[category] ?? category.replace(/-/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Repository-relative directory that holds this entry's files. */
export function entryDirPath(entry: Entry): string {
  return `${COLLECTION_BASE}/${entry.id}`;
}

export async function allEntries(): Promise<Entry[]> {
  const entries = await getCollection('entries', ({ data }) => data.visibility === 'public');
  return sortByDateDesc(entries);
}

export function sortByDateDesc(entries: Entry[]): Entry[] {
  return [...entries].sort((a, b) =>
    a.data.date < b.data.date ? 1 : a.data.date > b.data.date ? -1 : a.data.slug.localeCompare(b.data.slug),
  );
}

export function formatDate(value: string): string {
  const [year, month, day] = value.split('-').map(Number);
  if (!year || !month || !day) return value;
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
}

export function uniqueSubjects(entries: Entry[]): { subject: string; category: string; count: number }[] {
  const map = new Map<string, { subject: string; category: string; count: number }>();
  for (const entry of entries) {
    const key = entry.data.subject;
    const existing = map.get(key);
    if (existing) existing.count += 1;
    else map.set(key, { subject: key, category: entryCategory(entry), count: 1 });
  }
  return [...map.values()].sort((a, b) => a.subject.localeCompare(b.subject));
}

export function featuredEntries(entries: Entry[]): Entry[] {
  return entries.filter((entry) => entry.data.featured);
}

export function typeLabel(type: string): string {
  if (TYPE_LABELS[type]) return TYPE_LABELS[type];
  // A type created later (e.g. "case-study"): show it as "Case study".
  const words = type.replace(/-/g, ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function statusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status;
}

export function relatedEntries(entries: Entry[], current: Entry, limit = 3): Entry[] {
  const tags = new Set(current.data.tags ?? []);
  return entries
    .filter((entry) => entry.data.slug !== current.data.slug)
    .map((entry) => {
      let score = 0;
      if (entry.data.subject === current.data.subject) score += 2;
      for (const tag of entry.data.tags ?? []) if (tags.has(tag)) score += 1;
      return { entry, score };
    })
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score || a.entry.data.date.localeCompare(b.entry.data.date))
    .slice(0, limit)
    .map((item) => item.entry);
}

export function languageList(entries: Entry[]): string[] {
  return [...new Set(entries.map((entry) => entry.data.language).filter(Boolean) as string[])].sort();
}

export function tagList(entries: Entry[]): string[] {
  return [...new Set(entries.flatMap((entry) => entry.data.tags ?? []))].sort((a, b) => a.localeCompare(b));
}
