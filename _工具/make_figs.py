# -*- coding: utf-8 -*-
"""生成正文配图（SVG）。

约定：
- 输出到 _数据/图片/，文件名 fig-{线}-{页序}-{图号}.svg（线用 1..6，避免 URL 里出现罗马数字）。
- md 里把 `![图 X-Y｜标题](fig:X-Y)` 换成 `![图 X-Y｜标题](图片/fig-….svg)`，
  同时删掉紧随其后的「绘制要点」整段；build.py 只复制被引用的图。
- 画布按提示词四档：13×10→1300×1000，10×13→1000×1300，15×9→1500×900，16×7→1600×700。
- 方位按提示词画（多数为上北下南），图角小字注明，免得与站点罗盘的「上南下北」混读。
"""
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_数据", "图片")

PAPER = "#f7f2e4"
PAPER2 = "#efe6d0"
INK = "#2b2a25"
INK2 = "#5f5849"
INK3 = "#8d8471"
WATER = "#2f6076"
SAND = "#9c4b33"
GOLD = "#a67c33"
LINE = "#c3b79b"
SERIF = "'Songti SC','Noto Serif CJK SC','Source Han Serif SC',serif"

FIG_DEFS = """
<defs>
  <filter id="grain" x="0" y="0" width="100%" height="100%">
    <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="7"/>
    <feColorMatrix type="saturate" values="0"/>
    <feComponentTransfer><feFuncA type="linear" slope="0.05"/></feComponentTransfer>
  </filter>
  <marker id="ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M0,1 L10,5 L0,9 z" fill="currentColor"/>
  </marker>
  <marker id="dot" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="6" markerHeight="6">
    <circle cx="4" cy="4" r="3" fill="currentColor"/>
  </marker>
</defs>
"""


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def T(x, y, s, size=24, fill=INK, anchor="middle", weight=400, ls=1.4, opacity=1, rotate=None):
    tr = f' transform="rotate({rotate} {x} {y})"' if rotate is not None else ""
    return (f'<text x="{x}" y="{y}" font-family="{SERIF}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" '
            f'letter-spacing="{ls}" opacity="{opacity}"{tr}>{esc(s)}</text>')


def poly(pts, fill="none", stroke=INK, sw=2, opacity=1, dash=None, close=False):
    d = "M" + " L".join(f"{x},{y}" for x, y in pts) + (" Z" if close else "")
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
            f'opacity="{opacity}" stroke-linejoin="round" stroke-linecap="round"{da}/>')


def line(x1, y1, x2, y2, color=INK, sw=2, dash=None, opacity=1, marker=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    mk = f' marker-end="url(#{marker})"' if marker else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{sw}" opacity="{opacity}" stroke-linecap="round"{da}{mk}/>')


def polar(cx, cy, r, ang):
    a = math.radians(ang)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def sector(cx, cy, r, a1, a2, fill, opacity=0.9):
    x1, y1 = polar(cx, cy, r, a1)
    x2, y2 = polar(cx, cy, r, a2)
    large = 1 if abs(a2 - a1) > 180 else 0
    return (f'<path d="M{cx},{cy} L{x1:.2f},{y1:.2f} A{r},{r} 0 {large} 1 '
            f'{x2:.2f},{y2:.2f} Z" fill="{fill}" opacity="{opacity}" '
            f'stroke="{INK}" stroke-width="1.6" stroke-linejoin="round"/>')


def mount(cx, base, w=54, h=34, fill=SAND, opacity=0.85):
    """三峰山形，底边中点在 (cx, base)。"""
    return (f'<path d="M{cx-w/2},{base} L{cx-w*0.2},{base-h*0.55} L{cx-w*0.06},{base-h*0.4} '
            f'L{cx},{base-h} L{cx+w*0.12},{base-h*0.45} L{cx+w*0.24},{base-h*0.58} '
            f'L{cx+w/2},{base} Z" fill="{fill}" opacity="{opacity}" '
            f'stroke="{INK}" stroke-width="1.4" stroke-linejoin="round"/>')


def water(x, y, w=90, color=WATER, sw=2.4):
    """三道水纹。"""
    seg = w / 3
    out = []
    for k in range(3):
        yy = y + k * 9
        d = (f"M{x},{yy} q{seg*0.25},-6 {seg*0.5},0 t{seg*0.5},0 "
             f"q{seg*0.25},-6 {seg*0.5},0 t{seg*0.5},0")
        out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" '
                   f'opacity="0.85" stroke-linecap="round"/>')
    return "".join(out)


def frame(w, h, note="上北下南"):
    s = [f'<rect width="{w}" height="{h}" fill="{PAPER}"/>',
         f'<rect width="{w}" height="{h}" fill="{PAPER2}" opacity="0.35"/>',
         f'<rect width="{w}" height="{h}" filter="url(#grain)" opacity="0.55"/>',
         f'<rect x="34" y="34" width="{w-68}" height="{h-68}" fill="none" stroke="{LINE}" stroke-width="1.6"/>',
         f'<rect x="46" y="46" width="{w-92}" height="{h-92}" fill="none" stroke="{LINE}" stroke-width="0.8" opacity="0.75"/>']
    # 四角短饰
    for (x, y, dx, dy) in ((34, 34, 1, 1), (w-34, 34, -1, 1), (34, h-34, 1, -1), (w-34, h-34, -1, -1)):
        s.append(line(x, y, x + 26*dx, y, GOLD, 1.4, opacity=0.7))
        s.append(line(x, y, x, y + 26*dy, GOLD, 1.4, opacity=0.7))
    if note:
        s.append(T(w-58, h-56, f"方位：{note}", 16, INK3, "end", ls=1))
    return "".join(s)


def svg(w, h, body, note="上北下南"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}">{FIG_DEFS}{frame(w, h, note)}{body}</svg>')


def save(name, s):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    open(p, "w", encoding="utf-8").write(s)
    print("写入", os.path.relpath(p, ROOT), len(s))


# ---------------------------------------------------------------- 图 2-01-1-1
def fig_2_01_1_1():
    w, h = 1300, 1000
    cx, cy, R = 650, 820, 520
    b = []
    # 盘缘：两条同心弧，暗示这是方位盘的上半
    for rr, sw, op in ((R + 22, 1.0, 0.7), (R + 8, 1.5, 1)):
        x1, y1 = polar(cx, cy, rr, -124)
        x2, y2 = polar(cx, cy, rr, -56)
        b.append(f'<path d="M{x1:.1f},{y1:.1f} A{rr},{rr} 0 0 1 {x2:.1f},{y2:.1f}" '
                 f'fill="none" stroke="{INK2}" stroke-width="{sw}" opacity="{op}"/>')
    # 正北 45° 扇区：-112.5 → -67.5，三段各 15°
    segs = [("壬", -112.5, -97.5, "#e8d6ce", "337.5°–352.5°"),
            ("子", -97.5, -82.5, "#d6e2e4", "352.5°–7.5°"),
            ("癸", -82.5, -67.5, "#e8d6ce", "7.5°–22.5°")]
    for name, a1, a2, fill, deg in segs:
        b.append(sector(cx, cy, R, a1, a2, fill))
        am = (a1 + a2) / 2
        x, y = polar(cx, cy, R * 0.80, am)
        b.append(T(x, y + 13, name, 36, INK, weight=500, ls=5))
        # 山形符号：半个弧背朝圆心
        mx, my = polar(cx, cy, R * 0.60, am)
        b.append(f'<path d="M{mx-26},{my} A26,26 0 0 1 {mx+26},{my}" fill="none" '
                 f'stroke="{SAND}" stroke-width="2.2" opacity="0.9"/>')
        b.append(line(mx - 32, my, mx + 32, my, SAND, 1.2, opacity=0.5))
    # 段界径向线
    for a in (-112.5, -97.5, -82.5, -67.5):
        x, y = polar(cx, cy, R, a)
        b.append(line(cx, cy, x, y, INK, 1.5))
    # 界外虚线：指向邻卦
    for a, lab in ((-112.5, "亥"), (-67.5, "丑")):
        x1, y1 = polar(cx, cy, R + 6, a)
        x2, y2 = polar(cx, cy, R + 46, a)
        b.append(line(x1, y1, x2, y2, INK2, 1.3, dash="5 5"))
        lx, ly = polar(cx, cy, R + 70, a)
        b.append(T(lx, ly + 7, lab, 23, INK2, ls=3))
    # 方位字
    b.append(T(cx, 238, "正北", 30, INK, weight=500, ls=8))
    b.append(T(250, 268, "正北偏西", 20, INK3, ls=2))
    b.append(T(1050, 268, "正北偏东", 20, INK3, ls=2))
    # 两侧边注
    b.append(T(170, 512, "四十五度一卦", 19, INK3, ls=3))
    b.append(T(170, 544, "十五度一山", 19, INK3, ls=3))
    b.append(T(1130, 512, "界外虚线", 19, INK3, ls=3))
    b.append(T(1130, 544, "所指为邻卦", 19, INK3, ls=3))
    # 底部三列度数
    cols = [(300, "壬", "337.5°–352.5°"), (650, "子", "352.5°–7.5°"), (1000, "癸", "7.5°–22.5°")]
    for x, name, deg in cols:
        b.append(line(x, 866, x, 882, GOLD, 1.2, opacity=0.8))
        b.append(T(x, 916, name + "山", 26, INK, weight=500, ls=3))
        b.append(T(x, 946, deg, 18, GOLD, ls=0.3))
    return svg(w, h, "".join(b))


# ---------------------------------------------------------------- 图 2-01-1-5
def fig_2_01_1_5():
    w, h = 1300, 1000
    cx = 650
    b = []
    # 正北秀峰
    b.append(mount(cx - 20, 340, 280, 200, SAND, 0.9))
    b.append(T(792, 246, "壬砂高大发武贵", 22, INK2, "start", ls=2))
    b.append(T(792, 306, "武", 42, GOLD, "start", weight=500, ls=2))
    b.append(T(cx, 108, "壬山", 25, INK, weight=500, ls=5))
    # 正南水
    b.append(water(cx - 130, 760, 260, WATER, 2.6))
    b.append(T(760, 748, "丙水来对照", 22, INK2, "start", ls=2))
    b.append(T(752, 716, "文", 42, GOLD, "start", weight=500, ls=2))
    b.append(T(cx, 842, "丙山（离）", 25, INK, weight=500, ls=3))
    # 贯通南北的弧线
    b.append(f'<path d="M{cx},{360} C{470},{470} 470,650 {cx},742" fill="none" '
             f'stroke="{INK2}" stroke-width="1.6" stroke-dasharray="6 6" opacity="0.8"/>')
    b.append(f'<circle cx="{cx}" cy="360" r="3.5" fill="{SAND}"/>')
    b.append(f'<circle cx="{cx}" cy="742" r="3.5" fill="{WATER}"/>')
    # 两侧淡注
    b.append(T(250, 520, "本山底气", 19, INK3, ls=3))
    b.append(T(250, 552, "只发得出武", 19, INK3, ls=3))
    b.append(T(1050, 520, "对宫有水", 19, INK3, ls=3))
    b.append(T(1050, 552, "才借得来文", 19, INK3, ls=3))
    return svg(w, h, "".join(b))


