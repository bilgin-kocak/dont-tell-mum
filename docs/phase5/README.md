# Phase 5: the final check

26 December 2026. This is the list of what "done" means from section 12 of [the brief](../brief.md), one line each.

| What done means | State | Evidence |
|---|---|---|
| A stranger on a phone gets three different messages to Mum within 10 seconds of opening the link | **Yes, in a phone-sized browser**: 2.8 s today, 0.3 to 3.7 s in earlier tries. We haven't seen it tried on a real phone yet | [`phone.txt`](phone.txt), [phase 3](../phase3/README.md) |
| "Mum knows now" changes the repaired message, and the rule isn't brought back | **Yes**, on the page and on the real agent | [`phone.txt`](phone.txt), [`first-approval.txt`](../phase2/first-approval.txt) |
| The healer fixed break 1 on real forks, without being told the cause | **Yes**, 15 of 15 | [phase 2](../phase2/README.md), [phase 4](../phase4/README.md) |
| A fork's call to Box is refused, and the proof is on the page | **Yes**. The page shows a recorded refusal, and a button makes a fork try again. Today: 403 | [`phone.txt`](phone.txt), [gate B](../gate/b-20261226/README.md) |
| An approved message appears in the right Box folder | **Yes**, in `For Mum/` | [`story-with-box.txt`](../phase2/story-with-box.txt), [`owner-page.txt`](../phase3/owner-page.txt) |
| Gate, baseline and held-out numbers are published with raw outputs | **Yes** | [gate](../gate/a-2026-12-26T112232Z/NOTES.md), [baselines](../phase1/README.md), [final test](../phase4/README.md) |
| No key or token in the repository, the logs or any Sprite's disk | **None found**. No exception for a scoped token was needed | [`key-scan.txt`](key-scan.txt) |
| The link still works after an hour asleep, and we know how long the first load takes | **Yes**, measured on 27 December. After 3 hours 24 minutes asleep the page took 2.8 s, and the first three live answers 6.0 s more. One try | [`first-load.txt`](../phase3/first-load.txt) |
| A card is on the Fly account, so the demo stays up through judging on 4 to 7 January | **Only the account's owner can see this** | |

## What the key scan covers

`scripts/scan-keys.sh` looks for text shaped like a key from Anthropic, OpenRouter, OpenAI, Fly or GitHub, a bearer token, a JWT or a private key. It reads every commit in the repository, and on all five Sprites the home folder, `/tmp`, `/etc`, the service logs and the environment of running programs. It plants a made-up key first and has to find it.

It can't recognise a secret that has no known shape. It skips the Python packages, can't read the environment of four programs that belong to root on each Sprite, and doesn't look inside old checkpoints.

## Also done in this phase

- `README.md` follows the order in the brief.
- [The shot list and script](https://github.com/bilgin-kocak/dont-tell-mum/blob/aa51624/docs/submission/video.md) for the video, and [the text to send](../submission/text.md). Neither has been recorded, posted or submitted.
- [How to set it up](../setup.md) on another Fly organization. The commands were run while building. The list as a whole hasn't been tried from nothing.
- The nightly check is switched on. Its first run on schedule is 27 December, 04:23 UTC.
