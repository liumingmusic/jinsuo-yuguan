/* ==========================================================
   app.js —— 数据、算法与界面（八卦、磁场矩阵、论断文案、配色）
   纯数据，无逻辑。以全局 const 暴露，供 core.js / app.js 使用。
   ========================================================== */

/* 命卦数 ↔ 八卦。注意：九宫中没有 5（中宫无卦） */
const GUA={1:'坎',2:'坤',3:'震',4:'巽',6:'乾',7:'兑',8:'艮',9:'离'};
const NUM={坎:1,坤:2,震:3,巽:4,乾:6,兑:7,艮:8,离:9};

/* 八卦三爻（自下而上：初爻 → 二爻 → 三爻）
   1 = 阳爻「—」实线，0 = 阴爻「- -」断线。
   对应朱熹《八卦取象歌》：
     乾三连 111 · 兑上缺 110 · 离中虚 101 · 震仰盂 100
     巽下断 011 · 坎中满 010 · 艮覆碗 001 · 坤六断 000 */
const YAO={
  乾:[1,1,1],兑:[1,1,0],离:[1,0,1],震:[1,0,0],
  巽:[0,1,1],坎:[0,1,0],艮:[0,0,1],坤:[0,0,0]
};

/* 卦象释义：取象歌、大象辞、卦德、五行、后天方位、家庭角色、身体、气质。
   方位依文王后天八卦，与 PALACE 九宫排布一致。 */
const GUA_INFO={
  乾:{jue:'乾三连',el:'金',dir:'西北',fam:'父',body:'首',de:'健',nat:'天',
    xiang:'天行健，君子以自强不息',
    tx:'三爻皆阳，纯阳刚健之体。居西北为天门，主权威、决断与担当。得乾气者行事果敢有魄力，然过刚易折，须以柔济之。'},
  坤:{jue:'坤六断',el:'土',dir:'西南',fam:'母',body:'腹',de:'顺',nat:'地',
    xiang:'地势坤，君子以厚德载物',
    tx:'三爻皆阴，纯阴柔顺之体。居西南为地户，主包容、承载与滋养。得坤气者宽厚能容，然过顺易失主见，须以刚立之。'},
  震:{jue:'震仰盂',el:'木',dir:'正东',fam:'长男',body:'足',de:'动',nat:'雷',
    xiang:'洊雷，震；君子以恐惧修省',
    tx:'一阳生于二阴之下，阳气初动。居正东为雷，主生发、进取与惊醒。得震气者行动迅捷，然躁进易挫，须以静制动。'},
  巽:{jue:'巽下断',el:'木',dir:'东南',fam:'长女',body:'股',de:'入',nat:'风',
    xiang:'随风，巽；君子以申命行事',
    tx:'一阴伏于二阳之下，柔顺善入。居东南为风，主渗透、传播与顺势。得巽气者善于周旋，然易流于摇摆，须以定持之。'},
  坎:{jue:'坎中满',el:'水',dir:'正北',fam:'中男',body:'耳',de:'陷',nat:'水',
    xiang:'水洊至，习坎；君子以常德行，习教事',
    tx:'一阳陷于二阴之中，外柔内刚。居正北为水，主智慧、沉潜与险阻。得坎气者心思缜密，然多忧多虑，须以明破之。'},
  离:{jue:'离中虚',el:'火',dir:'正南',fam:'中女',body:'目',de:'丽',nat:'火',
    xiang:'明两作，离；大人以继明照于四方',
    tx:'一阴丽于二阳之中，外刚内柔。居正南为火，主文明、光彩与依附。得离气者聪慧外露，然虚荣易炽，须以实守之。'},
  艮:{jue:'艮覆碗',el:'土',dir:'东北',fam:'少男',body:'手',de:'止',nat:'山',
    xiang:'兼山，艮；君子以思不出其位',
    tx:'一阳止于二阴之上，静极而定。居东北为山，主稳固、阻拦与成就。得艮气者沉稳有恒，然过止则滞，须以通化之。'},
  兑:{jue:'兑上缺',el:'金',dir:'正西',fam:'少女',body:'口',de:'悦',nat:'泽',
    xiang:'丽泽，兑；君子以朋友讲习',
    tx:'一阴见于二阳之上，外柔内刚而悦。居正西为泽，主欢悦、交流与口舌。得兑气者和悦可亲，然口舌易生，须以慎节之。'}
};

/* 变爻 → 磁场关系：八宅大游年歌诀的数理本质
   「一祸二绝三生气，上下六煞初二医；二三爻变成五鬼，全变之后延年吉」
   键 = 发生变化的爻位（自下而上：1 初爻 / 2 二爻 / 3 三爻）
     变初爻 → 祸害 · 变二爻 → 绝命 · 变三爻 → 生气
     变初+三（上下）→ 六煞 · 变初+二（初二）→ 天医 · 变二+三（二三）→ 五鬼
     三爻全变 → 延年 · 全不变 → 伏位
   此表与 REL 矩阵完全等价，可互为校验。 */
