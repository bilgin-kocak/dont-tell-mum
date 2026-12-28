# Set it up on your own Fly organization

Each of these commands was run while building this, a few with small differences. Nobody has gone through the whole list on a fresh organization yet, so expect a snag or two.

You need [flyctl](https://fly.io/docs/flyctl/install/) 0.5.34 or later, a Fly organization with Sprites 2, and a separate Box account: the Box connector opens the whole account. `ORG` is your organization's slug. The names `dtm-home` and `dtm-agent` are fixed in the code.

## 1. Two Sprites, each with a spend limit

```bash
fly sprites create -o ORG dtm-home --label dtm-home --label dtm-llm --skip-console
```

```bash
fly sprites create -o ORG dtm-agent --label dtm-mind --label dtm-llm --skip-console
```

```bash
for s in dtm-home dtm-agent; do fly sprites spend-limit set -o ORG $s 5; done
```

## 2. What home may do to the agent and its forks

```bash
fly sprites grants create -o ORG home-to-mind --service mind --source-label dtm-home --target-label dtm-mind
```

```bash
for c in fork checkpoint start stop destroy exec; do
  fly sprites grants create -o ORG home-can-$c --service sprite.$c --source-label dtm-home --target-label dtm-mind
done
```

No Fly token is stored on either Sprite.

## 3. Two connectors, in the Fly dashboard

| Connector | Which Sprites may use it |
|---|---|
| Anthropic | Label `dtm-llm` |
| Box | Name starts with `dtm-home` |

Leave "Allow all sprites" off for both.

## 4. The agent

```bash
tar czf /tmp/mind.tgz --exclude=__pycache__ mind requirements.txt && chmod 644 /tmp/mind.tgz
```

```bash
fly sprites file push -o ORG -s dtm-agent /tmp/mind.tgz /tmp/mind.tgz
```

```bash
fly sprites exec -o ORG -s dtm-agent -- sh -lc 'mkdir -p ~/app ~/memory && tar xzf /tmp/mind.tgz -C ~/app && cp -rn ~/app/mind/seed/memory/. ~/memory/ && cd ~/app && uv venv -q --python 3.12 .venv && uv pip install -q -p .venv/bin/python -r requirements.txt'
```

```bash
fly sprites exec -o ORG -s dtm-agent -- sh -lc 'sprite-env services create mind --port 8081 --protocol http --restart always --dir /home/sprite/app -- /home/sprite/app/.venv/bin/python -m mind'
```

Now close its way out. The model connector still works, and forks inherit this:

```bash
fly sprites api -o ORG /v1/sprites/dtm-agent/policy/network -X POST -sS -H 'Sprites-Api-Version: 2026-12-01' -H 'content-type: application/json' -d '{"rules":[{"domain":"*","action":"deny"}]}'
```

If it answers `sprite_operation_in_progress`, the policy was **not** set. Try again after a few seconds.

## 5. Home

```bash
fly sprites exec -o ORG -s dtm-home -- sh -lc 'git clone -q https://github.com/bilgin-kocak/dont-tell-mum.git ~/dont-tell-mum && cd ~/dont-tell-mum && uv venv -q --python 3.12 .venv && uv pip install -q -p .venv/bin/python -r requirements.txt && .venv/bin/python -m home reset'
```

`reset` also makes the Box folders and puts the itinerary there. Then run the story once, up to `approve`, as the README shows. The public page needs one approved repair to show.

## 6. The website

```bash
scripts/freeze.sh ORG
```

```bash
scripts/serve.sh ORG
```

```bash
fly sprites config update -o ORG dtm-home --url-auth public
```

Only `http` may be public. `setup` is where the owner chooses a password, and Fly's sign-in has to stay in front of it. Open its address from `fly sprites exec -o ORG -s dtm-home -- sprite-env services get setup`.

**What visitors can spend.** Two limits, both read from the environment of the `http` service:

| Variable | Default | What one costs, roughly |
|---|---|---|
| `ROUNDS_PER_DAY` | 300 questions to all three copies | 1.2 cents |
| `REPAIRS_PER_DAY` | 48 live repairs on a throwaway copy. Up to 16 are saved up, and one comes back every half hour | 15 to 30 cents, depending on how many repairs it tries |

A visitor gets 60 questions and 3 repairs a day. Put 0 in `REPAIRS_PER_DAY` to show recordings only. The trip and price have six recordings checked into the repo. Each job example stays live-only until its first completed run. Visitors can explicitly choose the client recording if the job case has none yet. Typed secrets are never replayed publicly.

After deploying, the owner can optionally run `.venv/bin/python -m scripts.practice job-rename job-update job-tidy` from the checkout on dtm-home. This spends model credits, updates the public counters and saves the actual outcomes, including failed repairs. It bypasses the visitor allowance. Avoid running practice while a public repair is in progress.

For [independent reviews](volunteer-test.md), sign in at `/owner` to make a one-use link per person. Private tests share the same repair allowance. The controller writes the SQLite ledger under the journal’s `public/` folder on first use. The public API returns totals only. No new connector or service is required.

## 7. The daily check

```bash
fly sprites exec -o ORG -s dtm-home -- sh -c "sprite-env automation create daily-heal --cron '23 4 * * *' --exec -- /bin/sh -lc 'cd /home/sprite/dont-tell-mum && .venv/bin/python -m home heal'"
```

## Later changes

Push to your repository, then:

```bash
scripts/deploy.sh ORG BRANCH
```
