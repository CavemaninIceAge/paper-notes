#!/bin/bash
# 只在配了远端时有用。
# 用法：sync.sh <本地项目目录>                          本地 → 远端
#       sync.sh --pull <本地项目目录> <远端项目目录>    会话换了、本地目录没了时，从远端拉回来
set -e
source "$(dirname "$0")/common.sh"
is_remote || { echo "本机模式（config.sh 里没配 REMOTE_HOST），不用同步"; exit 0; }
if [ "$1" = "--pull" ]; then
  mkdir -p "$2"; rsync -a "$REMOTE_HOST:$3/" "$2/"; echo "$3" > "$2/.remote"; echo "已从 $REMOTE_HOST 拉回 $2"
else
  push "$1" && echo "已同步到 $REMOTE_HOST:$(remote_dir "$1")"
fi
