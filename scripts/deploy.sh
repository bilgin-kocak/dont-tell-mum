#!/bin/sh
# Copy the agent to dtm-agent and bring dtm-home to the pushed commit.
# Run it on a machine that is logged in with `fly auth login`:  scripts/deploy.sh ORG BRANCH
set -eu
org=$1 branch=$2
cd "$(dirname "$0")/.."
bundle=$(mktemp)
trap 'rm -f "$bundle"' EXIT
tar czf "$bundle" --exclude=__pycache__ mind requirements.txt
chmod 644 "$bundle"  # a pushed file belongs to root and keeps its mode

# dtm-agent can't fetch anything itself: all its outbound traffic is denied.
fly sprites file push -o "$org" -s dtm-agent "$bundle" /tmp/mind.tgz
fly sprites exec -o "$org" -s dtm-agent -- sh -lc \
  'tar xzf /tmp/mind.tgz -C ~/app && sprite-env services restart mind >/dev/null && cat ~/app/mind/*.py | sha256sum'
fly sprites exec -o "$org" -s dtm-home -- sh -lc \
  "cd ~/dont-tell-mum && git fetch -q origin $branch && git checkout -q $branch && git merge -q --ff-only origin/$branch && git log --oneline -1 && cat mind/*.py | sha256sum && for s in http setup; do sprite-env services restart \$s >/dev/null || echo \"\$s is not running, see scripts/serve.sh\"; done"