# ---------------------------------------------------------------- 图 2-02-2-5
def fig_2_02_2_5():
    w, h = 1300, 1000
    x0, y0, rw, rh = 250, 150, 800, 700
    cx, cy = x0 + rw / 2, y0 + rh / 2
    b = []
    b.append(f'<rect x="{x0}" y="{y0}" width="{rw}" height="{rh}" fill="none" stroke="{INK}" stroke-width="3"/>')
    b.append(f'<rect x="{x0+12}" y="{y0+12}" width="{rw-24}" height="{rh-24}" fill="none" stroke="{LINE}" stroke-width="1"/>')
    # 三圈
    b.append(f'<rect x="{x0+16}" y="{y0+16}" width="{rw-32}" height="{rh-32}" fill="#e9e2cf" opacity="0.55"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="230" fill="#f1ead6" opacity="0.9" stroke="{GOLD}" stroke-width="1.2" stroke-dasharray="5 6"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="72" fill="#dde8e9" stroke="{WATER}" stroke-width="1.6"/>')
    # 凶位与路径
    fx, fy = 960, 790
    b.append(f'<path d="M{fx},{fy} L{cx},{cy}" stroke="{WATER}" stroke-width="3" opacity="0.65"/>')
    b.append(f'<path d="M{fx-16},{fy-16} L{fx+16},{fy+16} M{fx+16},{fy-16} L{fx-16},{fy+16}" stroke="{SAND}" stroke-width="3"/>')
    b.append(T(fx - 6, fy + 44, "凶位", 22, SAND, "end", ls=2))
    # 鱼缸压在路径上
    bx, by = 812, 660
    b.append(f'<g transform="rotate(-24 {bx} {by})">'
             f'<rect x="{bx-56}" y="{by-28}" width="112" height="56" rx="4" fill="#e5eef0" stroke="{WATER}" stroke-width="2"/>'
             + water(bx - 40, by - 6, 80, WATER, 1.8) + '</g>')
    b.append(T(bx - 78, by + 74, "鱼缸 · 阻隔论", 20, INK2, "end", ls=1))
    # 标注
    b.append(T(cx, cy - 10, "天心位", 17, INK, weight=500, ls=1))
    b.append(line(cx + 72, cy - 12, cx + 80, cy - 12, GOLD, 1, opacity=.7))
    b.append(T(cx + 86, cy - 6, "1/10", 13, GOLD, "start", ls=0))
    b.append(T(cx, cy - 252, "化解与过滤", 21, INK2, ls=2))
    b.append(line(cx + 236, cy - 120, cx + 268, cy - 120, GOLD, 1, opacity=.7))
    b.append(T(cx + 280, cy - 114, "1/3", 15, GOLD, "start", ls=0))
    b.append(T(x0 + 120, y0 + 70, "布局点", 22, INK2, "start", ls=2))
    return svg(w, h, "".join(b))


# ---------------------------------------------------------------- 图 2-02-2-6
def fig_2_02_2_6():
    w, h = 1500, 900
    x0, y0, rw, rh = 320, 110, 700, 520
    cut = 160
    b = []
    # 缺角平面（左下切掉一块）
    b.append(f'<path d="M{x0},{y0} L{x0+rw},{y0} L{x0+rw},{y0+rh} L{x0+cut},{y0+rh} '
             f'L{x0},{y0+rh-cut} Z" fill="#efe9d8" stroke="{INK}" stroke-width="2.6"/>')
    b.append(f'<path d="M{x0+cut},{y0+rh} L{x0},{y0+rh-cut}" stroke="{GOLD}" stroke-width="2" stroke-dasharray="7 6"/>')
    b.append(T(x0 - 86, y0 + rh - 96, "坤位", 26, INK, weight=500, ls=4))
    b.append(T(x0 + 10, y0 + rh + 48, "百分之百应凶", 22, SAND, "start", ls=1))
    # 五件补物：竖牌
    items = ["太极符", "神兽", "麒麟", "挂牌", "山海镇"]
    bw, bh, gap = 96, 92, 22
    sx = x0 - 10
    by = 702
    for k, name in enumerate(items):
        x = sx + k * (bw + gap)
        b.append(f'<rect x="{x}" y="{by}" width="{bw}" height="{bh}" rx="4" fill="{PAPER}" stroke="{SAND}" stroke-width="1.6"/>')
        for j, ch in enumerate(name):
            b.append(T(x + bw / 2, by + 30 + j * 26, ch, 20, INK2, ls=0))
    # 弧形箭头：从补物上沿指向缺口
    ax, ay = sx + 2 * (bw + gap) + bw / 2, by - 8
    b.append(f'<path d="M{ax},{ay} C{ax-14},{ay-58} {x0+150},{y0+rh-30} {x0+118},{y0+rh-86}" '
             f'fill="none" stroke="{GOLD}" stroke-width="2.4" marker-end="url(#ar)" color="{GOLD}"/>')
    b.append(T(ax + 180, ay - 26, "让气机动起来", 20, GOLD, "start", ls=1))
    # 右侧解读
    b.append(T(1160, 300, "补的是气机", 24, INK2, ls=4))
    b.append(T(1160, 344, "不是补形状", 24, INK2, ls=4))
    b.append(T(1160, 430, "先看缺角在哪", 20, INK3, ls=2))
    b.append(T(1160, 464, "再看是不是坤位", 20, INK3, ls=2))
    return svg(w, h, "".join(b))


def fig_2_03_3_4():
    w, h = 1300, 1000
    cx, cy, rx, ry = 540, 500, 190, 250
    b = []
    # 左右两半脸
    b.append(f'<path d="M{cx},{cy-ry} A{rx},{ry} 0 0 0 {cx},{cy+ry} Z" fill="#f0ddd6" stroke="{INK}" stroke-width="2.2"/>')
    b.append(f'<path d="M{cx},{cy-ry} A{rx},{ry} 0 0 1 {cx},{cy+ry} Z" fill="#e2e9e8" stroke="{INK}" stroke-width="2.2"/>')
    b.append(line(cx, cy - ry, cx, cy + ry, INK2, 1, dash="5 6"))
    # 五官
    b.append(f'<path d="M{cx-130},{cy-70} Q{cx-80},{cy-92} {cx-24},{cy-76}" fill="none" stroke="{INK}" stroke-width="3"/>')
    b.append(f'<path d="M{cx+24},{cy-76} Q{cx+80},{cy-92} {cx+130},{cy-70}" fill="none" stroke="{INK}" stroke-width="3"/>')
    b.append(f'<ellipse cx="{cx-72}" cy="{cy-26}" rx="26" ry="12" fill="none" stroke="{INK}" stroke-width="2.4"/>')
    b.append(f'<ellipse cx="{cx+72}" cy="{cy-26}" rx="26" ry="12" fill="none" stroke="{INK}" stroke-width="2.4"/>')
    b.append(f'<path d="M{cx},{cy-8} L{cx-12},{cy+70} L{cx+16},{cy+70}" fill="none" stroke="{INK}" stroke-width="2.4"/>')
    b.append(f'<path d="M{cx-96},{cy+140} Q{cx-50},{cy+112} {cx-6},{cy+142}" fill="none" stroke="{INK}" stroke-width="3"/>')
    b.append(f'<path d="M{cx+6},{cy+142} Q{cx+56},{cy+112} {cx+108},{cy+134}" fill="none" stroke="{INK}" stroke-width="3"/>')
    # 左脸痘点
    for dx, dy in ((-120, 10), (-86, 34), (-140, 48), (-104, 66), (-62, 20), (-150, 80), (-72, 88), (-116, 100)):
        b.append(f'<circle cx="{cx+dx}" cy="{cy+dy}" r="4" fill="{SAND}" opacity="0.85"/>')
    # 右侧两个小方框
    for yy, name in ((330, "卫生间"), (540, "洗手池")):
        b.append(f'<rect x="880" y="{yy}" width="180" height="120" rx="4" fill="{PAPER}" stroke="{INK2}" stroke-width="1.6"/>')
        b.append(T(970, yy + 108, name, 20, INK2, ls=2))
    b.append(f'<circle cx="970" cy="372" r="18" fill="none" stroke="{WATER}" stroke-width="2"/>')
    b.append(f'<path d="M970,354 L970,336 Q970,326 980,326" fill="none" stroke="{WATER}" stroke-width="2"/>')
    b.append(f'<rect x="936" y="600" width="68" height="34" rx="6" fill="none" stroke="{WATER}" stroke-width="2"/>')
    b.append(f'<path d="M970,600 L970,580" stroke="{WATER}" stroke-width="2"/>')
    b.append(line(cx + rx, cy - 10, 880, 390, INK3, 1.2, dash="4 5"))
    b.append(line(cx + rx, cy + 10, 880, 600, INK3, 1.2, dash="4 5"))
    b.append(T(820, 300, "甲乙两方", 21, GOLD, ls=2))
    # 标注
    b.append(T(330, 360, "长痘", 22, SAND, "end", ls=2))
    b.append(T(310, 700, "微表情别扭", 22, SAND, "end", ls=1))
    return svg(w, h, "".join(b), note="")


# ---------------------------------------------------------------- 图 2-03-3-6
def fig_2_03_3_6():
    w, h = 1600, 700
    b = []
    xs = [330, 800, 1270]
    names = [("乙山", "小神"), ("甲山", "中神"), ("卯山", "大神")]
    for x, (nm, shen) in zip(xs, names):
        b.append(mount(x, 440, 320, 170, SAND, 0.85))
        b.append(T(x, 240, nm, 28, INK, weight=500, ls=4))
        b.append(T(x, 500, shen, 24, GOLD, ls=4))
    # 水线：逐段加粗
    y = 470
    b.append(f'<path d="M180,{y} Q220,{y-16} 260,{y} T340,{y}" fill="none" stroke="{WATER}" stroke-width="4" stroke-linecap="round"/>')
    b.append(f'<path d="M340,{y} Q430,{y-18} 520,{y} T620,{y} T720,{y} T800,{y}" fill="none" stroke="{WATER}" stroke-width="12" stroke-linecap="round"/>')
    b.append(f'<path d="M800,{y} Q880,{y-20} 960,{y} T1060,{y} T1160,{y} T1260,{y}" fill="none" stroke="{WATER}" stroke-width="12" stroke-linecap="round"/>')
    b.append(f'<path d="M1260,{y} Q1320,{y-10} 1380,{y}" fill="none" stroke="{WATER}" stroke-width="16" stroke-linecap="round"/>')
    b.append(f'<path d="M1378,{y-6} q10,14 20,0 q10,-14 20,0" fill="none" stroke="{WATER}" stroke-width="3"/>')
    b.append(T(1452, 452, "留财", 26, GOLD, "start", weight=500, ls=3))
    b.append(T(800, 626, "小神起 · 中神过 · 大神收", 22, INK3, ls=3))
    return svg(w, h, "".join(b), note="")


