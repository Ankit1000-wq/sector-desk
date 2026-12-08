"""Sector Desk core: data loading + all daily calculations (own code, own method).

Universe = Nifty Total Market (Nifty 500 + Microcap 250). Prices = Yahoo chart API.
Everything here is information/education only. No orders, no advice.
"""
from __future__ import annotations
import datetime as dt, math, os, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, requests

HERE = os.path.dirname(os.path.abspath(__file__))
UNI = os.path.join(HERE, "universe")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0"}
LIQ_CR = 10.0          # liquid = 20-day average turnover >= Rs 10 Cr

# Yahoo symbols that resolve for NSE indices (others are built as equal-weight baskets)
YH_INDEX = {"Nifty 50": "^NSEI", "Nifty Midcap 150": "NIFTYMIDCAP150.NS", "Nifty Smallcap 250": "NIFTYSMLCAP250.NS",
            "Nifty 500": "^CRSLDX", "Nifty Bank": "^NSEBANK", "IT": "^CNXIT", "Auto": "^CNXAUTO", "Pharma": "^CNXPHARMA",
            "FMCG": "^CNXFMCG", "Metal": "^CNXMETAL", "Realty": "^CNXREALTY", "Energy": "^CNXENERGY", "PSU Bank": "^CNXPSUBANK",
            "Infrastructure": "^CNXINFRA", "PSE": "^CNXPSE", "Consumption": "^CNXCONSUM", "MNC": "^CNXMNC"}
# NSE sector/thematic indices: display name -> constituent csv in universe/
SECTOR_IDX = {"Bank": "niftybank", "IT": "niftyit", "Auto": "niftyauto", "Pharma": "niftypharma", "FMCG": "niftyfmcg",
              "Metal": "niftymetal", "Realty": "niftyrealty", "Energy": "niftyenergy", "PSU Bank": "niftypsubank",
              "Media": "niftymedia", "Infrastructure": "niftyinfra", "Healthcare": "niftyhealthcare",
              "Oil & Gas": "niftyoilgas", "India Defence": "niftyindiadefence", "India Tourism": "niftyindiatourism",
              "India Manufacturing": "niftyindiamanufacturing", "Consumption": "niftyconsumption",
              "Commodities": "niftycommodities", "PSE": "niftypse", "MNC": "niftymnc",
              "MidSmall Healthcare": "niftymidsmallhealthcare", "Mobility": "niftymobility",
              "India Digital": "niftyindiadigital", "Consumer Durables": "niftyconsumerdurables"}
CAPS = [("Large cap", "nifty100"), ("Mid cap", "midcap150"), ("Small cap", "smallcap250"), ("Micro cap", "microcap250")]


def now_ist():
    return dt.datetime.now(IST)


def session_closed(now=None):
    now = now or now_ist()
    return now.weekday() >= 5 or now.time() >= dt.time(15, 45)


def fetch(sym, rng="1y", interval="1d", tries=4):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
    for i in range(tries):
        try:
            r = requests.get(url, params={"interval": interval, "range": rng}, headers=UA, timeout=25)
            if r.status_code == 429:
                time.sleep(2 + 3 * i); continue
            if r.status_code != 200:
                return None
            res = r.json()["chart"]["result"]
            if not res: return None
            res = res[0]; q = res["indicators"]["quote"][0]
            idx = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert("Asia/Kolkata").tz_localize(None)
            if interval == "1d": idx = idx.normalize()
            df = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"], "v": q["volume"]}, index=idx)
            df = df[~df.index.duplicated(keep="last")].dropna(subset=["c"])
            return df
        except Exception:
            time.sleep(1 + i)
    return None


def read_csv(name):
    return pd.read_csv(os.path.join(UNI, name + ".csv"))


def load_universe():
    u = read_csv("totalmarket")
    u = u[u.Series == "EQ"].drop_duplicates("Symbol").set_index("Symbol")
    u["cap"] = "Micro cap"
    for name, f in CAPS:
        for s in read_csv(f).Symbol: 
            if s in u.index: u.loc[s, "cap"] = name
    return u


