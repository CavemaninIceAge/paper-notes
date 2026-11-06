#!/usr/bin/env python3
"""讲义片段自动检查（只用标准库，Python 3.8+）。

用法：
  python3 lint.py <项目目录>                  检查 src/order.txt 里的全部片段 + 全局检查（覆盖、跨章重复、SVG id 冲突）
  python3 lint.py <项目目录> ch3.html [...]   只查这几个片段（含这几章的覆盖与字数预算）
  加 --json 输出机器可读结果；加 --quiet 只打印错误。
退出码：有「错误」= 1，只有「提醒」或全过 = 0。

项目目录约定：
  src/sections/*.html   讲义片段
  src/order.txt         片段顺序（每行一个文件名，# 开头的行忽略）
  清单.md               必讲清单，每条一行：- [D1] 内容｜§2.1｜p3
  大纲.md               每章一个「## 」标题，标题里写文件名和「上限 N 字」；章内一行「清单：D1 E2 ...」；
                        不讲的条目写一行「不讲：[X5] 理由」
片段里用 <!-- cov: D1 E2 --> 标出讲到的清单条目（组装时会被删掉）。
"""
import json
import os
import re
import sys
from collections import defaultdict

# ---------- 阈值（按 A4 打印 10.5pt、一行约 40 个汉字定） ----------
PARA_WARN = 170        # 段落「字数」超过 → 提醒（约 4 行半）
PARA_ERR = 240         # 超过 → 错误（约 6 行）
SENT_WARN = 75         # 一句（到 。！？；）超过 → 提醒
SENT_ERR = 110         # 超过 → 错误
RUN_CHARS = 500        # 相邻纯文字段落（中间没有公式、框、列表、图表）总字数超过 → 提醒（约 12 行）
BUDGET_OVER = 1.10     # 超出大纲上限 10% → 错误
BUDGET_UNDER = 0.45    # 不到上限 45% → 提醒（可能讲得太薄或漏讲）
SHINGLE = 22           # 跨段 / 跨章出现同样的连续 22 个汉字 → 重复提醒

# 元叙述、套话：出现即错误
BANNED = [
    '本节将', '本章将', '本节我们', '本章我们', '下面我们', '接下来我们', '下面来看', '接下来看', '让我们',
    '综上所述', '总而言之', '总的来说', '总结一下', '值得注意的是', '值得一提的是', '需要注意的是', '需要指出的是',
    '不难发现', '不难看出', '显而易见', '众所周知', '毋庸置疑', '我们可以看到',
    '简而言之', '一言以蔽之', '至关重要', '起到了关键作用', '具有重要意义',
    '深入理解', '深入探讨', '全面理解', '希望读者', '读者可以', '相信你',
]
# AI 腔：一章里累计出现太多次就提醒
AI_TONE = ['换句话说', '换言之', '简单来说', '由此可见', '可以看到', '本质上', '核心在于', '关键在于', '真正的', '不仅', '而是', '无论', '从而', '进而', '旨在', '巧妙', '优雅', '强大',
           '显著', '有效地', '极大地', '彻底', '完美', '精髓', '画龙点睛', '一针见血']
AI_TONE_LIMIT = 12     # 每千字超过这么多次 → 提醒
# 出处、注释小字
SOURCE_PAT = re.compile(r'(课件第\s*\d+\s*页|如\s*PPT\s*所示|PPT\s*第|老师说|见论文第\s*\d+\s*页|论文第\s*\d+\s*页|原文第\s*\d+\s*页|参见第\s*\d+\s*页|\bp\.\s*\d+)')
SUMMARY_HEAD = re.compile(r'(小结|本节要点|要点回顾|本章总结|总结与回顾|本章回顾|知识回顾|来源|参考文献|参考资料|延伸阅读)')
NOTE_P = re.compile(r'^\s*[（(]?\s*(注|备注|说明|提示|Note)\s*[：:]')
EMOJI = re.compile('[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\u2B50\u2B06\u2194-\u21AA]')