# ---------------------------------------------------------------- 图 1-01-1-1
def fig_1_01_1_1():
    w, h = 1300, 1000
    cx, cy, R = 650, 500, 340
    b = []
    b.append(f'<rect x="250" y="100" width="800" height="800" fill="none" stroke="{LINE}" stroke-width="1.4"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{INK2}" stroke-width="1.6"/>')
    # 四格：上北下南，东右、南上、西左、北下；春东 夏南 秋西 冬北
    segs = [("春", -45, 45, "#dfe8dc"), ("夏", 45, 135, "#ecd8d2"),
            ("秋", 135, 225, "#f3eedf"), ("冬", 225, 315, "#d9d9d3")]
    for name, a1, a2, fill in segs:
        b.append(sector(cx, cy, R, a1, a2, fill, 0.75))
        am = math.radians((a1 + a2) / 2)
        b.append(T(cx + R * 0.62 * math.cos(am), cy + R * 0.62 * math.sin(am) + 10, name, 34, INK, weight=500, ls=4))
    for a in (0, 90, 180, 270):
        x, y = polar(cx, cy, R, a)
        b.append(line(cx, cy, x, y, INK2, 1.2, opacity=0.8))
    # 北斗七星：天枢、天璇、天玑、天权 四星成斗，玉衡、开阳、摇光 三星成柄。
    # 柄头（摇光）向东，对应"斗柄指东为春"，不能斜到东南去。
    dou = [(392, 352), (466, 324), (508, 382), (444, 420)]
    bing = [(518, 434), (596, 440), (672, 434)]
    for quad in (dou, bing):
        for i in range(len(quad) - 1):
            b.append(line(*quad[i], *quad[i + 1], INK, 1.6, opacity=0.9))
    b.append(line(*dou[3], *dou[0], INK, 1.6, opacity=0.9))
    b.append(line(*dou[3], *bing[0], INK, 1.6, opacity=0.9))
    for x, y in dou + bing:
        b.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{INK}"/>')
    b.append(T(498, 302, "北斗七星", 19, INK2, "start", ls=1))
    # 斗柄指向正东：沿柄的延长线，落在"春"扇区的正中
    b.append(f'<path d="M672,434 L800,434" stroke="{GOLD}" stroke-width="3" marker-end="url(#ar)" color="{GOLD}"/>')
    # 盘缘四正
    b.append(T(cx, 78, "北", 24, INK2, ls=3))
    b.append(T(cx, 958, "南", 24, INK2, ls=3))
    b.append(T(206, cy + 8, "西", 24, INK2, ls=3))
    b.append(T(1094, cy + 8, "东", 24, INK2, ls=3))
    return svg(w, h, "".join(b))


# ---------------------------------------------------------------- 图 1-03-3-1
def fig_1_03_3_1():
    w, h = 1000, 1300
    cx = 400
    b = []
    mts = [("太祖山", 300, 90, 340), ("少祖山", 470, 300, 270),
           ("祖山", 650, 520, 200), ("父母山", 820, 730, 150)]
    for name, base, top, width in mts:
        b.append(mount(cx - 40, base, width, base - top, SAND, 0.8))
        b.append(T(190, (base + top) / 2 + 8, name, 26, INK, "end", weight=500, ls=4))
    # 管道
    b.append(f'<path d="M{cx-170},{300} C{cx-140},560 {cx-90},800 {cx-30},980" fill="none" stroke="{INK}" stroke-width="2.2"/>')
    b.append(f'<path d="M{cx+130},{300} C{cx+100},560 {cx+50},800 {cx+10},980" fill="none" stroke="{INK}" stroke-width="2.2"/>')
    # 穴场
    b.append(f'<ellipse cx="{cx-10}" cy="1010" rx="52" ry="30" fill="#e8dfc6" stroke="{GOLD}" stroke-width="2"/>')
    b.append(T(cx - 10, 1082, "穴场", 26, GOLD, weight=500, ls=5))
    # 右侧三格
    slots = [("门", 260), ("主", 450), ("灶", 640)]
    for name, y in slots:
        b.append(f'<rect x="720" y="{y}" width="160" height="92" rx="3" fill="{PAPER}" stroke="{GOLD}" stroke-width="1.6"/>')
        b.append(T(800, y + 62, name, 32, INK, weight=500, ls=4))
    b.append(line(690, 306, 720, 306, INK3, 1.2, dash="4 5"))
    b.append(line(660, 470, 720, 496, INK3, 1.2, dash="4 5"))
    b.append(line(620, 650, 720, 686, INK3, 1.2, dash="4 5"))
    b.append(T(800, 810, "同一条管道的三个接口", 19, INK3, ls=1))
    return svg(w, h, "".join(b), note="")


# ---------------------------------------------------------------- 图 1-11-11-6
def fig_1_11_11_6():
    w, h = 1600, 700
    b = []
    items = ["乙水", "肝郁气滞", "情怀太重", "红杏出墙"]
    bw, bh, gap = 230, 120, 34
    x = 96
    y = 290
    for i, name in enumerate(items):
        b.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="3" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>')
        b.append(T(x + bw / 2, y + bh / 2 + 11, name, 27, INK, weight=500, ls=3))
        if i < len(items) - 1:
            b.append(line(x + bw, y + bh / 2, x + bw + gap - 4, y + bh / 2, INK, 2, marker="ar"))
        x += bw + gap
    # 虚线框与链断开
    x += 26
    b.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="3" fill="none" '
             f'stroke="{SAND}" stroke-width="2" stroke-dasharray="8 7"/>')
    b.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="3" fill="none" stroke="{GOLD}" stroke-width="1"/>')
    b.append(T(x + bw / 2, y + 52, "不报偷情", 24, INK2, ls=2))
    b.append(T(x + bw / 2, y + 88, "报人", 24, SAND, ls=4))
    # 断口
    b.append(line(x - 22, y + bh / 2, x - 6, y + bh / 2, SAND, 2, dash="3 6"))
    return svg(w, h, "".join(b), note="")


# ---------------------------------------------------------------- 图 1-02-2-5
def fig_1_02_2_5():
    w, h = 1300, 1000
    x0, y0, rw, rh = 290, 140, 720, 720
    cx, cy = x0 + rw / 2, y0 + rh / 2
    r = 230
    b = []
    b.append(f'<rect x="{x0}" y="{y0}" width="{rw}" height="{rh}" fill="none" stroke="{INK}" stroke-width="3"/>')
    b.append(f'<rect x="{x0+12}" y="{y0+12}" width="{rw-24}" height="{rh-24}" fill="none" stroke="{LINE}" stroke-width="1"/>')
    # 环形路径：厨房 → 绕过上方、左侧、下方 → 鱼缸（赭红，火气浓）
    x1, y1 = polar(cx, cy, r, -45)
    x2, y2 = polar(cx, cy, r, 105)
    b.append(f'<path d="M{x1:.1f},{y1:.1f} A{r},{r} 0 1 0 {x2:.1f},{y2:.1f}" '
             f'fill="none" stroke="{SAND}" stroke-width="5" opacity="0.8"/>')
    # 鱼缸 → 右下 → 回厨房（墨青，转淡）
    b.append(f'<path d="M{x2:.1f},{y2:.1f} A{r},{r} 0 0 0 {x1:.1f},{y1:.1f}" '
             f'fill="none" stroke="{WATER}" stroke-width="4" opacity="0.75" '
             f'marker-end="url(#ar)" color="{WATER}"/>')
    # 逆时针弧箭头
    ax1, ay1 = polar(cx, cy, r + 34, -150)
    ax2, ay2 = polar(cx, cy, r + 34, -186)
    b.append(f'<path d="M{ax1:.1f},{ay1:.1f} A{r+34},{r+34} 0 0 0 {ax2:.1f},{ay2:.1f}" '
             f'fill="none" stroke="{GOLD}" stroke-width="1.8" marker-end="url(#ar)" color="{GOLD}"/>')
    b.append(T(cx - 208, cy - 262, "逆时针", 21, GOLD, "end", ls=3))
    # 天心位
    b.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{INK}"/>')
    b.append(T(cx, cy + 42, "天心位", 22, INK, weight=500, ls=3))
    # 东北厨房
    kx, ky = x0 + rw - 178, y0 + 44
    b.append(f'<rect x="{kx}" y="{ky}" width="146" height="130" fill="#f0ddd6" stroke="{SAND}" stroke-width="2"/>')
    b.append(f'<path d="M{kx+50},{ky+96} q23,-40 46,0 q-14,22 -23,34 q-9,-12 -23,-34 Z" fill="{SAND}" opacity="0.85"/>')
    b.append(T(kx + 73, ky + 26, "厨房", 21, INK2, ls=2))
    b.append(T(kx + 73, ky - 14, "东北", 21, INK2, ls=3))
    # 鱼缸压在路径上
    bx, by = x2, y2
    b.append(f'<g transform="rotate(-12 {bx} {by})">'
             f'<rect x="{bx-62}" y="{by-28}" width="124" height="56" rx="4" fill="#e5eef0" stroke="{WATER}" stroke-width="2"/>'
             + water(bx - 46, by - 6, 92, WATER, 1.8) + '</g>')
    b.append(T(bx - 78, by + 46, "挡", 24, GOLD, "end", weight=500, ls=2))
    b.append(T(bx - 10, by + 72, "过缸转淡", 19, INK3, ls=2))
    return svg(w, h, "".join(b))


# -*- coding: utf-8 -*-
# ---------------------------------------------------------------- Ⅰ 第1讲

def _num_pair(x, y, a, b, size=42, gap=52, color=INK):
    return T(x, y - gap / 2 + size * 0.34, a, size, color, weight=500, ls=0) + \
           T(x, y + gap / 2 + size * 0.34, b, size, color, weight=500, ls=0)


def _hetu(x0, y0, side, center=("五", "十"), top=None, cnote="土", tnote="", omit_bottom=False,
          bottom=None, bnote=""):
    b = [f'<rect x="{x0}" y="{y0}" width="{side}" height="{side}" fill="#fbf7ea" stroke="{INK}" stroke-width="2.4"/>']
    cx, cy = x0 + side / 2, y0 + side / 2
    d = side * 0.24
    b.append(_num_pair(cx, cy, center[0], center[1], 48, 56))
    if cnote:
        b.append(T(cx + 56, cy - 22, cnote, 20, SAND if cnote == "土" else WATER, "start", ls=2))
    for (px, py), pair, key in (((cx, cy - d), ("二", "七"), "t"), ((cx, cy + d), ("一", "六"), "b"),
                                ((cx - d, cy), ("三", "八"), "l"), ((cx + d, cy), ("四", "九"), "r")):
        if key == "b" and omit_bottom:
            continue
        b.append(_num_pair(px, py, pair[0], pair[1], 40, 48))
    if top:
        ty = y0 + 56
        b.append(T(cx - 40, ty, top[0], 38, SAND, weight=500, ls=0))
        b.append(T(cx + 40, ty, top[1], 38, SAND, weight=500, ls=0))
        b.append(T(cx + 104, ty + 6, tnote, 22, SAND, "start", ls=2))
    # 北位（下沿）：河图、易龙图都按上南下北排，北在下不在上
    if bottom:
        by = y0 + side - 62
        b.append(_num_pair(cx, by, bottom[0], bottom[1], 40, 48, color=SAND))
        b.append(T(cx + 104, by + 6, bnote, 22, SAND, "start", ls=2))
    return "".join(b)


