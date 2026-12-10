(function () {
  function ready(fn) {
    if (document.readyState !== 'loading') fn();
    else document.addEventListener('DOMContentLoaded', fn);
  }
  ready(function () {
    var dataEl = document.getElementById('wnbl-chart-data');
    var svg = document.querySelector('#wnbl-scatter svg');
    var tip = document.getElementById('wnbl-scatter-tip');
    var filter = document.getElementById('wnbl-team-filter');
    if (!dataEl || !svg || !filter) return;
    var points = (JSON.parse(dataEl.textContent).points || []).filter(function (p) {
      return p.fga40 != null && p.ts != null;
    });
    var ns = 'http://www.w3.org/2000/svg';
    var W = 640, H = 420, L = 58, R = 16, T = 18, B = 46;
    function el(name, attrs) {
      var node = document.createElementNS(ns, name);
      Object.keys(attrs).forEach(function (key) { node.setAttribute(key, attrs[key]); });
      return node;
    }
    var xs = points.map(function (p) { return p.fga40; });
    var ys = points.map(function (p) { return p.ts; });
    var x0 = Math.max(0, Math.floor(Math.min.apply(null, xs) - 1));
    var x1 = Math.ceil(Math.max.apply(null, xs) + 1);
    var y0 = Math.max(0, Math.floor(Math.min.apply(null, ys) - 4));
    var y1 = Math.min(100, Math.ceil(Math.max.apply(null, ys) + 4));
    function xPos(v) { return L + (v - x0) / (x1 - x0) * (W - L - R); }
    function yPos(v) { return T + (y1 - v) / (y1 - y0) * (H - T - B); }
    svg.appendChild(el('line', {x1: L, y1: T, x2: L, y2: H - B, stroke: '#cfc6ea'}));
    svg.appendChild(el('line', {x1: L, y1: H - B, x2: W - R, y2: H - B, stroke: '#cfc6ea'}));
    svg.appendChild(el('text', {x: (L + W - R) / 2, y: H - 8, 'text-anchor': 'middle', fill: '#2a1458', 'font-size': '13'})).textContent = 'Field-goal attempts per 40 minutes';
    var yLabel = el('text', {x: 16, y: (T + H - B) / 2, 'text-anchor': 'middle', fill: '#2a1458', 'font-size': '13', transform: 'rotate(-90 16 ' + ((T + H - B) / 2) + ')'});
    yLabel.textContent = 'True shooting %';
    svg.appendChild(yLabel);
    points.forEach(function (p) {
      var label = p.name + ', ' + p.team + '. ' + p.fga40 + ' attempts per 40, ' + p.ts + ' percent true shooting.';
      var dot = el('circle', {
        class: 'dot', cx: xPos(p.fga40).toFixed(1), cy: yPos(p.ts).toFixed(1), r: '7',
        fill: '#5b22c9', tabindex: '0', role: 'img', 'aria-label': label
      });
      dot.dataset.team = p.team;
      function show() { if (tip) tip.textContent = label; }
      dot.addEventListener('mouseenter', show);
      dot.addEventListener('focus', show);
      svg.appendChild(dot);
    });
    filter.addEventListener('change', function () {
      var team = filter.value;
      svg.querySelectorAll('.dot').forEach(function (dot) {
        var on = team === 'All' || dot.dataset.team === team;
        dot.classList.toggle('is-dim', !on);
        if (on) dot.removeAttribute('aria-hidden');
        else dot.setAttribute('aria-hidden', 'true');
      });
      if (tip) tip.textContent = team === 'All' ? 'Showing every team.' : 'Showing ' + team + '. The other dots are dimmed.';
    });
  });
})();
