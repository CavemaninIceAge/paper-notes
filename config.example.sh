# 可选配置：拷成同目录下的 config.sh 再改；config.sh 不进仓库。不建 config.sh 就全在本机做。
# 路径带空格时引号不能省。

# 本机自动找不到浏览器或 node 时填（只填这两行仍是本机模式）
# CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# NODE="$HOME/.nvm/versions/node/v20.0.0/bin/node"

# 远端模式：把 KaTeX 组装和项目存档放到另一台机器上（本机装不了 Node，或想把项目集中存在一台机器）。
# 要用就解开下面两行；REMOTE_HOST 一旦非空就是远端模式，REMOTE_BASE 必须一起填。
# REMOTE_HOST=buildbox                    # ~/.ssh/config 里的主机名，要能免密 ssh
# REMOTE_BASE=/data/paper-notes           # 项目存档放 <这里>/<项目目录名>，组装工具放 <这里>/paper-notes-kit
# REMOTE_PATH="/opt/homebrew/bin:/usr/local/bin"   # 远端非交互 ssh 找不到 node 时，补上 node 所在目录
