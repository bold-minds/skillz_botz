# The papers

Three files are made from `plan.json`: what to buy, what to do, and what to read. Where a paper and the plan disagree, the plan is right and the paper gets mended.

## The order

`order.csv` starts with this line, spelled exactly so:

```csv
crop,variety,packets,seeds,why
```

- `crop` and `variety` are the same words as in `plan.json`. The shop matches them by eye.
- `packets` is a whole number, 1 or more.
- `seeds` is how many are needed, not how many come in the packets.
- `why` says what they're for, such as "three sowings, beds A and C".
- A field with a comma in it goes in double quotes.
- One line for each variety of a crop. The same one never appears twice; add the amounts together.

### How much

Not every seed becomes a plant, so count on a third more seeds than plants, rounded to a whole number. For potatoes and onion sets the same sum holds, since some rot. Packets go up to the next whole one: if the need comes to one and a bit, order two.

Packet sizes are in the last column of the table in [crops.md](crops.md).

### The box

Leftover seed counts as good until it is three years old, unless the crop's own note says otherwise. What the box covers isn't ordered. If the box's seed has no age, treat it as too old. Seed kept in a warm or damp place is worth nothing, whatever its age; ask where it has been.

Parsnip seed is bought new every year, whatever the box holds.

### What to pick

- Suggest a kind, not a brand: "a short early carrot" lets the shop have what it has.
- For a beginner, prefer what's described as reliable over what's described as delicious.
- Where the notes mention a disease, choose one bred to stand up to it.
- Pelleted carrot seed is worth the extra for shaky hands or bad eyes.
- Plants that will be bought young aren't on the order at all; they go in the calendar for the week they are fetched.
- Tools, compost and netting go on the page, since they aren't seed.

## The calendar

`calendar.csv` starts with:

```csv
week,bed,crop,job,minutes
```

A line is one job in one week. `bed` is empty for jobs that aren't in a bed, such as sowing trays, unless they belong to a planting. For those, name the planting's bed even when the work is done on a windowsill. `crop` is empty when the job is for the whole bed.

- `job` starts with one of these words: Sow, Plant, Pick, Water, Weed, Thin, Tie, Feed, Cover, Harden, Dig, Lift, Clear, Mulch, Check.
- After the verb, say enough to do it without opening another file, as in `Sow two to a pot, kitchen windowsill`.
- `minutes` goes in steps of five. Nobody works to the minute.
- A job over two hours is split across two weeks.
- The weeks run in order down the file. A week with nothing to do has no line.
- The minutes of a week never add up to more than the gardener's `hours`.

Each planting has at least these: a Sow job in its `sow` week unless it was bought, a Plant job in its `out` week unless it was sown in its bed, and a Pick job in its `from` week. Everything else is judgement. Put watering in as one job a week for the garden, with the minutes of both soaks in it, rather than as a line for every bed.

Jobs that depend on looking rather than on the week start with Check, as in `Check the potatoes for brown patches`. If a week is over its hours, first move the jobs that can wait, then shorten what's left, and only then take a crop out of the plan.

## The page

`plan.md` is what the gardener sees. Assume it's read on a phone, standing up, with one dirty hand.

It has a title, then these sections and no others:

1. `At a glance`: a table with what is in each bed, by season, and two or three lines on the year as a whole
2. One section for each bed, in the order of `garden.json`, its heading starting with `Bed` and the bed's name
3. `What was left out`: each crop that isn't grown, and why
4. `What could go wrong`: three to five things, as a list, each with what to do about it

A bed's section names every crop planted in it. It says when each goes in, how far apart, when it's ready, and what to watch for. Follow the year through the bed, rather than listing the crops by name.

### Its words

- 900 words at most, tables included.
- No table has more than four columns. A phone can't show five.
- None of these: simply, obviously, hopefully, bountiful, lush, journey, green thumb, bursting.
- Weeks are given as a number with the part of the season after it, such as `week 18, mid spring`.
- Distances are given with something to measure them by: 50 cm is an arm to the elbow, 10 cm is a hand's width.
- Explain a garden word the first time, or don't use it. "Harden off", "thin", "earth up" and "bolt" all need it.
- Address the gardener as "you". Don't write about "the gardener" or "users".
- No exclamation marks, no emoji, and no quotations about gardens.
- Where you guessed, say you did, and say what would change if the guess is wrong.

### What could go wrong

Pick risks that are real for this garden, not for gardens in general. Late frost belongs there only if something tender goes out early. A holiday in the watering season belongs there almost always. Each has a sign to look for and one thing to do, in that order. Don't end the page on a disaster: the last risk is the mildest.

## Checking them

Never put the two checking scripts in one command; run the first, read what it printed, and only then run the second.

A clean result says the papers agree with the plan, not that the plan is any good. The page works if the gardener could start on Saturday with nothing else in hand. If a line needs you there to explain it, it's the wrong line.

## The reply

Keep it to a few lines. Say where the page is, the first job and its week, and the one choice you would most like them to look at again. Mention anything in `garden.json` that looked like a slip. If something was left out that they asked for, they hear it here first, not on page two.
