// GitHub source link helpers.
//
// Build-time only (server-side). Uses GITHUB_REPOSITORY / GITHUB_REF_NAME when
// running in GitHub Actions, and falls back to placeholders for local builds.

const repository = process.env.GITHUB_REPOSITORY || 'USERNAME/codex';
const [owner, repo] = repository.split('/');
export const branch = process.env.GITHUB_REF_NAME || 'main';

export const repoOwner = owner || 'USERNAME';
export const repoName = repo || 'codex';
export const isPlaceholder = repoOwner === 'USERNAME';
export const repoUrl = `https://github.com/${repoOwner}/${repoName}`;

export function blobUrl(path: string): string {
  return `${repoUrl}/blob/${branch}/${path}`;
}

export function rawUrl(path: string): string {
  return `https://raw.githubusercontent.com/${repoOwner}/${repoName}/${branch}/${path}`;
}
