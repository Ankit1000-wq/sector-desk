#!/usr/bin/env python3
"""Sector Desk (own build): industry-group strength dashboard for the Nifty 500.

Data: Yahoo chart API daily bars (no key). Universe + industry: universe_n500.csv.
Output: docs/index.html + docs/data.json  (static, deploy anywhere).
Analysis/information only. Not advice. No orders placed.

Usage: python3 sector_desk.py [--out site] [--limit N]
"""
from __future__ import annotations
import argparse, csv, datetime as dt, html, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, requests

HERE = os.path.dirname(os.path.abspath(__file__))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0"}
INDICES = [("Nifty 50", "^NSEI"), ("Nifty Midcap 150", "NIFTYMIDCAP150.NS"),
           ("Nifty Smallcap 250", "NIFTYSMLCAP250.NS"), ("Nifty Bank", "^NSEBANK")]
MIN_GROUP = 4          # groups smaller than this are not ranked
SESS = 5               # rank-change window
W = dict(a50=0.35, nh=0.25, rs=0.40)   # composite weights


def fetch(sym: str, rng="1y", tries=4):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
    for i in range(tries):
        try:
            r = requests.get(url, params={"interval": "1d", "range": rng}, headers=UA, timeout=20)
            if r.status_code == 429:
                time.sleep(2 + 3 * i); continue
            if r.status_code != 200:
                return None
            res = r.json()["chart"]["result"]
            if not res: return None
            res = res[0]; q = res["indicators"]["quote"][0]
            idx = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert("Asia/Kolkata").tz_localize(None).normalize()
            df = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"], "v": q["volume"]}, index=idx)
            df = df[~df.index.duplicated(keep="last")].dropna(subset=["c"])
            return df
        except Exception:
            time.sleep(1 + i)
    return None


def pct_rank(s: pd.Series) -> pd.Series:
    return s.rank(pct=True) * 100


