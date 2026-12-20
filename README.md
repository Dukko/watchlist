# Watchlist
One product URL or product name in, one email stream out.

- Board games (and Amazon board game URLs) route through Board Game Oracle, which
  already aggregates Amazon US plus 20+ board game shops. One poll covers all
  those offers.
- Other store URLs are read directly (JSON-LD, Open Graph price metadata), with
  a bundled SeleniumBase scraper container as a fallback for blocked or
  JS-rendered pages.
- Non-boardgames are also searched across other stores using the bundled Degoog
  instance; results are page-validated, matched by title, and kept only in the
  same currency as the primary store.
- Offer totals include known shipping costs. Known shipping is parsed from
  JSON-LD `shippingDetails`, Board Game Oracle shipping metadata, and page
  attributes such as AbeBooks `data-csa-c-shipping-cost`.
- Each watch also polls Slickdeals RSS for matching deal posts from the last
  `SLICK_MAX_AGE_DAYS` (default 7), and includes them in the same email.
- Email is sent via Resend from your verified sending domain.

## Run
```sh
docker compose up -d
```
Set the deployment URL and access controls in `.env`. The app can sit behind
your own auth proxy.

## Web app
- The add panel also takes a product name: it searches Board Game Oracle,
  All Systems Go Games and the web in parallel, ranks title matches
  heuristically, and shows the top 3 likely products to add in one click.
- Priority shelf strips put target hits first, then local-store matches and the
  closest target gaps.
- Search, status tabs (target hit, local store, Slickdeals matches, needs
  attention), source filter and sort stay in the URL so a refresh or action
  keeps the current view.
- Each watch expands into a store-offer table, price trail, note, and
  Slickdeals matches. Target, note, check-now and remove are inline.
- Refresh all runs in the background with live progress. Removing a watch is
  undoable for 7 days.
- Single self-contained `app.py`; CSS, JS and Barlow fonts are served by the
  app with no external assets. Light and dark follow the OS theme.

## How it decides
1. Fetch the submitted URL and take the product title.
2. Match that title against board game catalogue results (token overlap check).
3. If matched, watch Board Game Oracle's `price.list` offers for that game.
4. Otherwise, read `Product`/`Offer` JSON-LD or price meta tags from the page.
5. For direct items, search the web via Degoog for other store pages, validate
   each candidate page by title and price, and add up to
   `MULTI_STORE_MAX_STORES` same-currency offers.
6. For board games, also match the title on **All Systems Go Games**
   (`allsystemsgo.games`) and add its offer with a direct product link.
7. Rank and alert on total price (`item price + known shipping`). Shipping is
   shown with its source breakdown when known.
8. Email on initial add, new all-time low, target price hit, back in stock, and
   new Slickdeals matches.
9. Email a **Local store match** alert when All Systems Go Games has the item in
   stock and its total price is within `LOCAL_STORE_MATCH_PERCENT` or
   `LOCAL_STORE_MATCH_ABS` of the best price elsewhere.

Each item has a **Buy now** link to the best in-stock offer (Board Game Oracle's
store jump link or the direct store URL). Emails include the same link plus a
local-store line.

## MCP server
- Streamable HTTP JSON-RPC endpoint: `POST /mcp` on the app. Set `BASE_URL` and
  `MCP_PUBLIC_HOST` for your deployment. When `MCP_TOKEN` is set, cloud clients
  use `Authorization: Bearer <MCP_TOKEN>`; `MCP_PUBLIC_HOST` limits that host to
  `/mcp` and `/healthz`.
- Tools: `watchlist_add` (URL + optional target price), `watchlist_list`,
  `watchlist_check`, `watchlist_remove`.
- Local stdio bridge for OpenCode/Claude Desktop:

```jsonc
{
  "mcp": {
    "watchlist": {
      "type": "local",
      "command": ["python3", "/path/to/watchlist/mcp_stdio.py"]
    }
  }
}
```
Set `MCP_TOKEN` in `.env` and `WATCHLIST_MCP_TOKEN` in the bridge environment if
you want bearer-token auth; otherwise the endpoint relies on loopback or your
reverse-proxy access controls.

## Config (.env, mode 600)
- `RESEND_API_KEY`, `RESEND_FROM_EMAIL`, `NOTIFY_EMAIL`
- `PRICE_CHECK_MINUTES` (default 240), `SLICK_CHECK_MINUTES` (default 30)
- `MIN_DROP_PERCENT` (default 0, alerts on any new low)
- `LOCAL_STORE_NAME`, `LOCAL_STORE_BASE`, `LOCAL_STORE_MATCH_PERCENT` (default
  5), `LOCAL_STORE_MATCH_ABS` (default 2 USD)
- `DEGOOG_URL` (`http://degoog:4444/api/search`), `MULTI_STORE_ENABLED`,
  `MULTI_STORE_MAX_STORES` (default 4), `MULTI_STORE_MAX_CANDIDATES` (default
  10), `MULTI_STORE_BUDGET_SECONDS` (default 35),
  `MULTI_STORE_BROWSER_TIMEOUT_SECONDS` (default 15)
- `SLICK_MAX_AGE_DAYS` (default 7)
- `MCP_TOKEN` (optional bearer token for `/mcp`)
- `SCRAPER_URL` (`http://scraper:3000/api/article`)
- `BASE_URL`, `MCP_PUBLIC_HOST`
- `WATCHLIST_DATA_DIR` (host data directory for the watchlist service and
  Degoog data, default `./data`)

## Notes
- The stack is standalone: `watchlist`, `scraper`, and `degoog` share its own
  Compose network. `SCRAPER_URL` resolves to `http://scraper:3000/api/article`
  and `DEGOOG_URL` to `http://degoog:4444/api/search`.
- SQLite lives in the mounted data directory.

## Test
```sh
python3 -m unittest test_app.py
```

## Credits
- Board Game Oracle (<https://www.boardgameoracle.com>) for board game catalogue and store offers.
- Degoog (<https://github.com/degoog-org/degoog>) by the degoog-org contributors, AGPL-3.0, used as a separate search service.
- SeleniumBase Scrapper (<https://github.com/jez500/seleniumbase-scrapper>) by jez500, used as a separate scraper container.
- Slickdeals (<https://slickdeals.net>) for deal RSS data.
- Resend (<https://resend.com>) for email delivery.
- Barlow and Barlow Semi Condensed (<https://github.com/jpt/barlow>), Copyright 2017 The Barlow Project Authors, SIL Open Font License 1.1.

See `THIRD_PARTY_NOTICES.md` and `licenses/OFL-Barlow.txt` for details.

## License
MIT. See `LICENSE`.
