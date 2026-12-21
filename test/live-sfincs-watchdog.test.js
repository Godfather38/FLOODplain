import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { decide, GRACE_MS } from '../tools/live_sfincs_watchdog.mjs';

const NOW = Date.parse('2026-12-20T15:00:00Z');
const run = (id, status, conclusion, endedMinutesAgo) => ({
  id, status, conclusion,
  created_at: new Date(NOW - (endedMinutesAgo + 300) * 60000).toISOString(),
  updated_at: new Date(NOW - endedMinutesAgo * 60000).toISOString(),
});

test('restarts after a job died without handing over (runner lost contact)', () => {
  const v = decide([run(2, 'completed', 'failure', 18 * 60), run(1, 'completed', 'success', 21 * 60)], NOW);
  assert.equal(v.start, true);
});
test('leaves a running or queued chain alone', () => {
  for (const status of ['in_progress', 'queued', 'waiting', 'pending', 'requested']) {
    assert.equal(decide([run(3, status, null, 0), run(2, 'completed', 'failure', 400)], NOW).start, false);
  }
});
test('a cancel stops the chain on purpose, so it stays stopped', () => {
  assert.equal(decide([run(2, 'completed', 'cancelled', 600)], NOW).start, false);
});
test('waits for the handover of a job that just finished', () => {
  assert.equal(decide([run(2, 'completed', 'success', GRACE_MS / 60000 - 1)], NOW).start, false);
  assert.equal(decide([run(2, 'completed', 'success', GRACE_MS / 60000 + 1)], NOW).start, true);
});
test('does nothing when the chain was never started', () => {
  assert.equal(decide([], NOW).start, false);
});
test('watchdog workflow is scheduled, can only start workflows, and runs the script', () => {
  const wf = readFileSync(new URL('../.github/workflows/live-sfincs-watchdog.yml', import.meta.url), 'utf8');
  assert.match(wf, /schedule:\n\s+- cron:/);
  assert.match(wf, /actions: write/);
  assert.doesNotMatch(wf, /contents: write/);
  assert.match(wf, /node tools\/live_sfincs_watchdog\.mjs/);
});
