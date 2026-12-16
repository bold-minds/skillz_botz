# Questions: the owner answers on their form

- Make `pages/` beside `words.json`, run `make-page questions.html <questions> <that folder>/<step>-questions.html` from where you are, and publish that page with the page store, the `db` capability, so the owner's answers save.
- When the owner says they are done, read the answers saved at `answers/<made-from>`, under the stamp of the form shown last: `{"Q1": {"agree": false, "notes": "<notes>"}}`.
- Keep each as an `answer`: `words` is `Agree` or `Disagree`, then `: ` and the owner's notes when there are any, and `about` is the question, then ` Pick: ` and its pick.
- Keep an answer the owner gives here as one too: `Agree`, or `Disagree: ` and their words.
- `Q<n>` in what the owner says here means that question of the form, unless you have just asked what they meant.
- Keep notes with no button pressed as a `comment` with that `about`, and leave the question open.
- An answer isn't clear when the owner disagrees without a note and the pick wasn't a yes or no: ask them here what they want instead.
- Reply with one `Q<n>:` line for each question with an answer: its last answer in `words.json`, on one line, then `: ` and what the owner said when you had to ask.
- Never start a question `Q<n>: Agree` or `Q<n>: Disagree`: such a line is an answer.
- Name in `Open:` every question of the form with no answer yet, also one left open before.