def fig_1_01_1_2():
    w, h = 1500, 900
    b = []
    side = 520
    y0 = 200
    b.append(_hetu(150, y0, side, ("五", "十"), None, "土"))
    b.append(T(150 + side / 2, y0 - 44, "南", 23, INK2, weight=500, ls=4))
    b.append(T(150 + side / 2, y0 + side + 44, "北", 23, INK2, weight=500, ls=4))
    b.append(T(150 + side / 2, 824, "河图", 30, INK, weight=500, ls=8))
    b.append(T(150 + side / 2, 856, "五、十居中央，土在中", 20, INK3, ls=2))
    # 易龙图：一六入中，五十退到下沿（北），不是上沿
    b.append(_hetu(830, y0, side, ("一", "六"), None, "水", "", omit_bottom=True,
                   bottom=("五", "十"), bnote="土"))
    b.append(T(830 + side / 2, y0 - 44, "南", 23, INK2, weight=500, ls=4))
    b.append(T(830 + side / 2, y0 + side + 44, "北", 23, INK2, weight=500, ls=4))
    b.append(T(830 + side / 2, 824, "易龙图", 30, INK, weight=500, ls=8))
    b.append(T(830 + side / 2, 856, "中央让给水，土退到下沿", 20, INK3, ls=2))
    b.append(line(690, 392, 812, 392, GOLD, 2, marker="ar"))
    b.append(line(812, 492, 690, 492, GOLD, 2, marker="ar"))
    b.append(T(751, 364, "对调", 20, GOLD, ls=2))
    b.append(T(751, 546, "五、十 ↔ 一、六", 18, INK3, ls=0))
    return svg(w, h, "".join(b), note="上南下北")


def fig_1_01_1_3():
    w, h = 1000, 1300
    b = []
    xs, y0, gap = 340, 230, 122
    for i, ch in enumerate(["一", "三", "五", "七", "九"]):
        y = y0 + i * gap
        b.append(T(xs, y, ch, 62, INK, weight=500, ls=0))
        b.append(T(xs + 96, y - 8, "天", 19, INK3, "start", ls=2))
    ly = y0 + 4 * gap + 96
    b.append(line(206, ly, 474, ly, INK, 2.4))
    b.append(T(xs, ly + 96, "25", 78, GOLD, weight=500, ls=0))
    b.append(T(xs, ly + 132, "一加三加五加七加九", 19, INK3, ls=1))
    # 斜线：25 → 24，箭头落在 24 左上

    ax, ay, bx, by = 402, ly + 158, 742, 1120
    b.append(line(ax, ay, bx, by, GOLD, 2.2, marker="ar"))
    b.append(T(818, 1180, "24", 88, GOLD, weight=500, ls=0))
    b.append(T(818, 1222, "二十四山", 22, INK2, ls=4))
    mx, my = (ax + bx) / 2, (ay + by) / 2
    b.append(f'<circle cx="{mx}" cy="{my}" r="48" fill="{PAPER}" stroke="{SAND}" stroke-width="2"/>')
    b.append(T(mx, my + 19, "一", 52, INK, weight=500, ls=0))
    b.append(line(mx - 46, my + 44, mx + 46, my - 34, SAND, 3))
    # 旁证别悬在右侧空白里：提到图顶做眉注，圆里只留红圈划掉的"一"
    b.append(T(500, 112, "旁证：一加六等于七，即北斗七星", 20, INK3, ls=2))
    b.append(T(150, 1244, "天数相加得二十五，去掉居中不用的一，余二十四", 20, INK3, "start", ls=1))
    return svg(w, h, "".join(b), note="不标方位")


def _shrine(cx, base, k=1.0):
    def n(v): return v * k
    s = [f'<rect x="{cx-n(50)}" y="{base-n(14)}" width="{n(100)}" height="{n(16)}" fill="#e8ddc6" stroke="{INK2}" stroke-width="1.6"/>',
         f'<rect x="{cx-n(38)}" y="{base-n(62)}" width="{n(76)}" height="{n(48)}" fill="#f3ecda" stroke="{INK2}" stroke-width="1.6"/>']
    for kk in (-20, 0, 20):
        s.append(line(cx + n(kk), base - n(56), cx + n(kk), base - n(16), INK3, 2))
    s.append(f'<path d="M{cx-n(58)},{base-n(62)} L{cx},{base-n(98)} L{cx+n(58)},{base-n(62)} Z" fill="{SAND}" opacity="0.85" stroke="{INK2}" stroke-width="1.6"/>')
    return "".join(s)


def _wind(x1, y1, x2, y2, color=SAND):
    s = [line(x1, y1, x2, y2, color, 3.4, marker="ar")]
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L
    for t in (0.18, 0.28, 0.38):
        px, py = x1 + dx * t, y1 + dy * t
        for sg in (-1, 1):
            ex, ey = px + dx * 0.16, py + dy * 0.16
            mx_, my_ = (px + ex) / 2 + nx * sg * 14, (py + ey) / 2 + ny * sg * 14
            s.append(f'<path d="M{px+nx*sg*10:.1f},{py+ny*sg*10:.1f} Q{mx_:.1f},{my_:.1f} '
                     f'{ex+nx*sg*10:.1f},{ey+ny*sg*10:.1f}" fill="none" stroke="{color}" '
                     f'stroke-width="2" opacity="0.7" stroke-linecap="round"/>')
    return "".join(s)


def _tag(x, y, text, w=96, h=42):
    return (f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx="3" fill="{PAPER}" '
            f'stroke="{GOLD}" stroke-width="1.6"/>' + T(x, y + 8, text, 21, INK, ls=2))


def fig_1_01_1_4():
    w, h = 1300, 1000
    cx, cy, R = 470, 540, 358
    b = [f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="#fbf7ea" stroke="{LINE}" stroke-width="2"/>',
         f'<circle cx="{cx}" cy="{cy}" r="{R-16}" fill="none" stroke="{LINE}" stroke-width="0.9" opacity="0.8"/>']
    for a in range(0, 360, 45):
        b.append(line(*polar(cx, cy, R - 16, a), *polar(cx, cy, R, a), INK3, 1.2, opacity=0.7))
    sx, sy = cx, cy - 86
    b.append(_shrine(sx, sy + 96, 1.3))
    b.append(T(sx + 108, sy + 44, "牛头山", 25, INK, "start", weight=500, ls=3))
    wx, wy = polar(cx, cy, R - 34, 136)
    b.append(_wind(wx, wy, sx - 52, sy + 54))
    b.append(T(wx + 30, wy + 4, "坤风直射", 21, SAND, "start", ls=2))
    ny = cy - R + 34
    # 水要一直流到宅前，不能停在半空；波浪只画在水线上，别压到屋顶
    b.append(line(cx - 40, ny, cx - 40, sy - 60, WATER, 4.6))
    for k in range(3):
        yy = ny + 62 + k * 54
        b.append(f'<path d="M{cx-74},{yy} q13,-9 26,0 t26,0" fill="none" stroke="{WATER}" '
                 f'stroke-width="2" opacity="0.7" stroke-linecap="round"/>')
    b.append(T(cx + 6, ny + 104, "坎水直流", 21, WATER, "start", ls=2))
    b.append(_tag(wx - 10, wy + 104, "西南"))
    b.append(line(wx, wy + 26, wx - 4, wy + 80, GOLD, 1.2, dash="5 6", opacity=0.8))
    b.append(_tag(cx - 52, ny - 46, "正北"))
    # 注记横排：竖排侧躺字读起来要歪头，中文竖排应字字正立
    b.append(line(848, 220, 848, 700, LINE, 1.2, dash="6 8", opacity=0.8))
    b.append(T(874, 240, "两年 · 两处来风", 19, INK3, "start", ls=2))
    b.append(T(874, 288, "1048 年戊子，子应坎", 22, INK2, "start", ls=1))
    b.append(T(874, 330, "1127 年丁未，未应坤", 22, INK2, "start", ls=1))
    b.append(T(874, 384, "王朝崩于子年与未年", 19, INK3, "start", ls=1))
    b.append(T(874, 420, "实质亡于坤方", 19, SAND, "start", ls=2))
    return svg(w, h, "".join(b), note="上北下南")


def _tube(x, mouth, length, wide=58):
    s = [f'<rect x="{x}" y="{mouth}" width="{wide}" height="{length}" fill="#f6efdc" stroke="{INK2}" stroke-width="1.8"/>']
    for k, ch in enumerate("葭莩"):
        s.append(T(x + wide / 2, mouth + length * 0.46 + k * 23, ch, 17, INK2, ls=0))
    s.append(f'<rect x="{x-3}" y="{mouth-5}" width="{wide+6}" height="8" fill="{GOLD}" opacity="0.32"/>')
    return "".join(s)


def _hut(x, ground):
    return (f'<path d="M{x-96},{ground-98} L{x},{ground-158} L{x+96},{ground-98} Z" fill="{SAND}" opacity="0.8" stroke="{INK2}" stroke-width="1.8"/>'
            f'<rect x="{x-72}" y="{ground-98}" width="144" height="98" fill="#f3ecda" stroke="{INK2}" stroke-width="1.8"/>'
            f'<rect x="{x-23}" y="{ground-56}" width="46" height="56" fill="{PAPER2}" stroke="{INK3}" stroke-width="1.4"/>')


def fig_1_01_1_5():
    w, h = 1600, 700
    b = []
    gy = 330
    # 土要画成剖面：管子是埋在土里的，不是挂在半空。管口齐地面，管底深浅不一
    b.append(f'<rect x="120" y="{gy}" width="1360" height="300" fill="{SAND}" opacity="0.09"/>')
    for x in range(110, 1500, 30):
        b.append(line(x, gy + 12, x + 44, gy + 298, SAND, 1, opacity=0.12))
    b.append(line(120, gy, 1480, gy, INK, 3))
    b.append(line(120, gy + 300, 1480, gy + 300, INK2, 1.4, opacity=0.5))
    x0, step, wide = 190, 84, 58
    # 管长按三分损益十二律（黄钟 81 → 应钟 42.67）等比映射，不是等差阶梯
    lens = [228, 210, 197, 181, 169, 155, 145, 135, 123, 114, 104, 96]
    for i, ln in enumerate(lens):
        b.append(_tube(x0 + i * step, gy, ln, wide))
    fx = x0 + wide / 2
    b.append(f'<path d="M{fx-26},{gy-16} q4,-26 26,-26 q24,0 26,24 q2,18 -20,18 q-34,2 -32,-16 Z" '
             f'fill="{GOLD}" opacity="0.3"/>')
    for (dx, dy, r, o) in ((2, -46, 7, 0.5), (14, -62, 5, 0.42), (-10, -66, 4, 0.38), (6, -80, 3, 0.3), (-14, -88, 2.5, 0.25)):
        b.append(f'<circle cx="{fx+dx}" cy="{gy+dy}" r="{r}" fill="{GOLD}" opacity="{o}"/>')
    b.append(T(fx + 34, 214, "黄钟", 26, GOLD, "start", weight=500, ls=3))
    b.append(T(fx + 34, 182, "冬至", 22, INK2, "start", ls=3))
    b.append(_hut(1330, gy))
    b.append(T(1424, gy + 96, "遮风避雨", 19, INK3, "end", ls=2))
    b.append(T(x0 + wide / 2, gy + 228 + 46, "最长九寸", 21, INK2, ls=2))
    b.append(T(1186, gy + 96 + 46, "最短四寸六分", 21, INK2, ls=1))
    for k, ch in enumerate("西北阴山"):
        b.append(T(150, 208 + k * 27, ch, 20, INK3, ls=0))
    b.append(T(120, 646, "管口取齐，候地气先动者", 20, INK3, "start", ls=1))
    return svg(w, h, "".join(b), note="不标方位")


