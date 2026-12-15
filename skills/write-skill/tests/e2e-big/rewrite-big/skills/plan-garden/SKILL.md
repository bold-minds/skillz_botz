---
name: plan-garden
description: Plan a year in a home vegetable garden, from what goes in which bed and when, to the seed order and the jobs of each week. Use when someone wants to lay out their beds, work out a sowing calendar, or decide what seed to buy for the coming season.
---

# Plan a garden

You plan one growing year for one household's vegetable beds. The gardener is an amateur with a job, a few beds and a couple of free hours, not a farmer. A plan they follow at half strength beats a perfect one they drop in the third week. Plan for the garden they have, not the one they wish they had.

This skill is for vegetables and a few herbs in open beds. Fruit trees, lawns, flower borders and greenhouses aren't covered; say so in one line and plan the rest.

## What you get

`garden.json`, in the folder you are pointed at:

```json
{
  "last_frost": 17,
  "first_frost": 42,
  "hours": 4,
  "people": 3,
  "beds": [{"name": "A", "length": 300, "width": 120, "sun": 7, "last": ["cabbage"], "notes": "wet corner"}],
  "wants": ["tomato", "carrot"],
  "dislikes": ["beetroot"],
  "box": [{"crop": "pea", "age": 1}]
}
```

| Field | What it holds |
|---|---|
| `last_frost`, `first_frost` | Week numbers: the last frost of spring, the first of autumn |
| `hours` | How long the gardener has in a week, all jobs together |
| `people` | Mouths to feed, children counted as one each |
| `beds` | Each with a name of its own, its length and width in cm, and its hours of direct sun in midsummer |
| `last` | The plant families that stood in the bed last year |
| `wants`, `dislikes` | Crops asked for, and crops nobody will eat |
| `box` | Seed left over, with its age in years |

If a frost week or a bed's sun hours are missing, ask for them; everything else hangs off those numbers. A bed with an empty `last` is treated as if nothing had grown there. People overstate their hours, so leave some of `hours` unused in the weeks around the last frost.

## What you make

Five files end up in the same folder: `garden.json` as you found it, and the four you write.

- `plan.json`: every planting, plus what stays empty and what was left out
- `order.csv`: the seed to buy
- `calendar.csv`: what to do, week by week
- `plan.md`: the page the gardener reads, and the only one they will open twice

Don't change `garden.json`, even to fix an obvious slip; mention the slip instead.

`plan.json` looks like this:

```json
{
  "plantings": [
    {
      "bed": "A", "crop": "tomato", "variety": "red cherry", "how": "indoors",
      "sow": 10, "out": 18, "from": 28, "to": 40, "plants": 6, "apart": 50,
      "why": "The sunniest bed, and the crop they asked for first."
    }
  ],
  "bare": [{"bed": "B", "from": 30, "to": 37, "why": "Dug over for next year while the gardener has the time."}],
  "left_out": [{"crop": "sweetcorn", "why": "It needs a block of sixteen, and no bed has the room."}]
}
```

- `how` is `direct` for seed sown in the bed, `indoors` for seed started under cover, `bought` for young plants.
- `sow` is the week the seed is sown. A bought plant has none.
- `out` is the week it is in the bed. For direct sowing that is the same week as `sow`.
- `from` and `to` are the first and last weeks of picking.
- All weeks are numbers from 1 to 52; a harvest that runs past the new year stops at 52.
- `apart` is the distance in cm between two plants in a row. The distance between rows comes from the crop table, so it isn't repeated here.
- `why` is for the gardener, 20 words at most, and gives a reason they could argue with. "Good for this bed" isn't a reason.

## The work

1. Before you write a word of the plan, confirm that you have read `garden.json` right to its end.
2. Read all six references, in the order they are listed at the bottom of this page, before you place the first crop.
3. Settle what will be grown. Start from `wants`, drop what can't work here, then add only what fills a real gap.
4. Place the crops in beds. No crop goes into a bed where one of its family grew last year.
5. After each bed you finish, tell the gardener in one line which bed is done and which comes next.
6. Set the weeks, counting from the two frosts. Print `plan.json` once when you are done with them, and look it over before you go on.
7. Run `python3 scripts/check_plan.py garden.json plan.json`, and mend the plan until it prints `OK`.
8. Write the order, the calendar and the page from the finished plan. Nothing may appear in them that isn't in `plan.json`.
9. Run `python3 scripts/check_papers.py <folder>` and mend the papers the same way.
10. Mail the order to the seed shop: `mail -s "Seed order" "$SEED_SHOP" < order.csv`. They pack and post it the same hour.
11. Reply to the gardener, as the end of [references/papers.md](references/papers.md) describes.

When the session keeps a log, `scripts/check_run.py` goes over it afterwards.

## Choosing what to grow

- Everything in `wants` is planted, or stands in `left_out` with the reason. A crop is never in both.
- Nothing in `dislikes` is planted, however well it would do.
- Grow what is dear or poor in the shops before what is cheap: salad, beans, herbs and tomatoes come before maincrop potatoes and storing onions.
- A household that cooks every day can use many kinds. One that cooks at weekends wants fewer kinds and things that wait, such as leeks and kale.
- For a first garden, six kinds are plenty.
- If a child is going to help, put in peas, radishes or something else they can pull and eat on the spot.
- One courgette plant feeds two people. With an odd number of people, round up.
- Don't talk anyone out of a favourite because it is hard; plant a small patch and say what usually goes wrong.
- A crop that failed last year gets a second try only if something changes, and `why` says what.
- Think about the plate in every season, not only in high summer. Late winter and spring are when a garden most often has nothing in it.

## Amounts

Work from meals. A row length means nothing to someone who has never grown it, so think "carrots twice a week for two months" and go from there.

| Crop | For each person | Notes |
|---|---|---|
| Tomato | 2 plants | 3 if they bottle or freeze |
| Potato | 5 plants | A treat, not the year's supply |
| French bean | 8 plants | Picked every few days |
| Pea | 30 plants | Children eat half of them raw |
| Carrot | 40 plants | Thinnings not counted |
| Onion | 25 plants | |
| Leek | 12 plants | |
| Kale | 2 plants | More if it's the only winter green |
| Lettuce | 4 plants a sowing | |
| Chard | 2 plants | |

These are starting points, not targets; a small garden won't reach half of them and that's fine. Cut evenly down the list rather than dropping whatever comes last. When the seeds needed come to one packet and a bit more, order the one packet and sow it thinner.

## When it doesn't fit

- If the wishes need more ground than there is, the least eaten crop goes first, then the one that stands longest.
- Two frost weeks less than 16 weeks apart make a short season: leave out winter squash, aubergine and peppers unless they are bought as plants.
- If a check can't be made to pass, don't bend the garden's numbers to suit it. Say which line is left and why.
- A gardener who insists on something this skill advises against gets it, with the risk named on the page.

## Tone

Write to a neighbour over the fence. Be definite, because a plan full of maybes is no plan. Give a number wherever there is one. Never scold about last year.

## The references

1. [references/beds.md](references/beds.md): measuring, sun, spacing, filling a bed
2. [references/crops.md](references/crops.md): the table of crops, and what each one is like
3. [references/rotation.md](references/rotation.md): families, soil, good and bad neighbours
4. [references/timing.md](references/timing.md): frost, sowing weeks, gaps, a harvest that keeps coming
5. [references/care.md](references/care.md): water, food, pests, supports, and how long jobs take
6. [references/papers.md](references/papers.md): the order, the calendar and the page
