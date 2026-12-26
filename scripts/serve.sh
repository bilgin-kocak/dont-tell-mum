#!/bin/sh
# Start the website on dtm-home, and the page where the owner chooses a password.
#   scripts/serve.sh ORG
# Only `http` may be public. Fly itself asks for a sign-in in front of `setup`.
set -eu
org=$1 here=/home/sprite/dont-tell-mum
fly sprites services register -o "$org" -s dtm-home http --port 8080 --cwd $here --description "The public page" \
  -- $here/.venv/bin/python -m home.server
fly sprites services register -o "$org" -s dtm-home setup --port 8082 --cwd $here --description "Private: choose the owner password" \
  -- $here/.venv/bin/python -m home.setup
