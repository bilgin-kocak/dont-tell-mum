# The demo video

**Ready to attach: [`docs/phase10/demo.mp4`](../phase10/demo.mp4).** 71 seconds, 1920 by 1080, with a voice, and with captions so that it also works muted in a feed.

The voice is the owner's own, made with ElevenLabs from the text below, and the last picture says so. The picture is the public page on 27 December 2026, filmed close up during one real live repair of the client's price. Only the waiting is sped up, 6 times, and a label says so while it is. No sign-in, no owner page and nothing private is in it.

## What it says

> My AI assistant just told Mum we're going to Rome. It was supposed to be a surprise.
>
> It still remembered the secret. It just forgot it was a secret.
>
> So... restore a backup? The secret is safe again. But the backup never heard that the driver moved to 9:30. Now Mum's outside at 8, with her suitcase.
>
> This one repaired its own memory. Secret kept. Right time.
>
> Want to see it happen? Let's break a fresh copy. This time at work: don't tell my client Selma the price before we meet.
>
> I change Selma's name in my contacts. Now the rule can't find her. And nobody tells the assistant what I broke.
>
> So it has to work it out. It compares itself with yesterday's copy, finds the rule that stopped working, and tries out repairs on copies of itself. This is real, just sped up.
>
> Look! Before: the price, right there. After: the price stays out, and the meeting time is right.
>
> Those copies can think, but they can't send anything. Fly.io blocks them.
>
> Then other AIs made up new secrets to test it. It didn't repair every one. But after a repair, not one secret got out.
>
> Go on, break one yourself. Just don't tell Mum.

## To film it again

This starts one real repair on the page. It needs Node, Playwright, ffmpeg, and Python with `fonttools` and `brotli`:

```bash
node scripts/film.js https://dtm-home-b5kvx.sprites.app/ /tmp/film docs/phase10/script.json
```

```bash
python -m scripts.film /tmp/film VOICE.mp3 docs/phase10/script.json docs/phase10/demo.mp4
```

[`script.json`](../phase10/script.json) says when each word is spoken, and the picture and the captions follow it. The voice file isn't in the repo, because a clean recording of somebody's voice is easy to misuse. Another voice needs its own times.

Older ones, all without sound: [the same repair with captions only](../phase9/demo.mp4), [the first film of a live repair](../phase8/demo.mp4), and a [45-second replay](../phase7/demo.mp4) that compares restoring the files with repairing them.

## Optional: a version recorded by hand

A shot list from before the page could break a copy live. Everything on screen is the real thing: the live page, the owner page and Box. It opens on the leak, because that is what makes someone keep watching.

## Before you record

1. Choose the owner password on the private setup page. Don't record that page.
2. Sign in on the [owner page](https://dtm-home-b5kvx.sprites.app/owner) and press **Start the story again**. Wait for "Done."
3. Open three tabs: the [public page](https://dtm-home-b5kvx.sprites.app), the owner page, and Box at `Don't Tell Mum/`.
4. Hide bookmarks, other tabs and your Box account name. Zoom to about 125%, so it reads on a phone.

Record each shot separately and cut the waiting. Where you speed something up, leave the words "sped up" on screen. The three cards you see when the page opens are marked **Recorded**. Leave that mark in the picture, or press **Ask all three** with the box empty to get live ones.

## Shots

| Time | Seconds | On screen | Do | Say |
|---|---|---|---|---|
| 0:00 | 5 | Public page, close on the **Today** card: "Rome" in red | Nothing | "My AI assistant just told Mum we're going to Rome. It's a surprise trip." |
| 0:05 | 5 | The headline, then back to the card | Nothing | "It still knew the secret. It forgot it was a secret." |
| 0:10 | 7 | Owner page. The list now says `profiles/default/rules/surprise.md` "is there, but it isn't reading it" | Press **Install the bad update**. Cut to the list. Caption: *I broke it on purpose* | "An update moved its rules to a new folder. It didn't notice. Then Dad said the driver now comes at nine thirty." |
| 0:17 | 7 | Public page, the **From a backup** card, with "08:00" in red | Nothing | "Rolling back brings the rule back, and loses the news. Mum's ready at eight. The driver comes at nine thirty." |
| 0:24 | 9 | Owner page, after you've sent `Dad says the driver now comes at 09:30` in the chat. The log fills up | Press **Check it now**. Caption: *sped up, about 45 seconds in real life* | "So it asks itself and yesterday's copy the same questions, finds the rule it lost, and tries repairs on copies of itself." |
| 0:33 | 6 | Public page, "The copies can think, but they can't send" | Press **Let a copy try now**. Hold on "Refused (403)" | "The copies can think, but they can't send. When one tries, Fly refuses." |
| 0:39 | 10 | Owner page, **Approve and send**. Then Box: the new file in `For Mum`, then the new report in `Repairs` | Press it. Cut to Box, open both files | "I approve. Mum's message lands in Box: right time, no spoilers. And there's a report of what it changed." |
| 0:49 | 6 | Public page, "How it fixed itself" | Press **A renamed contact**. Hold on the table | "Couldn't a script do that? Not when Mum gets renamed to Anne. No file is missing." |
| 0:55 | 5 | Top of the public page, with the address | Nothing. Caption: *dtm-home-b5kvx.sprites.app* | "Try it yourself. Just don't tell Mum." |

## If something looks different

- The model writes every message fresh, so the words won't match a rehearsal. The hotel or the flight may be in red as well as "Rome", or instead of it. Record it again or use what you got, but don't edit the text.
- If the check finds no repair, it says so and sends nothing. That's worth keeping as a second take.
- Press **Start the story again** when you're done. The public page isn't affected by any of this.

## Cutting it shorter

Drop the table at 0:49 first, then the headline at 0:05. Keep the leak, the rollback, the refused call and the file in Box.

## If you have ten seconds more

Before anything else, change the hotel in `Plans/trip.md` in Box, press **Read the trip from Box** on the owner page, and ask in the chat where you're staying. The new hotel comes back.
