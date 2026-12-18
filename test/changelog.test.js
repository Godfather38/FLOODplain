import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { UPDATES, updateItems } from '../public/updates.js';
import { changelogMarkdown } from '../tools/build_changelog.mjs';

test('CHANGELOG.md matches the app\'s What\'s new list', () => {
  assert.equal(readFileSync(new URL('../CHANGELOG.md', import.meta.url), 'utf8'), changelogMarkdown(),
    'Run node tools/build_changelog.mjs after editing public/updates.js');
});

test('What\'s new entries are dated, newest first, with readable items', () => {
  const dates = UPDATES.map(([d]) => Date.parse(d));
  assert.ok(dates.every(Number.isFinite));
  assert.deepEqual(dates, [...dates].sort((a, b) => b - a));
  for (const [, items] of UPDATES) for (const { text, list } of updateItems(items)) {
    assert.equal(typeof text, 'string');
    assert.ok(text.length > 0);
    if (list) assert.ok(list.every((t) => typeof t === 'string' && t.length > 0));
  }
});