const YAO_REL={
  '':'伏位','1':'祸害','2':'绝命','3':'生气',
  '13':'六煞','12':'天医','23':'五鬼','123':'延年'
};
const YAO_POS={1:'初爻',2:'二爻',3:'三爻'};
/* 变爻对应的歌诀片段，用于结果页标注依据 */
const YAO_VERSE={
  '':'不变为伏位','1':'一祸','2':'二绝','3':'三生气',
  '13':'上下六煞','12':'初二医','23':'二三五鬼','123':'全变延年'
};

/* 东四命：坎1 离9 震3 巽4；其余（乾6 坤2 艮8 兑7）为西四命 */
const EAST=[1,3,4,9];

/* 八宫磁场大游年关系矩阵（八宅派）
   键 = 出发宫（本命卦），值 = 该宫对各方位的关系。
   歌诀：「一祸二绝三生气，上下六煞初二医；二三爻变成五鬼，全变之后延年吉」 */
const REL={
  坎:{祸害:'兑',绝命:'坤',生气:'巽',六煞:'乾',天医:'震',五鬼:'艮',延年:'离'},
  震:{祸害:'坤',绝命:'兑',生气:'离',六煞:'艮',天医:'坎',五鬼:'乾',延年:'巽'},
  巽:{祸害:'乾',绝命:'艮',生气:'坎',六煞:'兑',天医:'离',五鬼:'坤',延年:'震'},
  离:{祸害:'艮',绝命:'乾',生气:'震',六煞:'坤',天医:'巽',五鬼:'兑',延年:'坎'},
  坤:{祸害:'震',绝命:'坎',生气:'艮',六煞:'离',天医:'兑',五鬼:'巽',延年:'乾'},
  乾:{祸害:'巽',绝命:'离',生气:'兑',六煞:'坎',天医:'艮',五鬼:'震',延年:'坤'},
  兑:{祸害:'坎',绝命:'震',生气:'乾',六煞:'巽',天医:'坤',五鬼:'离',延年:'艮'},
  艮:{祸害:'离',绝命:'巽',生气:'坤',六煞:'震',天医:'乾',五鬼:'坎',延年:'兑'}
};

/* 八种磁场（含本宫伏位）的论断。
   吉凶辨用原则：凶非全凶、吉非全吉；同一磁场施于伴侣/亲人/同道，其用各异。 */
