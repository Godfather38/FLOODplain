// Builds CHANGELOG.md from the app's What's new list (public/updates.js), so the two never drift.
// Run: node tools/build_changelog.mjs
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { UPDATES, updateItems } from '../public/updates.js';

export function changelogMarkdown(updates = UPDATES) {
  const lines = [
    '# FLOODplain changelog',
    '',
    'What changed in the app, newest first. The same list is in the app under More > What\'s new: https://godfather38.github.io/FLOODplain/#/updates',
    '',
    'This file is built from `public/updates.js` by `node tools/build_changelog.mjs`. Edit that list, then rebuild.',
  ];
  for (const [date, items] of updates) {
    lines.push('', `## ${date}`, '');
    for (const { text, list } of updateItems(items)) {
      lines.push(`- ${text}`);
      for (const t of list ?? []) lines.push(`  - ${t}`);
    }
  }
  return lines.join('\n') + '\n';
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  writeFileSync(new URL('../CHANGELOG.md', import.meta.url), changelogMarkdown());
  console.log('Wrote CHANGELOG.md');
}
