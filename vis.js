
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
  var curView = 'desk', activeTask = 'desk';
  var deskAvail = {};
  var focusDesk = function(){};
  var openFind = function(){}, closeFind = function(){};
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

  function updateNow(){
    var n = document.getElementById('ncNow');
    if(!n) return;
    var g = guaByName[current];
    n.textContent = current + '卦 · ' + g.shanList.join('')
      + (currentShan ? ' · 当前 ' + currentShan + '山' : '')
      + '\u3000点开全盘认方位';
  }
  function compassHint(){
    return curView === 'steps' ? '点卦走卦 · 点山走山' : '点卦或点山，送进断事台';
  }
  function compassPick(it){
    if(curView === 'steps'){
      if(it.shan) setRoute('shan', it.shan);
      else setRoute('gua', it.gua);
      return;
    }
    var n = it.shan || '';
    if(!n){
      var g = guaByName[it.gua];
      for(var i = 0; i < g.shanList.length; i++){
        if(deskAvail[g.shanList[i]]){ n = g.shanList[i]; break; }
      }
    }
    if(it.shan) pickShan(it.shan); else pickGua(it.gua);
    if(n) focusDesk(n);
  }
  function draw(){
    drawInto(svg, {pick: compassPick}, current, currentShan, compassHint());
    updateNow();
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
    c.addEventListener('click', function(){ compassPick({gua: c.getAttribute('data-gua-card')}); });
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
    // 全站只画一个盘：路线变化时把 current / currentShan 同步过去，重画唯一罗盘。
    if(route === 'gua'){ current = routeKey; currentShan = ''; }
    else if(route === 'shan'){ current = shanByName[routeKey].gua; currentShan = routeKey; }
    draw(); renderPanel(currentShan || ''); syncCards();
  }
  function renderPicker(){
    if(!ovPicker) return;
    if(route === 'all'){
      ovPicker.innerHTML = '<div class="ov-pick-t">三条路</div>'
        + '<p class="ov-pick-note">点下面的卦或山，进入单独的剥茧；想认方位，用「在十圈全盘上定位」。</p>'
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
      : '九层通览按学习顺序走一遍；也可按卦、按山收窄。想回盘上认方位，用「在十圈全盘上定位」。';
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
  function syncTask(){
    [].slice.call(document.querySelectorAll('[data-task]')).forEach(function(b){
      b.classList.toggle('on', b.getAttribute('data-task') === activeTask);
    });
  }
  function setView(name){
    curView = name;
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
    draw();
  }
  viewBtns.forEach(function(b){
    b.addEventListener('click', function(){
      var n = b.getAttribute('data-view-btn');
      activeTask = n; syncTask(); setView(n);
    });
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

  // ---------- 断事台：一山一屏，按断事动线归拢 ----------
  var deskPick = document.getElementById('deskPick');
  var deskMain = document.getElementById('deskMain');
  var deskList = data.desk || [];
  if(deskPick && deskMain && deskList.length){
    var deskBy = {};
    deskList.forEach(function(d){ deskBy[d.n] = d; deskAvail[d.n] = true; });
    var deskCur = '';

    function blocksHTML(bs){
      return (bs || []).map(function(b){
        if(b.k === 'p') return '<p>' + b.h + '</p>';
        if(b.k === 'h') return '<h5>' + b.t + '</h5>';
        if(b.k === 'ul') return '<ul>' + b.i.map(function(x){ return '<li>' + x + '</li>'; }).join('') + '</ul>';
        if(b.k === 'ol') return '<ol>' + b.i.map(function(x){ return '<li>' + x + '</li>'; }).join('') + '</ol>';
        if(b.k === 'q'){
          var bare = b.i.map(function(x){ return x.replace(/<[^>]+>/g, ''); });
          var isVerse = bare.length > 1 && bare.every(function(x){ return x.length <= 30; });
          if(isVerse){
            return '<div class="dk-verse">' + b.i.map(function(x){ return '<span>' + x + '</span>'; }).join('') + '</div>';
          }
          return '<div class="dk-quote">' + b.i.join('<br>') + '</div>';
        }
        if(b.k === 't'){
          return '<div class="dk-tbl"><table><thead><tr>'
            + b.h.map(function(c){ return '<th>' + c + '</th>'; }).join('')
            + '</tr></thead><tbody>'
            + b.r.map(function(r){
                return '<tr>' + r.map(function(c){ return '<td>' + c + '</td>'; }).join('') + '</tr>';
              }).join('')
            + '</tbody></table></div>';
        }
        return '';
      }).join('');
    }
    function card(no, title, body, cls){
      if(!body) return '';
      return '<section class="dk-card' + (cls ? ' ' + cls : '') + '">'
        + '<header><span class="dk-no">' + no + '</span><h3>' + title + '</h3></header>'
        + '<div class="dk-body">' + body + '</div></section>';
    }
    function flowCard(d, kind){
      var o = kind === 'w' ? d.w : d.s;
      var name = kind === 'w' ? '见水' : '见砂';
      var body = '';
      if(o.v && o.v.length){
        body += '<div class="dk-verse">' + o.v.map(function(x){ return '<span>' + x + '</span>'; }).join('') + '</div>';
      }
      if(o.t && o.t.length){
        body += o.t.map(function(x){ return '<p>' + x + '</p>'; }).join('');
      }
      return {t: name + ' · 出什么人、出什么事', b: body, c: 'dk-flow dk-' + kind};
    }
    // 六维：客户开口给的是维度（身体/性格/六亲/财/婚/形煞），不是章节。
    // 一行一维：本山应什么 → 见砂 → 见水 → 先问这一句。
    function dimCard(d){
      if(!d.dm || !d.dm.length) return {t: '', b: '', c: ''};
      var rows = d.dm.map(function(x){
        return '<tr><th scope="row"><b>' + x.k + '</b>'
          + (x.b ? '<span>' + x.b + '</span>' : '') + '</th>'
          + '<td data-l="见砂" class="dk-ds">' + x.s + '</td>'
          + '<td data-l="见水" class="dk-dw">' + x.w + '</td>'
          + '<td data-l="先问" class="dk-dq">' + x.q + '</td></tr>';
      }).join('');
      var body = '<p class="dk-dimnote">客户开口先给的是「哪一维」，不是「哪一节」——'
        + '先按维度定方向，再往下看见水、见砂的原文核细节。'
        + '写作「—」的格子，是这一课没有按砂水单列。</p>'
        + '<div class="dk-tbl dk-dims"><table><thead><tr>'
        + '<th>维度 · 本山应什么</th><th class="dk-ds">见砂</th>'
        + '<th class="dk-dw">见水</th><th>先问这一句</th>'
        + '</tr></thead><tbody>' + rows + '</tbody></table></div>';
      return {t: '六维 · 客户哪句话，落到哪一维', b: body, c: 'dk-span2 dk-dimcard'};
    }

    function pickHTML(){
      var order = [], byGua = {};
      deskList.forEach(function(d){
        if(!byGua[d.g]){ byGua[d.g] = []; order.push(d.g); }
        byGua[d.g].push(d);
      });
      return '<div class="dk-qbox">'
        + '<input type="search" id="deskQ" class="dk-q" autocomplete="off" '
        + 'placeholder="搜症状 · 六亲 · 身体" aria-label="按关键词找山">'
        + '<span class="dk-qhint" id="deskQhint"></span></div>'
        + order.map(function(g){
        var items = byGua[g].map(function(d){
          return '<button type="button" class="dk-sh" data-desk-shan="' + d.n + '">'
            + '<b>' + d.n + '</b><span>' + d.img + '</span></button>';
        }).join('');
        return '<div class="dk-group">'
          + '<span class="dk-gua">' + g + '卦　' + byGua[g].map(function(d){ return d.n; }).join(' · ') + '</span>'
          + '<div class="dk-shlist">' + items + '</div></div>';
      }).join('');
    }

    function renderDesk(name){
      var d = deskBy[name];
      if(!d) return;
      deskCur = name;
      [].forEach.call(deskPick.querySelectorAll('[data-desk-shan]'), function(b){
        var on = b.getAttribute('data-desk-shan') === name;
        b.classList.toggle('on', on);
        b.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      var links = '';
      if(d.lk.er) links += '<a href="' + d.lk.er + '">正文全篇</a>';
      if(d.lk.jw) links += '<a href="' + d.lk.jw + '">经文对读</a>';
      if(d.lk.liu) links += '<a href="' + d.lk.liu + '">技法页</a>';

      var head = '<div class="dk-head" style="--gc:' + d.c + '">'
        + '<div class="dk-hmain"><span class="dk-hgua">' + d.g + '卦 · ' + d.sy + '</span>'
        + '<h2>' + d.n + '山<span class="dk-himg">' + d.img + '</span></h2>'
        + '<p class="dk-hmeta">节气 ' + d.jq + '</p></div>'
        + '<div class="dk-hlinks">' + links + '</div></div>';

      var facts = d.f.map(function(r){
        return '<div class="dk-f"><span>' + r[0] + '</span><b>' + r[1] + '</b></div>';
      }).join('');
      var body1 = (d.cue ? '<p class="dk-cue">' + d.cue + '</p>' : '')
        + '<div class="dk-facts">' + facts + '</div>'
        + (d.imgD ? '<p class="dk-imgd">' + d.imgD + '</p>' : '');

      var body4 = '';
      if(d.xs.length) body4 += '<div class="dk-sub"><h4>形煞与叠加</h4>' + blocksHTML(d.xs) + '</div>';
      if(d.jian.b.length){
        body4 += '<div class="dk-sub"><h4>兼山 · ' + (d.jian.head || '') + '</h4>' + blocksHTML(d.jian.b) + '</div>';
      }
      if(d.dui.b.length){
        body4 += '<div class="dk-sub"><h4>对宫 · ' + (d.dui.head || '') + '</h4>' + blocksHTML(d.dui.b) + '</div>';
      }

      var body5 = '';
      if(d.fa.length) body5 += '<div class="dk-sub"><h4>技法与布局</h4>' + blocksHTML(d.fa) + '</div>';
      if(d.pz.b.length){
        body5 += '<div class="dk-sub"><h4>飘转 · ' + (d.pz.head || '') + '</h4>' + blocksHTML(d.pz.b) + '</div>';
      }
      if(d.sw.b.length){
        body5 += '<div class="dk-sub"><h4>深挖 · ' + (d.sw.head || '') + '</h4>' + blocksHTML(d.sw.b) + '</div>';
      }

      var warn = d.err.b.length
        ? '<div class="dk-warn"><span>最容易用错</span>' + blocksHTML(d.err.b) + '</div>' : '';

      var ck = '';
      if(d.ck.length){
        ck = '<div class="dk-tbl dk-ck"><table><thead><tr>'
          + '<th class="dk-ckb" aria-label="核对"></th>'
          + '<th>见到</th><th>先断</th><th>再问客户</th></tr></thead><tbody>'
          + d.ck.map(function(r){
              return '<tr><td class="dk-ckb"><input type="checkbox" aria-label="核对过"></td>'
                + r.map(function(c){ return '<td>' + c + '</td>'; }).join('') + '</tr>';
            }).join('')
          + '</tbody></table></div>'
          + '<p class="dk-ckhint">逐条问过去，对上了再往兼山、对宫、飘转上追；对不上就换山，不要硬套。</p>';
      } else {
        ck = '<p class="dk-ckhint">这一山没有单列的自查表，核对时以「叠加与边界」的形煞组合、兼山表、对宫表为准：'
          + '先看家里有没有这个组合，有就顺着后果问下去，没有就换山。</p>';
      }

      var blocks = [
        dimCard(d),
        {t: '这一山的取象', b: body1, c: 'dk-span2'},
        flowCard(d, 'w'),
        flowCard(d, 's'),
        {t: '叠加与边界', b: body4, c: 'dk-span2'},
        {t: '怎么调', b: body5, c: 'dk-span2'},
        {t: '问诊清单 · 拿这些话去问', b: ck, c: 'dk-span2'}
      ].filter(function(x){ return x.b; });

      deskMain.innerHTML = head
        + '<div class="dk-grid">'
        + blocks.map(function(x, i){
            return card(i < 9 ? '0' + (i + 1) : String(i + 1), x.t, x.b, x.c);
          }).join('')
        + warn
        + '</div>';
    }

    focusDesk = function(n){
      if(!deskBy[n]) return;
      renderDesk(n);
      setView('desk');
      var dv = document.getElementById('deskView');
      if(dv) dv.scrollIntoView({block:'start', behavior:'smooth'});
    };

    deskPick.innerHTML = pickHTML();
    deskPick.addEventListener('click', function(e){
      var b = e.target.closest ? e.target.closest('[data-desk-shan]') : null;
      if(b) renderDesk(b.getAttribute('data-desk-shan'));
    });

    // 从人反查山的最小入口：关键词在十八山的类象、砂水、自查清单里全文找。
    // 完整的「症状 → 山」映射还没写，这一步只保证找得到、不靠记篇目。
    var qEl = document.getElementById('deskQ');
    var qHint = document.getElementById('deskQhint');
    function haystack(d){
      if(d.__hay) return d.__hay;
      var t = [d.n + '山', d.g + '卦', d.sy, d.img, d.imgD, d.cue];
      (d.dm || []).forEach(function(x){ t.push(x.k, x.b, x.s, x.w, x.q); });
      (d.f || []).forEach(function(r){ t.push(r[0], r[1]); });
      [d.w, d.s].forEach(function(o){
        (o.v || []).forEach(function(x){ t.push(x); });
        (o.t || []).forEach(function(x){ t.push(x); });
      });
      (d.ck || []).forEach(function(r){ t.push(r.join(' ')); });
      [d.xs, d.fa, d.jian.b, d.dui.b, d.pz.b, d.sw.b, d.err.b].forEach(function(bs){
        (bs || []).forEach(function(b){
          if(b.h) t.push(b.h);
          if(b.t) t.push(b.t);
          if(b.i) t.push(b.i.join(' '));
          if(b.r) b.r.forEach(function(r){ t.push(r.join(' ')); });
        });
      });
      d.__hay = t.join(' ').replace(/<[^>]+>/g, '').replace(/\s+/g, '').toLowerCase();
      return d.__hay;
    }
    function applyQ(){
      var q = ((qEl && qEl.value) || '').trim().replace(/\s+/g, '').toLowerCase();
      var hit = 0, first = '';
      deskList.forEach(function(d){
        var b = deskPick.querySelector('[data-desk-shan="' + d.n + '"]');
        var ok = !q || haystack(d).indexOf(q) >= 0;
        if(b) b.style.display = ok ? '' : 'none';
        if(ok){ hit++; if(!first) first = d.n; }
      });
      [].forEach.call(deskPick.querySelectorAll('.dk-group'), function(g){
        var vis = 0;
        [].forEach.call(g.querySelectorAll('[data-desk-shan]'), function(b){
          if(b.style.display !== 'none') vis++;
        });
        g.style.display = vis ? '' : 'none';
      });
      if(qHint) qHint.textContent = q ? ('命中 ' + hit + ' 座') : '';
      if(q && first && (!deskCur || haystack(deskBy[deskCur]).indexOf(q) < 0)){
        renderDesk(first);
      }
    }
    if(qEl) qEl.addEventListener('input', applyQ);

    // 找山面板：作用域（全盘 / 一卦）× 维度 两级控制，两级就地展开。
    // L2「一山六维全文」与断事台 01 是同一张表，已删；点山直接送进主视图。
    var dimTabs = document.getElementById('dimTabs');
    var dimBody = document.getElementById('dimMatrix');
    var dimCrumb = document.getElementById('dimCrumb');
    var dimQuick = document.getElementById('dimQuick');
    if(dimTabs && dimBody && dimCrumb && dimQuick){
      var DIM_ORDER = ['身体', '性格', '六亲', '事业财运', '婚姻', '形煞'];
      var DS = { g: '', k: '身体' };   // g 卦 / k 维度（'' ＝ 全部六维）
      var guaDimData = data.guadim || {};

      function gInfo(n){ return guaByName[n] || null; }
      function shansOf(g){
        var out = [];
        deskList.forEach(function(d){ if(d.g === g) out.push(d); });
        return out;
      }
      function dimOf(d, k){
        var hit = null;
        (d.dm || []).forEach(function(x){ if(x.k === k) hit = x; });
        return hit || {k: k, b: '—', s: '—', w: '—', q: '—'};
      }
      function crumb(){
        var h = '<button type="button" data-scope="all"' + (DS.g ? '' : ' class="on"') + '>全盘 · 八卦</button>';
        if(DS.g) h += '<i>›</i><button type="button" data-scope="gua" class="on">' + DS.g + '卦 · 三山</button>';
        dimCrumb.innerHTML = h;
      }
      function quick(){
        var h = '<span class="sq-lab">直达</span>';
        data.guas.forEach(function(g){
          var ok = !!g.studied;
          h += '<button type="button" data-qg="' + g.g + '"' + (ok ? '' : ' disabled')
             + (DS.g === g.g ? ' class="on"' : '') + '>' + g.g
             + (ok ? '' : '<small>未讲</small>') + '</button>';
        });
        if(DS.g){
          h += '<span class="sq-sep"></span><span class="sq-lab">' + DS.g + '卦三山 · 点开看全屏</span>';
          shansOf(DS.g).forEach(function(d){
            h += '<button type="button" data-qs="' + d.n + '">' + d.n + '</button>';
          });
        }
        dimQuick.innerHTML = h;
      }
      function tabs(){
        var h = '<button type="button" role="tab" data-dim=""' + (DS.k === '' ? ' class="on" aria-selected="true"' : ' aria-selected="false"') + '>全部六维</button>';
        DIM_ORDER.forEach(function(k){
          h += '<button type="button" role="tab" data-dim="' + k + '"'
             + (DS.k === k ? ' class="on" aria-selected="true"' : ' aria-selected="false"') + '>' + k + '</button>';
        });
        dimTabs.innerHTML = h;
      }
      function chipRow(g, k){
        var out = [];
        shansOf(g).forEach(function(d){
          var x = dimOf(d, k);
          var n = (x.s !== '—' ? 1 : 0) + (x.w !== '—' ? 1 : 0);
          out.push('<button type="button" data-ds="' + d.n + '" title="'
            + esc(x.q) + '">' + d.n + '<i>' + n + '</i></button>');
        });
        return '<div class="dm-chips">' + out.join('') + '</div>';
      }
      function matrix(){
        var h = '<div class="dm-grid-wrap"><table class="dm-grid"><thead><tr><th>卦 · 三山</th>';
        DIM_ORDER.forEach(function(k){
          h += '<th data-dk="' + k + '"' + (DS.k === k ? ' class="is-focus"' : '') + '>' + k + '</th>';
        });
        h += '</tr></thead><tbody>';
        data.guas.forEach(function(g){
          var gd = guaDimData[g.g];
          if(!g.studied || !gd){
            h += '<tr class="is-pending"><th><span>' + g.g + '卦</span><small>'
              + g.shanList.join('') + '</small></th><td colspan="6">暂未开讲</td></tr>';
            return;
          }
          h += '<tr' + (DS.g === g.g ? ' class="is-cur"' : '') + '><th>'
             + '<button type="button" data-dg="' + g.g + '"><b>' + g.g + '卦</b><small>'
             + g.shanList.join(' · ') + '</small></button></th>';
          DIM_ORDER.forEach(function(k, i){
            var t = gd.d[i];
            h += '<td data-dk="' + k + '"'
               + (DS.k === k ? ' class="is-focus"' : (DS.k ? ' class="is-muted"' : '')) + '>'
               + '<p>' + esc(t) + '</p>' + (t !== '—' ? chipRow(g.g, k) : '') + '</td>';
          });
          h += '</tr>';
        });
        h += '</tbody></table></div>';
        h += '<p class="dm-foot">格子里是这一卦整体管什么；下面是同卦三山在这一维有话说的山，小数字是按砂水分列的条数。'
           + '点卦名收窄到一卦看三山并排，点山名直接送进下面断事台那一屏。'
           + '「—」＝卦体论断没有单列这一维，往下看三山。</p>';
        return h;
      }
      function guaView(){
        var g = gInfo(DS.g), gd = guaDimData[DS.g];
        var h = '<div class="gua-head" style="--gc:' + g.color + '">'
          + '<div class="gh-main"><span class="gh-badge">' + DS.g + '</span><div><h3>'
          + DS.g + '卦 · ' + g.xiang + g.de + '</h3><p>' + g.hxLabel + ' · ' + g.houFang
          + ' · ' + g.wuXing + ' · 三山 ' + g.shanList.join(' · ') + '</p></div></div>'
          + '<p class="gh-lead">' + esc(gd.lead) + '</p></div>';
        h += '<div class="gua-flow"><div class="gf-col gf-w"><span>卦体见水</span><p>' + esc(gd.w) + '</p></div>'
          + '<div class="gf-col gf-s"><span>卦体见砂</span><p>' + esc(gd.s) + '</p></div></div>';
        h += '<div class="gua-dims">';
        DIM_ORDER.forEach(function(k, i){
          h += '<button type="button" class="gd' + (DS.k === k ? ' on' : '') + '" data-dk="' + k + '">'
             + '<span>' + k + '</span><p>' + esc(gd.d[i] === '—' ? '卦体未单列 · 看下面三山' : gd.d[i]) + '</p></button>';
        });
        h += '</div>';
        h += '<h4 class="cmp-title">' + (DS.k ? esc(DS.k) + ' · 同卦三山并排' : '同卦三山 · 六维先问') + '</h4>';
        h += '<div class="shan-cmp">';
        shansOf(DS.g).forEach(function(d){
          h += '<section class="sc-col" style="--gc:' + g.color + '">'
             + '<header><button type="button" data-ds="' + d.n + '"><b>' + d.n + '</b><span>'
             + d.img + '</span></button><button type="button" class="sc-open" data-open="'
             + d.n + '">看全屏 ↗</button></header>';
          if(DS.k){
            var x = dimOf(d, DS.k);
            h += '<div class="sc-body"><p class="sc-b">' + esc(x.b) + '</p>'
              + '<div class="sc-row s"><span>见砂</span><p>' + esc(x.s) + '</p></div>'
              + '<div class="sc-row w"><span>见水</span><p>' + esc(x.w) + '</p></div>'
              + '<div class="sc-row q"><span>先问</span><p>' + esc(x.q) + '</p></div></div>';
          } else {
            h += '<div class="sc-body">';
            (d.dm || []).forEach(function(x){
              h += '<div class="sc-mini"><b>' + x.k + '</b><p>' + esc(x.q) + '</p></div>';
            });
            h += '</div>';
          }
          h += '</section>';
        });
        h += '</div>';
        h += '<p class="dm-foot">点山名或「看全屏」，上面这张图会收起，断事台切到那一山。'
           + '想接着横比，再点一次「找山」展开即可。</p>';
        return h;
      }
      function renderDim(){
        crumb(); quick(); tabs();
        dimBody.innerHTML = DS.g ? guaView() : matrix();
      }
      openFind = function(){
        setPanel(fpBody, fpToggle, true, '展开八卦六维图 ▾', '收起八卦六维图 ▴');
        activeTask = 'find'; syncTask();
        renderDim();
        var fp = document.getElementById('findPanel');
        if(fp) fp.scrollIntoView({block:'start', behavior:'smooth'});
      };
      closeFind = function(){
        setPanel(fpBody, fpToggle, false, '展开八卦六维图 ▾', '收起八卦六维图 ▴');
        if(activeTask === 'find'){ activeTask = 'desk'; syncTask(); }
      };
      dimCrumb.addEventListener('click', function(e){
        var b = e.target.closest ? e.target.closest('[data-scope]') : null;
        if(b && b.getAttribute('data-scope') === 'all'){ DS.g = ''; renderDim(); }
      });
      dimQuick.addEventListener('click', function(e){
        var b = e.target.closest ? e.target.closest('[data-qg],[data-qs]') : null;
        if(!b) return;
        if(b.hasAttribute('data-qg')){ DS.g = b.getAttribute('data-qg'); renderDim(); }
        else { focusDesk(b.getAttribute('data-qs')); closeFind(); }
      });
      dimTabs.addEventListener('click', function(e){
        var b = e.target.closest ? e.target.closest('[data-dim]') : null;
        if(!b) return;
        DS.k = b.getAttribute('data-dim');
        renderDim();
      });
      dimBody.addEventListener('click', function(e){
        var t = e.target;
        var op = t.closest ? t.closest('[data-open]') : null;
        if(op){ focusDesk(op.getAttribute('data-open')); closeFind(); return; }
        var ds = t.closest ? t.closest('[data-ds]') : null;
        if(ds){ focusDesk(ds.getAttribute('data-ds')); closeFind(); return; }
        var dg = t.closest ? t.closest('[data-dg]') : null;
        if(dg){ DS.g = dg.getAttribute('data-dg'); renderDim(); return; }
        var dk2 = t.closest ? t.closest('[data-dk]') : null;
        if(dk2){ DS.k = dk2.getAttribute('data-dk'); renderDim(); return; }
      });
      renderDim();
    }

    renderDesk(deskBy[currentShan] ? currentShan : deskList[0].n);
  }

  // ---- 常驻盘 / 找山面板的折叠，与任务入口条 ----
  function setPanel(body, btn, open, openText, closeText){
    if(body) body.hidden = !open;
    if(btn){
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.textContent = open ? closeText : openText;
    }
  }
  var ncBody = document.getElementById('ncBody');
  var ncToggle = document.getElementById('ncToggle');
  var fpBody = document.getElementById('fpBody');
  var fpToggle = document.getElementById('fpToggle');
  function openCompass(){
    setPanel(ncBody, ncToggle, true, '展开十圈罗盘 ▾', '收起十圈罗盘 ▴');
    draw(); renderPanel(currentShan || ''); syncCards();
    var n = document.getElementById('navCompass');
    if(n) n.scrollIntoView({block:'start', behavior:'smooth'});
  }
  function closeCompass(){
    setPanel(ncBody, ncToggle, false, '展开十圈罗盘 ▾', '收起十圈罗盘 ▴');
  }
  if(ncToggle) ncToggle.addEventListener('click', function(){
    if(ncBody && !ncBody.hidden) closeCompass(); else openCompass();
  });
  var ncClose = document.getElementById('ncClose');
  if(ncClose) ncClose.addEventListener('click', function(){ closeCompass(); });
  if(fpToggle) fpToggle.addEventListener('click', function(){
    if(fpBody && !fpBody.hidden) closeFind(); else openFind();
  });
  var ovBtn = document.getElementById('ovCompassBtn');
  if(ovBtn) ovBtn.addEventListener('click', function(){ openCompass(); });
  [].slice.call(document.querySelectorAll('[data-task]')).forEach(function(b){
    b.addEventListener('click', function(){
      var t = b.getAttribute('data-task');
      if(t === 'compass'){ activeTask = 'compass'; syncTask(); openCompass(); }
      else if(t === 'steps'){ activeTask = 'steps'; syncTask(); setView('steps'); }
      else if(t === 'desk'){
        activeTask = 'desk'; syncTask(); closeFind(); setView('desk');
        var dv = document.getElementById('deskView');
        if(dv) dv.scrollIntoView({block:'start', behavior:'smooth'});
      }
      else if(t === 'find'){ activeTask = 'find'; syncTask(); setView('desk'); openFind(); }
    });
  });
  syncTask();
})();

