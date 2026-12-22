// Charts and table of the map page. Data: window.DATA (assets/data.js, built by `python -m dealflow build-site`).
// Text: window.I18N (assets/i18n.js), picked by the page's <html lang>.
(function () {
const DATA = window.DATA, L = window.I18N[document.documentElement.lang] || window.I18N.tr;
const SECTOR = L.sector, STAGE = L.stage, LINK = L.link;
// Escape text before it goes into innerHTML: names come from news articles via an LLM.
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const share = ([a, b]) => Math.round(100 * a / b);
const fmtUSD = v => { const n = (x, d) => x.toLocaleString(L.locale, {maximumFractionDigits: d});
  return v == null ? "—" : v >= 1e9 ? n(v / 1e9, 2) + L.units[0] : v >= 1e6 ? n(v / 1e6, 1) + L.units[1] : n(Math.round(v / 1e3), 0) + L.units[2]; };
const $ = id => document.getElementById(id);
const tip = $("tip");
function showTip(e, html){ tip.innerHTML = html; tip.hidden = false; moveTip(e); }
function moveTip(e){ const w = tip.offsetWidth, h = tip.offsetHeight; let x = e.clientX+14, y = e.clientY+14;
  if (x+w > innerWidth-8) x = e.clientX-w-14; if (y+h > innerHeight-8) y = e.clientY-h-14; tip.style.left = x+"px"; tip.style.top = y+"px"; }
function hideTip(){ tip.hidden = true; }
const NS = "http://www.w3.org/2000/svg";
const CHARTS = [];
function el(tag, attrs, parent){ const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (parent) parent.appendChild(n); return n; }
function txt(parent, x, y, s, attrs={}){ const t = el("text", {x, y, ...attrs}, parent); t.textContent = s; return t; }
// rounded-top bar path anchored at baseline
function barPath(x, y, w, h, r){ r = Math.min(r, w/2, h); return `M${x},${y+h}V${y+r}Q${x},${y} ${x+r},${y}H${x+w-r}Q${x+w},${y} ${x+w},${y+r}V${y+h}Z`; }
function hbarPath(x, y, w, h, r){ r = Math.min(r, h/2, w); return `M${x},${y}H${x+w-r}Q${x+w},${y} ${x+w},${y+r}V${y+h-r}Q${x+w},${y+h} ${x+w-r},${y+h}H${x}Z`; }
const bar = (name, v, col, cls="") => `<div class="bar2 ${cls}"><span>${name}</span><div class="t"><div class="f" style="width:${Math.max(1, v*100)}%;background:var(${col})"></div></div><span class="p">${L.pct(Math.round(v*100))}</span></div>`;

// ---------- KPIs & findings ----------
const K = DATA.kpi, I = DATA.insights, inv = DATA.investors, T = DATA.timeline;
const fd = s => new Date(s).toLocaleDateString(L.locale, {month: "long", year: "numeric", timeZone: "UTC"});
$("m-range").textContent = `${fd(K.from)} – ${fd(K.to)}`;
$("k-deals").textContent = K.deals;
$("k-rounds").textContent = K.rounds;
$("k-acq").textContent = K.acq;
$("k-unknown").textContent = L.pct(share([K.unknown_stage, K.rounds]));
$("k-amount").textContent = L.pct(share([K.rounds - K.amount_disclosed, K.rounds]));
const safeInv = inv.map(i => ({...i, name: esc(i.name)}));
$("findings").innerHTML = L.findings(I, K, safeInv, share).filter(Boolean)
  .map((f, i) => `<li><i>${String(i+1).padStart(2, "0")}</i><span>${f}</span></li>`).join("");
$("n-time").innerHTML = L.timeNote(I, share);
$("n-sec").innerHTML = L.sectorNote(I);
$("n-transp").innerHTML = L.transpNote(I);
$("n-coverage").innerHTML = L.coverageNote(I);

// ---------- Timeline (stacked bars, one count axis; dashed line = articles published by Egirişim) ----------
CHARTS.push(function(){
  const box = $("c-time"); box.innerHTML = "";
  const W = Math.max(320, box.clientWidth), small = W < 560, H = small ? 278 : 318, m = {t:16,r:8,b:small?80:76,l:30};
  const svg = el("svg", {viewBox:`0 0 ${W} ${H}`, width:"100%", role:"img", "aria-label":L.time.aria}, box);
  const keys = ["hq_turkey","turkish_founders","turkish_investor"], cols = ["--s1","--s2","--s3"];
  const art = T.every(r => r.articles != null);
  const tot = T.map(r=>keys.reduce((s,k)=>s+r[k],0)), max = Math.ceil(Math.max(...tot, ...(art ? T.map(r=>r.articles) : []))/10)*10;
  const iw = W-m.l-m.r, ih = H-m.t-m.b, bw = iw/T.length, y = v => m.t+ih-ih*v/max;
  const g = el("g",{class:"grid"},svg);
  for (let v=0; v<=max; v+=max>60?20:10){ el("line",{x1:m.l,x2:W-m.r,y1:y(v),y2:y(v)},g); txt(svg, m.l-8, y(v)+4, v, {"text-anchor":"end"}); }
  T.forEach((r,i)=>{
    const x = m.l+i*bw+bw*0.2, w = bw*0.6; let acc = 0;
    keys.forEach((k,j)=>{ if(!r[k]) return; const top = y(acc+r[k]), bot = y(acc), last = keys.slice(j+1).every(kk=>!r[kk]);
      const h = bot-top-(acc>0?2:0);
      el("path",{d: last ? barPath(x, top, w, h, 4) : `M${x},${top}h${w}v${h}h${-w}Z`, fill:`var(${cols[j]})`}, svg); acc += r[k]; });
    txt(svg, x+w/2, H-m.b+18, small ? L.time.qShort(r.q) : L.time.q(r.q), {"text-anchor":"middle", class:"lbl"});
    // under the bar, not on top of it: there the total would collide with the dashed line
    txt(svg, x+w/2, H-m.b+36, small ? tot[i] : L.time.total(tot[i]), {"text-anchor":"middle", class:"val"});
    txt(svg, x+w/2, H-m.b+54, small ? L.time.acqShort(r.acquisition) : L.time.acq(r.acquisition), {"text-anchor":"middle"});
  });
  if (art) {
    const cx = i => m.l+i*bw+bw/2;
    el("path",{d:T.map((r,i)=>`${i?"L":"M"}${cx(i)},${y(r.articles)}`).join(""), fill:"none", stroke:"var(--ink-2)", "stroke-width":1.5, "stroke-dasharray":"4 4"}, svg);
    T.forEach((r,i)=>el("circle",{cx:cx(i), cy:y(r.articles), r:3.5, fill:"var(--panel)", stroke:"var(--ink-2)", "stroke-width":1.5}, svg));
  }
  T.forEach((r,i)=>{
    const hit = el("rect",{x:m.l+i*bw, y:m.t, width:bw, height:ih, fill:"transparent"}, svg);
    hit.addEventListener("mousemove", e=>showTip(e, `<b>${L.time.q(r.q)}</b>${keys.map((k,j)=>`<div><i class="sw" style="background:var(${cols[j]})"></i> ${LINK[k]}: <span class="k">${r[k]}</span></div>`).join("")}<div class="k">${L.time.acqTip(r.acquisition)}</div>${art?`<div class="k">${L.time.articlesTip(r.articles)}</div>`:""}`));
    hit.addEventListener("mouseleave", hideTip);
  });
  el("line",{x1:m.l,x2:W-m.r,y1:y(0),y2:y(0),class:"base"},svg);
});

// ---------- Investors (horizontal stacked: led + participated) ----------
CHARTS.push(function(){
  const box = $("c-inv"); box.innerHTML = "";
  const W = Math.max(320, box.clientWidth), rows = inv.slice(0,15), rowH = 26, m = {t:8,r:30,b:8,l:Math.min(190, W*0.46)}, H = m.t+m.b+rows.length*rowH;
  const svg = el("svg",{viewBox:`0 0 ${W} ${H}`, width:"100%", role:"img", "aria-label":L.inv.aria}, box);
  const max = Math.max(...rows.map(r=>r.deals)), iw = W-m.l-m.r, x = v => iw*v/max;
  rows.forEach((r,i)=>{
    const yy = m.t+i*rowH, bh = 14, by = yy+(rowH-bh)/2;
    txt(svg, m.l-10, by+11, r.name, {"text-anchor":"end", class:"lbl"});
    if (r.led) el("path",{d:`M${m.l},${by}h${Math.max(0,x(r.led)-1)}v${bh}h${-Math.max(0,x(r.led)-1)}Z`, fill:"var(--lead)"}, svg);
    const pw = x(r.deals-r.led); if (pw>0) el("path",{d:hbarPath(m.l+x(r.led)+(r.led?1:0), by, pw-(r.led?1:0), bh, 4), fill:"var(--part)"}, svg);
    txt(svg, m.l+x(r.deals)+6, by+11, r.deals, {class:"val"});
    const hit = el("rect",{x:0, y:yy, width:W, height:rowH, fill:"transparent"}, svg);
    hit.addEventListener("mousemove", e=>showTip(e, `<b>${esc(r.name)}</b><span class="k">${L.inv.tip(r)}</span><div class="k">${L.inv.top(SECTOR[r.top_sector])}</div>`));
    hit.addEventListener("mouseleave", hideTip);
  });
  el("line",{x1:m.l,x2:m.l,y1:m.t,y2:H-m.b,class:"base"},svg);
});

// ---------- Network (static force layout of the largest connected group, fitted to the box) ----------
CHARTS.push(function(){
  const box = $("c-net");
  if (!window.d3) { box.innerHTML = `<p class="sub">${L.net.fail}</p>`; return; }
  box.innerHTML = "";
  const W = Math.max(320, box.clientWidth), small = W < 560, H = small ? 440 : 500;
  // keep the largest connected component: isolated investors would float at the edges
  const adj = new Map(DATA.network.nodes.map(n=>[n.id, []]));
  DATA.network.links.forEach(l=>{ adj.get(l.source).push(l.target); adj.get(l.target).push(l.source); });
  let best = new Set();
  for (const start of adj.keys()) { const seen = new Set([start]), todo = [start];
    while (todo.length) for (const nb of adj.get(todo.pop())) if (!seen.has(nb)) { seen.add(nb); todo.push(nb); }
    if (seen.size > best.size) best = seen; }
  $("net-caption").textContent = L.net.caption(best.size, DATA.network.nodes.length);
  const nodes = DATA.network.nodes.filter(n=>best.has(n.id)).map(d=>({...d}));
  const links = DATA.network.links.filter(l=>best.has(l.source)).map(d=>({...d}));
  const r = d => (small ? 3 : 4) + Math.sqrt(d.deals)*(small ? 2.2 : 3);
  let seed = 7; const rand = () => (seed = (seed*16807) % 2147483647) / 2147483647;
  nodes.forEach(n=>{ n.x = (rand()-0.5)*W; n.y = (rand()-0.5)*H*0.5; });
  const sim = d3.forceSimulation(nodes).randomSource(rand)
    .force("link", d3.forceLink(links).id(d=>d.id).distance(l=>(small?60:90)/Math.sqrt(l.w)).strength(0.3))
    .force("charge", d3.forceManyBody().strength(small ? -110 : -260))
    .force("collide", d3.forceCollide(d=>r(d)+(small?4:8)))
    // a weaker pull sideways than up/down gives a wide layout that fills the box
    .force("x", d3.forceX(0).strength(small ? 0.05 : 0.02)).force("y", d3.forceY(0).strength(small ? 0.06 : 0.12)).stop();
  for (let i=0;i<500;i++) sim.tick();
  // fit the layout into the box (positions scale, circles keep their size)
  const pad = 24, x0 = d3.min(nodes, d=>d.x), x1 = d3.max(nodes, d=>d.x), y0 = d3.min(nodes, d=>d.y), y1 = d3.max(nodes, d=>d.y);
  const s = Math.min((W-2*pad)/(x1-x0||1), (H-2*pad-16)/(y1-y0||1));
  const ox = (W-(x1-x0)*s)/2, oy = (H-(y1-y0)*s)/2+8;
  nodes.forEach(d=>{ d.x = ox+(d.x-x0)*s; d.y = oy+(d.y-y0)*s; });
  const svg = el("svg",{viewBox:`0 0 ${W} ${H}`, width:"100%", role:"img", "aria-label":L.net.aria}, box);
  const gl = el("g",{},svg), gn = el("g",{},svg), gt = el("g",{},svg);
  const nb = new Map(nodes.map(n=>[n.id,new Set()]));
  const Ls = links.map(l=>{ nb.get(l.source.id).add(l.target.id); nb.get(l.target.id).add(l.source.id);
    const ln = el("line",{x1:l.source.x,y1:l.source.y,x2:l.target.x,y2:l.target.y,stroke:"var(--axis)","stroke-width":0.6+l.w*0.9,"stroke-opacity":0.7},gl); ln._d = l; return ln; });
  const N = nodes.map(n=>{ const c = el("circle",{cx:n.x,cy:n.y,r:r(n),fill: n.tr_share>=0.5 ? "var(--s1)" : "var(--s2)",stroke:"var(--panel)","stroke-width":2},gn); c._d = n; return c; });
  // labels for the busiest investors: try above, below, right, left; skip if every spot hits another label
  // (the top ones may cover small circles; the rest must not)
  const placed = [], T2 = [], hits = (b, top) => placed.some(p=>!(b.x2<p.x1||b.x1>p.x2||b.y2<p.y1||b.y1>p.y2)) ||
    (!top && nodes.some(o=>o.x+r(o)>b.x1 && o.x-r(o)<b.x2 && o.y+r(o)>b.y1 && o.y-r(o)<b.y2 && !b.own.has(o)));
  nodes.filter(n=>n.deals >= (small ? 8 : 5)).sort((a,b)=>b.deals-a.deals).forEach((n, rank)=>{
    const t = txt(gt, 0, 0, n.id, {class:"lbl", style:"paint-order:stroke;stroke:var(--panel);stroke-width:3px;font-weight:500"});
    const w = t.getComputedTextLength() || n.id.length*6.6, h = 13, rr = r(n);
    const spots = [[n.x-w/2, n.y-rr-4-h], [n.x-w/2, n.y+rr+4], [n.x+rr+4, n.y-h/2], [n.x-rr-4-w, n.y-h/2]];
    const spot = spots.map(([x,y])=>({x1:x-2, x2:x+w+2, y1:y, y2:y+h, own:new Set([n])}))
      .find(b=>b.x1>=0 && b.x2<=W && b.y1>=0 && b.y2<=H && !hits(b, rank < (small ? 4 : 8)));
    if (!spot) { t.remove(); return; }
    placed.push(spot); t.setAttribute("x", spot.x1+2); t.setAttribute("y", spot.y2-2); t._d = n; T2.push(t); });
  function focus(id){
    const nbs = id ? nb.get(id) : null;
    N.forEach(c=>c.setAttribute("opacity", !id || c._d.id===id || nbs.has(c._d.id) ? 1 : 0.15));
    Ls.forEach(l=>{ const on = id && (l._d.source.id===id || l._d.target.id===id); l.setAttribute("stroke", on ? "var(--accent)" : "var(--axis)"); l.setAttribute("stroke-opacity", !id ? 0.7 : on ? 1 : 0.08); });
    T2.forEach(t=>t.setAttribute("opacity", !id || t._d.id===id || nbs.has(t._d.id) ? 1 : 0.15));
  }
  N.forEach(c=>{ const n = c._d;
    c.addEventListener("mousemove", e=>{ focus(n.id); const partners = [...nb.get(n.id)];
      const top = links.filter(l=>l.source.id===n.id||l.target.id===n.id).sort((a,b)=>b.w-a.w).slice(0,4).map(l=>`${esc(l.source.id===n.id?l.target.id:l.source.id)} (${l.w})`);
      showTip(e, `<b>${esc(n.id)}</b><span class="k">${L.net.tip(n, partners.length)}</span>${top.length?`<div class="k">${L.net.top}: ${top.join(", ")}</div>`:""}`); });
    c.addEventListener("mouseleave", ()=>{ focus(null); hideTip(); });
    c.setAttribute("tabindex","0"); c.addEventListener("focus", ()=>focus(n.id)); c.addEventListener("blur", ()=>focus(null));
  });
});

// ---------- Sectors ----------
CHARTS.push(function(){
  const S = Object.entries(DATA.sectors).map(([k,v])=>({k, tr:v.hq_turkey, ab:v.abroad, n:v.hq_turkey+v.abroad})).sort((a,b)=>b.n-a.n);
  const box = $("c-sec"); box.innerHTML = "";
  const W = Math.max(320, box.clientWidth), rowH = 26, m = {t:8,r:30,b:8,l:Math.min(190, W*0.46)}, H = m.t+m.b+S.length*rowH;
  const svg = el("svg",{viewBox:`0 0 ${W} ${H}`, width:"100%", role:"img", "aria-label":L.sec.aria}, box);
  const max = S[0].n, iw = W-m.l-m.r, x = v => iw*v/max;
  S.forEach((s,i)=>{ const yy = m.t+i*rowH, bh = 14, by = yy+(rowH-bh)/2;
    txt(svg, m.l-10, by+11, SECTOR[s.k]||s.k, {"text-anchor":"end", class:"lbl"});
    if (s.tr) el("path",{d: s.ab ? `M${m.l},${by}h${x(s.tr)-1}v${bh}h${-(x(s.tr)-1)}Z` : hbarPath(m.l,by,x(s.tr),bh,4), fill:"var(--s1)"}, svg);
    if (s.ab) el("path",{d:hbarPath(m.l+x(s.tr)+(s.tr?1:0), by, x(s.ab)-(s.tr?1:0), bh, 4), fill:"var(--s2)"}, svg);
    txt(svg, m.l+x(s.n)+6, by+11, s.n, {class:"val"});
    const hit = el("rect",{x:0,y:yy,width:W,height:rowH,fill:"transparent"},svg);
    hit.addEventListener("mousemove", e=>showTip(e, `<b>${SECTOR[s.k]}</b><span class="k">${L.sec.tip(s)}</span>`));
    hit.addEventListener("mouseleave", hideTip);
  });
  el("line",{x1:m.l,x2:m.l,y1:m.t,y2:H-m.b,class:"base"},svg);
});
const drawAll = () => CHARTS.forEach(f=>f());
drawAll();
let rw = innerWidth, rt; addEventListener("resize", ()=>{ clearTimeout(rt); rt = setTimeout(()=>{ if (Math.abs(innerWidth-rw)>40){ rw = innerWidth; drawAll(); } }, 150); });

// ---------- Transparency: what the news leaves out ----------
(function(){
  const M = I.missing_by_link, rows = Object.keys(M).map(k=>`<tr><td class="tr-head">${LINK[k]}<small>${L.transp.rounds(M[k].stage[1])}</small></td><td><div class="bars2">${
    bar(L.transp.stage, M[k].stage[0]/M[k].stage[1], "--s2", "wide")}${bar(L.transp.amount, M[k].amount[0]/M[k].amount[1], "--axis", "wide")}</div></td></tr>`);
  rows.push(`<tr><td class="tr-head">${L.transp.acq}<small>${L.transp.deals(I.acq_price_missing[1])}</small></td><td><div class="bars2">${
    bar(L.transp.price, I.acq_price_missing[0]/I.acq_price_missing[1], "--s2", "wide")}</div></td></tr>`);
  $("t-body").innerHTML = rows.join("");
})();

// ---------- Evaluation ----------
(function(){
  const E = DATA.eval, body = $("ev-body"), note = $("ev-note");
  if (!E) { $("ek").hidden = true; return; }
  function draw(mode){
    body.innerHTML = E.fields.map((f,i)=>`<tr><td>${L.eval.fields[f]||f}</td><td><div class="bars2">${bar("Claude",E[mode].claude[i],"--s1")}${bar("Gemma",E[mode].gemma[i],"--s2")}</div></td></tr>`).join("");
    note.textContent = L.eval.notes[mode];
    $("ev-raw").setAttribute("aria-pressed", mode==="raw");
    $("ev-adj").setAttribute("aria-pressed", mode==="adj");
  }
  $("ev-raw").onclick = ()=>draw("raw");
  $("ev-adj").onclick = ()=>draw("adj");
  draw("raw");
})();

// ---------- Deal table (a list of cards on small screens, shown in pages there) ----------
(function(){
  const D = DATA.deals, body = $("d-body"), cnt = $("d-count"), more = $("d-more");
  const q = $("f-q"), fl = $("f-link"), fs = $("f-stage"), fc = $("f-sector");
  const small = matchMedia("(max-width:760px)"), PAGE = 25;
  let limit = PAGE;
  Object.entries(LINK).forEach(([k,v])=>fl.add(new Option(v,k)));
  [...new Set(D.map(d=>d.stage))].sort((a,b)=>Object.keys(STAGE).indexOf(a)-Object.keys(STAGE).indexOf(b)).forEach(k=>fs.add(new Option(STAGE[k],k)));
  [...new Set(D.map(d=>d.sector))].sort((a,b)=>(SECTOR[a]||a).localeCompare(SECTOR[b]||b,L.locale)).forEach(k=>fc.add(new Option(SECTOR[k]||k,k)));
  function render(){
    const term = q.value.trim().toLocaleLowerCase(L.locale);
    const rows = D.filter(d => (!fl.value||d.link===fl.value) && (!fs.value||d.stage===fs.value) && (!fc.value||d.sector===fc.value) &&
      (!term || [d.company,...d.lead,...d.other].join(" ").toLocaleLowerCase(L.locale).includes(term)));
    const shown = small.matches ? rows.slice(0, limit) : rows;
    cnt.textContent = L.table.count(rows.length, D.length);
    body.innerHTML = shown.map(d=>`<tr><td class="num date">${d.date}</td><td class="co">${esc(d.company)}<small>${esc(SECTOR[d.sector]||d.sector)}${d.hq?" · "+esc(d.hq):""} · ${LINK[d.link]}</small></td><td class="stage"><span class="chip">${STAGE[d.stage]||d.stage}</span></td><td class="num amt">${d.usd?fmtUSD(d.usd):"—"}</td><td class="lead" data-label="${L.table.lead}">${esc(d.lead.join(", "))}</td><td class="other" data-label="${L.table.other}">${esc(d.other.slice(0,6).join(", "))}${d.other.length>6?` +${d.other.length-6}`:""}</td><td class="src">${(d.urls||[d.url]).map((u,i,all)=>`<a href="${esc(u)}" target="_blank" rel="noopener" style="white-space:nowrap">${L.table.source}${all.length>1?" "+(i+1):""}</a>`).join("<br>")}</td></tr>`).join("") || `<tr><td colspan="7">${L.table.empty}</td></tr>`;
    more.hidden = shown.length >= rows.length;
    more.textContent = L.table.more(Math.min(PAGE, rows.length - shown.length));
  }
  [q,fl,fs,fc].forEach(x=>x.addEventListener("input", ()=>{ limit = PAGE; render(); }));
  more.addEventListener("click", ()=>{ limit += PAGE; render(); });
  small.addEventListener("change", render);
  render();
})();

// ---------- Top navigation: mark the section in view ----------
(function(){
  const links = [...document.querySelectorAll(".topnav ul a")], byId = new Map(links.map(a=>[a.hash.slice(1), a]));
  const io = new IntersectionObserver(es=>es.forEach(e=>{ if (e.isIntersecting) { links.forEach(a=>a.removeAttribute("aria-current"));
    const a = byId.get(e.target.id); if (a) { a.setAttribute("aria-current","true"); const ul = a.closest("ul");
      ul.scrollTo({left: a.parentElement.offsetLeft - (ul.clientWidth - a.offsetWidth) / 2}); } } }),
    {rootMargin:"-45% 0px -50% 0px"});
  byId.forEach((_, id)=>{ const s = $(id); if (s) io.observe(s); });
})();
})();