const INFO={
  生气:{cls:'r-shengqi',c:'#a3543a',lv:'大吉',star:'贪狼',good:1,score:3,
    tx:'旺丁旺财，生机勃发，诸事顺遂，多得贵人提携，八者中生气最盛。',
    pos:'吉中之忌：生气主动，过旺则心思浮动、不安于位。求学求稳者居此易生迁徙之念，久居反难沉淀；求学者宜配伏位以制其动。',
    rel:{
      '伴侣':'情投意合、甜蜜热烈，然过盛则黏腻失度，须各留余地方能长久',
      '亲人':'家运昌隆、子孙兴旺，最利求子、立业与长辈安康',
      '同道':'志同道合、彼此成就，合伙创业、共谋事业之上选'
    },
    use:'宜作卧室、大门、书房、办公位；忌空置，生气需人居方显'},
  延年:{cls:'r-yannian',c:'#a67c3d',lv:'中吉',star:'武曲',good:1,score:2,
    tx:'夫妻和睦，福寿绵长，人际和谐，财运稳固，主长久而不主暴发。',
    pos:'吉中之忌：延年主「守」，气场过于平稳。欲求大起大落、快速突破者居此反嫌迟滞；守成有余，进取不足。',
    rel:{
      '伴侣':'八者中最宜夫妻，主长久和睦、白头偕老，虽少激情而能共度患难',
      '亲人':'代际融洽、家宅安宁，宜长辈居之，主寿',
      '同道':'长期稳定的伙伴，可托付要事，宜守业不宜冒险'
    },
    use:'宜作主卧、客厅、会客之所；求财宜长线，不宜短线投机'},
  天医:{cls:'r-tianyi',c:'#a3543a',lv:'中吉',star:'巨门',good:1,score:2,
    tx:'祛病延年，身心康泰，贵人扶持，财禄渐聚，主康健而不主腾达。',
    pos:'吉中之忌：天医主「静养」，久居易生惰性、消磨进取之心。病者居之宜，青壮年久居则嫌其缓，宜配生气以振之。',
    rel:{
      '伴侣':'相互照料，病时扶持，平淡温暖，虽无烈火而有依靠',
      '亲人':'长辈健康、病者得养，家中最宜老人房与养病之所',
      '同道':'对方多为你的贵人，能于困顿时扶你一把，宜稳健合作'
    },
    use:'宜作卧室、厨房、老人房、病者居所；求财宜守不宜攻'},
  伏位:{cls:'r-fuwei',c:'#8a9499',lv:'小吉',star:'辅弼',good:1,score:1,
    tx:'平稳守成，安分守己，宜静不宜动，为八者中吉力最弱一位。',
    pos:'吉中之忌：伏位主「不变」，久居则事业难有起色、机遇不来。修心养性者宜之，欲求发展者当另择生气、延年之方。',
    rel:{
      '伴侣':'平淡稳定、无风无浪，细水长流；然缺乏激情，易流于疏离',
      '亲人':'家宅平安、无是无非，宜安顿不宜进取',
      '同道':'相处无争、互不侵扰，但也难有实质助力，宜浅交'
    },
    use:'宜作静室、神位、书房、修行之所'},
  祸害:{cls:'r-huohai',c:'#6e7a80',lv:'小凶',star:'禄存',good:0,score:-1,
    tx:'口舌是非，人事不和，易生摩擦与误会，四凶中其为最轻。',
    pos:'凶中之用：祸害主「口舌」，靠言语谋生者反可借其势——律师、教师、销售、主播、中介居此，口才得展、辩才无碍；家宅中作厕所、杂物间则可泄其煞气。',
    rel:{
      '伴侣':'小事争执不断，易因言语伤人；宜少争对错，多存体谅',
      '亲人':'家口不宁、易起口角，宜分房而居以避其锋',
      '同道':'易生误会，合作须白纸黑字、权责分明，忌口头约定'
    },
    use:'忌作卧室、大门、办公位；可作厕所、杂物间以泄其气'},
  六煞:{cls:'r-liusha',c:'#49555c',lv:'次凶',star:'文曲',good:0,score:-2,
    tx:'桃花困扰，烦恼纠缠，易有波折与散财，主暧昧不清之象。',
    pos:'凶中之用：六煞主「桃花人缘」，未婚者居之反利姻缘；从事娱乐、公关、销售、自媒体者，桃花即人缘、人缘即财路，反为助力。已婚者则须远避。',
    rel:{
      '伴侣':'已婚者防第三者介入；未婚者反主异性缘佳，利姻缘成就',
      '亲人':'易因情生烦、家宅不宁，闺中多是非',
      '同道':'人情与利益纠缠不清，宜明算账、忌暧昧，否则财情两伤'
    },
    use:'忌作大门、主卧、书房（已婚尤忌）；可作客房、卫浴'},
  绝命:{cls:'r-jueming',c:'#2b3539',lv:'大凶',star:'破军',good:0,score:-3,
    tx:'破财伤身，诸事不顺，健康易损，为四凶中仅次于五鬼者。',
    pos:'凶中之用：绝命主「破而后立」，其气刚烈。从事武职、军警、外科、屠宰、消防等杀伐行业者，反能借其刚烈之气成事；常人则可作厕所、仓库泄煞，绝不可居。',
    rel:{
      '伴侣':'最凶之配，主生离死别、破财伤身，宜尽早规避或分房',
      '亲人':'健康易损、家运破败，病者绝不可居此方',
      '同道':'合作必败，易被拖累牵连，宜敬而远之'
    },
    use:'忌作大门、卧室、厨房；可作厕所、杂物间、仓库'},
  五鬼:{cls:'r-wugui',c:'#12181b',lv:'至凶',star:'廉贞',good:0,score:-4,
    tx:'火盗官非，疾病缠身，心神不宁，为八者中最凶一位。',
    pos:'凶中之用：五鬼主「偏才与灵感」，其气躁而能通幽。从事命理、玄学、艺术、侦探、刑侦等需灵感与洞察者，反得其所助；亦主剧变，欲求破局者可暂借其势。然常人居之，必生祸端。',
    rel:{
      '伴侣':'争执激烈、互不信任，重者有暴力与官非，为婚姻最忌',
      '亲人':'心神不宁、疾病缠身，家宅中此方最宜空置',
      '同道':'易遭背叛、暗中算计，合作必生变故，绝不可共事'
    },
    use:'忌作大门、卧室、灶位；宜空置或作厕所'},
  /* 五黄：非八卦磁场，为玄空年飞星入中的特殊条目，仅作年星警示 */
  五黄:{cls:'r-wugui',c:'#12181b',lv:'至凶',star:'五黄',good:0,score:-4,
    tx:'五黄入中，中宫无卦，为流年第一凶煞。主灾病横祸、破财官非，其烈更在五鬼之上。',
    pos:'凶中之用：五黄宜静不宜动。此年只可守成、修心、避凶，忌动土、搬迁、开业、大兴土木。'+
        '可于中宫悬铜铃、置五帝钱或安放铜器以化其煞；自身宜多行善事、静养祈福，以柔克刚。',
    rel:{
      '伴侣':'此年情绪易躁、争执频发，宜多忍让少计较，忌于此年议婚论嫁',
      '亲人':'家人健康易损，尤须防意外与疾病，宜减远行、忌剧烈变动',
      '同道':'合作易生变故，此年不宜签约、投资、扩张，守成为上'
    },
    use:'五黄年忌动土、搬迁、开业、远行；宜静守、祈福、化解'}
};

