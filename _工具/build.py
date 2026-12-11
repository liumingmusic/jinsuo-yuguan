#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py — 把根目录各线下的 Markdown 与独立工具页构建成静态站点（本地双击可看，也能直接推 GitHub Pages）。

设计原则：
  1. 内容只有一份，就是 Markdown；本脚本只做渲染，绝不反向写回内容。
  2. 零运行时依赖：正文在构建时预渲染成 HTML，不靠 fetch、不靠 CDN。
  3. 脑图用 markmap（开源通用插件）在浏览器里渲染，库文件已内置 `站点/资源/vendor/`。
  4. 同一份 md 同时供 md2mind.py 导出 .xmind / .mm / .opml，三者不会走样。

用法：
  python3 _工具/build.py             # 构建到 站点/
  python3 _工具/build.py --serve     # 构建后起本地服务（默认不用，双击也能看）
"""

import os, re, sys, json, math, shutil, html, glob, time, hashlib, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = ROOT  # 各线平铺在根目录；目录名见 SECTIONS，collect_pages 按名取子目录
MIND_DIR = os.path.join(ROOT, "Ⅳ-导图线")
# 思维导图只按卦梳理：编号 00 的「九山总览」不生成页面、不进任何索引
# （md 文件保留不删；以后想放回来，把这个元组清空即可）。
MIND_HIDE_PREFIX = ("00",)
# Ⅳ 导图线的「线名」：导图页从 Ⅳ-导图线/ 来，和 Ⅰ～Ⅲ 一样是根目录里独立的线文件夹，
# 但它有自己专门的页面生成逻辑，不参与 collect_pages()。
MIND_SECTION = "Ⅳ-导图线"
# Ⅴ 经文线的「线名」：经文页从 Ⅴ-经文线/ 来，同样是根目录里独立的线文件夹。
# 它是全站经文的专页——一卦一页，每篇两栏并排对读。
JINGWEN_SECTION = "Ⅴ-经文线"
# Ⅶ 可视化线：同一份材料的四种看法（认盘 / 通读 / 断事 / 找山）。断事台为主视图，十圈罗盘常驻折叠，四个 tab 压成两个。
# 先后天八卦切换、洛书/先天数、阴阳、方位、象意、二十四山、节气与卦爻辞，
# 集中在一页里查阅；站内入口从各页 slug 派生，正文仍只在原线里。
VIS_SECTION = "Ⅶ-可视化线"
# Ⅷ 工具线：独立 HTML 工具，不经过 Markdown 渲染；构建时复制并注入金锁全站外壳与视觉重皮。
# 每个工具一个目录，内部固定为 index.html / styles.css / app.js 三层。
TOOL_SECTION = "Ⅷ-工具线"
TOOL_PAGES = (
    ("01 风水论断推演", "风水论断推演"),
    ("02 三元命", "三元命"),
)
# 经文的唯一来源。Ⅴ-经文线/*.md 投影到 Ⅱ 卦山线、Ⅲ 作业线、Ⅳ 导图线三处，
# 三处内容必须一致，所以只此一份 md，别处不要另写。
#
# 一山一篇（壬山.md、子山.md…），另加三篇卦体（卦体坎.md…）。
# 每篇里固定两栏：「我的经文」与「老师经文」。
# 我的那栏只放我自己写的；老师那栏只放老师提供的版本。
# 还没给稿的地方留占位，不代写。
JINGWEN_DIR = os.path.join(ROOT, "Ⅴ-经文线")
JW_MINE = "我的经文"
JW_TEACHER = "老师经文"
JW_TBD = "〔待补〕"
JW_NOTE = ("经文分两栏：「我的经文」＝个人自编，「老师经文」＝老师的版本。"
           "老师没有给的一律留 〔待补〕，不代写。"
           "各山正文里的经文一、二、三是底本文献，不算谁的经文。")
OUT_DIR = os.path.join(ROOT, "站点")
IMG_DIR = os.path.join(ROOT, "_数据", "图片")
VENDOR_SRC = os.path.join(ROOT, "_工具", "vendor")

# 各线的元信息：目录名 -> (编号, 标题, 短名, 主色)
# Ⅷ 工具线追加在附录之后：旧线 num/slug/锚点一律不变。
# 顺序即导航顺序：Ⅰ 课程线 → Ⅱ 卦山线 → Ⅲ 作业线 → Ⅳ 导图线 → Ⅴ 经文线
# → Ⅵ 技法线 → Ⅶ 可视化线 → 附录 → Ⅷ 工具线
SECTIONS = [
    ("Ⅰ-课程线", "Ⅰ", "课程线", "理法 · 技法 · 案例", "#2c6a7c"),
    ("Ⅱ-卦山线", "Ⅱ", "卦山线", "坎 · 坤 · 震 · 巽 · 乾 · 兑 十八山", "#8a6a3a"),
    ("Ⅲ-作业线", "Ⅲ", "作业线", "回答原文 · 老师解答", "#7a4a52"),
    (MIND_SECTION, "Ⅳ", "导图线", "骨架 · 脉络 · 一卦一图", "#3f6b7a"),
    (JINGWEN_SECTION, "Ⅴ", "经文线", "我的经文 · 老师经文", "#5c4a72"),
    ("Ⅵ-技法线", "Ⅵ", "技法线", "兼山 · 对宫 · 飘转 · 深挖", "#8d5b34"),
    (VIS_SECTION, "Ⅶ", "可视化线", "断事为主 · 罗盘常驻", "#4a6b8a"),
    ("附录", "附", "附录", "技法 · 术语 · 速查", "#5a6068"),
    (TOOL_SECTION, "Ⅷ", "工具线", "风水论断推演 · 三元命", "#6b5a7a"),
]

# 配图占位的小罗盘图标（跟随 CSS currentColor，占位框里是金色）
FIG_ICO = (
    '<svg viewBox="0 0 16 16" fill="none" aria-hidden="true">'
    '<circle cx="8" cy="8" r="6.1" stroke="currentColor" stroke-width="1.2"/>'
    '<path d="M8 2.1 L9.3 8 L8 13.9 L6.7 8 Z" fill="currentColor"/>'
    '<path d="M2.1 8 L8 6.7 L13.9 8 L8 9.3 Z" fill="currentColor" opacity=".38"/>'
    '<circle cx="8" cy="8" r="1.2" fill="currentColor"/></svg>'
)


# ============ Markdown 渲染 ============

def inline(t):
    """行内标记。顺序有讲究：先代码，再图片链接，再粗斜体。"""
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)",
               lambda m: f'<img src="{m.group(2)}" alt="{m.group(1)}" loading="lazy">', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", t)
    # 来源标记：渲染为中性注记，不上色。代码段里不包。
    parts = re.split(r"(<code>.*?</code>)", t)
    return "".join(p if p.startswith("<code>") else _src_tags(p) for p in parts)


# 来源标记 → 中性注记样式。〔待校〕/〔待核〕/〔待考〕/〔原文如此〕/〔?〕
# 都按同一中性注记呈现，不按来源分色。
SRC_TAG_RULES = [
    (re.compile(r"〔[^〕]*〕"), "src-note"),
]


def _src_tags(t):
    for pat, cls in SRC_TAG_RULES:
        def _wrap(m, cls=cls):
            # 短标记不许折行；长备注（>12 字）允许折行，否则 390px 会溢出
            extra = "" if len(m.group(0)) <= 12 else " src-long"
            return f'<span class="{cls}{extra}">{m.group(0)}</span>'
        t = pat.sub(_wrap, t)
    return t


def split_row(line):
    cells = line.strip().strip("|").split("|")
    return [c.strip() for c in cells]


def render_md(md, base_title=""):
    """渲染 markdown 为 HTML 片段。支持标题/段落/列表/表格/引用/代码/分隔线/图片。"""
    lines = md.split("\n")
    out = []
    i = 0
    n = len(lines)
    list_stack = []   # [(type, indent, is_checklist)]
    in_quote = False
    in_code = False
    code_buf = []
    para = []
    seen_h1 = False

    toc = []            # [(层级, 文本, 锚点)]
    used_anchor = {}

    def make_anchor(text):
        """同名的节在很多山里都会重复，必须全局去重，否则锚点会串。"""
        base = re.sub(r"[^\w\u4e00-\u9fa5]+", "-", text).strip("-") or "sec"
        n = used_anchor.get(base, 0)
        used_anchor[base] = n + 1
        return base if n == 0 else f"{base}-{n + 1}"

    def flush_para():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    def close_lists(to_indent=-1):
        nonlocal list_stack
        while list_stack and list_stack[-1][1] > to_indent:
            out.append("</li></%s>" % list_stack[-1][0])
            list_stack.pop()

    def close_quote():
        nonlocal in_quote
        if in_quote:
            flush_para()
            out.append("</blockquote>")
            in_quote = False

    while i < n:
        raw = lines[i]
        line = raw.rstrip()
        s = line.strip()

        # 代码块
        if s.startswith("```"):
            if in_code:
                out.append("<pre><code>" + html.escape("\n".join(code_buf)) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                flush_para(); close_lists(); close_quote()
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(raw)
            i += 1
            continue

        # 正文配图（已经画出来的）：整行 ![图 X-Y｜标题](图片/xxx.svg)
        # 仍包 figure + figcaption，保留 #fig-X-Y 锚点与图号，替换掉原来的提示词卡。
        # 只认整行图片；行内小图仍走 inline()。
        mi = re.fullmatch(r"!\[([^\]]+)\]\((?!fig:)([^)]+)\)", s)
        if mi:
            flush_para(); close_lists(); close_quote()
            label, src = mi.group(1).strip(), mi.group(2).strip()
            mid = re.search(r"图\s*(\d+-\d+)", label)
            fid = mid.group(1) if mid else re.sub(r"\W+", "-", label).strip("-")[:20]
            out.append(
                f'<figure class="fig-real" id="fig-{html.escape(fid)}">'
                f'<a class="fig-zoom" href="{html.escape(src, quote=True)}" '
                f'aria-label="放大查看：{html.escape(label, quote=True)}">'
                f'<img src="{html.escape(src, quote=True)}" alt="{html.escape(label, quote=True)}" loading="lazy"></a>'
                f'<figcaption>{inline(label)}</figcaption></figure>'
            )
            i += 1
            continue

        if not s:
            flush_para(); close_lists(); close_quote()
            i += 1
            continue

        # 分隔线
        if re.fullmatch(r"[-*_]{3,}", s):
            flush_para(); close_lists(); close_quote()
            out.append("<hr>")
            i += 1
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush_para(); close_lists(); close_quote()
            lv = len(m.group(1))
            raw_txt = m.group(2)
            txt = inline(raw_txt)
            if lv == 1 and not seen_h1:
                # 首个 h1 由页面模板渲染成大标题
                seen_h1 = True
                i += 1
                continue
            plain = re.sub(r"[*`]", "", raw_txt).strip()
            anchor = make_anchor(raw_txt)
            if lv == 1:
                # 其后的 h1 是「章」（如 壬山 / 子山 / 癸山）
                out.append(f'<h2 class="chap" id="{anchor}">{txt}</h2>')
                toc.append((1, plain, anchor))
            else:
                out.append(f'<h{lv} id="{anchor}">{txt}</h{lv}>')
                if lv <= 3:
                    toc.append((lv, plain, anchor))
            i += 1
            continue

        # 表格
        if s.startswith("|") and i + 1 < n and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            flush_para(); close_lists(); close_quote()
            head = split_row(s)
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i].strip()))
                i += 1
            # 六列以上的表在正文栏里会挤成一字一行，加类放宽、末列不折行
            wide = len(head) >= 6
            # 窄屏是否改卡片堆叠：按内容估算自然宽度，跟列数无关。
            # 「巽4｜离9｜坤2」这种三列数字格必须留着当表格，
            # 而「句｜象｜现代转译」三列长文在 390px 下横滑读不成句，必须堆叠。
            # 估算：每列取「表头与所有单元格」的最长字数 ×13.5px + 26px 内边距，
            # 总和超过 300px（约 360px 视口下的可用宽度）就判放不下。
            colw = []
            for j in range(len(head)):
                cells_j = [head[j]] + [r[j] for r in rows if j < len(r)]
                colw.append(max((len(re.sub(r"<[^>]+>", "", inline(c)).strip())
                                 for c in cells_j), default=0))
            est = sum(w * 13.5 + 26 for w in colw)
            stack = est > 300
            # 首列若是短标签（如附录来源表里的「老师经文」「我的经文」），
            # 让它整行不折——否则三五个字被挤成一字一行，看着像断词。
            # 判据：首列最长不超过 6 字，且其它列明显更长。
            first_short = colw[0] <= 6 and len(colw) > 1 and max(colw[1:]) >= 12
            cls = []
            if wide:
                cls.append("wide")
            if first_short:
                cls.append("first-nowrap")
            cls_attr = f' class="{" ".join(cls)}"' if cls else ""
            t = [f'<div class="tbl-wrap{" stack" if stack else ""}">'
                 f"<table{cls_attr}><thead><tr>"]
            t += [f"<th>{inline(c)}</th>" for c in head]
            t.append("</tr></thead><tbody>")
            # data-label 给窄屏堆叠用（见 CSS 里的 ≤640px 分支）
            labels = [re.sub(r"<[^>]+>", "", inline(c)).strip() for c in head]
            for r in rows:
                cells = []
                for j, c in enumerate(r):
                    lb = labels[j] if j < len(labels) else ""
                    cells.append(f'<td data-label="{html.escape(lb)}">{inline(c)}</td>')
                t.append("<tr>" + "".join(cells) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
            continue

        # 配图占位（图未画出时，文字版就是图的内容）：
        #   ![图 3-1｜子山方位示意](fig:3-1)
        #   > 画面：正北十五度扇区，两条箭头一指出龙、一指凹风，凹处注"必须补宫"
        #   > 标注：扇区内标"壬山""子山""癸山"，缺口处标"必须补宫"
        #   > 风格：宣纸底墨线手绘，平面俯视，无阴影无立体
        #   > 读法：先定扇区，再跟两条箭头一进一出，缺口那侧就是要补宫的地方
        #   > 记一句：凹风从缺口进、气从缺口散，补宫补的是这个缺口
        # ｜后是图题；「> 画面/标注/风格/读法/记一句」五行紧随图行、不留空行。
        # 五段是完整的生图提示词：画面给构图，标注给图上文字，风格给画法，
        # 读法与记一句给这张图要教会人的东西。缺哪段就少写哪段，别空着占位。
        # 有图了把整组换成 ![说明](图片/xxx.png) 即可。
        fm = re.fullmatch(r"!\[([^\]]+)\]\(fig:([^)]*)\)", s)
        if fm:
            flush_para(); close_lists(); close_quote()
            label = fm.group(1).strip()
            fig_id = fm.group(2).strip() or label
            num, title, lead = label, "", ""
            if "｜" in label:
                num, rest = label.split("｜", 1)
                m2 = re.split(r"[:：]", rest, maxsplit=1)
                title = m2[0].strip()
                if len(m2) > 1:
                    lead = m2[1].strip()
            num = num.strip()
            head_txt = f"{num} · {title}" if title else num
            # 新体例（2026-11-07）：图行下一行是整段「绘制要点：…建议尺寸：…」。
            # 这一整段就是要直接喂给画师或生图工具的那段话，所以源里不拆行、不换段，
            # 卡片里也原样显示成一段——【画布】【方位】【构图】【标注】【看点】只着色不切块，
            # 读的人框选那一整段就能拿去用。
            if i + 1 < n and lines[i + 1].strip().startswith("绘制要点"):
                one = lines[i + 1].strip()
                i += 2
                body = re.sub(r"【(画布|方位|构图|标注|看点)】",
                              r'<span class="ph-k">【\1】</span>', inline(one))
                body = re.sub(r"(建议尺寸：[^。]*)", r'<span class="ph-size">\1</span>', body)
                out.append(
                    f'<figure class="fig-ph" id="fig-{html.escape(fig_id)}">'
                    f'<div class="ph-frame">'
                    f'<div class="ph-head"><span class="ph-ico">{FIG_ICO}</span>'
                    f'<p class="ph-t">{inline(head_txt)}</p></div>'
                    f'<p class="ph-one">{body}</p>'
                    f'</div><figcaption>图待补 · 先读文字版</figcaption></figure>'
                )
                continue
            rows = [("画面", lead)] if lead else []
            # 紧随其后的「> 画面：… / > 标注：… / > 风格：… / > 读法：… / > 记一句：…」并入本图
            j = i + 1
            while j < n:
                m3 = re.match(r"^>\s*(画面|标注|风格|读法|怎么看|记一句)[:：]\s*(.*)$",
                              lines[j].strip())
                if not m3:
                    break
                key = "读法" if m3.group(1) == "怎么看" else m3.group(1)
                rows.append((key, m3.group(2).strip()))
                j += 1
            i = j
            merged = []
            for k, v in rows:
                if merged and merged[-1][0] == k:
                    merged[-1] = (k, merged[-1][1] + "；" + v)
                else:
                    merged.append((k, v))
            # 固定渲染顺序：作者若写乱，按提示词的自然次序摆回去
            FIG_ORDER = ("画面", "标注", "风格", "读法", "记一句")
            merged.sort(key=lambda kv: FIG_ORDER.index(kv[0]) if kv[0] in FIG_ORDER else 99)
            out.append(
                f'<figure class="fig-ph" id="fig-{html.escape(fig_id)}">'
                f'<div class="ph-frame">'
                f'<div class="ph-head"><span class="ph-ico">{FIG_ICO}</span>'
                f'<p class="ph-t">{inline(head_txt)}</p></div>'
                + ('<dl class="ph-rows">'
                   + "".join(
                       f'<div class="ph-row{" ph-key" if k == "记一句" else ""}'
                       f'{" ph-prompt" if k in ("画面", "标注", "风格") else ""}'
                       f'{" ph-read" if k == "读法" else ""}">'
                       f'<dt>{k}</dt><dd>{inline(v)}</dd></div>'
                       for k, v in merged if v)
                   + "</dl>" if merged else "")
                + '</div><figcaption>图待补 · 先读文字版</figcaption></figure>'
            )
            continue

        # 引用块
        if s.startswith(">"):
            flush_para(); close_lists()
            if not in_quote:
                out.append("<blockquote>")
                in_quote = True
            content = s.lstrip(">").strip()
            if content:
                # 引用块内的警示标记
                cls = ""
                if content.startswith("[!WARN]") or content.startswith("⚠"):
                    cls = ' class="warn-line"'
                out.append(f"<p{cls}>{inline(content)}</p>")
            i += 1
            continue
        else:
            close_quote()

        # 列表（含任务清单 - [ ] / - [x]）
        m = re.match(r"^([ \t]*)([-*+]|\d+[.)])\s+(.*)$", line)
        if m:
            flush_para()
            indent = len(m.group(1).replace("\t", "    "))
            ordered = m.group(2) not in "-*+"
            typ = "ol" if ordered else "ul"
            content = m.group(3)
            ck = re.match(r"^\[([ xX])\]\s+(.*)$", content)
            is_ck = ck is not None
            if ck:
                # 任务清单一律按无序表渲染，勾选框由 CSS 画，点一下能打勾
                typ = "ul"
                content = ck.group(2)
            while list_stack and list_stack[-1][1] > indent:
                out.append("</li></%s>" % list_stack.pop()[0])
            if list_stack and list_stack[-1][1] == indent and (
                    list_stack[-1][0] != typ or list_stack[-1][2] != is_ck):
                out.append("</li></%s>" % list_stack.pop()[0])
            if not list_stack or list_stack[-1][1] < indent:
                out.append('<ul class="ck-list">' if is_ck else f"<{typ}>")
                list_stack.append((typ, indent, is_ck))
            else:
                out.append("</li>")
            if is_ck:
                on = " on" if ck.group(1).lower() == "x" else ""
                out.append('<li class="ck">'
                           f'<button class="ck-box{on}" type="button" '
                           'aria-label="标为已掌握"></button>'
                           + "<span>" + inline(content) + "</span>")
            else:
                out.append("<li>" + inline(content))
            i += 1
            continue

        # 普通段落
        close_lists()
        para.append(s)
        i += 1

    flush_para()
    close_lists()
    close_quote()
    if in_code:
        out.append("<pre><code>" + html.escape("\n".join(code_buf)) + "</code></pre>")
    return "\n".join(out), toc


# ---------- 作业与批阅状态 ----------
# 状态只有一份数据源：_数据/作业状态.json。页面上的徽标与总表看板都由它生成，
# 改完重跑 build.py 即可，不要在 md 里手写状态，否则两处会走样。

HW_DATA = os.path.join(ROOT, "_数据", "作业状态.json")


def homework_items():
    try:
        with open(HW_DATA, encoding="utf-8") as f:
            return json.load(f).get("items", [])
    except Exception as e:
        print(f"  ⚠ 读不到 {os.path.relpath(HW_DATA, ROOT)}：{e}")
        return []


def hw_badge(it):
    """作业页顶部：这一项交没交、批没批。"""
    if not it:
        return ""
    sub_ok = it.get("submit") == "已交"
    rev_ok = it.get("review") == "已批阅"
    return (
        '<div class="hw-status">'
        '<div class="hw-cell"><span class="hw-k">作业状态</span>'
        + (f'<b class="hw-v {"ok" if sub_ok else "no"}">'
           + ("已完成" if sub_ok else "未完成") + "</b>")
        + "</div>"
        '<div class="hw-cell"><span class="hw-k">批阅状态</span>'
        + (f'<b class="hw-v {"ok" if rev_ok else "no"}">'
           + ("已批阅" if rev_ok else "未批阅") + "</b>")
        + "</div>"
        f'<div class="hw-cell grow"><span class="hw-k">备注</span>'
        f'<span class="hw-note">{inline(it.get("note", ""))}</span></div>'
        '</div>'
    )


def hw_board(items):
    """总表页：把 11 次作业的状态汇成一张看板，替代手写表格。"""
    if not items:
        return ('<div class="empty-note">还没有状态数据。建 '
                '<code>_数据/作业状态.json</code> 后重跑 build.py。</div>')
    n = len(items)
    n_sub = sum(1 for i in items if i.get("submit") == "已交")
    n_rev = sum(1 for i in items if i.get("review") == "已批阅")
    nums = [(n, "次作业"), (n_sub, "已完成"), (n_rev, "已批阅"),
            (max(0, n_sub - n_rev), "待批阅")]
    head = ('<div class="hw-nums">'
            + "".join(f'<div><b>{v}</b><em>{lab}</em></div>' for v, lab in nums)
            + "</div>")
    rows = []
    for i in items:
        sub_ok = i.get("submit") == "已交"
        rev_ok = i.get("review") == "已批阅"
        rows.append(
            "<tr>"
            f'<td class="c" data-label="次">{i["no"]}</td>'
            f'<td data-label="作业">{html.escape(i.get("title", ""))}</td>'
            f'<td class="c dim" data-label="对应讲次">{html.escape(i.get("lecture", ""))}</td>'
            f'<td class="dim" data-label="题面要求">{html.escape(i.get("req", ""))}</td>'
            f'<td class="c" data-label="作业状态"><span class="tag {"ok" if sub_ok else "no"}">'
            f'{"已完成" if sub_ok else "未完成"}</span></td>'
            f'<td class="c" data-label="批阅状态"><span class="tag {"ok" if rev_ok else "no"}">'
            f'{"已批阅" if rev_ok else "未批阅"}</span></td>'
            f'<td class="dim" data-label="备注">{html.escape(i.get("note", ""))}</td>'
            "</tr>")
    table = ('<div class="tbl-wrap hw-wrap"><table class="hw-table"><thead><tr>'
             '<th class="c">次</th><th>作业</th><th class="c">对应讲次</th>'
             '<th>题面要求</th><th class="c">作业状态</th><th class="c">批阅状态</th>'
             "<th>备注</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>")
    tip = ('<p class="hw-tip">状态是活的：批阅推进后，各页徽标与本表一起更新，两处都以本表为准。</p>')
    return head + table + tip


def extract_toc(md):
    """抽取 h2/h3 做右侧页内目录。"""
    items = []
    for m in re.finditer(r"^(#{2,3})\s+(.*)$", md, re.M):
        lv = len(m.group(1))
        txt = re.sub(r"[*`]", "", m.group(2)).strip()
        anchor = re.sub(r"[^\w\u4e00-\u9fa5]+", "-", m.group(2)).strip("-")
        items.append((lv, txt, anchor))
    return items


def extract_title(md, fallback):
    m = re.search(r"^#\s+(.*)$", md, re.M)
    if m:
        return re.sub(r"[*`]", "", m.group(1)).strip()
    return fallback


# ============ 站点骨架 ============

VIS_JS = r"""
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

