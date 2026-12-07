"""HTML for Sector Desk (index.html) and Swing Desk (swing.html). Own markup/CSS/JS."""
from __future__ import annotations
import html, json, math
import numpy as np
import sd_flow, sd_derive as D

esc = html.escape
READ_LABEL = {"strength": "Broad strength", "healthy": "Healthy, improving", "mixed": "Mixed", "soft": "Soft", "weak": "Broad weakness"}
READ_COL = {"strength": "#2fd37a", "healthy": "#8fdc5a", "mixed": "#f5b94a", "soft": "#ff9a5a", "weak": "#ff5d5d"}
SEG_COL = {"Large cap": "#6ea8ff", "Mid cap": "#3ddc84", "Small cap": "#f5b94a", "Micro cap": "#ff7ad9",
           "IPO stocks": "#ff7ad9", "Main board stocks": "#6ea8ff", "Nifty Midcap 150": "#8b96a5"}

CSS = """
:root{--bg:#0b0d10;--card:#13171c;--line:#222932;--tx:#e8ecf1;--mut:#8b96a5;--g:#3ddc84;--r:#ff6b6b;--a:#f5b94a;--b:#6ea8ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.55 -apple-system,Inter,Segoe UI,Roboto,sans-serif}
.w{max-width:1080px;margin:0 auto;padding:16px 14px 70px}h1{font-size:26px;margin:4px 0 2px}h2{font-size:20px;margin:34px 0 4px}h3{font-size:16px;margin:18px 0 6px}
.sub{color:var(--mut);font:12.5px ui-monospace,Menlo,monospace}.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:12px 0}
.g{color:var(--g)}.r{color:var(--r)}.a{color:var(--a)}.m{color:var(--mut)}.b{color:var(--b)}.tag{display:inline-block;padding:2px 9px;border-radius:99px;font-size:12px;border:1px solid var(--line)}
.pill-g{color:var(--g);border-color:#1f5a3a}.pill-r{color:var(--r);border-color:#5a2a2a}.pill-a{color:var(--a);border-color:#5a4a1f}.pill-b{color:var(--b);border-color:#2a4a7a}
.ix{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}.ix div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.ix b{display:block;font-size:12px;color:var(--mut);font-weight:500}.ix span{font-size:20px;font-weight:600}
.tw{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;font-size:14px;min-width:520px}
th{font:11px ui-monospace,Menlo,monospace;color:var(--mut);text-transform:uppercase;text-align:right;padding:8px 8px;border-bottom:1px solid var(--line);font-weight:500;white-space:nowrap}
td{padding:8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
th:first-child,td:first-child,td.l,th.l{text-align:left}tr:last-child td{border-bottom:0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:12px}
@media(max-width:520px){.grid2{grid-template-columns:1fr}}
details{border-top:1px solid var(--line);padding:8px 0}summary{cursor:pointer;font-weight:600}
footer{color:var(--mut);font-size:12px;margin-top:40px}svg{width:100%;height:auto;display:block}
.tabs{display:flex;gap:6px;margin:8px 0}.tabs button,.btn{background:#1a2027;color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:5px 12px;font-size:13px;cursor:pointer}
.tabs button.on,.btn.on{background:#27405f;border-color:#3b6ea5}.btn:hover{border-color:#3b6ea5}
.sq{display:grid;grid-template-columns:repeat(auto-fill,minmax(13px,1fr));gap:3px}.sq i{display:block;aspect-ratio:1;border-radius:3px;cursor:pointer}
.chip{display:inline-block;margin:3px 6px 3px 0;padding:3px 10px;border-radius:99px;font-size:13px;border:1px solid var(--line)}
.gin{color:var(--g);border-color:#1f5a3a}.rout{color:var(--r);border-color:#5a2a2a}.chip small{opacity:.8}
a.sym{color:var(--tx);text-decoration:none;border-bottom:1px dotted #3a4350;cursor:pointer}a.sym:hover{color:var(--b)}
.top7{display:grid;gap:10px}.t7{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;display:grid;grid-template-columns:34px 1fr 52px;gap:10px;align-items:start}
.rk{font:600 18px ui-monospace,monospace;color:var(--mut)}.sc{font:600 22px ui-monospace,monospace;text-align:right}.facts{display:flex;flex-wrap:wrap;gap:4px 14px;color:var(--mut);font-size:13px;margin-top:4px}
input,select{background:#0f1318;color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:6px 9px;font-size:14px;max-width:100%}
label{font-size:12px;color:var(--mut);display:block}.frm{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.big{font-size:28px;font-weight:700}.banner{border-left:4px solid var(--b)}.vit{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px}
.vit div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}.vit b{display:block;font-size:12px;color:var(--mut);font-weight:500}.vit span{font-size:22px;font-weight:600}.vit small{display:block;color:var(--mut);font-size:12px}
.ck{margin:4px 0;font-size:14px}.nav a{color:var(--b);margin-right:14px}
#tip{position:fixed;display:none;background:#1c232c;border:1px solid #3a4350;border-radius:8px;padding:6px 10px;font-size:12px;z-index:9;pointer-events:none;max-width:260px}
"""

