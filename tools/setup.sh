#!/bin/bash
# 装组装工具（build.js、template.html、KaTeX）。第一次用、或技能里的 kit/ 改过之后跑一次。
# 本机模式装在 kit/node_modules；配了远端就拷到远端 $REMOTE_KIT 再装。
set -e
source "$(dirname "$0")/common.sh"
if is_remote; then
  ssh $REMOTE_HOST "mkdir -p '$REMOTE_KIT'"
  rsync -a --exclude node_modules "$SKILL/kit/" "$REMOTE_HOST:$REMOTE_KIT/"
  ssh $REMOTE_HOST "export PATH=$REMOTE_PATH:\$PATH; cd '$REMOTE_KIT' && { [ -d node_modules/katex ] || npm install --no-audit --no-fund --no-package-lock; } && node -e \"console.log('KaTeX', require('katex').version)\""
  echo "远端组装工具就绪：$REMOTE_HOST:$REMOTE_KIT"
else
  command -v "$NODE" >/dev/null || { echo "本机找不到 node：先装 Node.js（18 以上），或在 config.sh 里配远端"; exit 1; }
  cd "$KIT_DIR"
  if [ ! -d node_modules/katex ]; then
    command -v npm >/dev/null || { echo "缺 npm：Debian/Ubuntu 要另装 npm 包"; exit 1; }
    npm install --no-audit --no-fund --no-package-lock
  fi
  "$NODE" -e "console.log('KaTeX', require('katex').version)"
  echo "本机组装工具就绪：$KIT_DIR"
fi
[ -n "$CHROME" ] && echo "Chrome：$CHROME" || echo "注意：没找到 Chrome / Chromium，截图和打印 PDF 会失败"
python3 -c "import fitz" 2>/dev/null && echo "PyMuPDF：有" || echo "注意：缺 PyMuPDF（python3 -m pip install --user pymupdf），截图切片、PDF 逐页转图和页数检查要用"
