"""Where money is flowing: intraday (5m, pace-adjusted) + week/1-month rotation. Own method; Yahoo 5m bars."""
from __future__ import annotations
import datetime as dt, html, json, math, os
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
import sd_core as K

MIN_AVG_CR = 10.0     # names must average >= Rs 10 Cr/day to appear in "top names by pace"
MIN_NORMAL_CR = 0.05  # minimum normal turnover so far (Rs Cr) to compute a stock pace
OPEN, CLOSE = dt.time(9, 15), dt.time(15, 30)


def _f(x):
    return None if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))) else float(x)


def compute(limit=None, log=print):
    uni = K.load_universe()
    syms = list(uni.index)[: limit or None]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda s: K.fetch(s + ".NS", rng="1mo", interval="5m"), syms))
    bars = {s: d for s, d in zip(syms, res) if d is not None and len(d) > 100}
    now = K.now_ist()
    # per stock: date -> (cum arrays)
    allidx = pd.DatetimeIndex(sorted(set().union(*[d.index for d in bars.values()])))
    dates = sorted(set(allidx.normalize()))
    last_date = dates[-1]
    is_today = last_date.date() == now.date()
    live = bool(is_today and now.weekday() < 5 and OPEN <= now.time() < dt.time(15, 40))
    # drop in-progress bar when live (bar start + 5m > now)
    if live:
        lim = (now - dt.timedelta(minutes=5)).replace(tzinfo=None)
        bars = {s: d[d.index <= lim] for s, d in bars.items()}
    # common cutoff time-of-day = latest bar time of last session across the universe (use 95th pct to ignore stragglers)
    tods = []
    for d in bars.values():
        dd = d[d.index.normalize() == last_date]
        if len(dd): tods.append(dd.index[-1].time())
    tods.sort(); cutoff = tods[int(len(tods) * 0.95) - 1] if tods else CLOSE
    if not live: cutoff = dt.time(15, 30)
    asof = dt.datetime.combine(last_date.date(), cutoff) + (dt.timedelta(minutes=5) if live else dt.timedelta(0))
    if not live: asof = dt.datetime.combine(last_date.date(), dt.time(15, 30))
    rows = []
    daily_turn = {}; daily_close = {}
    for s, d in bars.items():
        d = d.copy(); d["t"] = d.c * d.v; d["date"] = d.index.normalize(); d["tod"] = [x.time() for x in d.index]
        sess = sorted(d.date.unique())
        # daily totals for completed sessions (week / 1m view)
        full = d.groupby("date").agg(t=("t", "sum"), c=("c", "last"), v=("v", "sum"))
        daily_turn[s] = full.t; daily_close[s] = full.c
        today = d[d.date == last_date]
        prev_sessions = [x for x in sess if x < last_date][-20:]
        if len(prev_sessions) < 8 or today.empty: continue
        tc = today[today.tod <= cutoff]
        if tc.empty: continue
        base_t = [d[(d.date == x) & (d.tod <= cutoff)].t.sum() for x in prev_sessions]
        base_v = [d[(d.date == x) & (d.tod <= cutoff)].v.sum() for x in prev_sessions]
        norm_t, norm_v = float(np.mean(base_t)) / 1e7, float(np.mean(base_v))
        prev_close = float(d[d.date == prev_sessions[-1]].c.iloc[-1])
        px = float(tc.c.iloc[-1]); tt = float(tc.t.sum()) / 1e7; vv = float(tc.v.sum())
        avg_day = float(np.mean([d[d.date == x].t.sum() for x in prev_sessions])) / 1e7
        rows.append(dict(sym=s, group=uni.Industry[s], cap=uni.cap[s], px=px, chg=(px / prev_close - 1) * 100, turn=tt, norm=norm_t,
                         vpace=(vv / norm_v) if norm_v > 0 else np.nan, avg_day=avg_day))
    S = pd.DataFrame(rows).set_index("sym")
    S = S[(S.norm >= MIN_NORMAL_CR)]
    tot_t, tot_n = S.turn.sum(), S.norm.sum()

    def agg(df):
        pace = df.turn.sum() / df.norm.sum() if df.norm.sum() > 0 else np.nan
        chgw = float((df.chg * df.turn).sum() / df.turn.sum()) if df.turn.sum() > 0 else 0.0
        up = float((df.chg > 0).mean() * 100)
        d = 0.6 * math.tanh(chgw / 1.0) + 0.4 * (2 * up / 100 - 1)
        return dict(n=len(df), turn=float(df.turn.sum()), norm=float(df.norm.sum()), pace=_f(pace), chg=chgw, up=up, dirn=d,
                    flow=_f(d * min(pace, 6.0)) if not math.isnan(pace) else 0.0,
                    share=float(df.turn.sum() / tot_t * 100), share_norm=float(df.norm.sum() / tot_n * 100))
    groups = []
    for g, df in S.groupby("group"):
        if len(df) < 4: continue
        a = agg(df); a["group"] = g
        names = df[(df.avg_day >= MIN_AVG_CR) & (df.turn >= 0.5)].sort_values("vpace", ascending=False).head(3)
        a["names"] = [dict(sym=i, vpace=_f(r.vpace), chg=_f(r.chg)) for i, r in names.iterrows()]
        groups.append(a)
    caps = []
    for c, df in S.groupby("cap"):
        a = agg(df); a["cap"] = c; caps.append(a)
    order = ["Large cap", "Mid cap", "Small cap", "Micro cap"]; caps.sort(key=lambda x: order.index(x["cap"]))
    groups.sort(key=lambda x: x["flow"], reverse=True)
    # ---- week / 1 month from completed sessions ----
    DT = pd.DataFrame(daily_turn).sort_index(); DC = pd.DataFrame(daily_close).sort_index()
    comp = list(DT.index[:-1]) if is_today and live else list(DT.index)       # completed sessions only
    DT, DC = DT.loc[comp], DC.loc[comp]
    wk = []
    if len(comp) >= 15:
        w_idx, b_idx = comp[-5:], comp[:-5]
        for g, df in S.groupby("group"):
            cols = [c for c in df.index if c in DT.columns]
            if len(cols) < 4: continue
            tw = DT.loc[w_idx, cols].sum(axis=1).mean(); tb = DT.loc[b_idx, cols].sum(axis=1).mean()
            allw = DT.loc[w_idx].sum(axis=1).mean(); allb = DT.loc[b_idx].sum(axis=1).mean()
            t10 = DT.loc[comp[-10:], cols].sum(axis=1).mean(); t10b = DT.loc[comp[:-10], cols].sum(axis=1).mean()
            allt10 = DT.loc[comp[-10:]].sum(axis=1).mean(); allt10b = DT.loc[comp[:-10]].sum(axis=1).mean()
            r1w = float(((DC.loc[comp[-1], cols] / DC.loc[comp[-6], cols] - 1) * 100).mean())
            r1m = float(((DC.loc[comp[-1], cols] / DC.loc[comp[0], cols] - 1) * 100).mean())
            ratio_w = tw / tb if tb else np.nan; ratio_m = t10 / t10b if t10b else np.nan
            sh_w, sh_b = tw / allw * 100, tb / allb * 100
            sh_m, sh_mb = t10 / allt10 * 100, t10b / allt10b * 100
            def lab(ratio, r):
                if ratio >= 1.15 and r > 0.5: return "Accumulation"
                if ratio >= 1.15 and r < -0.5: return "Distribution"
                if ratio <= 0.85: return "Drying up"
                return "Neutral"
            wk.append(dict(group=g, ratio_w=_f(ratio_w), ratio_m=_f(ratio_m), r1w=r1w, r1m=r1m, share_w=_f(sh_w), dshare_w=_f(sh_w - sh_b),
                           share_m=_f(sh_m), dshare_m=_f(sh_m - sh_mb), label_w=lab(ratio_w, r1w), label_m=lab(ratio_m, r1m),
                           rel=_f((sh_w / sh_b - 1) * 100)))
        wk.sort(key=lambda x: x["dshare_w"], reverse=True)
    # rotation chips: combine week share shift and today's share vs normal
    by = {g["group"]: g for g in groups}
    chips = []
    for w in wk:
        g = by.get(w["group"])
        today_rel = (g["share"] / g["share_norm"] - 1) * 100 if g else 0.0
        chips.append(dict(group=w["group"], rot=0.5 * w["rel"] + 0.5 * today_rel, rel_w=w["rel"], rel_t=today_rel, price=w["r1w"]))
    chips.sort(key=lambda c: c["rot"], reverse=True)
    rin = [c for c in chips if c["rot"] > 5 and c["price"] > -1][:4]
    rout = [c for c in chips[::-1] if c["rot"] < -5][:4]
    # headline
    head = headline(groups)
    return dict(asof=asof.strftime("%Y-%m-%d %H:%M"), asof_label=asof.strftime("%H:%M"), date=last_date.strftime("%d %b %Y"), live=live,
                cutoff=cutoff.strftime("%H:%M"), built=now.strftime("%d %b %Y, %H:%M IST"), n_stocks=int(len(S)),
                sessions=int(len(comp)), head=head, groups=groups, caps=caps, week=wk, rot_in=rin, rot_out=rout,
                market_pace=_f(tot_t / tot_n))


