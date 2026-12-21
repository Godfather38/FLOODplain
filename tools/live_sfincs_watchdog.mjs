// Restarts the self-chaining "Live SFINCS run every hour" job (experiment/live-sfincs) when the
// chain has stopped without anyone cancelling it. Each job starts the next one in its last step,
// so a job that never reaches that step (the hosted runner lost contact on Dec 19, 2026) ends the
// chain, the live model goes stale and the SFINCS road forecast drops out of texts and pushes.
// Scheduled workflows only run on the default branch, so this watchdog lives here.
import { pathToFileURL } from 'node:url';

export const WORKFLOW = 'live-sfincs.yml';
export const BRANCH = 'experiment/live-sfincs';
// A finished job dispatches its successor as its last step; give that run time to show up.
export const GRACE_MS = 20 * 60000;

// runs: GitHub workflow runs for WORKFLOW on BRANCH, any order. Returns { start, reason }.
export function decide(runs, now = Date.now()) {
  const list = [...(runs || [])].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  if (!list.length) return { start: false, reason: 'No live SFINCS runs found; the chain was never started here' };
  const active = list.find(r => r.status !== 'completed');
  if (active) return { start: false, reason: `Run ${active.id} is ${active.status}; the chain is alive` };
  const newest = list[0];
  // A cancel is how the chain is stopped on purpose (the handover step skips after a cancel).
  if (newest.conclusion === 'cancelled') return { start: false, reason: `Newest run ${newest.id} was cancelled; leaving the chain stopped` };
  const ended = Date.parse(newest.updated_at || newest.created_at);
  if (Number.isFinite(ended) && now - ended < GRACE_MS) return { start: false, reason: `Newest run ${newest.id} ended under 20 minutes ago; waiting for its handover` };
  return { start: true, reason: `Newest run ${newest.id} ended ${newest.conclusion} with no run after it; restarting the chain` };
}

async function main() {
  const repo = process.env.GITHUB_REPOSITORY, token = process.env.GH_TOKEN;
  if (!repo || !token) throw Error('GITHUB_REPOSITORY and GH_TOKEN are required');
  const api = (path, init = {}) => fetch(`https://api.github.com/repos/${repo}/${path}`, {
    ...init, headers: { authorization: `Bearer ${token}`, accept: 'application/vnd.github+json', 'x-github-api-version': '2022-11-28', ...(init.headers || {}) },
  });
  const res = await api(`actions/workflows/${WORKFLOW}/runs?branch=${encodeURIComponent(BRANCH)}&per_page=20`);
  if (!res.ok) throw Error(`Listing runs failed: HTTP ${res.status}`);
  const { workflow_runs: runs } = await res.json();
  const verdict = decide(runs);
  console.log(verdict.reason);
  if (!verdict.start) return;
  const go = await api(`actions/workflows/${WORKFLOW}/dispatches`, { method: 'POST', body: JSON.stringify({ ref: BRANCH }) });
  if (!go.ok) throw Error(`Restart failed: HTTP ${go.status}`);
  console.log(`::warning::Live SFINCS chain had stopped; started a new job on ${BRANCH}`);
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  main().catch(err => { console.error(`::error::${err.message}`); process.exit(1); });
}