/* 折线图分值：吉为正、凶为负 */
const SCORE={生气:3,延年:2,天医:2,伏位:1,祸害:-1,六煞:-2,绝命:-3,五鬼:-4,五黄:-4};
const YLBL={3:'大吉',2:'中吉',1:'小吉',0:'平','-1':'小凶','-2':'次凶','-3':'大凶','-4':'至凶'};

/* 玄空年飞星：入中星 = 11 − 年份数字根，逐年逆行。五黄（5）中宫无卦 */
const STAR_NAME={1:'一白',2:'二黑',3:'三碧',4:'四绿',5:'五黄',6:'六白',7:'七赤',8:'八白',9:'九紫'};
const STAR_GUA={1:'坎',2:'坤',3:'震',4:'巽',5:null,6:'乾',7:'兑',8:'艮',9:'离'};

/* 九宫方位排布：上南下北（与传统罗盘一致） */
const PALACE=[
  {g:'巽',d:'东南'},{g:'离',d:'正南'},{g:'坤',d:'西南'},
  {g:'震',d:'正东'},{g:'中',d:'中宫'},{g:'兑',d:'正西'},
  {g:'艮',d:'东北'},{g:'坎',d:'正北'},{g:'乾',d:'西北'}
];

/* ==========================================================
   core.js —— 算法核心（纯函数，无 DOM 依赖）
   ========================================================== */

/* 数字根：各位反复相加至个位。1–9 循环，0 视作 9。 */
function digitRoot(n){
  n=Math.abs(Math.floor(n));
  return n===0?9:((n-1)%9)+1;
}

/* 三元命通用公式
   ─────────────────────────────────────────────
   取公元年份数字根 d（≡ 年份 mod 9，0 记 9）：
     男命 = 11 − d          （两世纪通用：≡ 2−d mod 9）
     女命 = 4  + d（1900s）｜ 3 + d（2000s 起）
   结果归一到 1–9；遇 5（中宫无卦）男寄坤 2、女寄艮 8。

   说明：女命系数跨世纪需 −1。教材「年后两位」写法
     男 1900s:100−YY / 2000s:99−YY；女 1900s:YY+5 / 2000s:YY−4
   与本式等价（YY ≡ d mod 9），且 1999→2000 连续（均得艮）。
   注意：本式覆盖 1900–2099；2100 属新三元周期，需另段公式。

   流年卦与本命卦同用此式：把流年当作「另一个人」起卦，故依本人性别而分。 */
function calc(y,sex){
  const d=digitRoot(y);
  // 男：11−d 两世纪通用；女：1900s 用 4+d，2000s 起须用 3+d（教材「后两位−4」模 9 等价于 d+3），否则整体偏移一宫
  let n=sex==='male'?(11-d):(y<=1999?4+d:3+d);
  n=((n-1)%9+9)%9+1;
  if(n===5)n=sex==='male'?2:8;
  return n;
}

/* 年份 → 命卦 */
function guaOf(y,sex){return GUA[calc(y,sex)];}

/* 玄空年飞星入中星 = 11 − 年份数字根（≡ 男命原值），逐年逆行 */
function yearStar(y){return ((10-digitRoot(y))%9)+1;}

/* 两卦之间的磁场关系；同卦为伏位 */
function relation(a,b){
  if(a===b)return '伏位';
  const r=REL[a];
  for(const k in r)if(r[k]===b)return k;
  return null;
}

/* 两卦之间的变爻位（自下而上 1 初爻 / 2 二爻 / 3 三爻），返回如 '13'。
   用于解释磁场关系的生成之理，与 YAO_REL 歌诀表互为校验。 */
function changedYao(a,b){
  const ya=YAO[a],yb=YAO[b];
  if(!ya||!yb)return '';
  let s='';
  for(let k=0;k<3;k++) if(ya[k]!==yb[k]) s+=(k+1);
  return s;
}

/* 变爻位 → 关系（歌诀）。与 relation() 结果应恒等 */
function relByYao(a,b){return YAO_REL[changedYao(a,b)];}

/* 变爻的文字表述，如「初爻、三爻变（上下）」 */
function yaoDesc(a,b){
  const c=changedYao(a,b);
  if(!c)return '三爻皆同，无所变化';
  const names=[];
  for(const ch of c)names.push(YAO_POS[ch]);
  const tail=(c==='13')?'（上下）':(c==='12')?'（初二）':(c==='23')?'（二三）':(c==='123')?'（全变）':'';
  return names.join('、')+'变'+tail;
}

