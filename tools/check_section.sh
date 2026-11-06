#!/bin/bash
# 用法：check_section.sh <项目目录> <片段文件名，如 ch3.html>
# 1) 跑 lint（这一章）；2) 用 KaTeX 单独组装这一章，报公式错误；
# 3) 无头 Chrome 截长图并切成 check/<章>/tile-NN.png，用 Read 看图检查版面。
# 退出码：0 = lint 无错误且公式全对；非 0 = 有要改的。
source "$(dirname "$0")/common.sh"
P="$(cd "$1" && pwd)"; F="$2"; NAME="${F%.html}"
echo "== lint"; python3 "$TOOLS/lint.py" "${P}" "${F}"; LRC=$?
C="${P}/check/${NAME}"; mkdir -p "${C}/sections"; rm -f "${C}"/tile-*.png
cp "${P}/src/sections/${F}" "${C}/sections/"; echo "${F}" > "${C}/order.txt"
cp "${P}/src/title.txt" "${C}/" 2>/dev/null; cp "${P}/src/macros.json" "${C}/" 2>/dev/null; cp "${P}/src/template.html" "${C}/" 2>/dev/null
push "${P}" || exit 3
echo "== KaTeX 组装"
kit_build "${P}" "check/${NAME}" "check/${NAME}/preview.html"; BRC=$?
echo "== 截图"
if chrome_run 60 "${C}/full.png" --window-size=1000,60000 --screenshot="${C}/full.png" "file://${C}/preview.html"; then
  python3 "$TOOLS/tiles.py" "${C}/full.png" "${C}" 1300; rm -f "${C}/full.png"
else echo "截图失败或超时（不影响 lint 和公式检查结果）"; fi
[ ${LRC} -eq 0 ] && [ ${BRC} -eq 0 ] && echo "== 通过" || { echo "== 未通过（lint=${LRC}，公式=${BRC}）"; exit 1; }
