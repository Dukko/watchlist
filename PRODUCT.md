# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The user, checking their own price watches in a quick daily pass on desktop or phone. They want to know what dropped, what hit its target, whether the local game store has it, and where to buy it without opening each product page.

## Product Purpose

Track product URLs and send an email when a better price appears. The web app is the control surface: add a watch, scan current prices and targets, compare store offers, refresh a watch, and remove it. Success means a price decision takes seconds, not a spreadsheet or a store-by-store check.

## Positioning

Board games and Amazon board-game URLs route through Board Game Oracle, combining Amazon with 20+ specialist shops and All Systems Go Games in one watch. Other stores are read directly, with Slickdeals matching and email alerts in the same stream. The web app is the one place to see the combined offers and act on them.

## Operating Context

Personal single-user tool, normally self-hosted behind access controls. Checks run automatically every few hours, with manual "check now" available. Email is the alert channel. MCP tools expose the same watchlist to AI clients.

## Capabilities and Constraints

- Add a watch from a product URL with an optional target price in USD.
- Each watch stores title, source, current lowest in-stock price, all-time lowest, target, target-hit state, last check, last error, offers, and Slickdeals matches.
- Offers carry store, price, currency, availability, shipping text, URL, and a local-store flag.
- Existing server-rendered Python `http.server` + SQLite app. No frontend build step, no external JS dependencies, restrictive CSP (`default-src 'self'`).
- Existing endpoints: `POST /add`, `POST /check/<id>`, `POST /delete/<id>`, MCP `/mcp`, `/healthz`.
- Email and MCP behaviour must keep working.

## Brand Commitments

None binding. Existing teal-neutral utility styling is evidence of the job, not an identity to preserve.

## Evidence on Hand

- Local SQLite database with real watches and offers.
- Existing app in `app.py`, tests in `test_app.py`, deployment in `compose.yaml`.
- No brand assets, photography, or testimonials exist and none should be fabricated.

## Product Principles

- Answer "should I buy now?" before showing everything else.
- Trust the data: show when it was checked, what failed, and which store is selling.
- Dense where it helps comparison, quiet where it does not.
- Keep routine actions one click and reversible where practical.
- Never hide the local store or the target gap.

## Accessibility & Inclusion

Standard practical web accessibility: keyboard-operable controls, clear focus states, semantic landmarks, readable contrast in light and dark, and layouts that work on a phone.