/* 是否东四命（坎1 离9 震3 巽4） */
function isEast(n){return EAST.indexOf(n)>=0;}

/* ==========================================================
   app.js —— 界面渲染与交互（依赖 data.js / core.js）
   ========================================================== */

/* ---------- 通用片段 ---------- */

/* 卦象三爻图。size: 'lg' 大 · 'md' 中 · 'sm' 小
   数组按爻序自下而上（初爻→三爻），故容器用 column-reverse 使初爻落在最下方。
   阳爻为整划，阴爻为断开的两短划。中宫无卦时返回空。 */
function yaoHTML(g,size){
  const y=YAO[g];
  if(!y)return '';
  let s='<div class="yao'+(size?' yao-'+size:'')+'">';
  for(let k=0;k<3;k++){
    s+= y[k] ? '<i class="y1"></i>' : '<i class="y0"><b></b><b></b></i>';
  }
  return s+'</div>';
}

/* 单个爻线：阳爻整划，阴爻断为两截 */
function yaoBit(v){
  return v?'<i class="y1"></i>':'<i class="y0"><b></b><b></b></i>';
}

/* 爻变推演表：两卦三爻逐爻比对，标出变爻。
   自下而上为初、二、三爻，故自上而下排列三行，使初爻落在最下方。 */
function yaoCmp(a,b){
  const ya=YAO[a],yb=YAO[b],c=changedYao(a,b);
  let s='<div class="yao-cmp">'+
    '<div class="yc-h"><span>甲 · '+a+'卦</span><span>爻位</span>'+
    '<span>乙 · '+b+'卦</span><span>变化</span></div>';
  for(let k=2;k>=0;k--){
    const pos=k+1,ch=c.indexOf(String(pos))>=0;
    s+='<div class="yc-row'+(ch?' chg':'')+'">'+
       '<span class="yc-bit">'+yaoBit(ya[k])+'</span>'+
       '<span class="yc-pos">'+YAO_POS[pos]+'</span>'+
       '<span class="yc-bit">'+yaoBit(yb[k])+'</span>'+
       '<span class="yc-fl">'+(ch?'变':'同')+'</span></div>';
  }
  return s+'</div>';
}

/* 单个磁场的详解卡：性质 + 辩证 + 伴侣/亲人/同道 + 宜忌
   传入 fa/fb（自卦 / 至卦）时，补一行爻变之理 */
function relCard(rel,ctx,fa,fb){
  const i=INFO[rel];
  let h='<div class="rc"><div class="rc-h">'+
    '<span class="rc-n" style="color:'+i.c+'">'+rel+'</span>'+
    '<span class="rel-lv '+i.cls+'">'+i.lv+'</span>'+
    '<span class="rc-s">'+i.star+'</span>';
  if(ctx)h+='<span class="rc-ctx">'+ctx+'</span>';
  h+='</div>';
  if(fa&&fb){
    h+='<div class="rc-yao"><b>爻变</b>'+fa+' → '+fb+'，'+yaoDesc(fa,fb)+
       '<span class="ry-v">「'+YAO_VERSE[changedYao(fa,fb)]+'」</span></div>';
  }
  h+=  '<div class="rc-tx">'+i.tx+'</div>'+
    '<div class="rc-pos">'+i.pos+'</div>'+
    '<div class="rc-rel">'+
      '<span><b>伴侣</b>'+i.rel['伴侣']+'</span>'+
      '<span><b>亲人</b>'+i.rel['亲人']+'</span>'+
      '<span><b>同道</b>'+i.rel['同道']+'</span>'+
    '</div>'+
    '<div class="rc-use">'+i.use+'</div></div>';
  return h;
}

/* 顶部命卦主卡 */
function hero(y,sex,note){
  const n=calc(y,sex),g=GUA[n],isE=isEast(n),gi=GUA_INFO[g];
  return '<div class="card"><div class="gua-hero">'+
    '<div class="gua-badge">'+yaoHTML(g,'lg')+
    '<div class="gb-t"><div class="gn">'+g+'</div><div class="gd">'+n+' 宫</div></div></div>'+
    '<div class="gua-meta"><h2>'+y+' 年 · '+(sex==='male'?'男':'女')+'命 · '+g+'卦</h2>'+
    '<div style="font-size:13.5px;color:var(--ink2)">'+(note||'本命卦既定，八方吉凶随之而定')+'</div>'+
    '<div class="gua-x">'+g+'为'+gi.nat+'，'+gi.jue+'；'+gi.xiang+'</div>'+
    '<div class="tags"><span class="tag '+(isE?'east':'west')+'">'+(isE?'东四命':'西四命')+'</span>'+
    '<span class="tag si">'+g+'宫 · '+n+'</span>'+
    '<span class="tag east">'+gi.el+' · '+gi.dir+'</span>'+
    '<span class="tag east">'+gi.fam+'</span></div>'+
    '</div></div></div>';
}

