
(function(){
  var data = window.__VIS_DATA__;
  if(!data) return;
  var svg = document.getElementById('baguaCompass');
  var panel = document.getElementById('baguaPanel');
  var cards = [].slice.call(document.querySelectorAll('[data-gua-card]'));
  if(!svg || !panel) return;
  var NS = 'http://www.w3.org/2000/svg';
  var cx = 540, cy = 540;
  var current = '坎', currentShan = '';
  var guaByName = {}, shanByName = {};
  data.guas.forEach(function(g){ guaByName[g.g] = g; });
  data.shans.forEach(function(s){ shanByName[s.name] = s; });

  function el(tag, attrs, text){
    var n = document.createElementNS(NS, tag);
    for(var k in attrs){
      if(attrs[k] !== null && attrs[k] !== undefined) n.setAttribute(k, attrs[k]);
    }
    if(text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function polar(r, deg){
    var a = deg * Math.PI / 180;
    return {x: cx + r * Math.sin(a), y: cy - r * Math.cos(a)};
  }
  function sectorPath(r1, r2, a1, a2){
    var o1 = polar(r2, a1), o2 = polar(r2, a2);
    var i2 = polar(r1, a2), i1 = polar(r1, a1);
    return 'M' + o1.x.toFixed(2) + ' ' + o1.y.toFixed(2)
      + 'A' + r2 + ' ' + r2 + ' 0 0 1 ' + o2.x.toFixed(2) + ' ' + o2.y.toFixed(2)
      + 'L' + i2.x.toFixed(2) + ' ' + i2.y.toFixed(2)
      + 'A' + r1 + ' ' + r1 + ' 0 0 0 ' + i1.x.toFixed(2) + ' ' + i1.y.toFixed(2) + 'Z';
  }
  function triNode(g, x, y, scale, color){
    var wrap = el('g', {
      'class': 'bc-tri',
      transform: 'translate(' + (x - 15 * scale).toFixed(2) + ' ' + (y - 18 * scale).toFixed(2) + ') scale(' + scale + ')',
      fill: color
    });
    g.yaoRows.forEach(function(yang, i){
      var yy = 4 + i * 10;
      wrap.appendChild(el('rect', {x:2, y:yy, width: yang ? 26 : 11, height:3.4, rx:1.4}));
      if(!yang) wrap.appendChild(el('rect', {x:17, y:yy, width:11, height:3.4, rx:1.4}));
    });
    return wrap;
  }
  function triHTML(g, color){
    var parts = g.yaoRows.map(function(yang, i){
      var y = 4 + i * 10;
      return '<rect x="2" y="' + y + '" width="' + (yang ? 26 : 11) + '" height="3.4" rx="1.4"/>'
        + (yang ? '' : '<rect x="17" y="' + y + '" width="11" height="3.4" rx="1.4"/>');
    }).join('');
    return '<svg class="bp-tri" viewBox="0 0 30 36" fill="' + color + '" aria-hidden="true">' + parts + '</svg>';
  }
  function mix(a, b, ratio){
    var x = a.replace('#',''), y = b.replace('#','');
    var out = '#';
    for(var i = 0; i < 3; i++){
      var av = parseInt(x.substr(i*2, 2), 16), bv = parseInt(y.substr(i*2, 2), 16);
      out += ('0' + Math.round(av * (1 - ratio) + bv * ratio).toString(16)).slice(-2);
    }
    return out;
  }
  function clickable(node, fn){
    node.setAttribute('tabindex', '0');
    node.setAttribute('role', 'button');
    node.addEventListener('click', fn);
    node.addEventListener('keydown', function(ev){
      if(ev.key === 'Enter' || ev.key === ' '){ ev.preventDefault(); fn(); }
    });
  }

  // 一圈一类：每格一个扇区，文字落在扇区中心角度 + 半径中点，绝不压边线。
  function ring(root, cfg, handlers, focusGua, focusShan){
    cfg.items.forEach(function(it){
      var gua = guaByName[it.gua];
      var on = it.gua === focusGua;
      var shanOn = !!it.shan && it.shan === focusShan;
      var half = cfg.seg / 2;
      var grp = el('g', {
        'class': 'bc-cell' + (on ? ' is-on' : '') + (shanOn ? ' is-shan-on' : ''),
        'data-gua': it.gua,
        'data-shan': it.shan || ''
      });
      grp.appendChild(el('path', {
        d: sectorPath(cfg.r1, cfg.r2, it.a - half, it.a + half),
        fill: shanOn ? gua.color : mix(cfg.paper, gua.color, on ? .44 : cfg.tint),
        stroke: on ? gua.color : cfg.stroke,
        'stroke-opacity': on ? 1 : .45,
        'stroke-width': on ? 1.5 : .6
      }));
      var p = polar((cfg.r1 + cfg.r2) / 2, it.a);
      if(cfg.key === 'yao'){
        grp.appendChild(triNode(gua, p.x, p.y, .62, (on || shanOn) ? '#ffffff' : gua.color));
      }else{
        grp.appendChild(el('text', {
          x: p.x.toFixed(2), y: p.y.toFixed(2),
          'text-anchor': 'middle', 'dominant-baseline': 'central',
          'font-family': cfg.song ? '"Songti SC",serif' : 'system-ui,sans-serif',
          'font-size': cfg.size,
          'fill': shanOn ? '#ffffff' : (on ? gua.color : cfg.color),
          'font-weight': (on || shanOn) ? 700 : (cfg.weight || 500)
        }, it.label));
      }
      clickable(grp, function(){
        if(handlers && handlers.pick) handlers.pick(it);
        else if(it.shan) pickShan(it.shan); else pickGua(it.gua);
      });
      root.appendChild(grp);
    });
  }

  function centerText(root, g, hint){
    var box = el('g', {'class':'bc-core'});
    box.appendChild(el('circle', {cx:cx, cy:cy, r:96, fill:'#f8f7f1', stroke:'#e6e3d8', 'stroke-width':1}));
    box.appendChild(el('circle', {cx:cx, cy:cy, r:83, fill:'none', stroke:'#efece3', 'stroke-width':1}));
    box.appendChild(el('text', {x:cx, y:cy - 32, 'text-anchor':'middle', 'dominant-baseline':'central', 'font-family':'"Songti SC",serif', 'font-size':20, fill:'#12181b', 'letter-spacing':3}, '八卦罗盘'));
    box.appendChild(el('text', {x:cx, y:cy - 5, 'text-anchor':'middle', 'dominant-baseline':'central', 'font-family':'system-ui,sans-serif', 'font-size':13, fill:g.color, 'font-weight':600}, g.g + '卦 · ' + g.xiang + g.de));
    box.appendChild(el('text', {x:cx, y:cy + 20, 'text-anchor':'middle', 'dominant-baseline':'central', 'font-family':'system-ui,sans-serif', 'font-size':10.5, fill:'#8a6a3a'}, '先天' + g.xianFang + '　后天' + g.houFang));
    box.appendChild(el('text', {x:cx, y:cy + 45, 'text-anchor':'middle', 'dominant-baseline':'central', 'font-family':'system-ui,sans-serif', 'font-size':9.5, fill:'#8a9499'}, hint || '点任一圈，看一卦全象'));
    root.appendChild(box);
  }

  function drawInto(target, handlers, focusGua, focusShan, hint){
    while(target.firstChild) target.removeChild(target.firstChild);
    var root = el('g', {'class':'bc-root'});
    target.appendChild(root);
    root.appendChild(el('circle', {cx:cx, cy:cy, r:500, fill:'#fbfaf5'}));
    for(var d = 0; d < 360; d += 3){
      var major = d % 15 === 0;
      var p1 = polar(major ? 490 : 494, d), p2 = polar(500, d);
      root.appendChild(el('line', {x1:p1.x.toFixed(1), y1:p1.y.toFixed(1), x2:p2.x.toFixed(1), y2:p2.y.toFixed(1), stroke:'#d8d4c6', 'stroke-width':major ? 1 : .6}));
    }
    [['南',0], ['西',90], ['北',180], ['东',270]].forEach(function(item){
      var p = polar(519, item[1]);
      root.appendChild(el('text', {x:p.x.toFixed(1), y:p.y.toFixed(1), 'text-anchor':'middle', 'dominant-baseline':'central', 'font-family':'"Songti SC",serif', 'font-size':14, fill:'#a67c3d'}, item[0]));
    });

    var shanItems = data.shans.map(function(s){ return {a:s.angle, label:s.name, shan:s.name, gua:s.gua}; });
    var jieItems  = data.shans.map(function(s){ return {a:s.angle, label:s.jieqi, shan:s.name, gua:s.gua}; });
    var mapGua = function(fn){ return data.guas.map(fn); };
    var houItems  = mapGua(function(g){ return {a:g.pos.hou, label:g.g, gua:g.g}; });
    var houNumI   = mapGua(function(g){ return {a:g.pos.hou, label:g.hxLabel, gua:g.g}; });
    var xianItems = mapGua(function(g){ return {a:g.pos.xian, label:g.g, gua:g.g}; });
    var xianNumI  = mapGua(function(g){ return {a:g.pos.xian, label:g.xxCn, gua:g.g}; });
    var houFangI  = mapGua(function(g){ return {a:g.pos.hou, label:g.houFang, gua:g.g}; });
    var xianFangI = mapGua(function(g){ return {a:g.pos.xian, label:g.xianFang, gua:g.g}; });
    var leiItems  = mapGua(function(g){ return {a:g.pos.hou, label:g.xiang + g.de, gua:g.g}; });
    var yaoItems  = mapGua(function(g){ return {a:g.pos.hou, label:'', gua:g.g}; });

    var ringCfg = [
      {key:'shan',    r1:440, r2:490, seg:15, items:shanItems,  size:18, song:true,  paper:'#faf6ec', tint:.10, stroke:'#ded2b6', color:'#4a4030', weight:600},
      {key:'jieqi',   r1:408, r2:440, seg:15, items:jieItems,   size:9,             paper:'#f1f1e8', tint:.05, stroke:'#e2e3d5', color:'#5d7169'},
      {key:'hou',     r1:358, r2:408, seg:45, items:houItems,   size:25, song:true,  paper:'#faf5e9', tint:.14, stroke:'#ddd0b4', color:'#4a4030', weight:600},
      {key:'houNum',  r1:328, r2:358, seg:45, items:houNumI,    size:15, song:true,  paper:'#f0eee2', tint:.07, stroke:'#e0dfd0', color:'#8a6a3a'},
      {key:'xian',    r1:278, r2:328, seg:45, items:xianItems,  size:25, song:true,  paper:'#faf5e9', tint:.14, stroke:'#ddd0b4', color:'#4a4030', weight:600},
      {key:'xianNum', r1:248, r2:278, seg:45, items:xianNumI,   size:15, song:true,  paper:'#f0eee2', tint:.07, stroke:'#e0dfd0', color:'#8a6a3a'},
      {key:'houFang', r1:218, r2:248, seg:45, items:houFangI,   size:11,            paper:'#f8f4e8', tint:.09, stroke:'#e0d9c6', color:'#6f5a3f'},
      {key:'xianFang',r1:188, r2:218, seg:45, items:xianFangI,  size:11,            paper:'#eef0ea', tint:.06, stroke:'#dce1d6', color:'#5c6b5c'},
      {key:'lei',     r1:158, r2:188, seg:45, items:leiItems,   size:12, song:true,  paper:'#faf5e9', tint:.11, stroke:'#ddd4c0', color:'#5d5346'},
      {key:'yao',     r1:108, r2:158, seg:45, items:yaoItems,                paper:'#eef0ea', tint:.06, stroke:'#dce1d6'}
    ];
    ringCfg.forEach(function(cfg){ ring(root, cfg, handlers, focusGua, focusShan); });
    centerText(root, guaByName[focusGua] || guaByName[current], hint);
  }

  function draw(){
    drawInto(svg, null, current, currentShan);
  }

  function renderPanel(shanName){
    var g = guaByName[current], s = shanName ? shanByName[shanName] : null;
    var facts = [
      ['先天数', g.xxCn], ['洛书数', g.hxLabel],
      ['先天位', g.xianFang], ['后天位', g.houFang],
      ['阴阳', g.yinYang], ['五行', g.wuXing],
      ['节气', s ? s.jieqi : g.jieqi], ['所统三山', g.shanList.join('')]
    ];
    var factHTML = facts.map(function(f){
      return '<div class="bp-fact"><span>' + f[0] + '</span><b>' + f[1] + '</b></div>';
    }).join('');
    var shanHTML = g.shanList.map(function(name){
      var sh = shanByName[name];
      var links = '';
      if(sh.href) links += '<a href="' + sh.href + '">本山</a>';
      if(sh.jwHref) links += '<a href="' + sh.jwHref + '">经文</a>';
      if(sh.liuHref) links += '<a href="' + sh.liuHref + '">技法</a>';
      return '<div class="bp-shan' + (s && s.name === name ? ' is-on' : '') + '" data-shan="' + name + '">'
        + '<span class="bp-shan-jq">' + sh.jieqi + '</span>'
        + '<b>' + name + '山</b>'
        + '<em>' + sh.image + '</em>'
        + '<span class="bp-shan-links">' + (links || '<i>暂未开讲</i>') + '</span></div>';
    }).join('');
    panel.innerHTML =
      (g.studied ? '' : '<p class="bp-pending">本卦暂未开讲，下面只列盘面定位与通行类象，不作本课断语。</p>')
      + '<div class="bp-head">' + triHTML(g, g.color)
      + '<div class="bp-title"><span class="bp-kicker">' + (s ? s.name + '山' : '先后天同盘') + '</span>'
      + '<h2>' + g.g + '卦 · ' + g.xiang + g.de + '</h2>'
      + '<p>' + (s ? s.name + '山 · ' + s.jieqi + ' · ' + s.image
        : g.xiang + '为象，' + g.de + '为德；先天在' + g.xianFang + '，后天在' + g.houFang)
      + '</p></div></div>'
      + '<div class="bp-facts">' + factHTML + '</div>'
      + '<div class="bp-block"><h3>卦辞与爻辞</h3>'
      + '<p class="bp-quote">' + g.ci + '</p>'
      + '<p class="bp-yao">爻辞举要：' + g.yaoCi + '</p>'
      + '<p class="bp-yao">爻象：' + g.yaoPattern + '（自下而上）</p></div>'
      + '<div class="bp-block"><h3>类象</h3><p>' + g.lei + '</p></div>'
      + '<div class="bp-block"><h3>性情</h3><p>' + g.xing + '</p></div>'
      + '<div class="bp-block"><h3>所统三山</h3><div class="bp-shans">' + shanHTML + '</div></div>';
  }

  function syncCards(){
    cards.forEach(function(c){ c.classList.toggle('on', c.getAttribute('data-gua-card') === current); });
  }
  function pickGua(name){
    if(!guaByName[name]) return;
    current = name; currentShan = '';
    draw(); renderPanel(); syncCards();
  }
  function pickShan(name){
    var s = shanByName[name];
    if(!s) return;
    current = s.gua; currentShan = name;
    draw(); renderPanel(name); syncCards();
  }

  cards.forEach(function(c){
    c.addEventListener('click', function(){ pickGua(c.getAttribute('data-gua-card')); });
  });
  draw(); renderPanel(); syncCards();

  // ---------- 递进视图：九层同颗粒度卡片墙 ----------
  var allLayers = data.layers || [];
  var layers = allLayers;
  var route = 'all', routeKey = '';
  var viewBtns = [].slice.call(document.querySelectorAll('[data-view-btn]'));
  var views = [].slice.call(document.querySelectorAll('.vis-view'));
  var rail = document.getElementById('stepRail');
  var board = document.getElementById('stepBoard');
  var printHead = document.getElementById('printHead');
  var printLayerBtn = document.getElementById('printLayer');
  var printAllBtn = document.getElementById('printAll');
  var overviewSvg = document.getElementById('overviewCompass');
  var ovTitle = document.getElementById('ovTitle');
  var ovDesc = document.getElementById('ovDesc');
  var ovPicker = document.getElementById('ovPicker');
  var curLayer = 0;
  try { curLayer = parseInt(localStorage.getItem('vis-step-layer') || '0', 10) || 0; } catch(e){}
  if(curLayer < 0 || curLayer >= layers.length) curLayer = 0;

  function esc(s){
    return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){
      return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
    });
  }
  function cardHTML(c, i){
    var fs = c.fields.map(function(f){
      return '<div class="sc-f"><span>' + esc(f[0]) + '</span><b>' + esc(f[1]) + '</b></div>';
    }).join('');
    var links = (c.links || []).map(function(l){
      return '<a href="' + esc(l[1]) + '">' + esc(l[0]) + '</a>';
    }).join('');
    return '<article class="step-card" style="--gc:' + esc(c.tone) + ';--i:' + i + '">'
      + '<header><span class="sc-meta">' + esc(c.meta) + '</span>'
      + '<h3>' + esc(c.title) + '</h3>'
      + (c.note ? '<span class="sc-note">' + esc(c.note) + '</span>' : '')
      + '</header><div class="sc-fields">' + fs + '</div>'
      + '<footer class="sc-links">' + links + '</footer></article>';
  }
  function studied(g){ return !!(g && g.studied); }
  function pendingNote(name, kind){
    return (ovDesc ? (ovDesc.textContent = name + (kind === 'gua' ? '卦' : '山') + '暂未开讲，先看整体盘；已讲六卦可以逐卦、逐山剥开。') : null);
  }
  function filterLayers(pred, key){
    return allLayers.map(function(L, i){
      return {
        id: L.id + '-' + key, no: L.no, name: L.name, unit: L.unit, desc: L.desc,
        cards: L.cards.filter(pred)
      };
    }).filter(function(L){ return L.cards.length > 0; });
  }
  function guaLayers(gname){
    var g = guaByName[gname];
    if(!g) return [];
    var trio = g.shanList;
    return filterLayers(function(c){
      if(c.owner === gname) return true;
      if(c.owners && c.owners.indexOf(gname) >= 0) return true;
      return (c.owners || [c.owner]).some(function(n){ return trio.indexOf(n) >= 0; });
    }, 'gua-' + gname);
  }
  function shanLayers(sname){
    var s = shanByName[sname];
    if(!s) return [];
    return filterLayers(function(c){
      return c.owner === sname || (c.owners && c.owners.indexOf(sname) >= 0);
    }, 'shan-' + sname);
  }
  function renderOverview(){
    if(!overviewSvg) return;
    var fg = route === 'gua' ? routeKey : (route === 'shan' ? shanByName[routeKey].gua : current);
    var fs = route === 'shan' ? routeKey : '';
    drawInto(overviewSvg, {
      pick: function(it){
        if(it.shan) setRoute('shan', it.shan);
        else setRoute('gua', it.gua);
      }
    }, fg, fs, '点卦走卦 · 点山走山');
  }
  function renderPicker(){
    if(!ovPicker) return;
    if(route === 'all'){
      ovPicker.innerHTML = '<div class="ov-pick-t">三条路</div>'
        + '<p class="ov-pick-note">点上方盘里的卦或山，或点下面的清单，进入单独的剥茧。</p>'
        + '<div class="ov-gua-list">' + data.guas.map(function(g){
            return '<button type="button" class="ov-gua' + (studied(g) ? ' has' : ' no') + '" data-o-gua="' + g.g + '"'
              + (studied(g) ? '' : ' disabled title="暂未开讲"') + ' style="--gc:' + g.color + '">'
              + g.g + '<em>' + (studied(g) ? '已讲' : '暂未开讲') + '</em></button>';
          }).join('') + '</div>';
      return;
    }
    if(route === 'gua'){
      var g = guaByName[routeKey];
      ovPicker.innerHTML = '<div class="ov-pick-t">' + g.g + '卦 · 所统三山</div>'
        + '<div class="ov-shan-list">' + g.shanList.map(function(n){
            var s = shanByName[n];
            return '<button type="button" class="ov-shan' + (s.href ? '' : ' dim') + '" data-o-shan="' + n + '"'
              + (s.href ? '' : ' disabled title="暂未开讲"') + '>'
              + '<b>' + n + '山</b><em>' + (s.href ? (s.image || '') : '暂未开讲') + '</em></button>';
          }).join('') + '</div>'
        + '<button type="button" class="ov-back" data-o-back>← 回整体盘</button>';
      return;
    }
    var s0 = shanByName[routeKey];
    ovPicker.innerHTML = '<div class="ov-pick-t">' + s0.name + '山</div>'
      + '<p class="ov-pick-note">' + s0.gua + '卦所统 · ' + s0.jieqi + ' · ' + (s0.image || '') + '</p>'
      + (s0.href ? '<div class="ov-links"><a href="' + s0.href + '">卦山正文</a>'
          + (s0.jwHref ? '<a href="' + s0.jwHref + '">经文</a>' : '')
          + (s0.liuHref ? '<a href="' + s0.liuHref + '">技法</a>' : '') + '</div>' : '')
      + '<button type="button" class="ov-back" data-o-back>← 回整体盘</button>';
  }
  function setRoute(r, key){
    if(r !== 'all' && !key) return;
    if(r === 'gua' && !studied(guaByName[key])){ pendingNote(key, 'gua'); return; }
    if(r === 'shan' && !(shanByName[key] && shanByName[key].studied)){ pendingNote(key, 'shan'); return; }
    route = r; routeKey = key || '';
    if(r === 'gua') layers = guaLayers(key);
    else if(r === 'shan') layers = shanLayers(key);
    else layers = allLayers;
    curLayer = 0;
    try { localStorage.setItem('vis-step-layer', '0'); } catch(e){}
    [].slice.call(document.querySelectorAll('[data-route]')).forEach(function(b){
      var on = b.getAttribute('data-route') === r;
      b.classList.toggle('on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    if(ovTitle) ovTitle.textContent = r === 'gua' ? key + '卦 · 一卦剥到底'
      : r === 'shan' ? key + '山 · 一山剥到底' : '八卦与二十四山，同盘并见';
    if(ovDesc) ovDesc.textContent = r === 'gua'
      ? '从这一卦的体，剥到所统三山的象、砂水与技法。'
      : r === 'shan' ? '从这一山的定位，剥到类象、砂水、兼山、对宫、飘转与深挖。'
      : '点盘上的卦，走卦的剥茧；点盘上的山，走山的剥茧。六卦已讲山可直接进入。';
    renderOverview(); renderPicker(); buildStage(); syncTurn(); renderRail(); applyState();
    var ov = document.getElementById('peelOverview');
    if(ov) ov.scrollIntoView({block:'start', behavior:'smooth'});
  }
  function layerHTML(L, i){
    var cards = L.cards.map(function(c, ci){ return cardHTML(c, ci); }).join('');
    var turn = '<div class="step-turn">'
      + '<button type="button" class="turn-page" data-turn="prev"' + (i === 0 ? ' disabled' : '') + '>← 合上这层</button>'
      + '<span class="step-count"><b>' + L.no + '</b> / ' + String(layers.length).padStart(2, '0')
      + ' · 已剥 ' + i + '</span>'
      + '<button type="button" class="turn-page" data-turn="next"' + (i === layers.length - 1 ? ' disabled' : '') + '>剥开下一层 →</button>'
      + '</div>';
    return '<section class="step-layer" data-idx="' + i + '" data-layer="' + esc(L.id) + '">'
      + '<button type="button" class="peel-summary" data-peel-to="' + i + '" style="--depth:' + i + '">'
      + '<i>' + L.no + '</i><b>' + esc(L.name) + '</b><em>' + L.cards.length + '卡</em>'
      + '<span class="peel-hint"></span></button>'
      + '<header class="step-layer-h"><span class="eyebrow">第 ' + L.no + ' 层 · ' + esc(L.unit) + '</span>'
      + '<h3>' + esc(L.name) + '</h3><p>' + esc(L.desc) + '</p></header>'
      + '<div class="step-cards">' + cards + '</div>' + turn + '</section>';
  }
  function buildStage(){
    if(!board) return;
    board.innerHTML = layers.map(layerHTML).join('');
  }
  function nodeAt(i){ return board ? board.querySelector('.step-layer[data-idx="' + i + '"]') : null; }
  function applyState(){
    if(!board) return;
    [].slice.call(board.querySelectorAll('.step-layer')).forEach(function(n){
      var i = parseInt(n.getAttribute('data-idx'), 10);
      n.classList.toggle('is-peeled', i < curLayer);
      n.classList.toggle('is-current', i === curLayer);
      n.classList.toggle('is-buried', i > curLayer);
      n.setAttribute('aria-hidden', i === curLayer ? 'false' : 'true');
      var hint = n.querySelector('.peel-hint');
      if(hint) hint.textContent = i < curLayer ? '已剥 · 点此回看' : '';
    });
    if(printHead && layers[curLayer]) printHead.textContent = '金锁玉关 · 递进卡片 · ' + layers[curLayer].name;
  }
  function renderRail(){
    if(!rail) return;
    rail.innerHTML = layers.map(function(L, i){
      return '<button type="button" class="step-tab' + (i === curLayer ? ' on' : '') + '" data-step="' + i + '">'
        + '<i>' + L.no + '</i><span>' + esc(L.name) + '</span><em>' + L.cards.length + '卡</em></button>';
    }).join('');
    var track = document.getElementById('peelTrack');
    if(track){
      track.innerHTML = layers.map(function(L, i){
        var cls = i < curLayer ? 'done' : i === curLayer ? 'now' : 'todo';
        return '<span class="peel-unit ' + cls + '" title="第 ' + L.no + ' 层 · ' + esc(L.name) + '">' + L.no + '</span>';
      }).join('');
    }
    var done = document.getElementById('peelDone'), now = document.getElementById('peelNow'), left = document.getElementById('peelLeft');
    if(done) done.textContent = curLayer;
    if(now) now.textContent = curLayer + 1;
    if(left) left.textContent = layers.length - curLayer - 1;
  }
  function syncTurn(){
    var p = document.getElementById('prevLayer'), n = document.getElementById('nextLayer');
    if(p) p.disabled = curLayer <= 0;
    if(n) n.disabled = curLayer >= layers.length - 1;
  }
  function gotoLayer(i, animate){
    if(!layers[i] || i === curLayer) return;
    var dir = i > curLayer ? 1 : -1;
    var oldN = nodeAt(curLayer), newN = nodeAt(i);
    if(animate && oldN && newN){
      oldN.classList.add(dir > 0 ? 'peeling-up' : 'burying-down');
      newN.classList.add('unveiling');
      setTimeout(function(){
        oldN.classList.remove('peeling-up', 'burying-down');
        newN.classList.remove('unveiling');
      }, 640);
    }
    curLayer = i;
    try { localStorage.setItem('vis-step-layer', String(i)); } catch(e){}
    syncTurn(); renderRail(); applyState();
    if(animate && board) board.scrollIntoView({block:'start', behavior:'smooth'});
  }
  function renderBoard(all){
    if(!board) return;
    board.classList.toggle('print-all', !!all);
    applyState();
  }
  function setView(name){
    var stepPane = document.getElementById('stepsView');
    var wasOff = !stepPane || !stepPane.classList.contains('is-on');
    views.forEach(function(v){ v.classList.toggle('is-on', v.getAttribute('data-view') === name); });
    viewBtns.forEach(function(b){
      var on = b.getAttribute('data-view-btn') === name;
      b.classList.toggle('on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    if(name === 'steps' && wasOff){
      applyState();
      if(board) board.scrollIntoView({block:'start', behavior:'smooth'});
    }
  }
  viewBtns.forEach(function(b){
    b.addEventListener('click', function(){ setView(b.getAttribute('data-view-btn')); });
  });
  var routesEl = document.getElementById('peelRoutes');
  if(routesEl) routesEl.addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('[data-route]') : null;
    if(!b) return;
    var r = b.getAttribute('data-route');
    if(r === 'all') setRoute('all', '');
    else if(r === 'gua') setRoute('gua', current);
    else setRoute('shan', currentShan || guaByName[current].shanList[0]);
  });
  if(ovPicker) ovPicker.addEventListener('click', function(e){
    var t = e.target;
    if(t.closest && t.closest('[data-o-back]')){ setRoute('all', ''); return; }
    var g = t.closest ? t.closest('[data-o-gua]') : null;
    if(g){ setRoute('gua', g.getAttribute('data-o-gua')); return; }
    var s = t.closest ? t.closest('[data-o-shan]') : null;
    if(s) setRoute('shan', s.getAttribute('data-o-shan'));
  });
  function turn(delta){ gotoLayer(curLayer + delta, true); }
  if(rail) rail.addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('[data-step]') : null;
    if(b) gotoLayer(parseInt(b.getAttribute('data-step'), 10), true);
  });
  if(document.getElementById('prevLayer')) document.getElementById('prevLayer').addEventListener('click', function(){ turn(-1); });
  if(document.getElementById('nextLayer')) document.getElementById('nextLayer').addEventListener('click', function(){ turn(1); });
  if(board) board.addEventListener('click', function(e){
    var t = e.target.closest ? e.target.closest('[data-turn]') : null;
    if(t){ turn(t.getAttribute('data-turn') === 'next' ? 1 : -1); return; }
    var s = e.target.closest ? e.target.closest('[data-peel-to]') : null;
    if(s) gotoLayer(parseInt(s.getAttribute('data-peel-to'), 10), true);
  });
  document.addEventListener('keydown', function(e){
    if(!document.getElementById('stepsView') || !document.getElementById('stepsView').classList.contains('is-on')) return;
    if(e.key === 'ArrowDown' || e.key === 'PageDown'){ e.preventDefault(); turn(1); }
    if(e.key === 'ArrowUp' || e.key === 'PageUp'){ e.preventDefault(); turn(-1); }
  });
  if(printLayerBtn) printLayerBtn.addEventListener('click', function(){
    if(board) board.classList.add('print-single');
    renderBoard(false); window.print();
  });
  if(printAllBtn) printAllBtn.addEventListener('click', function(){
    renderBoard(true);
    if(printHead) printHead.textContent = '金锁玉关 · 递进卡片 · 九层全册';
    window.print();
  });
  var visPageStyle = null;
  window.addEventListener('beforeprint', function(){
    document.body.classList.add('vis-printing');
    if(visPageStyle) return;
    visPageStyle = document.createElement('style');
    visPageStyle.id = 'visPrintPage';
    visPageStyle.textContent = '@page{size:A4;margin:12mm}';
    document.head.appendChild(visPageStyle);
  });
  window.addEventListener('afterprint', function(){
    if(board) board.classList.remove('print-single');
    document.body.classList.remove('vis-printing', 'vis-print-all');
    if(visPageStyle && visPageStyle.parentNode) visPageStyle.parentNode.removeChild(visPageStyle);
    visPageStyle = null;
    renderBoard(false);
  });
  if(layers.length){
    buildStage(); syncTurn(); renderRail(); applyState();
    renderOverview(); renderPicker();
  }
})();