JS = r"""
(function(){
var DATA=JSON.parse(document.getElementById('sd-data').textContent);
function $(i){return document.getElementById(i)}
function fmt(x,d){return (x==null||isNaN(x))?'–':Number(x).toFixed(d==null?1:d)}
function inr(x){return '₹'+Number(x).toLocaleString('en-IN',{maximumFractionDigits:2})}
function store(k,v){try{localStorage.setItem(k,v)}catch(e){}}function load(k,d){try{var v=localStorage.getItem(k);return v==null?d:v}catch(e){return d}}
// ---- chart links ----
var src=load('sd_src','tv');
function link(s){var ids=(DATA.ids||{})[s]||[];
 if(src=='kite'&&ids[0])return 'https://kite.zerodha.com/chart/ext/tvc/NSE/'+encodeURIComponent(s)+'/'+ids[0];
 if(src=='dhan')return 'https://charts.dhan.co/?symbol='+encodeURIComponent(ids[1]?('NSEE'+ids[1]+':'+s):('NSE:'+s));
 return 'https://www.tradingview.com/chart/?symbol=NSE%3A'+encodeURIComponent(s)}
document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.sym');if(a){e.preventDefault();window.open(link(a.dataset.s),'_blank','noopener')}
 var b=e.target.closest&&e.target.closest('[data-src]');if(b){src=b.dataset.src;store('sd_src',src);paintSrc()}
 var t=e.target.closest&&e.target.closest('[data-tab]');if(t){var g=t.dataset.grp,k=t.dataset.tab;document.querySelectorAll('[data-grp="'+g+'"]').forEach(function(x){x.classList.toggle('on',x===t)});document.querySelectorAll('[data-pane="'+g+'"]').forEach(function(p){p.style.display=(p.dataset.k==k)?'':'none'})}
 var q=e.target.closest&&e.target.closest('[data-copy]');if(q){var txt=q.dataset.copy;try{navigator.clipboard.writeText(txt)}catch(x){};q.textContent='Copied';setTimeout(function(){q.textContent='Copy Top 7 names'},1500)}
 var sq=e.target.closest&&e.target.closest('[data-t]');if(sq&&$('sqd'))$('sqd').textContent=sq.dataset.t;
});
function paintSrc(){document.querySelectorAll('[data-src]').forEach(function(b){b.classList.toggle('on',b.dataset.src==src)})}paintSrc();
// ---- tooltip for svg bars ----
var tip=$('tip');document.addEventListener('mousemove',function(e){var t=e.target;if(t&&t.dataset&&t.dataset.tip){tip.textContent=t.dataset.tip;tip.style.display='block';tip.style.left=Math.min(e.clientX+12,innerWidth-270)+'px';tip.style.top=(e.clientY+14)+'px'}else tip.style.display='none'});
// ---- stock lookup ----
var S=DATA.stocks||{};
// ---- holdings ----
if($('h_list')){
 var H=[];try{H=JSON.parse(load('sd_hold','[]'))}catch(e){}
 function paintH(){var rows=H.map(function(s){var r=S[s];if(!r)return '<tr><td class="l">'+s+'</td><td colspan=7 class="m">not in universe</td><td><a href="#" data-rm="'+s+'">remove</a></td></tr>';
  return '<tr><td class="l"><a class="sym" data-s="'+s+'">'+s+'</a></td><td>'+fmt(r.px,2)+'</td><td class="'+(r.d1>0?'g':'r')+'">'+fmt(r.d1,1)+'%</td><td class="'+(r.w1>0?'g':'r')+'">'+fmt(r.w1,1)+'%</td><td>'+fmt(r.off,1)+'%</td><td>'+fmt(r.rs,0)+'</td><td class="l">'+r.g+'</td><td class="l">'+(r.su||'')+'</td><td><a href="#" data-rm="'+s+'">remove</a></td></tr>'}).join('');
  $('h_tbl').innerHTML=H.length?'<table><tr><th class="l">Stock</th><th>Price ₹</th><th>1D</th><th>1W</th><th>From high</th><th>RS</th><th class="l">Group</th><th class="l">Setup</th><th></th></tr>'+rows+'</table>':'<p class="m">No stocks yet. Add a symbol such as INFY.</p>'}
 $('h_add').onclick=function(){var v=$('h_in').value.trim().toUpperCase();if(v&&H.indexOf(v)<0){H.push(v);store('sd_hold',JSON.stringify(H));paintH()}$('h_in').value=''};
 document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('[data-rm]');if(a){e.preventDefault();H=H.filter(function(x){return x!=a.dataset.rm});store('sd_hold',JSON.stringify(H));paintH()}});
 var dl=Object.keys(S).sort().map(function(s){return '<option value="'+s+'">'+S[s].n+'</option>'}).join('');$('h_dl').innerHTML=dl;paintH()}
// ---- stock screen / saved views ----
if($('v_run')){
 var gs=Array.from(new Set(Object.values(S).map(function(r){return r.g}))).sort();$('v_g').innerHTML='<option value="">All groups</option>'+gs.map(function(g){return '<option>'+g+'</option>'}).join('');
 var V=[];try{V=JSON.parse(load('sd_views','[]'))}catch(e){}
 function vals(){return {rs:+$('v_rs').value||0,g:$('v_g').value,cap:$('v_cap').value,off:+$('v_off').value||100,t:+$('v_t').value||0,a50:$('v_a50').checked,setup:$('v_su').checked}}
 function setv(o){$('v_rs').value=o.rs||'';$('v_g').value=o.g||'';$('v_cap').value=o.cap||'';$('v_off').value=o.off==100?'':o.off;$('v_t').value=o.t||'';$('v_a50').checked=!!o.a50;$('v_su').checked=!!o.setup}
 function runV(){var f=vals();var rows=Object.keys(S).map(function(s){return [s,S[s]]}).filter(function(x){var r=x[1];return r.rs>=f.rs&&(!f.g||r.g==f.g)&&(!f.cap||r.c==f.cap)&&(-r.off<=f.off)&&r.t>=f.t&&(!f.a50||r.a5)&&(!f.setup||r.su)}).sort(function(a,b){return b[1].rs-a[1].rs});
  $('v_cnt').textContent=rows.length+' stocks match (top 60 shown)';
  $('v_out').innerHTML='<table><tr><th class="l">Stock</th><th class="l">Group</th><th>Price ₹</th><th>1D</th><th>1W</th><th>From high</th><th>RS</th><th>₹ Cr/day</th><th class="l">Setup</th></tr>'+rows.slice(0,60).map(function(x){var r=x[1];return '<tr><td class="l"><a class="sym" data-s="'+x[0]+'">'+x[0]+'</a></td><td class="l">'+r.g+'</td><td>'+fmt(r.px,1)+'</td><td class="'+(r.d1>0?'g':'r')+'">'+fmt(r.d1,1)+'%</td><td class="'+(r.w1>0?'g':'r')+'">'+fmt(r.w1,1)+'%</td><td>'+fmt(r.off,1)+'%</td><td>'+fmt(r.rs,0)+'</td><td>'+fmt(r.t,0)+'</td><td class="l">'+(r.su||'')+'</td></tr>'}).join('')+'</table>'}
 function paintV(){$('v_saved').innerHTML=V.map(function(v,i){return '<span class="chip"><a href="#" data-vi="'+i+'">'+v.name+'</a> <a href="#" data-vd="'+i+'" class="m">×</a></span>'}).join('')||'<span class="m">No saved views yet.</span>'}
 $('v_run').onclick=runV;$('v_save').onclick=function(){var n=$('v_name').value.trim();if(!n)return;V.push({name:n,f:vals()});store('sd_views',JSON.stringify(V));paintV()};
 document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('[data-vi]');if(a){e.preventDefault();setv(V[+a.dataset.vi].f);runV()}var d=e.target.closest&&e.target.closest('[data-vd]');if(d){e.preventDefault();V.splice(+d.dataset.vd,1);store('sd_views',JSON.stringify(V));paintV()}});
 paintV();runV()}
// ---- position size ----
if($('p_cap')){
 var P={cap:3000000,rp:0.5,entry:1000,sl:3,mx:25,side:'long'};
 function g(i){return parseFloat($(i).value)}
 function calc(src){
  var C=g('p_cap'),rp=g('p_rp'),ra=g('p_ra'),E=g('p_e'),mx=g('p_mx'),side=$('p_side').value;
  if(src=='ra'&&C>0){rp=ra/C*100;$('p_rp').value=rp.toFixed(3).replace(/\.?0+$/,'')}else if(C>0){ra=C*rp/100;$('p_ra').value=Math.round(ra)}
  var sl=g('p_sl'),sp=g('p_sp');
  if(src=='sp'&&E>0){sl=Math.abs(E-sp)/E*100;$('p_sl').value=sl.toFixed(2)}else if(E>0){sp=side=='long'?E*(1-sl/100):E*(1+sl/100);$('p_sp').value=sp.toFixed(2)}
  var rps=Math.abs(E-sp);var out=$('p_out'),tb=$('p_tb');
  if(!(C>0&&ra>0&&E>0&&rps>0)){out.innerHTML='<span class="m">Enter capital, risk, entry and stop.</span>';tb.innerHTML='';return}
  var q=Math.floor(ra/rps),cap=mx>0?Math.floor(C*mx/100/E):q,lim=q>cap;q=Math.min(q,cap);
  var amt=q*E,risk=q*rps;
  out.innerHTML='<div class="vit"><div><b>Shares</b><span>'+q.toLocaleString('en-IN')+'</span><small>'+(side=='long'?'BUY':'SELL')+' @ '+inr(E)+'</small></div><div><b>Amount</b><span>'+inr(amt)+'</span><small>'+(amt/C*100).toFixed(1)+'% of capital</small></div><div><b>Risk if stopped</b><span>'+inr(risk)+'</span><small>'+(risk/C*100).toFixed(2)+'% of capital · stop '+inr(sp)+' ('+(rps/E*100).toFixed(2)+'%)</small></div></div>'+(lim?'<p class="a">Size is capped by the max-position limit ('+mx+'% of capital), so real risk is below the target.</p>':'')+(rps/E*100>7?'<p class="a">Stop is wider than 7% of entry. Many rule sets reject stops this wide.</p>':'');
  var rows='';[1,2,3,5].forEach(function(R){var px=side=='long'?E+R*rps:E-R*rps;rows+='<tr><td>'+R+'R</td><td>'+inr(px)+'</td><td>'+((px/E-1)*100).toFixed(2)+'%</td><td class="g">'+inr(q*R*rps)+'</td></tr>'});
  tb.innerHTML='<table><tr><th>R</th><th>Price</th><th>Move</th><th>Profit</th></tr>'+rows+'</table>'}
 ['p_cap','p_rp','p_e','p_sl','p_mx','p_side'].forEach(function(i){$(i).oninput=function(){calc(i)}});$('p_ra').oninput=function(){calc('ra')};$('p_sp').oninput=function(){calc('sp')};
 $('p_sym').oninput=function(){var s=this.value.trim().toUpperCase();if(S[s]){$('p_e').value=S[s].px;calc('p_e')}};
 $('p_clr').onclick=function(){$('p_e').value='';$('p_sp').value='';$('p_sym').value='';calc()};
 calc()}
})();
"""


