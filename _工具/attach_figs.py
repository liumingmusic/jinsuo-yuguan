# -*- coding: utf-8 -*-
"""把 md 里的 `![图 X-Y｜标题](fig:X-Y)` + 紧随的「绘制要点」整段，换成真图。

用法：python3 _工具/attach_figs.py <md> <线号> <页序> <图号...>
例：  python3 _工具/attach_figs.py "Ⅰ-课程线/02 第2讲 宏观大局和砂水.md" 1 02 2-1 2-2
"""
import re
import sys

path, line, page = sys.argv[1], sys.argv[2], sys.argv[3]
figs = sys.argv[4:]
s = open(path, encoding="utf-8").read()
for fig in figs:
    pat = re.compile(r"!\[([^\]]+)\]\(fig:" + re.escape(fig) + r"\)\n(绘制要点：[^\n]*\n?)")
    s, n = pat.subn(lambda m: f"![{m.group(1)}](图片/fig-{line}-{page}-{fig}.svg)\n", s)
    print(("OK  " if n else "MISS"), fig, n)
open(path, "w", encoding="utf-8").write(s)
