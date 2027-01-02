#!/usr/bin/env bash
# 1-hour predictor: replace the single commit on the closure-upstream branch with the newest estimate. Keeps no history.
set -euo pipefail
cd "$(dirname "$0")"
entries=""
for f in upstream.json wet.json; do
  blob=$(git hash-object -w "$1/$f"); entries+="100644 blob $blob"$'\t'"$f"$'\n'
done
tree=$(printf '%s' "$entries" | git mktree)
commit=$(git -c user.name=closure-upstream -c user.email=actions@users.noreply.github.com commit-tree "$tree" -m "1-hour predictor, upstream half [skip ci]")
git push -q -f origin "$commit:refs/heads/closure-upstream"
