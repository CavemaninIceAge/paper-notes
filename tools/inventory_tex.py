#!/usr/bin/env python3
"""从论文 LaTeX 源码生成「必讲清单」草稿，并导出自定义宏给 KaTeX。

用法：python3 inventory_tex.py <tex 目录或主 .tex> [--out 清单.md] [--macros src/macros.json]

抽出的条目（按章节分组，编号全文唯一）：
  D 定义   T 定理/引理/命题/推论   A 假设   R 注记/例子   E 带编号的公式环境   F 图   B 表   G 算法
脚本抽不出「主要论断、实验设置与结果、局限」，清单末尾留了 C / X / L 三组空位，读论文的人补。
"""
import json
import os
import re
import sys

THM_KIND = {
    'definition': 'D', 'defn': 'D', 'def': 'D',
    'theorem': 'T', 'thm': 'T', 'lemma': 'T', 'lem': 'T', 'proposition': 'T', 'prop': 'T', 'corollary': 'T',
    'cor': 'T', 'claim': 'T', 'conjecture': 'T', 'fact': 'T',
    'assumption': 'A', 'assump': 'A', 'hypothesis': 'A', 'condition': 'A',
    'remark': 'R', 'rem': 'R', 'example': 'R', 'ex': 'R', 'observation': 'R', 'note': 'R',
}
KIND_NAME = {'D': '定义', 'T': '定理类', 'A': '假设', 'R': '注记 / 例子', 'E': '编号公式', 'F': '图', 'B': '表', 'G': '算法'}
EQ_ENVS = ('equation', 'align', 'gather', 'multline', 'eqnarray', 'flalign', 'alignat')
SEC_LEVEL = {'section': 1, 'subsection': 2, 'subsubsection': 3, 'paragraph': 4}


def strip_comments(s):
    return re.sub(r'(?<!\\)%.*', '', s)


def read_tex(path, seen=None):
    seen = seen or set()
    path = os.path.abspath(path)
    if path in seen or not os.path.exists(path):
        return ''
    seen.add(path)
    s = strip_comments(open(path, encoding='utf-8', errors='replace').read())
    base = os.path.dirname(path)

    def inc(m):
        name = m.group(2).strip()
        p = os.path.join(base, name)
        if not p.endswith('.tex'):
            p += '.tex'
        return read_tex(p, seen)
    return re.sub(r'\\(input|include)\{([^}]+)\}', inc, s)


def find_main(d):
    if os.path.isfile(d):
        return d
    cands = []
    for root, _, files in os.walk(d):
        for f in files:
            if f.endswith('.tex'):
                p = os.path.join(root, f)
                t = open(p, encoding='utf-8', errors='replace').read()
                if '\\documentclass' in t and '\\begin{document}' in t:
                    cands.append((len(t), p))
    if not cands:
        sys.exit('找不到带 \\documentclass 和 \\begin{document} 的主文件')
    return max(cands)[1]


