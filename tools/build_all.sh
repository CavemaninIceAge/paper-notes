#!/bin/bash
# 用法：build_all.sh <项目目录>
# 全文 lint（含覆盖、跨章重复）→ KaTeX 组装 → 无头 Chrome 打印 A4 PDF → 报页数 → 成品放 out/（配了远端就同步一份过去）。
source "$(dirname "$0")/common.sh"
P="$(cd "$1" && pwd)"
TITLE=$(cat "${P}/src/title.txt" 2>/dev/null || echo 论文精读讲义)
FNAME=$(printf "%s" "${TITLE}" | tr -d ' /#?%\\')   # 去掉空格（老版本 rsync 远端路径不能带空格）和会被 file:// 网址误解的字符
echo "== lint（全文）"; python3 "$TOOLS/lint.py" "${P}" --quiet; LRC=$?
push "${P}" || exit 3
echo "== KaTeX 组装"
kit_build "${P}" src "out/${FNAME}.html"; BRC=$?
echo "== 打印 PDF"
if chrome_run 180 "${P}/out/${FNAME}.pdf" --no-pdf-header-footer --print-to-pdf="${P}/out/${FNAME}.pdf" "file://${P}/out/${FNAME}.html"; then
  python3 -c "import fitz,sys; d=fitz.open(sys.argv[1]); n=d.page_count; t=sum(len(p.get_text()) for p in d); ok=t>100; print(f'A4 共 {n} 页' if ok else f'PDF 不对：{n} 页、{t} 个字，HTML 可能没生成或没加载完'); sys.exit(0 if ok else 1)" "${P}/out/${FNAME}.pdf" || PRC=1
  is_remote && rsync -a "${P}/out/${FNAME}.pdf" "$REMOTE_HOST:$(remote_dir "${P}")/out/"
else echo "打印 PDF 失败或超时"; PRC=1; fi
echo "成品：${P}/out/${FNAME}.html / .pdf"
is_remote && echo "远端存档：$REMOTE_HOST:$(remote_dir "${P}")/out/"
[ ${LRC} -eq 0 ] && [ ${BRC} -eq 0 ] && [ ${PRC:-0} -eq 0 ] || { echo "注意：lint=${LRC}，公式=${BRC}，PDF=${PRC:-0}，交付前要清零"; exit 1; }
