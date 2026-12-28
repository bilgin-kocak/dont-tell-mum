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

A visitor gets 60 questions and 3 repairs a day. After that the page shows recordings and says so. Put 0 in `REPAIRS_PER_DAY` to show recordings only.

The homepage plays the existing `docs/phase13/demo.mp4` at `/demo.mp4`. Keep that file in the controller checkout. Check that the link plays and seeks, then open **Try a repair**. Opening the panel spends no repair. For volunteer testing, see [the invitation and reporting instructions](volunteer-test.md). The controller needs a writable, persistent `DTM_DATA/public` directory. Keep that directory out of the web root.

## 7. The daily check

For a **new** installation, schedule the command at 04:23 UTC.

```bash
fly sprites exec -o ORG -s dtm-home -- sh -c "sprite-env automation create daily-heal --cron '23 4 * * *' --exec -- /bin/sh -lc 'cd /home/sprite/dont-tell-mum && .venv/bin/python -m scripts.nightly'"
```

If `daily-heal` is already scheduled, change its existing command from `home heal` to `scripts.nightly` when you deploy. Keep one schedule. The older command continues to work privately. A code update by itself leaves existing automations unchanged.

The daily command uses the same lock and check as `heal`. It can save a healthy checkpoint or prepare a repair for the owner. It cannot approve repairs or send a message. **For judges** shows up to seven runs with UTC start times, counts of rehearsals, and their outcomes. A missing log leaves that section hidden. An unreadable log is preserved for the owner to inspect. No public request starts this command.

**Optional staged drill.** To demonstrate a repair even on a healthy night, change the scheduled command to `.venv/bin/python -m scripts.nightly --drill`. This adds one paid repair on a disposable copy when the usual check succeeds. Budget roughly $0.15–0.30 per drill, separate from the visitor allowance. The copy renames a fictional client and learns a new meeting time. Only her colleague should hear the price. The log shows whether each draft passed and whether the initial client draft was already correct. It includes failed attempts. Remove `--drill` to stop the extra work.

To show a real overnight run, let the scheduler start it and cross-check the UTC time against the Fly automation history. The public log records executions of the command. A manual invocation can also create a row, so the log alone cannot establish who started it. Avoid running the command manually on the judging installation. An interrupted process may leave no row.

## Later changes

Push to your repository, then:

```bash
scripts/deploy.sh ORG BRANCH
```
