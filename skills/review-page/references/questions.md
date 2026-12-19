# Questions: the owner answers them on a form

Read when: a skill left questions for the owner in its `open-<output>.json`.

- Create a `pages/` folder next to `words.json`. From your current folder, run `make-page questions.html <questions> <that folder>/<step>-questions.html`, and publish that page with the page store (the `db` capability) so the owner's answers are saved.
- When the owner says they're done, read the answers saved at `answers/<made-from>`, where `<made-from>` is the stamp of the form they were shown last. They look like this: `{"Q1": {"agree": false, "notes": "<notes>"}}`.
- Record each one as an `answer`. Its `words` is `Agree` or `Disagree`, followed by `: ` and the owner's notes if there are any. Its `about` is the question, followed by ` Pick: ` and its suggested answer.
- If the owner answers a question here in the session instead, record that as an `answer` too: `Agree`, or `Disagree: ` followed by their words.
- When the owner mentions `Q<n>` here, they mean that question on the form, unless you have just asked them what they meant.
- If the owner wrote notes but pressed neither button, record the notes as a `comment` with the same `about`, and leave the question open.
- An answer is unclear when the owner disagrees without a note and the suggested answer wasn't a yes or no. In that case, ask them here what they want instead.
- Reply with one `Q<n>:` line for each answered question. It gives that question's latest answer in `words.json` on one line, followed by `: ` and what the owner said if you had to ask them.
- Don't start a question with `Q<n>: Agree` or `Q<n>: Disagree`, because a line like that is an answer.
- List in `Open:` every question on the form that has no answer yet, including any left open from before.
