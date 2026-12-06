## In
- `totals.csv`: header line exactly `category,total`, then one line per category, `<category>,<total>`: the category lowercase, the total with exactly two decimals and no `$` or commas; largest total first, ties in alphabetical order; no other lines.
- `over-limit.csv`: header line exactly `date,category,amount`, then one line per purchase over 100.00, `<date>,<category>,<amount>`, in the same forms, earliest date first; only the header when there are none.