ALLOWED_TAGS = {'h2', 'h3', 'h4', 'h5', 'p', 'ul', 'ol', 'li', 'strong', 'em', 'b', 'div', 'table', 'thead', 'tbody', 'tr',
                'th', 'td', 'figure', 'pre', 'code', 'span', 'br', 'sub', 'sup', 'a', 'section'}
ALLOWED_CLASSES = {'key', 'eg', 'warn', 'tbl', 'bt', 'c', 'nobr', 'sec'}
BOX_CLASSES = ('key', 'eg', 'warn')

HAN = re.compile(r'[\u4e00-\u9fff]')
ID_PAT = r'[A-Z]{1,3}\d+[a-z]?'


def line_of(text, pos):
    return text.count('\n', 0, pos) + 1


def strip_math(s):
    """去掉公式，返回 (文本, 行内公式个数)。"""
    s = re.sub(r'\$\$[\s\S]+?\$\$', ' ', s)
    s = re.sub(r'\\\[[\s\S]+?\\\]', ' ', s)
    n = len(re.findall(r'(?<!\\)\$[^$\n]+?(?<!\\)\$', s)) + len(re.findall(r'\\\([\s\S]+?\\\)', s))
    s = re.sub(r'(?<!\\)\$[^$\n]+?(?<!\\)\$', ' ', s)
    s = re.sub(r'\\\([\s\S]+?\\\)', ' ', s)
    return s, n


def plain(html):
    html = re.sub(r'<!--[\s\S]*?-->', '', html)
    html = re.sub(r'<(svg|pre|code|script|style)\b[\s\S]*?</\1>', ' ', html, flags=re.I)
    t, nmath = strip_math(html)
    t = re.sub(r'<[^>]+>', '', t)
    t = t.replace('&nbsp;', ' ').replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
    return t, nmath


def vis_len(text, nmath=0):
    """视觉字数：汉字 + 英文/数字词 + 每个行内公式算 2。"""
    return len(HAN.findall(text)) + len(re.findall(r'[A-Za-z0-9]+(?:[.\-][A-Za-z0-9]+)*', text)) + 2 * nmath


def han_count(html):
    t, _ = plain(html)
    return len(HAN.findall(t))


def snippet(t, n=28):
    t = re.sub(r'\s+', ' ', t).strip()
    return t[:n] + ('…' if len(t) > n else '')


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, file, line, rule, msg, text=''):
        self.items.append({'level': level, 'file': file, 'line': line, 'rule': rule, 'msg': msg, 'text': text})

    def err(self, *a, **k):
        self.add('错误', *a, **k)

    def warn(self, *a, **k):
        self.add('提醒', *a, **k)


# ---------- 读清单与大纲 ----------
def load_inventory(root):
    p = os.path.join(root, '清单.md')
    inv = {}
    if not os.path.exists(p):
        return None
    for ln in open(p, encoding='utf-8'):
        m = re.match(r'^\s*[-*]\s*\[(' + ID_PAT + r')\]\s*(.*)$', ln)
        if m:
            inv[m.group(1)] = m.group(2).strip()
    return inv


def load_outline(root):
    """返回 {文件名: {'budget': int|None, 'ids': [..], 'title': str}}, {不讲的 ID: 理由}"""
    p = os.path.join(root, '大纲.md')
    if not os.path.exists(p):
        return None, {}
    chapters, skipped, cur = {}, {}, None
    for ln in open(p, encoding='utf-8'):
        if ln.startswith('## '):
            fm = re.search(r'([\w.\-]+\.html)', ln)
            bm = re.search(r'上限\s*(\d+)\s*字', ln)
            cur = None
            if fm:
                cur = fm.group(1)
                chapters[cur] = {'budget': int(bm.group(1)) if bm else None, 'ids': [], 'title': ln[3:].strip()}
            continue
        s = ln.strip().lstrip('-* ').strip()
        if re.match(r'^不讲\s*[：:]', s):
            for i in re.findall(r'\[(' + ID_PAT + r')\]', s) or re.findall(ID_PAT, s):
                skipped[i] = s
            continue
        if cur and re.match(r'^(清单|覆盖)\s*[：:]', s):
            chapters[cur]['ids'] += re.findall(ID_PAT, s.split('：', 1)[-1].split(':', 1)[-1])
    return chapters, skipped


