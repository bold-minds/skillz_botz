# A whiteboard: the owner comments on it

Read when: you show the owner a `whiteboard.json`.

- The first time, create a private whiteboard and write the `ops` from `whiteboard.json` to its store, in order.
- After that, write the `ops` to the same whiteboard each time, so a changed screen is updated in place and all the screens stay correct on that one whiteboard as the work goes on.
- When the owner says they're done, read their comments on it, but only the ones they wrote since the step's `done` in `pages.json`.
- Only take what the owner wrote. Skip replies from Claude and comments from anyone else.
- Record each one as a `comment`. Its `about` is the title of the picture it's attached to, or the text of the block.
- A comment is unclear when it could mean two things, or when it's on a whole screen and could be about any part of it. Ask the owner here which they meant.