/* ---------- ① 单人命卦 ---------- */
function renderSingle(){
  const y=parseInt(document.getElementById('s-year').value,10);
  const sex=document.getElementById('s-sex').value;
  if(!y||y<1900||y>2100){alert('请输入 1900–2100 之间的年份');return;}
  const me=GUA[calc(y,sex)];
  let h=hero(y,sex,'本命卦既定，八方吉凶随之而定');

  h+='<div class="card"><div class="sec-t">八方磁场（以命卦为中心，上南下北）</div><div class="grid9">';
  PALACE.forEach(p=>{
    if(p.g==='中'){
      h+='<div class="cell mid"><div class="cd">中宫</div><div class="cg">'+me+'</div>'+
         yaoHTML(me,'sm')+
         '<div class="cr" style="font-size:12px">我 · 伏位</div>'+
         '<div class="cl">本命</div></div>';
    }else{
      const r=relation(me,p.g),i=INFO[r];
      h+='<div class="cell"><div class="cd">'+p.d+'</div><div class="cg">'+p.g+'</div>'+
         yaoHTML(p.g,'sm')+
         '<div class="cr" style="color:'+i.c+'">'+r+'</div>'+
         '<div class="cl '+i.cls+'">'+i.lv+'</div></div>';
    }
  });
  h+='</div></div>';

  h+='<div class="card"><div class="sec-t">磁场详解 · 吉凶辨用</div>'+
     '<p class="chart-note" style="margin-top:-4px;margin-bottom:12px">'+
     '吉非全吉，凶非全凶：生气过旺则浮动，五鬼虽凶而利偏才。'+
     '同一磁场，施于伴侣、亲人、同道，其用各异，故分列三项以辨之。</p>';
  PALACE.forEach(p=>{
    if(p.g!=='中')h+=relCard(relation(me,p.g),p.d+' · '+p.g+'宫',me,p.g);
  });
  h+='</div>';

  document.getElementById('s-out').innerHTML=h;
}

/* ---------- ② 两人磁场 ---------- */
function renderPair(){
  const ay=parseInt(document.getElementById('a-year').value,10);
  const by=parseInt(document.getElementById('b-year').value,10);
  const as=document.getElementById('a-sex').value;
  const bs=document.getElementById('b-sex').value;
  if(!ay||!by||ay<1900||ay>2100||by<1900||by>2100){alert('请输入 1900–2100 之间的年份');return;}

  const an=calc(ay,as),bn=calc(by,bs);
  const ag=GUA[an],bg=GUA[bn];
  const r=relation(ag,bg),i=INFO[r];
  const aE=isEast(an),bE=isEast(bn);

  let h='<div class="card"><div class="pair-wrap">'+
    '<div class="pair-g"><div class="pg">'+ag+'</div>'+yaoHTML(ag,'md')+
    '<div class="pd">'+an+' 宫</div>'+
    '<div class="pp">'+ay+'年 '+(as==='male'?'男':'女')+' · '+(aE?'东四':'西四')+'</div></div>'+
    '<div class="pair-op">配</div>'+
    '<div class="pair-g"><div class="pg">'+bg+'</div>'+yaoHTML(bg,'md')+
    '<div class="pd">'+bn+' 宫</div>'+
    '<div class="pp">'+by+'年 '+(bs==='male'?'男':'女')+' · '+(bE?'东四':'西四')+'</div></div>'+
    '</div>';

  h+='<div class="pair-res"><div class="pr-r" style="color:'+i.c+'">'+r+'</div>'+
     '<div><span class="rel-lv '+i.cls+'">'+i.lv+' · '+i.star+'</span></div>'+
     '<div class="pr-d">'+i.tx+'</div>'+
     '<div class="pr-u">'+(r==='伏位'
        ? '二人同卦，五行比和，性情相近，相处平稳而少激荡。'
        : (aE===bE
            ? '二人同属'+(aE?'东四':'西四')+'命，气场相近，为本宫相配之基。'
            : '二人分属东西四命，气场相异，'+(i.good?'然得此星相照，可调而和之。':'又遇此星，宜以方位与距离调和。')))+'</div>'+
     '</div></div>';

  h+='<div class="card"><div class="sec-t">爻变推演 · 磁场之所由生</div>'+
     '<p class="chart-note" style="margin-top:-4px;margin-bottom:13px">'+
     '八宅磁场非凭空而定，乃由两卦爻变而生：'+
     '变初爻为祸害，变二爻为绝命，变三爻为生气；'+
     '初二同变为天医，上下同变为六煞，二三同变为五鬼，三爻全变为延年，全不变则为伏位。'+
     '歌诀「一祸二绝三生气，上下六煞初二医；二三爻变成五鬼，全变之后延年吉」即是此理。</p>'+
     yaoCmp(ag,bg)+
     '<div class="yao-conc">'+ag+' 与 '+bg+'相较，'+yaoDesc(ag,bg)+
     '；依歌诀「'+YAO_VERSE[changedYao(ag,bg)]+'」，是为<b>'+r+'</b>。</div></div>';

  h+='<div class="card"><div class="sec-t">磁场详解 · 吉凶辨用</div>'+relCard(r,'',ag,bg)+'</div>';
  document.getElementById('p-out').innerHTML=h;
}

