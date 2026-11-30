# How Benchmark 5 is scored

This document is the full scoring process. The [README](README.md) has the results and the overview; the code is `src/score.py`, and `src/tests/test_score.py` checks it on the ground truth and on known mistakes.

## 1. What a provider returns

A provider's answer for a packet is a list of pieces. Each piece has the pages it holds and a type from the filing rules ([`data/taxonomy.json`](data/taxonomy.json)). The provider's adapter builds that list from the raw response. A type the rules don't know counts as no type.

## 2. What gets scored

Every page of every packet except blank pages (the back of a single-sided sheet): 124 pages in 70 documents. Each page belongs to exactly one document, and each document has one type.

## 3. Is a page right?

Each type in the filing rules is one schema and one team's queue, so what the business needs is every page under the right type.

| Outcome | When |
|---|---|
| Right | The piece holding the page has the type of the page's document |
| Wrong | The piece has another type, or no type the rules know. A page held by two pieces of different types is also wrong |
| Missing | The page is in no piece |

The headline is the **share of pages sent to the right type**. Pages sent to the wrong type are the wrong and missing pages together, and the documents with every page right are counted beside the headline.

Documents that match no type in the rules have the type Other and go to intake review. A page of such a document filed under a type it resembles is wrong: it has reached a team that isn't expecting it.

## 4. Boundaries

Where a provider puts the boundaries doesn't count against it as long as the type is right. Two pay stubs returned as one pay-stub piece still reach the pay-stub schema, and a schema written as a list extracts both. Two counts are reported for information only:

- **Not separated:** documents that share a piece with a neighbour of the same type.
- **Split:** documents spread over two or more pieces of their own type.

## 5. What makes a page hard

Every page in the ground truth carries a `challenge`, the main reason it's hard to route, and the score is broken down by it: near-miss, inside page, weak title, fax cover sheet, look-alike, or none. [The data README](data/README.md#what-makes-a-page-hard) defines each and lists the pages. The tags come from the plan each packet is generated from, not from any provider's result.

## 6. Provider configuration

Each provider gets the same filing rules: every type's name and one-line description, including Other and the fax cover sheet. The adapter decides how to send them and which endpoint to use, citing the provider's documentation. One configuration per kind of file, with nothing specific to a packet.

Unsiloed's splitter returns one file per category with no page numbers, so its adapter finds each returned page in the packet by the page image's bytes. All 124 pages matched exactly, so no page is scored on a guess about where it came from.

## 7. Limitations

- The dataset is small and built around hard pages (see the README).
- A page is scored on its type only. Whether the right pages of a long document stay together in one piece is reported, not scored.
- Each provider was run once.