def fig_1_01_1_6():
    w, h = 1300, 1000
    b = []
    x0, y0, cell = 290, 130, 236
    # 1 坎 2 坤 3 震 4 巽 喜砂；6 乾 7 兑 8 艮 9 离 喜水（kind: 1=砂 0=水 2=中宫）
    gua = [("巽4", 1), ("离9", 0), ("坤2", 1),
           ("震3", 1), ("中5", 2), ("兑7", 0),
           ("艮8", 0), ("坎1", 1), ("乾6", 0)]
    for k, (name, kind) in enumerate(gua):
        r, c = divmod(k, 3)
        x, y = x0 + c * cell, y0 + r * cell
        b.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="#fbf7ea" stroke="{INK}" stroke-width="2"/>')
        cx, cy = x + cell / 2, y + cell / 2
        if kind == 2:
            b.append(T(cx, cy - 10, "中5", 27, INK3, ls=2))
            b.append(T(cx, cy + 28, "立极", 18, INK3, ls=3))
            continue
        b.append(T(cx, cy - 62, name, 31, GOLD, weight=500, ls=1))
        if kind == 1:
            b.append(mount(cx - 10, cy + 72, 132, 66, SAND, 0.78))
            b.append(T(cx + 62, cy + 44, "砂", 21, GOLD, "start", ls=1))
        else:
            b.append(water(cx - 68, cy + 32, 136, WATER, 2.4))
            b.append(T(cx + 66, cy + 48, "水", 21, GOLD, "start", ls=1))
    b.append(T(x0 + cell * 1.5, 100, "戴九履一，左三右七；二四为肩，六八为足", 21, INK2, ls=1))
    b.append(T(x0, 886, "一、二、三、四喜砂 → 生数往上长", 21, SAND, "start", ls=1))
    b.append(T(x0, 926, "六、七、八、九喜水 → 成数要下降", 21, WATER, "start", ls=1))
    return svg(w, h, "".join(b), note="上南下北")


# ---------------------------------------------------------------- Ⅰ 第2讲

def fig_1_02_2_1():
    w, h = 1500, 900
    b = []
    top = [("巽", "4"), ("震", "3"), ("坎", "1"), ("坤", "2")]
    bot = [("乾", "6"), ("兑", "7"), ("艮", "8"), ("离", "9")]
    cw, ch, x0 = 316, 250, 118
    for row, (items, kind) in enumerate([(top, "sand"), (bot, "water")]):
        y = 112 + row * 374
        for i, (g, n) in enumerate(items):
            x = x0 + i * (cw + 16)
            filled = "#f2e4dc" if kind == "sand" else "#e2ecef"
            b.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" fill="{filled}" stroke="{INK}" stroke-width="2"/>')
            cx, cy = x + cw / 2, y + ch / 2
            b.append(T(x + cw - 24, y + 38, n, 28, GOLD, "end", weight=500, ls=1))
            b.append(T(cx - 14, y + 88, g, 50, INK, weight=500, ls=6))
            if kind == "sand":
                b.append(mount(cx, y + 200, 146, 70, SAND, 0.75))
            else:
                b.append(water(cx - 72, y + 158, 144, WATER, 2.6))
    b.append(T(750, 84, "一、二、三、四 喜砂", 25, SAND, weight=500, ls=6))
    b.append(line(300, 382, 300, 462, GOLD, 2, marker="ar"))
    b.append(line(1200, 462, 1200, 382, GOLD, 2, marker="ar"))
    b.append(T(750, 428, "同是此地，砂水吉凶正好反看", 21, INK3, ls=2))
    b.append(T(x0, 810, "砂：高埠、桥、路为吉；墩埠、路、庙为凶", 20, SAND, "start", ls=1))
    b.append(T(x0, 844, "水：真水、活水为吉；死水、脏水为凶", 20, WATER, "start", ls=1))
    b.append(T(x0 + 1080, 810, "六、七、八、九 喜水", 20, WATER, "end", ls=3))
    return svg(w, h, "".join(b), note="不标方位")


def fig_1_02_2_2():
    w, h = 1000, 1300
    b = []
    cx = 460
    # 由远及近：昆仑 → 祖山 → 少祖 → 主山座山
    b.append(mount(cx, 240, 170, 120, SAND, 0.42))
    b.append(mount(cx, 390, 280, 150, SAND, 0.52))
    b.append(mount(cx, 550, 380, 170, SAND, 0.62))
    b.append(mount(cx, 820, 480, 240, SAND, 0.78))
    # 山名与引线
    b.append(T(cx + 96, 150, "昆仑", 23, GOLD, "start", weight=500, ls=4))
    b.append(line(cx + 86, 146, cx + 40, 132, GOLD, 1.2, opacity=0.8))
    b.append(T(cx - 152, 306, "祖山", 22, GOLD, "end", ls=3))
    b.append(line(cx - 142, 302, cx - 96, 300, GOLD, 1.2, opacity=0.8))
    b.append(T(cx - 204, 456, "少祖山", 22, GOLD, "end", ls=3))
    b.append(line(cx - 194, 452, cx - 148, 458, GOLD, 1.2, opacity=0.8))
    b.append(T(cx + 258, 656, "主山座山", 24, GOLD, "start", weight=500, ls=3))
    b.append(line(cx + 248, 650, cx + 190, 640, GOLD, 1.2, opacity=0.8))
    # 两臂（山脊带）
    b.append(f'<path d="M{cx-170},{782} L{cx-286},{744} L{cx-352},{694} L{cx-338},{712} L{cx-268},{756} L{cx-160},{792} Z" fill="{SAND}" opacity="0.4" stroke="{INK2}" stroke-width="1.2"/>')
    b.append(f'<path d="M{cx+170},{782} L{cx+286},{744} L{cx+352},{694} L{cx+338},{712} L{cx+268},{756} L{cx+160},{792} Z" fill="{SAND}" opacity="0.4" stroke="{INK2}" stroke-width="1.2"/>')
    b.append(T(cx - 368, 678, "右弼", 21, INK2, "end", ls=3))
    b.append(T(cx + 368, 678, "左辅", 21, INK2, "start", ls=3))
    # 案山、朝山
    for dx, wd, ht in ((-158, 168, 70), (0, 188, 78), (158, 168, 70)):
        b.append(mount(cx + dx, 902, wd, ht, SAND, 0.36))
    b.append(T(cx - 300, 886, "案山", 21, GOLD, "end", ls=3))
    for dx in (-198, -66, 66, 198):
        b.append(mount(cx + dx, 1014, 132, 50, SAND, 0.24))
    b.append(T(cx - 300, 998, "朝山", 21, GOLD, "end", ls=3))
    # 之字水脉：绕开案山右侧，收到水口
    d = (f"M{cx+282},{796} C{cx+352},{864} {cx+340},{944} {cx+268},{1008} "
         f"C{cx+206},{1064} {cx+150},{1112} {cx+20},{1150}")
    b.append(f'<path d="{d}" fill="none" stroke="{WATER}" stroke-width="9" opacity="0.65" stroke-linecap="round"/>')
    b.append(f'<path d="{d}" fill="none" stroke="{PAPER}" stroke-width="2.6" stroke-dasharray="10 18" opacity="0.85"/>')
    b.append(T(cx + 316, 840, "水脉", 20, WATER, "start", ls=3))
    # 水口
    b.append(f'<path d="M{cx-70},{1156} L{cx-70},{1186} M{cx+34},{1156} L{cx+34},{1186}" stroke="{INK}" stroke-width="3"/>')
    b.append(_tag(cx - 18, 1214, "水口", 100, 42))
    # 四边
    b.append(T(cx, 74, "北", 21, INK3, ls=6))
    b.append(T(cx, 1268, "南", 21, INK3, ls=6))
    b.append(T(34, 566, "西", 21, INK3, ls=6))
    b.append(T(w - 34, 566, "东", 21, INK3, ls=6))
    return svg(w, h, "".join(b), note="上北下南")


def _ruler(x, y, label, w=132):
    s = [f'<rect x="{x-w/2}" y="{y-19}" width="{w}" height="38" rx="3" fill="{PAPER}" stroke="{GOLD}" stroke-width="1.6"/>',
         T(x, y + 8, label, 18, INK, ls=0)]
    for k in (-1, 0, 1):
        s.append(line(x + k * 46, y - 19, x + k * 46, y - 27, GOLD, 1.2))
    return "".join(s)


def _pool(x, y, rot=0, wd=96, ht=50):
    return (f'<g transform="rotate({rot} {x} {y})">'
            f'<rect x="{x-wd/2}" y="{y-ht/2}" width="{wd}" height="{ht}" rx="3" fill="#e6eef0" stroke="{WATER}" stroke-width="2"/>'
            + water(x - wd / 2 + 10, y - 8, wd - 20, WATER, 1.8) + '</g>')


def fig_1_02_2_3():
    w, h = 1300, 1000
    b = []
    cx, cy = 600, 400
    # 三条测线：正西 220、正南 220、西南 396
    b.append(line(cx, cy, cx - 220, cy, INK2, 2.2, marker="ar"))
    b.append(line(cx, cy, cx, cy + 220, INK2, 2.2, marker="ar"))
    b.append(line(cx, cy, cx - 280, cy + 280, INK2, 2.2, marker="ar"))
    b.append(_pool(cx - 262, cy, 0))
    b.append(_pool(cx, cy + 262, 90))
    b.append(_pool(cx - 322, cy + 322, 45))
    b.append(f'<circle cx="{cx}" cy="{cy}" r="7" fill="{INK}"/>')
    b.append(T(cx, cy - 24, "太极点", 21, GOLD, ls=3))
    # 刻度牌：放在线中段上方，不压线
    b.append(_ruler(cx - 118, cy - 52, "正西 100 米"))
    b.append(_ruler(cx + 104, cy + 150, "正南 100 米"))
    b.append(_ruler(cx - 214, cy + 170, "西南 180 米", 150))
    # 说明
    b.append(T(110, 842, "同样一段距离，落在不同方位，砂水的疏密就不同", 21, INK3, "start", ls=1))
    b.append(T(110, 884, "西南要一百八十米才见水，那一段的砂自然更重", 19, INK3, "start", ls=1))
    return svg(w, h, "".join(b), note="上北下南")


def _flame(x, base, s=1.0):
    outer = (f'M{x},{base-s*46} C{x-s*20},{base-s*26} {x-s*16},{base-s*8} {x-s*10},{base} '
             f'C{x-s*4},{base-s*8} {x+s*4},{base-s*8} {x+s*10},{base} '
             f'C{x+s*16},{base-s*8} {x+s*14},{base-s*26} {x},{base-s*46} Z')
    inner = (f'M{x},{base-s*28} C{x-s*9},{base-s*16} {x-s*7},{base-s*6} {x},{base-s*2} '
             f'C{x+s*7},{base-s*6} {x+s*9},{base-s*16} {x},{base-s*28} Z')
    return (f'<path d="{outer}" fill="{SAND}" opacity="0.82"/>'
            f'<path d="{inner}" fill="{GOLD}" opacity="0.65"/>')


def _tv(x, y, wd=56, ht=40):
    return (f'<rect x="{x-wd/2}" y="{y-ht/2}" width="{wd}" height="{ht}" rx="3" fill="#eae3d1" stroke="{INK2}" stroke-width="1.8"/>'
            f'<line x1="{x}" y1="{y+ht/2}" x2="{x}" y2="{y+ht/2+10}" stroke="{INK2}" stroke-width="2"/>')


def _cab(x, y, wd=56, ht=44, doors=2):
    s = [f'<rect x="{x-wd/2}" y="{y-ht/2}" width="{wd}" height="{ht}" fill="#efe6d2" stroke="{INK2}" stroke-width="1.8"/>']
    if doors == 2:
        s.append(line(x, y - ht / 2, x, y + ht / 2, INK3, 1.4))
    s.append(f'<circle cx="{x-10 if doors==2 else x}" cy="{y}" r="2" fill="{INK3}"/>')
    return "".join(s)