def headline(groups):
    if not groups: return "Not enough intraday data yet."
    inn = [g for g in groups if g["flow"] > 0][:1]; out = sorted([g for g in groups if g["flow"] < 0], key=lambda g: g["flow"])[:1]
    parts = []
    if inn:
        g = inn[0]; verb = "pouring into" if g["pace"] >= 2.5 else "flowing into" if g["pace"] >= 1.5 else "edging into"
        parts.append(f"Money is {verb} {g['group']}: turnover {g['pace']:.1f}x normal, {g['up']:.0f}% of stocks up")
    if out:
        g = out[0]; verb = "rushing out of" if g["pace"] >= 2.5 else "leaving" if g["pace"] >= 1.5 else "slipping out of"
        parts.append(f"money is {verb} {g['group']}: turnover {g['pace']:.1f}x normal, {100 - g['up']:.0f}% of stocks down")
    return "; ".join(parts).capitalize()[:1].upper() + "; ".join(parts)[1:] + "." if parts else "No clear flow yet."


def esc(x): return html.escape(str(x))


def cc(x):
    return "m" if x is None or (isinstance(x, float) and math.isnan(x)) else "g" if x > 0 else "r" if x < 0 else "m"


def render(F):
    """HTML fragment for the 'Where money is flowing now' section."""
    if F is None:
        return '<section id="flow-now"><h2>Where money is flowing now</h2><p class="m">Intraday flow data is not available for this build.</p></section>'
    live = F["live"]
    stamp = (f'<span class="tag pill-g">LIVE</span> as of {F["asof_label"]} IST, {F["date"]} (turnover through {F["cutoff"]}; pace-adjusted)' if live
             else f'<span class="tag pill-a">Market closed</span> last close, {F["date"]} (full session vs the 20-day normal)')
    H = [f'<section id="flow-now"><h2>Where money is flowing now</h2><div class="sub">{stamp} · updated {esc(F["built"])}</div>']
    H.append(f'<div class="card"><p style="margin:0;font-size:17px">{esc(F["head"])}</p>')
    H.append(f'<p class="m" style="margin:6px 0 0;font-size:13px">Pace = rupee turnover so far ÷ the 20-day average for the same time of day. Flow score = price direction (turnover-weighted change and share of stocks up) × pace, so heavy volume on falling prices counts as money leaving. Whole market pace: {F["market_pace"]:.2f}x across {F["n_stocks"]} stocks.</p></div>')
    def table(gs, title, cls):
        T = [f'<div class="card"><b class="{cls}">{title}</b><div class="tw"><table><tr><th class="l">Group</th><th>Flow</th><th>Pace</th><th>Price</th><th>% up</th><th>Share of turnover</th><th class="l">Top names by volume pace</th></tr>']
        if not gs: T.append('<tr><td colspan=7 class="m">None right now</td></tr>')
        for g in gs:
            nm = ", ".join(f'{esc(n["sym"])} {n["vpace"]:.1f}x ({n["chg"]:+.1f}%)' for n in g["names"]) or "–"
            T.append(f'<tr><td class="l">{esc(g["group"])}</td><td class="{cc(g["flow"])}">{g["flow"]:+.1f}</td><td>{g["pace"]:.1f}x</td><td class="{cc(g["chg"])}">{g["chg"]:+.2f}%</td><td>{g["up"]:.0f}%</td>'
                     f'<td>{g["share"]:.1f}% <span class="m">vs {g["share_norm"]:.1f}%</span></td><td class="l" style="white-space:normal">{nm}</td></tr>')
        T.append('</table></div></div>'); return "".join(T)
    inn = [g for g in F["groups"] if g["flow"] > 0][:6]
    out = sorted([g for g in F["groups"] if g["flow"] < 0], key=lambda g: g["flow"])[:6]
    H.append('<div class="grid2">' + table(inn, "Money coming in", "g") + table(out, "Money going out", "r") + '</div>')
    H.append('<h3>By market-cap size</h3><div class="card tw"><table><tr><th class="l">Segment</th><th>Pace</th><th>Price</th><th>% up</th><th>Share of turnover</th><th>Flow</th></tr>')
    for c in F["caps"]:
        H.append(f'<tr><td class="l">{esc(c["cap"])}</td><td>{c["pace"]:.2f}x</td><td class="{cc(c["chg"])}">{c["chg"]:+.2f}%</td><td>{c["up"]:.0f}%</td><td>{c["share"]:.1f}% <span class="m">vs {c["share_norm"]:.1f}%</span></td><td class="{cc(c["flow"])}">{c["flow"]:+.1f}</td></tr>')
    H.append('</table></div>')
    H.append('<h3>Rotation: this week against the 20-day normal</h3>')
    ri = "".join(f'<span class="chip gin">▲ {esc(c["group"])} <small>{c["rot"]:+.0f}% share</small></span>' for c in F["rot_in"]) or '<span class="m">none</span>'
    ro = "".join(f'<span class="chip rout">▼ {esc(c["group"])} <small>{c["rot"]:+.0f}% share</small></span>' for c in F["rot_out"]) or '<span class="m">none</span>'
    H.append(f'<div class="card"><div><b>Rotating in</b> {ri}</div><div style="margin-top:8px"><b>Rotating out</b> {ro}</div>'
             f'<p class="m" style="font-size:12px;margin:8px 0 0">Rotation = average of (a) the group\'s share of market turnover over the last 5 sessions against the earlier sessions in the 1-month window and (b) its share today against normal. A group needs a 5%+ relative change to be listed.</p></div>')
    if F["week"]:
        H.append('<div class="card tw"><table><tr><th class="l">Group</th><th>5-day turnover vs normal</th><th>1W price</th><th>Read (5d)</th><th>Share of turnover (pts)</th><th>10-day vs earlier</th><th>1M price</th><th>Read (1M)</th></tr>')
        for w in F["week"]:
            lc = lambda l: "g" if l == "Accumulation" else "r" if l == "Distribution" else "m"
            H.append(f'<tr><td class="l">{esc(w["group"])}</td><td>{w["ratio_w"]:.2f}x</td><td class="{cc(w["r1w"])}">{w["r1w"]:+.1f}%</td><td class="{lc(w["label_w"])}">{w["label_w"]}</td>'
                     f'<td>{w["share_w"]:.1f}% <span class="{cc(w["dshare_w"])}">{w["dshare_w"]:+.1f}</span></td><td>{w["ratio_m"]:.2f}x</td><td class="{cc(w["r1m"])}">{w["r1m"]:+.1f}%</td><td class="{lc(w["label_m"])}">{w["label_m"]}</td></tr>')
        H.append(f'</table></div><div class="sub">Accumulation = turnover at least 15% above normal with price up more than 0.5%; Distribution = same turnover with price down more than 0.5%; Drying up = turnover 15% or more below normal. Based on {F["sessions"]} completed sessions of 5-minute data (1-month window), so "normal" is the earlier part of that month.</div>')
    H.append('<p class="sub">Intraday data: Yahoo Finance 5-minute bars, possibly delayed a few minutes. Information only, not advice.</p></section>')
    return "".join(H)


FLOW_START, FLOW_END = "<!--FLOW-->", "<!--/FLOW-->"


def inject(index_path, fragment):
    s = open(index_path, encoding="utf-8").read()
    a, b = s.find(FLOW_START), s.find(FLOW_END)
    if a < 0 or b < 0: raise SystemExit("flow markers missing in index.html; run a full build first")
    s = s[: a + len(FLOW_START)] + fragment + s[b:]
    open(index_path, "w", encoding="utf-8").write(s)


def run_flow(docs, limit=None):
    F = compute(limit)
    json.dump(F, open(os.path.join(docs, "flow.json"), "w"), indent=1, default=lambda o: float(o) if not isinstance(o, (str, bool)) else o)
    return F
