(function(){
  "use strict";

  /* ================= 常量 ================= */
  // 上南下北、左东右西；中宫 null（九宫层恒为北向上）
  const GRID = [
    ['巽','离','坤'],
    ['震', null, '兑'],
    ['艮','坎','乾']
  ];
  // 八宫磁场大游年歌：伏位卦 -> {磁场: 落宫卦}
  const FIELD_TABLE = {
    '坎': {'祸害':'兑','绝命':'坤','生气':'巽','六煞':'乾','天医':'震','五鬼':'艮','延年':'离'},
    '震': {'祸害':'坤','绝命':'兑','生气':'离','六煞':'艮','天医':'坎','五鬼':'乾','延年':'巽'},
    '巽': {'祸害':'乾','绝命':'艮','生气':'坎','六煞':'兑','天医':'离','五鬼':'坤','延年':'震'},
    '离': {'祸害':'艮','绝命':'乾','生气':'震','六煞':'坤','天医':'巽','五鬼':'兑','延年':'坎'},
    '坤': {'祸害':'震','绝命':'坎','生气':'艮','六煞':'离','天医':'兑','五鬼':'巽','延年':'乾'},
    '乾': {'祸害':'巽','绝命':'离','生气':'兑','六煞':'坎','天医':'艮','五鬼':'震','延年':'坤'},
    '兑': {'祸害':'坎','绝命':'震','生气':'乾','六煞':'巽','天医':'坤','五鬼':'离','延年':'艮'},
    '艮': {'祸害':'离','绝命':'巽','生气':'坤','六煞':'震','天医':'乾','五鬼':'坎','延年':'兑'}
  };
  const FIELD_ORDER = ['伏位','生气','延年','天医','祸害','六煞','五鬼','绝命'];
  const IS_GOOD = {'伏位':true,'生气':true,'延年':true,'天医':true};
  // 八卦爻画：数组自下而上，1 = 阳（实线），0 = 阴（断线）
  const GUA_LINES = {
    '乾':[1,1,1], '兑':[1,1,0], '离':[1,0,1], '震':[1,0,0],
    '巽':[0,1,1], '坎':[0,1,0], '艮':[0,0,1], '坤':[0,0,0]
  };
  const STEP_NAME = {
    1:'2.1 上传户型图', 2:'2.2 户型位校正',
    3:'2.3.1 九宫格划分', 4:'2.3.2 拱合处理', 5:'2.3.3 论断分析', 6:'2.3.4 布局分析',
    7:'2.4.1 二十四山划分', 8:'2.4.2 砂水论断', 9:'2.4.3 布局分析'
  };
  const GRAB = 9;          // 抓取九宫格线的像素阈值（世界坐标）
  const VPAD = 72;         // 内容四周留白：保证方位标注、标尺永不被裁
  const VGRAB = 12;        // 拱合顶点抓取阈值
  const SNAP_TH = 15;      // 顶点吸附阈值
  const POLY_COLORS = ['#2c6a7c','#a67c3d','#7a4a52','#a3543a','#4a6b8a','#8a6a3a'];

  /* ================= 应期推导：三种地支关系的结构对照 =================
     只呈现关系结构（谁与谁冲／合），不涉吉凶判断。
     本模块只呈现关系结构，不输出应期结论。 */
  const YQ_MODES = [
    { key:'chong', name:'对冲', color:'#a3543a',
      note:'地支相隔六位而相冲，共六组：冲则动，动则见应。',
      groups:[
        { t:'子午' }, { t:'丑未' }, { t:'寅申' },
        { t:'卯酉' }, { t:'辰戌' }, { t:'巳亥' }
      ] },
    { key:'sanhe', name:'三合', color:'#2c6a7c',
      note:'三支成局，共四组：合则聚，聚则见应。',
      groups:[
        { t:'申子辰', i:'水局' }, { t:'亥卯未', i:'木局' },
        { t:'寅午戌', i:'火局' }, { t:'巳酉丑', i:'金局' }
      ] },
    { key:'liuhe', name:'六合', color:'#2c6a7c',
      note:'两支相合，共六组：合则牵，牵则见应。',
      groups:[
        { t:'子丑', i:'土' }, { t:'寅亥', i:'木' }, { t:'卯戌', i:'火' },
        { t:'辰酉', i:'金' }, { t:'巳申', i:'水' }, { t:'午未', i:'土' }
      ] }
  ];

  /* ================= 世界坐标与视图 =================
     世界按 VIEW.scale 铺到 #stage 上（canvas 内部像素 = 世界 × scale × DPR）。
     fit    = 当前容器算出的「适配画布」比例；
     zoom   = 相对适配的倍数（界面上的 100% 即适配）；
     manual = 用户是否已表达过缩放意愿——表达过就不再被自动适配覆盖。 */
  let WORLD_W = 1000, WORLD_H = 750;
  const MIN_W = 1000, MIN_H = 750;
  let VIEW = { scale: 1, fit: 1, zoom: 1, manual: false };
  const Z_MIN = 0.12;                 // 最小比例（世界单位 → CSS 像素）
  const Z_MAX = 4;                    // 最大比例，另受下面像素上限约束
  const Z_PIX_MAX = 8192;             // 单层 canvas 最长边像素上限，防四层一起爆内存
  const DPR = Math.min(window.devicePixelRatio || 1, 2);
  let exporting = false;   // 导出期间隐藏拖拽手柄等编辑辅助元素

  /* ================= 图层状态（完全独立） ================= */
  const imgLayer = { img:null, rot:0, scale:1, x:WORLD_W/2, y:WORLD_H/2 };
  const gridLayer = {
    cx: WORLD_W/2, cy: WORLD_H/2,
    v: [-310, -310/3, 310/3, 310],
    h: [-240, -240/3, 240/3, 240],
    fuwei: null
  };
  const hege = {
    polys: [], selId: null, draft: null,
    snap: true, showLabel: true, visible: true, seq: 0,
    drag: null
  };
  // 廿四山尺：金锁维度，独立于八宅七星。数据由 build.py 从附录03+GUA_DIM 单一源注入。
  const SHAN_DATA = window.__SHAN_DATA__ || { shan: [], gua: {} };
  const SHAN_BY_DEG = {};
  SHAN_DATA.shan.forEach(function(s){ SHAN_BY_DEG[s.deg] = s; });
  const ruler = {
    on: false, alpha: 0.22, showName: true, showRing: true,
    radius: 330, sel: null, selType: null, selKey: null,
    dx: 0, dy: 0,   // 圆心相对太极点的偏移：拖白色天池时改变，默认贴太极点
    rot: 0          // 整尺旋转角（度，顺时针为正）：拖外框金点 / 左栏滑块改变，用于对齐房屋朝向
  };
  // 尺子圆心：默认 gridLayer 的太极点，拖中间区域后独立偏移
  function rulerCenter(){ return { x: gridLayer.cx + ruler.dx, y: gridLayer.cy + ruler.dy }; }
  // 盘上角度 -> 屏幕角度：旋转只改「盘转了多少」，不改廿四山标准分度
  function rDeg(deg){ return deg + ruler.rot; }
  // norm360 复用下方中轴线一节的既有定义（同一作用域，函数声明提升）
  // 应期推导状态（承载「多选 + 分类呈现」的关系结构）
  const yingqi = {
    modes: { chong:false, sanhe:false, liuhe:false },
    showStructure: true,
    ran: false,          // 是否已点过「开始推导」
    results: null        // 接入后形如 { chong:[{title,detail}], sanhe:[], liuhe:[] }
  };

  /* ================= 样式状态 ================= */
  const theme = {
    lineColor:'#12181b', lineAlpha:0.5,
    bgColor:'#2c6a7c',  bgAlpha:0,
    guaColor:'#12181b', guaAlpha:1,
    nameColor:'#12181b', nameAlpha:1,
    halo:true,
    ruler:true, showGua:true, showText:true,
    showGrid:false   // 上传户型图后画布先是空白底图，九宫格按需叠加
  };
  function rgba(hex, a){
    const n = parseInt(hex.slice(1), 16);
    return 'rgba(' + ((n>>16)&255) + ',' + ((n>>8)&255) + ',' + (n&255) + ',' + a + ')';
  }
  // 亮色文字配深描边、深色文字配浅描边，深浅墙面上都能看清
  function haloFor(hex){
    const n = parseInt(hex.slice(1), 16);
    const lum = (0.299*((n>>16)&255) + 0.587*((n>>8)&255) + 0.114*(n&255)) / 255;
    return lum > 0.62 ? 'rgba(18,24,27,.75)' : 'rgba(255,255,255,.92)';
  }
  function textHalo(ctx, txt, x, y, hex){
    if(!theme.halo) { ctx.fillText(txt, x, y); return; }
    ctx.save();
    ctx.lineWidth = 4.5;
    ctx.strokeStyle = haloFor(hex);
    ctx.strokeText(txt, x, y);
    ctx.restore();
    ctx.fillText(txt, x, y);
  }
  function ratioLabels(vals){
    const mn = Math.min.apply(null, vals);
    if(!(mn > 0)) return vals.map(function(){ return '0'; });
    const r = vals.map(function(v){ return v / mn * 3; });
    const nice = r.every(function(x){ return Math.abs(x - Math.round(x)) < 0.15; });
    return r.map(function(x){ return nice ? String(Math.round(x)) : String(Math.round(x*10)/10); });
  }
  function getFont(){ return '"Songti SC","Noto Serif SC","SimSun",serif'; }
  function escapeAttr(s){
    return String(s == null ? '' : s)
      .replace(/&/g,'&amp;').replace(/"/g,'&quot;')
      .replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  /* ================= 画布层 ================= */
  const LAYERS = {};
  ['cvImg','cvRuler','cvGrid','cvHege','cvOverlay'].forEach(function(id){
    const cv = document.getElementById(id);
    LAYERS[id] = { cv: cv, ctx: cv.getContext('2d'), id: id };
  });
  const stageEl = document.getElementById('stage');

  // 每次渲染前把变换设为「世界 -> 设备像素」
  function begin(L){
    const s = VIEW.scale * DPR;
    L.ctx.setTransform(s, 0, 0, s, 0, 0);
    return L.ctx;
  }
  function resizeLayers(){
    const w = WORLD_W, h = WORLD_H, s = VIEW.scale;
    const cw = Math.max(1, Math.round(w * s * DPR));
    const ch = Math.max(1, Math.round(h * s * DPR));
    const sw = (w * s) + 'px', sh = (h * s) + 'px';
    Object.keys(LAYERS).forEach(function(k){
      const cv = LAYERS[k].cv;
      cv.width = cw; cv.height = ch;
      cv.style.width = sw; cv.style.height = sh;
    });
  }
  // 当前容器下的「适配画布」比例
  function fitScaleOfWorld(){
    const wrap = document.getElementById('canvasWrap');
    const availW = Math.max(240, wrap.clientWidth - 36);
    const availH = Math.max(200, wrap.clientHeight - 36);
    return Math.max(0.2, Math.min(availW / WORLD_W, availH / WORLD_H));
  }
  function maxScaleAllowed(){
    return Math.min(Z_MAX, Z_PIX_MAX / (Math.max(WORLD_W, WORLD_H) * DPR));
  }
  // 唯一出口：任何比例变化都经过它落到 DOM / canvas 上
  function applyView(){
    stageEl.style.width  = (WORLD_W * VIEW.scale) + 'px';
    stageEl.style.height = (WORLD_H * VIEW.scale) + 'px';
    resizeLayers();
    renderAll();
    VIEW.zoom = VIEW.fit ? VIEW.scale / VIEW.fit : 1;
    updateZoomUI();
  }
  function updateZoomUI(){
    const el = document.getElementById('zoomPct');
    if(el) el.textContent = Math.round(VIEW.zoom * 100) + '%';
  }
  function centerScroll(){
    const wrap = document.getElementById('canvasWrap');
    wrap.scrollLeft = Math.round((stageEl.offsetWidth  - wrap.clientWidth ) / 2);
    wrap.scrollTop  = Math.round((stageEl.offsetHeight - wrap.clientHeight) / 2);
  }
  // 适配画布：重新按容器算比例并居中（等价 100%），同时解除「手动缩放」状态
  function fitStage(){
    VIEW.fit = Math.min(fitScaleOfWorld(), maxScaleAllowed());
    VIEW.scale = VIEW.fit;
    VIEW.manual = false;
    applyView();
    centerScroll();
  }
  // 世界尺寸或容器尺寸变化后重新算适配基点；没手动缩放过就跟随容器重新适配
  function refreshView(){
    VIEW.fit = Math.min(fitScaleOfWorld(), maxScaleAllowed());
    if(!VIEW.manual){ fitStage(); return; }
    if(VIEW.scale > maxScaleAllowed()) VIEW.scale = maxScaleAllowed();
    applyView();
  }
  // 缩放到指定比例；anchor（容器内像素点，默认视口中心）下的内容保持不动
  function setScale(s, anchor){
    s = Math.max(Z_MIN, Math.min(maxScaleAllowed(), s));
    if(Math.abs(s - VIEW.scale) < 1e-4) return;
    const wrap = document.getElementById('canvasWrap');
    const ax = anchor ? anchor.x : wrap.clientWidth / 2;
    const ay = anchor ? anchor.y : wrap.clientHeight / 2;
    const wx = (wrap.scrollLeft + ax - stageEl.offsetLeft) / VIEW.scale;
    const wy = (wrap.scrollTop  + ay - stageEl.offsetTop ) / VIEW.scale;
    VIEW.scale = s;
    VIEW.manual = true;
    applyView();
    wrap.scrollLeft = Math.round(wx * VIEW.scale + stageEl.offsetLeft - ax);
    wrap.scrollTop  = Math.round(wy * VIEW.scale + stageEl.offsetTop  - ay);
  }
  function zoomBy(f, anchor){ setScale(VIEW.scale * f, anchor); }
  // 档位式缩放（按钮 / 键盘），以「适配 = 100%」为基准
  const Z_STEPS = [0.25, 0.33, 0.5, 0.67, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4];
  function stepZoom(dir){
    const z = VIEW.zoom;
    let n = dir > 0 ? z * 1.25 : z / 1.25;
    if(dir > 0){
      for(let i=0;i<Z_STEPS.length;i++){ if(Z_STEPS[i] > z + 1e-3){ n = Z_STEPS[i]; break; } }
    } else {
      for(let i=Z_STEPS.length-1;i>=0;i--){ if(Z_STEPS[i] < z - 1e-3){ n = Z_STEPS[i]; break; } }
    }
    setScale(VIEW.fit * n);
  }

  /* ================= 坐标换算（世界坐标） ================= */
  function getPos(e){
    const rect = stageEl.getBoundingClientRect();
    return {
      x: (e.clientX - rect.left) / VIEW.scale,
      y: (e.clientY - rect.top) / VIEW.scale
    };
  }

  /* ================= 画布自动扩张 ================= */
  function imgCorners(){
    if(!imgLayer.img) return [];
    const hw = imgLayer.img.width * imgLayer.scale / 2;
    const hh = imgLayer.img.height * imgLayer.scale / 2;
    const a = imgLayer.rot * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
    return [[-hw,-hh],[hw,-hh],[hw,hh],[-hw,hh]].map(function(p){
      return { x: imgLayer.x + p[0]*ca - p[1]*sa, y: imgLayer.y + p[0]*sa + p[1]*ca };
    });
  }
  // 世界尺寸只由「框架层」决定：户型图 + 九宫格。
  // 拱合层是叠加图层，绝不能反过来撑大世界、带动别的图层位移 —— 三层互不影响。
  function frameBounds(){
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    function add(a,b,c,d){
      if(a < x1) x1 = a; if(b < y1) y1 = b;
      if(c > x2) x2 = c; if(d > y2) y2 = d;
    }
    add(gridLayer.cx + gridLayer.v[0], gridLayer.cy + gridLayer.h[0],
        gridLayer.cx + gridLayer.v[3], gridLayer.cy + gridLayer.h[3]);
    imgCorners().forEach(function(p){ add(p.x, p.y, p.x, p.y); });
    // 中轴线的线端要伸出户型边缘 20%–50%，所以也算进框架层：
    // 加轴线时画布自动往外扩，而 autoGrow(true) 保留当前比例，图纸在屏幕上不会变小。
    if(axis.on){
      axisEnds().forEach(function(e){ add(e.x, e.y, e.x, e.y); });
    }
    return { x1:x1, y1:y1, x2:x2, y2:y2 };
  }
  function bboxOf(pts){
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    pts.forEach(function(p){
      if(p.x < x1) x1 = p.x; if(p.x > x2) x2 = p.x;
      if(p.y < y1) y1 = p.y; if(p.y > y2) y2 = p.y;
    });
    return { x1:x1, y1:y1, x2:x2, y2:y2 };
  }
  // 拱合层不驱动世界扩张，改为把顶点限制在画布范围内，避免画到看不见的地方
  function clampToWorld(x, y){
    const P = 3;
    return {
      x: Math.min(WORLD_W - P, Math.max(P, x)),
      y: Math.min(WORLD_H - P, Math.max(P, y))
    };
  }
  function translateAll(dx, dy){
    gridLayer.cx += dx; gridLayer.cy += dy;
    imgLayer.x += dx; imgLayer.y += dy;
    hege.polys.forEach(function(poly){
      poly.pts.forEach(function(p){ p.x += dx; p.y += dy; });
    });
    if(hege.draft) hege.draft.pts.forEach(function(p){ p.x += dx; p.y += dy; });
  }
  // 内容包围盒一旦越出安全区，就把世界撑大并让内容重新居中
  // （只统计框架层；拱合区不参与，见 frameBounds 注释）
  // keepView=true：扩张时保留当前缩放（旋转图纸时用，避免「一扭转图纸就变小」）
  function autoGrow(keepView){
    const b = frameBounds();
    if(!isFinite(b.x1)) return false;
    const cw = Math.max(b.x2 - b.x1, 1), ch = Math.max(b.y2 - b.y1, 1);
    const nW = Math.max(MIN_W, Math.ceil(cw + VPAD * 2));
    const nH = Math.max(MIN_H, Math.ceil(ch + VPAD * 2));
    const t = 6;
    const tooBig  = (nW > WORLD_W + t) || (nH > WORLD_H + t);
    const overflow = (b.x1 < VPAD - t) || (b.x2 > WORLD_W - VPAD + t) ||
                     (b.y1 < VPAD - t) || (b.y2 > WORLD_H - VPAD + t);
    if(!tooBig && !overflow) return false;
    const dx = nW/2 - (b.x1 + b.x2)/2;
    const dy = nH/2 - (b.y1 + b.y2)/2;
    translateAll(dx, dy);
    WORLD_W = nW; WORLD_H = nH;
    // 旧行为是这里 fitStage() 重新适配——世界一变大比例就被压小，
    // 用户看到的就是「转一下图纸画布就变小了」。现在改为保留当前比例，
    // 超出的部分交给滚动条；旋转本身也算「用户已取景」，之后不再自动重置。
    if(keepView) VIEW.manual = true;
    refreshView();
    centerScroll();
    return true;
  }

  /* ================= 太极 / 方位 ================= */
  /* 八方方位：自正北起、顺时针每 45°。站内方向约定「上南下北、左东右西」，
     所以画布正上方＝正南；图纸顶边（正面）所指的方位角 = 180° + 图纸顺时针角。 */
  const DIR8 = ['北','东北','东','东南','南','西南','西','西北'];
  function facingBearing(rot){ return (((180 + rot) % 360) + 360) % 360; }
  function dirName(bearing){ return DIR8[Math.round(bearing / 45) % 8]; }
  function delta360(a, b){ let d = (a - b) % 360; if(d >= 180) d -= 360; if(d < -180) d += 360; return d; }
  // 最近八方位 + 带符号偏差（+＝继续顺时针偏，即偏向下一方位）
  function dirDev(rot){
    const b = facingBearing(rot), idx = Math.round(b / 45) % 8;
    return { idx: idx, dev: delta360(b, idx * 45), name: DIR8[idx] };
  }
  function facingText(rot){
    const b = facingBearing(rot);
    return '朝' + dirName(b) + ' · 坐' + dirName(b + 180);
  }
  // 左栏主读数：朝X · 坐Y · 角度（只报方位与偏向，"归正"归中轴线那套口径管，避免两处说法打架）
  function thetaReadout(v){
    const g = dirDev(v), dev = Math.abs(g.dev);
    const lean = dev < 0.5 ? ('，正' + g.name) :
      ('，偏' + DIR8[(g.idx + (g.dev > 0 ? 1 : 7)) % 8] + ' ' + dev.toFixed(0) + '°');
    return facingText(v) + ' · ' + v + '°' + lean;
  }
  // 高亮读到的那个方位按钮（与读数里的「朝X」一致）
  // 注意：按钮 data-rot 存的是「图纸角度」，不是方位角，两者差 180°（正上方＝正南），
  // 必须换算回去再比，否则 v=0（朝南）会去点亮 180°（北）那颗按钮。
  function markDirBtn(v){
    const grid = document.getElementById('dirGrid');
    if(!grid) return;
    const nearest = ((dirDev(v).idx * 45) - 180 + 720) % 360;
    const btns = grid.querySelectorAll('.dir');
    for(let i = 0; i < btns.length; i++) btns[i].classList.toggle('on', +btns[i].dataset.rot === nearest);
  }

  /* ================= 命中检测（九宫层） ================= */
  function hitHandles(px, py){
    const dx = px - gridLayer.cx, dy = py - gridLayer.cy;
    if(Math.hypot(dx, dy) < 15) return { type:'center' };
    const v = gridLayer.v, h = gridLayer.h;
    for(let k=0;k<4;k++){
      if(Math.abs(dx - v[k]) < GRAB && dy > h[0]-8 && dy < h[3]+8) return { type:'v', idx:k };
    }
    for(let k=0;k<4;k++){
      if(Math.abs(dy - h[k]) < GRAB && dx > v[0]-8 && dx < v[3]+8) return { type:'h', idx:k };
    }
    return null;
  }
  function hitGong(px, py){
    const dx = px - gridLayer.cx, dy = py - gridLayer.cy;
    const v = gridLayer.v, h = gridLayer.h;
    if(dx < v[0] || dx > v[3] || dy < h[0] || dy > h[3]) return null;
    const col = dx < v[1] ? 0 : (dx < v[2] ? 1 : 2);
    const row = dy < h[1] ? 0 : (dy < h[2] ? 1 : 2);
    return GRID[row][col];
  }

  /* ================= 八卦爻画 ================= */
  function drawGua(ctx, gua, x, y, w, gap, lw, color, haloHex){
    const L = GUA_LINES[gua];
    if(!L) return;
    ctx.save();
    ctx.lineCap = 'round';
    function path(){
      ctx.beginPath();
      for(let i=0;i<3;i++){
        const yy = y + (1 - i) * gap;   // i=0 是初爻，画在最下
        if(L[i]){
          ctx.moveTo(x - w/2, yy); ctx.lineTo(x + w/2, yy);
        } else {
          ctx.moveTo(x - w/2, yy); ctx.lineTo(x - w/8, yy);
          ctx.moveTo(x + w/8, yy); ctx.lineTo(x + w/2, yy);
        }
      }
    }
    if(theme.halo){
      path();
      ctx.strokeStyle = haloFor(haloHex || '#12181b');
      ctx.lineWidth = lw + 3.5;
      ctx.stroke();
    }
    path();
    ctx.strokeStyle = color;
    ctx.lineWidth = lw;
    ctx.stroke();
    ctx.restore();
  }

  /* ================= 图层①：户型图 ================= */
  function renderImage(){
    const ctx = begin(LAYERS.cvImg);
    ctx.clearRect(0, 0, WORLD_W, WORLD_H);
    if(!imgLayer.img) return;
    const dw = imgLayer.img.width * imgLayer.scale;
    const dh = imgLayer.img.height * imgLayer.scale;
    ctx.save();
    ctx.translate(imgLayer.x, imgLayer.y);
    ctx.rotate(imgLayer.rot * Math.PI / 180);
    ctx.drawImage(imgLayer.img, -dw/2, -dh/2, dw, dh);
    ctx.restore();
  }

  /* ================= 图层①b：廿四山尺（金锁维度） =================
     整圆一枚，24 山各 15° 自圆心放射成楔形扇区；同卦三山同色、
     一色从天池边缘贯穿到外缘，连成 45° 大扇。同心圆弧只分「外圈山名
     刻度带／内圈卦名带」，不再做「外圈环带 + 内圈独立扇」。
     圆心默认贴太极点，拖白色天池可独立平移，拖外框金点或用左栏滑块可整尺
     转动对齐房屋朝向；转动只改盘面朝向，廿四山标准分度（0°–345°）不变。
     角度口径沿用工具 cpt() 与附录03：子 0° 在下、卯 90° 在左、
     午 180° 在上、酉 270° 在右——与站内罗盘同口径，零换算。 */
  const GUA_COLORS = {
    '坎':'#2c6a7c', '艮':'#4a7f6b', '震':'#4a6b8a', '巽':'#8a8a52',
    '离':'#a3543a', '坤':'#a67c3d', '兑':'#8a5a6a', '乾':'#6b6180'
  };
  const GUA_DIR = {
    '坎':'正北','艮':'东北','震':'正东','巽':'东南',
    '离':'正南','坤':'西南','兑':'正西','乾':'西北'
  };
  function guaColorOf(g){ return GUA_COLORS[g] || '#2c6a7c'; }
  function shanPt(cx, cy, deg, r){
    const a = deg * Math.PI / 180;
    return { x: cx - r * Math.sin(a), y: cy + r * Math.cos(a) };
  }
  // 环形扇路径：canvas 角度 = 90 + deg，与 shanPt 严格互逆，避免径向连线错位
  function wedgePath(ctx, cx, cy, r0, r1, d0, d1){
    const A0 = (90 + d0) * Math.PI / 180, A1 = (90 + d1) * Math.PI / 180;
    ctx.beginPath();
    ctx.arc(cx, cy, r1, A0, A1, false);
    ctx.arc(cx, cy, r0, A1, A0, true);
    ctx.closePath();
  }
  // 半径分层：天池 / 卦名带 / 山名刻度带
  const RULER_HOLE = 0.20, RULER_GUA = 0.62;
  function rulerBands(){
    const R = ruler.radius;
    return { hole: R * RULER_HOLE, gua: R * RULER_GUA, R: R };
  }
  // 旋转把手：钉在尺子外框「午位」，随整尺一起转；拖它即转动尺子对齐朝向
  function rulerKnobPos(){
    const c = rulerCenter();
    return shanPt(c.x, c.y, rDeg(180), ruler.radius * 0.985);
  }
  function renderRuler(){
    const ctx = begin(LAYERS.cvRuler);
    ctx.clearRect(0, 0, WORLD_W, WORLD_H);
    if(!ruler.on || !SHAN_DATA.shan.length) return;
    const c = rulerCenter(), cx = c.x, cy = c.y;
    const b = rulerBands(), R = b.R, rHole = b.hole, rGua = b.gua;
    const A = ruler.alpha;
    const lineA = Math.min(0.85, A * 1.7 + 0.16);
    const textA = Math.min(1, 0.5 + A * 1.5);   // 山名/卦名有可读性下限，不随透明一起消失
    const holeA = Math.min(0.96, 0.55 + A);     // 天池恒白，太极点始终清楚
    const guaInk = '#1b3a46';                   // 内圈文字用墨青，与九宫墨黑大字分层

    // ① 24 山楔形：自天池边缘放射到外缘，同卦三山同色贯穿
    SHAN_DATA.shan.forEach(function(s){
      const col = guaColorOf(s.g);
      const isSel = (ruler.selType === 'shan' && ruler.selKey === s.n) ||
                    (ruler.selType === 'gua'  && ruler.selKey === s.g);
      wedgePath(ctx, cx, cy, rHole, R, rDeg(s.deg - 7.5), rDeg(s.deg + 7.5));
      ctx.fillStyle = rgba(col, isSel ? Math.min(0.92, A + 0.46) : A);
      ctx.fill();
    });

    // ② 径向分隔：24 条山界（细，仅山名带）＋ 8 条卦界（粗，贯穿全半径）
    ctx.lineWidth = 0.8;
    ctx.strokeStyle = rgba('#12181b', lineA * 0.7);
    SHAN_DATA.shan.forEach(function(s){
      const d = rDeg(s.deg + 7.5);
      const p0 = shanPt(cx, cy, d, rGua), p1 = shanPt(cx, cy, d, R);
      ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.lineTo(p1.x, p1.y); ctx.stroke();
    });
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = rgba('#12181b', lineA);
    Object.keys(SHAN_DATA.gua).forEach(function(g){
      const d = rDeg(SHAN_DATA.gua[g].deg + 22.5);
      const p0 = shanPt(cx, cy, d, rHole), p1 = shanPt(cx, cy, d, R);
      ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.lineTo(p1.x, p1.y); ctx.stroke();
    });

    // ③ 同心圆：外框 / 分带线
    ctx.strokeStyle = rgba('#12181b', lineA);
    ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI*2); ctx.stroke();
    ctx.lineWidth = 0.9;
    ctx.beginPath(); ctx.arc(cx, cy, R * 0.972, 0, Math.PI*2); ctx.stroke();
    ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.arc(cx, cy, rGua, 0, Math.PI*2); ctx.stroke();

    // ④ 天池：白圆 + 十字 + 太极点
    ctx.beginPath(); ctx.arc(cx, cy, rHole, 0, Math.PI*2);
    ctx.fillStyle = rgba('#ffffff', holeA); ctx.fill();
    ctx.strokeStyle = rgba('#12181b', lineA); ctx.lineWidth = 1.8; ctx.stroke();
    ctx.strokeStyle = rgba('#a3543a', Math.min(0.6, lineA * 0.8));
    ctx.lineWidth = 0.9;
    ctx.beginPath();
    ctx.moveTo(cx - rHole*0.82, cy); ctx.lineTo(cx + rHole*0.82, cy);
    ctx.moveTo(cx, cy - rHole*0.82); ctx.lineTo(cx, cy + rHole*0.82);
    ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, cy, 3.2, 0, Math.PI*2);
    ctx.fillStyle = rgba('#a67c3d', Math.min(1, textA + 0.1)); ctx.fill();

    // ④b 编辑辅助：天池四向箭头（可拖）＋ 外框金点（可转），导出时一律不画
    if(!exporting){
      const ink = 'rgba(27,58,70,.85)';
      const ar = rHole * 0.60, head = Math.max(2.6, rHole * 0.085);
      ctx.fillStyle = ink;
      [[0,-1],[0,1],[-1,0],[1,0]].forEach(function(v){
        ctx.save(); ctx.translate(cx, cy); ctx.rotate(Math.atan2(v[1], v[0]));
        ctx.beginPath();
        ctx.moveTo(ar + head, 0);
        ctx.lineTo(ar - head * 0.5, -head * 0.62);
        ctx.lineTo(ar - head * 0.5,  head * 0.62);
        ctx.closePath(); ctx.fill();
        ctx.restore();
      });
      const k = rulerKnobPos(), kd = rDeg(180);
      ctx.strokeStyle = 'rgba(166,124,61,.82)'; ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.arc(cx, cy, R * 0.952, (90 + kd - 11) * Math.PI/180, (90 + kd + 11) * Math.PI/180);
      ctx.stroke();
      ctx.beginPath(); ctx.arc(k.x, k.y, 8.6, 0, Math.PI*2);
      ctx.fillStyle = 'rgba(166,124,61,.96)'; ctx.fill();
      ctx.lineWidth = 2.0; ctx.strokeStyle = '#ffffff'; ctx.stroke();
      ctx.lineWidth = 1.0; ctx.strokeStyle = 'rgba(18,24,27,.55)'; ctx.stroke();
      ctx.beginPath(); ctx.arc(k.x, k.y, 2.5, 0, Math.PI*2);
      ctx.fillStyle = '#ffffff'; ctx.fill();
    }

    // ⑤ 外带：山名 + 度数
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    if(ruler.showName){
      const band = R - rGua;
      SHAN_DATA.shan.forEach(function(s){
        const pn = shanPt(cx, cy, rDeg(s.deg), rGua + band * 0.60);
        ctx.font = '600 14px ' + getFont();
        ctx.fillStyle = rgba('#12181b', textA);
        textHalo(ctx, s.n, pn.x, pn.y, '#12181b');
        const pd = shanPt(cx, cy, rDeg(s.deg), rGua + band * 0.20);
        ctx.font = '500 9px ' + getFont();
        ctx.fillStyle = rgba('#12181b', textA * 0.8);
        textHalo(ctx, s.deg + '°', pd.x, pd.y, '#12181b');
      });
    }
    // ⑥ 内带：方位名 + 卦名 + 爻画
    if(ruler.showRing){
      const gband = rGua - rHole;
      Object.keys(SHAN_DATA.gua).forEach(function(g){
        const gd = SHAN_DATA.gua[g];
        const pdir = shanPt(cx, cy, rDeg(gd.deg), rHole + gband * 0.80);
        ctx.font = '500 10px ' + getFont();
        ctx.fillStyle = rgba(guaInk, textA * 0.9);
        textHalo(ctx, GUA_DIR[g] || '', pdir.x, pdir.y, guaInk);
        const pname = shanPt(cx, cy, rDeg(gd.deg), rHole + gband * 0.52);
        ctx.font = '600 17px ' + getFont();
        ctx.fillStyle = rgba(guaInk, textA);
        textHalo(ctx, g, pname.x, pname.y, guaInk);
        const pyao = shanPt(cx, cy, rDeg(gd.deg), rHole + gband * 0.24);
        drawGua(ctx, g, pyao.x, pyao.y, Math.min(30, gband * 0.26), 5.5, 2.0,
                rgba(guaInk, textA), guaInk);
      });
    }
  }

  /* ================= 图层②：九宫格 ================= */
  function renderGrid(){
    const ctx = begin(LAYERS.cvGrid);
    ctx.clearRect(0, 0, WORLD_W, WORLD_H);
    if(!theme.showGrid) return;
    const v = gridLayer.v, h = gridLayer.h;
    const boxW = v[3] - v[0], boxH = h[3] - h[0];
    const cx = gridLayer.cx, cy = gridLayer.cy;

    // 九宫背景（支持透明）
    if(theme.bgAlpha > 0){
      ctx.fillStyle = rgba(theme.bgColor, theme.bgAlpha);
      ctx.fillRect(cx + v[0], cy + h[0], boxW, boxH);
    }

    // 格线
    ctx.strokeStyle = rgba(theme.lineColor, theme.lineAlpha);
    ctx.lineWidth = 1.4;
    for(let k=0;k<4;k++){
      ctx.beginPath(); ctx.moveTo(cx+v[k], cy+h[0]); ctx.lineTo(cx+v[k], cy+h[3]); ctx.stroke();
    }
    for(let k=0;k<4;k++){
      ctx.beginPath(); ctx.moveTo(cx+v[0], cy+h[k]); ctx.lineTo(cx+v[3], cy+h[k]); ctx.stroke();
    }
    ctx.lineWidth = 2.2;
    ctx.strokeStyle = rgba(theme.lineColor, Math.min(1, theme.lineAlpha + 0.22));
    ctx.strokeRect(cx + v[0], cy + h[0], boxW, boxH);

    // 宫位：卦象 + 卦名 + 磁场
    const colC = [(v[0]+v[1])/2, (v[1]+v[2])/2, (v[2]+v[3])/2].map(function(x){ return cx + x; });
    const rowC = [(h[0]+h[1])/2, (h[1]+h[2])/2, (h[2]+h[3])/2].map(function(y){ return cy + y; });
    const colW = [v[1]-v[0], v[2]-v[1], v[3]-v[2]];
    const rowH = [h[1]-h[0], h[2]-h[1], h[3]-h[2]];
    const byGua = gridLayer.fuwei ? fieldMapFor(gridLayer.fuwei) : null;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    for(let r=0;r<3;r++){
      for(let c=0;c<3;c++){
        const gua = GRID[r][c];
        if(!gua) continue;
        const gx = colC[c], gy = rowC[r];
        const field = byGua ? byGua[gua] : null;
        if(field === '伏位'){
          ctx.fillStyle = 'rgba(166,124,61,.16)';
          ctx.fillRect(gx - colW[c]/2 + 6, gy - rowH[r]/2 + 6, colW[c] - 12, rowH[r] - 12);
        }
        const gw = Math.min(76, colW[c] * 0.42);
        const gp = Math.min(11, rowH[r] * 0.12);
        const guaPaint = rgba(theme.guaColor, theme.guaAlpha);
        const namePaint = rgba(theme.nameColor, theme.nameAlpha);
        if(theme.showGua && theme.showText){
          drawGua(ctx, gua, gx, gy - 2, gw, gp, 2.6, guaPaint, theme.guaColor);
          if(field){
            const fc = IS_GOOD[field] ? '#2c6a7c' : '#a3543a';
            ctx.fillStyle = fc;
            ctx.font = '600 17px ' + getFont();
            textHalo(ctx, field, gx, gy - 34, fc);
          }
          ctx.fillStyle = namePaint;
          ctx.font = '600 20px ' + getFont();
          textHalo(ctx, gua, gx, gy + 34, theme.nameColor);
        } else if(theme.showGua){
          drawGua(ctx, gua, gx, gy, gw, gp, 2.6, guaPaint, theme.guaColor);
        } else if(theme.showText){
          if(field){
            const fc = IS_GOOD[field] ? '#2c6a7c' : '#a3543a';
            ctx.fillStyle = fc;
            ctx.font = '600 17px ' + getFont();
            textHalo(ctx, field, gx, gy - 14, fc);
          }
          ctx.fillStyle = namePaint;
          ctx.font = '600 20px ' + getFont();
          textHalo(ctx, gua, gx, gy + (field ? 14 : 0), theme.nameColor);
        }
      }
    }

    // 方位标注（上南下北）
    const dOff = theme.ruler ? 36 : 18;
    ctx.fillStyle = 'rgba(44,106,124,.9)';
    ctx.font = '600 15px ' + getFont();
    ctx.fillText('南', cx, cy + h[0] - dOff);
    ctx.fillText('北', cx, cy + h[3] + dOff + 2);
    ctx.fillText('东', cx + v[0] - dOff, cy);
    ctx.fillText('西', cx + v[3] + dOff, cy);

    // 拖拽手柄（编辑辅助，导出时不画）
    if(!exporting){
      ctx.fillStyle = 'rgba(44,106,124,.9)';
      const midY = cy + (h[0]+h[3])/2, midX = cx + (v[0]+v[3])/2;
      for(let k=0;k<4;k++){
        ctx.beginPath(); ctx.arc(cx+v[k], midY, 4.5, 0, Math.PI*2); ctx.fill();
        ctx.beginPath(); ctx.arc(midX, cy+h[k], 4.5, 0, Math.PI*2); ctx.fill();
      }
    }

    // 太极点
    ctx.fillStyle = 'rgba(166,124,61,.95)';
    ctx.strokeStyle = 'rgba(166,124,61,.95)';
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(cx, cy, 7, 0, Math.PI*2); ctx.fill(); ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(cx-14, cy); ctx.lineTo(cx+14, cy);
    ctx.moveTo(cx, cy-14); ctx.lineTo(cx, cy+14);
    ctx.stroke();
    ctx.fillStyle = 'rgba(166,124,61,1)';
    ctx.font = '600 14px ' + getFont();
    ctx.fillText('太极', cx, cy + 28);

    drawRuler(ctx);
  }

  /* ================= 标尺刻度 ================= */
  function drawRuler(ctx){
    if(!theme.ruler) return;
    const v = gridLayer.v, h = gridLayer.h;
    const cx = gridLayer.cx, cy = gridLayer.cy;
    const left = cx + v[0], top = cy + h[0];
    const TICK = 9, LBL = 21;

    ctx.save();
    ctx.strokeStyle = rgba('#2c6a7c', .62);
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    for(let k=0;k<4;k++){ ctx.moveTo(cx + v[k], top); ctx.lineTo(cx + v[k], top - TICK); }
    for(let k=0;k<4;k++){ ctx.moveTo(left, cy + h[k]); ctx.lineTo(left - TICK, cy + h[k]); }
    ctx.stroke();

    const colW = [v[1]-v[0], v[2]-v[1], v[3]-v[2]];
    const rowH = [h[1]-h[0], h[2]-h[1], h[3]-h[2]];
    const colLab = ratioLabels(colW), rowLab = ratioLabels(rowH);
    const colC = [(v[0]+v[1])/2, (v[1]+v[2])/2, (v[2]+v[3])/2].map(function(x){ return cx + x; });
    const rowC = [(h[0]+h[1])/2, (h[1]+h[2])/2, (h[2]+h[3])/2].map(function(y){ return cy + y; });

    ctx.fillStyle = rgba('#2c6a7c', .95);
    ctx.font = '600 12px ' + getFont();
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for(let c=0;c<3;c++) ctx.fillText(colLab[c], colC[c], top - LBL);
    for(let r=0;r<3;r++) ctx.fillText(rowLab[r], left - LBL, rowC[r]);
    ctx.restore();
  }

  function fieldMapFor(fuwei){
    const m = FIELD_TABLE[fuwei];
    const byGua = {};
    for(const k in m) byGua[m[k]] = k;
    byGua[fuwei] = '伏位';
    return byGua;
  }

  /* ================= 图层③：拱合多边形 ================= */
  function polyArea(pts){
    let a = 0;
    for(let i=0;i<pts.length;i++){
      const p = pts[i], q = pts[(i+1) % pts.length];
      a += p.x * q.y - q.x * p.y;
    }
    return a / 2;
  }
  function polyCentroid(pts){
    let a = 0, cx = 0, cy = 0;
    for(let i=0;i<pts.length;i++){
      const p = pts[i], q = pts[(i+1) % pts.length];
      const f = p.x * q.y - q.x * p.y;
      a += f; cx += (p.x + q.x) * f; cy += (p.y + q.y) * f;
    }
    a *= 0.5;
    if(Math.abs(a) < 1e-6){
      let sx = 0, sy = 0;
      pts.forEach(function(p){ sx += p.x; sy += p.y; });
      return { x: sx/pts.length, y: sy/pts.length };
    }
    return { x: cx / (6*a), y: cy / (6*a) };
  }
  function pointInPoly(pt, pts){
    let inside = false;
    for(let i=0, j=pts.length-1; i<pts.length; j=i++){
      const xi = pts[i].x, yi = pts[i].y, xj = pts[j].x, yj = pts[j].y;
      if(((yi > pt.y) !== (yj > pt.y)) &&
         (pt.x < (xj - xi) * (pt.y - yi) / (yj - yi) + xi)) inside = !inside;
    }
    return inside;
  }
  function snapPoint(x, y){
    if(!hege.snap) return { x: x, y: y };
    let bx = x, by = y, best = SNAP_TH;
    for(let k=0;k<4;k++){
      const lx = gridLayer.cx + gridLayer.v[k];
      if(Math.abs(x - lx) < best){ best = Math.abs(x - lx); bx = lx; }
    }
    best = SNAP_TH;
    for(let k=0;k<4;k++){
      const ly = gridLayer.cy + gridLayer.h[k];
      if(Math.abs(y - ly) < best){ best = Math.abs(y - ly); by = ly; }
    }
    return { x: bx, y: by };
  }
  function findPoly(id){
    for(let i=0;i<hege.polys.length;i++){ if(hege.polys[i].id === id) return hege.polys[i]; }
    return null;
  }
  function addPoly(name){
    hege.seq++;
    const id = 'hg' + hege.seq;
    const color = POLY_COLORS[(hege.seq - 1) % POLY_COLORS.length];
    const poly = { id: id, name: name || ('区域 ' + hege.seq), color: color, alpha: 0.28, pts: [] };
    hege.polys.push(poly);
    return poly;
  }
  function removePoly(id){
    hege.polys = hege.polys.filter(function(p){ return p.id !== id; });
    if(hege.selId === id) hege.selId = null;
    renderHege(); renderPolyList(); renderHegeInfo();
  }

  function renderHege(){
    const ctx = begin(LAYERS.cvHege);
    ctx.clearRect(0, 0, WORLD_W, WORLD_H);
    if(!hege.visible) return;

    hege.polys.forEach(function(poly){
      if(poly.pts.length < 3) return;
      if(hege.draft && hege.draft.poly.id === poly.id) return;  // 绘制中的先不落成实体
      const sel = (poly.id === hege.selId) && !exporting;
      ctx.save();
      ctx.beginPath();
      poly.pts.forEach(function(q, i){ i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); });
      ctx.closePath();
      ctx.fillStyle = rgba(poly.color, poly.alpha);
      ctx.fill();
      ctx.strokeStyle = sel ? '#a3543a' : rgba(poly.color, .95);
      ctx.lineWidth = sel ? 3.6 : 2.8;
      ctx.stroke();
      ctx.restore();

      if(hege.showLabel && poly.name){
        const c = polyCentroid(poly.pts);
        ctx.save();
        ctx.font = '600 17px ' + getFont();
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        const tw = ctx.measureText(poly.name).width;
        const padX = 11, boxH = 26;
        ctx.beginPath();
        if(ctx.roundRect){
          ctx.roundRect(c.x - tw/2 - padX, c.y - boxH/2, tw + padX*2, boxH, 13);
        } else {
          ctx.rect(c.x - tw/2 - padX, c.y - boxH/2, tw + padX*2, boxH);
        }
        ctx.fillStyle = 'rgba(255,255,255,.88)';
        ctx.fill();
        ctx.strokeStyle = rgba(poly.color, .95);
        ctx.lineWidth = 1.8;
        ctx.stroke();
        ctx.fillStyle = '#12181b';
        ctx.fillText(poly.name, c.x, c.y + 1);
        ctx.restore();
      }

      if(sel){
        ctx.save();
        poly.pts.forEach(function(q){
          ctx.beginPath(); ctx.arc(q.x, q.y, 5.5, 0, Math.PI*2);
          ctx.fillStyle = '#fff'; ctx.fill();
          ctx.strokeStyle = '#a3543a'; ctx.lineWidth = 2.2; ctx.stroke();
        });
        ctx.restore();
      }
    });

    // 正在绘制的草稿
    if(hege.draft){
      const pts = hege.draft.pts;
      ctx.save();
      if(pts.length){
        ctx.strokeStyle = '#a3543a';
        ctx.lineWidth = 1.8;
        ctx.setLineDash([7,5]);
        ctx.beginPath();
        pts.forEach(function(q, i){ i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); });
        if(hege.draft.preview) ctx.lineTo(hege.draft.preview.x, hege.draft.preview.y);
        ctx.stroke();
        ctx.setLineDash([]);
        pts.forEach(function(q, i){
          ctx.beginPath(); ctx.arc(q.x, q.y, i === 0 ? 7 : 5, 0, Math.PI*2);
          ctx.fillStyle = i === 0 ? '#a3543a' : '#fff';
          ctx.fill();
          ctx.strokeStyle = '#a3543a'; ctx.lineWidth = 2; ctx.stroke();
        });
      }
      ctx.restore();
    }
  }

  function renderAll(){ renderImage(); renderRuler(); renderGrid(); renderHege(); renderAxis(); }

  /* ================= 渲染左栏区域列表 ================= */
  function visiblePolys(){
    return hege.polys.filter(function(p){
      return !(hege.draft && hege.draft.poly.id === p.id);
    });
  }
  function renderPolyList(){
    const box = document.getElementById('polyList');
    const list = visiblePolys();
    box.innerHTML = '';
    if(!list.length){
      box.innerHTML = '<div class="empty">尚未添加拱合区。</div>';
      return;
    }
    list.forEach(function(poly){
      const row = document.createElement('div');
      row.className = 'poly-item' + (poly.id === hege.selId ? ' on' : '');
      row.innerHTML =
        '<div class="pi-top">' +
          '<input type="color" class="pi-color" value="' + poly.color + '">' +
          '<input type="text" class="pi-name" value="' + escapeAttr(poly.name) + '" placeholder="区域名称">' +
          '<button class="pi-del" title="删除该区域">×</button>' +
        '</div>' +
        '<div class="pi-bot"><span>透明</span>' +
          '<input type="range" class="pi-alpha" min="5" max="90" value="' + Math.round(poly.alpha * 100) + '">' +
          '<span class="pi-pct">' + Math.round(poly.alpha * 100) + '%</span>' +
        '</div>';
      row.addEventListener('mousedown', function(e){
        if(e.target && e.target.classList.contains('pi-del')) return;
        hege.selId = poly.id;
        const items = box.querySelectorAll('.poly-item');
        for(let i=0;i<items.length;i++) items[i].classList.remove('on');
        row.classList.add('on');
        renderHege();
      });
      row.querySelector('.pi-color').addEventListener('input', function(e){
        poly.color = e.target.value;
        renderHege(); renderHegeInfo();
      });
      row.querySelector('.pi-name').addEventListener('input', function(e){
        poly.name = e.target.value;
        renderHege(); renderHegeInfo();
      });
      row.querySelector('.pi-alpha').addEventListener('input', function(e){
        poly.alpha = (+e.target.value) / 100;
        row.querySelector('.pi-pct').textContent = e.target.value + '%';
        renderHege();
      });
      row.querySelector('.pi-del').addEventListener('click', function(){ removePoly(poly.id); });
      box.appendChild(row);
    });
  }

  /* ================= 渲染右栏信息 ================= */
  function renderPanel(){
    const g = dirDev(imgLayer.rot), dev = Math.abs(g.dev);
    const near = (((g.idx * 45) - 180) % 360 + 360) % 360;   // 最近方位对应的图纸角度
    document.getElementById('pInput').textContent = imgLayer.rot + '°';
    document.getElementById('pSnap').textContent = near + '°（朝' + g.name + '）';
    document.getElementById('pOri').textContent = facingText(imgLayer.rot) +
      (dev < 0.5 ? ('（正' + g.name + '）') :
       '（偏' + DIR8[(g.idx + (g.dev > 0 ? 1 : 7)) % 8] + ' ' + dev.toFixed(0) + '°）');

    const fuArea = document.getElementById('fuArea');
    const list = document.getElementById('fieldList');
    list.innerHTML = '';
    if(!gridLayer.fuwei){
      fuArea.style.display = 'block';
      renderHegeInfo(); renderYingqi();
      return;
    }
    fuArea.style.display = 'none';
    FIELD_ORDER.forEach(function(field){
      let gua = field === '伏位' ? gridLayer.fuwei : FIELD_TABLE[gridLayer.fuwei][field];
      if(!gua) return;
      const good = IS_GOOD[field];
      const row = document.createElement('div');
      row.className = 'field-row ' + (field === '伏位' ? 'fu' : (good ? 'ji' : 'xiong'));
      row.innerHTML = '<span class="g">' + gua + '</span><span>' + field + '</span>' +
        '<span class="nm">' + (good ? '吉' : '凶') + '</span>';
      list.appendChild(row);
    });

    renderHegeInfo(); renderYingqi();
  }
  function renderHegeInfo(){
    const box = document.getElementById('hegeInfo');
    const list = visiblePolys();
    box.innerHTML = '';
    if(!list.length){
      box.innerHTML = '<div class="empty">尚无拱合区。</div>';
      return;
    }
    const total = Math.abs((gridLayer.v[3] - gridLayer.v[0]) * (gridLayer.h[3] - gridLayer.h[0]));
    list.forEach(function(poly){
      const area = Math.abs(polyArea(poly.pts));
      const pct = total > 0 ? Math.round(area / total * 100) : 0;
      const row = document.createElement('div');
      row.className = 'field-row';
      row.style.borderLeftColor = poly.color;
      row.innerHTML = '<span class="sw" style="background:' + poly.color + '"></span>' +
        '<span class="tx">' + escapeAttr(poly.name || '未命名') + '</span>' +
        '<span class="nm">' + pct + '%</span>';
      row.addEventListener('click', function(){
        hege.selId = poly.id;
        renderHege(); renderPolyList();
      });
      box.appendChild(row);
    });
  }

  /* ================= 渲染右栏：应期推导（按关系分类） ================= */
  function yqModeOn(m){ return !!yingqi.modes[m.key]; }
  function renderYingqi(){
    const box = document.getElementById('yqInfo');
    box.innerHTML = '';
    const anyOn = YQ_MODES.some(yqModeOn);

    const head = document.createElement('div');
    head.className = 'empty';
    head.style.margin = '0 0 8px';
    head.textContent = anyOn
      ? '按关系分类展开，各类互不混列。'
      : '尚未勾选推导方式。在左栏勾选「对冲 / 三合 / 六合」（可多选），这里会按关系分类展开。';
    box.appendChild(head);

    YQ_MODES.forEach(function(m){
      const on = yqModeOn(m);
      const blk = document.createElement('div');
      blk.className = 'yq-block' + (on ? '' : ' off');

      const h = document.createElement('div');
      h.className = 'yq-head';
      h.innerHTML = '<span class="dot" style="background:' + m.color + '"></span>' + m.name +
        '<span class="tag">' + (on ? m.groups.length + ' 组' : '未勾选') + '</span>';
      blk.appendChild(h);

      const note = document.createElement('div');
      note.className = 'yq-note';
      note.textContent = m.note;
      blk.appendChild(note);

      if(on && yingqi.showStructure){
        const chips = document.createElement('div');
        chips.className = 'yq-chips';
        m.groups.forEach(function(g){
          const c = document.createElement('span');
          c.className = 'yq-chip';
          c.style.borderLeftColor = m.color;
          c.innerHTML = '<b>' + g.t + '</b>' + (g.i ? '<i>' + g.i + '</i>' : '');
          chips.appendChild(c);
        });
        blk.appendChild(chips);
      }

      if(on){
        const res = document.createElement('div');
        res.className = 'yq-res';
        const list = (yingqi.results && yingqi.results[m.key]) || null;
        if(list && list.length){
          list.forEach(function(it){
            const row = document.createElement('div');
            row.className = 'yq-row';
            row.innerHTML = '<b>' + escapeAttr(it.title) + '</b>' +
              (it.detail ? '　' + escapeAttr(it.detail) : '');
            res.appendChild(row);
          });
        } else {
          res.textContent = yingqi.ran
            ? '本类暂无应期结果。'
            : '本类关系结构如下。';
        }
        blk.appendChild(res);
      }

      box.appendChild(blk);
    });
  }

  /* ================= 步骤切换 ================= */
  let activeStep = 1;
  function setStep(n){
    activeStep = n;
    if(hege.draft && n !== 4) cancelDraft();
    // 九宫格划分这一步必须看得见格子，进入即补上；其余步骤尊重用户显隐选择
    if(n === 3 && !theme.showGrid) syncGrid(true);
    const steps = document.querySelectorAll('.step');
    for(let i=0;i<steps.length;i++){
      steps[i].classList.toggle('on', +steps[i].dataset.step === n);
    }
    const panes = document.querySelectorAll('.stepbody section');
    for(let i=0;i<panes.length;i++){
      panes[i].hidden = (+panes[i].dataset.pane !== n);
    }
    document.getElementById('stepTip').innerHTML = '当前：<b>' + STEP_NAME[n] + '</b>';
    LAYERS.cvGrid.cv.style.pointerEvents = (n === 3) ? 'auto' : 'none';
    LAYERS.cvHege.cv.style.pointerEvents = (n === 4) ? 'auto' : 'none';
    LAYERS.cvGrid.cv.style.cursor = (n === 3) ? 'crosshair' : 'default';
    LAYERS.cvHege.cv.style.cursor = (n === 4) ? 'crosshair' : 'default';
    const rShow = document.getElementById('rulerShowChk');
    if(rShow) rShow.checked = ruler.on;
    // 罗盘与中轴线都是浮在画布上的量具，跨步骤常驻，不随步骤切换显隐；
    // 但只有第②步把中轴线图层开放给指针，免得挡住后续步骤的拖动编辑。
    updateAxisPointer();
    if(n === 5) revealYq();
  }
  // 右栏「论断分析」在折叠线以下时，切到 2.3.3 自动滚到可见处
  function revealYq(){
    const box = document.getElementById('yqInfo');
    const side = box.parentElement;
    if(!side) return;
    const r = box.getBoundingClientRect(), sr = side.getBoundingClientRect();
    if(r.top >= sr.top - 2 && r.bottom <= sr.bottom + 2) return;   // 已完整可见就不动
    side.scrollTop += (r.top - sr.top) - 40;
  }

  /* ================= 廿四山尺：开关 / 命中 / 论断 ================= */
  // 铺满户型但不越出世界边界：取外接半径与「尺子圆心到四边最小距」的较小者
  function fitRulerRadius(){
    const hw = Math.max(Math.abs(gridLayer.v[0]), Math.abs(gridLayer.v[3]));
    const hh = Math.max(Math.abs(gridLayer.h[0]), Math.abs(gridLayer.h[3]));
    const c = rulerCenter();
    const room = Math.min(c.x, WORLD_W - c.x, c.y, WORLD_H - c.y) - 8;
    ruler.radius = Math.max(120, Math.min(Math.hypot(hw, hh) * 1.02, room));
  }
  // 整尺转动：只改盘面朝向，廿四山标准分度与九宫数据都不动
  function setRulerRot(v){
    ruler.rot = norm360(v);
    const deg = Math.round(ruler.rot) % 360;
    const sl = document.getElementById('rulerRot'), out = document.getElementById('rulerRotOut');
    if(sl) sl.value = deg;
    if(out) out.textContent = deg + '°';
    renderRuler();
  }
  // 归位：圆心回太极点、朝向回零、重算铺满半径
  function resetRuler(){
    ruler.dx = 0; ruler.dy = 0; ruler.rot = 0;
    const sl = document.getElementById('rulerRot'), out = document.getElementById('rulerRotOut');
    if(sl) sl.value = 0;
    if(out) out.textContent = '0°';
    fitRulerRadius();
    renderRuler();
  }
  function setRuler(on){
    ruler.on = on;
    document.getElementById('rulerCtl').hidden = !on;
    document.getElementById('rulerInfoWrap').hidden = !on;
    const btn = document.getElementById('rulerBtn');
    btn.textContent = on ? '− 收起廿四山尺' : '＋ 廿四山尺（金锁维度）';
    btn.classList.toggle('on', on);
    const show = document.getElementById('rulerShowChk');
    if(show) show.checked = on;
    if(on){
      fitRulerRadius();
    } else {
      ruler.sel = null; ruler.selType = null; ruler.selKey = null; renderShanInfo();
    }
    renderRuler();
  }
  document.getElementById('rulerBtn').addEventListener('click', function(){ setRuler(!ruler.on); });
  document.getElementById('rulerAlpha').addEventListener('input', function(e){
    ruler.alpha = (+e.target.value) / 100;
    document.getElementById('rulerAlphaOut').textContent = e.target.value + '%';
    renderRuler();
  });
  document.getElementById('rulerName').addEventListener('change', function(e){
    ruler.showName = e.target.checked; renderRuler();
  });
  document.getElementById('rulerRing').addEventListener('change', function(e){
    ruler.showRing = e.target.checked; renderRuler();
  });
  document.getElementById('rulerCenterBtn').addEventListener('click', function(){
    fitRulerRadius(); renderRuler();
  });
  document.getElementById('rulerRot').addEventListener('input', function(e){
    setRulerRot(+e.target.value);
  });
  document.getElementById('rulerResetBtn').addEventListener('click', function(){
    resetRuler();
  });
  // 屏幕坐标 -> 山/卦命中：圆心用尺子自己的圆心，屏幕角先减 rot 回到盘上分度。
  // 外带（山名刻度带）点山，内带（卦名带）点卦；点卦时该卦三山同色一并高亮。
  function hitRuler(px, py){
    if(!ruler.on) return null;
    const c = rulerCenter();
    const dx = px - c.x, dy = py - c.y;
    const dist = Math.hypot(dx, dy);
    const b = rulerBands();
    if(dist > b.R + 6 || dist < b.hole) return null;
    let deg = norm360(Math.atan2(-dx, dy) * 180 / Math.PI - ruler.rot);
    if(dist >= b.gua){
      let best = null, bestD = 99;
      SHAN_DATA.shan.forEach(function(s){
        const d = Math.abs(delta360(deg, s.deg));
        if(d < bestD){ bestD = d; best = s; }
      });
      return bestD <= 7.5 ? { type:'shan', key:best.n, data:best } : null;
    }
    let bg = null, bd = 99;
    Object.keys(SHAN_DATA.gua).forEach(function(g){
      const d = Math.abs(delta360(deg, SHAN_DATA.gua[g].deg));
      if(d < bd){ bd = d; bg = g; }
    });
    return bd <= 22.5 ? { type:'gua', key:bg, data:SHAN_DATA.gua[bg] } : null;
  }
  function renderShanInfo(){
    const box = document.getElementById('shanInfo');
    if(!box) return;
    if(!ruler.sel){
      box.className = 'empty';
      box.textContent = '点尺上任意扇形——外圈点山、内圈点卦，这里读见水／见砂论断。';
      return;
    }
    box.className = '';
    if(ruler.selType === 'shan'){
      const s = ruler.sel;
      const gd = SHAN_DATA.gua[s.g] || null;
      const status = s.ok ? '已成篇' : '暂未开讲';
      box.innerHTML =
        '<div class="rk-head"><b>' + s.n + '山</b><span class="rk-tag">' + s.g + '卦 · ' + s.wx + '</span></div>' +
        '<div class="kv"><span>度数区间</span><span>' + s.range + '</span></div>' +
        '<div class="kv"><span>状态</span><span>' + status + '</span></div>' +
        '<div class="rk-brief">' + s.brief + '</div>' +
        (gd && gd.ok ?
          '<div class="rk-sub">本卦（' + s.g + '卦）总断 · 山级细断见本山详情</div>' +
          '<div class="rk-dim"><span>见水</span>' + gd.w + '</div>' +
          '<div class="rk-dim"><span>见砂</span>' + gd.s + '</div>'
          : '') +
        (s.ok ? '<a class="rk-link" href="' + s.href + '" target="_blank" rel="noopener">查看本山详情　→</a>'
              : '<div class="rk-muted">这一轮课尚未讲到本山，暂未开讲。</div>');
    } else {
      const g = ruler.sel;
      const gk = ruler.selKey;
      const names = SHAN_DATA.shan.filter(function(s){ return s.g === gk; }).map(function(s){ return s.n; }).join('·');
      const status = g.ok ? '已成篇' : '暂未开讲';
      box.innerHTML =
        '<div class="rk-head"><b>' + gk + '卦</b><span class="rk-tag">' + names + '</span></div>' +
        '<div class="kv"><span>状态</span><span>' + status + '</span></div>' +
        '<div class="rk-brief">' + g.lead + '</div>' +
        (g.ok ?
          '<div class="rk-dim"><span>见水</span>' + g.w + '</div>' +
          '<div class="rk-dim"><span>见砂</span>' + g.s + '</div>' +
          '<a class="rk-link" href="' + g.href + '" target="_blank" rel="noopener">查看本卦详情　→</a>'
          : '<div class="rk-muted">离卦这一轮课尚未讲到，暂未开讲。</div>');
    }
  }

  /* ================= 九宫层交互 ================= */
  let drag = null;
  let rDrag = null;   // 廿四山尺：move（拖天池平移）／rot（拖外框金点旋转）
  // 命中层在步骤③是 cvGrid（setStep 把它开放给指针），其它步骤又可能是
  // cvImg / cvHege / cvOverlay，鼠标形态两处都要写，否则看不到反馈。
  function setStageCursor(cur){
    LAYERS.cvImg.cv.style.cursor = cur;
    LAYERS.cvGrid.cv.style.cursor = cur;
  }
  // 监听绑在共同父容器 #stage：所有 canvas 的点击都会冒泡上来。
  // 若直接绑 cvImg，上层 canvas 会把事件吃掉，点扇区／拖格线全无反应。
  // 罗盘等浮层不是 canvas，过滤掉，避免点量具误触发尺子选中。
  stageEl.addEventListener('mousedown', function(e){
    // 九宫拖拽在 2.3.1，拱合在 2.3.2；廿四山尺在 2.4.1–2.4.3 也可点选与拖动
    if(activeStep !== 3 && activeStep !== 4 && activeStep < 7) return;
    if(e.target !== stageEl && e.target.tagName !== 'CANVAS') return;
    const p = getPos(e);
    // 尺子优先：金点转动 / 天池平移 / 扇区点选，三种都不让九宫拖拽接手
    if(ruler.on){
      const c = rulerCenter(), b = rulerBands(), k = rulerKnobPos();
      const dist = Math.hypot(p.x - c.x, p.y - c.y);
      if(!exporting && Math.hypot(p.x - k.x, p.y - k.y) < grabPx(15)){
        rDrag = { type:'rot' }; setStageCursor('grabbing');
        e.preventDefault(); return;
      }
      if(dist <= b.hole + grabPx(4)){
        rDrag = { type:'move', ox: p.x - c.x, oy: p.y - c.y };
        setStageCursor('grabbing');
        e.preventDefault(); return;
      }
      const hit = hitRuler(p.x, p.y);
      if(hit){
        ruler.sel = hit.data; ruler.selType = hit.type; ruler.selKey = hit.key;
        renderRuler(); renderShanInfo();
        return;
      }
    }
    if(activeStep !== 3) return;   // 其余步骤不碰九宫格数据
    const hd = hitHandles(p.x, p.y);
    if(hd){ drag = { type: hd.type, idx: hd.idx, moved: false }; setStageCursor('grabbing'); }
    else { drag = { type:'pending', gua: hitGong(p.x, p.y), moved: false }; }
  });
  window.addEventListener('mousemove', function(e){
    if(activeStep !== 3 && activeStep !== 4 && activeStep < 7) return;
    const p = getPos(e);
    if(rDrag){
      const c = rulerCenter();
      if(rDrag.type === 'move'){
        // 保持按下点相对圆心的位置，避免一按就跳；圆心限制在世界画布内
        const nx = Math.max(0, Math.min(WORLD_W, p.x - rDrag.ox));
        const ny = Math.max(0, Math.min(WORLD_H, p.y - rDrag.oy));
        ruler.dx = nx - gridLayer.cx; ruler.dy = ny - gridLayer.cy;
        renderRuler();
      } else {
        // 金点钉在盘上 180°（午位），鼠标屏幕角 = 180 + rot
        const a = Math.atan2(-(p.x - c.x), p.y - c.y) * 180 / Math.PI;
        setRulerRot(a - 180);
      }
      return;
    }
    if(activeStep !== 3) return;   // 非九宫步骤不给格子手柄反馈
    if(drag){
      if(drag.type === 'v'){
        gridLayer.v[drag.idx] = p.x - gridLayer.cx; drag.moved = true; renderGrid(); renderRuler();
      } else if(drag.type === 'h'){
        gridLayer.h[drag.idx] = p.y - gridLayer.cy; drag.moved = true; renderGrid(); renderRuler();
      } else if(drag.type === 'center'){
        gridLayer.cx = p.x; gridLayer.cy = p.y;
        drag.moved = true; renderGrid(); renderRuler();
      }
      return;
    }
    const hd = hitHandles(p.x, p.y);
    const gcur = hd ? 'grab' : (hitGong(p.x, p.y) ? 'pointer' : 'crosshair');
    if(ruler.on){
      const c = rulerCenter(), b = rulerBands(), k = rulerKnobPos();
      const d = Math.hypot(p.x - c.x, p.y - c.y);
      let cur = gcur;
      if(!exporting && Math.hypot(p.x - k.x, p.y - k.y) < grabPx(15)) cur = 'grab';
      else if(d <= b.hole + grabPx(4)) cur = 'move';
      else if(hitRuler(p.x, p.y)) cur = 'pointer';
      setStageCursor(cur);
    } else {
      setStageCursor(gcur);
    }
  });
  window.addEventListener('mouseup', function(){
    if(rDrag){
      rDrag = null;
      setStageCursor('default');
      return;   // 尺子平移/转动不触碰九宫数据，也不触发 autoGrow
    }
    if(!drag) return;
    if(drag.type === 'pending' && drag.gua && !drag.moved){
      gridLayer.fuwei = drag.gua; renderGrid(); renderPanel();
    }
    const moved = drag.moved;
    drag = null;
    setStageCursor((activeStep === 3) ? 'crosshair' : 'default');
    if(moved) autoGrow();
  });

  /* ================= 拱合层交互 ================= */
  const hegeCv = LAYERS.cvHege.cv;
  function closeDraft(){
    if(!hege.draft) return;
    const poly = hege.draft.poly;
    if(hege.draft.pts.length < 3){
      // 顶点不足三个，丢弃这个未成形的区域
      hege.polys = hege.polys.filter(function(p){ return p.id !== poly.id; });
      if(hege.selId === poly.id) hege.selId = null;
    }
    hege.draft = null;
    renderHege(); renderPolyList(); renderHegeInfo();
    updateDrawBtn();
  }
  function cancelDraft(){
    if(!hege.draft) return;
    const id = hege.draft.poly.id;
    hege.polys = hege.polys.filter(function(p){ return p.id !== id; });
    if(hege.selId === id) hege.selId = null;
    hege.draft = null;
    renderHege(); renderPolyList(); renderHegeInfo(); updateDrawBtn();
  }
  function updateDrawBtn(){
    const b = document.getElementById('addPolyBtn');
    if(hege.draft){ b.textContent = '取消绘制'; b.classList.add('on'); }
    else { b.textContent = '+ 新增拱合区'; b.classList.remove('on'); }
  }
  hegeCv.addEventListener('mousedown', function(e){
    if(activeStep !== 4 || !hege.visible) return;
    const p = getPos(e);

    if(hege.draft){
      const pts = hege.draft.pts;
      if(e.detail >= 2){ closeDraft(); return; }
      if(pts.length >= 3){
        const f = pts[0];
        if(Math.hypot(p.x - f.x, p.y - f.y) < 16){ closeDraft(); return; }
      }
      const sp = snapPoint(p.x, p.y);
      pts.push(clampToWorld(sp.x, sp.y));
      hege.draft.poly.pts = pts;
      hege.draft.preview = null;
      renderHege();
      return;
    }

    // 已有多边形：先顶点、后整体
    const sel = findPoly(hege.selId);
    if(sel){
      for(let i=0;i<sel.pts.length;i++){
        const q = sel.pts[i];
        if(Math.hypot(p.x - q.x, p.y - q.y) < VGRAB){
          hege.drag = { mode:'vertex', id:sel.id, idx:i };
          return;
        }
      }
    }
    for(let i=hege.polys.length-1;i>=0;i--){
      const poly = hege.polys[i];
      if(poly.pts.length >= 3 && pointInPoly(p, poly.pts)){
        hege.selId = poly.id;
        hege.drag = {
          mode:'move', id:poly.id, start:p,
          orig: poly.pts.map(function(q){ return { x:q.x, y:q.y }; })
        };
        renderHege(); renderPolyList();
        return;
      }
    }
    hege.selId = null;
    renderHege(); renderPolyList();
  });
  window.addEventListener('mousemove', function(e){
    if(activeStep !== 4 || !hege.visible) return;
    const p = getPos(e);
    if(hege.draft){
      if(hege.draft.pts.length){
        const sp = snapPoint(p.x, p.y);
        hege.draft.preview = clampToWorld(sp.x, sp.y);
        renderHege();
      }
      return;
    }
    if(hege.drag){
      const poly = findPoly(hege.drag.id);
      if(!poly) return;
      if(hege.drag.mode === 'vertex'){
        const sp = snapPoint(p.x, p.y);
        poly.pts[hege.drag.idx] = clampToWorld(sp.x, sp.y);
      } else {
        let dx = p.x - hege.drag.start.x, dy = p.y - hege.drag.start.y;
        // 整体平移时把整块限制在画布内（拱合层不驱动世界扩张，避免牵动其他图层）
        const ob = bboxOf(hege.drag.orig);
        dx = Math.min(WORLD_W - 3 - ob.x2, Math.max(3 - ob.x1, dx));
        dy = Math.min(WORLD_H - 3 - ob.y2, Math.max(3 - ob.y1, dy));
        poly.pts = hege.drag.orig.map(function(q){ return { x:q.x + dx, y:q.y + dy }; });
      }
      renderHege(); renderHegeInfo();
      return;
    }
    // 光标反馈（仅在画布范围内）
    if(p.x < 0 || p.x > WORLD_W || p.y < 0 || p.y > WORLD_H){
      hegeCv.style.cursor = 'default';
      return;
    }
    const sel = findPoly(hege.selId);
    let cur = 'crosshair';
    if(sel){
      for(let i=0;i<sel.pts.length;i++){
        const q = sel.pts[i];
        if(Math.hypot(p.x - q.x, p.y - q.y) < VGRAB){ cur = 'grab'; break; }
      }
    }
    if(cur === 'crosshair'){
      for(let i=hege.polys.length-1;i>=0;i--){
        const poly = hege.polys[i];
        if(poly.pts.length >= 3 && pointInPoly(p, poly.pts)){ cur = 'move'; break; }
      }
    }
    hegeCv.style.cursor = cur;
  });
  window.addEventListener('mouseup', function(){
    // 拱合层拖动结束不重排世界：拖九宫格才动世界，拖拱合区只动它自己
    if(hege.drag){ hege.drag = null; renderHegeInfo(); }
  });
  window.addEventListener('keydown', function(e){
    const tag = (e.target && e.target.tagName) || '';
    if(tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    // 画布缩放：+ / -（或 = / _）逐档，0 回到适配画布
    if(e.key === '+' || e.key === '='){ e.preventDefault(); stepZoom(1); return; }
    if(e.key === '-' || e.key === '_'){ e.preventDefault(); stepZoom(-1); return; }
    if(e.key === '0'){ e.preventDefault(); fitStage(); return; }
    if(e.key === 'Escape'){
      if(hege.draft){ cancelDraft(); }
      else if(hege.selId){ hege.selId = null; renderHege(); renderPolyList(); }
    }
    if((e.key === 'Delete' || e.key === 'Backspace') && hege.selId && activeStep === 4){
      e.preventDefault();
      removePoly(hege.selId);
    }
  });

  /* ================= 朝向：只旋转户型图层 ================= */
  function setTheta(v){
    const prevRot = imgLayer.rot;
    v = Math.max(0, Math.min(360, Math.round(v || 0)));
    imgLayer.rot = v;
    // 中轴线的「角度」是参照系（0°＝正南北），永远不跟着图纸转；
    // 但轴心若锚在户型上（自动识别／回户型中心设的），要跟着图纸绕图心一起转，
    // 否则转一下图纸，十字就跟户型中心错开了。
    if(axis.on && axis.pinned && imgLayer.img && v !== prevRot){
      const dd = (v - prevRot) * Math.PI / 180, ca = Math.cos(dd), sa = Math.sin(dd);
      const ex = axis.x - imgLayer.x, ey = axis.y - imgLayer.y;
      axis.x = imgLayer.x + ex * ca - ey * sa;
      axis.y = imgLayer.y + ex * sa + ey * ca;
    }
    document.getElementById('thetaInput').value = v;
    document.getElementById('thetaRange').value = v;
    document.getElementById('thetaOut').textContent = thetaReadout(v);
    markDirBtn(v);
    renderImage(); renderPanel();
    renderAxis(); axisReadout();
    // 旋转只改图纸本身；若图纸转出画布边界，让画布向外扩张容纳。
    // autoGrow(true)＝扩张时保留当前缩放：图纸在屏幕上的大小不变，只是可滚动范围变大。
    // autoGrow 只扩张世界并整体重排居中，九宫格的数据与阵型不会变。
    autoGrow(true);
  }
  document.getElementById('thetaInput').addEventListener('input', function(e){
    setTheta(parseInt(e.target.value, 10));
  });
  document.getElementById('thetaRange').addEventListener('input', function(e){
    setTheta(parseInt(e.target.value, 10));
  });
  document.getElementById('dirGrid').addEventListener('click', function(e){
    const b = e.target.closest('.dir');
    if(b) setTheta(parseInt(b.dataset.rot, 10));
  });

  /* ================= 方位罗盘（辅助量具） =================
     纯 SVG 浮层：不参与 canvas 合层、不进导出图片，添加／移除都不影响其它步骤。
     方位沿用站内约定「上南下北、左东右西」，与九宫格的方位标注、八卦宫位同一套。
     刻度自正北（画布正下方）起顺时针 0–360°：1° 细分，5°/10°/30° 分级，
     四正加粗、四隅金色标记，内圈八卦环与九宫格逐宫对位。 */
  const compass = { on:false, size:0, custom:false, alpha:.85, color:'#12181b', tick:'#2c6a7c', x:0, y:0, corner:true };
  const C_C = 200;                     // SVG 坐标中心（viewBox 400×400）
  const C_GOLD = '#a67c3d';
  const C_RED = '#a3543a';             // 四隅区间高亮色
  const C_CORNER_HALF = 7.5;           // 四隅角判定幅度：以 45/135/225/315 为中心 ±7.5°
  // 从正北（画布正下方）起顺时针 d 度 -> SVG 坐标
  function cpt(d, r){
    const a = d * Math.PI / 180;
    return { x: C_C - r * Math.sin(a), y: C_C + r * Math.cos(a) };
  }
  // 四正：北在下、东在左、南在上、西在右（上南下北）
  const C_CARD = [
    { d:  0, name:'北', gua:'坎' }, { d: 90, name:'东', gua:'震' },
    { d:180, name:'南', gua:'离' }, { d:270, name:'西', gua:'兑' }
  ];
  // 四隅：左下东北、左上东南、右上西南、右下西北
  const C_CORNER = [
    { d: 45, name:'东北', gua:'艮' }, { d:135, name:'东南', gua:'巽' },
    { d:225, name:'西南', gua:'坤' }, { d:315, name:'西北', gua:'乾' }
  ];
  function buildCompass(){
    const hex = compass.color, tk = compass.tick;
    const P = [];
    function L(d1, r1, d2, r2, stroke, w, o, dash){
      const a = cpt(d1, r1), b = cpt(d2, r2);
      P.push('<line x1="' + a.x.toFixed(2) + '" y1="' + a.y.toFixed(2) +
             '" x2="' + b.x.toFixed(2) + '" y2="' + b.y.toFixed(2) +
             '" stroke="' + stroke + '" stroke-width="' + w + '" opacity="' + o + '"' +
             (dash ? ' stroke-dasharray="' + dash + '"' : '') + ' stroke-linecap="round"/>');
    }
    function T(t, x, y, size, fill, o, weight, halo){
      P.push('<text x="' + x.toFixed(2) + '" y="' + y.toFixed(2) + '" font-size="' + size +
             '" font-family="Songti SC,Noto Serif SC,SimSun,serif"' +
             ' fill="' + fill + '" opacity="' + o + '" text-anchor="middle" dominant-baseline="central"' +
             (weight ? ' font-weight="' + weight + '"' : '') +
             (halo ? ' paint-order="stroke" stroke="' + halo + '" stroke-width="3" stroke-linejoin="round"' : '') +
             '>' + t + '</text>');
    }
    // 四隅区间高亮（最底层）：45°／135°／225°／315° 各 ±7.5°，红色扇环便于目视识别
    if(compass.corner){
      C_CORNER.forEach(function(c){
        const d1 = c.d - C_CORNER_HALF, d2 = c.d + C_CORNER_HALF;
        const a1 = cpt(d1, 188), a2 = cpt(d2, 188), b2 = cpt(d2, 126), b1 = cpt(d1, 126);
        P.push('<path d="M' + a1.x.toFixed(2) + ' ' + a1.y.toFixed(2) +
               ' A188 188 0 0 1 ' + a2.x.toFixed(2) + ' ' + a2.y.toFixed(2) +
               ' L' + b2.x.toFixed(2) + ' ' + b2.y.toFixed(2) +
               ' A126 126 0 0 0 ' + b1.x.toFixed(2) + ' ' + b1.y.toFixed(2) + ' Z" fill="' + C_RED + '" opacity=".17"/>');
        P.push('<path d="M' + a1.x.toFixed(2) + ' ' + a1.y.toFixed(2) +
               ' A188 188 0 0 1 ' + a2.x.toFixed(2) + ' ' + a2.y.toFixed(2) +
               '" fill="none" stroke="' + C_RED + '" stroke-width="4" opacity=".9"/>');
        L(d1, 188, d1, 126, C_RED, 1, .6, '3 4');
        L(d2, 188, d2, 126, C_RED, 1, .6, '3 4');
        const pm = cpt(c.d, 168);
        T('\u00b17.5\u00b0', pm.x, pm.y, 7.5, C_RED, .95, 700, '#ffffff');
      });
    }
    P.push('<circle cx="200" cy="200" r="194" fill="none" stroke="' + tk + '" stroke-width="1.2" opacity=".5"/>');
    // 刻度：1° / 5° / 10° / 30° 四级
    for(let d = 0; d < 360; d++){
      if(d % 30 === 0)       L(d, 190, d, 166, hex, 2,   .95);
      else if(d % 10 === 0)  L(d, 190, d, 174, hex, 1.3, .72);
      else if(d % 5 === 0)   L(d, 190, d, 180, tk,  1,   .5);
      else                   L(d, 190, d, 185, tk,  .7,  .26);
    }
    for(let d = 0; d < 360; d += 30){
      const p = cpt(d, 152);
      T(String(d), p.x, p.y, 9.5, hex, .92, 600);
    }
    P.push('<circle cx="200" cy="200" r="162" fill="none" stroke="' + tk + '" stroke-width=".8" opacity=".3"/>');
    // 四正：虚线 + 大字（白描边，压在深色底图上也能读）
    C_CARD.forEach(function(c){
      L(c.d, 190, c.d, 118, hex, 1.1, .45, '5 6');
      const p = cpt(c.d, 134);
      T(c.name, p.x, p.y, 21, hex, 1, 700, '#ffffff');
    });
    // 四隅：金色标记 + 小字
    C_CORNER.forEach(function(c){
      L(c.d, 190, c.d, 154, C_GOLD, 2.6, .92);
      const p = cpt(c.d, 137);
      T(c.name, p.x, p.y, 11, C_GOLD, .95, 600, '#ffffff');
    });
    // 八卦环：与九宫格逐宫对位
    P.push('<circle cx="200" cy="200" r="112" fill="none" stroke="' + hex + '" stroke-width=".8" opacity=".28"/>');
    P.push('<circle cx="200" cy="200" r="70" fill="none" stroke="' + hex + '" stroke-width=".8" opacity=".28"/>');
    C_CARD.concat(C_CORNER).forEach(function(c){
      const p = cpt(c.d, 91);
      T(c.gua, p.x, p.y, 16, hex, .85, 600);
    });
    // 中心：天池十字 + 说明
    L(0, 14, 180, 14, hex, 1.1, .7);
    L(90, 14, 270, 14, hex, 1.1, .7);
    P.push('<circle cx="200" cy="200" r="3" fill="' + hex + '" opacity=".9"/>');
    T('上南下北', 200, 176, 8.5, hex, .55, 600);
    T('自北起顺时针', 200, 224, 8.5, hex, .55, 600);
    document.getElementById('cSvg').innerHTML = P.join('');
  }

  const compassEl = document.getElementById('compass');
  function wrapBox(){ return document.getElementById('canvasWrap'); }
  // 罗盘相对 #stage 左上角的实际 CSS 像素偏移（用屏幕矩形量，任何滚动位置都准）
  function compassStagePx(){
    const cr = compassEl.getBoundingClientRect(), sr = stageEl.getBoundingClientRect();
    return { x: cr.left - sr.left, y: cr.top - sr.top };
  }
  // 画布现在可滚动：罗盘挂在滚动内容上，活动范围按「内容区」算（不小于可视区）
  function contentBox(){
    const w = wrapBox();
    return {
      w: Math.max(w.clientWidth,  stageEl.offsetLeft + stageEl.offsetWidth  + 18),
      h: Math.max(w.clientHeight, stageEl.offsetTop  + stageEl.offsetHeight + 18)
    };
  }
  function clampCompass(){
    const b = contentBox();
    compass.x = Math.min(Math.max(0, b.w - compass.size), Math.max(0, compass.x));
    compass.y = Math.min(Math.max(0, b.h - compass.size), Math.max(0, compass.y));
  }
  function compassPlace(){
    compassEl.style.left = compass.x + 'px';
    compassEl.style.top = compass.y + 'px';
  }
  function centerCompass(){
    const w = wrapBox();
    compass.x = Math.round(w.scrollLeft + (w.clientWidth  - compass.size) / 2);
    compass.y = Math.round(w.scrollTop  + (w.clientHeight - compass.size) / 2);
    clampCompass(); compassPlace();
  }
  // 默认尺寸按当前画布容器算；用户手动调过（粗）就不再覆盖
  function defaultCompassSize(){
    const w = wrapBox();
    const m = Math.min(w.clientWidth || 822, w.clientHeight || 421);
    return Math.max(200, Math.min(520, Math.round(m * 0.72)));
  }
  function ensureCompassSize(force){
    if(compass.size > 0 && !force) return;
    compass.size = defaultCompassSize();
    document.getElementById('cSize').value = compass.size;
  }
  function compassRender(){
    ensureCompassSize();
    compassEl.classList.toggle('hidden', !compass.on);
    compassEl.style.width = compass.size + 'px';
    compassEl.style.height = compass.size + 'px';
    compassEl.style.opacity = compass.alpha;
    document.getElementById('compassBtn').textContent = compass.on ? '移除罗盘' : '添加罗盘';
    document.getElementById('compassBtn').classList.toggle('on', compass.on);
    document.getElementById('compassCtl').hidden = !compass.on;
    document.getElementById('cSizeOut').textContent = compass.size;
    document.getElementById('cAlphaOut').textContent = Math.round(compass.alpha * 100) + '%';
    buildCompass();
  }
  function setCompassSize(n){
    n = Math.max(180, Math.min(860, Math.round(n)));
    compass.custom = true;
    const cx = compass.x + compass.size / 2, cy = compass.y + compass.size / 2;
    compass.size = n;
    compass.x = Math.round(cx - n / 2); compass.y = Math.round(cy - n / 2);
    document.getElementById('cSize').value = n;
    clampCompass(); compassPlace(); compassRender();
  }
  document.getElementById('compassBtn').addEventListener('click', function(){
    compass.on = !compass.on;
    // 每次添加都按当前画布容器重算默认尺寸；手动调过大小则保留用户的
    if(compass.on){ ensureCompassSize(!compass.custom); centerCompass(); }
    compassRender();
  });
  document.getElementById('cClose').addEventListener('click', function(){
    compass.on = false; compassRender();
  });
  document.getElementById('cCenterBtn').addEventListener('click', function(){
    centerCompass();
  });
  document.getElementById('cSize').addEventListener('input', function(e){
    setCompassSize(parseInt(e.target.value, 10));
  });
  document.getElementById('cAlpha').addEventListener('input', function(e){
    compass.alpha = (+e.target.value) / 100;
    compassEl.style.opacity = compass.alpha;
    document.getElementById('cAlphaOut').textContent = e.target.value + '%';
  });
  document.getElementById('cColor').addEventListener('input', function(e){
    compass.color = e.target.value; buildCompass();
  });
  document.getElementById('cTick').addEventListener('input', function(e){
    compass.tick = e.target.value; buildCompass();
  });
  document.getElementById('cCorner').addEventListener('change', function(e){
    compass.corner = e.target.checked; buildCompass();
  });
  // 拖动
  let cDrag = null;
  compassEl.addEventListener('pointerdown', function(e){
    if(e.target.id === 'cClose') return;
    const w = wrapBox(), r = w.getBoundingClientRect();
    cDrag = { dx: e.clientX - r.left + w.scrollLeft - compass.x,
              dy: e.clientY - r.top  + w.scrollTop  - compass.y };
    compassEl.classList.add('dragging');
    // 合成事件下可能没有活跃指针，捕获失败不影响拖动
    try { if(compassEl.setPointerCapture) compassEl.setPointerCapture(e.pointerId); } catch(err){}
    e.preventDefault();
  });
  compassEl.addEventListener('pointermove', function(e){
    if(!cDrag) return;
    const w = wrapBox(), r = w.getBoundingClientRect();
    compass.x = e.clientX - r.left + w.scrollLeft - cDrag.dx;
    compass.y = e.clientY - r.top  + w.scrollTop  - cDrag.dy;
    clampCompass(); compassPlace();
  });
  function endCDrag(){ cDrag = null; compassEl.classList.remove('dragging'); }
  compassEl.addEventListener('pointerup', endCDrag);
  compassEl.addEventListener('pointercancel', endCDrag);
  // 滚轮缩放
  compassEl.addEventListener('wheel', function(e){
    if(!compass.on || e.ctrlKey || e.metaKey) return;   // ⌘/Ctrl+滚轮让给画布缩放
    e.preventDefault();
    setCompassSize(compass.size + (e.deltaY > 0 ? -40 : 40));
  }, { passive:false });
  function resetCompass(){
    compass.on = false; compass.size = 0; compass.custom = false; compass.alpha = .85;
    compass.color = '#12181b'; compass.tick = '#2c6a7c'; compass.corner = true;
    document.getElementById('cCorner').checked = true;
    document.getElementById('cSize').value = 360;
    document.getElementById('cAlpha').value = 85;
    document.getElementById('cColor').value = '#12181b';
    document.getElementById('cTick').value = '#2c6a7c';
    compassRender();
  }

  /* ================= 中轴线（辅助量具） =================
     一条穿过「户型正中心」的十字：两条互相垂直的线，可整体旋转、可拖动中心，
     线端按「户型在该方向上的半长 ×(1+延长比例)」伸出边缘 20%–50%。
     与罗盘同级，都是辅助量具：不写回任何数据、跨步骤常驻、显示时随画布一起合进导出图。
     角度是「参照系」角度：0° ＝ 正南北（对齐罗盘四正），转图纸不会带着它转。 */
  const AX_GOLD = '#a67c3d';
  const axis = {
    on:false, x:WORLD_W/2, y:WORLD_H/2, deg:0,
    width:2, color:'#a3543a', alpha:.9, ext:30, dash:true,
    pinned:true,        // 轴心是否锚在户型上（跟随图纸旋转）
    mainImgDeg:null,    // 自动识别出的户型主轴角（图片像素坐标系，y 轴向下）
    mainConf:0          // 识别置信度：0 表示主轴方向不可信
  };
  const AX_DEF = { deg:0, width:2, color:'#a3543a', alpha:.9, ext:30, dash:true };

  function norm360(d){ return ((d % 360) + 360) % 360; }
  // a 相对 b 的偏角，归一到 [-45, 45)：十字是 90° 周期，所以按 90 取模
  function angDiff(a, b){
    let d = (a - b) % 90;
    if(d < -45) d += 90;
    if(d >= 45) d -= 90;
    return d;
  }
  // 像素阈值 -> 世界单位：让手柄的抓取范围在任何缩放下都是 ~px 个屏幕像素
  function grabPx(px){ return px / Math.max(VIEW.scale, 0.05); }

  // 射线从 (px,py) 沿 (ux,uy) 与半宽高 (hw,hh) 的轴对齐矩形求交（在矩形自身坐标系里算）
  function rayBox(px, py, ux, uy, hw, hh){
    let tExit = Infinity, tEnter = -Infinity, hit = true;
    if(Math.abs(ux) > 1e-9){
      const a = ( hw - px) / ux, b = (-hw - px) / ux;
      tExit = Math.min(tExit, Math.max(a, b));
      tEnter = Math.max(tEnter, Math.min(a, b));
    } else if(Math.abs(px) > hw) hit = false;
    if(Math.abs(uy) > 1e-9){
      const a = ( hh - py) / uy, b = (-hh - py) / uy;
      tExit = Math.min(tExit, Math.max(a, b));
      tEnter = Math.max(tEnter, Math.min(a, b));
    } else if(Math.abs(py) > hh) hit = false;
    return { enter:tEnter, exit:tExit, hit: hit && tExit >= tEnter };
  }
  // 沿 uDeg 方向量一次：s0→s1 是落在户型内的实线段，s1→end 是伸出边缘的虚线延长段
  function axisGeom(uDeg){
    const a = uDeg * Math.PI / 180, ux = Math.cos(a), uy = Math.sin(a);
    const im = imgLayer.img;
    const hw = im ? im.width  * imgLayer.scale / 2 : (gridLayer.v[3] - gridLayer.v[0]) / 2;
    const hh = im ? im.height * imgLayer.scale / 2 : (gridLayer.h[3] - gridLayer.h[0]) / 2;
    let px, py, vx, vy;
    if(im){
      const r = imgLayer.rot * Math.PI / 180, ca = Math.cos(r), sa = Math.sin(r);
      const dx = axis.x - imgLayer.x, dy = axis.y - imgLayer.y;
      px =  dx * ca + dy * sa;   py = -dx * sa + dy * ca;
      vx =  ux * ca + uy * sa;   vy = -ux * sa + uy * ca;
    } else {
      px = axis.x - gridLayer.cx; py = axis.y - gridLayer.cy;
      vx = ux; vy = uy;
    }
    const t = rayBox(px, py, vx, vy, hw, hh);
    const fb = Math.max(40, Math.hypot(hw, hh));
    let s0 = 0, s1 = 0;
    if(t.hit){ s0 = Math.max(0, t.enter); s1 = Math.max(0, t.exit); }
    if(!(s1 > 2)) s1 = Math.min(fb * 0.35, 90);   // 轴心被拖到户型外：只留一小段实线
    if(s0 > s1) s0 = s1;
    const end = Math.min(6000, Math.max(s1 + 30, s1 * (1 + axis.ext / 100)));
    return { s0:s0, s1:s1, end:end };
  }
  // 四个方向（deg、deg+90 各两端）的端点
  function axisEnds(){
    return [0, 90, 180, 270].map(function(k){
      const d = axis.deg + k, a = d * Math.PI / 180, g = axisGeom(d);
      return { x: axis.x + Math.cos(a) * g.end, y: axis.y + Math.sin(a) * g.end, g:g, d:d };
    });
  }
  // 旋转手柄：主线正方向、离中心固定屏幕距离处（默认 52px），太靠近线端就往回收
  function knobPos(){
    const a = axis.deg * Math.PI / 180, g = axisGeom(axis.deg);
    const t = Math.min(grabPx(52), Math.max(24, g.end * 0.94));
    return { x: axis.x + Math.cos(a) * t, y: axis.y + Math.sin(a) * t };
  }
  // 户型主轴在世界坐标下的角度（0–180 即可，十字是 90° 周期）
  function mainAxisWorld(){
    if(axis.mainImgDeg === null) return null;
    return norm360(axis.mainImgDeg + imgLayer.rot) % 180;
  }
  function renderAxis(){
    const ctx = begin(LAYERS.cvOverlay);
    ctx.clearRect(0, 0, WORLD_W, WORLD_H);
    if(!axis.on) return;
    const col = axis.color, sc = Math.max(VIEW.scale, 0.05);
    ctx.save();
    ctx.lineCap = 'round';
    axisEnds().forEach(function(e){
      const a = e.d * Math.PI / 180, ux = Math.cos(a), uy = Math.sin(a), g = e.g;
      // 户型内：实线
      ctx.setLineDash([]);
      ctx.strokeStyle = rgba(col, axis.alpha);
      ctx.lineWidth = axis.width;
      ctx.beginPath();
      ctx.moveTo(axis.x + ux * g.s0, axis.y + uy * g.s0);
      ctx.lineTo(axis.x + ux * g.s1, axis.y + uy * g.s1);
      ctx.stroke();
      // 伸出边缘的一段：虚线（延长参考段），一眼分得清哪段是户型内
      if(g.end > g.s1 + 1){
        ctx.strokeStyle = rgba(col, axis.dash ? axis.alpha * 0.66 : axis.alpha);
        ctx.lineWidth = axis.dash ? Math.max(1, axis.width * 0.8) : axis.width;
        ctx.setLineDash(axis.dash ? [axis.width * 4.5, axis.width * 3.2] : []);
        ctx.beginPath();
        ctx.moveTo(axis.x + ux * g.s1, axis.y + uy * g.s1);
        ctx.lineTo(axis.x + ux * g.end, axis.y + uy * g.end);
        ctx.stroke();
      }
    });
    ctx.setLineDash([]);
    // 中心十字（和罗盘天池对齐就能直接比朝向）
    const cs = Math.max(2.5, axis.width * 1.6);
    ctx.strokeStyle = rgba(col, Math.min(1, axis.alpha + .1));
    ctx.lineWidth = Math.max(1.1, axis.width * 0.85);
    ctx.beginPath();
    ctx.moveTo(axis.x - cs, axis.y); ctx.lineTo(axis.x + cs, axis.y);
    ctx.moveTo(axis.x, axis.y - cs); ctx.lineTo(axis.x, axis.y + cs);
    ctx.stroke();
    // 主轴与轴线的夹角：金色虚线弧 + 读数
    const mw = mainAxisWorld();
    if(mw !== null){
      const d = angDiff(mw, axis.deg);
      if(Math.abs(d) > 0.35){
        const a0 = axis.deg * Math.PI / 180, dd = d * Math.PI / 180;
        const R = Math.min(grabPx(58), Math.max(grabPx(30), axisGeom(axis.deg).s1 * 0.42));
        ctx.strokeStyle = rgba(AX_GOLD, .95);
        ctx.lineWidth = 1.6 / sc;
        ctx.setLineDash([5 / sc, 4 / sc]);
        ctx.beginPath();
        ctx.arc(axis.x, axis.y, R, a0, a0 + dd, dd < 0);
        ctx.stroke();
        ctx.setLineDash([]);
        const am = a0 + dd / 2;
        ctx.font = '600 ' + (12 / sc) + 'px ' + getFont();
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillStyle = rgba(AX_GOLD, 1);
        textHalo(ctx, (d > 0 ? '+' : '') + d.toFixed(1) + '°',
                 axis.x + Math.cos(am) * (R + 18 / sc),
                 axis.y + Math.sin(am) * (R + 18 / sc), AX_GOLD);
      }
    }
    // 手柄只在编辑时画，不进导出；尺寸按屏幕像素算，缩放后一样好抓
    if(!exporting){
      const hr = 5.5 / sc, k = knobPos();
      ctx.beginPath(); ctx.arc(axis.x, axis.y, hr * 1.5, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(255,255,255,.94)'; ctx.fill();
      ctx.strokeStyle = rgba(col, 1); ctx.lineWidth = 1.6 / sc; ctx.stroke();
      ctx.beginPath(); ctx.arc(k.x, k.y, hr, 0, Math.PI * 2);
      ctx.fillStyle = rgba(AX_GOLD, .95); ctx.fill();
      ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 1.5 / sc; ctx.stroke();
    }
    ctx.restore();
  }

  /* ---- 图片像素 <-> 世界坐标（与 imgCorners / renderImage 同一套变换） ---- */
  function imageToWorld(px, py){
    const im = imgLayer.img;
    const lx = (px - im.width / 2) * imgLayer.scale, ly = (py - im.height / 2) * imgLayer.scale;
    const a = imgLayer.rot * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
    return { x: imgLayer.x + lx * ca - ly * sa, y: imgLayer.y + lx * sa + ly * ca };
  }

  /* ---- 自动识别：算内容包围盒中心 + 主轴初值 ----
     只给初值。位图识别对尺寸标注、水印、缺角异形都不免疫，落地就是「拖一下微调」。
     做法：① 缩到长边 ~620px，从四角取背景色；② 逐行逐列数「非背景像素」，
     取内容最长的一段连续区间（零散的尺寸标注、水印会被断开在外）；
     ③ 区间内掩膜像素的二阶矩方向即主轴初值。 */
  function detectPlan(){
    const im = imgLayer.img;
    if(!im) return null;
    const MAXS = 620;
    const k = Math.min(1, MAXS / Math.max(im.width, im.height));
    const aw = Math.max(12, Math.round(im.width * k)), ah = Math.max(12, Math.round(im.height * k));
    const cv = document.createElement('canvas');
    cv.width = aw; cv.height = ah;
    const g = cv.getContext('2d');
    g.drawImage(im, 0, 0, aw, ah);
    let d;
    try{ d = g.getImageData(0, 0, aw, ah).data; }catch(err){ return null; }
    // 背景色：四角各取 7×7 的中位数像素，再取四者中偏亮的一档（白纸／浅灰底都认）
    const corner = [];
    [[0,0],[aw-7,0],[0,ah-7],[aw-7,ah-7]].forEach(function(c){
      const arr = [];
      for(let y=0;y<7;y++) for(let x=0;x<7;x++){
        const X = Math.min(aw-1, Math.max(0, c[0]+x)), Y = Math.min(ah-1, Math.max(0, c[1]+y));
        const i = (Y*aw + X)*4;
        arr.push([d[i], d[i+1], d[i+2], d[i]+d[i+1]+d[i+2]]);
      }
      arr.sort(function(p,q){ return p[3] - q[3]; });
      corner.push(arr[Math.floor(arr.length/2)]);
    });
    const bg = [0,1,2].map(function(i){
      const v = corner.map(function(c){ return c[i]; }).sort(function(a,b){ return a-b; });
      return v[v.length - 1];
    });
    const TH = 30;
    const mask = new Uint8Array(aw * ah);
    let total = 0;
    for(let y=0;y<ah;y++){
      for(let x=0;x<aw;x++){
        const i = (y*aw + x)*4;
        const dr = d[i]-bg[0], dg = d[i+1]-bg[1], db = d[i+2]-bg[2];
        if(dr*dr + dg*dg + db*db > TH*TH){ mask[y*aw + x] = 1; total++; }
      }
    }
    if(total < 40) return null;
    // 抗干扰的关键：只认「最大的连通块」＝户型本体。
    // 尺寸标注线、轴线编号、水印、内部孤立隔墙都是各自独立的小块，这一步全部剔掉；
    // 否则户型一转、纵向跨度变大，尺寸线就会落进区间里把主轴带成 0°（实测 45° 会算成 0°）。
    const lab = new Int32Array(aw * ah), stk = new Int32Array(aw * ah);
    let cur = 0, big = null;
    for(let s0 = 0; s0 < mask.length; s0++){
      if(!mask[s0] || lab[s0]) continue;
      cur++;
      let sp = 0; stk[sp++] = s0; lab[s0] = cur;
      let cnt = 0, bx1 = 1e9, by1 = 1e9, bx2 = -1, by2 = -1;
      while(sp > 0){
        const q = stk[--sp], qx = q % aw, qy = (q / aw) | 0;
        cnt++;
        if(qx < bx1) bx1 = qx; if(qx > bx2) bx2 = qx;
        if(qy < by1) by1 = qy; if(qy > by2) by2 = qy;
        for(let dy2 = -1; dy2 <= 1; dy2++){
          const ny = qy + dy2;
          if(ny < 0 || ny >= ah) continue;
          for(let dx2 = -1; dx2 <= 1; dx2++){
            const nx = qx + dx2;
            if(nx < 0 || nx >= aw) continue;
            const q2 = ny * aw + nx;
            if(mask[q2] && !lab[q2]){ lab[q2] = cur; stk[sp++] = q2; }
          }
        }
      }
      if(!big || cnt > big.cnt) big = { id:cur, cnt:cnt };
    }
    // 只有明显一大块时才做这个筛选；碎片化（墙线被抗锯齿打断）就退回全掩膜
    if(big && big.cnt >= total * 0.35){
      for(let i = 0; i < mask.length; i++) if(mask[i] && lab[i] !== big.id) mask[i] = 0;
    }
    const rows = new Float32Array(ah), cols = new Float32Array(aw);
    const rowL = new Int32Array(ah).fill(-1), rowR = new Int32Array(ah).fill(-1);
    const colT = new Int32Array(aw).fill(-1), colB = new Int32Array(aw).fill(-1);
    let n = 0;
    for(let y=0;y<ah;y++){
      for(let x=0;x<aw;x++){
        if(!mask[y*aw + x]) continue;
        rows[y]++; cols[x]++; n++;
        if(rowL[y] < 0) rowL[y] = x;
        rowR[y] = x;
        if(colT[x] < 0) colT[x] = y;
        colB[x] = y;
      }
    }
    if(n < 40) return null;
    // 取最长的一段连续区间；整幅内容太散时退回「去掉两端 2% 密度」的稳健区间
    function span(den, total, cross){
      const th = Math.max(3, cross * 0.005);
      let best = null, st = -1;
      for(let i=0;i<=total;i++){
        const on = i < total && den[i] >= th;
        if(on && st < 0) st = i;
        if(!on && st >= 0){
          if(!best || (i - 1 - st) > (best[1] - best[0])) best = [st, i - 1];
          st = -1;
        }
      }
      if(best && (best[1] - best[0] + 1) >= total * 0.12) return best;
      const lim = n * 0.02;
      let acc = 0, a = -1, b = -1;
      for(let i=0;i<total;i++){
        acc += den[i];
        if(a < 0 && acc >= lim) a = i;
        if(acc >= n - lim){ b = i; break; }
      }
      if(a < 0 || b < 0) return [0, total - 1];
      return [a, b];
    }
    const rs = span(rows, ah, aw), cs = span(cols, aw, ah);
    const px = (cs[0] + cs[1] + 1) / 2 / k;    // 回到原图像素坐标
    const py = (rs[0] + rs[1] + 1) / 2 / k;
    // 主轴：只用「轮廓点」求二阶矩方向——每行最左/最右、每列最上/最下。
    // 用全部掩膜像素会被户型内部的隔墙带偏（实测偏 1.5°），轮廓点则只反映外形。
    // 关键：极值点本身也必须落在另一轴的区间内。否则「户型上方的尺寸线」与
    // 「右下角的水印」会以全局极值的身份混进来，把主轴带偏 10° 量级。
    const cp = [];
    for(let y=rs[0];y<=rs[1];y++){
      if(rowL[y] >= cs[0] && rowR[y] <= cs[1]){ cp.push(rowL[y], y, rowR[y], y); }
    }
    for(let x=cs[0];x<=cs[1];x++){
      if(colT[x] >= 0 && colT[x] >= rs[0] && colB[x] <= rs[1]){ cp.push(x, colT[x], x, colB[x]); }
    }
    let deg = null, conf = 0;
    if(cp.length >= 120){
      const hull = convexHull(cp);
      if(hull.length >= 3){
        let best = null;
        // 0.25° 一档扫 0–90°，取外接矩形面积最小的方向
        for(let a = 0; a < 90; a += 0.25){
          const t = a * Math.PI / 180, ct = Math.cos(t), stn = Math.sin(t);
          let u1 = 1e9, u2 = -1e9, v1 = 1e9, v2 = -1e9;
          for(let i = 0; i < hull.length; i++){
            const u =  hull[i][0] * ct + hull[i][1] * stn;
            const v = -hull[i][0] * stn + hull[i][1] * ct;
            if(u < u1) u1 = u; if(u > u2) u2 = u;
            if(v < v1) v1 = v; if(v > v2) v2 = v;
          }
          const area = (u2 - u1) * (v2 - v1);
          if(!best || area < best.area) best = { area:area, deg:a, w:u2 - u1, h:v2 - v1 };
        }
        if(best){
          deg = best.deg;
          const lo = Math.min(best.w, best.h), hi = Math.max(best.w, best.h);
          conf = hi > 0 ? (hi - lo) / hi : 0;   // 长宽越悬殊，方向越可信
        }
      }
    }
    axis.mainImgDeg = deg;
    axis.mainConf = conf;
    return { x:px, y:py };
  }

  // 凸包（Andrew 单调链）：入参是扁平的 [x0,y0,x1,y1,...]
  function convexHull(flat){
    const p = [];
    for(let i=0;i<flat.length;i+=2) p.push([flat[i], flat[i+1]]);
    p.sort(function(a,b){ return a[0]-b[0] || a[1]-b[1]; });
    function cross(o,a,b){ return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0]); }
    function half(pts){
      const st = [];
      for(let i=0;i<pts.length;i++){
        while(st.length >= 2 && cross(st[st.length-2], st[st.length-1], pts[i]) <= 0) st.pop();
        st.push(pts[i]);
      }
      return st;
    }
    const low = half(p.slice()), up = half(p.slice().reverse());
    low.pop(); up.pop();
    return low.concat(up);
  }

  /* ---- 中轴线读数与 UI ---- */
  function axisReadout(note){
    const wrap = document.getElementById('axisInfoWrap');
    if(wrap) wrap.hidden = !axis.on;
    const out = document.getElementById('axisOut');
    const mw = axis.on ? mainAxisWorld() : null;
    const d  = mw === null ? null : angDiff(mw, axis.deg);
    if(axis.on){
      const dd = document.getElementById('axDegV'), mm = document.getElementById('axMainV'), df = document.getElementById('axDiffV');
      if(dd) dd.textContent = axis.deg + '°';
      if(mm) mm.textContent = mw === null ? '—' : (Math.round(mw * 10) / 10) + '°';
      if(df) df.textContent = d === null ? '—'
        : (Math.abs(d) < 0.35 ? '0°（已对齐）' : (d > 0 ? '+' : '') + d.toFixed(1) + '°');
    }
    if(out){
      out.textContent = '轴线 ' + axis.deg + '°';
      if(d !== null) out.textContent += ' · 图纸相对轴线 ' + (Math.abs(d) < 0.35 ? '0°（已对齐）'
        : (d > 0 ? '+' : '') + d.toFixed(1) + '°');
      if(note) out.textContent += ' · ' + note;
    }
  }
  function setAxisDeg(v){
    axis.deg = norm360(Math.round(v || 0));
    const a = document.getElementById('axisDeg'), b = document.getElementById('axisRange');
    if(a) a.value = axis.deg;
    if(b) b.value = axis.deg;
    axisReadout();
  }
  function updateAxisPointer(){
    const cv = LAYERS.cvOverlay.cv;
    // 只有第②步、且中轴线已添加时才接管指针，免得挡住第③④步的编辑
    cv.style.pointerEvents = (axis.on && activeStep === 2) ? 'auto' : 'none';
    cv.style.cursor = 'default';
  }
  function axisRender(){
    const ctl = document.getElementById('axisCtl');
    if(ctl) ctl.hidden = !axis.on;
    const btn = document.getElementById('axisBtn');
    if(btn){
      btn.textContent = axis.on ? '移除中轴线' : '添加中轴线';
      btn.classList.toggle('on', axis.on);
    }
    const wo = document.getElementById('axisWOut'), ao = document.getElementById('axisAlphaOut'), eo = document.getElementById('axisExtOut');
    if(wo) wo.textContent = axis.width;
    if(ao) ao.textContent = Math.round(axis.alpha * 100) + '%';
    if(eo) eo.textContent = axis.ext + '%';
    setAxisDeg(axis.deg);
    updateAxisPointer();
    renderAxis();
    axisReadout();
  }
  function resetAxis(){
    axis.on = false;
    axis.x = WORLD_W / 2; axis.y = WORLD_H / 2;
    axis.deg = AX_DEF.deg; axis.width = AX_DEF.width; axis.color = AX_DEF.color;
    axis.alpha = AX_DEF.alpha; axis.ext = AX_DEF.ext; axis.dash = AX_DEF.dash;
    axis.pinned = true; axis.mainImgDeg = null; axis.mainConf = 0;
    const set = function(id, v){ const el = document.getElementById(id); if(el) el.value = v; };
    set('axisDeg', 0); set('axisRange', 0); set('axisW', 2);
    set('axisColor', '#a3543a'); set('axisAlpha', 90); set('axisExt', 30);
    const ck = document.getElementById('axisDash'); if(ck) ck.checked = true;
    axisRender();
  }
  // 自动识别：只给初值（静默模式下失败不弹窗，添加轴线时用）
  function axisAuto(silent){
    if(!imgLayer.img){
      if(!silent) alert('请先上传户型图，再使用自动识别。');
      return false;
    }
    const p = detectPlan();
    if(!p){
      if(!silent) alert('这张图读不出可用内容（可能是外链图片或纯色底），请手动拖动中轴线。');
      return false;
    }
    const w = imageToWorld(p.x, p.y);
    axis.x = w.x; axis.y = w.y; axis.pinned = true;
    renderAxis(); axisReadout(); autoGrow(true);
    if(!silent) axisReadout('已按内容包围盒重新识别');
    return true;
  }
  // 回户型中心：图纸几何中心（比像素算法稳），无图时退到九宫格中心
  function axisCenterHome(silent){
    if(imgLayer.img){ axis.x = imgLayer.x; axis.y = imgLayer.y; }
    else { axis.x = gridLayer.cx; axis.y = gridLayer.cy; }
    axis.pinned = true;
    renderAxis(); axisReadout(); autoGrow(true);
    if(!silent) axisReadout('已回到户型中心');
  }
  // 一键归正：把图纸转到与轴线平行（取最小修正量，不改变坐向的量级）
  function axisSnapPlan(){
    if(axis.mainImgDeg === null){
      alert('还没有识别出户型主轴——请先点「自动识别」，再一键归正。');
      return;
    }
    const d = angDiff(mainAxisWorld(), axis.deg);
    if(Math.abs(d) < 0.05){ axisReadout('图纸已与轴线对齐'); return; }
    setTheta(norm360(imgLayer.rot - d));
    axisReadout('已归正 ' + Math.abs(Math.round(d * 10) / 10) + '°');
  }

  document.getElementById('axisBtn').addEventListener('click', function(){
    axis.on = !axis.on;
    if(axis.on){
      // 添加时先给个位置：有图就自动识别，没图就落九宫格中心
      if(imgLayer.img){ if(!axisAuto(true)) axisCenterHome(true); }
      else axisCenterHome(true);
    }
    axisRender();
  });
  document.getElementById('axisDeg').addEventListener('input', function(e){
    setAxisDeg(parseInt(e.target.value, 10) || 0); renderAxis();
  });
  document.getElementById('axisRange').addEventListener('input', function(e){
    setAxisDeg(parseInt(e.target.value, 10) || 0); renderAxis();
  });
  document.getElementById('axisDegM').addEventListener('click', function(){ setAxisDeg(axis.deg - 1); renderAxis(); });
  document.getElementById('axisDegP').addEventListener('click', function(){ setAxisDeg(axis.deg + 1); renderAxis(); });
  document.getElementById('axisW').addEventListener('input', function(e){
    axis.width = Math.max(1, Math.min(10, +e.target.value));
    document.getElementById('axisWOut').textContent = axis.width;
    renderAxis();
  });
  document.getElementById('axisColor').addEventListener('input', function(e){
    axis.color = e.target.value; renderAxis();
  });
  document.getElementById('axisAlpha').addEventListener('input', function(e){
    axis.alpha = (+e.target.value) / 100;
    document.getElementById('axisAlphaOut').textContent = e.target.value + '%';
    renderAxis();
  });
  document.getElementById('axisExt').addEventListener('input', function(e){
    axis.ext = parseInt(e.target.value, 10);
    document.getElementById('axisExtOut').textContent = axis.ext + '%';
    renderAxis(); autoGrow(true);
  });
  document.getElementById('axisDash').addEventListener('change', function(e){
    axis.dash = e.target.checked; renderAxis();
  });
  document.getElementById('axisAutoBtn').addEventListener('click', function(){ axisAuto(false); });
  document.getElementById('axisCenterBtn').addEventListener('click', function(){ axisCenterHome(false); });
  document.getElementById('axisSnapBtn').addEventListener('click', function(){ axisSnapPlan(); });
  document.getElementById('axisResetBtn').addEventListener('click', function(){ resetAxis(); });

  // 拖动：中心点移动、金色圆点旋转
  const axisCv = LAYERS.cvOverlay.cv;
  let aDrag = null;
  axisCv.addEventListener('mousedown', function(e){
    if(!axis.on || activeStep !== 2) return;
    const p = getPos(e), gp = grabPx(13), k = knobPos();
    if(Math.hypot(p.x - k.x, p.y - k.y) < gp){
      aDrag = { type:'rot' }; axisCv.style.cursor = 'grabbing'; e.preventDefault();
    } else if(Math.hypot(p.x - axis.x, p.y - axis.y) < gp){
      aDrag = { type:'move' }; axisCv.style.cursor = 'grabbing'; e.preventDefault();
    }
  });
  window.addEventListener('mousemove', function(e){
    if(!axis.on || activeStep !== 2) return;
    const p = getPos(e), gp = grabPx(13);
    if(aDrag){
      if(aDrag.type === 'move'){
        axis.x = p.x; axis.y = p.y;
        axis.pinned = false;          // 手动摆过就不再跟着图纸转
      } else {
        const a = Math.atan2(p.y - axis.y, p.x - axis.x) * 180 / Math.PI;
        setAxisDeg(a);
      }
      renderAxis();
      // 拖动过程中不 autoGrow：世界一变大就会重排居中，手会被甩掉；松手时再补一次
      return;
    }
    const k = knobPos();
    axisCv.style.cursor = (Math.hypot(p.x - k.x, p.y - k.y) < gp || Math.hypot(p.x - axis.x, p.y - axis.y) < gp)
      ? 'grab' : 'default';
  });
  window.addEventListener('mouseup', function(){
    if(!aDrag) return;
    aDrag = null;
    axisCv.style.cursor = (axis.on && activeStep === 2) ? 'grab' : 'default';
    autoGrow(true);
  });

  /* ================= 步骤导航事件 ================= */
  const stepBtns = document.querySelectorAll('.step');
  for(let i=0;i<stepBtns.length;i++){
    stepBtns[i].addEventListener('click', function(){
      setStep(+this.dataset.step);
    });
  }

  /* ================= 上传 ================= */
  document.getElementById('uploadBtn').addEventListener('click', function(){
    document.getElementById('file').click();
  });
  document.getElementById('file').addEventListener('change', function(e){
    const f = e.target.files[0];
    if(!f) return;
    const im = new Image();
    im.onload = function(){
      imgLayer.img = im;
      imgLayer.rot = 0;
      imgLayer.scale = Math.min(WORLD_W * 0.86 / im.width, WORLD_H * 0.86 / im.height);
      imgLayer.x = WORLD_W / 2;
      imgLayer.y = WORLD_H / 2;
      gridLayer.fuwei = null;
      setTheta(0);
      renderAll(); renderPanel(); autoGrow();
      setStep(2);
    };
    im.src = URL.createObjectURL(f);
  });
  document.getElementById('fitBtn').addEventListener('click', function(){
    if(!imgLayer.img) return;
    imgLayer.scale = Math.min(WORLD_W * 0.86 / imgLayer.img.width, WORLD_H * 0.86 / imgLayer.img.height);
    imgLayer.x = WORLD_W / 2;
    imgLayer.y = WORLD_H / 2;
    renderImage();
  });

  /* ================= 九宫格操作 ================= */
  document.getElementById('gridResetBtn').addEventListener('click', function(){
    gridLayer.cx = WORLD_W/2; gridLayer.cy = WORLD_H/2;
    gridLayer.v = [-310, -310/3, 310/3, 310];
    gridLayer.h = [-240, -240/3, 240/3, 240];
    renderGrid(); renderRuler(); autoGrow();
  });
  document.getElementById('detectCenterBtn').addEventListener('click', function(){
    const left = gridLayer.cx + gridLayer.v[0];
    const right = gridLayer.cx + gridLayer.v[3];
    const top = gridLayer.cy + gridLayer.h[0];
    const bottom = gridLayer.cy + gridLayer.h[3];
    const newCx = (left + right) / 2;
    const newCy = (top + bottom) / 2;
    const dx = newCx - gridLayer.cx, dy = newCy - gridLayer.cy;
    gridLayer.v = gridLayer.v.map(function(o){ return o - dx; });
    gridLayer.h = gridLayer.h.map(function(o){ return o - dy; });
    gridLayer.cx = newCx;
    gridLayer.cy = newCy;
    renderGrid(); renderRuler(); autoGrow();
  });
  /* ================= 下载：把中间画布合成为一张 PNG ================= */
  // 导出范围 = 户型图 + 九宫格 + 拱合区 的并集包围盒，再留一圈白边
  function exportBounds(){
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    function add(px, py){
      if(px < x1) x1 = px; if(py < y1) y1 = py;
      if(px > x2) x2 = px; if(py > y2) y2 = py;
    }
    imgCorners().forEach(function(p){ add(p.x, p.y); });
    add(gridLayer.cx + gridLayer.v[0], gridLayer.cy + gridLayer.h[0]);
    add(gridLayer.cx + gridLayer.v[3], gridLayer.cy + gridLayer.h[3]);
    // 廿四山尺：整圆必须进裁剪框，否则铺满的扇区会被切掉
    if(ruler.on){
      const c = rulerCenter();
      add(c.x - ruler.radius, c.y - ruler.radius);
      add(c.x + ruler.radius, c.y + ruler.radius);
    }
    hege.polys.forEach(function(poly){ poly.pts.forEach(function(q){ add(q.x, q.y); }); });
    // 中轴线的线端（伸出户型边缘的那截）也要在裁剪范围内，否则会被切掉
    if(axis.on){
      axisEnds().forEach(function(e){ add(e.x, e.y); });
    }
    // 罗盘是 SVG 浮层，按它在屏幕上的实际位置折算成世界坐标
    if(compass.on && compass.size > 0){
      const p = compassStagePx();
      const x1c = (p.x - 1) / VIEW.scale, y1c = (p.y - 1) / VIEW.scale;
      const w = compass.size / VIEW.scale;
      add(x1c, y1c); add(x1c + w, y1c + w);
    }
    if(x2 <= x1 || y2 <= y1) return null;
    const PAD = 58;   // 给方位标注、标尺、区域名胶囊留位
    x1 = Math.max(0, x1 - PAD); y1 = Math.max(0, y1 - PAD);
    x2 = Math.min(WORLD_W, x2 + PAD); y2 = Math.min(WORLD_H, y2 + PAD);
    return { x1:x1, y1:y1, x2:x2, y2:y2 };
  }

  function exportPNG(){
    if(!imgLayer.img && !hege.polys.length && !axis.on && !ruler.on){
      alert('画布上还没有可导出的内容——请先上传户型图、绘制拱合区，或打开廿四山尺。');
      return;
    }
    const b = exportBounds();
    if(!b) return;
    const ref = LAYERS.cvGrid.cv;
    const k = ref.width / WORLD_W;                       // 设备像素 / 世界单位
    const sx = Math.floor(b.x1 * k), sy = Math.floor(b.y1 * k);
    const sw = Math.max(1, Math.min(ref.width  - sx, Math.round((b.x2 - b.x1) * k)));
    const sh = Math.max(1, Math.min(ref.height - sy, Math.round((b.y2 - b.y1) * k)));

    const out = document.createElement('canvas');
    out.width = sw; out.height = sh;
    const octx = out.getContext('2d');
    octx.fillStyle = '#ffffff';                          // 白底，便于打印/转发
    octx.fillRect(0, 0, sw, sh);

    // 导出前重画两层：去掉拖拽手柄与选中红框等编辑辅助
    // 用 try/finally 兜底，即使渲染抛错也要把 exporting 复位，否则手柄再也画不出来
    exporting = true;
    try {
      renderRuler(); renderGrid(); renderHege(); renderAxis();
      ['cvImg','cvRuler','cvGrid','cvHege','cvOverlay'].forEach(function(id){
        octx.drawImage(LAYERS[id].cv, sx, sy, sw, sh, 0, 0, sw, sh);
      });
    } finally {
      exporting = false;
      renderRuler(); renderGrid(); renderHege(); renderAxis();
    }

    // 罗盘是 SVG 浮层，不在 canvas 层里：按屏幕上的实际位置光栅化后合成进去（所见即所得）
    let comp = null;
    if(compass.on && compass.size > 0){
      const p = compassStagePx();
      comp = { dx: (p.x - 1) * DPR - sx, dy: (p.y - 1) * DPR - sy,
               size: compass.size * DPR, alpha: compass.alpha };
    }
    const d = new Date(), p2 = function(n){ return (n < 10 ? '0' : '') + n; };
    const fname = '风水论断推演_' + d.getFullYear() + p2(d.getMonth()+1) + p2(d.getDate()) +
                  '_' + p2(d.getHours()) + p2(d.getMinutes()) + '.png';
    function finish(){
      out.toBlob(function(blob){
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url; a.download = fname;
        document.body.appendChild(a);
        a.click();
        setTimeout(function(){ URL.revokeObjectURL(url); a.remove(); }, 1200);
      }, 'image/png');
    }
    if(!comp){ finish(); return; }
    const svgStr = '<svg xmlns="http://www.w3.org/2000/svg" width="' + compass.size +
                   '" height="' + compass.size + '" viewBox="0 0 400 400" ' +
                   'font-family="Songti SC,Noto Serif SC,SimSun,serif">' +
                   document.getElementById('cSvg').innerHTML + '</svg>';
    const cimg = new Image();
    cimg.onload = function(){
      octx.globalAlpha = comp.alpha;
      octx.drawImage(cimg, comp.dx, comp.dy, comp.size, comp.size);
      octx.globalAlpha = 1;
      finish();
    };
    cimg.onerror = function(){ finish(); };   // 光栅化失败也要把图给出去
    cimg.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svgStr);
  }
  document.getElementById('downloadBtn').addEventListener('click', exportPNG);

  document.getElementById('resetBtn').addEventListener('click', function(){
    imgLayer.img = null; imgLayer.rot = 0; imgLayer.scale = 1;
    imgLayer.x = WORLD_W/2; imgLayer.y = WORLD_H/2;
    gridLayer.cx = WORLD_W/2; gridLayer.cy = WORLD_H/2; gridLayer.fuwei = null;
    gridLayer.v = [-310, -310/3, 310/3, 310];
    gridLayer.h = [-240, -240/3, 240/3, 240];
    hege.polys = []; hege.selId = null; hege.draft = null; hege.seq = 0;
    setTheta(0);
    renderAll(); renderPanel(); renderPolyList(); updateDrawBtn();
    resetYingqi(); resetCompass(); resetAxis();
    if(ruler.on) setRuler(false);
    resetRuler();
    syncGrid(false);
    setStep(1);
  });

  /* ================= 九宫样式 ================= */
  (function bindStyle(){
    const lc = document.getElementById('lineColor');
    const la = document.getElementById('lineAlpha');
    const bc = document.getElementById('bgColor');
    const ba = document.getElementById('bgAlpha');
    function upd(){
      theme.lineColor = lc.value;
      theme.lineAlpha = (+la.value) / 100;
      theme.bgColor = bc.value;
      theme.bgAlpha = (+ba.value) / 100;
      document.getElementById('lineAlphaOut').textContent = la.value + '%';
      document.getElementById('bgAlphaOut').textContent = ba.value + '%';
      renderGrid();
    }
    [lc, la, bc, ba].forEach(function(el){ el.addEventListener('input', upd); });

    const gc2 = document.getElementById('guaColor');
    const ga2 = document.getElementById('guaAlpha');
    const nc = document.getElementById('nameColor');
    const na = document.getElementById('nameAlpha');
    const hc = document.getElementById('haloChk');
    function updText(){
      theme.guaColor = gc2.value;  theme.guaAlpha = (+ga2.value) / 100;
      theme.nameColor = nc.value;  theme.nameAlpha = (+na.value) / 100;
      theme.halo = hc.checked;
      document.getElementById('guaAlphaOut').textContent = ga2.value + '%';
      document.getElementById('nameAlphaOut').textContent = na.value + '%';
      renderGrid();
    }
    [gc2, ga2, nc, na].forEach(function(el){ el.addEventListener('input', updText); });
    hc.addEventListener('change', updText);
  })();

  /* ================= 显示开关 ================= */
  function syncGrid(v){
    theme.showGrid = !!v;
    ['gridShowChk','gridShowChk2','gridShowChk3'].forEach(function(id){
      const el = document.getElementById(id);
      if(el) el.checked = theme.showGrid;
    });
    renderGrid();
  }
  ['gridShowChk','gridShowChk2','gridShowChk3'].forEach(function(id){
    const el = document.getElementById(id);
    if(el) el.addEventListener('change', function(e){ syncGrid(e.target.checked); });
  });
  function focusRight(id){
    const el = document.getElementById(id);
    const wrap = el && el.parentElement;
    if(!el || !wrap) return;
    const r = el.getBoundingClientRect(), sr = wrap.getBoundingClientRect();
    wrap.scrollTop += (r.top - sr.top) - 24;
  }
  document.getElementById('rulerChk').addEventListener('change', function(e){
    theme.ruler = e.target.checked; renderGrid();
  });
  document.getElementById('guaChk').addEventListener('change', function(e){
    theme.showGua = e.target.checked; renderGrid();
  });
  function syncText(v){
    theme.showText = v;
    document.getElementById('textChk').checked = v;
    document.getElementById('textChk3').checked = v;
    renderGrid();
  }
  document.getElementById('textChk').addEventListener('change', function(e){ syncText(e.target.checked); });
  document.getElementById('textChk3').addEventListener('change', function(e){ syncText(e.target.checked); });
  document.getElementById('snapChk').addEventListener('change', function(e){
    hege.snap = e.target.checked;
  });
  document.getElementById('labelChk').addEventListener('change', function(e){
    hege.showLabel = e.target.checked; renderHege();
  });
  document.getElementById('hegeChk').addEventListener('change', function(e){
    hege.visible = e.target.checked; renderHege();
  });

  /* ---------- 新增步骤的控件 ---------- */
  document.getElementById('layoutFieldChk').addEventListener('change', function(e){
    syncText(e.target.checked);
  });
  document.getElementById('layoutHegeChk').addEventListener('change', function(e){
    document.getElementById('hegeChk').checked = e.target.checked;
    hege.visible = e.target.checked; renderHege();
  });
  document.getElementById('layoutJumpBtn').addEventListener('click', function(){ focusRight('fuArea'); });
  document.getElementById('jinFocusBtn').addEventListener('click', function(){ focusRight('rulerInfoWrap'); });
  document.getElementById('rulerShowChk').addEventListener('change', function(e){
    setRuler(e.target.checked);
  });
  document.getElementById('shanToRulerBtn').addEventListener('click', function(){
    if(!ruler.on) setRuler(true);
    fitRulerRadius(); renderRuler();
  });
  (function bindShanQuick(){
    const box = document.getElementById('shanQuick');
    if(!box) return;
    Object.keys(SHAN_DATA.gua).forEach(function(g){
      const row = document.createElement('div'); row.className = 'sq-row';
      const tag = document.createElement('div'); tag.className = 'sq-gua'; tag.textContent = g;
      const sub = document.createElement('div'); sub.className = 'sq-shans';
      SHAN_DATA.shan.filter(function(s){ return s.g === g; }).forEach(function(s){
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'sq-btn' + (s.ok ? '' : ' off');
        b.textContent = s.n;
        b.title = s.ok ? '已成篇' : '暂未开讲';
        b.addEventListener('click', function(){
          if(!ruler.on) setRuler(true);
          ruler.sel = s; ruler.selType = 'shan'; ruler.selKey = s.n;
          renderRuler(); renderShanInfo();
          box.querySelectorAll('.sq-btn').forEach(function(x){ x.classList.remove('on'); });
          b.classList.add('on');
          focusRight('rulerInfoWrap');
        });
        sub.appendChild(b);
      });
      row.appendChild(tag); row.appendChild(sub); box.appendChild(row);
    });
  })();

  /* ================= 拱合：新增 / 取消 ================= */
  document.getElementById('addPolyBtn').addEventListener('click', function(){
    if(hege.draft){ cancelDraft(); return; }
    const poly = addPoly();
    hege.selId = poly.id;
    hege.draft = { poly: poly, pts: poly.pts, preview: null };
    renderHege(); renderPolyList(); renderHegeInfo(); updateDrawBtn();
  });

  /* ================= 应期推导：勾选与推导 ================= */
  const YQ_TIP_DEFAULT = '当前仅展示地支关系结构与分类框架，不输出应期结论。';
  (function bindYingqi(){
    [['yqChong','chong'],['yqSanhe','sanhe'],['yqLiuhe','liuhe']].forEach(function(pair){
      const el = document.getElementById(pair[0]);
      el.addEventListener('change', function(){
        yingqi.modes[pair[1]] = el.checked;
        const wrap = el.closest ? el.closest('.yq-opt') : null;
        if(wrap) wrap.classList.toggle('on', el.checked);
        renderYingqi();
      });
    });
    document.getElementById('yqStructure').addEventListener('change', function(e){
      yingqi.showStructure = e.target.checked;
      renderYingqi();
    });
    document.getElementById('yqRunBtn').addEventListener('click', function(){
      const tip = document.getElementById('yqTip');
      if(!YQ_MODES.some(yqModeOn)){
        tip.classList.add('warn');
        tip.textContent = '请先勾选至少一种推导方式（对冲 / 三合 / 六合）。';
        return;
      }
      tip.classList.remove('warn');
      tip.textContent = YQ_TIP_DEFAULT;
      yingqi.ran = true;
      yingqi.results = null;   // 推导逻辑接入后，在此填入 { chong:[], sanhe:[], liuhe:[] }
      renderYingqi();
    });
    document.getElementById('yqClearBtn').addEventListener('click', function(){
      const tip = document.getElementById('yqTip');
      tip.classList.remove('warn');
      tip.textContent = YQ_TIP_DEFAULT;
      yingqi.ran = false;
      yingqi.results = null;
      renderYingqi();
    });
  })();
  function resetYingqi(){
    yingqi.modes = { chong:false, sanhe:false, liuhe:false };
    yingqi.ran = false;
    yingqi.results = null;
    ['yqChong','yqSanhe','yqLiuhe'].forEach(function(id){
      const el = document.getElementById(id);
      el.checked = false;
      const wrap = el.closest ? el.closest('.yq-opt') : null;
      if(wrap) wrap.classList.remove('on');
    });
    const tip = document.getElementById('yqTip');
    tip.classList.remove('warn');
    tip.textContent = YQ_TIP_DEFAULT;
    renderYingqi();
  }

  /* ================= 画布缩放交互 =================
     普通滚轮＝滚动浏览画布，⌘/Ctrl+滚轮（触控板双指捏合）＝缩放，
     手机双指开合＝缩放，按钮与键盘 ± / 0 同样可用。 */
  function zoomAnchor(clientX, clientY){
    const r = wrapBox().getBoundingClientRect();
    return { x: clientX - r.left, y: clientY - r.top };
  }
  const cwEl = wrapBox();
  cwEl.addEventListener('wheel', function(e){
    if(!(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    zoomBy(Math.exp(-e.deltaY * 0.0022), zoomAnchor(e.clientX, e.clientY));
  }, { passive:false });

  let pinch = null;
  function touchDist(t){
    const dx = t[0].clientX - t[1].clientX, dy = t[0].clientY - t[1].clientY;
    return Math.max(1, Math.hypot(dx, dy));
  }
  cwEl.addEventListener('touchstart', function(e){
    if(e.touches.length !== 2){ pinch = null; return; }
    pinch = { d: touchDist(e.touches), scale: VIEW.scale,
      a: zoomAnchor((e.touches[0].clientX + e.touches[1].clientX) / 2,
                    (e.touches[0].clientY + e.touches[1].clientY) / 2) };
  }, { passive:true });
  cwEl.addEventListener('touchmove', function(e){
    if(!pinch || e.touches.length !== 2) return;
    e.preventDefault();
    setScale(pinch.scale * touchDist(e.touches) / pinch.d, pinch.a);
  }, { passive:false });
  cwEl.addEventListener('touchend', function(e){ if(e.touches.length < 2) pinch = null; });

  document.getElementById('zoomIn').addEventListener('click', function(){ stepZoom(1); });
  document.getElementById('zoomOut').addEventListener('click', function(){ stepZoom(-1); });
  document.getElementById('zoomFit').addEventListener('click', function(){ fitStage(); });
  document.getElementById('zoomPct').addEventListener('click', function(){ fitStage(); });

  /* ================= 尺寸自适应 ================= */
  let resizeTimer = null;
  window.addEventListener('resize', function(){
    if(resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function(){
      refreshView();      // 没手动缩放过 → 跟随容器重新适配；缩放过 → 保留用户的比例
      if(compass.on){ clampCompass(); compassPlace(); }
    }, 120);
  });

  /* ================= 步骤说明（角标弹窗） ================= */
  // 只在按钮旁留一行「怎么操作」，口径/前提/原理放这里，省出左栏竖向空间
  const STEP_HELP = {
    s1: { t:'2.1 上传户型图', sub:'底图与画布缩放 · 九宫格显隐', sec:[
      { h:'底图', p:'图片只作底图，<b>不参与任何推导</b>。上传后进入第②步调整朝向、核对方位。' },
      { h:'画布缩放', p:'右下角 <b>➖／100%／➕／适配</b>；桌面可 ⌘／Ctrl + 滚轮，手机双指开合。缩放只改「看的方式」，不动任何数据。' },
      { h:'画布扩张', p:'图纸转出边界时画布向外扩张容纳，<b>但图纸在屏幕上的大小保持不变</b>——超出部分滚动查看或手动缩放。' }
    ]},
    s2: { t:'2.2 户型位校正 · 朝向', sub:'方位名与角度口径', sec:[
      { h:'怎么设朝向', p:'点方位按钮 ＝ 把房子设成<b>朝这个方位</b>（八方各差 45°），再用度数框、滑杆或 ±1° 微调；按钮会高亮当前方位。' },
      { h:'角度口径', p:'九宫格固定 <b>上＝南、下＝北、左＝东、右＝西</b>；角度自<b>正上方（＝正南）起、顺时针</b>增加：0°＝朝南、90°＝朝西、180°＝朝北、270°＝朝东；四隅角为 45°／135°／225°／315°。' },
      { h:'前提', p:'<b>图纸上边＝房子正面</b>。若你的图纸正面在别的边，先按方位名核对再微调。' },
      { h:'与罗盘对照', p:'罗盘刻度用的是「<b>自正北起顺时针</b>」的专业口径，与这里的角度原点不同，请<b>按方位名对照，而非按数字</b>。' },
      { h:'旋转的作用范围', p:'旋转<b>只作用于户型图层</b>，九宫格的数据与阵型不受影响。' }
    ]},
    s2c: { t:'方位罗盘（辅助工具）', sub:'量具，不参与任何推导', sec:[
      { h:'操作', p:'浮在画布之上，可直接拖动；滚轮或在面板上调整大小。' },
      { h:'刻度', p:'1° 细分、5°／10°／30° 分级，<b>四正加粗、四隅金色</b>标记，内圈八卦环与九宫格逐宫对位。' },
      { h:'四隅角区间', p:'45°／135°／225°／315° 各 ±7.5° 以<b>红色扇环</b>标出，便于目视判断朝向是否落在隅角，可随时关掉。' },
      { h:'与导出', p:'<b>添加／移除都不影响后续步骤</b>；显示时会随画布一起合进导出的图片。' }
    ]},
    s2a: { t:'中轴线（辅助工具）', sub:'辅助量具，用于核对朝向', sec:[
      { h:'是什么', p:'穿过户型正中心的<b>十字</b>——两条互相垂直的线，线宽、颜色、透明度可调；线端按「户型在该方向上的半长 ×(1+延长)」伸出边缘 20%–50%，末梢好与罗盘刻度逐格对照。' },
      { h:'角度是参照系', p:'0° ＝ 正南北（对齐罗盘四正），<b>转图纸不会带着它一起转</b>；拖中心点移动、拖金色圆点旋转，也可以直接输度数。' },
      { h:'自动识别', p:'按内容包围盒给一个<b>初值</b>——尺寸标注、水印、缺角户型都可能把它带偏，识别完请拖一下微调；<b>回户型中心</b>直接取图纸几何中心，最稳当。' },
      { h:'读数与归正', p:'图纸偏了多少度，这里和右栏都有读数；<b>一键归正</b>把图纸转到与轴线平行，取最小修正量。' },
      { h:'与导出', p:'与罗盘同级，都是辅助量具，<b>添加／移除都不影响后续步骤</b>；显示时会随画布一起合进导出的图片。' }
    ]},
    s3: { t:'2.3.1 九宫格划分', sub:'显隐、配色与贴合', sec:[
      { h:'内容显隐', p:'卦象爻画、卦名与磁场文字、标尺刻度可分别开关。' },
      { h:'透明度', p:'调到 0% 即完全透明，只剩线，方便与底部户型图对比。' },
      { h:'宫格文字配色', p:'爻画与卦名默认黑色，压在承重墙等深色底上会看不清，改成浅色即可。<b>描边衬托</b>会自动反色描一圈，深浅底都清楚。' },
      { h:'贴合墙体', p:'拖动任意格线或金色太极点贴合墙体；「<b>识别太极点</b>」把太极点归到外框几何中心，格子不动。' }
    ]},
    s4: { t:'2.3.2 拱合处理', sub:'绘制与命名', sec:[
      { h:'怎么画', p:'点「+ 新增拱合区」后，在画布上<b>依次点击添加顶点</b>；<b>点回起点或双击闭合</b>；按 <b>Esc</b> 取消。' },
      { h:'吸附与显示', p:'「顶点吸附九宫格线」让顶点自动贴到格线上；区域名称、拱合图层、上一步九宫文字可分别开关。' },
      { h:'命名', p:'区域名称可自由填写（如「客厅」「主卧」），<b>吉凶由你自己判断，本工具不作推导</b>。' }
    ]},
    s5: { t:'2.3.3 论断分析', sub:'关系结构与分类框架', sec:[
      { h:'三种关系（可多选）', p:'<b>对冲</b>：子午·丑未·寅申·卯酉·辰戌·巳亥，共六组。<br><b>三合</b>：申子辰·亥卯未·寅午戌·巳酉丑，共四组。<br><b>六合</b>：子丑·寅亥·卯戌·辰酉·巳申·午未，共六组。' },
      { h:'结果展示', p:'三者互不排斥，可同时勾选；右栏按关系<b>分类展开</b>，不混列。取消「显示关系对照」后每类只保留推导结果。' },
      { h:'推导口径', p:'当前仅展示地支关系结构与分类框架，<b>不输出应期结论</b>。' }
    ]}
  };

  function openHelp(k){
    const d = STEP_HELP[k];
    if(!d) return;
    document.getElementById('helpTitle').textContent = d.t;
    document.getElementById('helpSub').textContent = d.sub || '';
    let html = '';
    for(let i = 0; i < d.sec.length; i++){
      html += '<h4>' + d.sec[i].h + '</h4><p>' + d.sec[i].p + '</p>';
    }
    document.getElementById('helpBody').innerHTML = html;
    const m = document.getElementById('helpModal');
    m.hidden = false;
    m.querySelector('.help-card').scrollTop = 0;
  }
  function closeHelp(){
    document.getElementById('helpModal').hidden = true;
  }
  document.addEventListener('click', function(e){
    const t = e.target;
    if(t && t.closest){
      const dotEl = t.closest('.info-dot');
      if(dotEl){ openHelp(dotEl.dataset.help); return; }
    }
    if(t && (t.id === 'helpModal' || t.id === 'helpClose')) closeHelp();
  });
  document.addEventListener('keydown', function(e){
    if(e.key !== 'Escape') return;
    const m = document.getElementById('helpModal');
    if(m && !m.hidden){ m.hidden = true; }
  });

  /* ================= 初始化 ================= */
  function boot(){
    setStep(1);
    setTheta(0);
    renderAll();
    renderPanel();
    renderPolyList();
    updateDrawBtn();
    renderYingqi();
    compassRender(); centerCompass();
    axisRender();
    fitStage();
    updateZoomUI();
    if(VIEW.scale < 0.05) setTimeout(fitStage, 80);
  }
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
