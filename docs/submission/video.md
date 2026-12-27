# The video

**Ready to attach: [`docs/phase13/demo.mp4`](../phase13/demo.mp4).** 60 seconds, 1920 by 1080, with a voice, and with captions for watching it muted. [What is real in it, and where each part comes from](../phase13/README.md). No sign-in, no owner page and nothing private is in it.

## What it says

> Wait. Don't send that!
>
> I broke Mum's favourite vase. I think I fixed it.
>
> My AI knows. Dad can know. Mum can't.
>
> I rename Mum in my phone. It remembers the secret. It forgot it was a secret.
>
> Nobody tells it what broke. It compares itself with yesterday's copy, finds the lost rule, and tests repairs on copies of itself.
>
> Each copy is a Fly.io Sprite. Watch Fly block one from Box.
>
> Before the repair, it confesses. After the repair, it plays innocent. And Dad? He still gets the truth.
>
> It works with clients, too. Selma gets the new meeting time. Not my price.
>
> Other AIs invented the secrets. We published the failures, too.
>
> Now try it with your own secret.
>
> *Mum, on screen: "Has anyone seen the tape?"*
>
> Don't tell Mum.

## To film it again

It needs Node, Playwright, ffmpeg, and Python with `fonttools` and `brotli`. It starts no repair: the scenes are drawn from the two saved in [`runs.json`](../phase13/runs.json). It makes one real check that Fly refuses a copy.

```bash
node scripts/film.js https://dtm-home-b5kvx.sprites.app /tmp/film docs/phase13/runs.json
```

```bash
python -m scripts.film /tmp/film SOUNDS/voice.mp3 docs/phase13/script.json docs/phase13/demo.mp4
```

[`script.json`](../phase13/script.json) says where each word is in the voice and when each line is said in the film. The voice file and the sounds aren't in the repo, because a clean recording of somebody's voice is easy to misuse. Another voice needs its own times.

Older ones, without a voice: [a live repair at work](../phase9/demo.mp4), [the first film of a live repair](../phase8/demo.mp4), and a [45-second replay](../phase7/demo.mp4) that compares restoring the files with repairing them.