def build(limit=None):
    uni = pd.read_csv(os.path.join(HERE, "universe_n500.csv"))
    uni = uni[uni.Series == "EQ"].drop_duplicates("Symbol")
    if limit: uni = uni.head(limit)
    syms = list(uni.Symbol)
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda s: fetch(s + ".NS"), syms))
    bars = {s: d for s, d in zip(syms, res) if d is not None and len(d) >= 60}
    missing = [s for s in syms if s not in bars]
    with ThreadPoolExecutor(4) as ex:
        ires = list(ex.map(lambda t: fetch(t[1]), INDICES))
    C = pd.DataFrame({s: d.c for s, d in bars.items()}).sort_index()
    H = pd.DataFrame({s: d.h for s, d in bars.items()}).reindex(C.index)
    L = pd.DataFrame({s: d.l for s, d in bars.items()}).reindex(C.index)
    V = pd.DataFrame({s: d.v for s, d in bars.items()}).reindex(C.index)
    # trading calendar = dates where most of the universe printed (drops stray holiday rows)
    cnt = C.notna().sum(axis=1)
    C = C[cnt >= 0.6 * cnt.max()]; H = H.reindex(C.index); L = L.reindex(C.index); V = V.reindex(C.index)
    asof = C.index[-1]
    # drop stocks with no bar on the latest session (stale/suspended): never forward-fill
    live = C.iloc[-1].notna()
    stale = list(C.columns[~live]); C = C.loc[:, live]; H = H[C.columns]; L = L[C.columns]; V = V[C.columns]

    ma20, ma50, ma200 = (C.rolling(n, min_periods=n).mean() for n in (20, 50, 200))
    hi52 = H.rolling(250, min_periods=120).max(); lo52 = L.rolling(250, min_periods=120).min()
    near = (C >= 0.95 * hi52)                       # within 5% of 52w high
    r63 = C / C.shift(63) - 1; r126 = C / C.shift(126) - 1
    rs = (pct_rank_df(r63) + pct_rank_df(r126)) / 2  # per-date percentile vs universe, 0-100
    a50 = (C > ma50).where(ma50.notna()); a200 = (C > ma200).where(ma200.notna()); a20 = (C > ma20).where(ma20.notna())
    pct = lambda m: m.mean(axis=1) * 100
    # 1m / 6m highs & lows (intraday, excluding today in the lookback window)
    def hl(n):
        mp = min(n, 200)
        ph = H.shift(1).rolling(n, min_periods=mp).max(); pl = L.shift(1).rolling(n, min_periods=mp).min()
        return (H > ph).sum(axis=1), (L < pl).sum(axis=1)
    h1, l1 = hl(21); h6, l6 = hl(126); h52, l52 = hl(250)
    ret1 = C.pct_change(); adv = (ret1 > 0).sum(axis=1); dec = (ret1 < 0).sum(axis=1)
    mkt = pd.DataFrame({"a50": pct(a50), "a200": pct(a200), "a20": pct(a20), "h1": h1, "l1": l1, "h6": h6, "l6": l6,
                        "h52": h52, "l52": l52, "adv": adv, "dec": dec})

    ind = uni.set_index("Symbol").Industry.reindex(C.columns)
    groups = [g for g, n in ind.value_counts().items() if n >= MIN_GROUP]
    dates = list(C.index[-(SESS + 1):])
    rows = {}   # group -> list of per-date metric dicts
    for g in groups:
        cols = ind.index[ind == g]
        rows[g] = {}
        for d in dates:
            a = a50.loc[d, cols].dropna(); n = near.loc[d, cols].where(hi52.loc[d, cols].notna()).dropna()
            r = rs.loc[d, cols].dropna(); a2 = a20.loc[d, cols].dropna()
            m = dict(a50=a.mean() * 100 if len(a) else np.nan, nh=n.mean() * 100 if len(n) else np.nan,
                     rs=r.median() if len(r) else np.nan, a20=a2.mean() * 100 if len(a2) else np.nan)
            m["score"] = W["a50"] * m["a50"] + W["nh"] * m["nh"] + W["rs"] * m["rs"]
            rows[g][d] = m
    # rank per date
    rank = {}
    for d in dates:
        sc = pd.Series({g: rows[g][d]["score"] for g in groups}).dropna().sort_values(ascending=False)
        for i, g in enumerate(sc.index, 1): rank[(g, d)] = i
    # stock table
    turn = (C * V).rolling(20, min_periods=10).mean().iloc[-1] / 1e7   # ₹ Cr, 20d avg
    last = C.iloc[-1]; prev = C.iloc[-2]; w1 = C.iloc[-6] if len(C) > 6 else C.iloc[0]
    stocks = pd.DataFrame({"ind": ind, "px": last, "d1": (last / prev - 1) * 100, "w1": (last / w1 - 1) * 100,
                           "m1": (last / C.iloc[-22] - 1) * 100 if len(C) > 22 else np.nan,
                           "off": (last / hi52.iloc[-1] - 1) * 100, "rs": rs.iloc[-1], "turn": turn,
                           "a50": a50.iloc[-1], "a200": a200.iloc[-1]})
    # index moves
    idx = []
    for (name, sym), d in zip(INDICES, ires):
        if d is None or len(d) < 3: idx.append(dict(name=name, ok=False)); continue
        c = d.c
        idx.append(dict(name=name, ok=True, last=float(c.iloc[-1]), date=str(c.index[-1].date()),
                        d1=float((c.iloc[-1] / c.iloc[-2] - 1) * 100),
                        w1=float((c.iloc[-1] / c.iloc[-6] - 1) * 100) if len(c) > 6 else None,
                        m1=float((c.iloc[-1] / c.iloc[-22] - 1) * 100) if len(c) > 22 else None,
                        off=float((c.iloc[-1] / d.h.max() - 1) * 100)))
    return dict(asof=asof, dates=dates, groups=groups, rows=rows, rank=rank, stocks=stocks, mkt=mkt,
                idx=idx, n=len(C.columns), missing=missing, stale=stale, ind=ind)


def pct_rank_df(df):
    return df.rank(axis=1, pct=True) * 100


def verdict(rc, ds):
    if rc >= 2 or (rc >= 1 and ds >= 4): return "Improving"
    if rc <= -2 or (rc <= -1 and ds <= -4): return "Weakening"
    return "Steady"


