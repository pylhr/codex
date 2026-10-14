// Client-side search and filtering for the Explore page.
//
// Loads the generated search index once (metadata + short body excerpts) and
// toggles the server-rendered entry cards. Source files are never downloaded.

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

function select(id: string): HTMLSelectElement | null {
  return document.getElementById(id) as HTMLSelectElement | null;
}

function init(): void {
  const results = document.getElementById('explore-results');
  if (!results) return;

  const cards = Array.from(results.querySelectorAll<HTMLElement>('[data-slug]'));
  if (cards.length === 0) return;

  const input = document.getElementById('codex-search') as HTMLInputElement | null;
  const countEl = document.getElementById('explore-count');
  const subjectSel = select('filter-subject');
  const typeSel = select('filter-type');
  const tagSel = select('filter-tag');
  const languageSel = select('filter-language');
  const sortSel = select('filter-sort');

  const params = new URLSearchParams(window.location.search);
  if (input && params.get('q')) input.value = params.get('q') as string;
  if (subjectSel && params.get('subject')) subjectSel.value = params.get('subject') as string;
  if (tagSel && params.get('tag')) tagSel.value = params.get('tag') as string;

  let lastQuery = '';
  async function apply(): Promise<void> {
    let data: SearchIndex;
    try {
      data = await loadIndex();
    } catch (error) {
      if (countEl) countEl.textContent = 'Search index could not be loaded. Showing all entries.';
      return;
    }

    const bySlug = new Map(data.entries.map((entry) => [entry.slug, entry]));
    const query = (input?.value ?? '').trim().toLowerCase();
    lastQuery = query;
    const terms = query.split(/\s+/).filter(Boolean);
    const subject = subjectSel?.value ?? '';
    const type = typeSel?.value ?? '';
    const tag = tagSel?.value ?? '';
    const language = languageSel?.value ?? '';

    const visible = cards.filter((card) => {
      const meta = bySlug.get(card.dataset.slug as string);
      if (!meta) return true;
      if (subject && meta.subject !== subject) return false;
      if (type && meta.type !== type) return false;
      if (tag && !meta.tags.includes(tag)) return false;
      if (language && meta.language !== language) return false;
      if (terms.length) {
        const haystack = `${meta.text} ${meta.title}`.toLowerCase();
        if (!terms.every((term) => haystack.includes(term))) return false;
      }
      return true;
    });

    const sort = sortSel?.value ?? 'date-desc';
    const metaOf = (card: HTMLElement) => bySlug.get(card.dataset.slug as string);
    visible.sort((a, b) => {
      const ma = metaOf(a);
      const mb = metaOf(b);
      if (!ma || !mb) return 0;
      switch (sort) {
        case 'date-asc':
          return ma.date < mb.date ? -1 : ma.date > mb.date ? 1 : 0;
        case 'title-asc':
          return ma.title.localeCompare(mb.title);
        case 'title-desc':
          return mb.title.localeCompare(ma.title);
        default:
          return ma.date > mb.date ? -1 : ma.date < mb.date ? 1 : 0;
      }
    });

    for (const card of cards) card.hidden = true;
    for (const card of visible) {
      card.hidden = false;
      results.appendChild(card);
    }

    if (countEl) {
      const active = query || subject || type || tag || language;
      countEl.textContent = active
        ? `${visible.length} of ${cards.length} entries match`
        : `${cards.length} entries`;
    }
  }

  for (const control of [input, subjectSel, typeSel, tagSel, languageSel, sortSel]) {
    if (control) control.addEventListener('input', () => void apply());
  }

  if (params.get('q') || params.get('tag') || params.get('subject') || params.get('type')) {
    void apply();
  } else if (countEl) {
    countEl.textContent = `${cards.length} entries`;
  }

  void lastQuery;
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
