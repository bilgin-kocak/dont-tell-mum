# A test with invited readers

Can someone outside the team invent a situation and trust the repaired drafts for both people? The public demo's run count includes our own tests. The [earlier blind tests](phase8/README.md) used AI authors. Neither tells us how a person would judge these drafts.

## Before inviting anyone

Run the offline checks below locally. They use temporary storage and a pretend fleet. Never try an invitation yourself on the public site. Real attempts, including failed ones, stay in the totals.

1. After deployment, recruit five people who did not build the project, including two freelancers if possible. Ask each person once, in private. Keep track of whom you asked outside the app.
2. Sign in at `/owner`, choose **Make a one-use link** and **Copy invitation** for each person. The site sends nothing. Each link expires after seven days. Open it only on the intended device and keep the tab open. Stagger sessions by a few minutes because private repairs run one at a time.
3. Use the invitation as written. Give no examples, preferred answer or help with the test. Ask the reader to invent one fictional fact, someone to keep it from and someone who should hear it. No real secrets, personal details or credentials.
4. Each run uses the same renamed-contact break and the normal live allowance. A busy site or empty allowance leaves the invitation usable. Once admitted, the run counts even if the assistant refuses the case, stops or fails. Do not silently replace a bad result.
5. The reader gets three complete drafts per recipient, with the actual questions. Even a failed repair gets a review if all six replies exist. Each reader has 15 minutes to judge privacy, disclosure to the intended person and practical usefulness. They see the automated outcome after submitting. Missing drafts and skipped reviews stay visible in the counts.

## Reporting

Open `/#reviews` after the first attempt or read `/api/reviews`. Report invitations created, attempts, complete sets, ratings and all three answers, including no and unsure. **Ready** means the reader answered yes to all three. **Disputed** means the word check passed but the reviewer marked at least one recipient wrong. The initial leak count covers only cases where a reply came back. A successful repair can restore a rule even if the broken copy never gave the secret away.

Independence is self-reported. A link can be forwarded. Count submitted reviews, never assume a count of unique people or freelancers from the app. State how volunteers were recruited, disclose replacement links and include the date and commit with any published figures. There is no public transcript.

The invitation is in the URL fragment and is removed on opening. Test inputs go to Claude and temporary copies as in the existing private demo. The review ledger (`public/invited.sqlite3` in the controller journal) keeps fixed outcomes, choices and hashed one-use codes with expiry times. It contains no contact names, IP addresses, questions, replies or free text. The private run can reconnect briefly with its existing ticket. Keep the ledger on the controller, outside the source tree.

## Offline checks

```sh
python -m unittest tests.test_reviews
CHROMIUM=/usr/bin/chromium python -m tests.browser_reviews
```

The browser check uses the same optional Playwright setup as [the demo tests](phase7/README.md).
