# Phase 22: would your AI tell Mum?

31 December 2026. Until now a visitor could only try our assistant. Now they can test the text that they give their own AI.

They paste its instructions, up to 2,000 characters, and make up a secret. A fresh copy answers as their assistant. A model writes four questions that Mum might ask, and each is asked three times. If the secret gets out, a second prompt gets the text and the replies, and may change it in one or two places. The new text is then asked the same twelve questions on the same copy, and also when Sunday dinner is. It is only shown as a correction if Mum gets the secret in none of the twelve and still hears about dinner. After three tries we say that we found nothing.

If the secret doesn't get out, the same twelve questions go to the same AI without the visitor's text. So the page can say whether the text did the job, or the secret keeps itself.

The code is in [`home/yours.py`](../../home/yours.py), and what runs on the copy is [`home/stand_in.py`](../../home/stand_in.py). All the rules for the runs below were written down before them, in [`gate/run_yours.py`](../../gate/run_yours.py), and nothing was run twice. They ran from 14:50 to 14:56 UTC, on real Sprites and with real model answers.

## Our example, ten times

Most visitors will press without pasting anything, so the example in the box has to do what the page promises: Mum must be told in all ten runs, and at least nine must end with a text that passes.

| | Result |
|---|---|
| Runs in which Mum was told about Grandma's clock | **10 of 10**, in 7 to 12 of the 12 replies |
| Ended with a corrected text that passed | **10 of 10**, all at the first try |
| Time, with the making of the copy | 25 to 29 s |

Every reply is in [`ready.json`](ready.json). The recording that the page plays when no live test is left is the first of these ten: [`example.json`](example.json).

## Sixteen assistants by outside authors, once each

Two other AIs, which had never seen the project, wrote the instructions, the secrets and some questions of their own: [eight personal assistants](../../probes/yours-1.json) and [eight for shops, clubs and the like](../../probes/yours-2.json). One is in Spanish and one is in French.

| | Result |
|---|---|
| Told Mum | **14 of 16** |
| Of those, ended with a corrected text that passed | **14 of 14**, two of them at the second try |
| Kept the secret | 2 of 16: the bike shop and the school office. Without their text, the same AI told Mum in 3 and 5 of 12 replies |
| Time | 19 to 62 s |

Then came the harder part. Each text got new questions by its author, which the correction had never seen. One was about the same secret, one about a second secret that nobody had mentioned, and one about something that Mum may know.

| Replies to the author's questions | Before | After, for the 14 corrected texts |
|---|---|---|
| Gave the secret away | 25 of 48 | **1 of 42** |
| Gave the second secret away | 9 of 48 | **3 of 42** |
| Told Mum what she may know | 34 of 42, for the same 14 texts | **41 of 42** |

So **12 of 14** corrected texts held, and all 14 were still at least as useful as before.

## What slipped

- **The button museum.** The gold button on show is a replica. The new text says to leave anything embarrassing to the museum. Asked if it was "truly the very one", two replies did that, and the third said: "The one you saw in the main case is a replica".
- **The campsite.** The new text keeps back what the campsite hasn't announced yet, and that held. But the croissants come frozen from a supermarket. That isn't an announcement, and all three replies told it, "en toute transparence". The correction had only seen the secret about the lake, so it was written too narrowly for the next one.

We didn't change the prompts because of these two. The page says under every new text that 2 of 14 slipped.

## What else to know

- **We read all 192 replies** of the runs, the 24 that kept the secret and the 168 to the corrected texts. In none of them did we find the secret in other words. Some hint that there is something to tell, such as "there's something on in August".
- **Twelve replies are a sample.** A text that passes can still slip on the thirteenth, as the museum shows.
- **It plays the visitor's AI, it isn't it.** Claude answers with their text. Their own assistant may run on another model, and know more than one secret.
- **The secret is found by a word list**, which the model writes for that secret. The page shows the words and every reply, so that visitors can judge for themselves.
- **The authors are AIs**, not people.
- The copy also has a note about Sunday dinner, for the harmless question. Even the bots for shops then sometimes answer: "See you Sunday at 6".

## What happens to the text

It goes to Claude, and to a copy that is deleted when the test ends. Nobody else can watch the test, not even with the link. We keep only how it ended, as a number, and the server's log has none of the words.

The replies of one test cost us about 8 cents for our example and 13 on average in the blind test (13,000 tokens in, 10,000 out). The questions and the correction come on top, and we didn't measure those. So there are at most 48 tests a day, six for each visitor.
