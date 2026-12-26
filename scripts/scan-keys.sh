#!/bin/sh
# Look for anything shaped like a key or token in the repository's whole history and on every dtm- Sprite:
#   scripts/scan-keys.sh ORG
# It prints file names and counts, never what it found. A made-up key is planted first, to show the search works.
set -u
P='sk-ant-[A-Za-z0-9_-]{16}|sk-or-[A-Za-z0-9-]{16}|sk-(proj-)?[A-Za-z0-9]{32}|FlyV1 [A-Za-z0-9_,/+=-]{16}|fm[12][ar]?_[A-Za-z0-9+/=_-]{16}|fo1_[A-Za-z0-9_-]{16}|gh[pousr]_[A-Za-z0-9]{20}|github_pat_[A-Za-z0-9_]{20}|Bearer [A-Za-z0-9._-]{20}|eyJ[A-Za-z0-9_-]{20,}\.eyJ|-----BEGIN [A-Z ]*PRIVATE KEY'

if [ "$1" = --inside ]; then
  dir=$(mktemp -d); trap 'rm -rf "$dir"' EXIT
  printf 'sk-ant-%s\n' MADEUPMADEUPMADEUP > "$dir/planted"
  found=$(timeout 60 grep -rIlE --exclude-dir=.venv "$P" /home/sprite /tmp /var/log /etc /.sprite/logs 2>/dev/null)
  [ $? = 124 ] && echo "ran out of time, so this proves nothing"
  files=$(find /home/sprite /tmp /var/log /etc /.sprite/logs -type f -not -path '*/.venv/*' 2>/dev/null | wc -l)
  echo "$found" | grep -qx "$dir/planted" && echo "$files files searched, planted key found" || echo "the planted key was missed, so this proves nothing"
  echo "real hits: $(echo "$found" | grep -vx "$dir/planted" | grep -c .)"; echo "$found" | grep -vx "$dir/planted"
  hits=0 unread=0
  for p in /proc/[0-9]*/environ; do
    if [ -r "$p" ] && env=$(tr '\0' '\n' < "$p" 2>/dev/null); then echo "$env" | grep -qE "$P" && hits=$((hits + 1)); else unread=$((unread + 1)); fi
  done
  echo "programs with a key in their environment: $hits ($unread belong to root and can't be read)"
  exit 0
fi

org=$1 here=$(cd "$(dirname "$0")" && pwd)
date -u '+%F %T UTC'
echo "== repository, every commit on every branch"
echo "commits: $(git -C "$here" rev-list --all --count), lines with a key: $(git -C "$here" log --all -p --no-color | grep -cE "$P")"
for name in $(fly sprites list -o "$org" --json | grep -oE '"name": *"dtm-[a-z0-9-]+"' | grep -oE 'dtm-[a-z0-9-]+' | sort -u); do
  (
    fly sprites file push -o "$org" -s "$name" "$here/scan-keys.sh" /tmp/scan-keys.sh >/dev/null 2>&1
    out=$(fly sprites exec -o "$org" -s "$name" -- sh /tmp/scan-keys.sh --inside 2>&1)
    printf '== %s\n%s\n' "$name" "$out"
  ) &
done
wait