def svg_bars(vals, reads, dates, w=900, h=150, tips=None):
    n = len(vals); bw = w / n; out = []
    for i, v in enumerate(vals):
        bh = max(2, v / 100 * (h - 8))
        out.append(f'<rect x="{i*bw+0.5:.1f}" y="{h-bh:.1f}" width="{max(bw-1,1):.1f}" height="{bh:.1f}" fill="{READ_COL[reads[i]]}" data-tip="{esc(tips[i])}"/>')
    mid = h - 0.5 * (h - 8)
    return f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" style="height:150px"><line x1="0" x2="{w}" y1="{mid:.1f}" y2="{mid:.1f}" stroke="#3a4350" stroke-dasharray="3 4"/>{"".join(out)}</svg>'


def svg_lines(series, labels, w=900, h=220, colors=SEG_COL, fmtv="{:.1f}"):
    allv = [v for s in series.values() for v in s]; lo, hi = min(allv), max(allv); pad = (hi - lo) * 0.08 or 1
    lo -= pad; hi += pad; n = len(labels)
    X = lambda i: 40 + i * (w - 60) / max(n - 1, 1); Y = lambda v: 10 + (hi - v) / (hi - lo) * (h - 40)
    o = [f'<line x1="40" x2="{w-20}" y1="{Y(100) if lo<100<hi else Y(lo):.1f}" y2="{Y(100) if lo<100<hi else Y(lo):.1f}" stroke="#2a323c"/>']
    for k, s in series.items():
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(s))
        o.append(f'<polyline points="{pts}" fill="none" stroke="{colors.get(k,"#ccc")}" stroke-width="2"/>')
        o.append(f'<circle cx="{X(len(s)-1):.1f}" cy="{Y(s[-1]):.1f}" r="3.5" fill="{colors.get(k,"#ccc")}"><title>{esc(k)}: {fmtv.format(s[-1])}</title></circle>')
    for i in range(0, n, max(1, n // 6)):
        o.append(f'<text x="{X(i):.1f}" y="{h-6}" fill="#8b96a5" font-size="11" text-anchor="middle">{esc(labels[i])}</text>')
    for v in (lo + pad, (lo + hi) / 2, hi - pad):
        o.append(f'<text x="2" y="{Y(v)+4:.1f}" fill="#8b96a5" font-size="11">{fmtv.format(v)}</text>')
    leg = "".join(f'<span style="color:{colors.get(k,"#ccc")};margin-right:14px">● {esc(k)}</span>' for k in series)
    return f'<div class="sub" style="margin-bottom:4px">{leg}</div><svg viewBox="0 0 {w} {h}">{"".join(o)}</svg>'


def svg_updown(bm, w=900, h=200):
    n = len(bm["days"]); mx = max(max(bm["up"]), max(bm["down"]), 1); bw = (w - 40) / n; mid = h / 2
    o = [f'<line x1="30" x2="{w}" y1="{mid}" y2="{mid}" stroke="#3a4350"/>']
    for i in range(n):
        u = bm["up"][i] / mx * (mid - 14); d = bm["down"][i] / mx * (mid - 14); x = 34 + i * bw
        o.append(f'<rect x="{x:.1f}" y="{mid-u:.1f}" width="{bw-3:.1f}" height="{max(u,1):.1f}" fill="#3ddc84" data-tip="{bm["days"][i]}: {bm["up"][i]} up 4%+, {bm["down"][i]} down 4%+"/>')
        o.append(f'<rect x="{x:.1f}" y="{mid:.1f}" width="{bw-3:.1f}" height="{max(d,1):.1f}" fill="#ff6b6b" data-tip="{bm["days"][i]}: {bm["up"][i]} up 4%+, {bm["down"][i]} down 4%+"/>')
        if i % 3 == 0: o.append(f'<text x="{x+bw/2:.1f}" y="{h-2}" fill="#8b96a5" font-size="10" text-anchor="middle">{bm["days"][i]}</text>')
    o.append(f'<text x="2" y="14" fill="#3ddc84" font-size="11">{mx}</text><text x="2" y="{h-14}" fill="#ff6b6b" font-size="11">{mx}</text>')
    return f'<svg viewBox="0 0 {w} {h}">{"".join(o)}</svg>'


def c(x, d=1, sign=True, suffix="%"):
    if x is None or (isinstance(x, float) and math.isnan(x)): return '<span class="m">–</span>'
    cls = "g" if x > 0 else "r" if x < 0 else "m"
    return f'<span class="{cls}">{x:+.{d}f}{suffix}</span>' if sign else f'<span class="{cls}">{x:.{d}f}{suffix}</span>'


def sym(s): return f'<a class="sym" data-s="{esc(s)}">{esc(s)}</a>'


def fn(x, d=0):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def head(title, now_label, status, nav, extra_data):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(title)}</title><meta name="robots" content="noindex"><style>{CSS}</style></head><body><div class="w"><div id="tip"></div>'
            f'<div class="nav"><a href="index.html">Sector Desk</a><a href="swing.html">Swing Desk</a><a href="flow.json">flow.json</a><a href="data.json">data.json</a></div>'
            f'<h1>{esc(title)}</h1><div class="sub">{status}</div>')


def stock_json(X, ids):
    st = X["stocks"]; out = {}
    for s, r in st.iterrows():
        out[s] = dict(n=r["name"], g=r.group, c=r.cap, px=round(float(r.px), 2), d1=round(float(r.d1), 2), w1=round(float(r.w1), 2), off=round(float(r.off), 1) if r.off == r.off else None,
                      rs=round(float(r.rs), 0) if r.rs == r.rs else 0, t=round(float(r.turn), 1) if r.turn == r.turn else 0, a5=bool(r.a50 == 1), su=r.setup or ("weekly" if r.wsetup else ""))
    return out


