# Third-Party Notices

Watchlist is licensed under the MIT License (see `LICENSE`). It uses and
integrates the following third-party projects and services, which remain the
property of their respective authors and are governed by their own terms.

## Runtime services and adapters

- **Degoog** by the degoog-org contributors
  (<https://github.com/degoog-org/degoog>), licensed under AGPL-3.0.
  Watchlist runs Degoog as a separate container and queries its HTTP search
  API; Degoog source code is not vendored into this repository.
- **SeleniumBase Scrapper** by jez500
  (<https://github.com/jez500/seleniumbase-scrapper>). Watchlist runs this
  separate Docker image as a browser-scraping fallback service.

## Data sources and services

- **Board Game Oracle** (<https://www.boardgameoracle.com>) provides the board
  game catalogue and store offer data used by board game watches.
- **Slickdeals** (<https://slickdeals.net>) provides the deal RSS feed used for
  matching Slickdeals posts.
- **Resend** (<https://resend.com>) delivers notification email.

Product names, store names, prices and other product data belong to their
respective owners. Watchlist is not affiliated with or endorsed by any of
these services.

## Fonts

- **Barlow** and **Barlow Semi Condensed**, Copyright 2017 The Barlow Project
  Authors (<https://github.com/jpt/barlow>), are self-hosted as WOFF2 files
  and licensed under the SIL Open Font License, Version 1.1. The full license
  text is in `licenses/OFL-Barlow.txt`.
