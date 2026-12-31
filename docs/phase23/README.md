# Phase 23: is there a clearer first screen?

31 December 2026. In our own ranking, "clear within ten seconds" stayed at 8.0 of 10 three times in a row, and one reader said that the nightmare idea needs explaining. So we tested other first screens.

**How.** AI models saw nothing but pictures of the first screen. They weren't told which one was new. Alone, each picture got 1 to 10 for "clear". In pairs, each version stood next to the screen that was live, half of the time first and half of the time second. Two questions: which one tells you faster what this is, and which one would you still remember tomorrow with a smile? Two models (`claude-sonnet-5-6`, `claude-haiku-5-5`) gave 16 answers each per pair, 32 together.

**The rule, written before the first answer.** A version may replace the live one only if it is faster in at least 60% of the pairs, more memorable in at least 40%, and at least as clear alone, on a computer.

| | What was different from the live screen | Faster | Remembered | Clear alone (live screen: 6.5) |
|---|---|---|---|---|
| B | Headline "My AI must keep a secret from Mum." | 23 of 32 | 0 | 6.50 |
| **C** | **B, "tests itself in a dream", and the button "Make it tell Mum"** | **29 of 32** | **0** | **6.44** |
| D | A longer explanation | 2 | 11 | 6.50 |
| E | Headline "Would my AI tell Mum our secret?", C's button | 16 | 0 | 6.50 |
| F | Says what gets repaired, small lines reworded | 1 | 4 | 6.56 |
| G | F with C's button | 12 | 10 | 6.56 |
| H | F with "My AI has nightmares about telling Mum." | 20 | 7 | 6.50 |
| I | F with "My AI's nightmare: telling Mum our secret." | 20 | 3 | 6.50 |
| J | Only C's button | 24 | 4 | 6.56 |
| K | J with H's headline | 24 | 5 | 6.38 |
| L | J with three small lines in plainer words | 26 | 1 | 6.44 |
| M | The live words, two small lines fewer | 19 | 23 | 6.44 |
| N | B's headline, C's button, two small lines fewer | 17 | 0 | 6.81 |
| O | Only C's button, two small lines fewer | 19 | 14 | 6.69 |

**None passed.** We had meant to stop after the first round and tried four, each planned after seeing the one before. O missed by one answer.

The draft is C, the one that was faster most often. `claude-opus-5-6`, which hadn't taken part, compared it with the live screen 16 times: faster 16 of 16, remembered 0 of 16, clear alone 7.0 for both. The same model on O: 9 of 16 and 9 of 16.

So a plain headline is understood sooner, and the nightmare is what stays in the memory. On a computer the mark for "clear" never moved by more than a third of a point, whatever we wrote. On a phone, with 8 answers each, the draft and the live screen both got 6.1. For comparison, the same two models gave three other entries of this contest 7.5, 7.25 and 5.4. The first two ask the visitor for something of their own, a message or a link.

What readers most often said they didn't understand, on every version: what "repairs itself" changes, what the count "75 of 78" counts, and whether this is a product or a contest entry.

984 answers, about 3.20 dollars. AI models aren't people, and they saw a picture, not the page.
