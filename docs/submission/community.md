# For Fly's community forum

A draft for a "Show & Tell" post. Nothing has been posted. The contest wants a post on X, Bluesky, LinkedIn or Reddit, so this one is extra. Check that the category exists, and the numbers in the last section, on the day you post.

**Title:** Don't Tell Mum: an agent that rehearses repairs to its own memory on forks of itself

> I built this for Hack-mas. A family assistant is planning a surprise trip to Rome, and has one rule: don't tell Mum where we're going. An update moves its rules to a new folder, and it doesn't notice. It still knows the secret. It forgot it was a secret.
>
> Restoring a checkpoint brings the rule back and loses what it learned since. So it forks yesterday's checkpoint, asks both selves the same questions, finds the rule it lost, and tries small repairs on forks of today's self. I approve the one that works.
>
> Give it a secret of your own, break it and watch it repair itself, no sign-in: https://dtm-home-b5kvx.sprites.app
> Code and every raw answer: https://github.com/bilgin-kocak/dont-tell-mum
>
> **What Sprites 2 made easy**
>
> - A fork answers its first question about 10 seconds after I ask for it. Three repairs are rehearsed at once, and a whole check takes 30 to 44 seconds.
> - A fork of a fork works like any other. Every live repair on the page breaks a throwaway fork, then makes three or four more forks of that one, and deletes them all about a minute later.
> - Labels carry over to forks. A fork can use the model connector straight away, and home can call it with no setup.
> - A connector can be limited by name. Box is limited to `dtm-home`, so a fork with the same memory gets a 403. The copies can think, but they can't send.
> - `dtm-home` checkpoints, forks and destroys the agent through grants. No Fly token is stored anywhere.
>
> **What surprised me**
>
> - Setting a network policy right after a checkpoint or a fork can fail with `sprite_operation_in_progress`. If you don't check the answer, you go on without your policy.
> - Forking from inside a Sprite works with the `sprite.fork` grant, but I had to find the path on the local socket myself: `POST /v1/sprites/NAME/control/fork`. Is that one safe to rely on?
> - One Sprite can only have so many requests open at once. Past that, `sprite-env connectors find` fails with `502 bridge stream limit exceeded`. I first took that for "no connector", and three repairs broke off. Asking again after a moment is enough.
> - A fork has no spend limit when it is made, and a Sprite can't set one on another. Is there a grant for that?
