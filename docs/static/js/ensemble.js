/* Interactive ensemble explorer: a 3Dmol viewer linked to a PCA scatter, a
   free-energy surface and a radius-of-gyration histogram, all driven by one
   JSON bundle written by src/export_web.py in the harness.

   No build step, no framework. Data file: data/<case>_ensemble.json + .pdb. */
(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  function $(id) { return document.getElementById(id); }
  function s(tag, attrs, text) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    return e;
  }

  // Sequential colour ramp (Tol-ish blue to orange), light background safe.
  var RAMP = ['#2c5e8f', '#4a86b8', '#7fb3d3', '#cfd8dc', '#f3c17a', '#e08c4a', '#c3561f'];
  function ramp(t) {
    t = Math.max(0, Math.min(1, t));
    var x = t * (RAMP.length - 1), i = Math.floor(x), f = x - i;
    if (i >= RAMP.length - 1) return RAMP[RAMP.length - 1];
    return mix(RAMP[i], RAMP[i + 1], f);
  }
  // Free-energy ramp: one hue, dark where the model spends its time, pale where
  // it rarely goes. t = 0 is the free-energy minimum.
  var FES = ['#102c47', '#1f4d78', '#3f7bae', '#8fb6d6', '#cfe0ee', '#f2f6fa'];
  function fesColour(t) {
    t = Math.max(0, Math.min(1, t));
    var x = t * (FES.length - 1), i = Math.floor(x), f = x - i;
    if (i >= FES.length - 1) return FES[FES.length - 1];
    return mix(FES[i], FES[i + 1], f);
  }
  function mix(a, b, f) {
    function p(c) { return [parseInt(c.substr(1, 2), 16), parseInt(c.substr(3, 2), 16), parseInt(c.substr(5, 2), 16)]; }
    var A = p(a), B = p(b);
    return 'rgb(' + A.map(function (v, i) { return Math.round(v + (B[i] - v) * f); }).join(',') + ')';
  }

  var D = null;        // the JSON bundle
  var models = [];     // exported frame indices, in PDB model order
  var viewer = null;
  var current = 0;     // index into models
  var playing = null;
  var mode = 'single'; // single | overlay
  var colourBy = 'rmsd';
  var view = 'scatter';

  function fail(msg) {
    var host = $('ens');
    if (host) host.innerHTML = '<p class="ch-sub" style="padding:2rem;text-align:center">' + msg + '</p>';
  }

  function init(caseName) {
    Promise.all([
      fetch('data/' + caseName + '_ensemble.json').then(function (r) {
        if (!r.ok) throw new Error('no bundle'); return r.json();
      }),
      fetch('data/' + caseName + '_ensemble.pdb').then(function (r) {
        if (!r.ok) throw new Error('no structures'); return r.text();
      })
    ]).then(function (res) {
      D = res[0];
      models = D.exported_frames;
      buildViewer(res[1]);
      buildControls();
      draw();
      show(models.indexOf(D.medoid_frame) >= 0 ? models.indexOf(D.medoid_frame) : 0);
    }).catch(function (e) {
      fail('The ensemble bundle is not in <code>data/</code> yet. Run ' +
           '<code>./reproduce.sh smoke</code> in the harness and copy ' +
           '<code>web/data/</code> here. (' + e.message + ')');
    });
  }

  function buildViewer(pdbText) {
    var host = $('viewer');
    viewer = $3Dmol.createViewer(host, { backgroundColor: 'white' });
    viewer.addModelsAsFrames(pdbText, 'pdb');
    applyStyle('#2c5e8f', 1);
    viewer.zoomTo();
    viewer.render();
  }

  // A cartoon alone is invisible for short peptides with no assigned secondary
  // structure, so the backbone is always drawn as well.
  function applyStyle(colour, opacity) {
    var st = {
      cartoon: { color: colour, thickness: 0.3, opacity: opacity },
      stick: { radius: 0.14, color: colour, opacity: opacity }
    };
    if (D && D.n_residues > 60) delete st.stick;   // sticks get noisy on big chains
    viewer.setStyle({}, st);
  }

  function colourOf(frameIdx) {
    var f = D.frames[frameIdx];
    if (colourBy === 'rg') {
      var rgs = D.frames.map(function (x) { return x.rg; });
      return ramp((f.rg - Math.min.apply(null, rgs)) / (Math.max.apply(null, rgs) - Math.min.apply(null, rgs) || 1));
    }
    var rs = D.frames.map(function (x) { return x.rmsd; });
    return ramp(f.rmsd / (Math.max.apply(null, rs) || 1));
  }

  function show(i) {
    if (!viewer) return;
    current = (i + models.length) % models.length;
    if (mode === 'overlay') return;
    viewer.setFrame(current).then(function () {
      applyStyle(colourOf(models[current]), 1);
      viewer.render();
    });
    var f = D.frames[models[current]];
    $('fr-label').innerHTML = 'sample <b>' + (models[current] + 1) + '</b> of ' + D.n_frames +
      (models[current] === D.medoid_frame ? ' &middot; most representative' : '') +
      ' &nbsp;|&nbsp; R<sub>g</sub> ' + f.rg.toFixed(2) + ' &#8491;' +
      ' &nbsp;|&nbsp; RMSD ' + f.rmsd.toFixed(2) + ' &#8491;';
    $('fr-slider').value = current;
    draw();
  }

  function setOverlay(on) {
    mode = on ? 'overlay' : 'single';
    if (on) {
      stop();
      applyStyle('#2c5e8f', 0.35);
      viewer.render();
      $('fr-label').innerHTML = 'faded view: the structure stays dim so the sampled spread, ' +
        'not one conformation, is what you read';
    } else {
      show(current);
    }
  }

  function play() {
    if (playing) return stop();
    $('btn-play').innerHTML = '<span class="icon"><i class="fas fa-pause"></i></span><span>Pause</span>';
    playing = setInterval(function () { show(current + 1); }, 180);
  }
  function stop() {
    if (playing) clearInterval(playing);
    playing = null;
    var b = $('btn-play');
    if (b) b.innerHTML = '<span class="icon"><i class="fas fa-play"></i></span><span>Play</span>';
  }

  function buildControls() {
    $('fr-slider').max = models.length - 1;
    $('fr-slider').addEventListener('input', function () { stop(); show(+this.value); });
    $('btn-play').addEventListener('click', play);
    $('btn-overlay').addEventListener('click', function () {
      this.classList.toggle('on');
      setOverlay(this.classList.contains('on'));
    });
    document.querySelectorAll('[data-view]').forEach(function (b) {
      b.addEventListener('click', function () {
        document.querySelectorAll('[data-view]').forEach(function (x) { x.classList.remove('on'); });
        b.classList.add('on');
        view = b.dataset.view;
        draw();
      });
    });
    document.querySelectorAll('[data-colour]').forEach(function (b) {
      b.addEventListener('click', function () {
        document.querySelectorAll('[data-colour]').forEach(function (x) { x.classList.remove('on'); });
        b.classList.add('on');
        colourBy = b.dataset.colour;
        if (mode === 'single') show(current);
        draw();
      });
    });
    $('meta').innerHTML =
      '<b>' + D.label + '</b> &middot; ' + D.n_residues + ' residues &middot; ' +
      D.n_frames.toLocaleString() + ' sampled structures &middot; ' +
      models.length + ' shown &middot; sequence <code>' + D.sequence + '</code>';
  }

  // ---- the 2D panel: PCA scatter, free-energy surface, or Rg histogram -----
  function draw() {
    var host = $('plot');
    if (!host || !D) return;
    host.innerHTML = '';
    var w = host.clientWidth || 520, h = Math.round(w * 0.72);
    var pad = { l: 48, r: 14, t: 14, b: 42 };
    var svg = s('svg', { viewBox: '0 0 ' + w + ' ' + h, width: '100%', role: 'img' });

    if (view === 'rg') {
      note('How compact the sampled structures are. The orange line marks the one on the left.');
      return drawRg(host, svg, w, h, pad);
    }
    if (view === 'scatter') note('Hover a point for its numbers; click to load that structure.');

    var xs = D.frames.map(function (f) { return f.pc1; });
    var ys = D.frames.map(function (f) { return f.pc2; });
    var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs);
    var y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
    var X = function (v) { return pad.l + (v - x0) / (x1 - x0 || 1) * (w - pad.l - pad.r); };
    var Y = function (v) { return h - pad.b - (v - y0) / (y1 - y0 || 1) * (h - pad.t - pad.b); };

    if (view === 'fes') {
      var fes = D.fes, xe = fes.x_edges, ye = fes.y_edges, F = fes.free_energy;
      var finite = [].concat.apply([], F).filter(function (v) { return v != null; });
      var fmax = Math.max.apply(null, finite) || 1;
      for (var i = 0; i < F.length; i++) {
        for (var j = 0; j < F[i].length; j++) {
          var v = F[i][j];
          if (v == null) continue;
          svg.appendChild(s('rect', {
            x: X(xe[i]), y: Y(ye[j + 1]),
            width: Math.max(1, X(xe[i + 1]) - X(xe[i])),
            height: Math.max(1, Y(ye[j]) - Y(ye[j + 1])),
            fill: fesColour(v / fmax), 'shape-rendering': 'crispEdges'
          }));
        }
      }
      note('Dark is where the model spends its time; pale is rarely visited. ' +
           'Range 0 to ' + fmax.toFixed(1) + ' kcal/mol at 298 K.');
    } else {
      D.frames.forEach(function (f, idx) {
        var c = s('circle', {
          cx: X(f.pc1), cy: Y(f.pc2), r: f.exported ? 3.4 : 2,
          fill: colourOf(idx), 'fill-opacity': f.exported ? 0.95 : 0.35,
          stroke: f.exported ? '#fff' : 'none', 'stroke-width': 0.8,
          style: 'cursor:pointer'
        });
        c.addEventListener('click', function () { jumpTo(idx); });
        c.addEventListener('pointerenter', function () {
          $('plot-note').innerHTML = 'sample ' + (idx + 1) + ' &middot; R<sub>g</sub> ' +
            f.rg.toFixed(2) + ' &#8491; &middot; RMSD ' + f.rmsd.toFixed(2) + ' &#8491;' +
            (f.exported ? ' &middot; click to show it' : ' &middot; click for the nearest shown structure');
        });
        svg.appendChild(c);
      });
      var cur = D.frames[models[current]];
      svg.appendChild(s('circle', { cx: X(cur.pc1), cy: Y(cur.pc2), r: 7,
        fill: 'none', stroke: '#c3561f', 'stroke-width': 2.2 }));
    }

    axes(svg, w, h, pad,
      'PC1 of C\u03B1 distances (' + Math.round(D.pc_variance[0] * 100) + '% of variance)',
      'PC2 (' + Math.round(D.pc_variance[1] * 100) + '%)');
    host.appendChild(svg);
  }

  function note(html) { var n = $('plot-note'); if (n) n.innerHTML = html; }

  function drawRg(host, svg, w, h, pad) {
    var rgs = D.frames.map(function (f) { return f.rg; });
    var lo = Math.min.apply(null, rgs), hi = Math.max.apply(null, rgs);
    var nb = 30, counts = new Array(nb).fill(0);
    rgs.forEach(function (v) {
      counts[Math.min(nb - 1, Math.floor((v - lo) / (hi - lo || 1) * nb))]++;
    });
    var cmax = Math.max.apply(null, counts);
    var bw = (w - pad.l - pad.r) / nb;
    counts.forEach(function (c, i) {
      var bh = c / cmax * (h - pad.t - pad.b);
      svg.appendChild(s('rect', {
        x: pad.l + i * bw + 0.5, y: h - pad.b - bh,
        width: Math.max(1, bw - 1), height: bh,
        fill: ramp(i / (nb - 1)), 'fill-opacity': 0.9
      }));
    });
    var curRg = D.frames[models[current]].rg;
    var cx = pad.l + (curRg - lo) / (hi - lo || 1) * (w - pad.l - pad.r);
    svg.appendChild(s('line', { x1: cx, x2: cx, y1: pad.t, y2: h - pad.b,
      stroke: '#c3561f', 'stroke-width': 2 }));
    axes(svg, w, h, pad, 'radius of gyration (\u00C5)', 'samples');
    // tick labels for the x range
    svg.appendChild(s('text', { x: pad.l, y: h - pad.b + 16, 'font-size': 11, fill: '#5a6672' }, lo.toFixed(1)));
    svg.appendChild(s('text', { x: w - pad.r, y: h - pad.b + 16, 'text-anchor': 'end', 'font-size': 11, fill: '#5a6672' }, hi.toFixed(1)));
    host.appendChild(svg);
  }

  function axes(svg, w, h, pad, xlab, ylab) {
    svg.appendChild(s('line', { x1: pad.l, y1: h - pad.b, x2: w - pad.r, y2: h - pad.b, stroke: '#c9d2da' }));
    svg.appendChild(s('line', { x1: pad.l, y1: pad.t, x2: pad.l, y2: h - pad.b, stroke: '#c9d2da' }));
    svg.appendChild(s('text', { x: (pad.l + w - pad.r) / 2, y: h - 8, 'text-anchor': 'middle',
      'font-size': 12, fill: '#33414f' }, xlab));
    var yt = s('text', { x: 14, y: (pad.t + h - pad.b) / 2, 'text-anchor': 'middle',
      'font-size': 12, fill: '#33414f', transform: 'rotate(-90 14 ' + (pad.t + h - pad.b) / 2 + ')' }, ylab);
    svg.appendChild(yt);
  }

  function jumpTo(frameIdx) {
    // Nearest exported frame in PC space, so every click lands on a structure
    // we actually shipped.
    var f = D.frames[frameIdx], best = 0, bd = Infinity;
    models.forEach(function (m, k) {
      var g = D.frames[m];
      var d = (g.pc1 - f.pc1) * (g.pc1 - f.pc1) + (g.pc2 - f.pc2) * (g.pc2 - f.pc2);
      if (d < bd) { bd = d; best = k; }
    });
    stop();
    if (mode === 'overlay') { $('btn-overlay').classList.remove('on'); setOverlay(false); }
    show(best);
  }

  window.addEventListener('resize', function () { clearTimeout(window.__rt); window.__rt = setTimeout(draw, 150); });
  document.addEventListener('DOMContentLoaded', function () {
    var host = $('ens');
    init((host && host.dataset.case) || 'chignolin');
  });
})();
