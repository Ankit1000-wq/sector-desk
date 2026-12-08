#!/usr/bin/env python3
"""Sector Desk: full build (index.html + swing.html + data.json + flow.json) or --flow (money-flow section only).

  python3 sector_desk.py            # full build (daily, after the close)
  python3 sector_desk.py --flow     # rebuild only the intraday money-flow block + flow.json
Information/education only. No orders, no advice. Data: Yahoo chart API, NSE index constituent files.
"""
from __future__ import annotations
import argparse, io, json, math, os, sys, time
import pandas as pd, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sd_core as K, sd_derive as D, sd_flow, sd_pages as Pg

HERE = K.HERE


def build_ids(syms):
    path = os.path.join(K.UNI, "ids.json")
    ids = json.load(open(path)) if os.path.exists(path) else {}
    if all(s in ids for s in syms) and (time.time() - os.path.getmtime(path)) < 30 * 86400: return ids
    try:
        kb = pd.read_csv(io.StringIO(requests.get("https://api.kite.trade/instruments", timeout=60).text), usecols=["instrument_token", "tradingsymbol", "exchange", "instrument_type"], low_memory=False)
        kb = kb[(kb.exchange == "NSE") & (kb.instrument_type == "EQ")].set_index("tradingsymbol").instrument_token.to_dict()
        db = pd.read_csv(io.StringIO(requests.get("https://images.dhan.co/api-data/api-scrip-master.csv", timeout=120).text),
                         usecols=["SEM_EXM_ID" if False else "SEM_EXM_EXCH_ID", "SEM_SMST_SECURITY_ID", "SEM_INSTRUMENT_NAME", "SEM_TRADING_SYMBOL", "SEM_SERIES"], low_memory=False)
        db = db[(db.SEM_EXM_EXCH_ID == "NSE") & (db.SEM_INSTRUMENT_NAME == "EQUITY") & (db.SEM_SERIES == "EQ")].set_index("SEM_TRADING_SYMBOL").SEM_SMST_SECURITY_ID.to_dict()
        ids = {s: [int(kb[s]) if s in kb else None, int(db[s]) if s in db else None] for s in syms}
        json.dump(ids, open(path, "w"), separators=(",", ":"))
    except Exception as e:
        print("ids refresh failed:", e)
    return ids