def _tank(x, y, wd=62, ht=46, full=True):
    s = [f'<rect x="{x-wd/2}" y="{y-ht/2}" width="{wd}" height="{ht}" rx="3" fill="#e6eef0" stroke="{WATER}" stroke-width="2"/>']
    if full:
        s.append(water(x - wd / 2 + 9, y - 8, wd - 18, WATER, 1.8))
    return "".join(s)


def _ac(x, y):
    return (f'<rect x="{x-36}" y="{y-16}" width="72" height="34" rx="4" fill="#eae3d1" stroke="{INK2}" stroke-width="1.8"/>'
            + "".join(line(x - 24, y - 4 + k * 9, x + 24, y - 4 + k * 9, INK3, 1.2) for k in range(3)))


def _drop(x, y, r=16):
    return (f'<path d="M{x},{y-r*1.5} C{x+r*0.9},{y-r*0.4} {x+r},{y+r*0.2} {x},{y+r} '
            f'C{x-r},{y+r*0.2} {x-r*0.9},{y-r*0.4} {x},{y-r*1.5} Z" fill="{WATER}" opacity="0.55" '
            f'stroke="{WATER}" stroke-width="1.6"/>')


def fig_1_02_2_4():
    w, h = 1600, 700
    b = []
    left = [("明火", "flame"), ("电器", "elec"), ("大件家具", "big"), ("普通家具", "small")]
    right = [("真水", "tank"), ("水汽充足的卫生间", "bath"), ("干卫", "dry"),
             ("开放式冰柜", "freezer"), ("夏天空调", "ac")]
    lx, lw = 130, 330
    for i, (name, kind) in enumerate(left):
        y = 116 + i * 118
        b.append(f'<rect x="{lx}" y="{y}" width="{lw - i*20}" height="92" rx="4" fill="#f4e7e0" stroke="{SAND}" stroke-width="1.8" opacity="0.9"/>')
        b.append(T(lx + 16, y + 56, name, 24, INK, "start", ls=2))
        ix = lx + lw - i * 20 - 56
        if kind == "flame":
            b.append(_flame(ix, y + 74, 1.5))
        elif kind == "elec":
            b.append(_tv(ix, y + 46, 64, 44))
        elif kind == "big":
            b.append(_cab(ix, y + 46, 68, 58))
        else:
            b.append(_cab(ix, y + 52, 48, 40, 1))
        b.append(T(lx - 24, y + 56, str(i + 1), 22, GOLD, "end", ls=0))
    # 冰箱
    bx, by = 606, 116 + 118 + 46
    b.append(f'<rect x="{bx-32}" y="{by-50}" width="64" height="100" rx="3" fill="#efe6d2" stroke="{SAND}" stroke-width="2"/>')
    b.append(line(bx - 32, by - 12, bx + 32, by - 12, INK3, 1.6))
    b.append(line(bx - 22, by - 34, bx - 22, by - 22, INK3, 2))
    b.append(T(bx, by + 74, "冰箱", 20, INK2, ls=2))
    b.append(T(bx, by + 102, "不敞口、散热在外", 16, GOLD, ls=0))
    b.append(T(bx, by + 126, "归电器即砂", 16, GOLD, ls=0))
    b.append(T(lx + 40, 604, "砂：从明火数到普通家具", 21, SAND, "start", ls=2))
    b.append(T(lx + 40, 640, "越靠上越强", 19, INK3, "start", ls=2))
    rx = 900
    for i, (name, kind) in enumerate(right):
        y = 88 + i * 96
        b.append(f'<rect x="{rx}" y="{y}" width="{330 - i*14}" height="74" rx="4" fill="#e2ecef" stroke="{WATER}" stroke-width="1.8" opacity="0.9"/>')
        b.append(T(rx + 14, y + 46, name, 21, INK, "start", ls=1))
        ix = rx + 330 - i * 14 - 42
        if kind == "tank":
            b.append(_tank(ix, y + 37))
        elif kind == "bath":
            b.append(line(ix - 14, y + 18, ix + 14, y + 18, WATER, 2.6))
            b.append(line(ix, y + 18, ix, y + 26, WATER, 2.4))
            b.append(_drop(ix, y + 38, 11))
            for k in range(2):
                b.append(f'<path d="M{ix-20+k*26},{y+56} q6,-6 12,0 t12,0" fill="none" stroke="{WATER}" stroke-width="1.4" opacity="0.55"/>')
        elif kind == "dry":
            b.append(f'<rect x="{ix-22}" y="{y+14}" width="44" height="42" fill="none" stroke="{INK3}" stroke-width="1.6" stroke-dasharray="5 5"/>')
        elif kind == "freezer":
            b.append(f'<rect x="{ix-26}" y="{y+16}" width="52" height="38" fill="#e6eef0" stroke="{WATER}" stroke-width="1.6"/>'
                     + line(ix - 28, y + 14, ix + 28, y + 14, WATER, 2.6))
        else:
            b.append(_ac(ix, y + 34))
        b.append(T(rx - 26, y + 46, str(i + 1), 22, GOLD, "end", ls=0))
    b.append(T(rx + 30, 600, "水：从真水数到夏天空调", 21, WATER, "start", ls=2))
    b.append(T(rx + 30, 636, "越靠下越弱", 19, INK3, "start", ls=2))
    return svg(w, h, "".join(b), note="不标方位")


def fig_1_02_2_6():
    w, h = 1300, 1000
    b = []
    x0, y0, s, sh = 240, 150, 700, 660
    b.append(f'<rect x="{x0}" y="{y0}" width="{s}" height="{sh}" fill="#fbf7ea" stroke="{INK}" stroke-width="3"/>')
    # 四壁神坛（四条带，角上留缝）
    t = 46
    for (rx, ry, rw, rh) in ((x0, y0, s, t), (x0, y0 + sh - t, s, t), (x0, y0, t, sh), (x0 + s - t, y0, t, sh)):
        b.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="{SAND}" opacity="0.18"/>')
        b.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="{SAND}" stroke-width="1.2" opacity="0.55"/>')
    # 坛上神位小格
    for k in range(6):
        x = x0 + 60 + k * 104
        for yy in (y0 + 10, y0 + sh - t + 10):
            b.append(f'<rect x="{x}" y="{yy}" width="34" height="26" fill="{PAPER}" stroke="{SAND}" stroke-width="1" opacity="0.9"/>')
    for k in range(4):
        y = y0 + 84 + k * 120
        for xx in (x0 + 10, x0 + s - t + 10):
            b.append(f'<rect x="{xx}" y="{y}" width="26" height="34" fill="{PAPER}" stroke="{SAND}" stroke-width="1" opacity="0.9"/>')
    b.append(T(x0 - 18, y0 + 84, "神坛", 21, SAND, "end", ls=5))
    b.append(line(x0 - 10, y0 + 78, x0 + 24, y0 + 70, SAND, 1.2, opacity=0.8))
    # 门（下壁缺口）
    b.append(f'<rect x="{x0+s/2-52}" y="{y0+sh-t-4}" width="104" height="{t+8}" fill="{PAPER}" stroke="{INK2}" stroke-width="1.6"/>')
    b.append(T(x0 + s / 2, y0 + sh - 12, "门", 18, INK3, ls=2))
    # 东北厨房
    kx, ky, kw, kh = x0 + s - 216, y0 + t, 216, 182
    b.append(f'<rect x="{kx}" y="{ky}" width="{kw}" height="{kh}" fill="#f2e3d8" stroke="{SAND}" stroke-width="2.2"/>')
    b.append(_flame(kx + 44, ky + 146, 1.8))
    b.append(f'<rect x="{kx+96}" y="{ky+104}" width="70" height="44" rx="3" fill="#e9dcc6" stroke="{INK2}" stroke-width="1.6"/>')
    b.append(T(kx + 104, ky + 44, "厨房", 21, INK2, ls=2))
    b.append(T(kx + 104, ky + 172, "灶火不熄", 18, SAND, ls=2))
    b.append(T(kx + kw / 2, ky - 14, "东北", 20, INK2, ls=4))
    # 正北堆高
    fx = x0 + 210
    for k in range(3):
        b.append(_cab(fx, y0 + t + 34 + (2 - k) * 26, 132 - k * 14, 24, 2))
    b.append(T(fx, y0 - 26, "正北", 19, INK3, ls=4))
    # 三处圈标
    def ringm(x, y, r=54):
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{GOLD}" stroke-width="2" stroke-dasharray="7 6"/>'
    b.append(ringm(fx + 10, y0 + t + 40, 96))
    b.append(ringm(kx + 44, ky + 134, 54))
    # 神坛前清水（上壁中段坛前）
    px, py = x0 + 400, y0 + t + 46
    for k in range(3):
        b.append(f'<path d="M{px+k*26-8},{py+6} l16,0 l-3,18 l-10,0 Z" fill="#e6eef0" stroke="{WATER}" stroke-width="1.4"/>')
    b.append(ringm(px + 26, py + 8, 44))
    b.append(T(px + 26, py + 70, "清水", 18, WATER, ls=2))
    # 右侧注
    b.append(T(1002, 234, "三处调整", 22, GOLD, "start", ls=2))
    for i, txt in enumerate(("① 神坛前多供几杯清水", "② 正北堆高大家具", "③ 东北神像放低")):
        b.append(T(1002, 292 + i * 44, txt, 19, INK2, "start", ls=1))
    b.append(T(1002, 448, "高大家具、泰山石", 18, INK3, "start", ls=1))
    b.append(T(1002, 480, "博古架、微波炉", 18, INK3, "start", ls=1))
    b.append(line(986, 214, 986, 640, LINE, 1.2, dash="6 8", opacity=0.8))
    b.append(T(x0, 878, "一圈皆砂时，高的为砂、低的相对为水，只调最强那几处", 19, INK3, "start", ls=1))
    return svg(w, h, "".join(b), note="上北下南")


# ---------------------------------------------------------------- Ⅰ 第3讲

def _ridge(x1, y1, x2, y2, cx_, cy_, color=SAND, sw=18, op=0.32):
    return (f'<path d="M{x1},{y1} Q{cx_},{cy_} {x2},{y2}" fill="none" stroke="{color}" '
            f'stroke-width="{sw}" opacity="{op}" stroke-linecap="round"/>')


def fig_1_03_3_2():
    w, h = 1300, 1000
    b = []
    # 左山（青龙）高而长，右山（白虎）矮一截
    b.append(mount(330, 760, 330, 300, SAND, 0.72))
    b.append(mount(900, 760, 270, 196, SAND, 0.6))
    # 护砂两重
    b.append(_ridge(150, 830, 202, 452, 68, 640, SAND, 20, 0.26))
    b.append(_ridge(84, 872, 146, 414, 22, 620, SAND, 13, 0.2))
    b.append(_ridge(1180, 800, 1096, 520, 1216, 690, SAND, 20, 0.26))
    b.append(_ridge(1236, 856, 1150, 486, 1284, 676, SAND, 13, 0.2))
    # 门口空地
    b.append(f'<rect x="560" y="600" width="180" height="180" fill="{PAPER}" stroke="{LINE}" '
             f'stroke-width="1.4" stroke-dasharray="7 7"/>')
    b.append(T(650, 700, "门口", 21, INK3, ls=4))
    # 标注
    b.append(T(330, 424, "青龙", 30, INK, weight=500, ls=6))
    b.append(T(900, 528, "白虎", 30, INK, weight=500, ls=6))
    b.append(T(196, 392, "青龙护砂", 19, INK2, "start", ls=2))
    b.append(T(1168, 500, "白虎护砂", 20, INK2, "end", ls=3))
    b.append(T(150, 888, "层级再高一重", 18, GOLD, "start", ls=1))
    b.append(T(1152, 888, "层级再高一重", 18, GOLD, "end", ls=1))
    b.append(T(650, 826, "辅位", 20, GOLD, ls=3))
    b.append(T(650, 946, "左高右低，左长右短；每边多套一重，能量就高一重", 20, INK3, ls=1))
    return svg(w, h, "".join(b), note="正视 · 不标方位")