def f(x, d=0, sign=False):
    if x is None or (isinstance(x, float) and math.isnan(x)): return "–"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def assemble(R):
    d0, dN = R["dates"][-1], R["dates"][0]
    out = []
    for g in R["groups"]:
        now, then = R["rows"][g][d0], R["rows"][g][dN]
        r0, r5 = R["rank"].get((g, d0)), R["rank"].get((g, dN))
        if r0 is None: continue
        rc = (r5 - r0) if r5 else 0
        ds = now["score"] - then["score"] if not math.isnan(then["score"]) else 0
        st = R["stocks"][R["stocks"].ind == g]
        liq = st[st.turn >= 10].sort_values("rs", ascending=False)
        out.append(dict(group=g, n=len(st), rank=r0, rank5=r5, rc=rc, verdict=verdict(rc, ds), score=now["score"],
                        dscore=ds, a50=now["a50"], da50=now["a50"] - then["a50"], nh=now["nh"], dnh=now["nh"] - then["nh"],
                        rs=now["rs"], steam="Holding" if (now["a20"] >= 50 and (R["rank"].get((g, R["dates"][-3]), r0) - r0) >= -1) else "Fading",
                        d1=st.d1.mean(), w1=st.w1.mean(), m1=st.m1.mean(),
                        top=[dict(sym=i, **{k: float(v) for k, v in row.items() if k in ("px", "d1", "w1", "off", "rs", "turn")})
                             for i, row in liq.head(5).iterrows()], small=len(st) < 8))
    out.sort(key=lambda x: x["rank"])
    return out


def market_line(R, G):
    m = R["mkt"].iloc[-1]
    a50 = m.a50
    tone = "Strong" if a50 >= 65 else "Healthy" if a50 >= 55 else "Mixed" if a50 >= 40 else "Weak" if a50 >= 25 else "Very weak"
    t = G[:3]
    s = (f"{a50:.0f}% of Nifty 500 stocks sit above their 50-day average and {m.a200:.0f}% above the 200-day. "
         f"{int(m.h1)} stocks hit a one-month high against {int(m.l1)} one-month lows; {int(m.h6)} reached six-month highs against {int(m.l6)} lows. "
         f"{t[0]['group']} leads the group table, followed by {t[1]['group']} and {t[2]['group']}. "
         f"{int(m.adv)} advanced and {int(m.dec)} declined on the day.")
    return tone, s


def theme_text(G, asof=""):
    imp = [g for g in G if g["verdict"] == "Improving"]
    wk = [g for g in G if g["verdict"] == "Weakening"]
    paras = []
    top1 = G[0]
    best = [top1] + [g for g in imp if g["rank"] <= 8 and g is not top1][:2]
    for i, g in enumerate(best):
        mv = f"up {g['rc']} places" if g["rc"] > 0 else f"down {-g['rc']} places" if g["rc"] < 0 else "unchanged"
        if i == 0:
            paras.append(f"{g['group']} ranks {g['rank']} of {len(G)} industry groups at the {{ASOF}} close, {mv} in five sessions. "
                         f"{g['a50']:.0f}% of its stocks are above their 50-DMA ({g['da50']:+.0f} points) and {g['nh']:.0f}% are within 5% of a 52-week high ({g['dnh']:+.0f} points), with a median RS of {g['rs']:.0f}. The verdict is {g['verdict']}.")
        else:
            paras.append(f"{g['group']} is also {g['verdict']}: it ranks {g['rank']} of {len(G)}, {mv}, with {g['a50']:.0f}% of stocks above the 50-DMA ({g['da50']:+.0f} points), {g['nh']:.0f}% near a 52-week high ({g['dnh']:+.0f} points) and a median RS of {g['rs']:.0f}.")
    paras.append("The steam check shows " + ", ".join(f"{g['steam']} for {g['group']}" for g in best) + ".")
    if wk:
        w = sorted(wk, key=lambda g: g["rc"])[:2]
        paras.append("Fading: " + "; ".join(f"{g['group']} (rank {g['rank5']} → {g['rank']}, {g['a50']:.0f}% above 50-DMA)" for g in w) + ".")
    return [p.replace("{ASOF}", asof) for p in paras], best