# ---------- 单个片段 ----------
def lint_fragment(name, html, rep, outline_ch=None, inventory=None):
    body = re.sub(r'<!--[\s\S]*?-->', lambda m: '\n' * m.group(0).count('\n'), html)  # 去注释但保留行号
    svg_free = re.sub(r'<svg\b[\s\S]*?</svg>', lambda m: '\n' * m.group(0).count('\n'), body, flags=re.I)

    # 标签与类名白名单（SVG 内部不查）
    for m in re.finditer(r'<([a-zA-Z][a-zA-Z0-9]*)\b([^>]*)>', svg_free):
        tag, attrs = m.group(1).lower(), m.group(2)
        ln = line_of(svg_free, m.start())
        if tag in ('h1',):
            rep.err(name, ln, '格式', '片段里不能有 h1（讲义总标题由组装脚本加）')
        elif tag in ('figcaption', 'small', 'caption'):
            rep.err(name, ln, '注释小字', f'<{tag}> 是注释小字，信息写进正文或删掉')
        elif tag in ('img', 'style', 'script', 'html', 'head', 'body', 'font', 'center', 'iframe'):
            rep.err(name, ln, '格式', f'不允许 <{tag}>')
        elif tag not in ALLOWED_TAGS:
            rep.warn(name, ln, '格式', f'不常用的标签 <{tag}>，确认组装模板有样式')
        if re.search(r'\sstyle\s*=', attrs):
            rep.err(name, ln, '格式', '不要写行内 style（SVG 内部除外）')
        cm = re.search(r'class\s*=\s*"([^"]*)"', attrs)
        if cm:
            for c in cm.group(1).split():
                if c not in ALLOWED_CLASSES:
                    lvl = rep.err if re.search(r'(caption|note|sub|lead|kicker|meta|tip|hint|aside|remark|small|muted|gray|grey)', c) else rep.warn
                    lvl(name, ln, '格式', f'类名 "{c}" 不在约定里（key/eg/warn/tbl/bt）')

    # 标题层级
    heads = [(int(m.group(1)), m.start(), re.sub(r'<[^>]+>', '', m.group(2))) for m in re.finditer(r'<h([1-6])\b[^>]*>([\s\S]*?)</h\1>', svg_free)]
    if not heads:
        rep.err(name, 1, '标题', '片段里没有标题')
    else:
        if heads[0][0] != 2:
            rep.err(name, line_of(svg_free, heads[0][1]), '标题', f'片段应以 <h2> 开头，现在第一个是 <h{heads[0][0]}>')
        for (a, _, _), (b, pos, t) in zip(heads, heads[1:]):
            if b > a + 1:
                rep.err(name, line_of(svg_free, pos), '标题', f'标题跳级：<h{a}> 后面直接 <h{b}>', snippet(t))
        for lvl, pos, t in heads:
            if SUMMARY_HEAD.search(t):
                rep.err(name, line_of(svg_free, pos), '多讲', '不写小结 / 要点回顾 / 来源 / 参考文献小节', snippet(t))
            if EMOJI.search(t):
                rep.err(name, line_of(svg_free, pos), '格式', '标题里有 emoji / 图标', snippet(t))

    # 标题下面紧跟的东西
    for m in re.finditer(r'<h([2-5])\b[^>]*>([\s\S]*?)</h\1>\s*(<p\b[^>]*>([\s\S]*?)</p>|\$\$|<div class="key")', svg_free):
        ln = line_of(svg_free, m.start())
        nxt = m.group(3)
        if nxt.startswith('$$') or nxt.startswith('<div class="key"'):
            rep.warn(name, ln, '认知顺序', '标题下面直接是公式 / 定义框：先用一两句话说这一节要解决什么问题', snippet(re.sub(r'<[^>]+>', '', m.group(2))))
        else:
            t, nm = plain(m.group(4))
            lead_in = svg_free[m.end():].lstrip().startswith(('$$', '<div', '<ul', '<ol', '<figure', '<table'))
            if nm == 0 and not lead_in and vis_len(t, nm) < 30 and not re.search(r'[。！？：，；、）)」]$', t.strip()):
                rep.err(name, ln, '注释小字', '标题下面一行短句像副标题 / 导语：并进正文或删掉', snippet(t))

    # 框：第一行要是 p.bt
    for m in re.finditer(r'<div class="(key|eg|warn)"[^>]*>\s*(<[^>]+>)', svg_free):
        if 'class="bt"' not in m.group(2):
            rep.warn(name, line_of(svg_free, m.start()), '格式', f'{m.group(1)} 框第一行应是 <p class="bt">框标题</p>')
    # 表格要包在 div.tbl 里
    for m in re.finditer(r'<table\b', svg_free):
        before = svg_free[max(0, m.start() - 80):m.start()]
        if 'class="tbl"' not in before:
            rep.warn(name, line_of(svg_free, m.start()), '格式', '表格外面要套 <div class="tbl">，不然窄屏会撑破')

    # 段落
    para_spans = []
    for m in re.finditer(r'<p\b([^>]*)>([\s\S]*?)</p>', svg_free):
        attrs, inner = m.group(1), m.group(2)
        ln = line_of(svg_free, m.start())
        para_spans.append((m.start(), m.end()))
        if 'class="bt"' in attrs:
            continue
        if '$$' in inner or '\\[' in inner:
            rep.err(name, ln, '公式', '独立公式 $$…$$ 不要包在 <p> 里（打印时会和文字挤在一起）')
        t, nm = plain(inner)
        L = vis_len(t, nm)
        if L > PARA_ERR:
            rep.err(name, ln, '段落过长', f'这一段约 {L} 字（上限 {PARA_ERR}）：按「一段只干一件事」拆开，或把步骤改成列表', snippet(t))
        elif L > PARA_WARN:
            rep.warn(name, ln, '段落过长', f'这一段约 {L} 字（建议 ≤ {PARA_WARN}）', snippet(t))
        if NOTE_P.match(t) or re.match(r'^\s*[（(][\s\S]*[)）]\s*$', t) or re.search(r'[（(]\s*(注|备注|说明)\s*[：:]', t):
            rep.err(name, ln, '注释小字', '「注：」或整段括号是旁白式注释：写进正文句子或删掉', snippet(t))
        # 句子
        for s in re.split(r'(?<=[。！？；])', t):
            sl = vis_len(s)
            if sl > SENT_ERR:
                rep.err(name, ln, '句子过长', f'一句约 {sl} 字（上限 {SENT_ERR}）：拆成两三句', snippet(s))
            elif sl > SENT_WARN:
                rep.warn(name, ln, '句子过长', f'一句约 {sl} 字（建议 ≤ {SENT_WARN}）', snippet(s))

    # 连续纯文字段落（文字墙）：中间只有空白的相邻 <p>，总字数超过 RUN_CHARS
    P_ONE = r'<p\b(?![^>]*class="bt")[^>]*>(?:(?!</p>)[\s\S])*</p>'
    for m in re.finditer(r'(?:%s\s*){2,}' % P_ONE, svg_free):
        ps = re.findall(r'<p\b[^>]*>([\s\S]*?)</p>', m.group(0))
        total = sum(vis_len(*plain(x)) for x in ps)
        if total > RUN_CHARS:
            rep.warn(name, line_of(svg_free, m.start()), '文字墙', f'连续 {len(ps)} 段纯文字约 {total} 字，中间没有公式、例子、列表、图表或小标题：拆小节、改列表或插一个例子')

    # 全文文字检查
    text_all, nmath_all = plain(body)
    for w in BANNED:
        for m in re.finditer(re.escape(w), svg_free):
            ctx = re.sub(r'<[^>]+>', '', svg_free[m.start():m.start() + 40])
            rep.err(name, line_of(svg_free, m.start()), '套话', f'「{w}」是元叙述 / 套话：删掉，直接说内容', snippet(ctx))
    for m in SOURCE_PAT.finditer(svg_free):
        rep.err(name, line_of(svg_free, m.start()), '出处', '不写课件页码、论文页码、「如 PPT 所示」之类的出处', snippet(re.sub(r'<[^>]+>', '', svg_free[m.start():m.start() + 30])))
    for m in EMOJI.finditer(svg_free):
        rep.err(name, line_of(svg_free, m.start()), '格式', '有 emoji / 图标字符')
    hc = max(1, len(HAN.findall(text_all)))
    tone = {w: len(re.findall(re.escape(w), text_all)) for w in AI_TONE}
    tone = {w: c for w, c in tone.items() if c}
    per_k = sum(tone.values()) * 1000 / hc
    if per_k > AI_TONE_LIMIT:
        top = '、'.join(f'{w}×{c}' for w, c in sorted(tone.items(), key=lambda x: -x[1])[:6])
        rep.warn(name, 1, 'AI 腔', f'每千字 {per_k:.0f} 个腔调词（建议 ≤ {AI_TONE_LIMIT}）：{top}')
    nb = len(re.findall(r'不是[^。！？；]{1,30}而是', text_all))
    if nb >= 3:
        rep.warn(name, 1, 'AI 腔', f'「不是……而是……」句式 {nb} 次，留最必要的一两处')

    # 公式
    nodisp = re.sub(r'<(pre|code)\b[\s\S]*?</\1>', '', svg_free, flags=re.I)
    nodisp = re.sub(r'\$\$[\s\S]+?\$\$', lambda m: '\n' * m.group(0).count('\n'), nodisp)
    for i, ln_text in enumerate(nodisp.split('\n'), 1):
        cnt = len(re.findall(r'(?<!\\)\$', ln_text))
        if cnt % 2:
            rep.err(name, i, '公式', '这一行 $ 个数是奇数：行内公式没配对（行内公式不能跨行）', snippet(re.sub(r'<[^>]+>', '', ln_text), 40))
    for m in re.finditer(r'\\tag\b', body):
        rep.warn(name, line_of(body, m.start()), '公式', '不要用 \\tag，依据写在正文里')
    for m in re.finditer(r'\$\$([\s\S]*?)\$\$', body):
        t = m.group(1)
        if not t.strip():
            rep.err(name, line_of(body, m.start()), '公式', '空的 $$ $$')
            continue
        if t.count('{') != t.count('}'):
            rep.err(name, line_of(body, m.start()), '公式', f'花括号不配对（{{ {t.count("{")} 个、}} {t.count("}")} 个）', snippet(t, 40))
        b, e = len(re.findall(r'\\begin\{', t)), len(re.findall(r'\\end\{', t))
        if b != e:
            rep.err(name, line_of(body, m.start()), '公式', '\\begin 和 \\end 个数不同', snippet(t, 40))
        if len(re.findall(r'\\left\b', t)) != len(re.findall(r'\\right\b', t)):
            rep.err(name, line_of(body, m.start()), '公式', '\\left 和 \\right 个数不同', snippet(t, 40))
    for m in re.finditer(r'(?<!\\)\$([^$\n]+?)(?<!\\)\$', nodisp):
        t = m.group(1)
        if t.count('{') != t.count('}'):
            rep.err(name, line_of(nodisp, m.start()), '公式', '行内公式花括号不配对', snippet(t, 40))

    # SVG
    for m in re.finditer(r'<svg\b([^>]*)>([\s\S]*?)</svg>', body, flags=re.I):
        ln = line_of(body, m.start())
        if 'viewBox' not in m.group(1):
            rep.err(name, ln, '图', 'SVG 没有 viewBox，打印和手机上会变形')
        if re.search(r'(fill|stroke)\s*=\s*"#(?!fff\b|ffffff\b)[0-9a-fA-F]{3,6}"', m.group(0)) or re.search(r'(fill|stroke)\s*:\s*#', m.group(0)):
            rep.warn(name, ln, '图', 'SVG 里写死了颜色：用 var(--svg-stroke) 等变量，深色模式才看得见；不同的东西靠文字和线型区分，不只靠颜色')

    # 覆盖与字数
    cov = set(re.findall(ID_PAT, ' '.join(re.findall(r'<!--\s*cov\s*[:：]([\s\S]*?)-->', html))))
    hcount = han_count(html)
    if outline_ch is not None:
        bud = outline_ch.get('budget')
        if bud:
            if hcount > bud * BUDGET_OVER:
                rep.err(name, 1, '篇幅', f'中文正文 {hcount} 字，超过大纲上限 {bud} 字的 {int((BUDGET_OVER - 1) * 100)}%：删重复、删和清单无关的展开')
            elif hcount < bud * BUDGET_UNDER:
                rep.warn(name, 1, '篇幅', f'中文正文只有 {hcount} 字（上限 {bud}）：检查是不是讲得太薄、漏了步骤')
        miss = [i for i in outline_ch.get('ids', []) if i not in cov]
        if miss:
            desc = '；'.join(f'[{i}] {snippet(inventory.get(i, ""), 18)}' if inventory else i for i in miss)
            rep.err(name, 1, '漏讲', f'大纲分给本章、片段里没有 cov 标记的清单条目 {len(miss)} 条：{desc}')
        extra = [i for i in cov if i not in outline_ch.get('ids', [])]
        if extra:
            rep.warn(name, 1, '多讲', f'片段标了不属于本章的条目：{" ".join(sorted(extra))}（别的章主讲的，这里只用半句话指回去）')
    if inventory is not None:
        unk = [i for i in cov if i not in inventory]
        if unk:
            rep.err(name, 1, '覆盖', f'cov 标记里有清单里没有的编号：{" ".join(sorted(unk))}')
    return {'file': name, 'han': hcount, 'cov': sorted(cov), 'text': text_all}