def page_index(M, X, R, flow_frag, now_label, closed, outdir):
    mk = X["mk"]; m, p = mk.iloc[-1], mk.iloc[-2]
    G = R["G"]; st = X["stocks"]
    status = (f'<span class="tag {"pill-a" if closed else "pill-g"}">{"Market closed" if closed else "Market open"}</span> '
              f'Daily data to {X["asof"]:%d %b %Y} close · built {now_label} · universe: Nifty Total Market ({R["n_all"]} stocks with data)')
    H = [head("Sector Desk · India", now_label, status, True, None)]
    # holdings
    H.append('<h2>My holdings</h2><div class="sub">Add the stocks you hold. Prices, moves and setup tags come from our daily data. The list stays in this browser only. News/announcements: not available (see notes).</div>'
             '<div class="card"><input id="h_in" list="h_dl" placeholder="Symbol e.g. INFY" style="width:180px"> <datalist id="h_dl"></datalist> <button class="btn" id="h_add">Add</button><div class="tw" id="h_tbl" style="margin-top:8px"></div></div>')
    # index strip
    H.append('<div class="sub" style="margin-top:14px">Today</div><div class="ix">')
    for i in R["strip"]:
        if not i["ok"]: H.append(f'<div><b>{esc(i["name"])}</b><span class="m">n/a</span></div>'); continue
        H.append(f'<div><b>{esc(i["name"])}</b><span class="{"g" if i["d1"]>0 else "r" if i["d1"]<0 else "m"}">{i["d1"]:+.1f}%</span> <small class="m">1W {i["w1"]:+.1f}% · 1M {i["m1"]:+.1f}% · {-i["off"]:.1f}% under 1y high{" · basket" if i["kind"]!="index" else ""}</small></div>')
    H.append('</div>')
    rd = m.read; lab = READ_LABEL[rd]
    pc = {"strength": "pill-g", "healthy": "pill-g", "mixed": "pill-a", "soft": "pill-r", "weak": "pill-r"}[rd]
    nifty = next((i for i in R["strip"] if i["name"] == "Nifty 50" and i["ok"]), None)
    line = (f'{m.p50:.0f}% of stocks sit above their 50-day average ({m.p200:.0f}% above the 200-day). {int(m.h1)} stocks hit a one-month high against {int(m.l1)} one-month lows, and {int(m.h6)} reached six-month highs against {int(m.l6)} lows. '
            f'{G[0]["group"]} leads the group table; {G[1]["group"]} and {G[2]["group"]} follow.' + (f' The Nifty 50 is {-nifty["off"]:.1f}% under its one-year high.' if nifty else ''))
    H.append(f'<div class="card"><span class="tag {pc}">{lab}</span><p style="margin:8px 0 0">{esc(line)}</p></div>')
    # LIVE FLOW
    H.append(sd_flow.FLOW_START + flow_frag + sd_flow.FLOW_END)
    # read history
    H.append('<h2>How the read has changed</h2><div class="sub">One bar per day, oldest on the left. Height = % of stocks above their 50-day average; colour = the day\'s read. Hover or tap a bar for the day.</div><div class="card">')
    H.append('<div class="tabs">' + "".join(f'<button class="{"on" if k=="6M" else ""}" data-grp="rh" data-tab="{k}">{lab_}</button>' for k, lab_ in (("3M", "3 months"), ("6M", "6 months"), ("1Y", "1 year"))) + '</div>')
    for k, n in (("3M", 63), ("6M", 126), ("1Y", 400)):
        sub = mk.iloc[-n:]
        tips = [f'{d:%d %b %Y}: {READ_LABEL[r.read]} · {r.p50:.0f}% above 50-DMA · net 1M highs {int(r.n1):+d} · net 6M {int(r.n6):+d} · net 52W {int(r.n52):+d} · thrust {int(r.thrust):+d}' for d, r in sub.iterrows()]
        H.append(f'<div data-pane="rh" data-k="{k}" style="{"" if k=="6M" else "display:none"}">{svg_bars(list(sub.p50), list(sub.read), list(sub.index), tips=tips)}</div>')
    H.append('<div class="sub" style="margin-top:6px">' + " ".join(f'<span style="color:{READ_COL[k]}">● {v}</span>' for k, v in READ_LABEL.items()) + '</div></div>')
    # top 7
    top7 = G[:7]
    H.append('<h2>Top 7 sectors</h2><div class="sub">The 7 strongest industry groups right now, strongest first. Score 0–100 = 35% above 50-DMA + 25% near 52-week high + 40% median RS (liquid stocks only).</div><div class="top7">')
    for g in top7:
        mv = f'<span class="g">▲{g["rc"]} (was {g["rank5"]})</span>' if g["rc"] > 0 else f'<span class="r">▼{-g["rc"]} (was {g["rank5"]})</span>' if g["rc"] < 0 else ""
        wk = "New in the Top 7 this week" if g["newtop"] else "2nd week in the Top 7" if g["weeks"] == 2 else "1st week in the Top 7" if g["weeks"] == 1 else "3+ weeks in the Top 7"
        sup = {"strong": "strong, most of the group is in an uptrend", "some": "some, part of the group is in an uptrend", "thin": "thin, only the leaders are moving"}[g["support"]]
        su = f'{g["setups"]} in a setup (tight or pullback)' if g["setups"] else "No stock in a setup yet"
        H.append(f'<div class="t7"><div class="rk">{g["rank"]}</div><div><b>{esc(g["group"])}</b> {mv} <span class="sub">{wk}</span><div class="facts"><span>{g["leaders"]}/{g["n"]} momentum leaders</span><span>{g["near_n"]}/{g["n"]} near 52W high</span><span>{su}</span></div>'
                 f'<div class="facts"><span>1D {c(g["d1"])}</span><span>1W {c(g["w1"])}</span><span>1M {c(g["m1"])}</span><span>Support: {sup}</span></div></div><div class="sc">{g["score"]:.0f}</div></div>')
    names = ", ".join(g["group"] for g in top7)
    H.append(f'</div><p><button class="btn" data-copy="{esc(names)}">Copy Top 7 names</button> <a class="btn" href="swing.html" style="text-decoration:none">Open the swing dashboard</a></p>')
    # strong themes (screenshot-style)
    H.append('<h3>Strong themes</h3><div class="sub">Where each group ranks among all industry groups and whether it has strengthened or weakened over the last five sessions</div><div class="card">')
    for t in R["theme"]: H.append(f'<p>{esc(t)}</p>')
    H.append('<div class="tw"><table><tr><th class="l">Group</th><th>Verdict</th><th>Rank of ' + str(len(G)) + ', 5 sessions ago → now</th><th>Above 50-DMA (pts)</th><th>Near 52W high (pts)</th><th>Median RS</th><th>Steam check</th></tr>')
    for g in R["best"]:
        vc = {"Improving": "g", "Weakening": "r", "Steady": "m"}[g["verdict"]]
        H.append(f'<tr><td class="l">{esc(g["group"])}</td><td class="{vc}">{g["verdict"]}</td><td class="{"g" if g["rc"]>0 else "r" if g["rc"]<0 else "m"}">{g["rank5"]} → {g["rank"]}</td><td>{g["a50"]:.0f}% {c(g["da50"],0,True,"")}</td><td>{g["nh"]:.0f}% {c(g["dnh"],0,True,"")}</td><td>{g["rs"]:.0f}</td><td class="{"g" if g["steam"]=="Holding" else "a"}">{g["steam"]}</td></tr>')
    H.append('</table></div></div>')
    H.append(f'<h3>All {len(G)} industry groups</h3><div class="card tw"><table><tr><th>#</th><th class="l">Group</th><th>Stocks</th><th>Score</th><th>5-sess rank</th><th>Above 50-DMA</th><th>Near 52W high</th><th>Median RS</th><th>Leaders</th><th>1D</th><th>1W</th><th>1M</th><th>Verdict</th><th>Steam</th></tr>')
    for g in G:
        vc = {"Improving": "g", "Weakening": "r", "Steady": "m"}[g["verdict"]]
        H.append(f'<tr><td>{g["rank"]}</td><td class="l">{esc(g["group"])}</td><td>{g["n"]}</td><td>{g["score"]:.0f}</td><td class="{"g" if g["rc"]>0 else "r" if g["rc"]<0 else "m"}">{g["rank5"]} → {g["rank"]}</td><td>{g["a50"]:.0f}% {c(g["da50"],0,True,"")}</td><td>{g["nh"]:.0f}% {c(g["dnh"],0,True,"")}</td><td>{g["rs"]:.0f}</td><td>{g["leaders"]}</td><td>{c(g["d1"])}</td><td>{c(g["w1"])}</td><td>{c(g["m1"])}</td><td class="{vc}">{g["verdict"]}</td><td class="{"g" if g["steam"]=="Holding" else "a"}">{g["steam"]}</td></tr>')
    H.append('</table></div>')
    # highs vs lows
    H.append('<h2>Fresh highs against fresh lows</h2><div class="sub">How many stocks traded above their highest (right) or below their lowest (left) price of the last 1 and 6 months and 52 weeks. Highs and lows are intraday.</div>')
    H.append('<div class="card tw"><table><tr><th></th><th>New lows</th><th>Net</th><th>New highs</th><th>Yesterday\'s net</th></tr>')
    for lab_, hh, ll in (("1M", "h1", "l1"), ("6M", "h6", "l6"), ("52W", "h52", "l52")):
        net = m[hh] - m[ll]; pn = p[hh] - p[ll]
        H.append(f'<tr><td>{lab_}</td><td class="r">{int(m[ll])}</td><td>{c(net,0,True,"")}</td><td class="g">{int(m[hh])}</td><td>{c(pn,0,True,"")}</td></tr>')
    H.append('</table></div>')
    # last sessions
    H.append('<h2>The last sessions</h2><div class="sub">One square per day, oldest on the left, today on the right. Green means broad strength, red means broad weakness. Tap a square.</div><div class="card">')
    H.append('<div class="tabs">' + "".join(f'<button class="{"on" if k=="6M" else ""}" data-grp="ls" data-tab="{k}">{l_}</button>' for k, l_ in (("6M", "6 months"), ("1Y", "1 year"))) + '</div>')
    for k, n in (("6M", 126), ("1Y", 400)):
        sub = mk.iloc[-n:]
        sq = "".join(f'<i style="background:{READ_COL[r.read]}" data-t="{d:%d %b %Y}: {READ_LABEL[r.read]} · {r.p50:.0f}% above 50-DMA · net 1M highs {int(r.n1):+d}"></i>' for d, r in sub.iterrows())
        H.append(f'<div data-pane="ls" data-k="{k}" style="{"" if k=="6M" else "display:none"}"><div class="sq">{sq}</div></div>')
    H.append('<div id="sqd" class="sub" style="margin-top:8px">Tap a square to see that day.</div></div>')
    # cap flow
    cf = R["cap"]; seg = cf["seg"]; names_ = list(seg)
    H.append(f'<h2>Where the money is flowing</h2><div class="sub">{esc(cf["head"])}. {esc(cf["sub"])} Segments: Large = Nifty 100, Mid = Midcap 150, Small = Smallcap 250, Micro = Microcap 250 (liquid stocks only).</div><div class="card tw"><table><tr><th class="l"></th>' +
             "".join(f'<th>{n}{" ★" if seg[n]["lead"] else ""}</th>' for n in names_) + '</tr>')
    def row(label, fnc): H.append(f'<tr><td class="l">{label}</td>' + "".join(f'<td>{fnc(seg[n])}</td>' for n in names_) + '</tr>')
    row("Points", lambda s: f'{s["points"]} / 24'); row("Net money, 20 days", lambda s: c(s["net20"], 0)); row("Net money, 5 days", lambda s: c(s["net5"], 0))
    row("1-month return", lambda s: c(s["r1m"])); row("1-week return", lambda s: c(s["r1w"])); row("Above 20-day average", lambda s: f'{s["a20"]:.1f}%')
    row("Share of money, 5 days", lambda s: f'{s["share5"]:.1f}%'); row("Change in share", lambda s: c(s["dshare"], 1, True, " pts")); row("Trend, 10 & 20 days", lambda s: s["trend"]); row("Liquid stocks", lambda s: str(s["n"]))
    H.append('</table></div><div class="sub">Net money = (turnover on up-close days − turnover on down-close days) ÷ total turnover, a proxy built from daily price and volume (not actual buy/sell data). Points: 6/4/2/0 for 1st–4th on each of four measures.</div>')
    # strongest in top7
    H.append('<h2>Strongest stocks in the Top 7</h2><div class="sub">The strongest liquid stocks in each of the Top 7 groups by relative strength, best first. ₹ Cr = 20-day average daily turnover.</div>')
    for g in top7:
        H.append(f'<div class="card"><b>{g["rank"]} {esc(g["group"])}</b><div class="tw"><table><tr><th class="l">Stock</th><th>1D</th><th>1W</th><th>From high</th><th>RS</th><th>₹ Cr</th></tr>')
        for t in g["top"][:5]:
            H.append(f'<tr><td class="l">{sym(t["sym"])}</td><td>{c(t["d1"])}</td><td>{c(t["w1"])}</td><td>{t["off"]:.1f}%</td><td>{t["rs"]:.0f}</td><td>{t["turn"]:.0f}</td></tr>')
        H.append('</table></div></div>')
    # chart-source picker
    picker = '<div class="sub">Open charts in: <button class="btn" data-src="tv">TradingView</button> <button class="btn" data-src="dhan">Dhan</button> <button class="btn" data-src="kite">Zerodha</button></div>'
    # daily setups
    ds = R["setups_by_group"]; total = sum(len(v) for v in ds.values())
    H.append(f'<h2>Daily swing setups <span class="m">{total}</span></h2><div class="sub">Education only, not advice. Rules (all on daily bars, liquid stocks, RS ≥ 60, close above the 50-day average and 50 above 200): <b>tight</b> = close within 3% of the 20-day high, last-5-day range ≤ 80% of 20-day range, 5-day volume ≤ 20-day volume, not more than 12% above the 21-EMA; <b>pullback</b> = 3–12% below the 20-day high, touched the 21-EMA in the last 3 days, closed back above it, volume drying up, 21-EMA above 50-DMA. Grouped by sector, Top 7 first.</div>{picker}')
    topn = {g["group"] for g in top7}
    for gname, items in ds.items():
        tag = '<span class="tag pill-b">Top 7</span>' if gname in topn else ""
        wkonly = '<span class="tag pill-a">Weekly only</span>' if gname in R["weekly_only"] else ""
        H.append(f'<div class="card"><b>{esc(gname)}</b> <span class="m">{len(items)}</span> {tag}{wkonly}<div>' + " ".join(f'<span class="chip">{sym(s)} <small>{esc(t)}</small></span>' for s, t in items) + '</div></div>')
    if not ds: H.append('<div class="card m">No daily setups match today.</div>')
    # weekly setups
    ws = R["weekly"]
    H.append(f'<h2>Weekly setups <span class="m">{len(ws)}</span></h2><div class="sub">Data to {X["wk_asof"]:%d %b %Y} (weekly bars). Education only. Rule: weekly close above the 10-week average (which is above the 30-week average when available), within 7% of the 26-week high, last-3-week range ≤ 90% of the 10-week range, RS ≥ 55, liquid. Stocks from the Top 7 groups come first.</div><div class="card">')
    for i, (s, gname, istop) in enumerate(ws, 1):
        H.append(f'<div class="ck"><span class="m">{i}.</span> {sym(s)} <span class="m">{esc(gname)}</span>{" · Top 7" if istop else ""}</div>')
    H.append('</div>')
    H.append('<h2>Weekly-only sectors</h2><div class="sub">No daily setups today, only weekly-timeframe setups.</div><div class="card">')
    wo = R["weekly_only"]
    H.append(("<ul>" + "".join(f"<li>{esc(g)}</li>" for g in wo) + "</ul>") if wo else '<span class="m">None today.</span>')
    inn = [g for g in wo if g in topn]
    if inn: H.append(f'<p>In today\'s Top 7: {esc(", ".join(inn))}. Weekly-timeframe setups only there.</p>')
    H.append('</div>')
    # NSE sector index ranking
    SI = R["secidx"]
    H.append('<h2>NSE sector index ranking (for reference)</h2><div class="sub">Score 100 is the strongest. ▲/▼ = places moved since the last trading day. Score = average percentile rank of 1M, 3M and 6M return and the share of constituents near a 52-week high. "basket" rows are equal-weight baskets of the index constituents because Yahoo does not carry that index.</div>')
    H.append('<div class="card tw"><table><tr><th>#</th><th class="l">Sector</th><th>Score</th><th>Near 52W high</th><th>1D</th><th>1W</th><th>1M</th><th>1Y</th><th>Index under high</th><th>Up/Down</th></tr>')
    for r in SI:
        mvv = (r["prev"] - r["rank"]) if r["prev"] else 0
        mv = f'<span class="g">▲{mvv}</span> <span class="m">(was {r["prev"]})</span>' if mvv > 0 else f'<span class="r">▼{-mvv}</span> <span class="m">(was {r["prev"]})</span>' if mvv < 0 else ""
        H.append(f'<tr><td>{r["rank"]}</td><td class="l">{esc(r["name"])} {mv}{"" if r["real"] else " <span class=m>basket</span>"}</td><td>{r["score"]:.0f}</td><td>{r["near"]}</td><td>{c(r["d1"])}</td><td>{c(r["w1"])}</td><td>{c(r["m1"])}</td><td>{c(r["y1"])}</td><td>{r["under"]:.1f}%</td><td>{r["up"]}/{r["dn"]}</td></tr>')
    H.append('</table></div>')
    H.append(position_html())
    # screen
    H.append('<h2>Stock screen and saved views</h2><div class="sub">Filter the whole universe and save the filter in this browser. Only you can see saved views.</div><div class="card"><div class="frm">'
             '<div><label>Min RS</label><input id="v_rs" type="number" placeholder="e.g. 80"></div><div><label>Group</label><select id="v_g"></select></div>'
             '<div><label>Cap</label><select id="v_cap"><option value="">All</option><option>Large cap</option><option>Mid cap</option><option>Small cap</option><option>Micro cap</option></select></div>'
             '<div><label>Max % below 52W high</label><input id="v_off" type="number" placeholder="e.g. 10"></div><div><label>Min ₹ Cr/day</label><input id="v_t" type="number" placeholder="e.g. 10"></div>'
             '<div><label><input id="v_a50" type="checkbox"> Above 50-DMA</label><label><input id="v_su" type="checkbox"> In a setup</label></div></div>'
             '<p><button class="btn" id="v_run">Run</button> <input id="v_name" placeholder="View name" style="width:150px"> <button class="btn" id="v_save">Save view</button> <span id="v_cnt" class="sub"></span></p><div id="v_saved"></div><div class="tw" id="v_out"></div></div>')
    H.append(footer(R, M, X))
    data = json.dumps(dict(stocks=R["stock_json"], ids=R["ids"]), separators=(",", ":"))
    H.append(f'<script id="sd-data" type="application/json">{data}</script><script>{JS}</script></div></body></html>')
    return "".join(H)


