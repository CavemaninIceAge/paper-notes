#!/bin/bash
# 用法：new_project.sh <本地项目目录> "<讲义标题>"
# 建好目录骨架，写作规范、清单、大纲模板拷进去；配了远端时，远端建同名存档目录（$REMOTE_BASE/<目录名>）。
set -e
source "$(dirname "$0")/common.sh"
P="$1"; TITLE="$2"
[ -n "$P" ] && [ -n "$TITLE" ] || { echo '用法：new_project.sh <本地项目目录> "<讲义标题>"'; exit 1; }
mkdir -p "$P"/{paper,src/sections,out,check}
[ -f "$P/写作规范.md" ] || cp "$SKILL/写作规范.md" "$P/写作规范.md"
[ -f "$P/大纲.md" ] || cp "$SKILL/templates/大纲.md" "$P/大纲.md"
[ -f "$P/清单.md" ] || cp "$SKILL/templates/清单.md" "$P/清单.md"
echo "$TITLE" > "$P/src/title.txt"
[ -f "$P/src/order.txt" ] || : > "$P/src/order.txt"
echo "本地：$P"
if is_remote; then
  [ -f "$P/.remote" ] || echo "$REMOTE_BASE/$(basename "$P")" > "$P/.remote"
  push "$P"
  echo "远端：$REMOTE_HOST:$(remote_dir "$P")"
fi
