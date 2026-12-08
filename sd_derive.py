"""Derived tables for both pages (own method). Input: market dict M and calc dict X from sd_core."""
from __future__ import annotations
import math
import numpy as np, pandas as pd
import sd_core as K


def _f(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def members(name):
    return list(K.read_csv(name).Symbol)


def idx_series(M, X, name, cols):
    """Real Yahoo index if it resolves, else equal-weight basket of constituents (flagged)."""
    d = M["idx"].get(name)
    if d is not None and len(d) > 60:
        return d.c.dropna(), True
    return K.basket(X["C"], cols), False


def top_sectors(X):
    st, ranks, scores = X["stocks"], X["granks"], X["gscores"]
    G = []
    liq = st[st.liq]
    wk = ranks.groupby(ranks.index.to_period("W")).last()      # last row of each week
    for g in X["groups"]:
        if g not in ranks.columns: continue
        s = liq[liq.group == g]
        r0 = int(ranks[g].iloc[-1]); r5 = int(ranks[g].iloc[-6]); r1 = int(ranks[g].iloc[-2])
        wks = 0
        for v in wk[g].iloc[::-1]:
            if v <= 7: wks += 1
            else: break
        prevwk = wk[g].iloc[-2] if len(wk) > 1 else 99
        gs = X["gs"][g]
        ds = gs.score.iloc[-1] - gs.score.iloc[-6]
        rc = r5 - r0
        verdict = "Improving" if (rc >= 2 or (rc >= 1 and ds >= 4)) else "Weakening" if (rc <= -2 or (rc <= -1 and ds <= -4)) else "Steady"
        a50 = gs.a50.iloc[-1]
        steam = "Holding" if (gs.a20.iloc[-1] >= 50 and (ranks[g].iloc[-3] - r0) >= -1) else "Fading"
        top = s.sort_values(["rs", "w1"], ascending=False)
        G.append(dict(group=g, n=len(s), rank=r0, rank5=r5, rank1=r1, rc=rc, verdict=verdict, steam=steam,
                      score=_f(gs.score.iloc[-1]), dscore=_f(ds), a50=_f(a50), da50=_f(a50 - gs.a50.iloc[-6]),
                      nh=_f(gs.nh.iloc[-1]), dnh=_f(gs.nh.iloc[-1] - gs.nh.iloc[-6]), rs=_f(gs.rs.iloc[-1]),
                      leaders=int(s.leader.sum()), near_n=int((s.near == 1).sum()),
                      setups=int((s.setup != "").sum()), weekly=int(s.wsetup.sum()),
                      d1=_f(s.d1.mean()), w1=_f(s.w1.mean()), m1=_f(s.m1.mean()),
                      support="strong" if a50 >= 60 else "some" if a50 >= 40 else "thin",
                      weeks=wks, newtop=(r0 <= 7 and prevwk > 7), small=len(s) < 8,
                      top=[dict(sym=i, name=r["name"], px=_f(r.px), d1=_f(r.d1), w1=_f(r.w1), off=_f(r.off), rs=_f(r.rs), turn=_f(r.turn),
                                setup=r.setup) for i, r in top.head(5).iterrows()]))
    G.sort(key=lambda g: g["rank"])
    return G


def index_strip(M, X):
    C = X["C"]; out = []
    uni = M["uni"]
    ms = [c for c in C.columns if uni.cap.get(c) in ("Mid cap", "Small cap")]
    ipo = ipo_symbols(X)
    spec = [("Nifty 50", "Nifty 50", None), ("Nifty Midcap 150", "Nifty Midcap 150", None), ("Nifty Smallcap 250", "Nifty Smallcap 250", None),
            ("Nifty MidSmallcap 400", None, ms), ("IPO basket (last 12 months)", None, ipo)]
    for label, yname, cols in spec:
        if yname:
            d = M["idx"].get(yname)
            if d is None or len(d) < 25: out.append(dict(name=label, ok=False)); continue
            s = d.c.dropna(); s = s[s.index <= X["asof"]]; hi = d.h[d.h.index <= X["asof"]].max(); kind = "index"
        else:
            if not cols: out.append(dict(name=label, ok=False)); continue
            s = K.basket(C, cols); hi = s.max(); kind = "equal-weight basket"
        out.append(dict(name=label, ok=True, kind=kind, last=float(s.iloc[-1]), date=str(s.index[-1].date()), d1=float((s.iloc[-1] / s.iloc[-2] - 1) * 100),
                        w1=float((s.iloc[-1] / s.iloc[-6] - 1) * 100), m1=float((s.iloc[-1] / s.iloc[-22] - 1) * 100), off=float((s.iloc[-1] / hi - 1) * 100)))
    return out


def ipo_symbols(X, days=365):
    C = X["C"]; first = C.apply(lambda s: s.first_valid_index())
    cutoff = C.index[-1] - pd.Timedelta(days=days - 10)
    return [c for c in C.columns if first[c] > C.index[0] + pd.Timedelta(days=12) and first[c] >= cutoff - pd.Timedelta(days=0)]


def market_read(X):
    mk = X["mk"]; m = mk.iloc[-1]; p = mk.iloc[-2]
    return m, p


def sector_index_table(M, X):
    C, near, ret1, rsd = X["C"], X["near"], X["ret1"], X["rs"]
    rows = []
    cols_all = set(C.columns)
    defs = dict(SECTOR_IDX_EXTRA())
    for name, f in K.SECTOR_IDX.items():
        defs[name] = [s for s in members(f) if s in cols_all]
    # derived: private banks = Bank minus PSU Bank
    bank = [s for s in members("niftybank") if s in cols_all]; psu = set(members("niftypsubank"))
    defs["Private Bank (Bank minus PSU Bank)"] = [s for s in bank if s not in psu]
    st = X["stocks"]
    for g in X["groups"]:
        pass
    series = {}
    for name, cols in defs.items():
        if len(cols) < 4: continue
        yname = {"Bank": "Nifty Bank"}.get(name, name)
        s, real = idx_series(M, X, yname if yname in K.YH_INDEX else "__none__", cols)
        series[name] = (s, real, cols)

    def rows_at(off):
        out = {}
        for name, (s, real, cols) in series.items():
            ss = s.iloc[: len(s) - off]
            if len(ss) < 130: continue
            nhs = near[cols].iloc[-1 - off].mean() * 100
            out[name] = dict(r21=ss.iloc[-1] / ss.iloc[-22] - 1, r63=ss.iloc[-1] / ss.iloc[-64] - 1, r126=ss.iloc[-1] / ss.iloc[-127] - 1, nh=nhs)
        df = pd.DataFrame(out).T
        sc = (df.r21.rank(pct=True) + df.r63.rank(pct=True) + df.r126.rank(pct=True) + df.nh.rank(pct=True)) / 4 * 100
        return sc
    s0, s1 = rows_at(0), rows_at(1)
    rk0 = s0.rank(ascending=False, method="min"); rk1 = s1.rank(ascending=False, method="min")
    for name, (s, real, cols) in series.items():
        if name not in s0.index: continue
        lastrow = ret1[cols].iloc[-1]
        y = (s.iloc[-1] / s.iloc[-251] - 1) * 100 if len(s) > 251 else (s.iloc[-1] / s.iloc[0] - 1) * 100
        nn = int((near[cols].iloc[-1] == 1).sum())
        rows.append(dict(name=name, real=bool(real), score=_f(s0[name]), rank=int(rk0[name]), prev=int(rk1[name]) if name in rk1.index else None,
                         near=f"{nn}/{len(cols)}", d1=_f((s.iloc[-1] / s.iloc[-2] - 1) * 100), w1=_f((s.iloc[-1] / s.iloc[-6] - 1) * 100),
                         m1=_f((s.iloc[-1] / s.iloc[-22] - 1) * 100), y1=_f(y), under=_f((s.iloc[-1] / s.iloc[-250:].max() - 1) * 100 * -1),
                         up=int((lastrow > 0).sum()), dn=int((lastrow < 0).sum()), n=len(cols)))
    rows.sort(key=lambda r: r["rank"])
    return rows


def SECTOR_IDX_EXTRA():
    return {}


def cap_flow(M, X):
    st, C, turn, ret1 = X["stocks"], X["C"], X["turn"], X["ret1"]
    segs = [n for n, _ in K.CAPS]
    out = {}
    tot5 = turn.iloc[-5:].sum().sum(); tot5p = turn.iloc[-10:-5].sum().sum()
    sums5, sums5p = {}, {}
    for n in segs:
        cols = list(st.index[(st.cap == n) & st.liq])
        t = turn[cols]; sg = np.sign(ret1[cols])
        def net(k):
            tt = t.iloc[-k:]; return float((sg.iloc[-k:] * tt).sum().sum() / tt.sum().sum() * 100)
        s5 = t.iloc[-5:].sum().sum(); s5p = t.iloc[-10:-5].sum().sum()
        sums5[n], sums5p[n] = s5, s5p
        b = K.basket(C, cols); 
        up10 = b.iloc[-1] > b.iloc[-10:].mean(); up20 = b.iloc[-1] > b.iloc[-20:].mean()
        out[n] = dict(n=len(cols), net20=net(20), net5=net(5), r1m=float(st.loc[cols, "m1"].median()), r1w=float(st.loc[cols, "w1"].median()),
                      a20=float(X["a20"][cols].iloc[-1].mean() * 100), trend="Up" if up10 and up20 else "Down" if (not up10 and not up20) else "Mixed",
                      basket=b, cols=cols, t=t)
    tot = sum(sums5.values()); totp = sum(sums5p.values())
    for n in segs:
        out[n]["share5"] = sums5[n] / tot * 100; out[n]["dshare"] = out[n]["share5"] - sums5p[n] / totp * 100
    pts = {n: 0 for n in segs}; wins = {n: [] for n in segs}
    for key, label in (("net20", "20-day net money"), ("r1m", "1-month return"), ("net5", "5-day net money"), ("r1w", "1-week return")):
        order = sorted(segs, key=lambda n: out[n][key], reverse=True)
        for i, n in enumerate(order): pts[n] += [6, 4, 2, 0][i]
        wins[order[0]].append(label)
    lead = max(segs, key=lambda n: (pts[n], out[n]["net20"]))
    for n in segs: out[n]["points"] = pts[n]; out[n]["wins"] = wins[n]; out[n]["lead"] = n == lead
    # charts
    perf_dates = list(C.index[-22:])
    perf = {n: list((out[n]["basket"].iloc[-22:] / out[n]["basket"].iloc[-22] * 100).round(2)) for n in segs}
    wkshare = {}
    wk = {n: out[n]["t"].resample("W-FRI").sum().sum(axis=1) for n in segs}
    totw = sum(wk[n] for n in segs)
    labels = list(totw.index[-12:])
    for n in segs: wkshare[n] = list((wk[n] / totw * 100).loc[labels].round(2))
    head = f"Money is moving into {lead.upper()}s" if False else f"Money is moving into {lead.lower()}s"
    sub = f"{lead} scored {pts[lead]} of 24 points." + (" Best on " + "; ".join(wins[lead]).lower() + "." if wins[lead] else "")
    return dict(seg=out, lead=lead, head=head, sub=sub, perf=perf, perf_dates=[d.strftime("%d %b") for d in perf_dates],
                share=wkshare, share_labels=[d.strftime("%d %b") for d in labels])


def vitals(M, X):
    st, C, H, L, V, O = X["stocks"], X["C"], X["H"], X["L"], X["V"], X["O"]
    mk, ret1 = X["mk"], X["ret1"]
    liq = st.liq
    liqc = list(st.index[liq])
    Cl, Hl, Vl, Ol = C[liqc], H[liqc], V[liqc], O[liqc]
    v20 = Vl.rolling(20).mean().shift(1)
    piv = Hl.rolling(20).max().shift(1)
    B = (Cl > piv) & (Vl > 1.5 * v20) & (Cl > X["ma50"][liqc])
    work = B & (Cl.shift(-3) >= piv); fail = B & (Cl.shift(-3) < piv)
    w20, f20 = int(work.iloc[-24:].sum().sum()), int(fail.iloc[-24:].sum().sum())
    bo_total = w20 + f20
    f10 = int(fail.iloc[-13:-3].sum().sum()); t10 = int((work | fail).iloc[-13:-3].sum().sum())
    f10p = int(fail.iloc[-23:-13].sum().sum()); t10p = int((work | fail).iloc[-23:-13].sum().sum())
    fr, frp = (f10 / t10 if t10 else 0), (f10p / t10p if t10p else 0)
    false_trend = "increasing" if fr > frp + 0.05 else "decreasing" if fr < frp - 0.05 else "steady"
    fresh = B.iloc[-3:]; fresh_n = int(fresh.any().sum())
    pv = piv.iloc[-3:]
    fresh_failed = int(((fresh) & (Cl.iloc[-1] < pv)).any().sum())
    # episodic pivots: gap up 8%+ on 3x volume within last 10 sessions
    gap = (Ol / Cl.shift(1) - 1 >= 0.08) & (Vl >= 3 * v20)
    ep = gap.iloc[-10:]; ep_syms = list(ep.columns[ep.any()])
    ep_hold = 0
    for s in ep_syms:
        row = ep[s]; d = row[row].index[-1]
        if Cl[s].iloc[-1] >= Ol.loc[d, s]: ep_hold += 1
    # distribution days on Nifty 500
    n5 = M["idx"].get("Nifty 500")
    dist = None
    if n5 is not None and len(n5) > 30:
        r = n5.c.pct_change(); tt = X["turn"].sum(axis=1).reindex(n5.index)
        d = (r <= -0.002) & (tt > tt.shift(1))
        dist = int(d.iloc[-25:].sum())
    r10 = st.r10[liq]
    q_up, q_dn = int((r10 >= 10).sum()), int((r10 <= -10).sum())
    mv = (ret1[liqc]); jump = int((mv.iloc[-10:] >= 0.04).sum().sum()); fell = int((mv.iloc[-10:] <= -0.04).sum().sum())
    lead = st[st.leader]
    leaders_pct = float((lead.a20 == 1).mean() * 100) if len(lead) else None
    m = mk.iloc[-1]
    return dict(p10=_f(m.p10), p20=_f(m.p20), p50=_f(m.p50), p200=_f(m.p200), r10=_f(st.r10.median()), r5=_f(st.w1.median()),
                work_pct=round(w20 / bo_total * 100) if bo_total else None, fail_pct=round(f20 / bo_total * 100) if bo_total else None,
                bo_total=bo_total, false_trend=false_trend, fresh=fresh_n, fresh_failed=fresh_failed,
                ep_n=len(ep_syms), ep_hold=ep_hold, dist=dist, q_up=q_up, q_dn=q_dn, jump=jump, fell=fell,
                leaders_pct=leaders_pct, n=int(m.n), n_liquid=int(liq.sum()), n_leaders=int(len(lead)))


def big_movers(X):
    r = X["ret1"][list(X["stocks"].index[X["stocks"].liq])].iloc[-20:]
    return dict(days=[d.strftime("%d %b") for d in r.index], up=[int((r.loc[d] >= 0.04).sum()) for d in r.index], down=[int((r.loc[d] <= -0.04).sum()) for d in r.index])


def frame(M, X):
    """Core 7 checks per date -> frame (Play bigger / Play small / Stay light). Used for today and the last 10 days."""
    mk = X["mk"]; idxs = {}
    for n in ("Nifty 50", "Nifty Midcap 150", "Nifty Smallcap 250"):
        d = M["idx"].get(n)
        idxs[n] = d.c.dropna() if d is not None else None
    dates = list(mk.index[-10:])
    full = X["ret1"]
    liqc = list(X["stocks"].index[X["stocks"].liq])
    mv = full[liqc]
    jump10 = (mv >= 0.04).sum(axis=1).rolling(10).sum(); fell10 = (mv <= -0.04).sum(axis=1).rolling(10).sum()
    hist = []; today = None
    for d in dates:
        checks = []
        for n, lab in (("Nifty 50", "Nifty 50"), ("Nifty Midcap 150", "Nifty Midcap 150"), ("Nifty Smallcap 250", "Nifty Smallcap 250")):
            s = idxs[n]
            if s is None or d not in s.index or len(s.loc[:d]) < 50: checks.append((None, f"{lab}: no data")); continue
            ss = s.loc[:d]; ok = bool(ss.iloc[-1] > ss.iloc[-50:].mean())
            checks.append((ok, f"{lab} is {'above' if ok else 'below'} its 50-day average"))
        i = mk.index.get_loc(d)
        p = mk.p50.iloc[i]; p5 = mk.p50.iloc[i - 5] if i >= 5 else p
        checks.append((bool(p >= 50), f"{p:.0f}% of stocks are above their 50-day average"))
        checks.append((bool(p >= p5), f"Share above 50-day average is {'rising' if p >= p5 else 'falling'} over 5 days ({p5:.0f}% → {p:.0f}%)"))
        checks.append((bool(mk.n1.iloc[i] > 0), f"{int(mk.h1.iloc[i])} one-month highs against {int(mk.l1.iloc[i])} lows"))
        j, f_ = int(jump10.loc[d]), int(fell10.loc[d])
        checks.append((bool(j > f_), f"Last 10 days: {j} jumps of 4%+ against {f_} drops of 4%+"))
        okn = sum(1 for c in checks if c[0]); tot = sum(1 for c in checks if c[0] is not None)
        fr = "Play bigger" if okn >= 6 else "Play small" if okn >= 3 else "Stay light"
        hist.append(dict(day=d.strftime("%d %b"), frame=fr, ok=okn, tot=tot))
        today = dict(frame=fr, checks=checks, ok=okn, tot=tot)
    return dict(history=hist, today=today)


FRAME_TEXT = {"Play bigger": "Broad strength. Normal size is fine: press the best setups in the leading groups and let winners run a little longer.",
              "Play small": "Signals are split. Keep size at about half, take only the cleanest setups from the top-ranked groups, and book profits sooner.",
              "Stay light": "Weak backdrop. Trade very small or sit out; breakouts are more likely to fail until breadth improves."}


def ipo_vs_main(M, X):
    st, C, ret1 = X["stocks"], X["C"], X["ret1"]
    ipo = [s for s in ipo_symbols(X) if s in st.index and st.loc[s, "liq"]]
    main = [s for s in st.index if st.loc[s, "liq"] and s not in set(ipo_symbols(X))]
    res = dict(n_ipo=len(ipo), n_main=len(main), ok=len(ipo) >= 5)
    if len(ipo) < 3: return res
    def med(c, col): return float(st.loc[c, col].median())
    bi, bm = K.basket(C, ipo), K.basket(C, main)
    tests = []
    def add(key, label, a, b, pct=True):
        tests.append(dict(key=key, label=label, ipo=a, main=b, win="IPO" if a > b else "Main" if b > a else "Even"))
    add("r1w", "1-week move (median stock)", med(ipo, "w1"), med(main, "w1"))
    add("r10", "10-day move (median stock)", med(ipo, "r10"), med(main, "r10"))
    nb = lambda c: int((st.loc[c, "r10"] >= 10).sum() - (st.loc[c, "r10"] <= -10).sum()) / len(c) * 100
    add("net_big", "Net big movers (+10% minus -10% in 10 days, % of stocks)", nb(ipo), nb(main))
    ris = lambda c: float((st.loc[c, "r10"] > 0).mean() * 100)
    add("rising", "Share of stocks rising over 10 days", ris(ipo), ris(main))
    add("index", "IPO basket vs main basket, 10-day", float((bi.iloc[-1] / bi.iloc[-11] - 1) * 100), float((bm.iloc[-1] / bm.iloc[-11] - 1) * 100))
    pi = sum(t["win"] == "IPO" for t in tests); pm = sum(t["win"] == "Main" for t in tests)
    side = "IPO" if pi >= pm + 2 else "Main" if pm >= pi + 2 else "Even"
    hist = []
    for k in range(10, 0, -1):
        a = bi.iloc[-k] / bi.iloc[-k - 5] - 1; b = bm.iloc[-k] / bm.iloc[-k - 5] - 1
        hist.append(dict(day=C.index[-k].strftime("%d %b"), side="IPO" if a - b > 0.005 else "Main" if b - a > 0.005 else "Even"))
    hs = {s: sum(h["side"] == s for h in hist) for s in ("IPO", "Main", "Even")}
    mid = M["idx"].get("Nifty Midcap 150")
    ch = {"IPO stocks": list((bi.iloc[-22:] / bi.iloc[-22] * 100).round(2)), "Main board stocks": list((bm.iloc[-22:] / bm.iloc[-22] * 100).round(2))}
    if mid is not None and len(mid) > 25:
        m_ = mid.c.reindex(C.index).ffill().iloc[-22:]; ch["Nifty Midcap 150"] = list((m_ / m_.iloc[0] * 100).round(2))
    first = C.apply(lambda s: s.first_valid_index())
    days_listed = {s: (C.index[-1] - first[s]).days for s in ipo}
    tiles = []
    new = [s for s in ipo if days_listed[s] <= 60]
    for nm, note, cols in (("New IPOs", "listed in the last 60 days", new), ("IPOs of the last year", "listed in the last 12 months", ipo), ("Main board", "all other liquid stocks", main)):
        if len(cols) == 0: tiles.append(dict(name=nm, note=note, n=0)); continue
        tiles.append(dict(name=nm, note=note, n=len(cols), r1w=med(cols, "w1"), r10=med(cols, "r10"), rising=float((st.loc[cols, "r10"] > 0).mean() * 100)))
    # statuses for recent listings (<=180 days)
    recs = []
    for s in ipo:
        if days_listed[s] > 180: continue
        ser = C[s].dropna(); o0 = M["P"]["o"][s].dropna().iloc[0]
        px = ser.iloc[-1]; hi = M["P"]["h"][s].max()
        if len(ser) < 10: status, note = "Too new", "Under 10 sessions of trading history."
        elif px < o0: status, note = "Avoid", "Trading below its listing-day open."
        elif px >= 0.9 * hi: status, note = "Strong", "Holding above its listing price and within 10% of its high."
        else: status, note = "Watch", "Above listing price but pulled back more than 10% from its high."
        recs.append(dict(sym=s, name=st.loc[s, "name"], group=st.loc[s, "group"], status=status, note=note, listed=first[s].strftime("%d %b"), px=_f(px), from_list=_f((px / o0 - 1) * 100), off=_f((px / hi - 1) * 100), days=days_listed[s]))
    setups = [dict(sym=s, name=st.loc[s, "name"], tag=st.loc[s, "setup"]) for s in ipo if st.loc[s, "setup"]]
    verdict = {"IPO": "IPO stocks are stronger right now", "Main": "Main-board stocks are stronger right now", "Even": "IPOs and main board are level"}[side]
    return dict(res, side=side, headline=verdict, pts=dict(IPO=pi, Main=pm), tests=tests, tiles=tiles, history=hist, hist_text=f"Last 10 days: IPOs stronger on {hs['IPO']}, main board on {hs['Main']}, level on {hs['Even']}.",
                chart=ch, chart_dates=[d.strftime("%d %b") for d in C.index[-22:]], recent=recs, setups=setups, n_new=len(new))


def swing_groups(X, G, V, weekly_only):
    """Hot/Early/Quiet verdicts, top-5 reasons, broad movers, outside-top-5 leaders, sector plan."""
    st = X["stocks"]; liq = st[st.liq]; top5 = [g["group"] for g in G[:5]]
    for g in G:
        n = max(g["n"], 1); lshare = g["leaders"] / n
        if g["leaders"] >= 3 and lshare >= 0.10 and g["w1"] is not None and g["rank"] <= 8: v = "Hot"
        elif g["leaders"] >= 1 and (g["rc"] > 0 or g["a50"] >= 50): v = "Early"
        else: v = "Quiet"
        g["swing"] = v
        g["move"] = "up" if g["rc"] > 0 else "down" if g["rc"] < 0 else "flat"
    out = dict(top=[], broad=[], others=[], plan=dict(ready=[], watch=[], avoid=[]))
    for g in G[:5]:
        s = liq[liq.group == g["group"]]
        lead = s[s.leader].sort_values("rs", ascending=False).head(6)
        reason = (f"{g['leaders']} of its {g['n']} liquid stocks are momentum leaders, {g['a50']:.0f}% are above their 50-day average and it ranks {g['rank']} of {len(G)}"
                  f"{' (up ' + str(g['rc']) + ' places in five sessions)' if g['rc'] > 0 else ' (down ' + str(-g['rc']) + ' places in five sessions)' if g['rc'] < 0 else ''}. "
                  + (f"{g['setups']} stock(s) are in a clean setup now." if g["setups"] else "No stock is in a clean setup yet, so wait for one to tighten up."))
        out["top"].append(dict(rank=g["rank"], sector=g["group"], verdict=g["swing"], reason=reason, new=g["newtop"], weeks=g["weeks"], support=g["support"],
                               stocks=[dict(sym=i, name=r["name"], setup=r.setup, r1m=_f(r.m1), ext=_f(r.ext)) for i, r in lead.iterrows()]))
    for g in G:
        if g["group"] in top5: continue
        s = liq[liq.group == g["group"]]
        if len(s) < 5: continue
        upshare = float((s.r10 > 0).mean() * 100); ab20 = float((s.a20 == 1).mean() * 100)
        if upshare >= 65 and ab20 >= 55:
            best = s.sort_values("r10", ascending=False).head(4)
            out["broad"].append(dict(group=g["group"], n=len(s), up=int((s.r10 > 0).sum()), share=upshare, above20=ab20, med1m=_f(s.m1.median()), leaders=g["leaders"],
                                     stocks=[dict(sym=i, name=r["name"], r1m=_f(r.m1), setup=r.setup) for i, r in best.iterrows()]))
    broad_names = {b["group"] for b in out["broad"]}
    gv = {g["group"]: g["swing"] for g in G}
    oth = liq[liq.leader & ~liq.group.isin(top5)].sort_values("rs", ascending=False).head(40)
    out["others"] = [dict(sym=i, name=r["name"], group=r.group, status=gv.get(r.group, "Quiet") if gv.get(r.group) != "Quiet" else "Early", setup=r.setup, r1m=_f(r.m1)) for i, r in oth.iterrows()]
    for g in G:
        s = liq[liq.group == g["group"]]
        ready = list(s[(s.leader) & (s.setup != "")].index)
        if g["leaders"] >= 1 and ready:
            out["plan"]["ready"].append(dict(sector=g["group"], why=f"{g['leaders']} leaders, {len(ready)} in a buyable setup", stocks=ready[:6]))
        elif g["swing"] in ("Hot", "Early") and g["rank"] <= 10:
            out["plan"]["watch"].append(dict(sector=g["group"], why="strong, but no leader in a buyable setup yet" if g["swing"] == "Hot" else "improving, leaders still building"))
        elif g["rc"] <= -3 or (g["a50"] < 35):
            why = f"money moving out (fell from No. {g['rank5']} to No. {g['rank']})" if g["rc"] <= -3 else f"only {g['a50']:.0f}% of stocks above the 50-day average"
            out["plan"]["avoid"].append(dict(sector=g["group"], why=why))
    return out
