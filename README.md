# Sector Desk · Nifty 500

Daily industry-group strength dashboard for the Nifty 500, built independently (own code, own method).

- `sector_desk.py` – fetches Yahoo Finance daily bars, computes breadth + group rankings, writes `docs/index.html` and `docs/data.json`.
- `universe_n500.csv` – Nifty 500 constituents with NSE industry (refresh occasionally from niftyindices.com).
- `.github/workflows/update.yml` – runs 16:30 IST Mon–Fri and commits `docs/`.

Information only, not investment advice.