def pct_rank_df(df):
    return df.rank(axis=1, pct=True) * 100


def load_market(limit=None, log=print):
    """Fetch and align everything. Returns dict of DataFrames + metadata."""
    uni = load_universe()
    syms = list(uni.index)[: limit or None]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda s: fetch(s + ".NS"), syms))
    bars = {s: d for s, d in zip(syms, res) if d is not None and len(d) >= 30}
    patched = patch_missing_days(bars, now_ist())
    missing = [s for s in syms if s not in bars]
    names = list(YH_INDEX)
    with ThreadPoolExecutor(4) as ex:
        ires = dict(zip(names, ex.map(lambda n: fetch(YH_INDEX[n]), names)))
    closed = session_closed()
    today = now_ist().date()
    def trim(d):
        if d is None: return None
        if not closed and len(d) and d.index[-1].date() == today: d = d.iloc[:-1]   # drop in-progress bar
        return d
    bars = {s: trim(d) for s, d in bars.items()}
    ires = {n: trim(d) for n, d in ires.items()}
    P = {k: pd.DataFrame({s: getattr(d, k) for s, d in bars.items()}).sort_index() for k in "ohlcv"}
    cnt = P["c"].notna().sum(axis=1)
    keep = cnt >= 0.6 * cnt.max()
    for k in P: P[k] = P[k][keep]
    live = P["c"].iloc[-1].notna()
    stale = list(P["c"].columns[~live])
    for k in P: P[k] = P[k].loc[:, live]
    # keep indices on the same completed-session calendar as the stocks
    last_done = P["c"].index[-1]
    ires = {n: (d[d.index <= last_done] if d is not None else None) for n, d in ires.items()}
    return dict(uni=uni, P=P, idx=ires, missing=missing, stale=stale, closed=closed, patched=patched)


def _agg_5m(sym, day):
    """Build one daily OHLCV row for `day` from Yahoo 5-minute bars (session 09:15-15:30)."""
    i = fetch(sym + ".NS", rng="5d", interval="5m", tries=3)
    if i is None or i.empty: return None
    x = i[(i.index.normalize() == day) & (i.index.time < dt.time(15, 30)) & (i.index.time >= dt.time(9, 15))]
    if len(x) < 10: return None
    return dict(o=float(x.o.iloc[0]), h=float(x.h.max()), l=float(x.l.min()), c=float(x.c.iloc[-1]), v=float(x.v.sum()))


def patch_missing_days(bars, now):
    """Yahoo sometimes omits a completed daily bar for part of the universe (seen for 7 Dec 2026: ~316 of 744 stocks).
    Rebuild those stock-days from 5-minute bars. Only COMPLETED sessions are patched (never today's in-progress session).
    Reference calendar = Nifty 50 index daily bars."""
    ref = fetch("^NSEI", rng="1mo", tries=3)
    if ref is None or ref.empty: return {}
    today = pd.Timestamp(now.date())
    done_today = now.time() >= dt.time(15, 45)
    sessions = [d for d in ref.index if d < today or done_today]
    sessions = sessions[-6:]
    stats = {}
    for day in sessions:
        need = [s for s, d in bars.items() if day not in d.index and len(d) and d.index[0] < day]
        if not need: continue
        with ThreadPoolExecutor(8) as ex:
            rows = list(ex.map(lambda s: _agg_5m(s, day), need))
        n = 0
        for s, r in zip(need, rows):
            if r is None: continue
            bars[s] = pd.concat([bars[s], pd.DataFrame([r], index=[day])]).sort_index()
            n += 1
        stats[str(day.date())] = dict(missing=len(need), patched=n)
    return stats


def basket(C, cols):
    """Equal-weight index (rebased 100) from daily returns of the given columns."""
    r = C[cols].pct_change().mean(axis=1).fillna(0)
    return (1 + r).cumprod() * 100