CSS = """
:root{--bg:#0b0d10;--card:#13171c;--line:#222932;--tx:#e8ecf1;--mut:#8b96a5;--g:#3ddc84;--r:#ff6b6b;--a:#f5b94a;--b:#6ea8ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.55 -apple-system,Inter,Segoe UI,Roboto,sans-serif}
.w{max-width:1040px;margin:0 auto;padding:18px 14px 60px}h1{font-size:26px;margin:6px 0 2px}h2{font-size:20px;margin:34px 0 4px}
.sub{color:var(--mut);font:13px ui-monospace,Menlo,monospace}.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:12px 0}
.g{color:var(--g)}.r{color:var(--r)}.a{color:var(--a)}.m{color:var(--mut)}.tag{display:inline-block;padding:2px 9px;border-radius:99px;font-size:12px;border:1px solid var(--line)}
.ix{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}.ix div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.ix b{display:block;font-size:12px;color:var(--mut);font-weight:500}.ix span{font-size:20px;font-weight:600}
.tw{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;font-size:14px;min-width:560px}
th{font:11px ui-monospace,Menlo,monospace;color:var(--mut);text-transform:uppercase;text-align:right;padding:8px 8px;border-bottom:1px solid var(--line);font-weight:500;white-space:nowrap}
td{padding:9px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
th:first-child,td:first-child{text-align:left}td.l,th.l{text-align:left}tr:last-child td{border-bottom:0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}.bar{height:8px;background:#1c222a;border-radius:4px;overflow:hidden}.bar i{display:block;height:100%;background:var(--b)}
details{border-top:1px solid var(--line);padding:8px 0}summary{cursor:pointer;font-weight:600}footer{color:var(--mut);font-size:12px;margin-top:40px}
svg{width:100%;height:auto;display:block}.pill-g{color:var(--g);border-color:#1f5a3a}.pill-r{color:var(--r);border-color:#5a2a2a}.pill-a{color:var(--a);border-color:#5a4a1f}
"""


def cc(x, inv=False):
    if x is None or (isinstance(x, float) and math.isnan(x)): return "m"
    return "g" if x > 0 else "r" if x < 0 else "m"


def spark(series, w=640, h=120, label=""):
    s = [x for x in series if not math.isnan(x)]
    if len(s) < 2: return ""
    n = len(s); bw = w / n
    bars = []
    for i, v in enumerate(s):
        bh = max(2, v / 100 * (h - 16)); col = "#3ddc84" if v >= 50 else "#f5b94a" if v >= 35 else "#ff6b6b"
        bars.append(f'<rect x="{i*bw+1:.1f}" y="{h-bh:.1f}" width="{bw-2:.1f}" height="{bh:.1f}" fill="{col}" opacity=".85"><title>{label}{i+1}/{n}: {v:.0f}%</title></rect>')
    mid = h - 0.5 * (h - 16)
    return f'<svg viewBox="0 0 {w} {h}"><line x1="0" x2="{w}" y1="{mid:.1f}" y2="{mid:.1f}" stroke="#3a4350" stroke-dasharray="3 4"/>{"".join(bars)}</svg>'


