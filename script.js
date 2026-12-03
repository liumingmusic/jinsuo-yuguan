
(function(){
  // 首页顶栏：滚过首屏转成实心
  var nav = document.getElementById('nav');
  if(nav && document.body.classList.contains('home')){
    var onScroll = function(){ nav.classList.toggle('scrolled', window.scrollY > 26); };
    onScroll();
    window.addEventListener('scroll', onScroll, {passive:true});
  }
  // 首屏「大道之术五十」题句：CSS 动画在每次新载入时自动播一遍；
  // 从别的页面按返回键回来时浏览器走 bfcache，不会重跑，这里手动重启一次。
  window.addEventListener('pageshow', function(e){
    if(!e.persisted) return;
    var mf = document.querySelector('.home .manifesto');
    if(!mf) return;
    mf.style.animation = 'none';
    void mf.offsetWidth;
    mf.style.animation = '';
  });
  // 四种读法切换（按卦 / 按山 / 按导图 / 按经文）
  var tbs = [].slice.call(document.querySelectorAll('.tab-btn'));
  if(tbs.length){
    tbs.forEach(function(b){
      b.addEventListener('click', function(){
        tbs.forEach(function(x){ x.classList.remove('on'); });
        b.classList.add('on');
        [].slice.call(document.querySelectorAll('.tab-panel')).forEach(function(p){
          p.classList.remove('on');
        });
        var t = document.getElementById('tab-' + b.getAttribute('data-tab'));
        if(t) t.classList.add('on');
      });
    });
  }
  // 全图罗盘：悬停 / 键盘聚焦读意象，已成篇的扇区由 CSS 抬起放大。
  // 触屏没有 hover，轻点未开讲的山或任一卦也能读到意象；可点的山照常进正文。
  var compass = document.querySelector('.compass');
  if(compass){
    var tip = document.getElementById('lspTip');
    var readout = document.getElementById('lspReadout');
    var targets = [].slice.call(compass.querySelectorAll('[data-tip]'));
    var defaultTip = readout ? readout.textContent : '';
    var placeTip = function(el){
      if(!tip) return;
      var cb = compass.getBoundingClientRect(), eb = el.getBoundingClientRect();
      var x = eb.left - cb.left + eb.width / 2, y = eb.top - cb.top;
      var w = tip.offsetWidth, h = tip.offsetHeight;
      tip.style.left = Math.max(6, Math.min(cb.width - w - 6, x - w / 2)) + 'px';
      tip.style.top = Math.max(6, y - h - 12) + 'px';
    };
    // 八卦悬停凸显：SVG 后画的盖前画的，原卦在绘制顺序上靠前会被邻卦/山带压住。
    // ⚠️ 绝不 appendChild 移动原卦节点——那会派发 mouseleave/mouseenter，跟还原打架，
    // 造成「移开不还原」。改为预置在最上层的浮起副本，悬停只切 display/class，
    // 原节点、事件绑定、DOM 结构一律不动，进出完全对称。
    var hotLayer = compass.querySelector('.lsp-gua-hot-layer');
    var hotOn = null, dimmed = null;    // 当前点亮的副本 / 同步淡出的原卦
    var clearHot = function(){
      if(hotOn){ hotOn.classList.remove('is-on'); hotOn = null; }
      if(dimmed){ dimmed.classList.remove('is-dim'); dimmed = null; }
    };
    var showHot = function(el){
      if(!hotLayer || !el.classList.contains('lsp-gua')) return;
      var name = el.getAttribute('data-gua') || '';
      var want = null;
      [].slice.call(hotLayer.children).forEach(function(h){
        if(h.getAttribute('data-gua') === name) want = h;
      });
      if(!want || hotOn === want) return;
      clearHot();                       // 先灭掉上一个，杜绝切换时两个副本同时亮
      want.classList.add('is-on');
      hotOn = want;
      el.classList.add('is-dim');       // 原卦让位，只留实心浮层，不会两层字重影
      dimmed = el;
    };
    var showTip = function(el){
      showHot(el);
      var s = el.getAttribute('data-tip') || '';
      if(tip){ tip.innerHTML = '<b>意象</b>' + s; tip.hidden = false; placeTip(el); }
      if(readout) readout.textContent = s;
    };
    var hideTip = function(el){
      clearHot();
      if(tip) tip.hidden = true;
      if(readout) readout.textContent = defaultTip;
    };
    targets.forEach(function(el){
      el.addEventListener('mouseenter', function(){ showTip(el); });
      el.addEventListener('mouseleave', function(){ hideTip(el); });
      el.addEventListener('focusin', function(){ showTip(el); });
      el.addEventListener('focusout', function(){ hideTip(el); });
      if(!el.querySelector('a')){
        el.addEventListener('click', function(e){ e.preventDefault(); hideTip(el); showTip(el); });
      }
    });
    document.addEventListener('click', function(e){
      if(tip && !tip.hidden && !compass.contains(e.target)) hideTip();
    });
    if(readout && window.matchMedia && window.matchMedia('(hover: none)').matches){
      defaultTip = '卦看一段格局，山看十五度落点；轻点山或卦读一句意象。';
      readout.textContent = defaultTip;
    }
  }
  // 页内目录滚动高亮（同时把当前小节名同步到折叠条的 .toc-cur）
  var heads = [].slice.call(document.querySelectorAll('.doc h2[id],.doc h3[id]'));
  var links = [].slice.call(document.querySelectorAll('.toc a'));
  var tocCur = document.querySelector('.toc-cur');
  if(heads.length && links.length){
    if(tocCur && !tocCur.textContent) tocCur.textContent = links[0].textContent;
    var map = {};
    links.forEach(function(a){ map[a.getAttribute('href').slice(1)] = a; });
    var io = new IntersectionObserver(function(es){
      es.forEach(function(e){
        if(e.isIntersecting){
          links.forEach(function(a){ a.classList.remove('on'); });
          var a = map[e.target.id];
          if(a){
            a.classList.add('on');
            if(tocCur) tocCur.textContent = a.textContent;
          }
        }
      });
    }, {rootMargin:'-90px 0px -70% 0px'});
    heads.forEach(function(h){ io.observe(h); });
  }
  // 页内目录折叠条：点标题行开合，点条目跳转后顺手收起
  var tocBox = document.getElementById('pageToc');
  var tocBtn = document.querySelector('.toc-toggle');
  if(tocBox && tocBtn){
    tocBtn.addEventListener('click', function(){
      var open = tocBox.classList.toggle('open');
      tocBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    [].slice.call(tocBox.querySelectorAll('.toc-panel a')).forEach(function(a){
      a.addEventListener('click', function(){
        tocBox.classList.remove('open');
        tocBtn.setAttribute('aria-expanded', 'false');
      });
    });
  }
  // 首屏二十四山转盘：滚过首屏时缓慢放大并淡出（缩放走 CSS 变量 --hs）
  var wheel = document.querySelector('.hero-wheel');
  if(wheel){
    var heroBox = wheel.parentNode, ticking = false;
    var wheelTick = function(){
      var h = heroBox.offsetHeight || 1;
      var p = Math.min(1, Math.max(0, window.scrollY / h));
      wheel.style.setProperty('--hs', (1 + p * 0.26).toFixed(3));
      wheel.style.opacity = (0.92 * (1 - p * 0.92)).toFixed(3);
      ticking = false;
    };
    window.addEventListener('scroll', function(){
      if(!ticking){ ticking = true; requestAnimationFrame(wheelTick); }
    }, {passive:true});
    wheelTick();
  }
  // 移动端抽屉：≤900px 时侧栏与顶部导航都被隐藏，这里是唯一入口
  var toggle = document.getElementById('navToggle');
  var drawer = document.getElementById('drawer');
  var scrim = document.getElementById('scrim');
  var drawerClose = document.getElementById('drawerClose');
  function setDrawer(open){
    document.body.classList.toggle('drawer-open', open);
    if(toggle) toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    if(drawer) drawer.setAttribute('aria-hidden', open ? 'false' : 'true');
  }
  if(toggle){
    toggle.addEventListener('click', function(){
      setDrawer(!document.body.classList.contains('drawer-open'));
    });
  }
  if(drawerClose){ drawerClose.addEventListener('click', function(){ setDrawer(false); }); }
  if(scrim){ scrim.addEventListener('click', function(){ setDrawer(false); }); }
  document.addEventListener('keydown', function(e){ if(e.key === 'Escape') setDrawer(false); });
  if(drawer){
    [].slice.call(drawer.querySelectorAll('a')).forEach(function(a){
      a.addEventListener('click', function(){ setDrawer(false); });
    });
  }
  window.addEventListener('resize', function(){
    if(window.innerWidth > 900) setDrawer(false);
  });
  // 点图放大：站内灯箱看原图（.fig-zoom 的 href 保留，JS 不在时照旧直接打开）
  (function(){
    var links = [].slice.call(document.querySelectorAll('.doc .fig-real a.fig-zoom'));
    if(!links.length) return;
    var box, img, capEl, idxEl, rawEl, cur = 0;
    function build(){
      box = document.createElement('div');
      box.className = 'figbox';
      box.hidden = true;
      box.setAttribute('role', 'dialog');
      box.setAttribute('aria-modal', 'true');
      box.setAttribute('aria-label', '图片放大');
      box.innerHTML =
        '<button class="figbox-btn figbox-close" type="button" aria-label="关闭">×</button>' +
        '<button class="figbox-btn figbox-prev" type="button" aria-label="上一张">‹</button>' +
        '<button class="figbox-btn figbox-next" type="button" aria-label="下一张">›</button>' +
        '<figure class="figbox-stage"><img alt="">' +
        '<figcaption><span class="figbox-cap"></span><span class="figbox-idx"></span>' +
        '<a class="figbox-raw" target="_blank" rel="noopener">原图 ↗</a></figcaption></figure>';
      document.body.appendChild(box);
      img = box.querySelector('img');
      img.addEventListener('load', fit);
      img.addEventListener('load', fit);
      capEl = box.querySelector('.figbox-cap');
      idxEl = box.querySelector('.figbox-idx');
      rawEl = box.querySelector('.figbox-raw');
      box.querySelector('.figbox-close').addEventListener('click', close);
      box.querySelector('.figbox-prev').addEventListener('click', function(e){ e.stopPropagation(); step(-1); });
      box.querySelector('.figbox-next').addEventListener('click', function(e){ e.stopPropagation(); step(1); });
      box.addEventListener('click', function(e){ if(e.target === box) close(); });
      document.addEventListener('keydown', function(e){
        if(box.hidden) return;
        if(e.key === 'Escape' || e.keyCode === 27){ e.preventDefault(); close(); }
        else if(e.key === 'ArrowLeft'){ step(-1); }
        else if(e.key === 'ArrowRight'){ step(1); }
      });
    }
    // 灯箱里的图按可用宽高等比放到最大：SVG 是矢量，放大不失真，
    // 小画布的竖图也不至于缩在中间一小块
    function fit(){
      if(!img.naturalWidth || !img.naturalHeight) return;
      var small = window.innerWidth <= 640;
      var availH = Math.max(220, window.innerHeight - (small ? 138 : 168));
      var availW = Math.min(window.innerWidth * 0.92, 1500);
      var k = Math.min(availW / img.naturalWidth, availH / img.naturalHeight);
      img.style.width = Math.round(img.naturalWidth * k) + 'px';
      img.style.height = 'auto';
    }
    window.addEventListener('resize', function(){ if(box && !box.hidden) fit(); });
    // 灯箱里的图按可用宽高等比放到最大：SVG 是矢量，放大不失真，
    // 小画布的竖图也不至于缩在中间一小块
    function fit(){
      if(!img.naturalWidth || !img.naturalHeight) return;
      var small = window.innerWidth <= 640;
      var availH = Math.max(220, window.innerHeight - (small ? 138 : 168));
      var availW = Math.min(window.innerWidth * 0.92, 1500);
      var k = Math.min(availW / img.naturalWidth, availH / img.naturalHeight);
      img.style.width = Math.round(img.naturalWidth * k) + 'px';
      img.style.height = 'auto';
    }
    window.addEventListener('resize', function(){ if(box && !box.hidden) fit(); });
    function show(i){
      cur = (i + links.length) % links.length;
      var a = links[cur], fig = a.parentNode;
      while(fig && fig.nodeName !== 'FIGURE'){ fig = fig.parentNode; }
      var cap = fig ? fig.querySelector('figcaption') : null;
      var href = a.getAttribute('href');
      var text = cap ? cap.textContent.replace(/\s+/g, ' ').trim() : '';
      img.src = href;
      img.alt = text;
      capEl.textContent = text;
      idxEl.textContent = (cur + 1) + ' / ' + links.length;
      rawEl.href = href;
      box.classList.toggle('single', links.length < 2);
      if(box.hidden){
        box.hidden = false;
        void box.offsetWidth;   // 先落一次版，否则透明过渡不触发
      }
      box.classList.add('on');
      document.body.classList.add('figbox-open');
    }
    function close(){
      box.classList.remove('on');
      document.body.classList.remove('figbox-open');
      var h = box;
      setTimeout(function(){ if(!h.classList.contains('on')) h.hidden = true; }, 200);
    }
    function step(d){ show(cur + d); }
    links.forEach(function(a, i){
      a.addEventListener('click', function(e){
        // 按住 ⌘/Ctrl/Shift 点时仍走原链接，方便要原图另存的人
        if(e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
        e.preventDefault();
        if(!box) build();
        show(i);
      });
    });
  })();
  // 自检清单：点方框打勾，再点取消
  [].slice.call(document.querySelectorAll('.ck-box')).forEach(function(b){
    b.addEventListener('click', function(){
      var on = b.classList.toggle('on');
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  });
  // 宽表在窄屏要横滑：加一句提示，免得以为内容被截断
  window.addEventListener('load', function(){
    [].slice.call(document.querySelectorAll('.doc .tbl-wrap')).forEach(function(w){
      if(w.scrollWidth - w.clientWidth > 8){
        var s = document.createElement('span');
        s.className = 'tbl-scroll-hint';
        s.textContent = '← 左右滑动查看完整表格 →';
        w.parentNode.insertBefore(s, w.nextSibling);
      }
    });
  });
})();