def braced(s, i):
    """s[i] 应为 '{'，返回 (内容, 结束位置)。"""
    if i >= len(s) or s[i] != '{':
        return '', i
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == '\\':
            j += 2
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def clean(t, n=90):
    t = re.sub(r'\\label\{[^}]*\}', '', t)
    t = re.sub(r'\\(cite[pt]?|ref|eqref|cref|Cref)\{[^}]*\}', '[引]', t)
    t = re.sub(r'\\(textbf|textit|emph|text)\{([^}]*)\}', r'\2', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t[:n] + ('…' if len(t) > n else '')


def macros_from(preamble):
    out = {}
    for m in re.finditer(r'\\(?:re)?newcommand\*?\s*\{?\\([A-Za-z]+)\}?\s*(\[(\d)\])?\s*(\[[^\]]*\])?\s*\{', preamble):
        if m.group(4):  # 带可选默认参数的，KaTeX 不好处理，跳过
            continue
        body, _ = braced(preamble, m.end() - 1)
        out['\\' + m.group(1)] = body
    for m in re.finditer(r'\\def\\([A-Za-z]+)\s*\{', preamble):
        body, _ = braced(preamble, m.end() - 1)
        out.setdefault('\\' + m.group(1), body)
    for m in re.finditer(r'\\DeclareMathOperator(\*?)\s*\{?\\([A-Za-z]+)\}?\s*\{', preamble):
        body, _ = braced(preamble, m.end() - 1)
        out['\\' + m.group(2)] = ('\\operatorname*{%s}' if m.group(1) else '\\operatorname{%s}') % body
    clean_out = {}
    for k, v in out.items():
        v = v.replace('\\xspace', '').strip()
        if re.search(r'\\(begin\{CJK|url|small|footnotesize|scriptsize|vspace|hspace|color\{|UrlFont)', v) or k == '\\UrlFont':
            continue
        clean_out[k] = v
    return clean_out


def expand_text_macros(doc, mac):
    for k, v in sorted(mac.items(), key=lambda x: -len(x[0])):
        if '#' in v:
            continue
        plain = re.sub(r'\\(text\w*|mathrm|textsc)\{([^}]*)\}', r'\2', v)
        doc = re.sub(re.escape(k) + r'(?![A-Za-z])(\{\})?', lambda m: plain, doc)
    return doc


def main():
    args = [a for a in sys.argv[1:]]
    if not args:
        print(__doc__)
        sys.exit(2)
    out_p = macros_p = None
    if '--out' in args:
        out_p = args[args.index('--out') + 1]
    if '--macros' in args:
        macros_p = args[args.index('--macros') + 1]
    main_tex = find_main(args[0])
    s = read_tex(main_tex)
    pre, _, rest = s.partition('\\begin{document}')
    doc = rest.split('\\end{document}')[0]
    doc = expand_text_macros(doc, macros_from(pre))

    thm_names = {}
    for m in re.finditer(r'\\newtheorem\*?\{(\w+)\}(?:\[[^\]]*\])?\{([^}]*)\}', pre):
        thm_names[m.group(1)] = m.group(2)
        low = m.group(2).lower()
        for k, v in list(THM_KIND.items()):
            if low.startswith(k):
                THM_KIND.setdefault(m.group(1), v)
                break

    events = []
    for m in re.finditer(r'\\(section|subsection|subsubsection|paragraph)\*?\s*(\[[^\]]*\])?\s*\{', doc):
        title, _ = braced(doc, m.end() - 1)
        events.append((m.start(), 'sec', SEC_LEVEL[m.group(1)], clean(title, 80)))
    for m in re.finditer(r'\\appendix\b', doc):
        events.append((m.start(), 'appendix', 0, ''))
    for m in re.finditer(r'\\begin\{(\w+\*?)\}(\[[^\]]*\])?', doc):
        env = m.group(1)
        endm = re.search(r'\\end\{%s\}' % re.escape(env), doc[m.end():])
        body = doc[m.end(): m.end() + endm.start()] if endm else doc[m.end():m.end() + 400]
        lab = re.search(r'\\label\{([^}]*)\}', body)
        lab = lab.group(1) if lab else ''
        base = env.rstrip('*')
        if base in THM_KIND or env in THM_KIND:
            k = THM_KIND.get(base) or THM_KIND.get(env)
            nm = thm_names.get(base, base)
            opt = clean(m.group(2)[1:-1], 40) if m.group(2) else ''
            events.append((m.start(), 'item', k, f'{nm}{"（" + opt + "）" if opt else ""}：{clean(body)}', lab))
        elif base in EQ_ENVS and not env.endswith('*'):
            nlines = body.count('\\\\') + 1 - len(re.findall(r'\\(nonumber|notag)', body))
            events.append((m.start(), 'item', 'E', f'`{clean(body, 110)}`' + (f'（{nlines} 行带编号）' if nlines > 1 else ''), lab))
        elif base in ('figure', 'table', 'algorithm', 'algorithm2e', 'wrapfigure'):
            cm = re.search(r'\\caption\s*(\[[^\]]*\])?\s*\{', body)
            cap = clean(braced(body, cm.end() - 1)[0], 110) if cm else '（无标题）'
            k = {'figure': 'F', 'wrapfigure': 'F', 'table': 'B'}.get(base, 'G')
            events.append((m.start(), 'item', k, cap, lab))
        elif base == 'abstract':
            events.append((m.start(), 'abstract', 0, clean(body, 200)))
    events.sort(key=lambda e: e[0])

    counters, lines, path, in_app = {}, [], [0, 0, 0, 0], False
    stats = {}
    lines.append('# 必讲清单（草稿：inventory_tex.py 从 LaTeX 源码抽取）')
    lines.append('')
    lines.append('读论文的人要做的：补每节的主要论断 [C]、实验设置与结果 [X]、局限 [L]；条目描述改成一句中文；')
    lines.append('不打算在讲义里讲的条目留在这里，到大纲里写「不讲：[编号] 理由」。编号一旦给出就不要改。')
    lines.append('')
    for e in events:
        if e[1] == 'abstract':
            lines += ['## 摘要', f'> {e[3]}', '']
        elif e[1] == 'appendix':
            in_app = True
            path = [0, 0, 0, 0]
            lines += ['', '## 附录（以下各节都属于附录）', '']
        elif e[1] == 'sec':
            lvl = e[2]
            if lvl <= 3:
                path[lvl - 1] += 1
                for j in range(lvl, 4):
                    path[j] = 0
                num = '.'.join(str(x) for x in path[:lvl])
                if in_app:
                    num = 'A' + num
                lines.append(('#' * (lvl + 1)) + f' §{num} {e[3]}')
            else:
                lines.append(f'**段落标题：{e[3]}**')
        else:
            k = e[2]
            counters[k] = counters.get(k, 0) + 1
            stats[k] = stats.get(k, 0) + 1
            lab = f'（label: {e[4]}）' if e[4] else ''
            lines.append(f'- [{k}{counters[k]}] {e[3]}{lab}')
    lines += ['', '## 需要读论文的人补的条目', '',
              '- [C1] （主要贡献 / 核心论断，一条一句，写清在哪一节被支持）',
              '- [X1] （实验：要回答什么问题 → 怎么做 → 结论和关键数字）',
              '- [L1] （论文承认的局限，或读者应知道的适用边界）', '']
    text = '\n'.join(lines)
    if out_p:
        open(out_p, 'w', encoding='utf-8').write(text)
    else:
        print(text)
    mac = macros_from(pre)
    if macros_p:
        os.makedirs(os.path.dirname(os.path.abspath(macros_p)), exist_ok=True)
        json.dump(mac, open(macros_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    summ = '，'.join(f'{KIND_NAME[k]} {v}' for k, v in sorted(stats.items()))
    print(f'\n主文件：{main_tex}\n抽出：{summ or "无"}；附录：{"有" if in_app else "无"}；自定义宏 {len(mac)} 个'
          + (f' → {macros_p}' if macros_p else ''), file=sys.stderr)


if __name__ == '__main__':
    main()
