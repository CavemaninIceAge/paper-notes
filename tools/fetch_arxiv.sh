#!/bin/bash
# 用法：fetch_arxiv.sh <arXiv 编号，如 1706.03762> <项目目录>
# 下载 PDF 到 paper/paper.pdf，作者 LaTeX 源码解到 paper/tex/。有源码就以源码为准（公式、定义、附录不会丢）。
set -e
ID="$1"; P="$2"; mkdir -p "$P/paper/tex"
curl -fsSL -A 'paper-notes/1.0' -o "$P/paper/paper.pdf" "https://arxiv.org/pdf/$ID" && echo "PDF：$P/paper/paper.pdf"
T=$(mktemp -d "${TMPDIR:-/tmp}/arxiv.XXXX")
if curl -fsSL -A 'paper-notes/1.0' -o "$T/src" "https://arxiv.org/src/$ID"; then
  # 按内容判断格式（不依赖 file 命令）：tar.gz → 单个 .gz 的 tex → 未压缩 tar → 只有 PDF → 纯 tex
  if tar -tzf "$T/src" >/dev/null 2>&1; then tar -xzf "$T/src" -C "$P/paper/tex"
  elif gzip -t "$T/src" 2>/dev/null; then gunzip -c "$T/src" > "$P/paper/tex/main.tex"
  elif tar -tf "$T/src" >/dev/null 2>&1; then tar -xf "$T/src" -C "$P/paper/tex"
  elif [ "$(head -c4 "$T/src")" = "%PDF" ]; then echo "arXiv 上只有 PDF，没有源码：改用 PDF 逐页读（tools/pages.py）"; rm -rf "$T"; exit 0
  else cp "$T/src" "$P/paper/tex/main.tex"; fi
  echo "源码：$P/paper/tex/（主文件：$(grep -l '\\documentclass' "$P"/paper/tex/*.tex 2>/dev/null | head -1)）"
else echo "下载源码失败"; fi
rm -rf "$T"