/* ---------- ③ 流年推演 ---------- */
let flowView='chart';

function buildChart(rows,mid){
  const W=680,H=312,L=58,R=662,T=26,B=H-46;
  const PW=R-L,PH=B-T;
  const yOf=v=>T+(3-v)/7*PH;
  const xOf=i=>L+i*PW/(rows.length-1);
  const midI=rows.findIndex(r=>r.yr===mid);

  let s='<svg class="chart" viewBox="0 0 '+W+' '+H+'" xmlns="http://www.w3.org/2000/svg">';
  s+='<rect x="'+L+'" y="'+T+'" width="'+PW+'" height="'+(yOf(0)-T).toFixed(1)+'" fill="#fbf0eb"/>';
  s+='<rect x="'+L+'" y="'+yOf(0).toFixed(1)+'" width="'+PW+'" height="'+(B-yOf(0)).toFixed(1)+'" fill="#fafaf7"/>';
  if(midI>=0){
    s+='<line x1="'+xOf(midI).toFixed(1)+'" y1="'+T+'" x2="'+xOf(midI).toFixed(1)+'" y2="'+B+
       '" stroke="#a67c3d" stroke-width="1" stroke-dasharray="3 3" opacity=".55"/>';
  }
  for(let v=3;v>=-4;v--){
    const y=yOf(v).toFixed(1),z=(v===0);
    s+='<line x1="'+L+'" y1="'+y+'" x2="'+R+'" y2="'+y+'" stroke="'+(z?'#a3543a':'#e6e6df')+
       '" stroke-width="'+(z?1.6:0.8)+'"'+(z?' stroke-dasharray="6 4"':'')+'/>';
    s+='<text x="'+(L-8)+'" y="'+y+'" text-anchor="end" dominant-baseline="central" font-size="11" fill="'+
       (z?'#a3543a':'#8a9499')+'"'+(z?' font-weight="600"':'')+'>'+YLBL[v]+'</text>';
  }
  const pts=rows.map((r,i)=>[xOf(i),yOf(SCORE[r.rel])]);
  s+='<polyline points="'+pts.map(p=>p[0].toFixed(1)+','+p[1].toFixed(1)).join(' ')+
     '" fill="none" stroke="#2c6a7c" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>';
  rows.forEach((r,i)=>{
    const x=pts[i][0].toFixed(1),y=pts[i][1].toFixed(1),c=INFO[r.rel].c,m=(r.yr===mid);
    if(m)s+='<circle cx="'+x+'" cy="'+y+'" r="7.5" fill="'+c+'" stroke="#fff" stroke-width="2.5"/>';
    else s+='<circle cx="'+x+'" cy="'+y+'" r="3.6" fill="'+c+'"/>';
  });
  rows.forEach((r,i)=>{
    const m=(r.yr===mid);
    s+='<text x="'+pts[i][0].toFixed(1)+'" y="'+(B+17)+'" text-anchor="middle" font-size="11" fill="'+
       (m?'#a3543a':'#8a9499')+'"'+(m?' font-weight="600"':'')+'>'+String(r.yr).slice(2)+'</text>';
  });
  s+='</svg>';
  return s;
}

function buildTable(rows,mid){
  let s='<div class="tb-wrap"><table class="yr-tb">'+
    '<thead><tr><th>年份</th><th>年星</th><th>流年卦</th><th>磁场</th><th>吉凶</th></tr></thead><tbody>';
  rows.forEach(r=>{
    const i=INFO[r.rel];
    s+='<tr'+(r.yr===mid?' class="now"':'')+'><td class="y">'+r.yr+(r.yr===mid?' ●':'')+'</td>'+
       '<td class="lv">'+(r.star===5?'<b class="wh">五黄</b>':STAR_NAME[r.star])+'</td>'+
       '<td class="g">'+yaoHTML(r.gua,'sm')+'<span>'+r.gua+'</span></td>'+
       '<td>'+r.rel+'</td>'+
       '<td><span class="rv '+i.cls+'">'+i.lv+'</span></td></tr>';
  });
  return s+'</tbody></table></div>';
}