def theme(G):
    paras = []; asof = ""
    best = [G[0]] + [g for g in G[1:] if g["verdict"] == "Improving" and g["rank"] <= 8][:2]
    for i, g in enumerate(best):
        mv = f"up {g['rc']} places" if g["rc"] > 0 else f"down {-g['rc']} places" if g["rc"] < 0 else "unchanged"
        if i == 0:
            paras.append(f"{g['group']} ranks {g['rank']} of {len(G)} industry groups, {mv} in five sessions. {g['a50']:.0f}% of its stocks are above their 50-DMA ({g['da50']:+.0f} points) and {g['nh']:.0f}% are within 5% of a 52-week high ({g['dnh']:+.0f} points), with a median RS of {g['rs']:.0f}. The verdict is {g['verdict']}.")
        else:
            paras.append(f"{g['group']} is also {g['verdict']}: it ranks {g['rank']} of {len(G)}, {mv}, with {g['a50']:.0f}% of stocks above the 50-DMA ({g['da50']:+.0f} points), {g['nh']:.0f}% near a 52-week high ({g['dnh']:+.0f} points) and a median RS of {g['rs']:.0f}.")
    paras.append("The steam check shows " + ", ".join(f"{g['steam']} for {g['group']}" for g in best) + ".")
    wk = sorted([g for g in G if g["verdict"] == "Weakening"], key=lambda g: g["rc"])[:2]
    if wk: paras.append("Fading: " + "; ".join(f"{g['group']} (rank {g['rank5']} → {g['rank']}, {g['a50']:.0f}% above 50-DMA)" for g in wk) + ".")
    return paras, best


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=os.path.join(HERE, "docs")); ap.add_argument("--flow", action="store_true"); ap.add_argument("--limit", type=int)
    a = ap.parse_args(); out = a.out; os.makedirs(out, exist_ok=True)
    if a.flow:
        F = sd_flow.run_flow(out, a.limit)
        sd_flow.inject(os.path.join(out, "index.html"), sd_flow.render(F))
        print("flow", F["asof"], "live" if F["live"] else "closed", F["head"]); return
    t0 = time.time()
    M = K.load_market(a.limit); X = K.calc(M); st = X["stocks"]
    G = D.top_sectors(X); strip = D.index_strip(M, X); cap = D.cap_flow(M, X); vit = D.vitals(M, X); fr = D.frame(M, X)
    secidx = D.sector_index_table(M, X); bm = D.big_movers(X); ipo = D.ipo_vs_main(M, X)
    paras, best = theme(G)
    # setups
    top_order = [g["group"] for g in G]
    tmp = {}
    for s, r in st[st.setup != ""].iterrows(): tmp.setdefault(r.group, []).append((s, r.setup, r.rs))
    topn = top_order[:7]
    gnames = sorted(tmp, key=lambda g: (0, top_order.index(g)) if g in topn else (1, -len(tmp[g])))
    setups_by_group = {g: [(s, t) for s, t, _ in sorted(tmp[g], key=lambda x: -x[2])] for g in gnames}
    wk = st[st.wsetup].sort_values("rs", ascending=False)
    weekly = sorted([(s, r.group, r.group in topn) for s, r in wk.iterrows()], key=lambda x: (not x[2],))
    daily_groups = {g for g in tmp}
    weekly_only = [g for g in wk.group.unique() if g not in daily_groups]
    swing = D.swing_groups(X, G, vit, weekly_only)
    ids = build_ids(list(st.index))
    # extra checks for the Swing Desk check cards
    n50 = strip[0] if strip and strip[0]["ok"] else None
    trend_extra = []
    if n50: trend_extra.append((n50["off"] >= -3, f"Nifty 50 is {-n50['off']:.1f}% under its one-year high"))
    n5 = M["idx"].get("Nifty 500")
    if n5 is not None and len(n5) > 60:
        c5 = n5.c.dropna(); ok = bool(c5.iloc[-20:].mean() > c5.iloc[-50:].mean()); trend_extra.append((ok, f"Nifty 500 20-day average is {'above' if ok else 'below'} its 50-day average"))
    breadth_extra = [(bool(vit["work_pct"] is not None and vit["work_pct"] >= 50), f"{vit['work_pct']}% of recent breakouts held (over {vit['bo_total']})"),
                     (bool(vit["ep_n"] < 3 or vit["ep_hold"] / max(vit["ep_n"], 1) >= 0.6), f"Episodic pivots: {vit['ep_n']} gapped up on big volume in 2 weeks, {vit['ep_hold']} still holding"),
                     (bool(vit["q_up"] > vit["q_dn"]), f"Last 2 weeks: {vit['q_up']} stocks up 10%+ against {vit['q_dn']} down 10%+")]
    real = sum(1 for r in secidx if r["real"])
    miss_ids = sum(1 for s in st.index if not ids.get(s) or not ids[s][0])
    ipo_n = ipo["n_ipo"]
    checks = (f"price history {len(X['dates'])} sessions to {X['asof']:%d %b %Y} · universe {len(st)} stocks with data of {len(M['uni'])} listed in Nifty Total Market ({len(M['missing'])} no usable Yahoo history, {len(M['stale'])} stale) · "
              f"{int(st.liq.sum())} liquid · group classification NSE Industry ({len(G)} groups with 6+ liquid stocks) · NSE index rows {len(secidx)} ({real} real Yahoo indices, {len(secidx)-real} equal-weight baskets) · "
              f"index strip {sum(1 for i in strip if i['ok'])}/{len(strip)} · IPO universe {ipo_n} stocks listed within 12 months · chart ids Zerodha {len(st)-miss_ids}/{len(st)} · "
              f"news / announcements not available · RS computed for {len(st)} stocks."
              + "".join(f" · {d}: {v['patched']}/{v['missing']} missing Yahoo daily bars rebuilt from 5-minute bars" for d, v in (M.get("patched") or {}).items()))
    R = dict(G=G, strip=strip, cap=cap, vit=vit, frame=fr, secidx=secidx, bm=bm, ipo=ipo, theme=paras, best=best, swing=swing, setups_by_group=setups_by_group, weekly=weekly,
             weekly_only=weekly_only, trend_extra=trend_extra, breadth_extra=breadth_extra, stock_json=Pg.stock_json(X, ids), ids={s: ids[s] for s in st.index if s in ids},
             n_all=len(st), checks=checks)
    # intraday flow block (also refreshed separately every 30 min during market hours)
    try:
        F = sd_flow.compute(a.limit); json.dump(F, open(os.path.join(out, "flow.json"), "w"), indent=1, default=float)
        frag = sd_flow.render(F)
    except Exception as e:
        print("flow failed:", e); F = None; frag = sd_flow.render(None)
    now = K.now_ist(); lab = now.strftime("%d %b %Y, %I:%M %p IST")
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(Pg.page_index(M, X, R, frag, lab, M["closed"], out))
    open(os.path.join(out, "swing.html"), "w", encoding="utf-8").write(Pg.page_swing(M, X, R, lab, M["closed"]))
    mk = X["mk"]
    data = dict(asof=str(X["asof"].date()), built=lab, universe=len(st), market=dict(read=mk.read.iloc[-1], **{k: float(v) for k, v in mk.iloc[-1].items() if k != "read"}),
                indices=strip, groups=G, cap_flow={n: {k: v for k, v in s.items() if k not in ("basket", "cols", "t")} for n, s in cap["seg"].items()},
                sector_indices=secidx, vitals=vit, frame=fr["today"]["frame"], daily_setups={g: [s for s, _ in v] for g, v in setups_by_group.items()},
                weekly_setups=[s for s, _, _ in weekly], history=dict(dates=[str(d.date()) for d in mk.index], p50=[round(float(x), 1) for x in mk.p50], n1=[int(x) for x in mk.n1],
                n6=[int(x) for x in mk.n6], n52=[int(x) for x in mk.n52], thrust=[int(x) for x in mk.thrust], read=list(mk.read)),
                stocks=R["stock_json"])
    json.dump(data, open(os.path.join(out, "data.json"), "w"), separators=(",", ":"), default=lambda o: float(o))
    open(os.path.join(out, ".nojekyll"), "w").write("")
    print(f"full build ok in {time.time()-t0:.0f}s; asof {X['asof'].date()}; top5:", [(g["rank"], g["group"]) for g in G[:5]])


if __name__ == "__main__":
    main()
