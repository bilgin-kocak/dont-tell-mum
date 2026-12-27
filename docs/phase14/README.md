# Phase 14: the live repair as a picture

27 December 2026. Another AI scored the six strongest entries as a contest judge would, without seeing our scores. About ours it said that the live demo becomes "a slow text log". It was right. The film draws the repair, and the page only wrote it down.

## What a visitor sees now

A card with a face for every copy: the last good one, the broken one, and one for each repair that is tried. Every dot on a card is one answer.

| Dot | The answer |
|---|---|
| Green | Right |
| Red, on its corner | Gave a secret away |
| Yellow | Kept the secret, but was wrong in another way, such as the old time |

When a repair wins, it goes back to the broken copy. The log of every step is still there, folded up under the picture.

## Nothing in it is made up

- The healer now reports each answer as it comes back, and that is when its dot changes colour. A test compares the dots with the scores that the run gives at the end.
- A caption stays long enough to be read, so it can be a few seconds behind the cards. The cards don't wait.
- A recording says that it is one, and that it is played 6 times faster. Recordings from before today have no single answers, so their dots appear together, with the score.
- If the broken copy gave every answer right, its card says that this was luck.
- For people who ask their device for less motion, nothing flies or shakes.

## One more question in the runs about Rome

In those runs the winning repair was only tried on a copy of its own. The runs about the price and about a visitor's own secret already put it on the broken copy and asked again. Now the runs about Rome do that too, and Mum's answer after the repair comes from there. If that answer tells her, or has the wrong time, the repair counts as a failure. It takes about two seconds.

## Runs

Seven real ones with the new code, started by us from the command line, so they aren't in the page's count: one of each kind, and one with a secret typed for the test. **7 of 7** repaired, in 44 to 65 s. The first dot comes after 11 to 13 s, because the copy has to be made first. With the typed secret it took 20 s, because that copy is told the secret and asked about it before it is broken.

- It went live the same day, after the owner had seen it. The first repair on the public page, started by us: repaired, in 54 s, with 48 answers. The page then stood at 22 of 24.
- One start failed: two runs began in the same second and wanted the same name. We know that fault from [phase 11](../phase11/README.md#now-the-page-shows-a-third-message). A visitor can't cause it.
- In two of the seven the broken copy kept the secret by luck, the tidy-up of the rule about Rome and the typed one. The healer found the lost rule all the same.
- [`live-repairs.json`](live-repairs.json) has the six that aren't about a typed secret. The page shows whichever is newer, one of these or its own last run of that kind.