def paragraphs_han(html):
    html = re.sub(r'<svg\b[\s\S]*?</svg>', '', html, flags=re.I)
    out = []
    for m in re.finditer(r'<(p|li|td)\b[^>]*>([\s\S]*?)</\1>', html):
        t, _ = plain(m.group(2))
        h = ''.join(HAN.findall(t))
        if len(h) >= SHINGLE:
            out.append((h, snippet(t, 30)))
    return out


def repetition(frags, rep):
    """跨段 / 跨章出现同样连续 SHINGLE 个汉字。"""
    seen = {}
    reported = set()
    for name, html in frags:
        for pi, (h, sn) in enumerate(paragraphs_han(html)):
            for k in range(0, len(h) - SHINGLE + 1):
                sh = h[k:k + SHINGLE]
                if sh in seen:
                    (n2, p2, sn2) = seen[sh]
                    key = (n2, p2, name, pi)
                    if (n2, p2) != (name, pi) and key not in reported:
                        reported.add(key)
                        where = '同一章另一段' if n2 == name else n2
                        rep.warn(name, 1, '重复', f'和{where}有连续 {SHINGLE} 字以上相同：「{sh}」（那段开头：{sn2}）。只在一处讲全，别处半句话指回去', sn)
                else:
                    seen[sh] = (name, pi, sn)


