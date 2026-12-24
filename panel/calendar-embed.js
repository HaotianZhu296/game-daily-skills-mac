
(function () {
  const game = document.body.dataset.game;
  const root = document.getElementById("game-cal");
  if (!game || !root) return;
  const now = new Date();
  const today = now.getFullYear() + "-" + String(now.getMonth()+1).padStart(2,"0") + "-" + String(now.getDate()).padStart(2,"0");
  let view = new Date(now.getFullYear(), now.getMonth(), 1);
  function ymd(d){ const y=d.getFullYear(), m=String(d.getMonth()+1).padStart(2,"0"), day=String(d.getDate()).padStart(2,"0"); return y+"-"+m+"-"+day; }
  function dayMs(s){ const [y,m,d]=s.split("-").map(Number); return Date.UTC(y, m-1, d); }
  function esc(s){ return String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }
  function md(s){ return Number(s.slice(5,7)) + "/" + Number(s.slice(8,10)); }
  function addDays(key, n){ const d=new Date(key+"T00:00:00Z"); d.setUTCDate(d.getUTCDate()+n); return d.toISOString().slice(0,10); }
  function render() {
    const y = view.getFullYear(), m = view.getMonth();
    const monthStart = ymd(new Date(y, m, 1));
    const monthEnd = ymd(new Date(y, m+1, 0));
    const overlapping = EVENTS.filter(e => e.game === game && e.end >= monthStart && e.start <= monthEnd);
    let rangeStart = monthStart;
    let rangeEnd = monthEnd;
    overlapping.forEach(e => { if (e.end > rangeEnd) rangeEnd = e.end; });
    root.querySelector(".cal-range").textContent = md(rangeStart) + " – " + md(rangeEnd);
    const t0 = dayMs(rangeStart);
    const t1 = dayMs(addDays(rangeEnd, 1));
    const span = t1 - t0;
    function pct(key){ return (dayMs(key) - t0) / span * 100; }
    const list = overlapping.slice().sort((a,b) => a.start.localeCompare(b.start) || a.end.localeCompare(b.end));
    const keys = new Set();
    list.forEach(e => {
      if (e.start >= rangeStart && e.start <= rangeEnd) keys.add(e.start);
      if (e.end >= rangeStart && e.end <= rangeEnd) keys.add(e.end);
    });
    if (today >= rangeStart && today <= rangeEnd) keys.add(today);
    const marks = [...keys].sort();
    let axis = '<div class="cal-axis">';
    const placed = [];
    marks.forEach(k => {
      const left = Math.min(98, Math.max(1, pct(k)));
      const label = md(k) + (k===today ? " 今天" : "");
      const half = label.length * 0.7;
      let row = 0;
      while (row < 4 && placed.some(p => p.row === row && Math.abs(p.left - left) < p.half + half + 1.2)) row++;
      if (row >= 4) return;
      placed.push({left, row, half});
      axis += '<span class="cal-tick' + (k===today ? " today" : "") + '" style="left:' + left + '%;bottom:' + (row*18) + 'px">' + label + '</span>';
    });
    axis += '</div>';
    let rows = '<div class="cal-rows">';
    if (!list.length) rows += '<div class="cal-empty">这个月没有活动</div>';
    list.forEach(e => {
      const a = e.start > rangeStart ? e.start : rangeStart;
      const b = addDays(e.end < rangeEnd ? e.end : rangeEnd, 1);
      const left = pct(a);
      const width = Math.max(1.2, pct(b) - left);
      let guides = "";
      marks.forEach(k => { guides += '<i class="cal-guide' + (k===today?" today":"") + '" style="left:' + pct(k) + '%"></i>'; });
      rows += '<div class="cal-row"><div class="cal-name" title="' + esc(e.name) + '">' + esc(e.name) + '</div><div class="cal-track">' + guides + '<div class="cal-bar ' + game + '" style="left:' + left + '%;width:' + width + '%" title="' + esc(e.name) + ' ' + e.start + ' ~ ' + e.end + '">' + esc(e.name) + '</div></div></div>';
    });
    rows += '</div>';
    root.querySelector(".cal-body").innerHTML = axis + rows;
  }
  root.querySelector(".cal-prev").onclick = () => { view = new Date(view.getFullYear(), view.getMonth()-1, 1); render(); };
  root.querySelector(".cal-next").onclick = () => { view = new Date(view.getFullYear(), view.getMonth()+1, 1); render(); };
  root.querySelector(".cal-today").onclick = () => { view = new Date(now.getFullYear(), now.getMonth(), 1); render(); };
  render();
})();
