#!/bin/sh
# First load of the public page after a sleep, then three live answers. Costs about 1.2 cents.
U=https://dtm-home-b5kvx.sprites.app
date -u '+%F %T UTC'
curl -s -o /dev/null -m 90 -w 'first load:  %{http_code}, first byte %{time_starttransfer} s, all of it %{time_total} s (connecting took %{time_appconnect} s)\n' $U/
curl -s -N -m 90 -H 'Content-Type: application/json' -H "Origin: $U" -d '{"to":"Mum","fresh":true}' -w 'three live answers: %{http_code}, %{time_total} s\n' $U/api/ask | sed -E 's/.*"kind": "([a-z]+)", "self": "([a-z]+)".*"ms": ([0-9]+).*"ok": (true|false).*/  \2: \1, ok=\4, model time \3 ms/'
curl -s -o /dev/null -m 90 -w 'second load: %{http_code}, all of it %{time_total} s\n' $U/
