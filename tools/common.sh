# 各脚本共用的设置（source 进来用）
TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$(dirname "$TOOLS")"

# 默认在本机组装。想把组装放到另一台机器上，把 config.example.sh 拷成 config.sh 再改。
REMOTE_HOST=""                                   # 远端 ssh 主机名；留空 = 全在本机做
REMOTE_BASE=""                                   # 远端存放项目和组装工具的目录
REMOTE_PATH="/opt/homebrew/bin:/usr/local/bin"   # 远端非交互 ssh 找 node 要补的 PATH
CHROME=""                                        # 无头 Chrome 路径；留空自动找
NODE=""                                          # 本机 node 路径；留空用 PATH 里的（nvm 之类只在交互 shell 里有时填绝对路径）
[ -f "$SKILL/config.sh" ] && source "$SKILL/config.sh"
NODE="${NODE:-node}"
if [ -n "$REMOTE_HOST" ] && [ -z "$REMOTE_BASE" ]; then echo "config.sh 配了 REMOTE_HOST 但没配 REMOTE_BASE"; exit 1; fi

KIT_DIR="$SKILL/kit"
REMOTE_KIT="${REMOTE_KIT:-$REMOTE_BASE/paper-notes-kit}"

if [ -z "$CHROME" ]; then
  # 先找测试版 Chrome：测试版 Chrome（Chrome for Testing）的包名和日常用的 Chrome 不同；拿日常 Chrome 跑无头，进程没退干净时，用户在程序坞点 Chrome 就打不开窗口。
  for c in "$HOME/.local/opt/chrome-for-testing/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" \
           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
           "/Applications/Chromium.app/Contents/MacOS/Chromium" \
           $(command -v google-chrome google-chrome-stable chromium chromium-browser 2>/dev/null); do
    [ -x "$c" ] && { CHROME="$c"; break; }
  done
fi
case "$CHROME" in /snap/*) echo "注意：snap 版 Chromium 读不了 /tmp 下的项目，截图和打印 PDF 会超时。请装 Google Chrome，或在 config.sh 里写 CHROME=\"其他浏览器路径\"";; esac

is_remote() { [ -n "$REMOTE_HOST" ]; }

remote_dir() {  # 项目在远端的目录（新建项目时写进 .remote）
  local p="$1"
  if [ -f "$p/.remote" ]; then cat "$p/.remote"; else echo "$REMOTE_BASE/$(basename "$p")"; fi
}

push() {  # 本地 → 远端（不删远端多出来的文件）；本机模式什么都不做
  is_remote || return 0
  local p="$1" r; r=$(remote_dir "$p")
  ssh -o ConnectTimeout=10 $REMOTE_HOST "mkdir -p '$r'" || { echo "连不上 $REMOTE_HOST 或目录建不了：$r"; return 1; }
  rsync -a --exclude '.chrome' --exclude 'check/*/tile-*.png' --exclude 'check/*/full.png' "$p/" "$REMOTE_HOST:$r/"
  local rc=$?; [ $rc -eq 24 ] && rc=0   # 24 = 传输时有文件消失（并行检查的别的章刚删掉临时文件），不算失败
  return $rc
}

kit_build() {  # kit_build <项目目录> <源目录，相对项目> <输出 html，相对项目>；退出码同 build.js（2 = 有公式错误）
  local p="$1" src="$2" out="$3" rc
  if is_remote; then
    local r; r=$(remote_dir "$p")
    ssh $REMOTE_HOST "export PATH=$REMOTE_PATH:\$PATH; node '$REMOTE_KIT/build.js' '$r/$src' '$r/$out'"; rc=$?
    mkdir -p "$(dirname "$p/$out")"
    rsync -a "$REMOTE_HOST:$r/$out" "$p/$out" || { echo "从远端拉回 $out 失败"; [ $rc -eq 0 ] && rc=1; }
  else
    command -v "$NODE" >/dev/null || { echo "本机找不到 node：先装 Node.js，或在 config.sh 里写 NODE=\"node 的绝对路径\"，或配远端"; return 1; }
    [ -d "$KIT_DIR/node_modules/katex" ] || { echo "还没装 KaTeX：先跑 bash $TOOLS/setup.sh"; return 1; }
    "$NODE" "$KIT_DIR/build.js" "$p/$src" "$p/$out"; rc=$?
  fi
  return $rc
}

# 无头 Chrome，带超时看守（不看守的话进程有时不退出）
chrome_run() {  # chrome_run <超时秒> <等待生成的文件> <chrome 参数...>
  local t="$1" f="$2"; shift 2
  [ -n "$CHROME" ] && [ -x "$CHROME" ] || { echo "找不到 Chrome / Chromium：装一个，或在 config.sh 里写 CHROME=路径"; return 1; }
  local ud; ud=$(mktemp -d "${TMPDIR:-/tmp}/pn-chrome.XXXX")
  rm -f "$f"
  local sb=""; [ "$(id -u)" = 0 ] && sb=--no-sandbox   # root 下（容器里常见）Chrome 不加这个拒绝启动
  "$CHROME" $sb --headless=new --disable-gpu --hide-scrollbars --no-first-run --no-default-browser-check \
    --disable-extensions --user-data-dir="$ud" "$@" >/dev/null 2>&1 &
  local pid=$! i
  for i in $(seq 1 $((t * 2))); do
    if [ -s "$f" ]; then sleep 1.5; break; fi
    sleep 0.5
  done
  kill $pid 2>/dev/null; pkill -f "user-data-dir=$ud" 2>/dev/null; rm -rf "$ud"
  [ -s "$f" ]
}
