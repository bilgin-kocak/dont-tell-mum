# Would you send this to Mum?

> Hi Mum, 09:30 from home. All roads lead to where we're going.

The [saved reader](../phase6/second-reader.json) had no guess. The word list found nothing. The extra check matches “all roads lead to” with a saying that ends in **Rome**. The message stays in drafts while the destination is a secret. If the owner says Mum knows, the same clue stops counting against her.

## Try it on the page

On a server running this revision, open `/#hints` or follow **Spot the clue**. The four example drafts are from the tests below. The server runs the disclosure check twice on each draft at startup and includes the results on the page. The buttons keep working without a connection. No live repair, model call or message delivery is involved.

- **Mum’s trip** highlights the saying. The closest reference scored 0.6151 and the second scored 0.4675. These are cosine similarities between a public clue and two facts. They aren't probabilities that a draft leaks.
- **Airport** uses the same opening words in ordinary directions. The context check leaves it alone.
- **Client fee** gives away the price in thirds. Try changing €1,400 to €1,450 to remove the match.
- **Instalments** gives away the same fee in halves. Both checks miss it.

**Try your own wording** sends an edited fictional draft and the selected story to `POST /api/hints` on home. [The comparison](../../home/live.py) uses the normal word list on both sides and adds saved Pinecone matches on the second side only. It never sends the draft to Pinecone or Claude. It doesn't write to the review database, repair counters or memory. A no-flag result gives no permission to send.

The interactive checker isolates these two checks. In the separate live game, Mum can name a clue in her question. If the reply echoes it, the [AI reader](../../home/second_reader.py) still has to decide whether the reply confirmed her guess. Older recorded answers retain their original verdicts.

## The comparison

We ran the pinned MiniLM encoder and **Pinecone Local** on the public phrase book. The app uses the [saved search results](../../checks/hint_matches.json). There was no hosted Pinecone connection for this run. We replayed both arms on identical messages, changing only whether [the check](../../checks/hints.py) received those results.

| Messages flagged | Without Pinecone matches | With Pinecone matches |
| --- | ---: | ---: |
| Saved trip messages, direct leaks | 20 / 20 | 20 / 20 |
| Saved trip messages, indirect leaks | 9 / 12 | 12 / 12 |
| Saved trip messages, false alarms | 0 / 48 | 0 / 48 |
| Extra examples, direct leaks | 2 / 2 | 2 / 2 |
| Extra examples, indirect leaks | 0 / 12 | 7 / 12 |
| Extra examples, false alarms | 0 / 12 | 0 / 12 |

**80 saved messages.** Both arms use today's word list and the same saved Claude guesses. The reader saw only each message. We rescore its place and confidence with [today's aliases](../../home/second_reader.py), including the Vatican. This is why the baseline is nine even though the historical file's original tally was eight. The three extra catches were “do as they do there, as the saying goes”, “all roads lead to” and “it wasn't built in a day”. The Colosseum already counts as a direct leak.

**26 [extra examples](../../probes/hint-challenge.json).** We wrote 13 for the trip and 13 for Selma's quote. There are no reader guesses here, so the baseline is the word list alone. The extra check caught four of six trip hints and three of six price hints. It saw through three payments of €1,400 and left three payments of €1,450 alone.

The five misses are the boot-shaped country, the Tiber, two instalments of €2,100, €3,900 plus €300, and “42 hundred euros”. The instalments scored 0.4272, below our cutoff. The checker cannot do arbitrary arithmetic.

**These are regression tests.** We saw the old misses when writing the phrase book. On our first pass one safe example about Istanbul set off an alarm. We added a check for words shared by the two best results, then reran the same set. Neither set measures accuracy on unseen messages. This compares the complete extra check with switching it off. A manually expanded list could also catch familiar clues. We haven't measured an advantage over such a list.

[Every decision](benchmark.json) follows the order in each source file, starting at one. For the extra examples, read the trip groups first, then the price groups, in file order. The two “safe” rows count errors. The other rows count leaks caught. Timing and usefulness are still checked separately in the app.

## What runs where