def calc(M, log=print):
    P, uni = M["P"], M["uni"]
    O, H, L, C, V = (P[k] for k in "ohlcv")
    asof = C.index[-1]
    X = dict(asof=asof, dates=C.index)
    ma10, ma20, ma50, ma200 = (C.rolling(n, min_periods=n).mean() for n in (10, 20, 50, 200))
    ema21 = C.ewm(span=21, adjust=False, min_periods=21).mean()
    hi52 = H.rolling(250, min_periods=120).max(); lo52 = L.rolling(250, min_periods=120).min()
    turn = (C * V)
    t20 = turn.rolling(20, min_periods=10).mean() / 1e7        # Rs Cr
    liq = (t20.iloc[-1] >= LIQ_CR)
    r21 = C / C.shift(21) - 1; r63 = C / C.shift(63) - 1; r126 = C / C.shift(126) - 1; r5 = C / C.shift(5) - 1; r10 = C / C.shift(10) - 1
    rs = (pct_rank_df(r63) + pct_rank_df(r126)) / 2
    a10 = (C > ma10).where(ma10.notna()); a20 = (C > ma20).where(ma20.notna())
    a50 = (C > ma50).where(ma50.notna()); a200 = (C > ma200).where(ma200.notna())
    near = (C >= 0.95 * hi52).where(hi52.notna())
    ret1 = C.pct_change()
    # new highs / lows (intraday, window excludes today)
    def hl(n):
        mp = min(n, 200)
        ph = H.shift(1).rolling(n, min_periods=mp).max(); pl = L.shift(1).rolling(n, min_periods=mp).min()
        return (H > ph).sum(axis=1), (L < pl).sum(axis=1)
    h1, l1 = hl(21); h6, l6 = hl(126); h52, l52 = hl(250)
    big_up = ((r21 >= 0.15)).sum(axis=1); big_dn = ((r21 <= -0.15)).sum(axis=1)
    mk = pd.DataFrame({"p10": a10.mean(axis=1) * 100, "p20": a20.mean(axis=1) * 100, "p50": a50.mean(axis=1) * 100,
                       "p200": a200.mean(axis=1) * 100, "h1": h1, "l1": l1, "h6": h6, "l6": l6, "h52": h52, "l52": l52,
                       "n1": h1 - l1, "n6": h6 - l6, "n52": h52 - l52, "thrust": big_up - big_dn,
                       "adv": (ret1 > 0).sum(axis=1), "dec": (ret1 < 0).sum(axis=1), "n": C.notna().sum(axis=1)})
    mk = mk.iloc[130:] if len(mk) > 200 else mk   # drop the warm-up rows where MAs are NaN
    d5 = mk.p50 - mk.p50.shift(5)
    def read_label(p, d):
        if p >= 65: return "strength"
        if p >= 50: return "healthy" if (d >= 0 or p >= 58) else "mixed"
        if p >= 38: return "mixed" if d >= 0 else "soft"
        if p >= 22: return "soft"
        return "weak"
    mk["read"] = [read_label(p, d if not math.isnan(d) else 0) for p, d in zip(mk.p50, d5)]
    X["mk"] = mk
    # ---------- stock table ----------
    last = C.iloc[-1]
    st = pd.DataFrame({"name": uni["Company Name"].reindex(C.columns), "group": uni.Industry.reindex(C.columns),
                       "cap": uni.cap.reindex(C.columns), "px": last, "d1": ret1.iloc[-1] * 100, "w1": r5.iloc[-1] * 100,
                       "m1": r21.iloc[-1] * 100, "r10": r10.iloc[-1] * 100, "off": (last / hi52.iloc[-1] - 1) * 100,
                       "rs": rs.iloc[-1], "turn": t20.iloc[-1], "liq": liq,
                       "a50": a50.iloc[-1], "a20": a20.iloc[-1], "a200": a200.iloc[-1], "near": near.iloc[-1]})
    # momentum leader: strong RS, uptrend, close to highs
    st["leader"] = (st.rs >= 80) & (st.a50 == 1) & (st.off >= -15) & st.liq
    # extended: far above 21 EMA
    ext = (last / ema21.iloc[-1] - 1) * 100
    st["ext"] = ext
    # --- daily setups (education only) ---
    rng = (H - L) / C
    rng5, rng20 = rng.rolling(5).mean().iloc[-1], rng.rolling(20).mean().iloc[-1]
    v5, v20 = V.rolling(5).mean().iloc[-1], V.rolling(20).mean().iloc[-1]
    hh20 = H.rolling(20).max().iloc[-1]
    trend = (last > ma50.iloc[-1]) & ((ma50.iloc[-1] > ma200.iloc[-1]) | ma200.iloc[-1].isna() & (ma50.iloc[-1] > ma50.shift(10).iloc[-1])) & (st.rs >= 60)
    tight = trend & (last >= 0.97 * hh20) & (rng5 <= 0.8 * rng20) & (v5 <= v20) & (ext <= 12)
    low3 = L.iloc[-3:].min()
    pull = trend & (ma50.iloc[-1] > 0) & (last < 0.97 * hh20) & (last >= 0.88 * hh20) & (low3 <= ema21.iloc[-1] * 1.015) & (last >= ema21.iloc[-1] * 0.99) & (v5 <= v20 * 1.0) & (ema21.iloc[-1] > ma50.iloc[-1])
    st["setup"] = np.where(st.liq & tight, "tight", np.where(st.liq & pull, "pullback", ""))
    # weekly setups
    W = {k: P[k].resample("W-FRI").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}[k]) for k in "ohlcv"}
    wc, wh, wl = W["c"], W["h"], W["l"]
    wma10, wma30 = wc.rolling(10).mean(), wc.rolling(30, min_periods=26).mean()
    wr = (wh - wl) / wc
    wr3, wr10 = wr.rolling(3).mean().iloc[-1], wr.rolling(10).mean().iloc[-1]
    whh26 = wh.rolling(26, min_periods=20).max().iloc[-1]
    wlast = wc.iloc[-1]
    wtrend = (wlast > wma10.iloc[-1]) & ((wma10.iloc[-1] > wma30.iloc[-1]) | wma30.iloc[-1].isna())
    st["wsetup"] = st.liq & wtrend & (wlast >= 0.93 * whh26) & (wr3 <= 0.9 * wr10) & (st.rs >= 55)
    X["stocks"] = st
    X["wk_asof"] = W["c"].index[-1]
    # ---------- groups ----------
    ind = st.group
    groups = [g for g, n in ind[st.liq].value_counts().items() if n >= 6]
    liqc = list(st.index[st.liq])
    gs = {}
    for g in groups:
        cols = [c for c in liqc if ind[c] == g]
        a = a50[cols].mean(axis=1) * 100; nh = near[cols].mean(axis=1) * 100; r = rs[cols].median(axis=1); a2 = a20[cols].mean(axis=1) * 100
        gs[g] = pd.DataFrame({"a50": a, "nh": nh, "rs": r, "a20": a2, "score": 0.35 * a + 0.25 * nh + 0.40 * r})
    scores = pd.DataFrame({g: gs[g].score for g in groups}).dropna(how="any").iloc[-90:]
    ranks = scores.rank(axis=1, ascending=False, method="min")
    X["gs"], X["gscores"], X["granks"], X["groups"] = gs, scores, ranks, groups
    # ---------- extra series needed by the pages ----------
    X.update(dict(O=O, H=H, L=L, C=C, V=V, a50=a50, a20=a20, near=near, rs=rs, ret1=ret1, t20=t20, turn=turn, ema21=ema21,
                  ma50=ma50, hi52=hi52, r21=r21, r63=r63, r126=r126, r5=r5, r10=r10, liq=liq, W=W, ma20=ma20, ma10=ma10, ma200=ma200))
    return X