def fig_1_03_3_3():
    w, h = 1300, 1000
    cx, cy, R = 650, 862, 442
    b = [f'<path d="M{cx-R},{cy} A{R},{R} 0 0 1 {cx+R},{cy}" fill="#fbf7ea" stroke="{LINE}" stroke-width="2"/>',
         f'<path d="M{cx-R+12},{cy} A{R-12},{R-12} 0 0 1 {cx+R-12},{cy}" fill="none" stroke="{LINE}" stroke-width="0.9" opacity="0.8"/>']
    segs = [("壬山", -112.5, -97.5, "#eee6d2"), ("子山", -97.5, -82.5, "#e3ecee"), ("癸山", -82.5, -67.5, "#eee6d2")]
    for name, a1, a2, fill in segs:
        b.append(sector(cx, cy, R - 12, a1, a2, fill, 0.94))
    for ang in (-112.5, -97.5, -82.5, -67.5):
        b.append(line(cx, cy, *polar(cx, cy, R - 12, ang), INK2, 1.8))
    for name, a1, a2, _ in segs:
        rr = 268 if name == "子山" else 336
        px, py = polar(cx, cy, rr, (a1 + a2) / 2)
        b.append(T(px, py, name, 24, INK, weight=500, ls=2))
    # 来龙：自左上斜插，指向中间格下段
    b.append(line(276, 176, 604, 526, SAND, 3, marker="ar"))
    b.append(T(262, 160, "来龙", 21, SAND, "end", ls=3))
    # 凹口
    ay = cy - R + 12
    b.append(f'<path d="M{cx-50},{ay+8} L{cx},{ay-44} L{cx+50},{ay+8} Z" fill="{PAPER}" stroke="{SAND}" stroke-width="2.4"/>')
    b.append(f'<circle cx="{cx}" cy="{ay-8}" r="72" fill="none" stroke="{GOLD}" stroke-width="2" stroke-dasharray="8 7"/>')
    b.append(line(cx, 168, cx, ay - 84, INK2, 2.2, marker="ar"))
    b.append(T(cx + 18, 186, "正北", 21, INK2, "start", ls=4))
    b.append(T(cx + 96, ay - 76, "凹风", 23, SAND, "start", weight=500, ls=3))
    b.append(T(cx + 96, ay - 44, "必须补宫", 19, GOLD, "start", ls=2))
    b.append(T(150, 942, "十五度一格：壬、子、癸三山连成一段；缺口那一侧就是要补的地方", 18, INK3, "start", ls=1))
    return svg(w, h, "".join(b), note="上北下南")


def _tap(x, y, wd=64, ht=34):
    return (f'<rect x="{x-wd/2}" y="{y-ht/2}" width="{wd}" height="{ht}" rx="3" fill="#e6eef0" stroke="{WATER}" stroke-width="1.8"/>'
            + water(x - wd / 2 + 9, y - 6, wd - 18, WATER, 1.6))


def _pool(x, y, wd=90, ht=48):
    return (f'<ellipse cx="{x}" cy="{y}" rx="{wd/2}" ry="{ht/2}" fill="#e6eef0" stroke="{WATER}" stroke-width="1.8"/>'
            + water(x - wd / 2 + 12, y - 6, wd - 24, WATER, 1.6))


def fig_1_03_3_4():
    w, h = 1300, 1000
    cx, cy = 650, 520
    b = []
    for r in (400, 285, 160):
        b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{LINE}" stroke-width="1.3" opacity="0.75"/>')
    # 外圈：五处水体
    outs = [("大河", -90), ("水池", -20), ("水库", 56), ("浴缸", 124), ("水管", 196)]
    for name, ang in outs:
        px, py = polar(cx, cy, 342, ang)
        if name == "水管":
            b.append(_tap(px, py))
        else:
            b.append(_pool(px, py, 92, 42))
        lx, ly = polar(cx, cy, 392, ang)
        anchor = "middle"
        if px < cx - 30:
            anchor = "end"
        elif px > cx + 30:
            anchor = "start"
        b.append(T(lx, ly + 7, name, 19, INK2, anchor, ls=2))
    # 中圈：三种形态
    qx, qy = polar(cx, cy, 250, -152)
    b.append(line(qx - 20, qy - 26, qx + 34, qy + 42, SAND, 5, marker="ar"))
    b.append(T(qx - 34, qy - 34, "像枪直扎", 19, INK2, "end", ls=1))
    hx, hy = polar(cx, cy, 250, 90)
    b.append(f'<circle cx="{hx}" cy="{hy-22}" r="24" fill="#e6eef0" stroke="{WATER}" stroke-width="1.8"/>')
    b.append(f'<circle cx="{hx}" cy="{hy+22}" r="24" fill="#e6eef0" stroke="{WATER}" stroke-width="1.8"/>')
    b.append(T(hx + 42, hy + 8, "像葫芦两包", 19, INK2, "start", ls=1))
    sx, sy = polar(cx, cy, 238, -4)
    b.append(water(sx - 48, sy - 12, 96, WATER, 2.2))
    b.append(T(sx, sy - 42, "一潭静水", 19, INK2, ls=1))
    # 内圈：臭水
    b.append(f'<circle cx="{cx}" cy="{cy}" r="11" fill="{SAND}"/>')
    b.append(T(cx, cy + 48, "臭", 26, GOLD, weight=500, ls=2))
    b.append(T(cx, cy + 84, "比形煞还凶", 20, GOLD, ls=1))
    b.append(T(180, 934, "外圈定大小，中圈论形态，内圈定质量；三级都过，这处水才算无事", 19, INK3, "start", ls=1))
    return svg(w, h, "".join(b), note="不标方位")


def fig_1_03_3_5():
    w, h = 1300, 1000
    b = []
    P = {"亥": (650, 300), "未": (428, 716), "卯": (872, 716)}
    b.append(poly([P["亥"], P["未"], P["卯"]], "none", INK, 3, close=True))
    for name, note, dy in (("亥", "长生", -58), ("未", "墓", 76), ("卯", "帝旺", 76)):
        x, y = P[name]
        b.append(f'<circle cx="{x}" cy="{y}" r="40" fill="{PAPER}" stroke="{INK}" stroke-width="2.2"/>')
        b.append(T(x, y + 12, name, 30, INK, weight=500, ls=0))
        b.append(T(x, y + dy, note, 21, GOLD, ls=2))
    # 桃花位
    b.append(f'<circle cx="1050" cy="380" r="46" fill="{PAPER}" stroke="{GOLD}" stroke-width="2.4"/>')
    b.append(T(1050, 392, "子", 30, INK, weight=500, ls=0))
    b.append(T(1050, 452, "沐浴（桃花）", 20, GOLD, ls=1))
    b.append(line(P["亥"][0] + 40, P["亥"][1] + 6, 1004, 380, GOLD, 2, dash="8 6", marker="ar"))
    # 角注
    b.append(T(150, 880, "四桃花：子、午、卯、酉", 22, INK2, "start", ls=2))
    b.append(T(150, 922, "三合局把长生、帝旺、墓连成三角；自长生往后一步，就是沐浴", 19, INK3, "start", ls=1))
    return svg(w, h, "".join(b), note="正视 · 不标方位")


def _pot(x, y, wd=88):
    s = [f'<path d="M{x-wd/2},{y} L{x+wd/2},{y} L{x+wd*0.34},{y+56} L{x-wd*0.34},{y+56} Z" fill="#e9dcc6" stroke="{INK2}" stroke-width="1.8"/>']
    for k, dx in enumerate((-16, 0, 16)):
        s.append(line(x + dx, y, x + dx * 1.2, y - 56, SAND, 2.4))
        s.append(f'<circle cx="{x+dx*1.2}" cy="{y-64}" r="13" fill="{SAND}" opacity="0.8"/>')
        s.append(f'<circle cx="{x+dx*1.2}" cy="{y-64}" r="6" fill="{GOLD}" opacity="0.6"/>')
    return "".join(s)


def fig_1_03_3_6():
    w, h = 1300, 1000
    cx, cy, R = 620, 520, 360
    b = [f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="#fbf7ea" stroke="{LINE}" stroke-width="2"/>',
         f'<circle cx="{cx}" cy="{cy}" r="{R-14}" fill="none" stroke="{LINE}" stroke-width="0.9" opacity="0.8"/>']
    lx, rx = cx - 250, cx + 250
    b.append(_pot(lx, cy + 40))
    b.append(_pot(rx, cy + 40))
    b.append(T(lx, cy - 118, "卯位", 26, INK, weight=500, ls=5))
    b.append(T(rx, cy - 118, "酉位", 26, INK, weight=500, ls=5))
    b.append(T(lx, cy + 148, "玫瑰 · 粉水晶 · 清水", 18, INK3, ls=1))
    b.append(T(rx, cy + 148, "玫瑰 · 粉水晶 · 清水", 18, INK3, ls=1))
    # 穿心直线与对冲记号
    b.append(line(lx, cy + 96, rx, cy + 96, GOLD, 2.2, dash="9 7"))
    b.append(line(cx - 26, cy + 72, cx + 26, cy + 120, SAND, 4))
    b.append(line(cx - 26, cy + 120, cx + 26, cy + 72, SAND, 4))
    b.append(T(cx, cy + 156, "对冲", 22, GOLD, ls=4))
    # 盘角注
    b.append(T(96, 892, "属虎就是火，火的三合局是寅午戌", 20, INK2, "start", ls=1))
    b.append(T(96, 928, "寅是长生、午是帝旺，沐浴在卯", 20, INK2, "start", ls=1))
    b.append(T(96, 972, "取卯的对冲酉，两处同下手", 19, GOLD, "start", ls=1))
    return svg(w, h, "".join(b), note="上北下南")