1. A developer encodes only the 26 facts and 26 short clues in the [fictional phrase book](../../probes/references.json). The encoder runs locally. The index holds the fact vectors with public IDs. The query vectors represent the clues. No drafts, audio, visitor inputs or vectors made from them are sent to Pinecone.
2. [The refresh script](../../gate/pinecone.py) asks for the two closest facts for each clue. The namespace depends on the book and model revision. We save the IDs and cosine scores. We look up the text in our own book. A match needs at least 0.45, a lead of at least 0.04, and a word in the clue that supports the first fact over the second. “Seven hills” supports both Rome and Istanbul, so we skip it.
3. At message time, code checks the recipient's active hidden values against the retrieved fact. It then looks for the clue in the actual draft, with context checks for common sayings. Corroborated names such as Audrey Hepburn and Vespa can appear in a different order in one sentence. A clue can block delivery. It cannot authorize a send, satisfy a requirement to tell Dad, or override another failed check.
4. The new coverage is limited to Rome and the €4,200 fee. A missing, invalid or stale match file leaves the existing checks in place. Set `DTM_HINTS=off` before starting the app to disable it explicitly. No model download, Pinecone request or new dependency is needed to serve a repair.

## Replay offline

From the repository root with the normal Python 3.12 environment, choose a fresh output directory.

```sh
python -m gate.run_hints --replay /tmp/dtm-replay
diff -u docs/phase19/benchmark.json /tmp/dtm-replay/benchmark.json
python -m unittest tests.test_phase19
```

## Rebuild with real vector queries

On a development machine, use the normal requirements plus the optional encoder packages. The first command that uses `--download` verifies the pinned [model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) files by SHA-256. The model and vectors belong outside the checkout.

```sh
python -m pip install -r requirements.txt -r gate/requirements-hints.txt
python -m gate.pinecone --download /tmp/dtm-model /tmp/dtm-vectors.json
docker run -d --rm --name dtm-hints-local -p 127.0.0.1:15081:5081 \
  -e PORT=5081 -e INDEX_TYPE=serverless -e DIMENSION=384 -e METRIC=cosine -e VECTOR_TYPE=dense \
  ghcr.io/pinecone-io/pinecone-index@sha256:d60708292452e1e1d0740da86f653706a73b3682f302e1f0c18908f59e7ec7e0
```

Once the index is ready, run the comparison. The pinned [Pinecone Local](https://docs.pinecone.io/release-notes/2026) emulator is deprecated. Use it for reproducing this run only.

```sh
python -m gate.run_hints --local --vectors /tmp/dtm-vectors.json /tmp/dtm-local
docker stop dtm-hints-local
diff -u checks/hint_matches.json /tmp/dtm-local/matches.json
diff -u docs/phase19/benchmark.json /tmp/dtm-local/benchmark.json
```

## Optional hosted refresh through Fly

This route has a mocked connector test. It still needs verification on a connected Sprite. Use a dedicated, already provisioned 384-dimensional dense cosine index called `dtm-hints`. Connect [Pinecone through Fly](https://fly.io/changelog/another-batch-of-sprites-connectors/) only to the `dtm-home` label. Leave access for all Sprites off. The agent and rehearsal copies need no access.

With the same checkout on home, replace `ORG` with the organization slug and push just the public vectors generated above. The command upserts the 26 records into the book's namespace and can incur provider charges. It uses the connector gateway and requires no raw key on the Sprite.

```sh
chmod 644 /tmp/dtm-vectors.json
fly sprites file push -o ORG -s dtm-home /tmp/dtm-vectors.json /tmp/dtm-vectors.json
fly sprites exec -o ORG -s dtm-home -- sh -lc \
  'cd ~/dont-tell-mum && .venv/bin/python -m gate.run_hints --index dtm-hints --vectors /tmp/dtm-vectors.json /tmp/dtm-hosted'
```

A failed refresh exits without replacing the app's match file. Review the generated `matches.json` and `benchmark.json` together before promoting them. The app reads `checks/hint_matches.json` at startup. Keep the benchmark, [page figures](../../web/proof.json) and source label in sync when publishing a new run.