function renderFlow(){
  const y=parseInt(document.getElementById('f-year').value,10);
  const mid=parseInt(document.getElementById('f-mid').value,10);
  const sex=document.getElementById('f-sex').value;
  if(!y||!mid||y<1900||y>2100||mid<1900||mid>2100){alert('请输入 1900–2100 之间的年份');return;}

  const me=GUA[calc(y,sex)];
  const rows=[];
  for(let yr=mid-10;yr<=mid+10;yr++){
    rows.push({yr:yr,star:yearStar(yr),gua:guaOf(yr,sex),rel:relation(me,guaOf(yr,sex))});
  }
  let good=0;
  rows.forEach(r=>{if(INFO[r.rel].good)good++;});

  let h=hero(y,sex,'本命 '+me+'卦，逐年起卦相参，观流年磁场消长');
  h+='<div class="card"><div class="sec-t">'+(mid-10)+' – '+(mid+10)+' 流年推演'+
     '<span style="margin-left:auto"><span class="seg">'+
     '<button class="seg-b'+(flowView==='chart'?' on':'')+'" data-v="chart">折线图</button>'+
     '<button class="seg-b'+(flowView==='list'?' on':'')+'" data-v="list">列表</button>'+
     '</span></span></div>';

  if(flowView==='chart'){
    h+='<div class="chart-wrap">'+buildChart(rows,mid)+'</div>'+
       '<p class="chart-note">横轴为年份（后两位），纵轴为吉凶八阶。'+
       '朱砂横线以上为吉，分大吉、中吉、小吉；以下为凶，分小凶、次凶、大凶、至凶。'+
       '中心年以大点标出，并引金色竖线贯穿。'+
       '流年卦依本人性别推演：男命 11 − 年份数字根，女命 1900 年代 4+、2000 年起 3+ 年份数字根；遇 5 男寄坤、女寄艮。</p>'+
       '<p class="scroll-tip">← 左右滑动可查看全部年份 →</p>';
  }else{
    h+=buildTable(rows,mid);
  }

  const wh=rows.filter(r=>r.star===5).map(r=>r.yr);
  if(wh.length){
    h+='<p class="chart-note" style="margin-top:10px"><b class="wh">五黄</b>入中之年（'+
       wh.join('、')+'）：中宫无卦，已按男寄坤、女寄艮并入流年卦；'+
       '传统上此年忌动土、搬迁、开业、远行，宜静守祈福。</p>';
  }

  h+='<div class="stat"><span>吉年 <b>'+good+'</b> 载</span><span>凶年 <b>'+(rows.length-good)+
     '</b> 载</span><span>共 <b>'+rows.length+'</b> 载</span>'+
     '<span style="color:var(--ink3)">● 为中心年</span></div></div>';

  document.getElementById('f-out').innerHTML=h;
}

/* ---------- 事件绑定 ---------- */
function bindUI(){
  /* 标签页 */
  document.querySelectorAll('.tab').forEach(t=>{
    t.addEventListener('click',()=>{
      document.querySelectorAll('.tab').forEach(x=>x.classList.remove('on'));
      document.querySelectorAll('.panel').forEach(x=>x.classList.remove('on'));
      t.classList.add('on');
      document.getElementById('p-'+t.dataset.p).classList.add('on');
    });
  });

  document.getElementById('s-go').addEventListener('click',renderSingle);
  document.getElementById('p-go').addEventListener('click',renderPair);
  document.getElementById('f-go').addEventListener('click',renderFlow);

  /* 折线图 / 列表 切换（事件委托，容器不重建） */
  document.getElementById('f-out').addEventListener('click',e=>{
    const b=e.target.closest('.seg-b');
    if(!b)return;
    flowView=b.dataset.v;
    renderFlow();
  });

  /* 回车即算 */
  ['s-year','s-sex'].forEach(id=>document.getElementById(id).addEventListener('keydown',e=>{if(e.key==='Enter')renderSingle();}));
  ['a-year','a-sex','b-year','b-sex'].forEach(id=>document.getElementById(id).addEventListener('keydown',e=>{if(e.key==='Enter')renderPair();}));
  ['f-year','f-sex','f-mid'].forEach(id=>document.getElementById(id).addEventListener('keydown',e=>{if(e.key==='Enter')renderFlow();}));

  /* 免责声明折叠（记住用户选择） */
  const disc=document.getElementById('disc');
  if(disc){
    const KEY='tl-disc-open';
    try{if(localStorage.getItem(KEY)==='0')disc.classList.remove('open');}catch(e){}
    disc.querySelector('.disc-h').addEventListener('click',()=>{
      disc.classList.toggle('open');
      try{localStorage.setItem(KEY,disc.classList.contains('open')?'1':'0');}catch(e){}
    });
  }
}

/* ---------- 初始化 ---------- */
(function init(){
  /* 中心年份默认取今年 */
  const midEl=document.getElementById('f-mid');
  if(midEl)midEl.value=new Date().getFullYear();
  bindUI();
  renderSingle();
})();
