#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py — 把根目录六条线下的 Markdown 渲染成静态站点（本地双击可看，也能直接推 GitHub Pages）。

设计原则：
  1. 内容只有一份，就是 Markdown；本脚本只做渲染，绝不反向写回内容。
  2. 零运行时依赖：正文在构建时预渲染成 HTML，不靠 fetch、不靠 CDN。
  3. 脑图用 markmap（开源通用插件）在浏览器里渲染，库文件已内置 `站点/资源/vendor/`。
  4. 同一份 md 同时供 md2mind.py 导出 .xmind / .mm / .opml，三者不会走样。

用法：
  python3 _工具/build.py             # 构建到 站点/
  python3 _工具/build.py --serve     # 构建后起本地服务（默认不用，双击也能看）
"""

import os, re, sys, json, math, shutil, html, glob, time, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = ROOT  # 六条线平铺在根目录；目录名见 SECTIONS，collect_pages 按名取子目录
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
# Ⅶ 可视化线：不是第六份讲义，而是一张可交互的八卦罗盘。
# 先后天八卦切换、洛书/先天数、阴阳、方位、象意、二十四山、节气与卦爻辞，
# 集中在一页里查阅；站内入口从各页 slug 派生，正文仍只在原线里。
VIS_SECTION = "Ⅶ-可视化线"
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

# 六条线的元信息：目录名 -> (编号, 标题, 短名, 主色)
# Ⅵ 追加在 Ⅴ 之后、附录之前：现有五线的 num/slug/锚点一律不变。
# 顺序即导航顺序：Ⅰ 课程线 → Ⅱ 卦山线 → Ⅲ 作业线 → Ⅳ 导图线 → Ⅴ 经文线 → 附录
SECTIONS = [
    ("Ⅰ-课程线", "Ⅰ", "课程线", "理法 · 技法 · 案例", "#2c6a7c"),
    ("Ⅱ-卦山线", "Ⅱ", "卦山线", "坎 · 坤 · 震 · 巽 · 乾 · 兑 十八山", "#8a6a3a"),
    ("Ⅲ-作业线", "Ⅲ", "作业线", "回答原文 · 老师解答", "#7a4a52"),
    (MIND_SECTION, "Ⅳ", "导图线", "骨架 · 脉络 · 一卦一图", "#3f6b7a"),
    (JINGWEN_SECTION, "Ⅴ", "经文线", "我的经文 · 老师经文", "#5c4a72"),
    ("Ⅵ-技法线", "Ⅵ", "技法线", "兼山 · 对宫 · 飘转 · 深挖", "#8d5b34"),
    (VIS_SECTION, "Ⅶ", "可视化线", "先天后天 · 一卦全象", "#4a6b8a"),
    ("附录", "附", "附录", "技法 · 术语 · 速查", "#5a6068"),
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
        m1 = re.match(r"^# ([壬子癸未坤申甲卯乙辰巽巳戌乾亥])山", ln)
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


def _step_card(title, meta, labels, values, links, color, note="", owner="", owners=None):
    return {
        "title": title, "meta": meta,
        "fields": [[labels[i], values[i] if i < len(values) else ""] for i in range(len(labels))],
        "links": links, "tone": color, "note": note,
        "owner": owner, "owners": owners or [],
    }


def build_vis_index(pages, mind_pages, jw_pages):
    """Ⅶ 可视化线落地页：一张先后天八卦罗盘，点卦或山看全象。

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
            n + "山", "15山 · 类象",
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
            n + "山", "15山 · 砂水",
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
                pair, "兼山 · 7组",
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
                pair, "15山 · 对宫",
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
                name + "山 · " + head.split("：", 1)[-1].strip(), "15山 · 飘转",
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
                name + "山 · " + head.split("：", 1)[-1].strip(), "13山 · 深挖",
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
        {"id": "image", "no": "03", "name": "类象性情", "unit": "15山 · 一山一卡",
         "desc": "一山像什么、落在人身上是什么。", "cards": l3},
        {"id": "shanshui", "no": "04", "name": "砂水断法", "unit": "15山 · 一山一卡",
         "desc": "见水、见砂、形煞、布局，四格同看。", "cards": l4},
        {"id": "xiantian", "no": "05", "name": "先后天贯通", "unit": "8卦 · 一卦一卡",
         "desc": "先天为体、后天为用，一卦看清两套位。", "cards": l5},
        {"id": "jianshan", "no": "06", "name": "兼山边界", "unit": "7组 · 一组一卡",
         "desc": "跨卦、一喜一恶、相邻，三条齐了才判兼山。", "cards": l6},
        {"id": "duigong", "no": "07", "name": "对宫相催", "unit": "15山 · 一山一卡",
         "desc": "对宫只增强、不调整；先本宫验准，再看对宫推到哪边。", "cards": l7},
        {"id": "piaozhuan", "no": "08", "name": "飘转布局", "unit": "15山 · 一山一卡",
         "desc": "用神卦、第二点、第三点，三点必须有关联。", "cards": l8},
        {"id": "shenwa", "no": "09", "name": "深挖与易错", "unit": "13山 · 一山一卡",
         "desc": "挖到先天卦，再看最容易翻车的地方。", "cards": l9},
    ]

    data = json.dumps({"guas": guas, "shans": shans, "layers": layers},
                      ensure_ascii=False).replace("</", "<\\/")
    return (
        '<div class="vis-sec">'
        '<div class="vis-toolbar" role="tablist" aria-label="可视化视图切换">'
        '<button type="button" class="view-btn on" data-view-btn="compass" role="tab" aria-selected="true">罗盘视图</button>'
        '<button type="button" class="view-btn" data-view-btn="steps" role="tab" aria-selected="false">递进视图 · 九层卡片</button>'
        '</div>'
        '<div class="vis-view is-on" data-view="compass">'
        '<p class="vis-lead">先天八卦与后天八卦同盘两层并置。'
        '由外到内每层只放一类内容：二十四山、节气、后天八卦、洛书数、先天八卦、先天数、后天位、先天位、类象、爻象。'
        '一圈一行、居中排布；点卦或点山，各圈同步高亮，下面随出详解。</p>'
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
        '</div>'
        '<div class="vis-view" data-view="steps" id="stepsView">'
        '<div class="step-intro">'
        '<span class="eyebrow">整 体 与 剥 茧</span>'
        '<h2>先看全盘，再挑一路剥进去</h2>'
        '<p>上方整体盘同时看见八卦与二十四山。点一个卦，按卦抽丝；点一座山，按山抽丝。也可以走原来的九层通览。剥开一层，上层就留在上方作茧壳，点壳回看。</p>'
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
        '<div class="peel-ov-wheel"><svg id="overviewCompass" viewBox="0 0 1080 1080" role="img" aria-label="整体盘：八卦与二十四山"></svg></div>'
        '<div class="peel-ov-side">'
        '<span class="eyebrow">整 体 盘</span>'
        '<h3 id="ovTitle">八卦与二十四山，同盘并见</h3>'
        '<p id="ovDesc">点盘上的卦，走卦的剥茧；点盘上的山，走山的剥茧。六卦已讲山可直接进入。</p>'
        '<div class="ov-picker" id="ovPicker"></div>'
        '</div></div>'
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


def build_nav(current=""):
    """顶栏导航：七条线 + 附录。"""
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
        '<p class="side-title">五 条 线</p>'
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
    """页脚导航：六条线 + 附录，与顶栏完全一致。"""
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
        print("找不到六条线目录，检查根目录结构")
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
                    foot_pos=f"本节共 {len(items)} 篇",
                    foot_sections=foot_sections(),
                    drawer=build_drawer(d, drawer_sub(items)),
                    )
        open(os.path.join(OUT_DIR, f"section-{num}.html"), "w", encoding="utf-8").write(page)

    # 首页
    build_index(pages, mind_pages, jw_pages)

    print(f"\n构建完成：{len(pages)} 页正文 + {len(mind_pages)} 张导图 -> {os.path.relpath(OUT_DIR, ROOT)}/")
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


