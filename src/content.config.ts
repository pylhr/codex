import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

// Canonical archive metadata schema (mirrors tools/codex_cli/schema.py).
const dateLike = z
  .union([z.string(), z.date()])
  .transform((value) => (value instanceof Date ? value.toISOString().slice(0, 10) : value));

const entries = defineCollection({
  // ID is the entry's folder path relative to archive/entries (e.g.
  // "artificial-intelligence/gradient-descent"). The canonical slug lives in
  // frontmatter; the folder path identifies where source files live.
  loader: glob({
    pattern: '**/entry.md',
    base: './archive/entries',
    generateId: ({ entry }) => entry.replace(/(^|\/)entry\.md$/, ''),
  }),
  schema: z.object({
    title: z.string(),
    slug: z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, 'slug must be lowercase-kebab-case'),
    subject: z.string(),
    category: z.string().optional(),
    tags: z.array(z.string()).default([]),
    // Built-in types plus any new one written as lowercase-hyphenated words.
    type: z
      .string()
      .max(40)
      .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, 'type must be lowercase words joined by hyphens'),
    status: z.enum(['exploratory', 'in-progress', 'completed', 'reference']).default('exploratory'),
    date: dateLike,
    updated: dateLike.optional(),
    summary: z.string(),
    featured: z.boolean().default(false),
    visibility: z.enum(['public', 'private']).default('public'),
    language: z.string().optional(),
    source_kind: z.string().optional(),
    source_url: z.string().url().optional(),
    entry_version: z.number().int().optional(),
  }),
});

export const collections = { entries };