def position_html():
    return ('<h2>Position size</h2><div class="sub">Capital, risk and stop give the share count. Defaults: ₹30,00,000 capital, 0.5% risk per trade. Runs in your browser.</div><div class="card"><h3 style="margin-top:0">Trade</h3><div class="frm">'
            '<div><label>Stock (optional)</label><input id="p_sym" list="h_dl" placeholder="Symbol"></div><div><label>Side</label><select id="p_side"><option value="long">Long (buy)</option><option value="short">Short (sell)</option></select></div>'
            '<div><label>Entry price (₹)</label><input id="p_e" type="number" step="0.05" value="1000"></div><div><label>Stop loss %</label><input id="p_sl" type="number" step="0.1" value="3"></div>'
            '<div><label>Stop loss price (₹)</label><input id="p_sp" type="number" step="0.05"></div></div><p class="sub">Sample trade. Type over it, or <a href="#" id="p_clr" class="b">clear trade</a>.</p>'
            '<h3>Account</h3><div class="frm"><div><label>Capital (₹)</label><input id="p_cap" type="number" value="3000000"></div><div><label>Risk per trade %</label><input id="p_rp" type="number" step="0.05" value="0.5"></div>'
            '<div><label>Risk per trade (₹)</label><input id="p_ra" type="number"></div><div><label>Max position, % of capital</label><input id="p_mx" type="number" value="25"></div></div>'
            '<div id="p_out" style="margin-top:12px"></div><h3>Targets in R</h3><div class="sub">1R is your risk per share.</div><div class="tw" id="p_tb"></div></div>')