"""

JS = """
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
      var text = cap ? cap.textContent.replace(/\\s+/g, ' ').trim() : '';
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
"""

THEME = os.path.join(ROOT, "_工具", "theme")


def tpl(name):
    """模板与样式放在 theme/ 下，改版式不必动脚本。"""
    with open(os.path.join(THEME, name), encoding="utf-8") as f:
        return f.read()


def fill(tmpl, **kw):
    """用 @@KEY@@ 占位替换，避开 CSS/JS 里的花括号。"""
    for k, v in kw.items():
        tmpl = tmpl.replace("@@" + k.upper() + "@@", str(v))
    return tmpl


# 八宫二十四山。顺序按顺时针，起于坎（正北）。
# status: full=已成篇（正文页已写全） / taught=已开讲（课上讲过，正文页未建） / none=未开讲（本课未讲）
ALL_GUA = [
    dict(g="坎", sz="壬子癸", fang="北", no="一白", el="水", color="#1e5266", studied=True,
         note="主财与肾。三山中子居中，主精气神。",
         shan=[("壬", "财富能力 · 财商", "full"),
               ("子", "财库 · 家运", "full"),
               ("癸", "理财 · 主阴", "full")]),
    dict(g="艮", sz="丑艮寅", fang="东北", no="八白", el="土", color="#6d6a46", studied=False,
         note="少男、山与止。", shan=None),
    dict(g="震", sz="甲卯乙", fang="东", no="三碧", el="木", color="#2f7a46", studied=True,
         note="主长男与奋起。三山中卯居中，主肝。",
         shan=[("甲", "行动力 · 长房", "full"),
               ("卯", "人脉 · 桃花", "full"),
               ("乙", "文昌 · 自处", "full")]),
    dict(g="巽", sz="辰巽巳", fang="东南", no="四绿", el="木", color="#6f7b2e", studied=True,
         note="长女、风与入。三山中巽居中，主风评与相互作用。",
         shan=[("辰", "水库与抢夺", "full"),
               ("巽", "风评 · 慕强与自强", "full"),
               ("巳", "起 · 人间第一流", "full")]),
    dict(g="离", sz="丙午丁", fang="南", no="九紫", el="火", color="#8a4436", studied=False,
         note="中女、火与明。", shan=None),
    dict(g="坤", sz="未坤申", fang="西南", no="二黑", el="土", color="#8a6a3a", studied=True,
         note="主母与田土。三山中坤居中，主脾胃与妇科。",
         shan=[("未", "利润 · 副业", "full"),
               ("坤", "家运 · 妇科", "full"),
               ("申", "链接 · 文昌", "full")]),
    dict(g="兑", sz="庚酉辛", fang="西", no="七赤", el="金", color="#6b6257", studied=True,
         note="少女、泽与口。见水横财，见砂横祸。",
         shan=[("庚", "应对危机 · 硬核", "full"),
               ("酉", "欲望 · 桃花", "full"),
               ("辛", "人情世故 · 表达", "full")]),
    dict(g="乾", sz="戌乾亥", fang="西北", no="六白", el="金", color="#6d4258", studied=True,
         note="父、天与家风。三山中乾居中，主顶梁柱与文昌思辨。",
         shan=[("戌", "磁场 · 沟通上位", "full"),
               ("乾", "家风 · 顶梁柱", "full"),
               ("亥", "气足神足 · 内耗", "full")]),
]

# 每山在罗盘上的角度：子＝0°，顺时针递增，一山 15°
def mountains():
    out = []
    for gi, g in enumerate(ALL_GUA):
        sz = g["sz"]
        for i in range(3):
            label, st = (g["shan"][i][1], g["shan"][i][2]) if g["shan"] else ("", "none")
            out.append(dict(name=sz[i], gua=g, gi=gi, idx=i, label=label, st=st,
                            deg=gi * 45 - 22.5 + 7.5 + i * 15))
    return out


STAT_LABEL = {"full": "已成篇", "taught": "已开讲", "none": "未开讲"}

# 罗盘意象提要。已开讲十八山取自 Ⅱ 线各页「山性类象」与一句话收束；
# 未开讲六山只用易学通行类象，悬停时注明，不冒充本课讲义。
# 每山：(盘面短签, 悬停详解)。短签控制在四字以内，十五度一格放得下。
SHAN_IMAGE = {
    "壬": ("阳气", "阳水流动而蕴藏，藏精神与资本；主肾阳（气）、行动力与武贵。文气须借对宫丙水。"),
    "子": ("财库", "阳水正位，兼具阴阳两重；主精气神、肾与家底，是家的「根器」，论存不论赚。"),
    "癸": ("肾阴", "阴水，主肾阴、血与妇科；论理财守成，见砂女当家、见水妇难孕。"),
    "丑": ("田土", "丑为牛、为金库，季冬湿土；主田土库藏与耕耘。未开讲，此处只列通行类象。"),
    "艮": ("山止", "艮为山、为止、为少男；主鼻手关节，论定力与阻滞。未开讲，此处只列通行类象。"),
    "寅": ("长生", "寅为虎、为长生，孟春木始；论生发与开创。未开讲，此处只列通行类象。"),
    "甲": ("行动", "十干之首，阳木统震气；主胆肝与脑神经，论行动力、突破与长房。"),
    "卯": ("人脉", "卯为冒，仲春琼林；主肝、四肢与毛发，论人脉桃花——用得好是人脉，用不好是烂桃花。"),
    "乙": ("文昌", "阴木，甲木之辅，柔韧曲润；主肝与项发，论文昌、自处与依附沟通。"),
    "辰": ("水库", "辰为震，季春木气最重；为水库，主皮肤肩背，论资源聚散与抢夺。"),
    "巽": ("风评", "巽为木、为风、为长女；主神经气管与头发，论风评、进退与自强。"),
    "巳": ("起", "巳为起，万物毕尽而起；主心眼咽喉，论拔尖、起运与换赛道。"),
    "丙": ("太阳", "丙为太阳之火，主文明与礼；应目与胆。未开讲，此处只列通行类象。"),
    "午": ("火正", "午为火之正位，仲夏；应心与目，论光明与名气。未开讲，此处只列通行类象。"),
    "丁": ("灯烛", "丁为阴火、灯烛；应心血，论细察与文书。未开讲，此处只列通行类象。"),
    "未": ("利润", "阴土，阴气已长；主脾胃肌肉与消化，论利润、副业与人脉信誉。"),
    "坤": ("家运", "坤为地，主母与田土；应腹、胃肠与子宫，论家运、持家与妇科。"),
    "申": ("链接", "申为伸展，孟秋万物成就；主大肠、肺与经络，论人际链接与文昌。"),
    "庚": ("金刚", "庚为阳金、白虎，季秋肃杀之气最重；主头骨、肺与大肠，论硬核与应对危机——见水有风控，见砂只算赢面。"),
    "酉": ("口舌", "酉为泽口，仲秋金正，戌亥天门旁那口钟；主肺、咽喉与口，论欲望与桃花——见水可控，见砂失控。"),
    "辛": ("珠玉", "辛为阴金、珠玉，白虎之柔者；主肺、牙与咽喉，论人情世故与表达——见水发现美，见砂反馈苦。"),
    "戌": ("磁场", "戌为灭，季秋肃杀归土；论磁场、疑滞与沟通上位者。"),
    "乾": ("家风", "乾为天，金主刚健决断；主头胸肺与大肠，论家风、顶梁柱与文昌思辨。"),
    "亥": ("气足", "亥为核，收藏内敛；论气足神足与内耗，也主思维深度与城府。"),
}

# 八卦意象：(盘面短签, 悬停详解)。卦名取后天方位与家庭象，非本课讲义的部分不另作发挥。
# 盘面短签只用两字卦德（乾健、坤顺、震动、巽入、坎陷、离明、艮止、兑悦），
# 45° 一格放得下、不会跨到邻格；完整的卦象与人事意象在悬停详解里。
GUA_IMAGE = {
    "坎": ("水陷", "坎为水，一白居北；主肾与财库、中男。壬子癸三山，分讲气、神、血。"),
    "艮": ("山止", "艮为山、为止、为少男，八白居东北；丑艮寅三山，本课未开讲。"),
    "震": ("雷动", "震为雷，三碧居东；主长男与奋起。甲卯乙三山，讲行动、人脉与文昌。"),
    "巽": ("风入", "巽为风，四绿居东南；主长女与进退。辰巽巳三山，讲水库、风评与起运。"),
    "离": ("火明", "离为火，九紫居南；主中女与光明。丙午丁三山，本课未开讲。"),
    "坤": ("地顺", "坤为地，二黑居西南；主母与田土。未坤申三山，讲利润、家运与链接。"),
    "兑": ("泽悦", "兑为泽，七赤居西；主少女与口舌。庚酉辛三山，讲应对危机、欲望与本我、人情世故与表达。"),
    "乾": ("天健", "乾为天，六白居西北；主父与家风。戌乾亥三山，讲磁场、顶梁柱与气足神足。"),
}


def build_jifa_index(items, num):
    """Ⅵ 技法线索引页：按卦分组，同卦三山并排。只服务本线，不改其它线索引。"""
    groups = [("坎", "壬子癸"), ("坤", "未坤申"), ("震", "甲卯乙"),
              ("巽", "辰巽巳"), ("乾", "戌乾亥"), ("兑", "庚酉辛")]
    by_gua = {g["g"]: g for g in ALL_GUA}
    out = ['<div class="jifa-sec">',
           '<p class="jifa-lead">一山一页，四格横查。同卦三山并排——先看兼山落在谁身上，'
           '再看对宫把它推向哪边；飘转与深挖只记这一山的站位和落点。</p>']
    for gi, (gname, _) in enumerate(groups, 1):
        gua = by_gua[gname]
        mines = [p for p in items if (gi - 1) * 3 < p["order"] <= gi * 3]
        if not mines:
            continue
        cards = "".join(
            f'<a class="card" href="{p["slug"]}.html">'
            f'<div class="k">{num} · {p["order"]:02d}</div>'
            f'<h3>{html.escape(p["title"])}</h3>'
            f'<p>{html.escape(p["lead"] or p["slug"])}</p></a>'
            for p in mines
        )
        out.append(
            f'<section class="jifa-group" style="--gc:{gua["color"]}">'
            f'<header class="jifa-gh">'
            f'<span class="jifa-gbadge">{gname}</span>'
            f'<div class="jifa-gmeta"><h2>{gname}卦 · {gua["sz"]}</h2>'
            f'<p>{gua["no"]} · {gua["fang"]} · {GUA_IMAGE[gname][0]}　{gua["note"]}</p></div>'
            f'<span class="jifa-gn">{len(mines)} 山</span></header>'
            f'<div class="cards jifa-cards">{cards}</div></section>'
        )
    out.append('</div>')
    return "".join(out)


# ---------- Ⅶ 递进视图：从既有 md 现场抽取同颗粒度速查卡 ----------
# 这里只做「抽取 + 排版」，不写第二份经文/讲义；正文仍留在原来的线里。
STEP_SHAN = "壬子癸丑艮寅甲卯乙辰巽巳丙午丁未坤申庚酉辛戌乾亥"
SANYUAN_Q = {"地": "实际含义 · 有没有", "天": "根本内涵 · 是什么", "人": "人性影响 · 怎么用"}


def _clean_cell(s, limit=54):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = s.replace("**", "").replace("`", "").replace("> ", "").replace(">", "")
    s = re.sub(r"^\s*[-*]\s+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace("｜", " · ").replace("|", " · ")
    if len(s) > limit:
        return s[:limit].rstrip(" ·，、；：") + "…"
    return s


def _first_rows(lines, n=3, max_cells=3):
    rows, header_seen = [], False
    for ln in lines:
        t = ln.strip()
        if not t.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in t.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c or "") for c in cells):
            continue
        if not header_seen:
            header_seen = True
            continue
        rows.append(cells)
        if len(rows) >= n:
            break
    out = []
    for row in rows:
        parts = [c for c in row[1:] if c] or row
        out.append(_clean_cell(" · ".join(parts[:max_cells])))
    return out


def _prose_lines(lines, n=3, limit=54):
    out = []
    for ln in lines:
        t = ln.strip()
        if not t or t.startswith(("|", "!", "#")) or t.startswith("绘制要点"):
            continue
        if t.startswith(">"):
            t = t.lstrip("> ").strip()
        if not t:
            continue
        out.append(_clean_cell(t, limit))
        if len(out) >= n:
            break
    return out


def _split_sentences(s, n=3):
    parts = [p.strip() for p in re.split(r"(?<=[。！？；])", s) if p.strip()]
    return [_clean_cell(p) for p in parts[:n]]


def _section_fields(lines, n=3):
    vals = []
    for p in _prose_lines(lines, n * 3):
        for piece in _split_sentences(p, n - len(vals)):
            if len(vals) >= n:
                break
            vals.append(piece)
        if len(vals) >= n:
            break
    if len(vals) < n:
        for r in _first_rows(lines, n, 3):
            if len(vals) >= n:
                break
            vals.append(r)
    return (vals + [""] * n)[:n]


def _field_from(lines, limit=54):
    rows = _first_rows(lines, 1, 3)
    if rows:
        return rows[0]
    prose = _prose_lines(lines, 1, limit)
    return prose[0] if prose else ""


def parse_er_sections(md):
    """Ⅱ 线一页三山：拆成 山 -> 二级标题 -> 行。"""
    cur, sec, out = None, None, {}
    for ln in md.split("\n"):
        m1 = re.match(r"^# ([壬子癸丑艮寅甲卯乙辰巽巳丙午丁未坤申庚酉辛戌乾亥])山", ln)
        if m1:
            cur = m1.group(1)
            out[cur] = {}
            sec = None
            continue
        if cur is None:
            continue
        m2 = re.match(r"^## (.+)$", ln)
        if m2:
            sec = m2.group(1).strip()
            out[cur][sec] = []
            continue
        if sec:
            out[cur][sec].append(ln)
    return out


def parse_liu_sections(md):
    """Ⅵ 线一山四格：拆成 二级标题 -> 行。"""
    sec, out = None, {}
    for ln in md.split("\n"):
        m = re.match(r"^## (.+)$", ln)
        if m:
            sec = m.group(1).strip()
            out[sec] = []
            continue
        if sec:
            out[sec].append(ln)
    return out


def _pad(vals, defaults, n=4):
    vals = list(vals)[:n]
    return [(vals[i] if i < len(vals) and vals[i] else defaults[i]) for i in range(n)]


def _md_html(s):
    """md 行内 → 已转义的安全 HTML：保留 **粗体**，链接转 <a>。"""
    s = html.escape(s.strip(), quote=False)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", s)
    return s.strip()


def _md_blocks(lines):
    """md 行 → 按序块：p 段落 / q 引文 / t 整表 / ul 列表。

    断事台看全文，所以不截断、不摘要；只剥掉标题、图片与制作类说明。
    表格保留全部行（旧摘要只取前三行），兼山、对宫这类表必须整表。
    """
    out, para, quote, tbl, lst, ol = [], [], [], [], [], []

    def flush():
        if para:
            out.append({"k": "p", "h": _md_html("".join(para))})
            para.clear()
        if quote:
            out.append({"k": "q", "i": [_md_html(x) for x in quote]})
            quote.clear()
        if lst:
            out.append({"k": "ul", "i": [_md_html(x) for x in lst]})
            lst.clear()
        if ol:
            out.append({"k": "ol", "i": [_md_html(x) for x in ol]})
            ol.clear()
        if tbl:
            rows = [[_md_html(c) for c in r] for r in tbl]
            out.append({"k": "t", "h": rows[0], "r": rows[1:]})
            tbl.clear()

    for raw in lines:
        t = raw.strip()
        if not t:
            flush()
            continue
        if t.startswith("!") or t.startswith("绘制要点") or t.startswith("建议尺寸"):
            flush()
            continue
        if t.startswith("#"):
            flush()
            if t.startswith("###"):          # 节内小标题留着，像「兼山三条件」
                out.append({"k": "h", "t": _md_html(t.lstrip("#").strip())})
            continue
        if t.startswith("|"):
            if para or quote or lst or ol:
                flush()
            cells = [c.strip() for c in t.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c or "") for c in cells):
                continue
            tbl.append(cells)
            continue
        if t.startswith(("- ", "* ")):
            if para or quote or tbl or ol:
                flush()
            lst.append(t[2:])
            continue
        if re.match(r"^\d+[.、]\s*\S", t):
            if para or quote or tbl or lst:
                flush()
            ol.append(re.sub(r"^\d+[.、]\s*", "", t))
            continue
        if t.startswith(">"):
            if para or lst or ol or tbl:
                flush()
            body = t.lstrip("> ").strip()
            if body:
                quote.append(body)
            continue
        if quote or lst or ol or tbl:
            flush()
        para.append(t + " ")

    flush()
    return out


def _block_text(blocks, limit=0):
    """块 → 一段纯文本（用于校验与摘要）。"""
    parts = []
    for b in blocks:
        if b["k"] in ("p", "q"):
            parts.append(b.get("h") or " ".join(b.get("i", [])))
        elif b["k"] == "ul":
            parts.append("；".join(b["i"]))
        elif b["k"] == "t":
            parts.append("；".join("：".join(r) for r in b["r"]))
    s = re.sub(r"<[^>]+>", "", " ".join(parts))
    return s[:limit] if limit else s


# 六维：断事时客户先给的是「哪一维」，不是「哪一节」。
# 每一行＝(本山应什么, 见砂, 见水, 先问这一句)，逐条取自 Ⅱ 山性类象、
# 见水见砂总纲与转译、形煞表、自查表，只做归拢与压句，不添新断语。
DESK_DIM_KEYS = ["身体", "性格", "六亲", "事业财运", "婚姻", "形煞"]
DESK_DIM = {
    "壬": [
        ("肾、膀胱、泌尿生殖、淋巴；延及腹泻、痢疾", "壬砂高起：阳气足、体格与胆气好",
         "畏寒盗汗、腰酸、尿不尽；形煞重则懒、直不起腰",
         "怕不怕冷？夜里盗汗？腰直得起来吗"),
        ("阳旺则 man、让人信服；阳虚则自卑", "有决断、有担当，说话算数",
         "自卑、点头哈腰、没劲儿", "家里男人说话有没有分量"),
        ("中男（老二）→老五→老八", "儿孙身体好、气质佳",
         "二房先应：男丁难养、孩子体弱", "老二十五到四十这一段怎么样"),
        ("财富能力·主阳；壬山单发只发武", "发武贵、有位有权、有声望排场",
         "水清而少：有子但穷；一箭去：气全泄、财留不住", "是实权岗还是虚名？钱留不留得住"),
        ("婚育看子嗣，这一山不讲感情", "—",
         "子嗣艰难：生女多、男丁少", "结婚几年？生育顺不顺"),
        ("正北一箭去、葫芦样", "壬亥火尖砂：头脑、血压",
         "一箭去：孩子没精神；葫芦样：腰肾伤延脾胃", "正北是不是下坡楼梯、四面夹水"),
    ],
    "子": [
        ("肾、膀胱、耳道、泌尿生殖；主精气神", "好砂：精气神足、能扛事",
         "没精神、摆烂；水大则中男与女主同病（肾、耳、糖）", "是不是干什么都提不起劲"),
        ("肾足则有志向；肾虚则想躺平", "有志向、扛得住事",
         "没劲儿、高兴不起来、摆烂", "最近是不是什么都不想干"),
        ("中男先应（老二/四十上下/奔波），水大则全家", "家运旺、人财两得",
         "男丁难养、主人离乡；再延及女主人", "老二这一段、女主人身体"),
        ("财库·家运；存钱能力不是挣钱能力", "金钱库：财库充盈",
         "财库穿底：钱进来就流走、家运逐年小", "存款是不是总卡在某个数"),
        ("子午卯酉，四桃花之一", "对宫午见水：桃花、丑名外扬，为桃花不顾生意",
         "桃花局「又菜又爱玩」；重则妻离子散、人财两空；先天乾有煞：二房婚离", "有没有桃花是非？是不是分房"),
        ("正北凹风、项囊袋", "火尖砂（三角塔、三角顶棚）：大房伤亡、二房盲，布局绝不作三角",
         "凹风煞：生殖难育；项囊袋：女主人应凶", "正北有没有缺角凹陷、三角物"),
    ],
    "癸": [
        ("肾阴、子宫、妇科、内分泌", "—",
         "宫寒、月经不调、腰疼；一条枪则阴虚阳亢；癸水见丁山：钱送医院", "月经、腰疼、有没有肌瘤"),
        ("中女·家中女性；这一山主守财", "女当家、说话顶用、丈夫惧内（尊重老婆）",
         "阴虚阳亢：骄横、言语攻击、PUA", "家里谁说了算？吵架谁先开火"),
        ("中女、家中女性；兼丑则及艮所主", "内助得力、女人当家",
         "夫妻缘薄、分房各过；被婆婆小姑相逼，姑嫂成仇", "跟丈夫说不说得上话？婆媳姑嫂如何"),
        ("理财能力——不是赚，是守", "女主能发家（限上元运）",
         "守不住：癸水见丁山，钱最后都送进医院", "家里的钱谁管、守不守得住"),
        ("夫妻性生活、例假都归这一山", "女高于男、丈夫矮一头",
         "夫妻缘薄、生不出孩子在家里没位置、家庭破裂", "结婚几年？有没有孩子？是不是各过各的"),
        ("一条枪、葫芦样", "葫芦样（灶连灶）：女强、丈夫矮一头；癸丑兼砂：左脚伤",
         "一条枪：阴虚阳亢、家庭破裂；不齐正：妇科＋姑嫂成仇", "正北偏东是不是直冲、水塘歪斜"),
    ],
    "未": [
        ("胃、腕、皮肤、肌肉、脾、消化系统", "—",
         "未丁兼顾水：胃、子宫、经血＋心、眼两处同病", "胃、皮肤、月经"),
        ("以利为先、不讲武德、闲不下来；有江湖气", "挣钱路子偏，但挣着了",
         "敢拿命换钱（斜飞反弓）", "是正经生意还是偏门？敢押身家吗"),
        ("三房特别应验；未砂又作大房中房臭名扬（两说并存，按排位核）", "丑砂：自己赚、儿子败",
         "未丁同病，女主身体先应", "老三这一房、儿子花不花钱"),
        ("利润：主业之外的高利润副业", "挣钱路子偏但挣到了，名声看形正不正",
         "有副业的想法，干不成即见水", "有没有副业？干成了没有"),
        ("三房；未砂又作大房中房", "丑癸砂：同床异梦、分居、感情变淡", "—", "夫妻是不是分房、各过各的"),
        ("鸡爪形、破碎", "鸡爪形：名声从「灰」滑到「黑」",
         "斜飞反弓：敢赌到极致，伤亡、家产不保", "西南水是不是 45° 直去、砂形破不破"),
    ],
    "坤": [
        ("腹、胃肠道、子宫；湿重浮肿、皮肤病、眩晕、中气虚", "坤砂主快乐：肠道血清素足、有意志力",
         "湿重浮肿、久治不愈的胃病；水形破散：腹疾、肿瘤风险", "肠胃、湿气、睡眠哪条最重"),
        ("内修之山：家和万事兴", "能持家、有幸福感",
         "控制欲、性欲失衡、不幸福", "这个家暖不暖？谁在操心"),
        ("老母、女主、家中所有女性", "女人持家、家运好；配乾砂：女强男弱",
         "伤妻房：身体、运程、名声必应其一；配艮水：妈宝男", "母亲/妻子状态、儿子依不依赖妈"),
        ("家运·利润与幸福感", "血财：靠团队、流量、人头赚钱",
         "家运起不来，湿气重拖累", "是不是靠人头赚钱？家运逐年小？"),
        ("坤为母、为承载", "女强男弱，夫有压力、没事找事",
         "配子水：婚姻不稳；配巽水：克妻再娶；伤妻房必应其一", "夫妻谁强谁弱？是否分房"),
        ("坤砂＋离砂：三房旺、二房难", "破军样：腹疾加重、家运不稳",
         "配巽水：贤妻病亡、药罐不离房", "西南水形散不散、有没有七叉飞斜"),
    ],
    "申": [
        ("大肠、经络、肺、骨骼、呼吸系统", "—",
         "申水＋庚水：口舌毒；不外放则经血病", "呼吸、经络、经血"),
        ("探索欲、好奇心、偏门想法；受益终生，受害也终生", "看见世间的美：艺术、知书达理",
         "跟世界接得不对：怪癖、钻牛角尖、抑郁", "想法是不是跟同龄人不一样"),
        ("小女、长女、孩子", "女儿漂亮、懂道理、艺术好",
         "子女婚姻晚或离；小女随人走、早恋；坤申皆水：老来孤苦", "女儿的学业、交友、早恋"),
        ("链接、传递——低维本维高维都能接", "接得上：艺术、文昌、名声",
         "接得不对：神卜或抑郁，走不上正路", "靠什么吃饭？是不是偏门/艺术"),
        ("兑为少女，子女的婚归这里看", "—",
         "子女婚姻晚或离；申水＋庚水：晚婚、孩子撒谎骂人", "结婚早晚、孩子有没有早恋"),
        ("申砂＋庚位：官司口舌、受气包", "申砂＋庚位：重则手术、车祸",
         "申水＋寅水：神卜或抑郁；西南见水透风：抑郁倾向", "西南有没有水？洗衣机水管外机"),
    ],
    "甲": [
        ("胆、肝、脑神经、面部神经", "甲风为凶：头面痉挛、抽搐麻痹",
         "胆病、脑神经、呕吐；腹胀肝病；兼真水：面瘫、阴阳脸", "脸对不对称？有没有抽？肝功"),
        ("奋进之力——有没有那个劲", "有突破精神、敢创新（像天冲星）",
         "循规蹈矩、坐吃山空、佛系不上进", "这家人想不想动？熬不熬夜"),
        ("长房（一四七）", "甲庚两并砂：富而缺儿",
         "斜飞水箭：长房无儿；配兑水：留不住人", "老大这一房、孩子几个"),
        ("行动力＝有没有；功名看官贵", "有冲劲、能开拓；出武官、法官、医师（只认三条）",
         "不上进、坐吃山空；配兑水：又穷又爱吹", "是创业还是守摊？有没有真干"),
        ("长房（一四七）", "—", "斜飞：懒到极致，娶不下媳妇、没人愿意跟", "婚育顺不顺"),
        ("砂形破碎逼压、拳头砂", "破碎逼压：招盗、争斗；拳头砂：打斗、官司",
         "斜飞水箭冲宅：长房无儿、腹胀肝病", "东边有没有 45° 快流、独峰逼压"),
    ],
    "卯": [
        ("肝、四肢、十指、毛发；主关节（手指）", "—",
         "配酉水：手部应灾、左手缺指", "手指关节、肝"),
        ("好也因「多」，坏也因「多」：遍地开花", "人脉生财、桃花旺",
         "钱花不到刀刃上、为他人做嫁衣", "朋友多不多？钱花在谁身上"),
        ("长房（147）", "配午尖砂：长房心脏血压眼疾；配酉水：多生女",
         "—", "长子健康、生男生女"),
        ("人脉·琼林与桃花", "靠关系拿货、中介、平台",
         "为他人做嫁衣、贷款、大方借钱", "做不做中介平台？有没有贷款"),
        ("子午卯酉之中，桃花属卯", "桃花朵朵开：周边莺莺燕燕",
         "配酉水：婚姻不稳、淫秽破家", "桃花是非？婚姻稳不稳"),
        ("鸡爪形、压迫", "鸡爪形：出贼出匪、狐朋狗友；压迫：争斗",
         "成方深聚：先吉后凶、钱留不住", "东边砂形七歪八斜？"),
    ],
    "乙": [
        ("肝、项部、头发、手指", "—",
         "曲钩成形：肝郁、肝病久治不愈", "情绪、睡眠、肝功"),
        ("柔弱而生生不息，像藤蔓：靠依附与沟通达成", "出读书人、文气好",
         "浪漫过头、不落地：追星、打赏、裸辞去西藏", "有没有不落地的爱好？追星打赏？"),
        ("长房", "配辛水：贤内助、家有名声",
         "配辰水：女孩婚姻受阻、女儿性格霸道", "女儿的婚恋、配偶角色"),
        ("文气·如何自处；催文科不催理科", "文昌内发、出读书人",
         "依附过度、曲折达成；破军样：财富人丁两失", "文科怎么样？学不学艺术"),
        ("长房", "尤主内贤良：妻贤、男主外女主内", "配辰水：女孩婚姻受阻、乳房手术", "女儿婚恋、乳房健康"),
        ("乙砂＋庚砂", "配庚砂：文昌内发；凶则文化垄断式自负",
         "曲钩成形：肝郁久病；破军样：家运急转直下", "东南水是不是弯曲破散"),
    ],
    "辰": [
        ("皮肤、肥肉、肩胸背；右副乳结节应巽，左应坤", "—",
         "作息乱、痔疮、皮肤瘙痒", "作息、皮肤、痔疮"),
        ("抢夺——有没有能量去夺", "垄断、排他、把资源夺走",
         "不好意思拒绝、不自律", "是抢别人还是被抢？"),
        ("巽卦地元，长女（配庚水看婚恋）", "—",
         "缺角：风评从追捧翻成对抗", "长女、家里风评"),
        ("抢夺：有没有那个能量", "能垄断、发富但名臭，树大招风遭反噬",
         "被抢、能量漏、不好意思拒绝", "生意是抢来的还是被抢的"),
        ("辰庚配水（先后天深挖）", "—",
         "配庚水：被抢得开心＝嫁得好", "长女婚恋、嫁得如何"),
        ("砂形破碎斜", "破碎斜飞：反遭仇家追杀、反噬",
         "一条枪最烈；三角塘：出军贼、以掠夺为业", "东南有没有三角塘、一条直枪"),
    ],
    "巽": [
        ("头发、神经、气管、胆经、肱股、食道、肠道、左肩、淋巴、血管", "—",
         "胆疾、中风、风湿、坐骨神经、哮喘、淋巴、忧郁", "头发、气管、神经痛"),
        ("风评·慕强与自强", "自强、不仰慕不追随",
         "无主见、易反复、耳根子软", "是不是容易被带、被 PUA"),
        ("长女长媳", "配坤砂：长女长媳个个夸",
         "把幸福寄托在强者身上、羡慕别人家男人", "女儿/儿媳状态、有没有跟人比"),
        ("风评：名声就是资产", "女当家、人缘好、名牌效应被模仿",
         "跟随强者、风评被带坏；斜飞：劳神耗财", "靠名声吃饭？口碑怎么样"),
        ("长女长媳", "女当家", "慕强：偏爱年长男子、找干爹，极易出轨；三家夫君不到头", "婚姻里谁做主？有没有私奔"),
        ("凶乾砂", "凶乾砂：女优男弱，男人压力大",
         "鸭公脚、斜飞：风评、私奔、官司；巽坤都水：贤妻病亡", "东南角是不是一片水塘斜冲"),
    ],
    "巳": [
        ("咽喉、齿、肛门、眼目、心脏系统", "配丙砂：甲状腺、甲亢（男痔疮、女咽喉）",
         "不论砂水：喉咙上火、慢性咽炎；配壬亥砂：长房中年尿毒症", "感冒是不是先嗓子疼？甲状腺？"),
        ("拔尖·正不正", "处处拔尖、人中龙凤",
         "猎奇、换赛道、闲不住、阈值高", "是不是样样要第一？爱尝鲜？"),
        ("二房（中子）", "配丙砂：清高、眼界窄",
         "配壬亥砂：长房中年男性", "老二这一房、长子中年"),
        ("拔尖：学习、经商、当官处处第一", "拔得头筹",
         "另辟蹊径、异乡、小众赛道", "做到第一没有？是不是在外地"),
        ("二房（中子）", "—", "假夫假久长：关系靠猎奇、不长久；见水必脱发", "婚姻在哪？稳不稳"),
        ("配丙砂、再配乾亥砂", "配丙砂：清高；再配乾亥砂：阴盛阳衰",
         "七八桠：秦楼楚馆；巳未亥三处见水：抛弃子女", "东南水是不是分叉七八道"),
    ],
    "戌": [
        ("腿、命门、踝足、胃、皮肤、肌肉", "配丙砂：头疾、血压、心胃",
         "—", "腰腿、血压、胃"),
        ("磁场与沟通上位", "磁场乱、疑神疑鬼、朝令夕改",
         "压力大、刀子嘴豆腐心", "是不是说了不算、一惊一乍"),
        ("乾卦地元，房份按排位核", "家风不正、管理乱",
         "六亲缘浅", "跟家里人亲不亲？父亲状态"),
        ("接不接得上位", "管理乱、被人当枪使",
         "沟通上位、吃到时代红利；对宫辰水：发财不正、给人铺路", "有没有贵人提携？是不是在铺路"),
        ("乾卦地元，夫妻看「同林鸟」", "—",
         "戌水散乱：妻子不与其同流，大难临头各自飞", "遇事夫妻是不是各顾各"),
        ("火星砂、反弓", "火星砂：招火险、惊恐；破碎：锅碗自响",
         "辰水对冲：发财不正、牢狱灾；五鬼火：头脑混乱", "西北有没有烟囱、尖角、厨房堆火"),
    ],
    "乾": [
        ("头、胸、大肠、肺、右足、右下腹、男科", "—",
         "头疾、筋骨风湿、肺炎、硬性外伤；落枕、转筋", "头痛、落枕、外伤史"),
        ("家风家教、顶梁柱", "压力传下去、管不住人",
         "家风正、言传身教、出人才", "家里谁立规矩？管不管得住"),
        ("父、祖父、家长、一把手", "支柱受损：管不住人、夫妻吵架才能沟通",
         "老父兴家、福泽深厚", "父亲/丈夫这一根梁稳不稳"),
        ("家风与顶梁柱", "富而不贵（乾卦缺＝恶水）：能赚不能攒",
         "出人才、读书有名声", "是贵还是只富？一眼看得到头吗"),
        ("老父／顶梁柱", "夫妻吵架才能沟通；配巽水：后劲不足、损本宫",
         "配巽水：耳根子软、异性缘好", "夫妻是不是吵了才说得上话"),
        ("破军倾斜砂、单肠路", "破军倾斜：老父、三房意外；上午火砂：车祸头脚伤",
         "乾卦缺：算恶水、富而不贵", "西北有没有佛堂厨房、火砂"),
    ],
    "亥": [
        ("头、肾囊、血液、泌尿；血压血脂血糖", "肺气不宣、疝气脱肛、器官下陷",
         "气足神足但内耗；水冲巳：勤劳脱发闹子媳", "血压血脂血糖、有没有夜啼"),
        ("思维内核与精神内耗", "气虚神弱、短浅、发富不久长",
         "气足神足、思维深刻、城府深、内耗", "是深沉还是短浅？内耗重不重"),
        ("老父／少男", "配寅明水：父与少男相依命",
         "配壬位：老父糖尿病、三高；冲巳水：闹子媳", "老父身体、子媳关系"),
        ("可辅助、不可核心", "短浅、只看眼前、发不久长",
         "思维深、城府深；灰色收入、提成", "是主业还是偏门？发得久不久"),
        ("对宫巳水，夫君与家风看这里", "配巳水：家风底线失守、名声受损", "—",
         "家里名声、夫妻底线"),
        ("高大亥砂、方团水塘", "高大亥砂：发富不久长、钱财耗光；方团水塘：小儿夜啼",
         "亥砂＋巳水：破车加破油；人杀＋巳丙水：排毒系统受创", "西北有没有大砂、方塘"),
    ],
    "庚": [
        ("头骨、骨骼、肺、大肠", "庚申两字砂：男左女右手骨伤",
         "骨折、脱臼、癌症；兼水：经络不通、肝气郁结", "骨头、旧伤、癌症家族史"),
        ("硬核——正着是风控，反着是投机", "急躁莽撞、没有风控",
         "杀伐果断、有魄力、风险判断准", "遇事算不算退路？"),
        ("七房（少女）／武职", "配甲水：长子无后、不管孩子",
         "配壬砂辰砂：二房文武双全；兼水：老二婚闹", "老二这一房、孩子管不管"),
        ("应对危机的能力", "莽撞投机、赌博以小博大、惹是生非",
         "风险投资、短线、别人恐慌时进场；投的是精力不是钱", "是创业还是投机？"),
        ("七房（少女）／老二这一房", "—", "庚申兼水：老二婚闹或家破", "老二这一房的婚"),
        ("飞刀形、直冲本宅", "飞刀直冲：官司口舌缠身，最忌正对门窗",
         "配甲水：长房无后；配辰水：长房二房破灾", "西边有没有刀形物正对门窗"),
    ],
    "酉": [
        ("骨骼、小肠、精血、肺、呼吸", "—",
         "肺主肃降，酉主精血；水不端正则耗", "呼吸、精血"),
        ("欲望与本我", "纵欲、沉迷、脑子发懵、精虫上脑",
         "浪漫、兴趣广、欲望可控", "是爱好还是沉迷？"),
        ("七房（少女）／长房", "配巽水：长女长媳手术灾",
         "配卯水：女儿婚恋不顺", "女儿、长媳的婚与身体"),
        ("欲望放大器：吃喝玩乐、学问都是欲望", "配卯水：破财、超前消费、管不住手",
         "兴趣广，什么都想试", "有没有管不住手的消费"),
        ("七房（少女）／长房", "直硬冲宅：桃花劫、未婚先孕",
         "细条斜飞：风流不顾家、妻子独守空房；不离婚也必有一人重病", "婚姻出没出问题？"),
        ("直硬冲宅、脏乱闭塞", "直硬冲宅：桃花劫、私胎、长房绝后",
         "细条斜飞：比宽大水更散", "酉位是不是堆杂物、常年不开窗"),
    ],
    "辛": [
        ("肺、牙、咽喉、胸", "辛砂：呼吸系统病、医药难调；配乙水：肝病、小儿受害",
         "—", "久咳、咽炎、牙病"),
        ("人情世故：心里有没有爱", "怨气重、着相、话语带刺、思虑重火气大",
         "心软、会表达、让人如沐春风", "是真心还是技巧？"),
        ("七房（少女）／长媳", "配乙水：孩子体弱、说话迟",
         "配乙卯砂：长媳贤惠孝顺", "长媳、小儿"),
        ("以口为业、会办事", "辛戌兼顾砂：牢狱官非、家财破",
         "律师、教师、文艺、讲台", "是不是靠嘴吃饭？"),
        ("七房（少女）／长媳", "—", "配乙卯砂：长媳贤惠、对宫相催", "长媳这一门"),
        ("尖刀形、刀剑明露", "尖刀直冲：肺病难调、医药无效；刀剑明露：刑罚、动刀",
         "辛戌兼水：以口为业", "西边有没有刀剑利器明露"),
    ],
}


# 卦体六维：只从 Ⅱ「卦体 · X卦整体」的论断、见水总断、见砂一句话里压句，
# 按与山级相同的六维归位。卦没有单列的一维留「—」，不替课堂补写。
# 顺序固定：身体 / 性格 / 六亲 / 事业财运 / 婚姻 / 形煞。
GUA_DIM = {
    "坎": {
        "lead": "坎是一家的「藏」——藏得住，才谈得上发。",
        "w": "精气神差，财运跟着不佳，妇科也容易出问题。",
        "s": "坎要「实」，实才藏得住；环抱砂最优，砂太近则不分房份、皆应。",
        "d": ["生殖泌尿与下丹田、耳道体液、肾功能", "抗压与容错率、逆商",
              "中男二房；流乾应老父、流艮应三房", "财库、家底、工作能力；水形七桠叉则财产不绵长",
              "桃花与性能力；坎水见兑离水，少贫中富内妻贤", "七桠叉、寒透风（砂中间断）、逼压宫"],
    },
    "坤": {
        "lead": "坤卦看的是「这个家能不能养人」——养得住人、养得出利润、养得起子孙。",
        "w": "坤卦见水最关键的一点：阴性因素的干扰。",
        "s": "二黑砂齐整高大秀，为官清正妻子贤；艮水来照，福寿又双全。",
        "d": ["消化系统、子宫、脂肪与胸乳", "掌控欲、吝啬、为均",
              "母亲、众、子孙；养得起子孙", "产能、利润、蕴养；养得出利润",
              "东南西南并现水，克妻再娶最悲伤；不克不离定淫乱", "二黑砂「完全」＝满卦皆砂；金城环护"],
    },
    "震": {
        "lead": "震卦好，成长上限高；震卦坏，不是没天赋，是上限被压住了。",
        "w": "震水遇到兑艮砂，一四七房定绝家。",
        "s": "三碧全体砂，文武共兴家；若配乾兑水，上中一鲜花。",
        "d": ["肝胆", "奋起、行动力、执行力", "长男、一四七房",
              "事业、文才、官贵、成长上限与阶级跃迁", "—", "整卦皆砂是吉的前提；上限被压住"],
    },
    "巽": {
        "lead": "巽主「外来的东西进来」，全部吉凶落在「关系」上。",
        "w": "巽坤顺水最不良；逆水（水口倒左）能留财，顺水就败。",
        "s": "见砂就是把根儿补齐；根虚则易被牵动。",
        "d": ["神经、免疫、内分泌；凡外部侵扰、感染、邪风", "进退、柔韧；根儿是虚的，易被牵动",
              "长女、长媳", "风评、近利；周遭捧你还是攻你", "—",
              "巽下断，根虚则易被牵动；顺水才坏，逆水能留财"],
    },
    "乾": {
        "lead": "乾主「往上走的盼头」——家风、方向、祖宗庇佑，都是它管。",
        "w": "乾水流过兑卦出——水过兑宫出武职。",
        "s": "家风歪、顶梁柱损、身体与灾祸跟上来。",
        "d": ["头、胸、大肠、肺、右足；头疾、筋骨风湿、肺炎", "刚健主动、果决自尊、自强不息",
              "父、君王、一把手、贵人、祖宗蒙荫", "方向与纲领、能量的出口；看家风能不能守住财",
              "火烧天门，男主人压力极大、脾气暴躁，给不了家里好的回馈",
              "明火烧天门＝西北厨房、正南开门；暗火烧天门＝西北五鬼火"],
    },
    "兑": {
        "lead": "兑是入世之卦，管的是人与外部世界打交道的能力。",
        "w": "见水「横财」；最怕兑水聚坤出，水从哪儿起、从哪儿出比水有多大更要紧。",
        "s": "见砂「横祸」；兑卦的毛病常出在「话」上。",
        "d": ["口、舌、肺、呼吸系统、皮肤、九窍", "刚锐决断、锋芒外露；敢入世的勇气",
              "少女", "见水横财；人事、官非、口舌、应对危机", "—",
              "见砂横祸；最怕兑水聚坤出"],
    },
}


def shan_ruler_data():
    """给「风水论断推演」的廿四山尺提供单一源数据。

    山级一句话、度数、五行、状态来自附录《二十四山速查》表；
    卦级总纲与见水/见砂总断来自 GUA_DIM（本身来自 Ⅱ 卦体段）。
    只读取、不改写任何 md。艮离二卦与未讲六山统一标「暂未开讲」，不编造。
    度数即工具罗盘 cpt() 的角度：子 0° 在下(北)、午 180° 在上(南)，二者同口径。
    """
    src = os.path.join(ROOT, "附录", "03 二十四山速查.md")
    if not os.path.exists(src):
        return {"shan": [], "gua": {}}
    text = open(src, encoding="utf-8").read()
    section = text.split("## 二十四山表", 1)
    if len(section) < 2:
        return {"shan": [], "gua": {}}
    section = section[1].split("\n## ", 1)[0]

    # 站点页 slug：山 -> Ⅱ 卦页锚点，用于「查看详情」；附录03 作兜底
    shan = []
    for line in section.splitlines():
        line = line.strip()
        if not line.startswith("| ") or "---" in line or line.startswith("| 山 "):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 6:
            continue
        name_cell, gua, rng, wuxing, brief, status = cells[:6]
        m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", name_cell)
        name = (m.group(1) if m else name_cell).strip()
        href = ("../../" + m.group(2)) if m else "../../附-03-03二十四山速查.html"
        # 中心度数：区间起点 + 7.5（子山 352.5–7.5 起点跨 0，中心即 0）
        dm = re.match(r"([\d.]+)°", rng)
        deg = round((float(dm.group(1)) + 7.5) % 360, 1) if dm else 0
        shan.append({
            "n": name, "g": gua, "deg": deg, "range": rng,
            "wx": wuxing, "brief": brief,
            "ok": ("已成篇" in status), "href": href,
        })

    # 卦级：总纲 + 见水 + 见砂，取自 GUA_DIM；中心度数＝卦内中间山（天元龙）
    middle = {"坎": "子", "坤": "坤", "震": "卯", "巽": "巽",
              "乾": "乾", "兑": "酉", "艮": "艮", "离": "午"}
    deg_of = {s["n"]: s["deg"] for s in shan}
    gua_pages = {
        "坎": "Ⅱ-01-01坎卦壬子癸.html", "坤": "Ⅱ-02-02坤卦未坤申.html",
        "震": "Ⅱ-03-03震卦甲卯乙.html", "巽": "Ⅱ-04-04巽卦辰巽巳.html",
        "乾": "Ⅱ-05-05乾卦戌乾亥.html", "兑": "Ⅱ-06-06兑卦庚酉辛.html",
    }
    gua = {}
    for g in ["坎", "坤", "震", "巽", "乾", "兑", "艮", "离"]:
        d = GUA_DIM.get(g)
        gua[g] = {
            "lead": d["lead"] if d else "这一轮课尚未讲到，暂未开讲。",
            "w": d["w"] if d else "",
            "s": d["s"] if d else "",
            "dim": d["d"] if d else [],
            "deg": deg_of.get(middle[g], 0),
            "ok": bool(d),
            "href": "../../" + gua_pages[g] if g in gua_pages else "../../附-03-03二十四山速查.html",
        }
    return {"shan": shan, "gua": gua}


def _desk_dims(name):
    rows = DESK_DIM.get(name) or []
    return [{"k": k, "b": r[0], "s": r[1], "w": r[2], "q": r[3]}
            for k, r in zip(DESK_DIM_KEYS, rows)]


def _desk_item(name, gua, color, jq, sy, img, er, liu, links):
    """一山一台：把 Ⅱ 的七段与 Ⅵ 的五节抽成一屏所需的全套材料。

    只归拢、不改写。见水见砂取经文三（信息最全）与节末总纲，
    其余整节照收；自查表整表收下，就是问诊清单的骨架。
    """
    lx = _md_blocks(er.get("山性类象", []))
    # 人体、性格、房份已提到六维，这里不再重复；剩下的字义、物性、类象、口诀才是取象。
    SKIP = {"人体", "身体", "疾病", "性格", "性情", "房份"}
    facts, cue, seen_tbl = [], "", False
    for b in lx:
        if b["k"] == "t" and not seen_tbl:
            seen_tbl = True
            facts = [[r[0], r[1]] for r in b["r"]
                     if len(r) >= 2 and r[0] and r[0].strip() not in SKIP]
            continue
        if seen_tbl and b["k"] == "p":
            cue = b["h"]
            break
    if not cue:  # 有的山表格在前、没有收束句，退回本节第一段
        for b in lx:
            if b["k"] == "p":
                cue = b["h"]
                break

    def water_sand(key):
        bs = _md_blocks(er.get(key, []))
        quotes = [b["i"] for b in bs if b["k"] == "q"]
        tails = [b["h"] for b in bs if b["k"] == "p"]
        lead = [t for t in tails if "总纲" in t]          # 断事最看重这一段
        return {"v": max(quotes, key=len)[:5] if quotes else [],  # 经文三信息最全
                "t": (lead[:1] + tails[-1:]) if lead else tails[-2:]}

    def by_prefix(src, pref):
        for k, v in src.items():
            if k.startswith(pref):
                return {"head": k.split("：", 1)[-1].strip(), "b": _md_blocks(v)}
        return {"head": "", "b": []}

    ck = []
    for b in _md_blocks(er.get("自查与理解", [])):
        if b["k"] == "t":
            ck = [r for r in b["r"] if any(c.strip() for c in r)]
            break

    fa = _md_blocks(er.get("技法与布局", []))
    pz = by_prefix(liu, "飘转")
    # Ⅱ 的技法节与 Ⅵ 的飘转常是同一张三点定位表，同一屏里只留一份，
    # Ⅵ 独有的收尾说明（「布局用飘，论断用挖」）仍保留。
    if pz["b"] and _block_text(fa) and _block_text(pz["b"])[:40] in _block_text(fa):
        pz = {"head": pz["head"], "b": [b for b in pz["b"] if b["k"] != "t"]}

    return {
        "n": name, "g": gua, "c": color, "jq": jq, "sy": sy,
        "img": img[0], "imgD": img[1],
        "f": facts, "cue": cue,
        "w": water_sand("见水"), "s": water_sand("见砂"),
        "xs": _md_blocks(er.get("形煞与叠加", [])),
        "fa": fa,
        "jian": by_prefix(liu, "兼"),
        "dui": by_prefix(liu, "对宫"),
        "pz": pz,
        "sw": by_prefix(liu, "深挖"),
        "err": by_prefix(liu, "最容易用错"),
        "ck": ck, "lk": links,
        "dm": _desk_dims(name),
    }


def _step_card(title, meta, labels, values, links, color, note="", owner="", owners=None):
    return {
        "title": title, "meta": meta,
        "fields": [[labels[i], values[i] if i < len(values) else ""] for i in range(len(labels))],
        "links": links, "tone": color, "note": note,
        "owner": owner, "owners": owners or [],
    }


def build_vis_index(pages, mind_pages, jw_pages):
    """Ⅶ 可视化线落地页：一主三辅——断事台主视图／递进独立可打印／常驻罗盘／断事台内找山面板。

    外圈二十四山固定按后天分宫；内圈八卦随时切换先天/后天序位。
    数字、阴阳、方位、象意、节气、类象、性情、卦爻辞集中在这里查阅；
    站内跳转从各页 slug 现场派生，正文仍只在原来的线里。
    """
    by_gua = {g["g"]: g for g in ALL_GUA}
    er_slug = shan_slug_map(pages)
    liu_slug = {}
    for pg in pages:
        if pg["section"] == "Ⅵ-技法线":
            for ch in pg["title"]:
                if ch in "壬子癸未坤申甲卯乙辰巽巳戌乾亥庚酉辛":
                    liu_slug.setdefault(ch, pg["slug"])

    GUA_CHARS = "坎坤震巽乾艮离兑"
    def gua_of_title(title):
        for ch in title:
            if ch in GUA_CHARS:
                return ch
        return ""
    jw_by_gua = {}
    for j in jw_pages:
        g = gua_of_title(j["title"])
        if g:
            jw_by_gua[g] = j["slug"]

    m_ang = {m["name"]: m["deg"] + ROT for m in mountains()}
    shans = []
    for gi, g in enumerate(ALL_GUA):
        gname = g["g"]
        for si, shan in enumerate(g["sz"]):
            studied = bool(g["shan"]) and g["shan"][si][2] == "full"
            jw_slug = jw_by_gua.get(gname, "")
            jw_anchor = f"jw-{gname}-{si + 1}-{shan}山"
            shans.append({
                "name": shan, "gua": gname,
                "angle": round(m_ang[shan], 3),
                "jieqi": JIEQI_BY_SHAN[shan],
                "image": SHAN_IMAGE[shan][0],
                "studied": studied,
                "href": (er_slug[shan] + ".html") if (studied and er_slug.get(shan)) else "",
                "jwHref": (jw_slug + ".html#" + jw_anchor) if (studied and jw_slug) else "",
                "liuHref": (liu_slug[shan] + ".html") if (studied and liu_slug.get(shan)) else "",
            })

    guas = []
    for g in ALL_GUA:
        gname = g["g"]
        info = BAGUA_INFO[gname]
        guas.append({
            "g": gname, "studied": bool(g["studied"]),
            "xiang": info["xiang"], "de": info["de"],
            "xxCn": info["xxCn"], "hxLabel": g["no"],
            "xianFang": info["xianFang"], "houFang": g["fang"],
            "yinYang": info["yinYang"], "wuXing": info["wuXing"],
            "jieqi": info["jieqi"], "ci": info["ci"], "yaoCi": info["yaoCi"],
            "yaoPattern": "".join("阳" if x else "阴" for x in reversed(TRIGRAM_ROWS[gname])),
            "yaoRows": list(TRIGRAM_ROWS[gname]),
            "lei": info["lei"], "xing": info["xing"],
            "shanList": list(g["sz"]),
            "pos": {"xian": XIAN_ANGLE[gname], "hou": HOU_ANGLE[gname]},
            "color": g["color"], "tint": _tint(g["color"]),
        })

    cards = "".join(
        f'<button type="button" class="bagua-card" data-gua-card="{g["g"]}" style="--gc:{g["color"]}">'
        f'<span class="bp-cnum"><i>先天</i>{g["xxCn"]}<i>后天</i>{g["hxLabel"]}</span>'
        f'<h3>{g["g"]}卦 · {g["xiang"]}{g["de"]}</h3>'
        f'<p>{g["yinYang"]} · {g["wuXing"]} · {g["houFang"]} · {g["jieqi"]}</p>'
        f'<span class="bp-cshan">{"、".join(g["shanList"])}</span></button>'
        for g in guas
    )

    # ---- 九层递进视图：全部从上面的 shans/guas 与既有 md 现场抽取 ----
    er_path = {pg["slug"]: pg["path"] for pg in pages if pg["section"] == "Ⅱ-卦山线"}
    liu_path = {pg["slug"]: pg["path"] for pg in pages if pg["section"] == "Ⅵ-技法线"}
    shan_by_name = {s["name"]: s for s in shans}
    gua_color = {g["g"]: g["color"] for g in ALL_GUA}
    link_map = {}
    for s in shans:
        links = []
        if s["href"]:
            links.append(["正文", s["href"]])
        if s["jwHref"]:
            links.append(["经文", s["jwHref"]])
        if s["liuHref"]:
            links.append(["技法", s["liuHref"]])
        link_map[s["name"]] = links

    er_sec = {}
    for s in shans:
        if s["href"] and s["href"][:-5] in er_path:
            parsed = parse_er_sections(
                open(er_path[s["href"][:-5]], encoding="utf-8").read())
            er_sec[s["name"]] = parsed.get(s["name"], {})
    liu_sec = {}
    for name, slug in liu_slug.items():
        if slug in liu_path:
            liu_sec[name] = parse_liu_sections(open(liu_path[slug], encoding="utf-8").read())
    sanyuan_by_shan = {}
    for g in ALL_GUA:
        for i, sh in enumerate(g["sz"]):
            sanyuan_by_shan[sh] = ("地", "天", "人")[i]
    sy_name = {"地": "地元龙", "天": "天元龙", "人": "人元龙"}

    # 1 认盘定位：24 山，一山一卡
    l1 = [
        _step_card(s["name"] + "山", "24山 · 认盘",
                   ["方位角度", "后天卦", "节气", "三元龙"],
                   [f'{s["angle"]}°', s["gua"], s["jieqi"], sy_name[sanyuan_by_shan[s["name"]]]],
                   link_map[s["name"]], gua_color[s["gua"]],
                   owner=s["name"], owners=[s["name"]])
        for s in shans
    ]
    # 2 三元龙：24 山，同元龙是布局纪律
    l2 = [
        _step_card(s["name"] + "山", "24山 · 三元龙",
                   ["所属卦", "元龙", "问什么", "同元龙"],
                   [s["gua"], sy_name[sanyuan_by_shan[s["name"]]],
                    SANYUAN_Q[sanyuan_by_shan[s["name"]]], "三点定位同元龙，勿混"],
                   link_map[s["name"]], gua_color[s["gua"]],
                   owner=s["name"], owners=[s["name"]])
        for s in shans
    ]
    # 3 类象性情：15 山，只取已讲的山
    l3 = []
    for s in shans:
        if not s["href"]:
            continue
        n = s["name"]
        short, detail = SHAN_IMAGE[n]
        info = BAGUA_INFO[s["gua"]]
        l3.append(_step_card(
            n + "山", f"{len(l3)}山 · 类象",
            ["类象短签", "类象详解", "卦德", "性情"],
            [short, _clean_cell(detail), info["xiang"] + info["de"], _clean_cell(info["xing"])],
            link_map[n], gua_color[s["gua"]], owner=n, owners=[n]))
    # 4 砂水断法：15 山，四格从 Ⅱ 线原节抽取
    l4 = []
    for s in shans:
        if not s["href"]:
            continue
        n = s["name"]
        sec = er_sec.get(n, {})
        l4.append(_step_card(
            n + "山", f"{len(l4)}山 · 砂水",
            ["见水", "见砂", "形煞叠加", "技法布局"],
            [_field_from(sec.get("见水", [])), _field_from(sec.get("见砂", [])),
             _field_from(sec.get("形煞与叠加", [])), _field_from(sec.get("技法与布局", []))],
            link_map[n], gua_color[s["gua"]], owner=n, owners=[n]))
    # 5 先后天贯通：8 卦一卡
    l5 = [
        _step_card(g["g"] + "卦", "8卦 · 先后天",
                   ["先天位", "后天位", "洛书／先天数", "所统三山"],
                   [g["xianFang"], g["houFang"], g["hxLabel"] + "／" + g["xxCn"],
                    "、".join(g["shanList"])],
                   [["罗盘", "section-Ⅶ.html"]], g["color"], owner=g["g"], owners=list(g["shanList"]))
        for g in guas
    ]
    # 6 兼山边界：只收标题含「兼山」的 7 组；未丁按原文标为临卦对照
    l6 = []
    for name, slug in liu_slug.items():
        secs = liu_sec.get(name, {})
        for head, lines in secs.items():
            if not head.startswith("兼山"):
                continue
            pair = head.split("：", 1)[-1].strip()
            prose = _prose_lines(lines, 1)
            rows = _first_rows(lines, 3, 3)
            vals = ([prose[0]] if prose else []) + rows
            if len(vals) < 3:
                vals += _prose_lines(lines, 6)[:3 - len(vals)]
            vals = (vals + [""] * 3)[:3]
            err = _field_from(secs.get("最容易用错", []))
            note = "临卦对照，非兼山" if "不属于兼山" in "\n".join(lines) else ""
            two = [ch for ch in pair if ch in shan_by_name]
            l6.append(_step_card(
                pair, f"兼山 · {len(l6)}组",
                ["成立条件", "砂水走向", "落在谁身上", "易错"],
                _pad(vals + [err], ["三点齐备才成立", "砂水归边看走向",
                                    "判矛盾转移给谁，不判消灾", "本卦坏了别去催对宫"]),
                [["技法", slug + ".html"]],
                gua_color[shan_by_name[name]["gua"]], note,
                owner=name, owners=two or [name]))
    # 7 对宫相催：15 山
    l7 = []
    for name, slug in liu_slug.items():
        secs = liu_sec.get(name, {})
        for head, lines in secs.items():
            if not head.startswith("对宫"):
                continue
            pair = head.split("：", 1)[-1].strip()
            l7.append(_step_card(
                pair, f"{len(l7)}山 · 对宫",
                ["对宫定位", "本宫判法", "组合推演", "易错"],
                _pad(_section_fields(lines, 3) + [_field_from(secs.get("最容易用错", []))],
                     ["以本宫为验，再看对宫推向哪边", "砂砂／水水／交叉同看",
                      "对宫只增强、不调整", "本宫坏了别催对宫"]),
                [["技法", slug + ".html"]], gua_color[shan_by_name[name]["gua"]],
                owner=name, owners=[name]))
    # 8 飘转布局：15 山
    l8 = []
    for name, slug in liu_slug.items():
        secs = liu_sec.get(name, {})
        for head, lines in secs.items():
            if not head.startswith("飘转"):
                continue
            l8.append(_step_card(
                name + "山 · " + head.split("：", 1)[-1].strip(), f"{len(l8)}山 · 飘转",
                ["用神与出处", "第二点", "第三点", "易错"],
                _pad(_section_fields(lines, 3) + [_field_from(secs.get("最容易用错", []))],
                     ["定用神卦为本山", "取先后天或对宫一位",
                      "第三点须有关联，无关联则散", "凑三点不看关联"]),
                [["技法", slug + ".html"]], gua_color[shan_by_name[name]["gua"]],
                owner=name, owners=[name]))
    # 9 深挖与易错：有深挖节的 13 山，壬癸不硬补
    l9 = []
    for name, slug in liu_slug.items():
        secs = liu_sec.get(name, {})
        for head, lines in secs.items():
            if not head.startswith("深挖"):
                continue
            l9.append(_step_card(
                name + "山 · " + head.split("：", 1)[-1].strip(), f"{len(l9)}山 · 深挖",
                ["深挖主题", "落点定义", "关键句", "易错"],
                _pad(_section_fields(lines, 3) + [_field_from(secs.get("最容易用错", []))],
                     ["深挖找该位置的先天卦", "先求干净，再看怎么体现",
                      "先天卦说的是形容，不是本宫", "只挖形容，不查本宫"]),
                [["技法", slug + ".html"]], gua_color[shan_by_name[name]["gua"]],
                owner=name, owners=[name]))

    layers = [
        {"id": "locate", "no": "01", "name": "认盘定位", "unit": "24山 · 一山一卡",
         "desc": "先认清每一山在哪里、属哪卦、交什么节。", "cards": l1},
        {"id": "sanyuan", "no": "02", "name": "三元龙", "unit": "24山 · 一山一卡",
         "desc": "地元问有没有，天元问跟谁，人元问怎么用。", "cards": l2},
        {"id": "image", "no": "03", "name": "类象性情", "unit": f"{len(l3)}山 · 一山一卡",
         "desc": "一山像什么、落在人身上是什么。", "cards": l3},
        {"id": "shanshui", "no": "04", "name": "砂水断法", "unit": f"{len(l4)}山 · 一山一卡",
         "desc": "见水、见砂、形煞、布局，四格同看。", "cards": l4},
        {"id": "xiantian", "no": "05", "name": "先后天贯通", "unit": "8卦 · 一卦一卡",
         "desc": "先天为体、后天为用，一卦看清两套位。", "cards": l5},
        {"id": "jianshan", "no": "06", "name": "兼山边界", "unit": f"{len(l6)}组 · 一组一卡",
         "desc": "跨卦、一喜一恶、相邻，三条齐了才判兼山。", "cards": l6},
        {"id": "duigong", "no": "07", "name": "对宫相催", "unit": f"{len(l7)}山 · 一山一卡",
         "desc": "对宫只增强、不调整；先本宫验准，再看对宫推到哪边。", "cards": l7},
        {"id": "piaozhuan", "no": "08", "name": "飘转布局", "unit": f"{len(l8)}山 · 一山一卡",
         "desc": "用神卦、第二点、第三点，三点必须有关联。", "cards": l8},
        {"id": "shenwa", "no": "09", "name": "深挖与易错", "unit": f"{len(l9)}山 · 一山一卡",
         "desc": "挖到先天卦，再看最容易翻车的地方。", "cards": l9},
    ]

    # ---- 断事台：一座山一屏，把 Ⅱ 七段与 Ⅵ 五节归拢到一处 ----
    desk = []
    for s in shans:
        n = s["name"]
        if not s["href"] or not er_sec.get(n):
            continue
        desk.append(_desk_item(
            n, s["gua"], gua_color[s["gua"]], s["jieqi"], sy_name[sanyuan_by_shan[n]],
            SHAN_IMAGE[n], er_sec[n], liu_sec.get(n, {}),
            {"er": s["href"], "jw": s["jwHref"], "liu": s["liuHref"]}))

    data = json.dumps({"guas": guas, "shans": shans, "layers": layers,
                       "desk": desk, "guadim": GUA_DIM},
                      ensure_ascii=False).replace("</", "<\\/")
    return (
        '<div class="vis-sec">'
        # ---- 任务入口条：四个入口指向同一份材料，只是看法不同 ----
        '<div class="task-bar" role="group" aria-label="按事找入口">'
        '<span class="task-bar-t">我要</span>'
        '<button type="button" class="task-btn" data-task="compass">认盘<em>看十圈全图</em></button>'
        '<button type="button" class="task-btn" data-task="steps">通读<em>九层剥到底 · 可打印</em></button>'
        '<button type="button" class="task-btn on" data-task="desk">断事<em>按山一屏 · 默认</em></button>'
        '<button type="button" class="task-btn" data-task="find">找山<em>按症状反查</em></button>'
        '<span class="task-bar-note">四个入口指向同一份材料，只是看法不同。</span>'
        '</div>'
        # ---- 唯一常驻罗盘：默认只露一条状态条，展开才是十圈全盘 ----
        '<section class="nav-compass" id="navCompass" aria-label="全盘导航">'
        '<div class="nc-bar">'
        '<span class="nc-kicker">全 盘</span>'
        '<span class="nc-now" id="ncNow">坎卦 · 壬子癸　点开全盘认方位</span>'
        '<button type="button" class="nc-toggle" id="ncToggle" aria-expanded="false" aria-controls="ncBody">展开十圈罗盘 ▾</button>'
        '</div>'
        '<div class="nc-body" id="ncBody" hidden>'
        '<p class="vis-lead">先天八卦与后天八卦同盘两层并置。'
        '由外到内每层只放一类内容：二十四山、节气、后天八卦、洛书数、先天八卦、先天数、后天位、先天位、类象、爻象。'
        '一圈一行、居中排布；点卦或点山，各圈同步高亮，下面随出详解。'
        '在断事台里点山，会把那一山直接送到下面一屏；在通读里点卦或点山，会切到对应的剥茧路线。</p>'
        '<div class="bp-legend" role="note">'
        '<span class="bp-legend-t">由外到内</span>'
        '<span><i>1</i>二十四山</span><span><i>2</i>节气</span>'
        '<span><i>3</i>后天八卦</span><span><i>4</i>洛书数</span>'
        '<span><i>5</i>先天八卦</span><span><i>6</i>先天数</span>'
        '<span><i>7</i>后天位</span><span><i>8</i>先天位</span>'
        '<span><i>9</i>类象</span><span><i>10</i>爻象</span>'
        '</div>'
        '<div class="vis-stage bagua-stage" id="baguaStage">'
        '<svg id="baguaCompass" viewBox="0 0 1080 1080" role="img" '
        'aria-label="先天后天八卦同盘与二十四山十圈罗盘"></svg>'
        '</div>'
        '<div class="vis-panel bagua-panel" id="baguaPanel"></div>'
        '<div class="bagua-list">'
        '<span class="eyebrow">八 宫 速 查</span>'
        '<h2>一卦一卡，随手比对</h2>'
        f'<div class="bagua-cards">{cards}</div>'
        '</div>'
        '<div class="vis-how">'
        '<span class="eyebrow">怎 么 用</span>'
        '<h2>十圈同看，一卦穿透</h2>'
        '<ul class="mh-list">'
        '<li><span class="mh-k">层</span><div><h3>先后天并置</h3>'
        '<p>先天一层、后天一层，同盘对照。先天看对待之体，后天看流行之用，不必再来回切换。</p>'
        '</div></li>'
        '<li><span class="mh-k">圈</span><div><h3>一圈一义</h3>'
        '<p>方位、数字、类象、爻象各占一圈，一圈一行不压线；点卦时各圈同步高亮。</p>'
        '</div></li>'
        '<li><span class="mh-k">山</span><div><h3>山卦互查</h3>'
        '<p>最外圈二十四山按后天分宫。点山看节气与象意，已讲的山再直达正文、经文与技法。</p>'
        '</div></li>'
        '</ul></div>'
        '<button type="button" class="nc-close" id="ncClose">收起十圈罗盘 ↑</button>'
        '</div>'
        '</section>'
        # ---- 两个主 tab：断事台为默认主视图，递进独立且可打印 ----
        '<div class="vis-toolbar" role="tablist" aria-label="可视化视图切换">'
        '<button type="button" class="view-btn on" data-view-btn="desk" role="tab" aria-selected="true">断事台 · 按山一屏</button>'
        '<button type="button" class="view-btn" data-view-btn="steps" role="tab" aria-selected="false">递进视图 · 九层通读（可打印）</button>'
        '</div>'
        # ---- 主视图：断事台 ----
        '<div class="vis-view is-on" data-view="desk" id="deskView">'
        '<div class="desk-intro">'
        '<span class="eyebrow">断 事 台</span>'
        '<h2>选一座山，一次看全它的好与坏</h2>'
        '<p>先看六维——客户说的那句话落到身体、性格、六亲、事业财运、婚姻、形煞哪一维；'
        '再往下核见水与见砂的原文、兼山与对宫的叠加、怎么调、最容易用错在哪、要拿哪些话去问客户。'
        '不知道该看哪座山，就展开下面的「找山」：按卦或按六维横比，点山名直接送进这一屏。'
        '材料全部取自 Ⅱ 卦山线与 Ⅵ 技法线正文，这里只归拢，不另写一份。</p>'
        '</div>'
        '<section class="find-panel" id="findPanel" aria-label="按症状找山">'
        '<div class="fp-bar">'
        '<span class="fp-kicker">找 山</span>'
        '<p class="fp-lead">客户先给的是一句话，不是一个范围：先定看多大（全盘八卦 / 一卦三山），'
        '再定看哪一面（六维）。点山名直接送进下面这一屏。</p>'
        '<button type="button" class="fp-toggle" id="fpToggle" aria-expanded="false" aria-controls="fpBody">展开八卦六维图 ▾</button>'
        '</div>'
        '<div class="fp-body" id="fpBody" hidden>'
        '<div class="scope-bar">'
        '<nav class="scope-crumb" id="dimCrumb" aria-label="查事范围"></nav>'
        '<div class="scope-quick" id="dimQuick" aria-label="直接选卦或选山"></div>'
        '</div>'
        '<div class="dim-tabs" id="dimTabs" role="tablist" aria-label="按维度切换"></div>'
        '<div class="dim-body" id="dimMatrix" aria-live="polite"></div>'
        '</div>'
        '</section>'
        '<div class="desk-wrap">'
        '<aside class="desk-pick" id="deskPick" aria-label="按卦选山"></aside>'
        '<div class="desk-main" id="deskMain" aria-live="polite"></div>'
        '</div>'
        '</div>'
        # ---- 辅视图：九层递进，独立可打印 ----
        '<div class="vis-view" data-view="steps" id="stepsView">'
        '<div class="step-intro">'
        '<span class="eyebrow">整 体 与 剥 茧</span>'
        '<h2>按学习顺序，把同一份材料讲一遍</h2>'
        '<p>九层与断事台同源，只是换一种讲法：断事台按一座山一次看全，这里按层逐层剥开，可打印成册。'
        '挑一条路——九层通览、按卦抽丝、按山抽丝；剥开一层，上层就留在上方作茧壳，点壳回看。'
        '想回到盘上认方位，点下面的「在十圈全盘上定位」。</p>'
        '<div class="step-tools">'
        '<button type="button" id="prevLayer" class="turn-btn" aria-label="合上一层">← 合上这层</button>'
        '<button type="button" id="nextLayer" class="turn-btn" aria-label="剥开下一层">剥开下一层 →</button>'
        '<button type="button" id="printLayer" class="print-btn">打印本层</button>'
        '<button type="button" id="printAll" class="print-btn">打印当前路线</button>'
        '</div></div>'
        '<div class="peel-routes" id="peelRoutes" role="tablist" aria-label="剥茧路线">'
        '<button type="button" class="route-btn on" data-route="all" aria-selected="true">九层通览</button>'
        '<button type="button" class="route-btn" data-route="gua" aria-selected="false">按卦抽丝</button>'
        '<button type="button" class="route-btn" data-route="shan" aria-selected="false">按山抽丝</button>'
        '</div>'
        '<div class="peel-overview" id="peelOverview">'
        '<div class="peel-ov-brief">'
        '<span class="eyebrow">当 前 路 线</span>'
        '<h3 id="ovTitle">八卦与二十四山，同盘并见</h3>'
        '<p id="ovDesc">九层通览按学习顺序走一遍；也可按卦、按山收窄。想回盘上认方位，用「在十圈全盘上定位」。</p>'
        '<button type="button" class="ov-compass" id="ovCompassBtn">在十圈全盘上定位 ↗</button>'
        '</div>'
        '<div class="peel-ov-side"><div class="ov-picker" id="ovPicker"></div></div>'
        '</div>'
        '<div class="step-rail" id="stepRail" role="tablist" aria-label="九层递进"></div>'
        '<div class="peel-meter" id="peelMeter" role="note">'
        '<span class="peel-meter-lab">已剥 <b id="peelDone">0</b> 层 · 当前第 <b id="peelNow">1</b> 层 · 余 <b id="peelLeft">8</b> 层</span>'
        '<div class="peel-meter-track" id="peelTrack"></div>'
        '</div>'
        '<div class="step-board" id="stepBoard"></div>'
        '</div>'
        '<div class="print-head" id="printHead" aria-hidden="true">金锁玉关 · 递进卡片</div>'
        f'<script>window.__VIS_DATA__={data};</script>'
        '<script src="vis.js"></script>'
        '</div>'
    )


def tool_shell(slug):
    """两个工具共用金锁全站顶栏、抽屉、题头与页脚。

    工具产物在 站点/工具/<工具名>/，站内链接统一加 ../../；工具内部资源仍用
    相对路径，不影响独立打开。脚本只复用全站抽屉交互，不加载全站 style.css
    （避免与工具自身的 .btn/.card/.side 规则互相顶掉）。
    """
    meta = {
        "风水论断推演": ("上传户型图，校正正四方，划分九宫，手绘拱合，查看磁场与地支关系结构。", "五步工作台 · 画布可导出"),
        "三元命": ("按出生年份与性别推命卦，查看单人命卦、两人合参与前后十年流年。", "单人命卦 · 两人磁场 · 流年推演"),
    }
    subtitle, badge = meta.get(slug, ("站内本地运行工具。", "Ⅷ 工具线"))
    logo_svg = (
        '<svg viewBox="0 0 16 16" fill="none" aria-hidden="true">'
        '<circle cx="8" cy="8" r="6.1" stroke="currentColor" stroke-width="1.2"/>'
        '<path d="M8 2.1 L9.3 8 L8 13.9 L6.7 8 Z" fill="currentColor"/>'
        '<path d="M2.1 8 L8 6.7 L13.9 8 L8 9.3 Z" fill="currentColor" opacity=".38"/>'
        '<circle cx="8" cy="8" r="1.2" fill="#c9a86a"/>'
        '</svg>'
    )
    nav_links = build_nav(TOOL_SECTION).replace('href="section-', 'href="../../section-')
    tool_links = "".join(
        f'<li><a href="../{html.escape(s, quote=True)}/index.html"><span>{html.escape(s)}</span><em>进入</em></a></li>'
        for _, s in TOOL_PAGES
    )
    drawer_sub = f'<p class="side-title">本 线 工 具</p><ul class="d-sub">{tool_links}</ul>'
    drawer = build_drawer(TOOL_SECTION, drawer_sub)
    drawer = drawer.replace('href="section-', 'href="../../section-')
    drawer = drawer.replace('href="index.html"', 'href="../../index.html"')
    foot_links = foot_sections().replace('href="section-', 'href="../../section-')
    head = (
        '<header class="nav" id="nav">'
        '<div class="nav-in">'
        f'<a class="logo" href="../../index.html"><span class="mark">{logo_svg}</span>'
        '金锁玉关<span class="brand-text">　<em>二十四山</em></span></a>'
        f'<nav class="nav-links">{nav_links}</nav>'
        '<div class="nav-right">'
        '<a class="btn-line" href="../../section-Ⅷ.html">Ⅷ 工具线</a>'
        '<button class="nav-toggle" id="navToggle" type="button" aria-label="打开导航" aria-expanded="false" aria-controls="drawer">'
        '<span class="nt-bars" aria-hidden="true"><i></i><i></i><i></i></span>'
        '<span class="nt-menu">菜单</span><span class="nt-close">关闭</span></button>'
        '</div></div></header>'
        '<div class="tool-head"><div class="tool-head-in">'
        '<div class="crumb"><a href="../../index.html">总览</a><span class="sep">/</span>'
        '<a href="../../section-Ⅷ.html">Ⅷ 工具线</a><span class="sep">/</span>'
        f'<span>{html.escape(slug)}</span></div>'
        '<div class="tool-title-row"><div>'
        f'<h1>{html.escape(slug)}</h1><p class="subtitle">{html.escape(subtitle)}</p></div>'
        f'<span class="tool-badge">{html.escape(badge)} · 本地运行</span>'
        '</div></div></div>'
    )
    foot = (
        '<footer class="foot"><div class="foot-in">'
        '<div class="foot-brand"><div class="brandline">'
        f'<span class="mark">{logo_svg}</span>金锁玉关 · 二十四山</div>'
        '<p class="foot-tag">二十四山为全图，当前精讲六卦十八山。<br>Ⅰ–Ⅵ 逐线成篇，Ⅶ 是视图，Ⅷ 是站内工具。</p></div>'
        f'<div class="foot-col"><h6>导航</h6><div class="foot-links">{foot_links}</div></div>'
        f'<div class="foot-col"><h6>本页</h6><p>所属　Ⅷ 工具线</p><p>位置　{html.escape(slug)}</p></div>'
        '</div><div class="foot-bar"><span>金锁玉关 · 二十四山</span>'
        '<a class="foot-top" href="#top">回到顶部 ↑</a></div></footer>'
    )
    return head, foot, drawer + '<div class="scrim" id="scrim"></div>'


def copy_tool_pages():
    """复制工具线三件套，并统一注入金锁顶栏、页脚、抽屉与视觉外壳。"""
    shell_css = tpl("tool-nav.css")
    copied = 0
    for src_name, slug in TOOL_PAGES:
        src_dir = os.path.join(ROOT, TOOL_SECTION, src_name)
        if not os.path.isdir(src_dir):
            print(f"  ⚠ 缺少工具目录：{src_dir}")
            continue
        dst_dir = os.path.join(OUT_DIR, "工具", slug)
        os.makedirs(dst_dir, exist_ok=True)
        for f in ("index.html", "styles.css", "app.js"):
            src = os.path.join(src_dir, f)
            if not os.path.exists(src):
                print(f"  ⚠ 缺少工具文件：{src}")
                continue
            shutil.copy2(src, os.path.join(dst_dir, f))

        css_path = os.path.join(dst_dir, "styles.css")
        ver = hashlib.md5(open(css_path, "rb").read()).hexdigest()[:8]
        html_path = os.path.join(dst_dir, "index.html")
        page = open(html_path, encoding="utf-8").read()
        page = page.replace('href="styles.css"', f'href="styles.css?v={ver}"')
        page = page.replace("</head>", f"<style>{shell_css}</style></head>")
        body_class = "tool-fengshui" if slug == "风水论断推演" else "tool-sanyuan"
        # 廿四山尺：单一源数据注入（附录03 + GUA_DIM），只有风水工具需要
        if slug == "风水论断推演":
            ruler = json.dumps(shan_ruler_data(), ensure_ascii=False,
                               separators=(",", ":")).replace("</", "<\\/")
            page = page.replace("</head>",
                                f"<script>window.__SHAN_DATA__={ruler};</script></head>", 1)
        head, foot, overlay = tool_shell(slug)
        page = page.replace(
            "<body>",
            f'<body id="top" class="tool-page {body_class}">\n{head}',
            1,
        )
        page = page.replace(
            "</body>",
            f'{foot}\n{overlay}\n<script src="../../script.js"></script>\n</body>',
            1,
        )
        open(html_path, "w", encoding="utf-8").write(page)
        copied += 1
    return copied


def build_tool_index():
    """Ⅷ 工具线落地页：两个站内工具，不做外链。"""
    cards = []
    for i, (src_name, slug) in enumerate(TOOL_PAGES, 1):
        if slug == "风水论断推演":
            lead = "上传户型图，校正正四方，划分九宫，叠加廿四山尺读金锁论断，手绘拱合，查看八卦磁场与地支关系结构。"
            bullets = ["上传 · 校正 · 划格 · 拱合，五步走完", "廿四山尺：可拖可转对齐方向，点扇区读见水／见砂论断", "八宅七星与金锁廿四山双维度对照，结果可导出 PNG", "应期模块只展示关系结构，不输出应期结论"]
        else:
            lead = "按出生年份与性别推命卦，查看单人命卦、两人合参与前后十年流年。"
            bullets = ["单人命卦 · 两人磁场 · 流年推演", "八宅大游年歌与玄空飞星参照", "纯本地计算，不上传出生信息"]
        lis = "".join(f"<li>{html.escape(b)}</li>" for b in bullets)
        cards.append(
            f'<a class="card" href="工具/{slug}/index.html">'
            f'<div class="k">Ⅷ · {i:02d}</div>'
            f'<h3>{html.escape(slug)}</h3>'
            f'<p>{html.escape(lead)}</p>'
            f'<ul>{lis}</ul>'
            f'<span class="go">进入工具　→</span></a>'
        )
    body = f'<div class="cards tool-cards">{"".join(cards)}</div>'
    body += (
        '<div class="mind-how">'
        '<span class="eyebrow">使 用 边 界</span>'
        '<h2>工具在本站运行，不把数据交给服务器</h2>'
        '<p>两个工具都已经完整放进本站：图片、样式、脚本和计算逻辑都在站内，'
        '不是跳到别的网站。户型图与出生信息只在当前浏览器里处理。</p>'
        '<ul class="mh-list">'
        '<li><span class="mh-k">看</span><div><h3>先认工具，再下论断</h3>'
        '<p>风水论断推演负责把户型图转成可读的九宫与磁场图；三元命负责命卦与流年推演。'
        '它们是查盘工具，不替代现实判断。</p></div></li>'
        '<li><span class="mh-k">维</span><div><h3>两套维度，分层对照</h3>'
        '<p>八宅七星看宫级磁场，金锁廿四山尺看山级砂水，两者层级不同、可同屏对照，'
        '不互相覆盖。廿四山尺的论断取自本站《二十四山速查》与卦山线，未讲到的山卦标「暂未开讲」。</p></div></li>'
        '<li><span class="mh-k">界</span><div><h3>应期只展示关系结构</h3>'
        '<p>风水论断推演的「应期推导」当前呈现对冲、三合、六合的关系分类，'
        '不生成具体年、月、日结论。</p></div></li>'
        '<li><span class="mh-k">参</span><div><h3>三元命作文化参考</h3>'
        '<p>三元命输出属于传统文化推演，不构成医疗、法律、投资、婚恋、置业等决策依据。</p></div></li>'
        '</ul></div>'
    )
    return body


def build_nav(current=""):
    """顶栏导航：各线 + 附录 + 工具线。"""
    parts = []
    for d, num, short, desc, color in SECTIONS:
        on = " on" if d == current else ""
        parts.append(f'<a class="{on.strip()}" href="section-{num}.html">{num} {short}</a>')
    return "".join(parts)


def mind_files():
    """参与构建的脑图文件：只按卦梳理，编号 00 的总览图隐藏（文件保留不删）。"""
    if not os.path.isdir(MIND_DIR):
        return []
    return sorted(f for f in os.listdir(MIND_DIR)
                  if f.endswith(".md") and not f.startswith(MIND_HIDE_PREFIX))


def build_drawer(current="", sub=""):
    """移动端抽屉导航。桌面隐藏，≤900px 由汉堡键拉出。

    侧栏在窄屏被隐藏，若不另给入口，手机上除了当前页哪都去不了——这是
    2026-11-03 用户反馈「作业线、卦山线都看不到」的直接原因。
    """
    items, extra = [], []
    for d, num, short, desc, color in SECTIONS:
        on = " on" if d == current else ""
        li = (f'<li><a class="d-line{on}" href="section-{num}.html" style="--c:{color}">'
              f'<b>{num}</b><span class="d-t">{short}<em>{desc}</em></span></a></li>')
        # 附录不是「线」，单列一组，免得「五 条 线」下面挂六条
        (extra if num == "附" else items).append(li)
    on_home = " on" if current == "__home__" else ""
    return (
        '<div class="drawer" id="drawer" aria-hidden="true" aria-label="站点导航">'
        '<div class="drawer-head">'
        '<a class="logo" href="index.html"><span class="mark">'
        '<svg viewBox="0 0 16 16" fill="none" aria-hidden="true">'
        '<circle cx="8" cy="8" r="6.1" stroke="currentColor" stroke-width="1.2"/>'
        '<path d="M8 2.1 L9.3 8 L8 13.9 L6.7 8 Z" fill="currentColor"/>'
        '<path d="M2.1 8 L8 6.7 L13.9 8 L8 9.3 Z" fill="currentColor" opacity=".38"/>'
        '<circle cx="8" cy="8" r="1.2" fill="var(--gold-2)"/>'
        '</svg></span>金锁玉关</a>'
        '<button class="drawer-close" id="drawerClose" type="button" aria-label="关闭导航">'
        '&times;</button>'
        '</div>'
        '<div class="drawer-body">'
        f'<a class="d-home{on_home}" href="index.html"><span>总览 · 二十四山全图</span>'
        '<em>首页</em></a>'
        '<p class="side-title">各 线</p>'
        '<ul class="d-lines">' + "".join(items) + '</ul>'
        '<p class="side-title">附 录</p>'
        '<ul class="d-lines">' + "".join(extra) + '</ul>'
        + sub +
        '</div></div>'
    )


def drawer_sub(items, active_file=""):
    """抽屉里的「本节」页面列表。"""
    if not items:
        return ""
    lis = "".join(
        f'<li><a class="{"on" if it["file"] == active_file else ""}" '
        f'href="{it["slug"]}.html"><span class="n">{it["order"]:02d}</span>'
        f'<span>{html.escape(it["title"])}</span></a></li>'
        for it in items
    )
    return f'<p class="side-title">本 节</p><ul class="d-sub">{lis}</ul>'


def foot_sections():
    """页脚导航：各线 + 附录 + 工具线，与顶栏完全一致。"""
    return "".join(
        f'<a href="section-{num}.html">{num} {short}</a>' for d, num, short, desc, color in SECTIONS
    )


# ---------- 经文（唯一源：Ⅴ-经文线/*.md，一山一篇 + 卦体） ----------

def jingwen_files():
    """参与构建的经文文件。"""
    if not os.path.isdir(JINGWEN_DIR):
        return []
    return sorted(f for f in os.listdir(JINGWEN_DIR) if f.endswith(".md"))


def jingwen_gua(key):
    """条目名取所属卦：'壬山' -> 坎；'卦体坤' -> 坤。"""
    if key.startswith("卦体"):
        return key[2:]
    for g in ALL_GUA:
        if key[0] in g["sz"]:
            return g["g"]
    return ""


def jingwen_gua_of_file(fname):
    """从页面文件名取卦字：'01 坎卦 壬子癸.md' -> 坎。"""
    stem = os.path.splitext(fname)[0]
    for g in ALL_GUA:
        if g["g"] in stem:
            return g["g"]
    return stem


def load_jingwen():
    """读全部经文，返回 [(条目名, 卦字, md)]，按文件名排序。"""
    out = []
    for f in jingwen_files():
        key = os.path.splitext(f)[0]
        md = open(os.path.join(JINGWEN_DIR, f), encoding="utf-8").read()
        out.append((key, jingwen_gua(key), md))
    return out


_JW_CACHE = None


def jingwen_by_key():
    """经文按条目名索引：'壬山' -> (卦字, md)。"""
    global _JW_CACHE
    if _JW_CACHE is None:
        _JW_CACHE = {key: (g, md) for key, g, md in load_jingwen()}
    return _JW_CACHE


def jingwen_seq(key):
    """条目在卦内的序号：卦体 0，三山按先后天次序 1/2/3。"""
    gua = jingwen_gua(key)
    if key.startswith("卦体"):
        return 0
    for g in ALL_GUA:
        if g["g"] == gua and g.get("shan"):
            for i, (s, _, _) in enumerate(g["shan"]):
                if s == key[0]:
                    return i + 1
    return 9


def jingwen_gua_keys(gua):
    """一卦的条目清单：卦体 + 三山，次序固定。"""
    keys = [f"卦体{gua}"]
    for g in ALL_GUA:
        if g["g"] == gua and g.get("shan"):
            keys += [f"{s}山" for s, _, _ in g["shan"]]
    return keys


def jw_slug(text):
    """标题转锚点用的短名，规则与 render_md 里的 make_anchor 一致（这里不做去重，
    因为每篇经文各自渲染、各自有 jw-卦-序号- 前缀，不会撞）。"""
    return re.sub(r"[^\w一-龥]+", "-", text).strip("-") or "sec"


def jw_parse(md):
    """把一篇经文 md 拆开：(标题, 副标题, [(栏名, 栏内容行)])。

    md 的体例固定：h1 是条目名，h1 后面一段是「卦 · 山 · 定位」的副标题，
    再往后每个 h2 是一栏（我的经文 / 老师经文）。
    """
    title = ""
    sub = ""
    secs = []
    name = None
    body = []
    started = False
    for l in md.split("\n"):
        if l.startswith("# "):
            title = l[2:].strip()
            started = True
            continue
        if l.startswith("## "):
            if name is not None:
                secs.append((name, body))
            name = l[3:].strip()
            body = []
            continue
        if not started:
            continue
        if name is None:
            if l.strip() and not sub:
                sub = l.strip()
            continue
        body.append(l)
    if name is not None:
        secs.append((name, body))
    return title, sub, secs


def jw_is_empty(body):
    """一栏里除了〔待补〕这类占位标记以外没有实质内容，就算空栏。"""
    txt = "\n".join(body).strip()
    if not txt:
        return True
    return not re.sub(r"〔[^〕]*〕", "", txt).strip()


def jw_render(key, md, shift=1, with_title=False):
    """一条经文（一个山或一个卦体）渲染成 HTML 片段。

    两栏口径：我的经文收个人自编，老师经文没给的留 〔待补〕。
    空栏不撑标题——只留一行浅灰占位；有内容的栏照常出标题与正文，
    这样一页上不会因为空栏而留下十几个空标题。
    """
    gua = jingwen_gua(key)
    prefix = f"jw-{gua}-{jingwen_seq(key)}-"
    title, sub, secs = jw_parse(md)
    out = []
    if with_title and title:
        out.append(f'<h{1 + shift} id="{prefix}{jw_slug(title)}">{inline(title)}</h{1 + shift}>')
    if sub and with_title:
        # 副标题只在带条目名的场合出现（Ⅲ 总表、Ⅳ 脑图页）。
        # Ⅱ 线那一页上文已经写着「壬山 · 财富能力」，不必再重复一遍。
        out.append(f'<p class="jw-sub">{inline(sub)}</p>')
    empty_all = bool(secs) and all(jw_is_empty(b) for _, b in secs)
    for name, body in secs:
        anchor = prefix + jw_slug(name)
        if empty_all:
            # 两栏都空：合成一行占位，锚点仍各自保留，链接不会断
            if name == secs[0][0]:
                ids = "".join(f'<span id="{prefix}{jw_slug(n)}"></span>' for n, _ in secs)
                out.append(f'<p class="jw-tbd">{ids}〔待补〕</p>')
            continue
        if jw_is_empty(body):
            out.append(f'<p class="jw-tbd" id="{anchor}">{inline(name)}〔待补〕</p>')
            continue
        out.append(f'<h{2 + shift} id="{anchor}">{inline(name)}</h{2 + shift}>')
        html, _ = render_md("\n".join(body))
        out.append(html)
    return "".join(out)


def jw_entry(key, md, shift=1, with_title=False):
    """一条经文（一个山或一个卦体）渲染成 HTML 片段。"""
    return jw_render(key, md, shift, with_title)


# 卦画：自上而下三爻，1 为阳（连），0 为阴（断）。纯 SVG，不依赖字体图标。
TRIGRAM_ROWS = {"坎": (0, 1, 0), "坤": (0, 0, 0),
                "震": (0, 0, 1), "巽": (1, 1, 0),
                "乾": (1, 1, 1), "兑": (0, 1, 1),
                "离": (1, 0, 1), "艮": (1, 0, 0)}

# Ⅶ 罗盘八卦：一卦一卡，先后天两套序位与全象速查。
# 三爻用 TRIGRAM_ROWS（自上而下），爻象展示时翻成自下而上，和画卦一致。
BAGUA_INFO = {
    "乾": dict(xx=1, xxCn="一", xianFang="南", xiang="天", de="健",
               yinYang="阳卦", wuXing="金", jieqi="立冬",
               ci="乾：元亨利贞。",
               yaoCi="初九潜龙勿用；九二见龙在田；九三终日乾乾；九四或跃在渊；九五飞龙在天；上九亢龙有悔。",
               lei="人物为父、君、领导；身体应头、脑、肺与大肠；事物为天、金玉、圆物、车马、文书；色白赤。",
               xing="刚健主动，果决自尊，重规则与担当；过则亢硬、独断、好胜。"),
    "兑": dict(xx=2, xxCn="二", xianFang="东南", xiang="泽", de="悦",
               yinYang="阴卦", wuXing="金", jieqi="秋分",
               ci="兑：亨，利贞。",
               yaoCi="初九和兑；九二孚兑；六三来兑；九四商兑未宁；九五孚于剥；上六引兑。",
               lei="人物为少女、口才者、悦者；身体应口、舌、咽喉、肺；事物为泽、水口、羊、刀、言语、宴乐；色白。",
               xing="喜悦善言，亲和会相处；过则多言、浮悦、取舍不定。"),
    "离": dict(xx=3, xxCn="三", xianFang="东", xiang="火", de="丽",
               yinYang="阴卦", wuXing="火", jieqi="夏至",
               ci="离：利贞，亨；畜牝牛，吉。",
               yaoCi="初九履错然；六二黄离元吉；九三日昃之离；九四突如其来如；六五出涕沱若；上九王用出征。",
               lei="人物为中女、文人、醒目者；身体应目、心、血；事物为火、日、电、灯、文书、龟雉；色赤紫。",
               xing="明丽外向，重礼与文明，看得清也照得远；过则躁急、虚浮、好表现。"),
    "震": dict(xx=4, xxCn="四", xianFang="东北", xiang="雷", de="动",
               yinYang="阳卦", wuXing="木", jieqi="春分",
               ci="震：亨；震来虩虩，笑言哑哑；震惊百里，不丧匕鬯。",
               yaoCi="初九震来虩虩；六二震来厉；六三震苏苏；九四震遂泥；六五震往来厉；上六震索索。",
               lei="人物为长男、青年、行动者；身体应足、肝胆、神经；事物为雷、龙、草木、声响、车船；色青碧。",
               xing="奋起敢为，反应快、行动先；过则急躁、冒进、遇惊易慌。"),
    "巽": dict(xx=5, xxCn="五", xianFang="西南", xiang="风", de="入",
               yinYang="阴卦", wuXing="木", jieqi="立夏",
               ci="巽：小亨，利有攸往，利见大人。",
               yaoCi="初六进退，利武人之贞；九二巽在床下；九三频巽；六四田获三品；九五贞吉悔亡；上九巽在床下，丧其资斧。",
               lei="人物为长女、女性、传播者；身体应股、神经、气管、头发；事物为风、木、花草、绳索、文书、进退；色绿。",
               xing="柔顺而入，善适应、会传播、懂进退；过则游移、依附、反复权衡。"),
    "坎": dict(xx=6, xxCn="六", xianFang="西", xiang="水", de="陷",
               yinYang="阳卦", wuXing="水", jieqi="冬至",
               ci="坎：习坎，有孚，维心亨，行有尚。",
               yaoCi="初六习坎，入于坎窞；九二坎有险，求小得；六三来之坎坎；六四樽酒簋贰；九五坎不盈；上六系用徽纆。",
               lei="人物为中男、劳作者、险中行；身体应耳、肾、血、泌尿与腰；事物为水、沟渠、车、险陷、酒食；色黑蓝。",
               xing="外柔内实，有智有险，能承压也会盘算；过则多疑、沉溺、奔波不定。"),
    "艮": dict(xx=7, xxCn="七", xianFang="西北", xiang="山", de="止",
               yinYang="阳卦", wuXing="土", jieqi="立春",
               ci="艮：艮其背，不获其身；行其庭，不见其人，无咎。",
               yaoCi="初六艮其趾；六二艮其腓；九三艮其限；六四艮其身；六五艮其辅；上九敦艮。",
               lei="人物为少男、童子、静止者；身体应手、鼻、关节、背；事物为山、土、石、门阙、阻拦；色黄褐。",
               xing="稳重能止，守成、有定力、知边界；过则固执、迟滞、不肯转弯。"),
    "坤": dict(xx=8, xxCn="八", xianFang="北", xiang="地", de="顺",
               yinYang="阴卦", wuXing="土", jieqi="立秋",
               ci="坤：元亨，利牝马之贞；君子有攸往，先迷后得主。",
               yaoCi="初六履霜坚冰至；六二直方大；六三含章可贞；六四括囊无咎；六五黄裳元吉；上六龙战于野。",
               lei="人物为母、众、妻、承载者；身体应腹、脾胃、肌肉；事物为地、田土、布帛、盆地、承载之物；色黄黑。",
               xing="柔顺承载，厚德包容，善守成与配合；过则被动、迟疑、缺少主张。"),
}

# 盘面角度：0° 在上（南），顺时针；外圈二十四山永远按后天分宫。
XIAN_ANGLE = {"乾":0, "兑":315, "离":270, "震":225, "巽":45, "坎":90, "艮":135, "坤":180}
HOU_ANGLE = {"坎":180, "艮":225, "震":270, "巽":315, "离":0, "坤":45, "兑":90, "乾":135}
JIEQI_BY_SHAN = {
    "壬":"大雪", "子":"冬至", "癸":"小寒", "丑":"大寒", "艮":"立春", "寅":"雨水",
    "甲":"惊蛰", "卯":"春分", "乙":"清明", "辰":"谷雨", "巽":"立夏", "巳":"小满",
    "丙":"芒种", "午":"夏至", "丁":"小暑", "未":"大暑", "坤":"立秋", "申":"处暑",
    "庚":"白露", "酉":"秋分", "辛":"寒露", "戌":"霜降", "乾":"立冬", "亥":"小雪",
}


def _trigram(gua, cls="jw-tri"):
    """一枚卦爻角标。用 rect 画，避免八卦符号在某些字体下变豆腐块。"""
    rows = TRIGRAM_ROWS.get(gua, (0, 1, 0))
    parts = []
    for i, yang in enumerate(rows):
        y = 4 + i * 10
        if yang:
            parts.append(f'<rect x="2" y="{y}" width="26" height="3.4" rx="1.4"/>')
        else:
            parts.append(f'<rect x="2" y="{y}" width="11" height="3.4" rx="1.4"/>')
            parts.append(f'<rect x="17" y="{y}" width="11" height="3.4" rx="1.4"/>')
    return (f'<span class="{cls}" aria-hidden="true">'
            f'<svg viewBox="0 0 30 36" fill="currentColor">{"".join(parts)}</svg></span>')


def _jw_front(gua):
    """Ⅴ 线卷首题识：卦牌、竖排卷题、界行、朱印。

    纯装饰，不复述卦名与经文正文。卷题别写「一」字——竖排时那一横
    会变成一枚悬空短划，看起来像掉了一个字（2026-11-11 用户反馈）。
    """
    return ('<div class="jw-front">'
            + _trigram(gua, "jw-front-tri")
            + '<span class="jw-front-word">經文卷</span>'
            + '<span class="jw-front-rule"></span>'
            + f'<span class="seal">{_seal()}</span>'
            + '</div>')


def _jw_compass(gua):
    """Ⅴ 线卷首下的后天八卦小罗盘：二十四山刻度 + 八卦爻画，本卦高亮。

    只作方位标识，不代替正文、不占两栏宽度、不加动画；用 SVG 爻画而不是
    Unicode 八卦符号，免得某些设备缺字成豆腐块。角度沿用首页罗盘
    （上南下北、左东右西），所以和 Ⅱ 线的方位口径一致。
    """
    info = next((g for g in ALL_GUA if g["g"] == gua), None)
    if not info:
        return ""
    cx = cy = 70.0
    o = ['<svg class="jw-compass" viewBox="0 0 140 140" role="img" '
         f'aria-label="后天八卦方位罗盘，高亮{html.escape(gua)}卦">'
         '<circle cx="70" cy="70" r="55" fill="#fdfaf2" stroke="#c9ae7a" stroke-width="1.1"/>'
         '<circle cx="70" cy="70" r="46" fill="none" stroke="#ddcda9" stroke-width=".9"/>'
         '<circle cx="70" cy="70" r="29" fill="none" stroke="#d8c6a1" stroke-width=".9"/>']
    # 四正：上南下北、左东右西，与首页罗盘同一口径
    for lab, deg in (("南", 0), ("西", 90), ("北", 180), ("东", 270)):
        lx, ly = _polar(cx, cy, 63, deg)
        o.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" '
                 f'dominant-baseline="central" font-family="Songti SC,serif" '
                 f'font-size="11" fill="#8a6a3a">{lab}</text>')
    # 二十四山刻度：本卦三山用金色加粗，其余淡墨
    for m in mountains():
        deg = m["deg"] + ROT
        on = m["gua"]["g"] == gua
        x1, y1 = _polar(cx, cy, 47.5 if on else 49, deg)
        x2, y2 = _polar(cx, cy, 54, deg)
        o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="{"#a67c3d" if on else "#b7a98d"}" '
                 f'stroke-width="{1.8 if on else .9}"/>')
    # 八卦爻画：字不跟着转，保持直立可读
    for gi, g in enumerate(ALL_GUA):
        deg = gi * 45 + ROT
        gx, gy = _polar(cx, cy, 38, deg)
        on = g["g"] == gua
        s = .46 if on else .38
        fill = "#6f5429" if on else "#8f836c"
        op = "1" if on else ".9"
        rects = []
        for i, yang in enumerate(TRIGRAM_ROWS[g["g"]]):
            y = 4 + i * 10
            if yang:
                rects.append(f'<rect x="2" y="{y}" width="26" height="3.4" rx="1.4"/>')
            else:
                rects.append(f'<rect x="2" y="{y}" width="11" height="3.4" rx="1.4"/>'
                             f'<rect x="17" y="{y}" width="11" height="3.4" rx="1.4"/>')
        o.append(f'<g transform="translate({gx - 15 * s:.1f} {gy - 18 * s:.1f}) scale({s})" '
                 f'fill="{fill}" opacity="{op}">{"".join(rects)}</g>')
    # 针：指向本卦方位
    nx, ny = _polar(cx, cy, 27, ALL_GUA.index(info) * 45 + ROT)
    o.append(f'<line x1="70" y1="70" x2="{nx:.1f}" y2="{ny:.1f}" '
             'stroke="#8a6a3a" stroke-width="1.5" opacity=".9"/>'
             '<circle cx="70" cy="70" r="3" fill="#6f5429"/>'
             '</svg>')
    # 罗盘与方位题注并排嵌在纸带说明行右端，不另起一条带，省掉一片空白
    return ('<span class="jw-note-compass">'
            + "".join(o)
            + '<span class="jw-compass-cap">'
            + f'<b>{html.escape(info["no"] + info["g"] + "卦")}</b>'
            + f'<small>{html.escape(info["fang"])} · {html.escape(info["el"])}</small>'
            + '</span></span>')


def jw_pair(key, md, shift=1):
    """一条经文渲染成一轴绢纸（Ⅴ 经文线用）。

    Ⅱ 卦山线、Ⅲ 作业线、Ⅳ 导图线三处是行文里的一段，栏是上下接着走的；
    Ⅴ 线要的是并排对读——同一篇，我的在左、老师的在右，一眼比出高下。
    所以这里两栏永远都在，空栏也留框。

    卷轴化只加结构骨架（.jw-entry / 卦爻 / 上下木轴），经文正文、
    栏名、锚点前缀 jw-卦-序号- 一个字不动，样式全交给 .jw-scroll 作用域。
    """
    gua = jingwen_gua(key)
    prefix = f"jw-{gua}-{jingwen_seq(key)}-"
    title, sub, secs = jw_parse(md)
    out = ['<div class="jw-entry">']
    if title:
        out.append(f'<h{1 + shift} class="jw-pair-h" id="{prefix}{jw_slug(title)}">'
                   + _trigram(gua)
                   + f'<span class="jw-slip-name">{inline(title)}</span>'
                   + f'</h{1 + shift}>')
    if sub:
        out.append(f'<p class="jw-sub">{inline(sub)}</p>')
    out.append('<div class="jw-pair">')
    # 上下木轴：绝对定位，不参与 grid 的两栏布局
    out.append('<span class="jw-rod top" aria-hidden="true"><i></i><i></i></span>'
               '<span class="jw-rod bot" aria-hidden="true"><i></i><i></i></span>')
    for name, body in secs:
        anchor = prefix + jw_slug(name)
        if jw_is_empty(body):
            inner = f'<p class="jw-tbd" id="{anchor}">〔待补〕</p>'
        else:
            html, _ = render_md("\n".join(body))
            inner = html
        cls = "mine" if name == JW_MINE else "teacher"
        out.append(f'<div class="jw-pair-col {cls}">'
                   f'<p class="jw-pair-label">{inline(name)}</p>'
                   f'<div class="jw-pair-body">{inner}</div>'
                   f'</div>')
    out.append('</div></div>')
    return "".join(out)


def jw_pair_gua(gua, shift=1):
    """一卦的卦体 + 三山，逐篇渲染成两栏对照卡。"""
    JW = jingwen_by_key()
    out = []
    for k in jingwen_gua_keys(gua):
        if k in JW:
            out.append(jw_pair(k, JW[k][1], shift))
    return "".join(out)


def jingwen_gua_title(gua):
    """卦页的标题：跟 Ⅱ 线、Ⅳ 线同一口径——一白坎卦 · 壬子癸。"""
    for g in ALL_GUA:
        if g["g"] == gua:
            return f'{g["no"]}{g["g"]}卦 · {g["sz"]}'
    return gua


def jingwen_gua_lead(gua):
    """卦页的导语：一句话说清这卦三山各管什么。"""
    for g in ALL_GUA:
        if g["g"] == gua:
            return g["note"]
    return ""


def jw_pager(raw, cur_no):
    """Ⅴ 线页的上下页：上一卦 / 下一卦。"""
    idx = next((i for i, x in enumerate(raw) if x["no"] == cur_no), 0)
    out = ""
    if idx > 0:
        p = raw[idx - 1]
        out += (f'<a href="{p["slug"]}.html"><span class="dir">← 上一卦</span>'
                f'<span class="ttl">{html.escape(p["title"])}</span></a>')
    else:
        out += '<span class="empty"></span>'
    if idx + 1 < len(raw):
        p = raw[idx + 1]
        out += (f'<a class="next" href="{p["slug"]}.html"><span class="dir">下一卦 →</span>'
                f'<span class="ttl">{html.escape(p["title"])}</span></a>')
    else:
        out += '<span class="empty"></span>'
    return out


def build_jingwen(pages):
    """Ⅴ 经文线：一卦一页，两栏对照。

    这条线的页面从 Ⅴ-经文线/ 生成——Ⅴ-经文线/*.md 是全站经文的
    唯一源，这里只是把它按卦铺开、把两栏并排放，供对读。

    每页四篇：卦体在前，三山按先后天次序跟上。每篇一张两栏对照卡，
    我的在左、老师的在右。老师没给的留占位，不代写。
    """
    made = []
    if not os.path.isdir(JINGWEN_DIR):
        return made
    PAGE_TMPL = tpl("page.html")
    order = jingwen_gua_order()

    # 先扫一遍拿到全部卦，页面之间才能互相链接（侧栏「本 节」要用）
    # 只给真有经文源的卦出页。Ⅱ 线建了卦页不等于 Ⅴ 线有经文——
    # 兑卦三山与卦体的自编经文还没写，若照着 Ⅱ 的卦序出页，会得到一张空卷。
    JW_ALL = jingwen_by_key()
    raw = []
    for i, gua in enumerate(order, 1):
        if not any(k in JW_ALL for k in jingwen_gua_keys(gua)):
            continue
        title = jingwen_gua_title(gua)
        # 文件名跟 Ⅱ 线同一口径：卦名在前、三山在后，句点去掉，避免 URL 里出现 %C2%B7
        fname = re.sub(r"[^一-鿿A-Za-z0-9]", "", title)
        raw.append(dict(gua=gua, no=f"{i:02d}", title=title,
                        lead=jingwen_gua_lead(gua),
                        slug=f"Ⅴ-{i:02d}-{fname}"))

    for it in raw:
        gua = it["gua"]
        body = (
            _jw_front(gua)
            + f'<p class="jw-note"><span class="jw-note-text">{JW_NOTE}</span>'
            + _jw_compass(gua) + '</p>'
            + jw_pair_gua(gua, shift=2)
        )
        sub = ('<p class="side-title">本 节</p><ul class="d-sub">'
               + "".join(
                   f'<li><a class="{"on" if x["no"] == it["no"] else ""}" href="{x["slug"]}.html">'
                   f'<span class="n">{x["no"]}</span><span>{html.escape(x["title"])}</span></a></li>'
                   for x in raw)
               + '</ul>')
        tree = ('<div class="side-group"><p class="side-title">全部内容</p><ul>' + "".join(
            f'<li><a class="{"on" if s[0] == JINGWEN_SECTION else ""}" href="section-{s[1]}.html">'
            f'<span class="n">{s[1]}</span><span>{s[2]}</span></a></li>' for s in SECTIONS
        ) + '<li><a href="index.html"><span class="n">首</span>'
            '<span>返回首页</span></a></li></ul></div>')

        # 对照正文：本卦在 Ⅱ 卦山线的页
        cross = ""
        for pg in pages:
            if pg["section"] == "Ⅱ-卦山线" and jingwen_gua_of_file(pg["file"]) == gua:
                cross = ('<div class="side-group"><p class="side-title">对照正文</p><ul>'
                         f'<li><a href="{pg["slug"]}.html"><span class="n">Ⅱ</span>'
                         f'<span>{html.escape(pg["title"])}</span></a></li>'
                         '</ul><p class="side-tip">经文出自各山正文，这里只作对读。</p></div>')
                break

        page = (PAGE_TMPL
                .replace("@@TITLE@@", html.escape(it["title"]))
                .replace("@@SUBTITLE@@", f'Ⅴ 经文线　·　{it["lead"]}')
                .replace("@@NAV@@", build_nav(JINGWEN_SECTION))
                .replace("@@SIDE@@", tree + cross)
                .replace("@@CRUMB@@",
                         '<a href="index.html">总览</a><span class="sep">/</span>'
                         '<a href="section-Ⅴ.html">Ⅴ 经文线</a>')
                .replace("@@LAYOUT_CLASS@@", " jw-scroll")
                .replace("@@BODY@@", body)
                .replace("@@TOC_BLOCK@@", "")
                .replace("@@PAGER@@", jw_pager(raw, it["no"]))
                .replace("@@FOOT_LINE@@", "Ⅴ 经文线")
                .replace("@@FOOT_POS@@", f'第 {int(it["no"])} 卦 · 本节共 {len(raw)} 卦')
                .replace("@@FOOT_SECTIONS@@", foot_sections())
                .replace("@@DRAWER@@", build_drawer(JINGWEN_SECTION, sub)))
        open(os.path.join(OUT_DIR, it["slug"] + ".html"), "w", encoding="utf-8").write(page)
        made.append({"title": it["title"], "slug": it["slug"], "order": int(it["no"]),
                     "gua": gua, "lead": it["lead"], "no": it["no"]})
    return made


def jw_for_gua(gua, shift=1, with_title=False):
    """一卦的卦体 + 三山，按卦体、三山次序拼起来。"""
    JW = jingwen_by_key()
    out = []
    for k in jingwen_gua_keys(gua):
        if k in JW:
            out.append(jw_entry(k, JW[k][1], shift, with_title))
    return "".join(out)


def jw_section(gua, shift=2, with_title=False, heading="经文"):
    """一卦经文的整块：小节标题 + 来源说明 + 内容。"""
    return (f'<h2 class="chap" id="jw-{gua}-sec">{heading}</h2>'
            f'<p class="jw-note">{JW_NOTE}</p>'
            + jw_for_gua(gua, shift, with_title))


# ---------- 脑图节点里的「我的经文」：从经文唯一源自动同步 ----------
# 老脑图里每座山挂着「我的经文：〔待补〕」，那是经文还没入库时留下的占位；
# 新建的巽卦脑图干脆连节点都没有。网页导图与 导出/*.xmind 都读 Ⅳ-导图线/*.md，
# 所以构建时把节点块同步写回 md（幂等），一次 build 两边一起变，不会各写一份。

MIND_JW_HEAD = "- 我的经文"
MIND_JW_TEACHER = "- 老师经文：〔待补〕"


def mind_jw_block(key, md):
    """一篇经文 → markmap 的缩进节点块，只收「我的经文」栏的诗句。"""
    _, _, secs = jw_parse(md)
    mine = next((b for n, b in secs if n == JW_MINE), [])
    groups, cur = [], None
    for l in mine:
        s = l.strip()
        if not s:
            continue
        m = re.match(r"^\*\*(.+?)\*\*$", s)
        if m:
            cur = (m.group(1), [])
            groups.append(cur)
        elif s.startswith("> ") and cur is not None:
            cur[1].append(s[2:].strip())
    if not groups:
        return [MIND_JW_HEAD + "：〔待补〕", MIND_JW_TEACHER]
    out = [MIND_JW_HEAD]
    for name, lines in groups:
        out.append("  - " + name)
        out += ["    - " + x for x in lines]
    out.append(MIND_JW_TEACHER)
    return out


def sync_mind_jingwen():
    """把 Ⅳ-导图线/*.md 里的经文节点同步成经文唯一源的内容，写回 md。幂等。"""
    JW = jingwen_by_key()
    changed = []
    for f in mind_files():
        path = os.path.join(MIND_DIR, f)
        src = open(path, encoding="utf-8").read()
        gua = jingwen_gua_of_file(f)
        keys = jingwen_gua_keys(gua)

        # 按 ## 分支切块（第一段是文件标题与导语）
        segs, cur = [], []
        for l in src.split("\n"):
            if l.startswith("## ") and cur:
                segs.append(cur)
                cur = []
            cur.append(l)
        if cur:
            segs.append(cur)

        out_segs = []
        for seg in segs:
            head = seg[0]
            key = ""
            if head.startswith("## "):
                h = head[3:]
                if "卦论断" in h:
                    key = "卦体" + gua
                else:
                    for k in keys:
                        if k.endswith("山") and h.startswith(k[0] + "山"):
                            key = k
                            break
            body, i = [], 1
            while i < len(seg):
                l = seg[i]
                # 旧占位块（父节点 + 两行子节点）与已生成块（父节点 + 全部缩进行）都清掉
                if (l.startswith("- 我的经文与老师经文")
                        or l == MIND_JW_HEAD
                        or l.startswith(MIND_JW_HEAD + "：")):
                    i += 1
                    while i < len(seg) and seg[i].startswith("  "):
                        i += 1
                    continue
                if l.strip() == MIND_JW_TEACHER:
                    i += 1
                    continue
                body.append(l)
                i += 1
            while body and not body[-1].strip():
                body.pop()
            block = mind_jw_block(key, JW[key][1]) if key in JW else []
            new_seg = [head] + body
            if block:
                new_seg += [""] + block
            out_segs.append("\n".join(new_seg))

        text = "\n\n".join(out_segs).rstrip() + "\n"
        if text != src:
            open(path, "w", encoding="utf-8").write(text)
            changed.append(f)
    if changed:
        print("  脑图经文节点已同步：" + "、".join(changed))
    return changed


def jingwen_gua_order():
    """经文的卦序：跟 Ⅱ 卦山线的页面顺序走（坎、坤、震），不按八宫排。"""
    order = []
    d = os.path.join(ROOT, "Ⅱ-卦山线")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if not f.endswith(".md"):
                continue
            g = jingwen_gua_of_file(f)
            if g and g not in order:
                order.append(g)
    return order


def jw_all():
    """全部经文按卦分组，给 Ⅲ 作业线的《经文总表》页用。

    按卦分组是因为一页装五卦二十篇，不分组就分不出谁是谁。
    """
    JW = jingwen_by_key()
    out = []
    for gua in jingwen_gua_order():
        rows = []
        for k in jingwen_gua_keys(gua):
            if k in JW:
                rows.append(jw_entry(k, JW[k][1], shift=2, with_title=True))
        if rows:
            out.append(f'<h2 class="chap" id="jw-gua-{gua}">{gua}卦</h2>' + "".join(rows))
    return "".join(out)


def extract_lead(md, fallback=""):
    """取卡片导语：优先正文第一段引用，没有就退回第一段正文，再没有才用文件名。"""
    lines = [l.strip() for l in md.split("\n")]
    for line in lines:
        t = line
        if not t.startswith(">"):
            continue
        t = t.lstrip("> ").strip()
        t = re.sub(r"^\*\*[^*]+\*\*[:：]\s*", "", t)
        t = re.sub(r"^一句话[:：]\s*", "", t)
        t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
        t = re.sub(r"[*`]", "", t)
        if len(t) >= 10:
            return t[:78] + ("…" if len(t) > 78 else "")
    # 没有引用块的页面（如附录），退到第一段正文
    for t in lines:
        if not t or t.startswith(("#", "|", "-", "*", "!", ">", "```")):
            continue
        t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
        t = re.sub(r"[*`]", "", t)
        if len(t) >= 12:
            return t[:78] + ("…" if len(t) > 78 else "")
    return fallback


def collect_pages():
    """扫描根目录下各线文件夹，返回正文页面元信息列表（Ⅳ/Ⅴ 另由专门逻辑生成）。"""
    pages = []
    for d, num, short, desc, color in SECTIONS:
        # Ⅳ/Ⅴ 的页面由专门逻辑生成，这里不能当正文页收进来（否则会重复出页）
        if d in (MIND_SECTION, JINGWEN_SECTION):
            continue
        p = os.path.join(SRC_DIR, d)
        if not os.path.isdir(p):
            continue
        files = sorted([f for f in os.listdir(p) if f.endswith(".md")])
        for idx, f in enumerate(files, 1):
            fp = os.path.join(p, f)
            md = open(fp, encoding="utf-8").read()
            title = extract_title(md, os.path.splitext(f)[0])
            pages.append({
                "section": d, "num": num, "short": short, "color": color,
                "file": f, "path": fp, "title": title, "order": idx,
                "slug": f"{num}-{idx:02d}-" + re.sub(r"\s+", "", os.path.splitext(f)[0]),
                "lead": extract_lead(md),
            })
    return pages


def build():
    if not os.path.isdir(os.path.join(ROOT, "Ⅰ-课程线")):
        print("找不到课程线目录，检查根目录结构")
        return

    if os.path.isdir(OUT_DIR):
        shutil.rmtree(OUT_DIR)
    os.makedirs(OUT_DIR)
    # 纯静态站：加 .nojekyll 跳过 GitHub Pages 的 Jekyll 构建，避免偶发 Page build failed
    open(os.path.join(OUT_DIR, ".nojekyll"), "w", encoding="utf-8").close()
    os.makedirs(os.path.join(OUT_DIR, "资源", "vendor"), exist_ok=True)

    # 样式与脚本
    open(os.path.join(OUT_DIR, "style.css"), "w", encoding="utf-8").write(tpl("style.css"))

    # 站点图标：`_工具/theme/图标/` 由 make_icons.py 生成，这里复制到站点根目录。
    # favicon.ico 必须落在根上——浏览器会直接请求 /favicon.ico，找不到就显示空白页图标。
    # 只放页面真正引用到的几个，别把 9 张中间尺寸 PNG 全倒进根目录。
    ICON_FILES = ("favicon.ico", "favicon.svg", "favicon-32.png",
                  "apple-touch-icon.png", "favicon-192.png", "favicon-512.png")
    icon_dir = os.path.join(THEME, "图标")
    if os.path.isdir(icon_dir):
        for f in ICON_FILES:
            src = os.path.join(icon_dir, f)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(OUT_DIR, f))
    else:
        print("  ⚠ 缺少 theme/图标/，页面将没有站点图标"
              "（跑 python3 _工具/make_icons.py 生成）")
    open(os.path.join(OUT_DIR, "script.js"), "w", encoding="utf-8").write(JS)
    open(os.path.join(OUT_DIR, "vis.js"), "w", encoding="utf-8").write(VIS_JS)
    for f in ("d3.js", "markmap-view.js", "markmap-lib.js"):
        s = os.path.join(VENDOR_SRC, f)
        if os.path.exists(s):
            shutil.copy2(s, os.path.join(OUT_DIR, "资源", "vendor", f))
        else:
            print(f"  ⚠ 缺少 vendor/{f}，脑图将无法渲染")

    # 图片：只复制正文真正引用到的
    used = set()
    for d, *_ in SECTIONS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for f in glob.glob(os.path.join(base, "**", "*.md"), recursive=True):
            for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", open(f, encoding="utf-8").read()):
                if m.group(1).startswith("fig:"):
                    continue      # 占位图不指向真实文件
                used.add(os.path.basename(m.group(1)))
    if used and os.path.isdir(IMG_DIR):
        os.makedirs(os.path.join(OUT_DIR, "图片"), exist_ok=True)
        for name in used:
            src = os.path.join(IMG_DIR, name)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(OUT_DIR, "图片", name))
            else:
                print(f"  ⚠ 引用了不存在的图片：{name}")
    if used:
        print(f"  复制图片 {len(used)} 张")

    pages = collect_pages()
    if not pages:
        print("各线目录下没有 md 文件")
        return

    # 工具线是独立 HTML，不走 Markdown；在栏目页之前复制好，索引才能直接连到它。
    tool_count = copy_tool_pages()
    PAGE_TMPL = tpl("page.html")
    HW_ITEMS = homework_items()

    for idx, pg in enumerate(pages):
        md = open(pg["path"], encoding="utf-8").read()
        body_html, toc_items = render_md(md)
        body_html = re.sub(r'(src=")[^"]*?/(?:图片)/', r'\1图片/', body_html)
        body_html = re.sub(r'(src=")_数据/图片/', r'\1图片/', body_html)

        # 作业线：状态只有一份数据源，页顶徽标与总表看板都从它生成
        if pg["section"] == "Ⅲ-作业线":
            if pg["order"] == 1:
                body_html = body_html.replace("<p>@@HOMEWORK_BOARD@@</p>",
                                              hw_board(HW_ITEMS))
            else:
                k = pg["order"] - 2
                body_html = hw_badge(HW_ITEMS[k] if 0 <= k < len(HW_ITEMS) else None) + body_html

        # 经文：唯一源是 Ⅴ-经文线/*.md，投影到 Ⅱ 卦山线、Ⅲ 作业线、Ⅳ 导图线三处。
        # Ⅲ 线总表页一次挂全；Ⅱ 线卦页在山章节里按 @@JW:条目@@ 就地插入；
        # Ⅳ 线脑图页挂本卦那套。
        if "@@JINGWEN_ALL@@" in body_html:
            body_html = body_html.replace("<p>@@JINGWEN_ALL@@</p>", jw_all())
        JW = jingwen_by_key()

        def _jw_ph(m):
            key = m.group(1)
            if key not in JW:
                print(f"  ⚠ 经文条目不存在：{key}")
                return m.group(0)
            return jw_entry(key, JW[key][1], shift=1, with_title=False)

        body_html = re.sub(r"<p>@@JW:([^@]+)@@</p>", _jw_ph, body_html)

        toc_html = "".join(
            f'<a class="lv{lv}" href="#{a}" title="{t}">{t}</a>' for lv, t, a in toc_items
        )
        toc_block = ""
        if toc_items:
            # 移动端「本页目录」折叠条：默认只露一行钮（标题 + 当前小节 + 箭头），
            # 点开才是竖列表；桌面端 .toc-toggle 隐藏、显示 .toc-title，仍是右侧竖栏。
            toc_block = ('<aside class="toc" id="pageToc">'
                         '<p class="toc-title">本 页 目 录</p>'
                         '<button class="toc-toggle" type="button" aria-expanded="false" aria-controls="tocPanel">'
                         '<span class="toc-t">本页目录</span>'
                         '<span class="toc-cur"></span>'
                         '<svg class="toc-chev" viewBox="0 0 10 6" aria-hidden="true">'
                         '<path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" '
                         'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
                         '</button>'
                         '<div class="toc-panel" id="tocPanel">'
                         + toc_html + '</div></aside>')

        # 左栏：本节 + 全站
        same = [q for q in pages if q["section"] == pg["section"]]
        side = [f'<div class="side-group"><p class="side-title">{pg["num"]} {pg["short"]}</p><ul>']
        for q in same:
            on = " on" if q["file"] == pg["file"] else ""
            side.append(
                f'<li><a class="{on.strip()}" href="{q["slug"]}.html">'
                f'<span class="n">{q["order"]:02d}</span><span>{q["title"]}</span></a></li>'
            )
        side.append("</ul></div>")
        side.append('<div class="side-group"><p class="side-title">全部内容</p><ul>')
        for d, num, short, desc, color in SECTIONS:
            if d == pg["section"]:
                continue
            side.append(f'<li><a href="section-{num}.html"><span class="n">{num}</span>'
                        f'<span>{short}</span></a></li>')
        side.append('<li><a href="index.html"><span class="n">首</span>'
                    '<span>返回首页</span></a></li>')
        side.append("</ul></div>")

        # 上下页
        prev_p = pages[idx - 1] if idx > 0 else None
        next_p = pages[idx + 1] if idx + 1 < len(pages) else None
        pager = ""
        pager += (f'<a href="{prev_p["slug"]}.html"><span class="dir">← 上一节</span>'
                  f'<span class="ttl">{html.escape(prev_p["title"])}</span></a>' if prev_p
                  else '<span class="empty"></span>')
        pager += (f'<a class="next" href="{next_p["slug"]}.html"><span class="dir">下一节 →</span>'
                  f'<span class="ttl">{html.escape(next_p["title"])}</span></a>' if next_p
                  else '<span class="empty"></span>')

        sec_desc = next((x[3] for x in SECTIONS if x[0] == pg["section"]), "")
        subtitle = f'{pg["num"]} {pg["short"]}　·　{sec_desc}'
        crumb = (f'<a href="index.html">总览</a><span class="sep">/</span>'
                 f'<a href="section-{pg["num"]}.html">{pg["num"]} {pg["short"]}</a>')

        html_out = fill(PAGE_TMPL,
                        title=html.escape(pg["title"]),
                        nav=build_nav(pg["section"]),
                        side="".join(side),
                        crumb=crumb,
                        subtitle=html.escape(subtitle),
                        body=body_html,
                        toc_block=toc_block,
                        layout_class="",
                        pager=pager,
                        foot_line=f'{pg["num"]} {pg["short"]}',
                        foot_pos=f'第 {pg["order"]} 篇 · 本节共 {len(same)} 篇',
                        foot_sections=foot_sections(),
                        drawer=build_drawer(pg["section"], drawer_sub(same, pg["file"])),
                        )
        open(os.path.join(OUT_DIR, pg["slug"] + ".html"), "w", encoding="utf-8").write(html_out)

    # 脑图（Ⅳ 导图线）先建：章节索引页要用它出卡片
    # 建之前先把图内的「我的经文」节点同步成经文唯一源，网页与导出读的是同一份 md
    sync_mind_jingwen()
    mind_pages = build_minds(pages)

    # 经文（Ⅴ 经文线）同理：页子从 Ⅴ-经文线/ 来，章节索引页也要用
    jw_pages = build_jingwen(pages)

    # 章节索引页
    for d, num, short, desc, color in SECTIONS:
        sec_layout = " sec-wide"
        if d == MIND_SECTION:
            # Ⅳ 导图线：条目是脑图页，不走 collect_pages()
            items = [{"slug": m["slug"], "order": m["order"], "title": m["title"],
                      "file": m["file"], "lead": f"{m['nodes']} 个节点　·　{m['lead']}"} for m in mind_pages]
            cards = "".join(
                f'<a class="card" href="{p["slug"]}.html">'
                f'<div class="k">{num} · {p["order"]:02d}</div>'
                f'<h3>{html.escape(p["title"])}</h3>'
                f'<p>{html.escape(p["lead"])}</p></a>'
                for p in items
            )
            body = (f'<div class="cards">{cards}</div>' if cards
                    else '<div class="empty-note">还没有导图。等卦的骨架梳理完，这里会自动出现条目。</div>')
            body += ('<div class="mind-how">'
                     '<span class="eyebrow">怎 么 用</span>'
                     '<h2>图和正文是同一套内容的两种排法</h2>'
                     '<p>不是另一份材料。正文按讲次铺开，图按层级收拢；看完图，回正文看细目。</p>'
                     '<ul class="mh-list">'
                     '<li><span class="mh-k">看</span><div><h3>点圆点开合分支</h3>'
                     '<p>默认展开两级，点圆点看下一层。开合时视图不跳，拖动平移、双指缩放；要看全图点「全屏看图」，或用「全部展开 / 收回到两级」。</p>'
                     '</div></li>'
                     '<li><span class="mh-k">对</span><div><h3>每张图对应一座卦</h3>'
                     '<p>坎、坤、震、巽、乾各一张，与卦山线里的条目一一对应。</p>'
                     '</div></li>'
                     '<li><span class="mh-k">据</span><div><h3>坎、坤有老师原图</h3>'
                     '<p>这两座卦另有老师版本的原图，已逐节点比对，差异记在备注，不与经文混在一起。</p>'
                     '</div></li>'
                     '</ul></div>')
        elif d == JINGWEN_SECTION:
            # Ⅴ 经文线：条目是经文卦页，不走 collect_pages()
            items = [{"slug": j["slug"], "order": j["order"], "title": j["title"],
                      "file": j["slug"], "lead": f'卦体 + 三山 · {j["lead"]}'} for j in jw_pages]
            cards = "".join(
                f'<a class="card" href="{p["slug"]}.html">'
                f'<div class="k">{num} · {p["order"]:02d}</div>'
                f'<h3>{html.escape(p["title"])}</h3>'
                f'<p>{html.escape(p["lead"])}</p></a>'
                for p in items
            )
            body = (f'<div class="cards">{cards}</div>' if cards
                    else '<div class="empty-note">经文源还没建，这里会随内容自动出现条目。</div>')
            body += ('<div class="mind-how">'
                     '<span class="eyebrow">怎 么 用</span>'
                     '<h2>一卦一页，两栏对着读</h2>'
                     '<p>每页四篇：卦体在前，三山跟上。每一篇左边是我的手笔，右边是老师给的版本，'
                     '并排放着，一眼比出高下。空着的地方留着框。</p>'
                     '<ul class="mh-list">'
                     '<li><span class="mh-k">左</span><div><h3>我的经文</h3>'
                     '<p>只放我自己写的。手笔不一样、句子不一样，都照实留。</p>'
                     '</div></li>'
                     '<li><span class="mh-k">右</span><div><h3>老师经文</h3>'
                     '<p>只放老师提供的版本。两栏不混写，也不用一处的内容顶另一处。</p>'
                     '</div></li>'
                     '<li><span class="mh-k">源</span><div><h3>改一处，四处一起变</h3>'
                     '<p>这份经文全站只存一份。'
                     '卦山线各山章节、作业线总表、导图线图下、本线四页，都是它的投影。</p>'
                     '</div></li>'
                     '</ul></div>')
        elif d == "Ⅵ-技法线":
            # Ⅵ 索引页按卦分组、三山并排；其它线仍走下面的通用卡片列
            items = [p for p in pages if p["section"] == d]
            body = build_jifa_index(items, num)
            sec_layout = " jifa-wide"
        elif d == VIS_SECTION:
            # Ⅶ 可视化线：无 md 目录，落地页即体系鸟瞰＋一山穿透
            items = []
            body = build_vis_index(pages, mind_pages, jw_pages)
            sec_layout = " vis-wide"
        elif d == TOOL_SECTION:
            # Ⅷ 工具线：条目是独立 HTML 工具，drawer_sub 用「工具/名/index」拼出站内地址。
            items = [
                {"slug": f"工具/{slug}/index", "order": i, "title": slug, "file": src_name}
                for i, (src_name, slug) in enumerate(TOOL_PAGES, 1)
            ]
            body = build_tool_index()
            sec_layout = " sec-wide"
        else:
            items = [p for p in pages if p["section"] == d]
            cards = "".join(
                f'<a class="card" href="{p["slug"]}.html">'
                f'<div class="k">{num} · {p["order"]:02d}</div>'
                f'<h3>{html.escape(p["title"])}</h3>'
                f'<p>{html.escape(p["lead"] or os.path.splitext(p["file"])[0])}</p></a>'
                for p in items
            )
            body = (f'<div class="cards">{cards}</div>' if cards
                    else '<div class="empty-note">本节内容尚未开始整理。等课程推进或笔记补全后，这里会自动出现条目。</div>')
        page = fill(PAGE_TMPL,
                    title=f"{num} {short}",
                    nav=build_nav(d),
                    side='<div class="side-group"><p class="side-title">全部内容</p><ul>' + "".join(
                        f'<li><a class="{"on" if s[0] == d else ""}" href="section-{s[1]}.html">'
                        f'<span class="n">{s[1]}</span><span>{s[2]}</span></a></li>' for s in SECTIONS
                    ) + '<li><a href="index.html"><span class="n">首</span>'
                        '<span>返回首页</span></a></li></ul></div>',
                    crumb='<a href="index.html">总览</a>',
                    subtitle=html.escape(desc),
                    body=body,
                    toc_block="",
                    layout_class=sec_layout,
                    pager='<span class="empty"></span>',
                    foot_line=f"{num} {short}",
                    foot_pos=("一张视图 · 不存正文" if d == VIS_SECTION
                              else f"{tool_count} 个工具 · 本地运行" if d == TOOL_SECTION
                              else f"本节共 {len(items)} 篇"),
                    foot_sections=foot_sections(),
                    drawer=build_drawer(d, drawer_sub(items)),
                    )
        open(os.path.join(OUT_DIR, f"section-{num}.html"), "w", encoding="utf-8").write(page)

    # 首页
    build_index(pages, mind_pages, jw_pages)

    print(f"\n构建完成：{len(pages)} 页正文 + {len(mind_pages)} 张导图 + {tool_count} 个工具 -> {os.path.relpath(OUT_DIR, ROOT)}/")
    return pages, mind_pages


def mind_side(no, pages, minds=()):
    """导图页的左侧栏：本节各张图 + 全部内容树 + 对照正文跳转。

    和 section/正文页同一套侧栏体例——导图线既然是一条线，
    版式就得跟其它三条线一致（2026-11-03 用户反馈）。
    """
    mine = [m for m in minds if not no or m["no"] == no]
    sub = ""
    if minds:
        lis = "".join(
            f'<li><a class="{"on" if m["no"] == no else ""}" href="{m["slug"]}.html">'
            f'<span class="n">{m["no"]}</span><span>{html.escape(m["title"])}</span></a></li>'
            for m in minds
        )
        sub = '<p class="side-title">本 节</p><ul class="d-sub">' + lis + '</ul>'
    tree = ('<div class="side-group"><p class="side-title">全部内容</p><ul>' + "".join(
        f'<li><a class="{"on" if s[0] == MIND_SECTION else ""}" href="section-{s[1]}.html">'
        f'<span class="n">{s[1]}</span><span>{s[2]}</span></a></li>' for s in SECTIONS
    ) + '<li><a href="index.html"><span class="n">首</span>'
        '<span>返回首页</span></a></li></ul></div>')
    cross = ""
    for pg in pages:
        # 脑图文件编号 01/02/03 ↔ 卦山线同序号正文页（slug 形如 Ⅱ-01-坎卦壬子癸）
        if pg["section"] == "Ⅱ-卦山线" and no and pg["slug"].startswith("Ⅱ-" + no.zfill(2) + "-"):
            cross = ('<div class="side-group"><p class="side-title">对照正文</p><ul>'
                     f'<li><a href="{pg["slug"]}.html"><span class="n">Ⅱ</span>'
                     f'<span>{html.escape(pg["title"])}</span></a></li>'
                     '</ul><p class="side-tip">图按层级收拢，正文按条目铺开，同一份内容。</p></div>')
            break
    return tree + cross


def build_minds(pages):
    """把 Ⅳ-导图线/*.md 渲染成 markmap 页面。"""
    made = []
    if not os.path.isdir(MIND_DIR):
        return made
    MIND_TMPL = tpl("mind.html")
    files = mind_files()

    # 先扫一遍拿到全部图，页面之间才能互相链接（侧栏「本 节」要用）
    raw = []
    for f in files:
        md = open(os.path.join(MIND_DIR, f), encoding="utf-8").read()
        title = extract_title(md, os.path.splitext(f)[0])
        nodes = sum(1 for l in md.split("\n")
                    if re.match(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s)", l))
        m = re.match(r"^(\d+)", f)
        no = m.group(1) if m else ""
        stem = os.path.splitext(f)[0]
        gua = jingwen_gua_of_file(f)
        # 文件名自带序号「01 坎卦 壬子癸」，序号已用在 Ⅳ-01 里，标题部分不再重复带号
        name = re.sub(r"^\d+[\s.、]*", "", stem)
        slug = "Ⅳ-" + no.zfill(2) + "-" + re.sub(r"\s+", "", name)
        lead = next((g["note"] for g in ALL_GUA if g["g"] == gua), "")
        raw.append(dict(md=md, title=title, nodes=nodes, no=no, stem=stem,
                        gua=gua, slug=slug, lead=lead, file=f))

    for it in raw:
        # 本卦的经文：与 Ⅱ 卦山线的卦页、Ⅲ 作业线的总表页同一份源
        note = jw_section(it["gua"], shift=1, with_title=True)
        sub = ("<p class=\"side-title\">本 节</p><ul class=\"d-sub\">"
               + "".join(
                   f'<li><a class="{"on" if x["no"] == it["no"] else ""}" href="{x["slug"]}.html">'
                   f'<span class="n">{x["no"]}</span><span>{html.escape(x["title"])}</span></a></li>'
                   for x in raw)
               + '</ul>')
        page = (MIND_TMPL
                .replace("@@TITLE@@", html.escape(it["title"]))
                .replace("@@SUBTITLE@@", f"Ⅳ 导图线　·　共 {it['nodes']} 个节点")
                .replace("@@NODES@@", str(it["nodes"]))
                .replace("@@NAV@@", build_nav(MIND_SECTION))
                .replace("@@SIDE@@", mind_side(it["no"], pages, raw))
                .replace("@@LAYOUT_CLASS@@", " two")
                .replace("@@MD@@", html.escape(it["md"]))
                .replace("@@FOOT_SECTIONS@@", foot_sections())
                .replace("@@DRAWER@@", build_drawer(MIND_SECTION, sub))
                .replace("@@MIND_NOTE@@", note))
        open(os.path.join(OUT_DIR, it["slug"] + ".html"), "w", encoding="utf-8").write(page)
        made.append({"title": it["title"], "slug": it["slug"], "file": it["file"],
                     "nodes": it["nodes"], "no": it["no"], "order": int(it["no"] or 0),
                     "lead": it["lead"], "gua": it["gua"]})
    return made


# ---------- 二十四山罗盘 ----------

def _polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def _arc(cx, cy, r, a0, a1):
    """顺时针一段圆弧（角度沿用 _polar：0° 在正上方）。给彗尾光弧用。"""
    x0, y0 = _polar(cx, cy, r, a0)
    x1, y1 = _polar(cx, cy, r, a1)
    large = 1 if a1 - a0 > 180 else 0
    return (f"M{x0:.2f},{y0:.2f} A{r:.2f},{r:.2f} 0 {large} 1 "
            f"{x1:.2f},{y1:.2f}")


def _sector(cx, cy, r1, r2, a1, a2):
    x1, y1 = _polar(cx, cy, r2, a1)
    x2, y2 = _polar(cx, cy, r2, a2)
    x3, y3 = _polar(cx, cy, r1, a2)
    x4, y4 = _polar(cx, cy, r1, a1)
    lg = 1 if a2 - a1 > 180 else 0
    return (f"M{x1:.2f} {y1:.2f}A{r2:.2f} {r2:.2f} 0 {lg} 1 {x2:.2f} {y2:.2f}"
            f"L{x3:.2f} {y3:.2f}A{r1:.2f} {r1:.2f} 0 {lg} 0 {x4:.2f} {y4:.2f}Z")


# 后天八卦方位：上南下北、左东右西。
# 内部角度仍按「子＝0°、顺时针」算，绘制时统一加 180° 转到屏上，
# 字不跟着转（单字倒过来不好认），于是乾卦自然落在右下角。
ROT = 180.0


def shan_slug_map(pages):
    """山名 -> Ⅱ 卦山线页 slug。

    首页罗盘与「按卦读 / 按山读」两栏里，每一座山都要指到它自己的页，
    不能全指到同一页（此前九座山全链到第一讲预热课，是明显的错链）。
    """
    m = {}
    for pg in pages:
        if pg["section"] != "Ⅱ-卦山线":
            continue
        stem = os.path.splitext(pg["file"])[0]
        for ch in stem:
            if ch in "壬子癸甲卯乙未坤申辰巽巳戌乾亥庚酉辛":
                m.setdefault(ch, pg["slug"])
    return m


def _tint(hex_color, base="#fbfaf6", ratio=.28):
    """把卦色淡染进纸白，得到一块**不透明**的卦签底色。

    浮起副本必须实心：半透明底会透出底下原卦的卦名与短签，放大后两层字
    错开就成了「重影」；底色叠底色还会跟邻带混在一起。这里预先把卦色
    按比例混进盘底纸色，既保留各卦的色彩区分，又能整个盖住原卦。
    """
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * (1 - ratio) + y * ratio):02x}" for x, y in zip(b, c))


def _compass(slan):
    """二十四山罗盘（后天八卦，上南下北）。卦带 45°，山带 15°，单字直立不旋转。"""
    cx = cy = 380.0
    R_OUT, R_MID, R_IN = 338.0, 270.0, 208.0
    o = ['<svg class="lsp" viewBox="0 0 760 760" role="img" '
         'aria-label="二十四山罗盘：后天八卦方位，上南下北，八宫各统三山">']

    # 盘底与刻度环
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R_OUT}" fill="#fbfaf5"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R_OUT + 9}" fill="none" '
             f'stroke="#eae7dc" stroke-width="1"/>')
    for deg in range(0, 360, 5):
        r1 = R_OUT + (2 if deg % 15 == 0 else 5)
        x1, y1 = _polar(cx, cy, r1, deg)
        x2, y2 = _polar(cx, cy, R_OUT + 8, deg)
        o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="#d8d4c6" stroke-width=".8"/>')

    # 四正：上南、下北、左东、右西
    for lab, ang in (("南", 0), ("西", 90), ("北", 180), ("东", 270)):
        lx, ly = _polar(cx, cy, R_OUT + 24, ang)
        o.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" '
                 f'dominant-baseline="central" font-family="Songti SC,serif" '
                 f'font-size="14" fill="#a67c3d" opacity=".9">{lab}</text>')

    # 八卦带：卦名 + 一行意象短签，整段可悬停看详解。
    # ⚠️ 短签只是方位提示，不替代正文；字仍直立不旋转。
    # 同时为每个卦存一份「浮起副本」，最后统一画在最上层：悬停时只切换副本显示，
    # 绝不移动原节点——移动 DOM 会派发 mouseleave/mouseenter，导致移开后不还原。
    hot = []
    for gi, g in enumerate(ALL_GUA):
        a1 = gi * 45 - 22.5 + ROT
        d = _sector(cx, cy, R_IN, R_MID, a1, a1 + 45)
        if g["studied"]:
            path = (f'<path d="{d}" fill="{g["color"]}" fill-opacity=".13" '
                    f'stroke="#e4e0d4" stroke-width=".9"/>')
        else:
            path = f'<path d="{d}" fill="#fbfaf6" stroke="#ece9df" stroke-width=".9"/>'
        # 卦名靠外、卦德靠内，两行中心距 36 单位（字号 26+10 的半高和只有 18），
        # 留足空隙；短签压到两字，不再横着跨出 45° 扇区压到邻格。
        ga, gr = a1 + 22.5, (R_IN + R_MID) / 2 + 16
        gx, gy = _polar(cx, cy, gr, ga)
        ix, iy = _polar(cx, cy, R_IN + 20, ga)
        gc = g["color"] if g["studied"] else "#b8b09f"
        short, full = GUA_IMAGE[g["g"]]
        tip = html.escape(f'{g["g"]}卦 · {g["no"]} · {g["fang"]}｜{full}', quote=True)
        name = (f'<text x="{gx:.1f}" y="{gy:.1f}" text-anchor="middle" '
                f'dominant-baseline="central" font-family="Songti SC,serif" '
                f'font-size="26" fill="{gc}">{g["g"]}</text>')
        im = (f'<text class="lsp-gua-im" x="{ix:.1f}" y="{iy:.1f}" text-anchor="middle" '
              f'dominant-baseline="central" font-family="Songti SC,serif" '
              f'font-size="10" fill="{gc}" opacity=".88">{short}</text>')
        o.append(
            f'<g class="lsp-gua{" studied" if g["studied"] else ""}" '
            f'data-gua="{g["g"]}" data-tip="{tip}">'
            + path + name + im + '</g>')
        # 浮层副本用不透明淡染底：原卦会在 JS 里同步淡出，两层不会同时露字。
        # 未讲卦平时是浅灰字，浮层里换成卦本色深版，免得淡字压淡底看不清。
        hot_path = (f'<path d="{d}" fill="{_tint(g["color"])}" '
                    f'stroke="#e4e0d4" stroke-width=".9"/>')
        repaint = f'fill="{gc}"'
        hot_name = name.replace(repaint, f'fill="{g["color"]}"')
        hot_im = im.replace(repaint, f'fill="{g["color"]}"')
        hot.append(
            f'<g class="lsp-gua-hot{" studied" if g["studied"] else ""}" '
            f'data-gua="{g["g"]}">'
            + hot_path + hot_name + hot_im + '</g>')

    # 二十四山带：山名 + 意象短签；已成篇整块可悬停凸出，点击仍进正文。
    # --mx/--my 是向外抬起的位移，按山的角度算，CSS 只在 :hover 时用。
    for m in mountains():
        a1 = m["deg"] - 7.5 + ROT
        d = _sector(cx, cy, R_MID, R_OUT, a1, a1 + 15)
        st, col = m["st"], m["gua"]["color"]
        if st == "full":
            fill = f'fill="{col}" fill-opacity="1"'
            tcol, tw, imp = "#ffffff", ' font-weight="600"', ".86"
        elif st == "taught":
            fill = f'fill="{col}" fill-opacity=".20"'
            tcol, tw, imp = col, "", ".78"
        else:
            fill = 'fill="#ffffff"'
            tcol, tw, imp = "#a8a191", "", ".84"
        ang = math.radians(m["deg"] + ROT)
        ux, uy = math.sin(ang), -math.cos(ang)
        tx, ty = _polar(cx, cy, (R_MID + R_OUT) / 2 - 14, m["deg"] + ROT)
        ix, iy = _polar(cx, cy, R_OUT - 19, m["deg"] + ROT)
        short, full = SHAN_IMAGE[m["name"]]
        tip = html.escape(f'{m["name"]}山 · {STAT_LABEL[st]}｜{full}', quote=True)
        body = (
            f'<path d="{d}" {fill} stroke="#e5e1d4" stroke-width=".9"/>'
            f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" '
            f'dominant-baseline="central" font-family="Songti SC,serif" '
            f'font-size="21" fill="{tcol}"{tw}>{m["name"]}</text>'
            f'<text class="lsp-mnt-im" x="{ix:.1f}" y="{iy:.1f}" text-anchor="middle" '
            f'dominant-baseline="central" font-family="Songti SC,serif" '
            f'font-size="9.5" fill="{tcol}" opacity="{imp}">{short}</text>')
        if st == "full" and slan.get(m["name"]):
            body = (f'<a href="{slan[m["name"]]}.html" class="mnt-link" '
                    f'aria-label="{html.escape(m["name"] + "山 · " + full, quote=True)}">'
                    + body + '</a>')
        o.append(
            f'<g class="lsp-mnt {st}" data-tip="{tip}" '
            f'style="--mx:{ux * 18:.1f}px;--my:{uy * 18:.1f}px">{body}</g>')

    # 内芯
    o.append('<radialGradient id="coreg" cx="50%" cy="42%" r="62%">'
             '<stop offset="0%" stop-color="#ffffff"/>'
             '<stop offset="100%" stop-color="#f8f7f1"/></radialGradient>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R_IN}" fill="url(#coreg)" '
             f'stroke="#e6e3d8" stroke-width="1"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R_IN - 16}" fill="none" '
             f'stroke="#efece3" stroke-width="1"/>')
    o.append('<text x="380" y="316" text-anchor="middle" font-size="11.5" '
             'letter-spacing="6" fill="#b3ada0" font-family="PingFang SC,sans-serif">八 宫</text>')
    o.append('<text x="380" y="368" text-anchor="middle" font-family="Songti SC,serif" '
             'font-size="44" letter-spacing="3" fill="#12181b">二十四山</text>')
    o.append('<text x="380" y="404" text-anchor="middle" font-size="12.5" '
             'letter-spacing="1.5" fill="#8a9499" font-family="PingFang SC,sans-serif">每山十五度</text>')
    o.append('<line x1="330" y1="424" x2="430" y2="424" stroke="#e4ddca" stroke-width="1"/>')
    o.append('<text x="380" y="446" text-anchor="middle" font-size="12.5" '
             'letter-spacing="3" fill="#a67c3d" font-family="PingFang SC,sans-serif">'
             '坎 · 坤 · 震 · 巽 · 乾 已成篇</text>')

    # 悬停浮起层：八个卦的高亮副本，最后绘制 = 盖住所有山带与邻卦。
    # pointer-events:none 让鼠标事件穿透到下面的原卦，事件配对稳定。
    o.append('<g class="lsp-gua-hot-layer" aria-hidden="true">' + "".join(hot) + '</g>')
    o.append("</svg>")
    return "".join(o)


def _hero_wheel():
    """首屏背景：二十四山转盘。纯装饰，不可交互，不抢标题。

    ⚠️ 方位有含义：二十四山（w-outer）与八卦（w-gua）两层**永远静止**，
    子在下、午在上、乾在右下，跟着转就把方位读错了。
    「在转」的观感全部交给装饰层：刻度环、星点环、彗尾游标、
    环带光扫、柔光环与光晕，各走各的周期，错开才像仪器在运转。
    缩放由 script.js 按滚动位置调 --hs，动画不碰 svg 本身的 transform。
    """
    cx = cy = 400.0
    R_LAB, R_OUT, R_MID, R_IN = 334.0, 374.0, 300.0, 262.0
    o = ['<svg viewBox="0 0 800 800" role="presentation">']

    # 光晕与柔光滤镜。滤镜只挂在静态层上，动画一律只动 transform / opacity，
    # 否则每帧都要重算整张大圆的 blur，滚动时必掉帧。
    o.append('<defs>'
             '<radialGradient id="hw-halo" cx="50%" cy="50%" r="50%">'
             '<stop offset="0%" stop-color="#4aa2b6" stop-opacity=".30"/>'
             '<stop offset="34%" stop-color="#2c6a7c" stop-opacity=".26"/>'
             '<stop offset="70%" stop-color="#1c4453" stop-opacity=".13"/>'
             '<stop offset="100%" stop-color="#1c4453" stop-opacity="0"/>'
             '</radialGradient>'
             '<radialGradient id="hw-core" cx="50%" cy="50%" r="50%">'
             '<stop offset="0%" stop-color="#f0d9a6" stop-opacity=".44"/>'
             '<stop offset="42%" stop-color="#c9a86a" stop-opacity=".18"/>'
             '<stop offset="100%" stop-color="#c9a86a" stop-opacity="0"/>'
             '</radialGradient>'
             '<filter id="hw-soft" x="-60%" y="-60%" width="220%" height="220%">'
             '<feGaussianBlur stdDeviation="5"/>'
             '</filter>'
             '<filter id="hw-soft-lg" x="-60%" y="-60%" width="220%" height="220%">'
             '<feGaussianBlur stdDeviation="14"/>'
             '</filter>'
             '</defs>')
    # 中心暖光只收到 132：铺到 190 会在标题下方散成一团雾，反而显脏
    o.append(f'<g class="w-halo"><circle cx="{cx}" cy="{cy}" r="396" fill="url(#hw-halo)"/>'
             f'<circle cx="{cx}" cy="{cy}" r="132" fill="url(#hw-core)" opacity=".5"/></g>')

    # 最外刻度环
    ticks = ['<g class="w-ring">']
    ticks.append(f'<circle cx="{cx}" cy="{cy}" r="{R_OUT}" fill="none" '
                 f'stroke="rgba(255,255,255,.13)" stroke-width=".8"/>')
    ticks.append(f'<circle cx="{cx}" cy="{cy}" r="{R_OUT + 7}" fill="none" '
                 f'stroke="rgba(255,255,255,.06)" stroke-width=".7"/>')
    for deg in range(0, 360, 5):
        r1 = R_OUT + (2 if deg % 15 == 0 else 4.5)
        x1, y1 = _polar(cx, cy, r1, deg)
        x2, y2 = _polar(cx, cy, R_OUT + 7, deg)
        w = ".9" if deg % 15 == 0 else ".6"
        op = ".20" if deg % 15 == 0 else ".10"
        ticks.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                     f'stroke="rgba(255,255,255,{op})" stroke-width="{w}"/>')
    ticks.append('</g>')
    o.append("".join(ticks))

    # 柔光环：把三道主环线模糊复制一份，给盘一层"被照亮"的厚度。
    # 这层不做位移动画，只呼吸 opacity；滤镜套在静态层上才不会掉帧。
    o.append(f'<g class="w-glow" filter="url(#hw-soft)">'
             f'<circle cx="{cx}" cy="{cy}" r="{R_OUT}" fill="none" '
             'stroke="rgba(216,189,130,.62)" stroke-width="3.4"/>'
             f'<circle cx="{cx}" cy="{cy}" r="{R_MID}" fill="none" '
             'stroke="rgba(90,178,198,.50)" stroke-width="2.8"/>'
             f'<circle cx="{cx}" cy="{cy}" r="{R_IN}" fill="none" '
             'stroke="rgba(90,178,198,.34)" stroke-width="2.2"/>'
             '</g>')
    # 清晰的铜金细边压在柔光之上，金属质感来自这一层
    o.append(f'<g class="w-edge">'
             f'<circle cx="{cx}" cy="{cy}" r="{R_OUT}" fill="none" '
             'stroke="rgba(216,189,130,.26)" stroke-width="1"/>'
             f'<circle cx="{cx}" cy="{cy}" r="{R_OUT + 7}" fill="none" '
             'stroke="rgba(216,189,130,.10)" stroke-width=".8"/>'
             '</g>')

    # 星点环：一圈极淡虚线 + 八个方位亮点，反向慢转。
    # 只放装饰点、不放文字——山与卦的方位有含义，转了就读错。
    orb = ['<g class="w-orbit">',
           f'<circle cx="{cx}" cy="{cy}" r="390" fill="none" '
           'stroke="rgba(216,189,130,.20)" stroke-width="1" stroke-dasharray="1.5 11"/>']
    for k in range(8):
        x, y = _polar(cx, cy, 390, k * 45 + 22.5)
        orb.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.6" '
                   'fill="rgba(232,205,148,.55)" filter="url(#hw-soft)"/>')
        orb.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.7" '
                   'fill="rgba(255,240,206,.92)"/>')
    orb.append('</g>')
    o.append("".join(orb))

    # 铜盘刻线：给发光环补上罗盘该有的「形制」。
    # 原先只有刻度环 + 光晕，观感像星盘；这一层是静止的铜色同心圈、
    # 二十四道分格线与一圈密刻度，让盘读起来是一面铜罗盘。
    # ⚠️ 纯静态、不参与任何动画，也不写字——方位文字仍在下面两层，永不旋转。
    plate = ['<g class="w-plate">']
    for r, op in ((R_MID + 8, ".13"), (R_MID + 20, ".09"),
                  (R_LAB + 20, ".12"), (R_LAB + 34, ".16"),
                  (R_LAB + 48, ".10"), (R_OUT - 12, ".08")):
        plate.append(f'<circle cx="{cx}" cy="{cy}" r="{r:.0f}" fill="none" '
                     f'stroke="rgba(216,189,130,{op})" stroke-width=".8"/>')
    for k in range(24):
        a = k * 15 - 7.5 + ROT
        x1, y1 = _polar(cx, cy, R_MID + 8, a)
        x2, y2 = _polar(cx, cy, R_LAB + 48, a)
        plate.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                     f'stroke="rgba(216,189,130,.14)" stroke-width=".8"/>')
    for deg in range(0, 360, 2):
        if deg % 10 == 0:
            r1, r2, op = R_LAB + 44, R_LAB + 52, ".24"
        else:
            r1, r2, op = R_LAB + 47, R_LAB + 52, ".10"
        x1, y1 = _polar(cx, cy, r1, deg)
        x2, y2 = _polar(cx, cy, r2, deg)
        plate.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                     f'stroke="rgba(216,189,130,{op})" stroke-width=".6"/>')
    plate.append('</g>')
    o.append("".join(plate))

    # 外环：二十四山
    out = ['<g class="w-outer">']
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{R_LAB + 36}" fill="none" '
               f'stroke="rgba(255,255,255,.075)" stroke-width=".8"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{R_MID}" fill="none" '
               f'stroke="rgba(255,255,255,.075)" stroke-width=".8"/>')
    for m in mountains():
        a = m["deg"] + ROT
        x1, y1 = _polar(cx, cy, R_MID, a)
        x2, y2 = _polar(cx, cy, R_LAB + 36, a)
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                   f'stroke="rgba(255,255,255,.055)" stroke-width=".7"/>')
        hit = m["st"] != "none"
        col = "rgba(216,189,130,.96)" if hit else "rgba(255,255,255,.52)"
        wgt = ' font-weight="600"' if hit else ""
        fs = 15 if hit else 14
        out.append(f'<g transform="rotate({a:.2f} {cx} {cy})">'
                   f'<text x="{cx}" y="{cy - R_LAB + 5:.1f}" text-anchor="middle" '
                   f'font-family="Songti SC,serif" font-size="{fs}" fill="{col}"{wgt}>'
                   f'{m["name"]}</text></g>')
    out.append('</g>')
    o.append("".join(out))

    # 内环：八卦（静止，方位不可转）
    gua = ['<g class="w-gua">']
    gua.append(f'<circle cx="{cx}" cy="{cy}" r="{R_MID - 4}" fill="none" '
               f'stroke="rgba(255,255,255,.07)" stroke-width=".8"/>')
    gua.append(f'<circle cx="{cx}" cy="{cy}" r="{R_IN}" fill="none" '
               f'stroke="rgba(255,255,255,.07)" stroke-width=".8"/>')
    for gi, g in enumerate(ALL_GUA):
        a = gi * 45 - 22.5 + ROT
        d = _sector(cx, cy, R_IN, R_MID - 4, a, a + 45)
        gua.append(f'<path d="{d}" fill="none" stroke="rgba(255,255,255,.075)" '
                   f'stroke-width=".7"/>')
        ga = a + 22.5
        gx, gy = _polar(cx, cy, (R_IN + R_MID) / 2 + 6, ga)
        col = "rgba(216,189,130,.94)" if g["studied"] else "rgba(255,255,255,.48)"
        gua.append(f'<g transform="rotate({ga:.2f} {cx} {cy})">'
                   f'<text x="{cx}" y="{cy - ((R_IN + R_MID) / 2 + 6):.1f}" '
                   f'text-anchor="middle" font-family="Songti SC,serif" '
                   f'font-size="23" fill="{col}">{g["g"]}</text></g>')
    gua.append('</g>')
    o.append("".join(gua))

    # 内芯：两圈细环 + 十字准线
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R_IN - 14}" fill="none" '
             f'stroke="rgba(255,255,255,.05)" stroke-width=".7"/>')
    for x1, y1, x2, y2 in ((cx - 240, cy, cx - 96, cy), (cx + 96, cy, cx + 240, cy),
                           (cx, cy - 240, cx, cy - 96), (cx, cy + 96, cx, cy + 240)):
        o.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
                 f'stroke="rgba(255,255,255,.055)" stroke-width=".7"/>')

    # 中心光核：铜金脉冲。不透明度压得很低，别把正中那段宣言盖住。
    o.append(f'<g class="w-core">'
             f'<circle cx="{cx}" cy="{cy}" r="72" fill="url(#hw-core)"/>'
             f'<circle cx="{cx}" cy="{cy}" r="30" fill="none" '
             'stroke="rgba(216,189,130,.22)" stroke-width="1"/>'
             f'<circle cx="{cx}" cy="{cy}" r="48" fill="none" '
             'stroke="rgba(216,189,130,.13)" stroke-width=".8" stroke-dasharray="2 8"/>'
             f'<circle cx="{cx}" cy="{cy}" r="7" fill="none" '
             'stroke="rgba(240,217,166,.55)" stroke-width="1.2"/>'
             f'<circle cx="{cx}" cy="{cy}" r="3" fill="#f0d9a6" filter="url(#hw-soft)"/>'
             f'<circle cx="{cx}" cy="{cy}" r="1.6" fill="#fff4d8"/>'
             '</g>')

    # 内层青色光弧：与外层金色游标反向、慢一档。作用是让任一时刻盘上
    # 都有一道光在走（外层转到上下会被首屏裁掉），也把内外两层的反向
    # 转动显出来。亮度只取外层一半，不做第二主角。
    r2, c2 = R_MID - 4, 250.0
    inner = ['<g class="w-comet-2">']
    inner.append(f'<path d="{_arc(cx, cy, r2, c2 - 52, c2 + 1)}" fill="none" '
                 'stroke="rgba(90,178,198,.20)" stroke-width="8" '
                 'stroke-linecap="round" filter="url(#hw-soft-lg)"/>')
    for i in range(8):
        a0 = c2 - 48 + i * 6
        a1 = a0 + 6.3
        t = (i + 1) / 8
        op = 0.03 + 0.46 * t ** 2
        w = 0.8 + 1.6 * t ** 2
        inner.append(f'<path d="{_arc(cx, cy, r2, a0, a1)}" fill="none" '
                     f'stroke="rgba(140,208,224,{op:.3f})" stroke-width="{w:.2f}" '
                     'stroke-linecap="round"/>')
    ix, iy = _polar(cx, cy, r2, c2 + 1)
    inner.append(f'<circle cx="{ix:.1f}" cy="{iy:.1f}" r="5" '
                 'fill="rgba(140,208,224,.45)" filter="url(#hw-soft)"/>')
    inner.append(f'<circle cx="{ix:.1f}" cy="{iy:.1f}" r="1.8" fill="#cdeef5"/>')
    inner.append('</g>')
    o.append("".join(inner))

    # 彗尾游标：绕最外环跑的一道渐隐光弧，是"盘在转"最直观的线索。
    # 18s 一圈，比刻度环快得多，但只是一段细光，不抢文字。
    # ⚠️ 亮头起点必须在右侧（100°）：盘比首屏高，正上方那段被 hero 的
    # overflow:hidden 裁掉，若从 0° 起转，刚打开页面根本看不见游标。
    c0 = 100.0
    comet = ['<g class="w-comet">']
    comet.append(f'<path d="{_arc(cx, cy, R_OUT + 7, c0 - 45, c0 + 1)}" fill="none" '
                 'stroke="rgba(216,189,130,.34)" stroke-width="10" '
                 'stroke-linecap="round" filter="url(#hw-soft-lg)"/>')
    for i in range(8):
        a0 = c0 - 41 + i * 5
        a1 = a0 + 5.3
        t = (i + 1) / 8
        op = 0.05 + 0.85 * t ** 2.1
        w = 1.0 + 2.6 * t ** 2
        comet.append(f'<path d="{_arc(cx, cy, R_OUT + 7, a0, a1)}" fill="none" '
                     f'stroke="rgba(240,217,166,{op:.3f})" stroke-width="{w:.2f}" '
                     'stroke-linecap="round"/>')
    hx, hy = _polar(cx, cy, R_OUT + 7, c0 + 1)
    comet.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="7" '
                 'fill="rgba(240,217,166,.62)" filter="url(#hw-soft)"/>')
    comet.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="2.6" fill="#fff4d8"/>')
    comet.append('</g>')
    o.append("".join(comet))
    o.append("</svg>")
    return "".join(o)


def _map_side():
    ms = mountains()
    taught = [m["name"] for m in ms if m["st"] == "taught"]
    full_names = "　".join(m["name"] for m in ms if m["st"] == "full")
    n_none = sum(1 for m in ms if m["st"] == "none")
    items = ['<li><span class="sw full"></span><div><b>已成篇</b>'
             f'<em>{full_names}</em><p>正文写全，图上可点，进正文。</p></div></li>']
    # taught 为空时不要摆一个空图例（曾经出现「已开讲」后面空一片的尴尬）
    if taught:
        items.append(
            '<li><span class="sw taught"></span><div><b>已开讲</b>'
            f'<em>{"　".join(taught)}</em><p>课上讲到了，正文页还在补。</p></div></li>')
    items.append(
        '<li><span class="sw none"></span><div><b>未开讲</b>'
        f'<em>其余 {n_none} 山</em><p>这一轮课没讲到，图上留位。</p></div></li>')
    return (
        '<h3>这张图怎么看</h3>'
        '<ul class="lg">' + "".join(items) + '</ul>'
        '<div class="map-note">'
        '<p><b>卦和山不是两套东西。</b>卦管一段四十五度的格局，山是这段格局里十五度的落点。'
        '说「坎卦」，讲的是水与肾的总体倾向；落到「壬山」，才说得上财商、说得出应期。</p>'
        '<p>下面四种读法指向同一份内容：按卦读，是把三山放在一起看关系与分工；'
        '按山读，是带着一座山的问题直接找答案；按导图读先看骨架，按经文读回到原句两栏对读。</p>'
        '</div>'
    )


# ---------- 四种读法 ----------

def _by_gua(slan):
    cards = []
    for g in ALL_GUA:
        sz = g["sz"]
        rows = []
        for i in range(3):
            name = sz[i]
            if g["shan"]:
                label, st = g["shan"][i][1], g["shan"][i][2]
            else:
                label, st = "", "none"
            if st == "full" and slan.get(name):
                rows.append(f'<a class="row full" href="{slan[name]}.html">'
                            f'<b>{name}</b><span>{label}</span><i>已成篇</i></a>')
            else:
                rows.append(f'<span class="row {st}"><b>{name}</b>'
                            f'<span>{label}</span>'
                            f'<i>{STAT_LABEL[st]}</i></span>')
        if g["studied"]:
            done = bool(g["shan"]) and all(s[2] == "full" for s in g["shan"])
            tag = ('<span class="g8-tag on">已成篇</span>' if done
                   else '<span class="g8-tag on">已开讲</span>')
        else:
            tag = '<span class="g8-tag">未开讲</span>'
        cards.append(
            f'<div class="g8{" studied" if g["studied"] else ""}" '
            f'style="--gc:{g["color"]}">'
            f'<div class="g8-h"><span class="g8-c">{g["g"]}</span>'
            f'<div class="g8-m"><b>{g["g"]}卦</b>'
            f'<em>{g["fang"]} · {g["no"]} · {g["el"]}</em></div>'
            f'{tag}</div>'
            f'<p class="g8-n">{g["note"]}</p>'
            f'<div class="g8-l">{"".join(rows)}</div></div>')
    return '<div class="g8-grid">' + "".join(cards) + "</div>"


def _by_shan(slan):
    cols = []
    for g in ALL_GUA:
        rows = []
        for i in range(3):
            name = g["sz"][i]
            label, st = (g["shan"][i][1], g["shan"][i][2]) if g["shan"] else ("", "none")
            tip = name + "山" + ("　" + label if label else "")
            inner = f'<b>{name}</b><i>{STAT_LABEL[st]}</i>'
            if st == "full" and slan.get(name):
                rows.append(f'<a class="mc full" href="{slan[name]}.html" title="{tip}">{inner}</a>')
            else:
                rows.append(f'<span class="mc {st}" title="{tip}">{inner}</span>')
        cols.append(
            f'<div class="m24-col{" studied" if g["studied"] else ""}" style="--gc:{g["color"]}">'
            f'<div class="m24-h"><b>{g["g"]}</b><em>{g["sz"]}</em></div>'
            + "".join(rows) + '</div>')
    ms = mountains()
    n_full = sum(1 for m in ms if m["st"] == "full")
    n_taught = sum(1 for m in ms if m["st"] == "taught")
    n_none = sum(1 for m in ms if m["st"] == "none")
    stat = [f'<span><i class="sw full"></i>已成篇 {n_full} 山</span>']
    if n_taught:
        stat.append(f'<span><i class="sw taught"></i>已开讲 {n_taught} 山</span>')
    stat.append(f'<span><i class="sw none"></i>未开讲 {n_none} 山</span>')
    legend = ('<div class="m24-foot">' + "".join(stat) +
              '<span class="m24-tip">一列一卦，自上而下为前山、中山、后山；'
              '卦名与山名同字的（艮、巽、坤、乾）指的是那一山，不是整卦；'
              '列序从坎起按课程排，不是盘面方位。</span>'
              '</div>')
    return '<div class="m24">' + "".join(cols) + "</div>" + legend


# 四种读法 · 后两种（Ⅳ 导图 / Ⅴ 经文）共用一套入口卡。
# 条目从 build_minds() / build_jingwen() 的返回值来，日后加一卦自动多一张，
# 不在模板里写死页名。

def _gua_color(gua, fallback):
    return next((g["color"] for g in ALL_GUA if g["g"] == gua), fallback)


def _way_card(no, title, desc, href, go, color):
    return (
        f'<a class="way" style="--wc:{color}" href="{href}">'
        f'<span class="n">{no}</span>'
        f'<b>{html.escape(title)}</b>'
        f'<span class="d">{desc}</span>'
        f'<span class="go">{go}'
        '<svg width="13" height="13" viewBox="0 0 16 16" fill="none">'
        '<path d="M3 8h9M8.5 4.5 12 8l-3.5 3.5" stroke="currentColor" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg></span></a>'
    )


def _by_mind(mind_pages):
    cards = [
        _way_card(f'Ⅳ-{m["order"]:02d}', m["title"],
                  f'{m["nodes"]} 个节点　·　先看这一卦的骨架与层级',
                  m["slug"] + ".html", "看这张导图",
                  _gua_color(m.get("gua", ""), "#3f6b7a"))
        for m in mind_pages
    ]
    cards.append(_way_card(
        "Ⅳ 线", "导图线 · 全部",
        "一卦一图，逐层展开；图下附本卦经文，与正文同一份源",
        "section-Ⅳ.html", "进入导图线", "#3f6b7a"))
    return ('<div class="ways-grid">' + "".join(cards) + '</div>'
            + '<p class="ways-foot">导图只给骨架与层级，细目仍回 Ⅱ 卦山线。'
              '先立住一卦三山的分工，再带着问题回到正文。</p>')


def _by_jw(jw_pages, pages):
    cards = [
        _way_card(f'Ⅴ-{j["order"]:02d}', j["title"],
                  f'{html.escape(j["lead"])}<br>卦体加三山，左右两栏并排对读',
                  j["slug"] + ".html", "对读这一卦",
                  _gua_color(j.get("gua", ""), "#5c4a72"))
        for j in jw_pages
    ]
    cards.append(_way_card(
        "Ⅴ 线", "经文线 · 全部",
        "全站经文集中在这里：一卦一页，四篇并排；没有的留 〔待补〕",
        "section-Ⅴ.html", "进入经文线", "#5c4a72"))
    total = next((p["slug"] for p in pages
                  if p["section"] == "Ⅲ-作业线" and "经文总表" in p["title"]), None)
    more = (f'另见 <a href="{total}.html">Ⅲ 作业线《经文总表》</a>，按卦通读一整份。'
            if total else "")
    return ('<div class="ways-grid">' + "".join(cards) + '</div>'
            + '<p class="ways-foot">左栏「我的经文」＝个人自编，右栏「老师经文」＝老师的版本；'
              '老师没有给的一律留 〔待补〕，不代写。' + more + '</p>')


def _stats(pages, mind_pages):
    n_full = sum(1 for m in mountains() if m["st"] == "full")
    items = [(24, "山 · 全图"), (8, "宫 · 分卦"),
             (n_full, "山 · 已成篇"), (len(pages), "篇 · 正文")]
    return "".join(f'<div class="st"><b>{n}</b><em>{lab}</em></div>' for n, lab in items)


def _parts(pages, mind_pages, jw_pages):
    meta = {
        "Ⅰ": ("按课次，一课不落",
               "老师每节课不只讲山，理法、技法、案例、答疑都在这里，按讲课顺序记。",
               ["理法与砂水本质", "技法与做局", "案例复盘与答疑"], "篇"),
        "Ⅱ": ("一山一页，七段讲透",
 "每山固定七段：山性、见水、见砂、形煞叠加、技法布局、经文、自查与理解。",
 ["每山一句论断", "三版经文对照", "我的经文与老师经文两栏"], "篇"),
        "Ⅲ": ("只引用，不重复",
               "正文里已讲过的只给锚点。这里只写老师批语、未做题目拆解、题目到章节的映射表。",
               ["老师批语汇总", "未做题面拆解", "题目映射表"], "篇"),
        "Ⅳ": ("一卦一张骨架图",
               "把一卦三山的层级收成一张图：先看主干，再逐层展开。与正文同一套内容，不是另一份材料。",
               ["逐层展开的节点", "与卦山线一一对应", "图下附本卦经文"], "张"),
        "Ⅴ": ("一卦一页，两栏对读",
               "全站经文集中在这里：一卦一页，每篇左边我的、右边老师的，并排比。空着的框先留着。",
               ["卦体加三山逐页排开", "我的与老师并排对照", "全站只此一份，不另抄一遍"], "页"),
        "Ⅵ": ("一山一页，四格横查",
               "每个山单开一页，兼山、对宫、飘转、深挖四格摊开；同卦三山并排，按山横查最省事。",
               ["兼山与对宫砂水分列", "飘转只记站位", "深挖只记落点"], "篇"),
    }
    cards = []
    for d, num, short, desc, color in SECTIONS:
        if num == "附":
            continue
        if d == VIS_SECTION:
            # Ⅶ 是视图不是内容线，不占「六条线怎么分」的卡片；入口在读法说明与导航里
            continue
        if d == TOOL_SECTION:
            # Ⅷ 是独立工具，不占正文线卡片；从顶栏／抽屉的工具线入口进。
            continue
        if d == MIND_SECTION:
            cnt, unit = len(mind_pages), "张"
        elif d == JINGWEN_SECTION:
            cnt, unit = len(jw_pages), "页"
        else:
            cnt, unit = len([p for p in pages if p["section"] == d]), "篇"
        title, text, bullets, unit = meta.get(num, (short, desc, [], unit))
        lis = "".join(f"<li>{b}</li>" for b in bullets)
        cards.append(
            f'<a class="part" href="section-{num}.html">'
            f'<div class="rnum">{num}</div>'
            f'<h3>{title}</h3>'
            f'<p class="desc">{text}</p>'
            f'<ul>{lis}</ul>'
            f'<span class="go">{(str(cnt) + " " + unit) if cnt else "待整理"}　进入'
            f'<svg width="14" height="14" viewBox="0 0 16 16" fill="none">'
            f'<path d="M3 8h9M8.5 4.5 12 8l-3.5 3.5" stroke="currentColor" stroke-width="1.6" '
            f'stroke-linecap="round" stroke-linejoin="round"/></svg></span></a>'
        )
    return "".join(cards)


def _recent(pages, mind_pages, jw_pages):
    """六条线轮流取样，避免首页只出现课程线。"""
    if not pages:
        return '<div class="empty-note">还没有正文。</div>'
    groups = {}
    for p in pages:
        groups.setdefault(p["section"], []).append(p)
    # Ⅳ 导图线不走 collect_pages()，单独补一组，首页才能看到它
    if mind_pages:
        groups[MIND_SECTION] = [
            {"slug": m["slug"], "title": m["title"], "num": "Ⅳ",
             "order": m["order"], "unit": "张"} for m in mind_pages
        ]
    # Ⅴ 经文线同理：页子从 Ⅴ-经文线/ 来，也不走 collect_pages()
    if jw_pages:
        groups[JINGWEN_SECTION] = [
            {"slug": j["slug"], "title": j["title"], "num": "Ⅴ",
             "order": j["order"], "unit": "页"} for j in jw_pages
        ]
    picked, i = [], 0
    while len(picked) < 6 and any(len(v) > i for v in groups.values()):
        for d, num, short, desc, color in SECTIONS:
            if num == "附":
                continue          # 附录不是一条线，不进「成篇内容」轮换
            v = groups.get(d, [])
            if len(v) > i:
                picked.append(v[i])
                if len(picked) == 6:
                    break
        i += 1
    rows = []
    for p in picked:
        rows.append(
            f'<a href="{p["slug"]}.html">'
            f'<span class="k">{p["num"]} 线</span>'
            f'<span class="t">{html.escape(p["title"])}</span>'
            # 标题与「第几篇」之间拉一条引导线，宽屏下才不会在中间空一大段
            f'<span class="lead" aria-hidden="true"></span>'
            f'<span class="d">第 {p["order"]:02d} {p.get("unit", "篇")}</span></a>'
        )
    return "".join(rows)


def _seal():
    """朱砂方印。纯 SVG 画方框与印文，不依赖字体图标，不会出现豆腐块。"""
    return ('<svg viewBox="0 0 64 64" aria-hidden="true">'
            '<rect x="1.5" y="1.5" width="61" height="61" rx="5" '
            'fill="#a3543a" stroke="#8d452e" stroke-width="1.5"/>'
            '<rect x="6.5" y="6.5" width="51" height="51" rx="3" fill="none" '
            'stroke="rgba(255,246,238,.62)" stroke-width="1.2"/>'
            '<text x="32" y="28" text-anchor="middle" fill="#fff6ee" '
            'font-family="Songti SC,serif" font-size="20" font-weight="600">金鎖</text>'
            '<text x="32" y="50" text-anchor="middle" fill="#fff6ee" '
            'font-family="Songti SC,serif" font-size="20" font-weight="600">玉關</text>'
            '</svg>')


# ---------- 首页「今日一读」：日期定山，山带一联经文 ----------
# 一天一山，山名、类象、一联经文随日期换。所有数据构建时从 Ⅴ-经文线/ 与
# SHAN_IMAGE 读出，页面里另存一份精简 JSON，浏览器按当天日期换——
# 同一天谁打开都是同一座山；「换一山」只在本地往后翻，不改日序。
# 原句不写死在模板里：经文只有一个源，改了 source 首页自动跟随。

_CN_DIGIT = "〇一二三四五六七八九十"


def _cn_num(n):
    if n <= 10:
        return _CN_DIGIT[n]
    if n < 20:
        return "十" + _CN_DIGIT[n - 10]
    return _CN_DIGIT[n // 10] + "十" + (_CN_DIGIT[n % 10] if n % 10 else "")


def _cn_date(d):
    return f"{_cn_num(d.month)}月{_cn_num(d.day)}日"


def _jw_first_pair(md, key):
    """取一篇经文里「我的经文」下见砂、见水各自的第一联（两句）。"""
    out, cur, in_mine = {"见砂": [], "见水": []}, None, False
    for raw in md.split("\n"):
        s = raw.strip()
        if s.startswith("#"):
            in_mine = s.lstrip("#").strip() == "我的经文"
            cur = None
            continue
        if not in_mine:
            continue
        if s.startswith("**") and s.strip("*") in ("见砂", "见水"):
            cur = s.strip("*")
            continue
        if cur and s.startswith(">"):
            out[cur].append(s.lstrip(">").strip())
    for k, v in out.items():
        if len(v) < 2:
            raise RuntimeError(f"今日一读：{key} 的{k}取不到一联")
    return out


def _ii_anchor(slug, shan):
    """Ⅱ 页里那座山的节锚点。页面此时已生成，直接读，不猜去重规则。"""
    path = os.path.join(OUT_DIR, slug + ".html")
    if not os.path.exists(path):
        return ""
    s = open(path, encoding="utf-8").read()
    for m in re.finditer(r'<h2 class="chap" id="([^"]+)">([^<]*)', s):
        if m.group(2).startswith(shan + "山"):
            return "#" + m.group(1)
    return ""


def _daily_pool(slan, jw_pages):
    """今日一读的候选池：已讲、有 Ⅱ 页、Ⅴ 里有我的经文的山。"""
    jw_slug = {j["gua"]: j["slug"] for j in jw_pages}
    JW = jingwen_by_key()
    pool = []
    for m in mountains():
        s = m["name"]
        if m["st"] != "full" or s not in slan:
            continue
        key = s + "山"
        if key not in JW:
            continue          # Ⅴ 还没这篇（兑卦三山待自编），补上后自动进池
        gua, md = JW[key]
        pair = _jw_first_pair(md, key)
        jp = jw_slug.get(gua)
        pool.append({
            "s": s, "n": gua,
            "k": SHAN_IMAGE[s][0], "d": SHAN_IMAGE[s][1],
            "ii": slan[s] + ".html" + _ii_anchor(slan[s], s),
            "jw": (f"{jp}.html#jw-{gua}-{jingwen_seq(key)}-{key}"
                   if jp else "section-Ⅴ.html"),
            "a": pair["见砂"][:2], "w": pair["见水"][:2],
        })
    return pool


def _daily_read(slan, jw_pages):
    """首页「今日一读」展示带：竖排一联、右侧类象与两个去处。"""
    pool = _daily_pool(slan, jw_pages)
    first = f'{jw_pages[0]["slug"]}.html' if jw_pages else "section-Ⅴ.html"
    if not pool:
        return ('<div class="leaf-in">'
                '<div class="leaf-side">'
                '<span class="leaf-kicker">今日一读</span>'
                '<span class="leaf-side-sub">一山一联　·　原句不改</span>'
                '</div>'
                '<div class="leaf-verse"></div>'
                '<div class="leaf-note">'
                '<p>经文逐日轮换，先看全篇。</p>'
                f'<a href="{first}">进入经文线　→</a>'
                '</div></div>')
    today = datetime.date.today()
    day = (today - datetime.date(1970, 1, 1)).days
    it = pool[day % len(pool)]
    kind = "w" if day % 2 else "a"
    pair = it[kind]
    label = "见水" if kind == "w" else "见砂"
    esc = html.escape
    data = json.dumps(pool, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (
        '<div class="leaf-in">'
        '<div class="leaf-side">'
        '<span class="leaf-kicker">今日一读</span>'
        '<span class="leaf-side-sub">一山一联　·　原句不改</span>'
        '</div>'
        f'<div class="leaf-verse"><p id="leafL1">{esc(pair[0])}</p>'
        f'<p id="leafL2">{esc(pair[1])}</p></div>'
        '<div class="leaf-note">'
        f'<span class="leaf-day" id="leafDay">{_cn_date(today)}　·　今日</span>'
        f'<span class="leaf-shan" id="leafShan">{esc(it["n"])}卦 · {esc(it["s"])}山</span>'
        f'<span class="leaf-tag" id="leafTag">Ⅴ 经文线　·　{label}</span>'
        f'<p id="leafDetail">{esc(it["d"])}</p>'
        '<div class="leaf-links">'
        f'<a id="leafIi" href="{it["ii"]}">读这一山　→</a>'
        f'<a id="leafJw" href="{it["jw"]}">对读全篇　→</a>'
        '</div>'
        '<button class="leaf-next" id="leafNext" type="button" '
        'title="今日一读由日期定，也可以自己往后翻">换一山</button>'
        f'<span class="seal">{_seal()}</span>'
        '</div>'
        '</div>'
        f'<script type="application/json" id="dailyPool">{data}</script>'
    )


def build_index(pages, mind_pages, jw_pages):
    first_slug = pages[0]["slug"] if pages else "index"
    slan = shan_slug_map(pages)
    page = fill(tpl("index.html"),
                nav=build_nav(""),
                stats=_stats(pages, mind_pages),
                parts=_parts(pages, mind_pages, jw_pages),
                compass=_compass(slan),
                hero_wheel=_hero_wheel(),
                map_side=_map_side(),
                bygua=_by_gua(slan),
                byshan=_by_shan(slan),
                bymind=_by_mind(mind_pages),
                byjw=_by_jw(jw_pages, pages),
                recent=_recent(pages, mind_pages, jw_pages),
                verse_leaf=_daily_read(slan, jw_pages),
                seal=_seal(),
                first_link=f"{first_slug}.html",
                foot_sections=foot_sections(),
                page_count=len(pages),
                mind_count=len(mind_pages),
                drawer=build_drawer("__home__",
                                    '<p class="side-title">本 页</p><ul class="d-sub">'
                                    '<li><a href="#shan"><span class="n">图</span>'
                                    '<span>二十四山全图</span></a></li>'
                                    '<li><a href="#read"><span class="n">读</span>'
                                    '<span>四种读法</span></a></li>'
                                    '<li><a href="#lines"><span class="n">体</span>'
                                    '<span>六条线怎么分</span></a></li></ul>'),
                )
    open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8").write(page)

    # ---- 给 style.css 的引用打内容哈希 ----
    # GitHub Pages 的 CDN 会把 style.css 缓存十几分钟，改了样式用户刷新还是旧版，
    # 看上去像"没生效"。用 css 内容的 md5 做查询串：样式一变地址就变，
    # 浏览器当新文件拿，一次构建即可生效，不用等缓存过期。
    # 正则允许已有 ?v=xxx，所以重复构建是幂等的。
    css_file = os.path.join(OUT_DIR, "style.css")
    if os.path.exists(css_file):
        ver = hashlib.md5(open(css_file, "rb").read()).hexdigest()[:8]
        pat = re.compile(r'href="style\.css(?:\?v=[0-9a-f]+)?"')
        for fn in glob.glob(os.path.join(OUT_DIR, "*.html")):
            with open(fn, encoding="utf-8") as fh:
                src = fh.read()
            out = pat.sub(f'href="style.css?v={ver}"', src)
            if out != src:
                with open(fn, "w", encoding="utf-8") as fh:
                    fh.write(out)



if __name__ == "__main__":
    t0 = time.time()
    build()
    print(f"耗时 {time.time()-t0:.1f}s")