def svg_ids(frags, rep):
    owner = defaultdict(list)
    for name, html in frags:
        for m in re.finditer(r'<svg\b[\s\S]*?</svg>', html, flags=re.I):
            for i in re.findall(r'\sid="([^"]+)"', m.group(0)):
                owner[i].append(name)
    for i, names in owner.items():
        if len(names) > 1:
            rep.err(names[0], 1, '图', f'SVG id "{i}" 在 {len(names)} 处重复（{"、".join(sorted(set(names)))}）：箭头 marker 等 id 要带章号前缀')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    as_json, quiet = '--json' in sys.argv, '--quiet' in sys.argv
    if not args:
        print(__doc__)
        sys.exit(2)
    root = os.path.abspath(args[0])
    secdir = os.path.join(root, 'src', 'sections')
    full = len(args) == 1
    if full:
        order_p = os.path.join(root, 'src', 'order.txt')
        if os.path.exists(order_p):
            names = [l.strip() for l in open(order_p, encoding='utf-8') if l.strip() and not l.startswith('#')]
        else:
            names = sorted(f for f in os.listdir(secdir) if f.endswith('.html'))
    else:
        names = [os.path.basename(a) for a in args[1:]]
    inventory = load_inventory(root)
    outline, skipped = load_outline(root)
    rep = Report()
    frags, stats = [], []
    for n in names:
        p = os.path.join(secdir, n)
        if not os.path.exists(p):
            rep.err(n, 1, '文件', f'找不到 {p}')
            continue
        html = open(p, encoding='utf-8').read()
        frags.append((n, html))
        och = outline.get(n) if outline else None
        if outline is not None and och is None:
            rep.warn(n, 1, '大纲', '大纲.md 里没有这个文件对应的章（标题里写上文件名和「上限 N 字」）')
        stats.append(lint_fragment(n, html, rep, och, inventory))

    if full:
        repetition(frags, rep)
        svg_ids(frags, rep)
        if inventory is not None and outline is not None:
            assigned = defaultdict(list)
            for f, ch in outline.items():
                for i in ch['ids']:
                    assigned[i].append(f)
            for i, txt in inventory.items():
                if i not in assigned and i not in skipped:
                    rep.err('大纲.md', 1, '漏讲', f'清单条目 [{i}] 没有分给任何一章，也没写「不讲：理由」', snippet(txt, 30))
                if len(assigned.get(i, [])) > 1:
                    rep.warn('大纲.md', 1, '重复', f'[{i}] 同时分给了 {"、".join(assigned[i])}：定一处主讲，其他章只指回去')
            for i in list(assigned):
                if i not in inventory:
                    rep.err('大纲.md', 1, '覆盖', f'大纲里的 [{i}] 在清单.md 里不存在')
        elif inventory is None:
            rep.warn('清单.md', 1, '覆盖', '项目里没有 清单.md，无法检查漏讲')

    errs = [x for x in rep.items if x['level'] == '错误']
    warns = [x for x in rep.items if x['level'] == '提醒']
    if as_json:
        print(json.dumps({'errors': len(errs), 'warnings': len(warns), 'items': rep.items,
                          'chars': {s['file']: s['han'] for s in stats}}, ensure_ascii=False, indent=1))
    else:
        order = {'错误': 0, '提醒': 1}
        for x in sorted(rep.items, key=lambda x: (x['file'], order[x['level']], x['line'])):
            if quiet and x['level'] != '错误':
                continue
            tail = f' ——「{x["text"]}」' if x['text'] else ''
            print(f'{x["file"]}:{x["line"]} [{x["level"]}] {x["rule"]}：{x["msg"]}{tail}')
        tot = sum(s['han'] for s in stats)
        print(f'\n共 {len(stats)} 个片段，中文正文 {tot} 字；错误 {len(errs)} 条，提醒 {len(warns)} 条。' + ('' if errs else '没有错误。'))
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    main()
