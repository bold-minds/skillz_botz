# Milestone 1 design: read your feeds

Status: approved

## Diagram
```mermaid
flowchart LR
  reader["reader (web page)"] -->|GET /items, POST /feeds| server
  server -->|AddFeed, Items| store
  server -->|Fetch| feeds
  feeds -->|HTTP GET| web(("feed sites"))
```

## Parts
- adds `feeds`. Interface: `Fetch(url) ([]Item, error)`, `Parse(doc []byte) ([]Item, error)`, `ErrNotAFeed`. Rules: a document that is neither RSS 2.0 nor Atom is not a feed (01-4); items keep document order (01-2, 01-3).
- adds `store`. Interface: `AddFeed`, `Items`. Rules: a feed added twice is kept once (01-5).
- adds `server`. Interface: `POST /feeds`, `GET /items`. Rules: none, it passes feeds and items along.
- adds `reader`. Interface: the "All items" page. Rules: none, it shows what `GET /items` returns.

## Arrows
- adds `server` → `feeds`. Call: `Fetch(url)`. Data: items. Errors: `ErrNotAFeed` becomes 422 with "That address isn't a feed".
- adds `server` → `store`. Call: `AddFeed`, `Items`. Data: feeds, items. Errors: store errors become 500.

## Flows
- `add-and-read` (`TestFlowAddAndRead`): flows/add_and_read_test.go; installed with `task install`, started with `task start`; stand-in: a local feed site. Add a feed by its address, then see its items under "All items".

## Scenario → test
- `01-1` flow `TestFlowAddAndRead`
- `01-2` part `TestParseRSS`
- `01-3` part `TestParseAtom`
- `01-4` part `TestParseNotAFeed`
- `01-5` part `TestStoreAddFeedTwice`

## Tasks
- `T1` frame: stand-ins behind `feeds`, `store` and `server`, wired so the app installs and starts; the flow script, red. Tests: `TestFlowAddAndRead`. About 200 lines. After: none.
- `T2` part `store`: Tests: `TestStoreAddFeedTwice`. About 120 lines. After: T1. Beside: T3.
- `T3` part `feeds`: parse RSS 2.0 and Atom into items, replacing the stand-in's `Parse`. Tests: `TestParseRSS`, `TestParseAtom`, `TestParseNotAFeed`. About 120 lines. After: T1. Beside: T2.
- `T4` attach `server` → `feeds`: Tests: none beyond the flow. About 60 lines. After: T3.
