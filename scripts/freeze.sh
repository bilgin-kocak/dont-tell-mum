#!/bin/sh
# Point the public page at one approved repair, then cap what its three standing forks can cost.
# Only an organization admin can set a limit, so this runs where `fly auth login` was done:
#   scripts/freeze.sh ORG [INCIDENT]
set -eu
org=$1 incident=${2:-}
fly sprites exec -o "$org" -s dtm-home -- sh -lc "cd ~/dont-tell-mum && .venv/bin/python -m home freeze $incident"
for name in today yesterday fixed; do
  fly sprites spend-limit set -o "$org" "dtm-try-$name" 5
done
