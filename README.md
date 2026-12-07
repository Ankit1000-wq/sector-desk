# Sector Desk · Nifty Total Market

Own-built dashboards (not a copy of any other site): `docs/index.html` (Sector Desk) and `docs/swing.html` (Swing Desk).

- `sector_desk.py` – full build; `--flow` rebuilds only the intraday money-flow block and `docs/flow.json`.
- `sd_core.py` data + daily calcs, `sd_derive.py` tables, `sd_flow.py` intraday money flow (5-min bars), `sd_pages.py` HTML.
- `universe/` – NSE index constituent lists (Nifty 100/Midcap 150/Smallcap 250/Microcap 250/Total Market and sector indices) and `ids.json` chart ids.
- Workflows: full build 16:30 IST Mon–Fri; money flow every 30 min 09:45–15:15 IST + 15:30 IST.

Information and education only, not investment advice.