def _verse_leaf(jw_pages):
    """首页「经文一叶」：从经文唯一源取壬山见砂第一联，一字不改。

    原句不写死在模板里——经文只有一个源，改了 source 首页自动跟随。
    这里是首页内的一屏展示带，不是新页面，也不复述整篇经文。
    """
    with open(os.path.join(JINGWEN_DIR, "壬山.md"), encoding="utf-8") as f:
        lines = [l.strip() for l in f]
    mine, in_mine = [], False
    for l in lines:
        if l.startswith("## "):
            in_mine = (l[3:].strip() == "我的经文")
            continue
        if in_mine and l.startswith("> "):
            mine.append(l[2:].strip())
    if len(mine) < 2:
        raise RuntimeError("经文一叶：壬山.md 里取不到两句经文")
    a, b = html.escape(mine[0]), html.escape(mine[1])
    first = f'{jw_pages[0]["slug"]}.html' if jw_pages else "section-Ⅴ.html"
    return (
        '<div class="leaf-in">'
        '<div class="leaf-side">'
        '<span class="leaf-kicker">经文一叶</span>'
        '<span class="leaf-side-sub">一山十五度　·　原句不改</span>'
        '</div>'
        f'<div class="leaf-verse"><p>{a}</p><p>{b}</p></div>'
        '<div class="leaf-note">'
        '<span class="leaf-tag">Ⅴ 经文线　·　壬山　·　见砂</span>'
        '<p>我的经文与老师经文两栏并排，一卦一页逐篇对读。</p>'
        f'<a href="{first}">读全篇　→</a>'
        f'<span class="seal">{_seal()}</span>'
        '</div>'
        '</div>'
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
                verse_leaf=_verse_leaf(jw_pages),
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
