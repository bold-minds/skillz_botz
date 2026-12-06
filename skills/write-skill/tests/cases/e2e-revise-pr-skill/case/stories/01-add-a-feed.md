# Add a feed

Shows: someone adds a feed by its address and its items show under "All items".

Design: `screens.html#all-items`

## Journey
Given a feed site with two items
When they add the feed by its address
Then both items show under "All items", newest first

## Scenarios
1. Given a feed site, when they add it by its address, then its items show under "All items". (R1, R2)
2. Given an RSS 2.0 feed, when it is read, then each item keeps its title, link and date. (R1)
3. Given an Atom feed, when it is read, then each entry keeps its title, link and date. (R1)
4. Given "That address isn't a feed" (a web page, not XML, or empty), when they add it, then they are told, so they check the address. (R1 *)
5. Given a feed already added, when they add it again, then it is kept once. (R1 *)

## Changelog