def render(R, G, out):
    asof = R["asof"]; m = R["mkt"]; mk = m.iloc[-1]
    tone, line = market_line(R, G)
    paras, best = theme_text(G, f"{asof:%-d %b}")
    now = dt.datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    e = html.escape
    H = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sector Desk · Nifty 500</title><meta name="robots" content="noindex"><style>{CSS}</style></head><body><div class="w">']
    H.append(f'<h1>Sector Desk · Nifty 500</h1><div class="sub">Data to {asof:%d %b %Y} close · built {now} · groups = NSE industry classification</div>')
    H.append('<div class="ix">')
    for i in R["idx"]:
        if not i["ok"]: H.append(f'<div><b>{e(i["name"])}</b><span class="m">n/a</span></div>'); continue
        H.append(f'<div><b>{e(i["name"])}</b><span class="{cc(i["d1"])}">{i["d1"]:+.1f}%</span> <small class="m">1W {f(i["w1"],1,True)}% · {i["off"]:.1f}% off 1y high</small></div>')
    H.append('</div>')
    pc = "pill-g" if tone in ("Strong", "Healthy") else "pill-a" if tone == "Mixed" else "pill-r"
    H.append(f'<div class="card"><span class="tag {pc}">{tone}</span><p style="margin:8px 0 0">{e(line)}</p></div>')
    # breadth
    H.append('<h2>How the read has changed</h2><div class="sub">% of Nifty 500 stocks above their 50-day average, last 60 sessions (oldest left)</div>')
    H.append(f'<div class="card">{spark(list(m.a50.iloc[-60:]), label="")}</div>')
    H.append('<h2>Breadth today</h2><div class="grid">')
    def bcard(t, v, s): return f'<div class="card"><div class="sub">{t}</div><div style="font-size:26px;font-weight:600">{v}</div><div class="m">{s}</div></div>'
    prev = m.iloc[-2]
    H.append(bcard("Above 50-DMA", f"{mk.a50:.0f}%", f"yesterday {prev.a50:.0f}%"))
    H.append(bcard("Above 200-DMA", f"{mk.a200:.0f}%", f"yesterday {prev.a200:.0f}%"))
    H.append(bcard("Advance / decline", f'<span class="g">{int(mk.adv)}</span> / <span class="r">{int(mk.dec)}</span>', f"of {R['n']} stocks"))
    H.append('</div>')
    H.append('<h2>Fresh highs against fresh lows</h2><div class="sub">Intraday highs/lows vs the previous 1 month (21 sessions), 6 months (126) and 52 weeks (250). Counts within the Nifty 500.</div>')
    H.append('<div class="card tw"><table><tr><th></th><th>Highs</th><th>Lows</th><th>Net</th><th>Yesterday net</th></tr>')
    for lab, hh, ll in (("1M", "h1", "l1"), ("6M", "h6", "l6"), ("52W", "h52", "l52")):
        net = mk[hh] - mk[ll]; pn = prev[hh] - prev[ll]
        H.append(f'<tr><td>{lab}</td><td class="g">{int(mk[hh])}</td><td class="r">{int(mk[ll])}</td><td class="{cc(net)}">{int(net):+d}</td><td class="{cc(pn)}">{int(pn):+d}</td></tr>')
    H.append('</table></div>')
    # strong themes
    H.append('<h2>Strong themes</h2><div class="sub">Watched groups: where each ranks among all industry groups and whether it has strengthened or weakened over the last five sessions</div><div class="card">')
    for p in paras: H.append(f'<p>{e(p)}</p>')
    if best:
        H.append(f'<div class="tw"><table><tr><th>Group</th><th>Verdict</th><th>Rank of {len(G)}, 5 sessions ago → now</th><th>Above 50-DMA (pts)</th><th>Near 52W high (pts)</th><th>Median RS</th><th>Steam check</th></tr>')
        for g in best:
            H.append(f'<tr><td>{e(g["group"])}</td><td class="g">{g["verdict"]}</td><td class="g">{g["rank5"]} → {g["rank"]}</td><td>{g["a50"]:.0f}% <span class="{cc(g["da50"])}">{g["da50"]:+.0f}</span></td><td>{g["nh"]:.0f}% <span class="{cc(g["dnh"])}">{g["dnh"]:+.0f}</span></td><td>{g["rs"]:.0f}</td><td class="{"g" if g["steam"]=="Holding" else "a"}">{g["steam"]}</td></tr>')
        H.append('</table></div>')
    H.append('</div>')
    # all groups
    H.append(f'<h2>All {len(G)} industry groups</h2><div class="sub">Ranked by composite score = 35% above 50-DMA + 25% near 52W high + 40% median RS</div><div class="card tw"><table><tr><th>#</th><th class="l">Group</th><th>Stocks</th><th>Score</th><th>5-sess rank</th><th>Above 50-DMA</th><th>Near 52W high</th><th>Median RS</th><th>1D</th><th>1W</th><th>1M</th><th>Verdict</th><th>Steam</th></tr>')
    for g in G:
        vc = {"Improving": "g", "Weakening": "r", "Steady": "m"}[g["verdict"]]
        arrow = f'{g["rank5"]} → {g["rank"]}'
        H.append(f'<tr><td>{g["rank"]}</td><td class="l">{e(g["group"])}{" <span class=m>(small)</span>" if g["small"] else ""}</td><td>{g["n"]}</td><td>{g["score"]:.0f}</td><td class="{cc(g["rc"])}">{arrow}</td><td>{g["a50"]:.0f}% <span class="{cc(g["da50"])}">{g["da50"]:+.0f}</span></td><td>{g["nh"]:.0f}% <span class="{cc(g["dnh"])}">{g["dnh"]:+.0f}</span></td><td>{g["rs"]:.0f}</td><td class="{cc(g["d1"])}">{g["d1"]:+.1f}%</td><td class="{cc(g["w1"])}">{g["w1"]:+.1f}%</td><td class="{cc(g["m1"])}">{g["m1"]:+.1f}%</td><td class="{vc}">{g["verdict"]}</td><td class="{"g" if g["steam"]=="Holding" else "a"}">{g["steam"]}</td></tr>')
    H.append('</table></div>')
    # leaders
    H.append('<h2>Leaders in the top 5 groups</h2><div class="sub">Strongest stocks by RS with 20-day average turnover of at least ₹10 Cr. From high = distance below the 52-week high.</div>')
    for g in G[:5]:
        H.append(f'<div class="card"><b>{g["rank"]}. {e(g["group"])}</b> <span class="m">· {g["a50"]:.0f}% above 50-DMA · RS {g["rs"]:.0f}</span><div class="tw"><table><tr><th>Stock</th><th>Price ₹</th><th>RS</th><th>1D</th><th>1W</th><th>From high</th><th>₹ Cr/day</th></tr>')
        if not g["top"]: H.append('<tr><td colspan=7 class="m">No liquid stocks</td></tr>')
        for t in g["top"]:
            H.append(f'<tr><td>{t["sym"]}</td><td>{t["px"]:,.1f}</td><td>{t["rs"]:.0f}</td><td class="{cc(t["d1"])}">{t["d1"]:+.1f}%</td><td class="{cc(t["w1"])}">{t["w1"]:+.1f}%</td><td>{t["off"]:.1f}%</td><td>{t["turn"]:.0f}</td></tr>')
        H.append('</table></div></div>')
    H.append('<h2>Top stocks in every group</h2>')
    for g in G[5:]:
        H.append(f'<details><summary>{g["rank"]}. {e(g["group"])} <span class="m">· {g["verdict"]} · RS {g["rs"]:.0f}</span></summary><div class="tw"><table><tr><th>Stock</th><th>RS</th><th>1D</th><th>1W</th><th>From high</th><th>₹ Cr/day</th></tr>')
        for t in g["top"]:
            H.append(f'<tr><td>{t["sym"]}</td><td>{t["rs"]:.0f}</td><td class="{cc(t["d1"])}">{t["d1"]:+.1f}%</td><td class="{cc(t["w1"])}">{t["w1"]:+.1f}%</td><td>{t["off"]:.1f}%</td><td>{t["turn"]:.0f}</td></tr>')
        H.append('</table></div></details>')
    H.append(f'''<footer><b>Method.</b> Universe: Nifty 500 ({R["n"]} stocks with a price on {asof:%d %b}; {len(R["missing"])} had no usable Yahoo history{(": " + ", ".join(R["missing"][:12])) if R["missing"] else ""}; {len(R["stale"])} had no bar on the latest session and were skipped). Industry = NSE's 20-group classification from the Nifty 500 list (Diversified, with one stock, is not ranked). RS = average of a stock's 3-month and 6-month return percentile vs the universe, 0–100; group RS is the median. Steam check: Holding if at least half the group is above its 20-DMA and its rank has not slipped more than one place in two sessions. Verdict: Improving if the rank rose 2+ places in five sessions (or 1+ with a 4-point score gain); Weakening is the mirror; otherwise Steady. Prices: Yahoo Finance daily bars, may differ slightly from NSE. Turnover = 20-day average of close × volume. Index data not available shows as n/a. This is information, not investment advice.<br>Independent build; not affiliated with or copied from any other dashboard.</footer></div></body></html>''')
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "index.html"), "w").write("".join(H))
    data = dict(asof=str(asof.date()), built=now, universe=R["n"], tone=tone, summary=line, indices=R["idx"],
                breadth={k: float(v) for k, v in mk.items()}, groups=[{k: v for k, v in g.items()} for g in G],
                theme=paras)
    json.dump(data, open(os.path.join(out, "data.json"), "w"), indent=1, default=lambda o: float(o))
    open(os.path.join(out, ".nojekyll"), "w").write("")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=os.path.join(HERE, "docs")); ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    R = build(a.limit); G = assemble(R); render(R, G, a.out)
    print("asof", R["asof"].date(), "stocks", R["n"], "missing", len(R["missing"]), "stale", len(R["stale"]))
    for g in G[:6]: print(g["rank"], g["group"], g["verdict"], g["rank5"], "->", g["rank"], f'a50={g["a50"]:.0f} nh={g["nh"]:.0f} rs={g["rs"]:.0f}')