def footer(R, M, X):
    chk = R["checks"]
    return (f'<footer><b>Data check:</b> {esc(chk)}<br>Updates itself Mon–Fri: full rebuild after 4:30 PM IST, money-flow section every 30 minutes during market hours (GitHub Actions; may run a few minutes late). '
            f'<a href="https://github.com/Ankit1000-wq/sector-desk/actions" style="color:#6ea8ff">Run workflow</a> (needs GitHub login). Prices: Yahoo Finance, may differ slightly from NSE. Group lists: NSE index constituent files. '
            f'Independent build; not affiliated with or copied from any other dashboard. Information and education only, not investment advice.</footer>')


def page_swing(M, X, R, now_label, closed):
    st = X["stocks"]; V = R["vit"]; fr = R["frame"]; G = R["G"]; W = R["swing"]; cf = R["cap"]; I = R["ipo"]
    status = (f'<span class="tag {"pill-a" if closed else "pill-g"}">{"Market closed" if closed else "Market open"}</span> Daily data to {X["asof"]:%d %b %Y} · built {now_label} · {R["n_all"]} stocks, {V["n_liquid"]} liquid (₹10 Cr+/day)')
    H = [head("Swing Desk · India", now_label, status, True, None)]
    t = fr["today"]; fc = {"Play bigger": "g", "Play small": "a", "Stay light": "r"}[t["frame"]]
    H.append(f'<h2>Should you be trading right now?</h2><div class="card banner"><div class="big {fc}">{t["frame"]}</div><p style="margin:6px 0 0">{esc(D.FRAME_TEXT[t["frame"]])}</p><div class="sub" style="margin-top:6px">{t["ok"]} of {t["tot"]} core checks pass. Education only.</div></div>')
    H.append('<h3>Last 10 days</h3><div class="card">' + "".join(f'<span class="chip" style="color:{ {"Play bigger":"#3ddc84","Play small":"#f5b94a","Stay light":"#ff6b6b"}[h["frame"]] }" data-tip="{h["ok"]}/{h["tot"]} checks">{h["day"]}: {h["frame"]}</span>' for h in fr["history"]) + '</div>')
    H.append('<div class="grid2"><div class="card"><b>Trend check</b>')
    for ok, tx in t["checks"][:3]: H.append(f'<div class="ck"><span class="{"g" if ok else "r" if ok is not None else "m"}">{"✓" if ok else "✗" if ok is not None else "–"}</span> {esc(tx)}</div>')
    for ok, tx in R["trend_extra"]: H.append(f'<div class="ck"><span class="{"g" if ok else "r"}">{"✓" if ok else "✗"}</span> {esc(tx)}</div>')
    H.append('</div><div class="card"><b>Breadth check</b>')
    for ok, tx in t["checks"][3:]: H.append(f'<div class="ck"><span class="{"g" if ok else "r"}">{"✓" if ok else "✗"}</span> {esc(tx)}</div>')
    for ok, tx in R["breadth_extra"]: H.append(f'<div class="ck"><span class="{"g" if ok else "r"}">{"✓" if ok else "✗"}</span> {esc(tx)}</div>')
    H.append('</div></div><div class="card"><b>Your last 10 trades</b><p class="m" style="margin:6px 0 0">Not available here: this needs your own trade journal. Sector Desk does not read any broker or journal data.</p></div>')
    # vitals
    ft = {"increasing": "failures are rising", "decreasing": "failures are easing", "steady": "failure rate is steady"}[V["false_trend"]]
    H.append('<h2>Market vital signs</h2><div class="vit">')
    def tile(a, b, s=""): H.append(f'<div><b>{a}</b><span>{b}</span><small>{s}</small></div>')
    tile("Above 10-day average", f'{V["p10"]:.0f}%'); tile("Above 20-day average", f'{V["p20"]:.0f}%'); tile("Above 50-day average", f'{V["p50"]:.0f}%'); tile("Above 200-day average", f'{V["p200"]:.0f}%')
    tile("Median stock, 10 days", c(V["r10"]), "all stocks"); tile("Median stock, 5 days", c(V["r5"]), "all stocks")
    tile("Breakouts that worked", f'{V["work_pct"]}%' if V["work_pct"] is not None else "–", f'{V["bo_total"]} breakouts in 20 days (close above 20-day high on 1.5x volume, held 3 days)')
    tile("Breakouts that failed", f'{V["fail_pct"]}%' if V["fail_pct"] is not None else "–", ft)
    tile("Fresh breakouts (3 days)", str(V["fresh"]), f'{V["fresh_failed"]} already back below the breakout level')
    tile("Episodic pivots (2 weeks)", str(V["ep_n"]), f'{V["ep_hold"]} still holding (gap up 8%+ on 3x volume)')
    tile("Distribution days", str(V["dist"]) if V["dist"] is not None else "–", "last 25 sessions: Nifty 500 down 0.2%+ on higher total turnover")
    tile("2 weeks: up vs down 10%+", f'{V["q_up"]} / {V["q_dn"]}', "more stocks rising" if V["q_up"] > V["q_dn"] else "more stocks falling")
    tile("Last 10 days: 4%+ jumps vs drops", f'{V["jump"]} / {V["fell"]}')
    tile("Momentum leaders above 20-day", f'{V["leaders_pct"]:.0f}%' if V["leaders_pct"] is not None else "–", f'{V["n_leaders"]} leaders (RS ≥ 80, above 50-DMA, within 15% of high)')
    H.append('</div>')
    H.append('<h2>Big movers up vs down each day</h2><div class="sub">Liquid stocks moving 4% or more in a day. Green up, red down. Last 20 sessions.</div><div class="card">' + svg_updown(R["bm"]) + '</div>')
    # flow
    seg = cf["seg"]
    H.append(f'<h2>Where is the money flowing (by cap size)</h2><div class="card"><div style="font-size:18px">{esc(cf["head"])}</div><div class="m">{esc(cf["sub"])}</div></div><div class="grid">')
    for n, s in seg.items():
        H.append(f'<div class="card"><b style="color:{SEG_COL[n]}">{n}</b> {"<span class=\"tag pill-g\">Leading</span>" if s["lead"] else ""}<div class="facts"><span>{s["points"]}/24 pts</span><span>1W {c(s["r1w"])}</span><span>1M {c(s["r1m"])}</span><span>Above 20-DMA {s["a20"]:.0f}%</span><span>Share {s["share5"]:.1f}% ({s["dshare"]:+.1f} pts)</span><span>Net money 5d {c(s["net5"],0)}</span><span>Trend {s["trend"]}</span></div></div>')
    H.append('</div><h3>Which segment is rising? Last 1 month</h3><div class="card">' + svg_lines(cf["perf"], cf["perf_dates"]) + '</div>')
    H.append('<h3>Where is the money traded? Week by week</h3><div class="sub">Share of total liquid-stock turnover by segment</div><div class="card">' + svg_lines(cf["share"], cf["share_labels"], fmtv="{:.1f}%") + '</div>')
    # IPO
    H.append('<h2>IPO stocks vs main board</h2>')
    if not I.get("ok"):
        H.append(f'<div class="card m">Only {I["n_ipo"]} liquid IPO stocks (listed in the last 12 months) are in our universe, too few for a fair comparison. Not available today.</div>')
    else:
        sc = {"IPO": "#ff7ad9", "Main": "#6ea8ff", "Even": "#8b96a5"}[I["side"]]
        H.append(f'<div class="card banner" style="border-color:{sc}"><div class="big" style="color:{sc}">{esc(I["headline"])}</div><div class="m">IPO stocks won {I["pts"]["IPO"]} of {len(I["tests"])} tests, main board won {I["pts"]["Main"]}. {I["n_ipo"]} IPO stocks (last 12 months) vs {I["n_main"]} main-board stocks, liquid only.</div></div>')
        H.append('<div class="grid">')
        for tl in I["tiles"]:
            if not tl.get("n"): H.append(f'<div class="card"><b>{esc(tl["name"])}</b><div class="m">None in the universe</div></div>'); continue
            H.append(f'<div class="card"><b>{esc(tl["name"])}</b> <span class="m">{tl["n"]} stocks · {esc(tl["note"])}</span><div class="facts"><span>1W {c(tl["r1w"])}</span><span>10D {c(tl["r10"])}</span><span>{tl["rising"]:.0f}% rising</span></div></div>')
        H.append('</div><div class="card tw"><table><tr><th class="l">Test</th><th>IPO stocks</th><th>Main board</th><th>Winner</th></tr>')
        for tt in I["tests"]:
            H.append(f'<tr><td class="l">{esc(tt["label"])}</td><td>{tt["ipo"]:+.2f}</td><td>{tt["main"]:+.2f}</td><td class="{"b" if tt["win"]!="Even" else "m"}">{tt["win"]}</td></tr>')
        H.append(f'</table></div><div class="card"><div class="sub">{esc(I["hist_text"])}</div>' + svg_lines(I["chart"], I["chart_dates"]) + '</div>')
        if I["setups"]: H.append('<div class="card"><b>IPO stocks in a buyable setup now</b><div>' + " ".join(f'<span class="chip">{sym(s["sym"])} <small>{s["tag"]}</small></span>' for s in I["setups"]) + '</div></div>')
    # momentum groups
    H.append(f'<h2>Top momentum groups</h2><div class="sub">The 5 strongest industry groups with their momentum leaders. Hot = 3+ leaders and ranked in the top 8; Early = at least one leader and improving or healthy; Quiet = no leaders yet.</div>' + picker_html())
    for tp in W["top"]:
        col = {"Hot": "g", "Early": "a", "Quiet": "m"}[tp["verdict"]]
        H.append(f'<div class="card"><b>{tp["rank"]}. {esc(tp["sector"])}</b> <span class="tag pill-{"g" if tp["verdict"]=="Hot" else "a" if tp["verdict"]=="Early" else "b"}">{tp["verdict"]}</span> <span class="sub">{"New in the top 7 this week" if tp["new"] else "3+ weeks in the top 7" if tp["weeks"] >= 3 else str(tp["weeks"]) + " week(s) in the top 7"} · support: {tp["support"]}</span><p class="m" style="margin:6px 0">{esc(tp["reason"])}</p><div>' +
                 " ".join(f'<span class="chip">{sym(s["sym"])} <small>1M {s["r1m"]:+.0f}%{" · " + s["setup"] if s["setup"] else (" · extended, wait" if (s["ext"] or 0) > 12 else "")}</small></span>' for s in tp["stocks"]) + '</div></div>')
    H.append('<h3>Sectors where most stocks are moving</h3><div class="sub">Groups outside the top 5 where at least 65% of liquid stocks rose over 10 days and 55% sit above their 20-day average (5+ stocks).</div>')
    if not W["broad"]: H.append('<div class="card m">No group outside the top 5 qualifies today.</div>')
    for b in W["broad"]:
        H.append(f'<div class="card"><b>{esc(b["group"])}</b> <span class="m">{b["up"]}/{b["n"]} up ({b["share"]:.0f}%) · {b["above20"]:.0f}% above 20-DMA · median 1M {b["med1m"]:+.1f}% · {b["leaders"]} leaders</span><div>' + " ".join(f'<span class="chip">{sym(s["sym"])} <small>1M {s["r1m"]:+.0f}%</small></span>' for s in b["stocks"]) + '</div></div>')
    H.append('<h3>Momentum stocks outside the top 5</h3><div class="card tw"><table><tr><th class="l">Stock</th><th class="l">Group</th><th>Status</th><th>Setup</th><th>1M</th></tr>')
    for o in W["others"]:
        H.append(f'<tr><td class="l">{sym(o["sym"])}</td><td class="l">{esc(o["group"])}</td><td>{o["status"]}</td><td>{o["setup"] or "–"}</td><td>{c(o["r1m"])}</td></tr>')
    H.append('</table></div><h3>All groups at a glance</h3><div class="card tw"><table><tr><th class="l">Group</th><th>Status</th><th>Rank move (5 sessions)</th><th>Leaders</th><th>Above 50-DMA</th></tr>')
    for g in G:
        col = {"Hot": "g", "Early": "a", "Quiet": "m"}[g["swing"]]
        H.append(f'<tr><td class="l">{esc(g["group"])}</td><td class="{col}">{g["swing"]}</td><td class="{"g" if g["rc"]>0 else "r" if g["rc"]<0 else "m"}">{"▲" if g["rc"]>0 else "▼" if g["rc"]<0 else "•"} {g["rank5"]} → {g["rank"]}</td><td>{g["leaders"]}</td><td>{g["a50"]:.0f}%</td></tr>')
    H.append('</table></div>')
    pl = W["plan"]
    H.append('<h2>Today\'s sector plan</h2><div class="grid">')
    H.append('<div class="card"><b class="g">Ready</b>' + ("".join(f'<div class="ck"><b>{esc(r["sector"])}</b> <span class="m">{esc(r["why"])}</span><div>' + " ".join(sym(s) for s in r["stocks"]) + '</div></div>' for r in pl["ready"]) or '<div class="m">Nothing ready</div>') + '</div>')
    H.append('<div class="card"><b class="a">Watch</b>' + ("".join(f'<div class="ck"><b>{esc(r["sector"])}</b> <span class="m">{esc(r["why"])}</span></div>' for r in pl["watch"]) or '<div class="m">None</div>') + '</div>')
    H.append('<div class="card"><b class="r">Avoid</b>' + ("".join(f'<div class="ck"><b>{esc(r["sector"])}</b> <span class="m">{esc(r["why"])}</span></div>' for r in pl["avoid"]) or '<div class="m">None</div>') + '</div></div>')
    H.append('<h2>Recent IPOs: which ones are acting strong</h2>')
    rec = I.get("recent", []) if I.get("ok") else []
    if not rec: H.append('<div class="card m">No IPO listed in the last 180 days is in our universe with enough history.</div>')
    intro = {"Strong": "Holding above listing and near their highs. Watch these for a breakout.", "Watch": "Above listing but pulled back. Wait for a new tight range.", "Too new": "Not enough trading days to judge.", "Avoid": "Below the listing-day open."}
    for stt in ("Strong", "Watch", "Too new", "Avoid"):
        its = [r for r in rec if r["status"] == stt]
        if not its: continue
        col = {"Strong": "g", "Watch": "a", "Too new": "m", "Avoid": "r"}[stt]
        H.append(f'<div class="card"><b class="{col}">{stt}</b> <span class="m">{intro[stt]}</span><div class="tw"><table><tr><th class="l">Stock</th><th class="l">Group</th><th>Listed</th><th>From listing open</th><th>From high</th></tr>' +
                 "".join(f'<tr><td class="l">{sym(r["sym"])}</td><td class="l">{esc(r["group"])}</td><td>{r["listed"]}</td><td>{c(r["from_list"])}</td><td>{r["off"]:.1f}%</td></tr>' for r in its) + '</table></div></div>')
    H.append('<h2>How this works</h2><div class="card"><p class="m">All numbers come from Yahoo daily bars for the Nifty Total Market list (Nifty 500 + Microcap 250), computed by <code>sector_desk.py</code> in the repository. Momentum leader = RS ≥ 80, above its 50-day average, within 15% of its 52-week high, 20-day average turnover at least ₹10 Cr. RS = average percentile of the 3- and 6-month return. Setups are simple, transparent chart rules for study. Nothing here is a recommendation.</p></div>')
    H.append(footer(R, M, X))
    data = json.dumps(dict(stocks=R["stock_json"], ids=R["ids"]), separators=(",", ":"))
    H.append(f'<script id="sd-data" type="application/json">{data}</script><script>{JS}</script></div></body></html>')
    return "".join(H)


def picker_html():
    return '<div class="sub">Open charts in: <button class="btn" data-src="tv">TradingView</button> <button class="btn" data-src="dhan">Dhan</button> <button class="btn" data-src="kite">Zerodha</button></div>'