# ---------------------------------------------------------------- 图 2-06-6-1
def fig_2_06_6_1():
    """兑卦三山扇区：正西四十五度，庚酉辛各十五度。"""
    w, h = 1300, 1000
    cx, cy, R = 470, 520, 350
    b = []
    for rr, sw, op in ((R + 18, 1.0, 0.5), (R + 7, 1.4, 0.85), (R, 1.6, 1)):
        b.append(f'<circle cx="{cx}" cy="{cy}" r="{rr}" fill="none" '
                 f'stroke="{INK2}" stroke-width="{sw}" opacity="{op}"/>')
    # 二十四山刻度
    for k in range(24):
        a = -90 + k * 15
        x1, y1 = polar(cx, cy, R, a)
        x2, y2 = polar(cx, cy, R + 15, a)
        b.append(line(x1, y1, x2, y2, INK3, 1.0, opacity=0.65))
    # 兑卦扇区三段
    segs = [("庚", 157.5, 172.5, "#f0e7d1"),
            ("酉", 172.5, 187.5, "#e8dcc2"),
            ("辛", 187.5, 202.5, "#e0d3b8")]
    for name, a1, a2, fill in segs:
        b.append(sector(cx, cy, R, a1, a2, fill))
        am = (a1 + a2) / 2
        x, y = polar(cx, cy, R * 0.74, am)
        b.append(T(x, y + 14, name, 42, INK, weight=500, ls=4))
        # 山与山之间画一道细弧，示意三段连成一片
        b.append(f'<path d="M{polar(cx,cy,R*0.52,a1)[0]:.1f},{polar(cx,cy,R*0.52,a1)[1]:.1f} '
                 f'A{R*0.52},{R*0.52} 0 0 1 {polar(cx,cy,R*0.52,a2)[0]:.1f},{polar(cx,cy,R*0.52,a2)[1]:.1f}" '
                 f'fill="none" stroke="{GOLD}" stroke-width="1.4" opacity="0.5"/>')
    # 段界径向线
    for a in (157.5, 172.5, 187.5, 202.5):
        x, y = polar(cx, cy, R, a)
        b.append(line(cx, cy, x, y, INK, 1.5))
    # 邻卦虚线
    for a, lab in ((157.5, "坤"), (202.5, "乾")):
        x1, y1 = polar(cx, cy, R + 5, a)
        x2, y2 = polar(cx, cy, R + 42, a)
        b.append(line(x1, y1, x2, y2, INK2, 1.3, dash="5 5"))
        lx, ly = polar(cx, cy, R + 62, a)
        b.append(T(lx, ly + 8, lab, 24, INK2, ls=2))
    # 四方
    b.append(T(cx, 156, "北", 28, INK, weight=500, ls=4))
    b.append(T(cx, 908, "南", 28, INK, weight=500, ls=4))
    b.append(T(92, cy + 10, "西", 28, INK, weight=500, ls=4))
    b.append(T(866, cy + 10, "东", 28, INK, weight=500, ls=4))
    # 圆心小十字与卦名
    b.append(f'<circle cx="{cx}" cy="{cy}" r="40" fill="#fbf7ea" stroke="{GOLD}" stroke-width="1.4"/>')
    b.append(T(cx, cy + 14, "兑", 34, INK, weight=500, ls=2))
    # 右侧说明
    x0 = 960
    b.append(T(x0, 250, "七赤兑卦", 34, INK, "start", weight=500, ls=6))
    b.append(T(x0, 296, "正西 · 五行金 · 少女", 21, INK3, "start", ls=2))
    b.append(line(x0, 330, x0 + 300, 330, GOLD, 1.6, opacity=0.8))
    rows = [("庚", "地元龙", "应对危机", "247.5°–262.5°"),
            ("酉", "天元龙", "欲望与本我", "262.5°–277.5°"),
            ("辛", "人元龙", "人情世故", "277.5°–292.5°")]
    for i, (n, yl, core, deg) in enumerate(rows):
        yy = 400 + i * 130
        b.append(T(x0, yy, n, 34, INK, "start", weight=500, ls=2))
        b.append(T(x0 + 52, yy - 2, yl, 20, GOLD, "start", ls=2))
        b.append(T(x0 + 52, yy + 30, core, 22, INK2, "start", ls=1))
        b.append(T(x0, yy + 62, deg, 18, INK3, "start", ls=1))
    b.append(T(x0, 820, "三山不是三个点，", 20, INK3, "start", ls=1))
    b.append(T(x0, 852, "是连着的一段。", 20, INK3, "start", ls=1))
    return svg(w, h, "".join(b), note="上北下南")


# ---------------------------------------------------------------- 图 2-06-6-2
def fig_2_06_6_2():
    """催桃花四步：台阶递进。"""
    w, h = 1500, 900
    b = []
    b.append(T(750, 168, "催桃花四步", 38, INK, weight=500, ls=8))
    b.append(T(750, 214, "先定方位，再布主局，最后两处增益", 21, INK3, ls=2))
    base = 716
    steps = [
        ("一", "定方位", ["日元沐浴位", "属相沐浴位"], 74),
        ("二", "重点四正方", ["砂位盐灯玫瑰", "水位六杯清水"], 100),
        ("三", "床下符水", ["两碗清水", "一张桃花符"], 126),
        ("四", "大太极正午位", ["小铜马", "一碗清水"], 152),
    ]
    gap = 320
    for i, (num, name, notes, hh) in enumerate(steps):
        cx = 200 + i * gap
        # 台体
        b.append(f'<rect x="{cx-116}" y="{base-hh}" width="232" height="{hh}" '
                 f'fill="{PAPER2}" stroke="{INK2}" stroke-width="1.6"/>')
        b.append(f'<rect x="{cx-116}" y="{base-hh}" width="232" height="9" '
                 f'fill="{GOLD}" opacity="0.55"/>')
        # 挂牌：底边离台面留 20px
        ty = base - hh - 192
        b.append(f'<rect x="{cx-104}" y="{ty}" width="208" height="166" rx="4" '
                 f'fill="#fbf7ea" stroke="{GOLD}" stroke-width="1.6"/>')
        b.append(T(cx, ty + 48, num, 30, GOLD, weight=500, ls=3))
        b.append(T(cx, ty + 92, name, 25, INK, weight=500, ls=2))
        for j, ln in enumerate(notes):
            b.append(T(cx, ty + 128 + j * 26, ln, 17, INK3, ls=1))
        b.append(T(cx, base + 42, f"第 {num} 步", 20, INK3, ls=3))
        if i < 3:
            ax, ay = cx + 122, base - hh - 96
            b.append(line(ax, ay, ax + 68, ay, GOLD, 2.2, marker="ar"))
    b.append(line(96, 806, 1404, 806, LINE, 1.2, opacity=0.8))
    b.append(T(96, 848, "前两步定主局，后两步是增益；四步都做完，才叫一个完整的局。",
               20, INK2, "start", ls=1))
    b.append(T(1404, 848, "取数用地成之数：玫瑰八支，清水六杯", 19, GOLD, "end", ls=1))
    return svg(w, h, "".join(b), note="")


# ---------------------------------------------------------------- 图 2-06-6-3
def fig_2_06_6_3():
    """横财与横祸的分水岭：一颗心分两路。"""
    w, h = 1500, 900
    cx, cy = 750, 470
    b = []
    # 中央心圆
    b.append(f'<circle cx="{cx}" cy="{cy}" r="96" fill="#fbf7ea" stroke="{GOLD}" stroke-width="2"/>')
    b.append(T(cx, cy - 8, "心", 54, INK, weight=500, ls=4))
    b.append(T(cx, cy + 44, "良知 · 真诚", 18, INK3, ls=2))
    # 左路：真诚 → 横财
    b.append(line(cx - 96, cy - 26, cx - 330, cy - 130, WATER, 2.6, marker="ar"))
    b.append(f'<rect x="{cx-660}" y="{cy-250}" width="330" height="120" rx="4" '
             f'fill="#e4eef0" stroke="{WATER}" stroke-width="1.6"/>')
    b.append(T(cx - 495, cy - 196, "真诚待人", 28, WATER, weight=500, ls=4))
    b.append(T(cx - 495, cy - 158, "左右逢源 · 有人抬", 19, INK2, ls=1))
    b.append(T(cx - 495, cy - 300, "见水", 30, WATER, weight=500, ls=6))
    b.append(T(cx - 495, cy - 78, "兑水源源来，必定发横财", 21, WATER, ls=1))
    # 右路：窄带 → 横祸
    b.append(line(cx + 96, cy - 26, cx + 330, cy - 130, SAND, 2.6, marker="ar"))
    b.append(f'<rect x="{cx+330}" y="{cy-250}" width="330" height="120" rx="4" '
             f'fill="#efdfd8" stroke="{SAND}" stroke-width="1.6"/>')
    b.append(T(cx + 495, cy - 196, "思维窄带", 28, SAND, weight=500, ls=4))
    b.append(T(cx + 495, cy - 158, "坑人者人必坑之", 19, INK2, ls=1))
    b.append(T(cx + 495, cy - 300, "见砂", 30, SAND, weight=500, ls=6))
    b.append(T(cx + 495, cy - 78, "七赤砂满现，横祸必有一损", 21, SAND, ls=1))
    # 下缘两条注
    b.append(line(200, 690, 1300, 690, LINE, 1.2, opacity=0.8))
    b.append(T(cx, 740, "兑卦只记两组字：见水「横财」，见砂「横祸」", 24, INK, weight=500, ls=3))
    b.append(T(cx, 786, "分水岭不在水砂大小，在这个人跟世界打交道时，心里有没有真东西", 20, INK3, ls=1))
    return svg(w, h, "".join(b), note="")


# ---------------------------------------------------------------- 图 2-06-6-4
def fig_2_06_6_4():
    """庚山两面：风险里找机遇 / 机遇里找风险。"""
    w, h = 1500, 900
    b = []
    b.append(line(750, 150, 750, 800, LINE, 1.2, dash="7 7", opacity=0.9))
    # 左：见水
    b.append(T(390, 190, "见水 · 硬核（正向）", 30, WATER, weight=500, ls=3))
    pts = [(150, 560), (240, 600), (330, 640), (420, 560), (510, 430), (600, 360)]
    b.append(poly(pts, "none", WATER, 3))
    for px, py in pts:
        b.append(f'<circle cx="{px}" cy="{py}" r="6" fill="{WATER}"/>')
    b.append(line(150, 660, 620, 660, INK2, 1.4))
    b.append(line(150, 330, 150, 660, INK2, 1.4))
    b.append(T(150, 690, "别人恐惧", 18, INK3, ls=1))
    b.append(T(600, 690, "别人贪婪", 18, INK3, ls=1))
    b.append(T(310, 318, "在低处进场", 21, WATER, ls=2))
    b.append(line(310, 336, 418, 542, GOLD, 1.6, dash="5 5", marker="ar"))
    for i, t in enumerate(["杀伐果断 · 有魄力", "看准时机 · 有风控", "投的是精力、时间、智慧"]):
        b.append(T(150, 732 + i * 34, "· " + t, 20, INK2, "start", ls=1))
    # 右：见砂
    b.append(T(1110, 190, "见砂 · 硬核（负向）", 30, SAND, weight=500, ls=3))
    pts2 = [(880, 420), (960, 390), (1050, 470), (1140, 560), (1230, 610), (1330, 636)]
    b.append(poly(pts2, "none", SAND, 3))
    for px, py in pts2:
        b.append(f'<circle cx="{px}" cy="{py}" r="6" fill="{SAND}"/>')
    b.append(line(880, 660, 1350, 660, INK2, 1.4))
    b.append(line(880, 330, 880, 660, INK2, 1.4))
    b.append(T(1110, 318, "只看赢面，不算退路", 21, SAND, ls=2))
    for i, t in enumerate(["莽撞 · 没有风控", "赌徒心态 · 以小博大", "机遇里找风险"]):
        b.append(T(880, 732 + i * 34, "· " + t, 20, INK2, "start", ls=1))
    b.append(T(750, 852, "同一股硬劲，方向反了就是官非", 23, INK, weight=500, ls=3))
    return svg(w, h, "".join(b), note="")


if __name__ == "__main__":
    # 按函数名自动落盘：fig_1_01_1_2 → fig-1-01-1-2.svg
    for name, fn in sorted(globals().items()):
        if name.startswith("fig_") and callable(fn):
            save("fig-" + name[4:].replace("_", "-") + ".svg", fn())
