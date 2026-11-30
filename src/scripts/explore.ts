// Client-side search and filtering for the Explore page.
//
// Loads the generated search index once (metadata + short body excerpts) and
// shows/hides the server-rendered entry cards. Filter state lives in the URL
// (?q=&subject=&type=&tag=&language=&sort=) so views can be bookmarked and shared.
// Source files are never downloaded.

interface IndexEntry {
  slug: string;
  title: string;
  summary: string;
  subject: string;
  category: string;
  type: string;
  status: string;
  tags: string[];
  language: string;
  date: string;
  featured: boolean;
  text: string;
}

interface SearchIndex {
  version: number;
  entries: IndexEntry[];
}

const FILTER_KEYS = ['subject', 'type', 'tag', 'language'] as const;
type FilterKey = (typeof FILTER_KEYS)[number];

const bodyEl = document.body;
const base = bodyEl.dataset.base ?? '/';
const indexUrl = bodyEl.dataset.indexUrl ?? `${base}search-index.json`;

let indexPromise: Promise<SearchIndex> | null = null;

function loadIndex(): Promise<SearchIndex> {
  if (!indexPromise) {
    indexPromise = fetch(indexUrl, { headers: { accept: 'application/json' } }).then((response) => {
      if (!response.ok) throw new Error(`search index unavailable (${response.status})`);
      return response.json() as Promise<SearchIndex>;
    });
  }
  return indexPromise;
}

function byId<T extends HTMLElement>(id: string): T | null {
  return document.getElementById(id) as T | null;
}

function score(meta: IndexEntry, terms: string[]): number {
  const title = meta.title.toLowerCase();
  const summary = meta.summary.toLowerCase();
  const tags = meta.tags.join(' ').toLowerCase();
  let total = 0;
  for (const term of terms) {
    if (title.includes(term)) total += 5;
    if (summary.includes(term)) total += 3;
    if (tags.includes(term)) total += 2;
    total += 1; // every term is already known to appear in the full text
  }
  return total;
}

function init(): void {
  const results = byId('explore-results');
  if (!results) return;
  const cards = Array.from(results.querySelectorAll<HTMLElement>('[data-slug]'));
  if (cards.length === 0) return;

  const input = byId<HTMLInputElement>('codex-search');
  const countEl = byId('explore-count');
  const emptyEl = byId('explore-empty');
  const clearBtn = byId<HTMLButtonElement>('filter-clear');
  const resetBtn = byId<HTMLButtonElement>('explore-reset');
  const sortSel = byId<HTMLSelectElement>('filter-sort');
  const selects: Record<FilterKey, HTMLSelectElement | null> = {
    subject: byId('filter-subject'),
    type: byId('filter-type'),
    tag: byId('filter-tag'),
    language: byId('filter-language'),
  };

  // Restore state from the URL. A value that is not an option is ignored.
  const params = new URLSearchParams(window.location.search);
  if (input) input.value = params.get('q') ?? '';
  for (const key of FILTER_KEYS) {
    const select = selects[key];
    const value = params.get(key);
    if (select && value && Array.from(select.options).some((option) => option.value === value)) select.value = value;
  }
  const sortParam = params.get('sort');
  if (sortSel && sortParam && Array.from(sortSel.options).some((option) => option.value === sortParam)) {
    sortSel.value = sortParam;
  }

  function syncUrl(): void {
    const next = new URLSearchParams();
    const q = (input?.value ?? '').trim();
    if (q) next.set('q', q);
    for (const key of FILTER_KEYS) {
      const value = selects[key]?.value ?? '';
      if (value) next.set(key, value);
    }
    if (sortSel && sortSel.value !== 'auto') next.set('sort', sortSel.value);
    const query = next.toString();
    history.replaceState(null, '', `${window.location.pathname}${query ? `?${query}` : ''}`);
  }

  async function apply(): Promise<void> {
    const query = (input?.value ?? '').trim().toLowerCase();
    const terms = query.split(/\s+/).filter(Boolean);
    const filters = Object.fromEntries(FILTER_KEYS.map((key) => [key, selects[key]?.value ?? ''])) as Record<
      FilterKey,
      string
    >;
    const active = Boolean(query) || FILTER_KEYS.some((key) => filters[key]);
    if (clearBtn) clearBtn.hidden = !active;
    syncUrl();

    let data: SearchIndex;
    try {
      data = await loadIndex();
    } catch {
      if (countEl) countEl.textContent = 'Search index could not be loaded. Showing all entries.';
      return;
    }

    const bySlug = new Map(data.entries.map((entry) => [entry.slug, entry]));
    const scored: { card: HTMLElement; meta: IndexEntry; points: number }[] = [];
    for (const card of cards) {
      const meta = bySlug.get(card.dataset.slug as string);
      if (!meta) continue;
      if (filters.subject && meta.subject !== filters.subject) continue;
      if (filters.type && meta.type !== filters.type) continue;
      if (filters.tag && !meta.tags.includes(filters.tag)) continue;
      if (filters.language && meta.language !== filters.language) continue;
      let points = 0;
      if (terms.length) {
        const haystack = `${meta.text} ${meta.title}`.toLowerCase();
        if (!terms.every((term) => haystack.includes(term))) continue;
        points = score(meta, terms);
      }
      scored.push({ card, meta, points });
    }

    const sort = sortSel?.value ?? 'auto';
    scored.sort((a, b) => {
      switch (sort) {
        case 'date-asc':
          return a.meta.date.localeCompare(b.meta.date);
        case 'title-asc':
          return a.meta.title.localeCompare(b.meta.title);
        case 'title-desc':
          return b.meta.title.localeCompare(a.meta.title);
        case 'date-desc':
          return b.meta.date.localeCompare(a.meta.date);
        default:
          return b.points - a.points || b.meta.date.localeCompare(a.meta.date);
      }
    });

    const visible = new Set(scored.map((item) => item.card));
    for (const card of cards) card.hidden = !visible.has(card);
    for (const item of scored) results.appendChild(item.card);
    results.hidden = scored.length === 0;
    if (emptyEl) emptyEl.hidden = scored.length !== 0;

    if (countEl) {
      countEl.textContent = active
        ? `${scored.length} of ${cards.length} ${cards.length === 1 ? 'entry' : 'entries'} match`
        : `${cards.length} ${cards.length === 1 ? 'entry' : 'entries'}`;
    }
  }

  function reset(): void {
    if (input) input.value = '';
    for (const key of FILTER_KEYS) {
      const select = selects[key];
      if (select) select.value = '';
    }
    if (sortSel) sortSel.value = 'auto';
    void apply();
    input?.focus();
  }

  let timer: number | undefined;
  input?.addEventListener('input', () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => void apply(), 120);
  });
  for (const control of [...Object.values(selects), sortSel]) {
    control?.addEventListener('change', () => void apply());
  }
  clearBtn?.addEventListener('click', reset);
  resetBtn?.addEventListener('click', reset);

  // The search box is a normal GET form (works without JS); with JS we filter in place.
  input?.closest('form')?.addEventListener('submit', (event) => {
    event.preventDefault();
    void apply();
  });

  void apply();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
