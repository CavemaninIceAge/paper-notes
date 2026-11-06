# paper-notes

## 这是什么

一个 Claude Code 技能。它把一篇学术论文做成中文精读讲义，成品是一份单文件 HTML 和一份 A4 PDF，公式用 KaTeX 排好。

课件也可以照这套流程做成讲义。

## 解决什么问题

让 AI 直接写一份几十页的讲义，常见四类毛病：

- 段落过长：一段讲好几件事，打印出来是一整面文字墙。
- 逻辑乱：先甩公式再讲动机，用到的符号后面才定义。
- 漏讲多讲：定理、假设、实验漏掉几条，却花篇幅写论文之外的延伸。
- 格式错：公式渲染失败，标题跳级，到处是副标题、图注和套话。

只在提示词里要求「写清楚」，这些毛病压不住。这个技能把要求拆成流程里的几道关，每道关防一类毛病。能用程序判断的，交给程序判断。

## 怎么解决的

一共六步，前一步的产物是后一步的检查依据。

1. **必讲清单**：列出论文里要讲的每一条，包括定义、假设、定理、编号公式、图、表、算法、主要论断、实验和局限，每条一个固定编号。有 LaTeX 源码时，脚本先抽一份草稿。这份清单是查漏讲的分母。
2. **带字数上限的大纲**：每章写明文件名、字数上限和主讲哪些清单条目。每个条目只分给一章，不讲的要写理由。章的顺序按「问题 → 旧方法卡在哪 → 直觉 → 例子 → 定义推导 → 实验 → 局限」排。这一步防逻辑乱和篇幅失控。
3. **逐章写**：每章是一个 HTML 片段，只写大纲分给它的范围。讲到某个清单条目，就在那一段前面打一个 `<!-- cov: D2 E5 -->` 标记，组装时标记会删掉。这一步防一章越界去讲别章的内容。
4. **lint 硬卡**：`tools/lint.py` 查段落和句子长度、连续纯文字、套话和 AI 腔、注释小字、标题跳级、公式配对、SVG 里写死的颜色，再拿 cov 标记和大纲对账。有错误时退出码为 1，这一章就不算写完。单章检查还会用 KaTeX 组装并截图，让 Claude 看一遍版面。这一步防段落过长、格式错和漏讲。
5. **两路审校**：甲对照原文，查漏讲、多讲、讲错。乙只看讲义，按目标读者的水平读，查读不懂、顺序乱、太长。两路互不见面，只出修改指令，修改另由一人按两份指令一起做。全部章节改完后，再通读一遍查跨章的符号、重复和指引。这一步防 lint 查不出的事实错误和难读的地方。
6. **组装出 PDF**：全文 lint 后用 KaTeX 预排公式，字体内嵌进 HTML，再用无头 Chrome 打印成 A4 PDF 并报页数。交付前要求 lint 零错误、公式零错误、页数和开工时定的相符。

## 安装

```bash
git clone https://github.com/CavemaninIceAge/paper-notes ~/.claude/skills/paper-notes
bash ~/.claude/skills/paper-notes/tools/setup.sh
```

`setup.sh` 在 `kit/` 下装 KaTeX，并检查 Chrome 和 PyMuPDF 在不在。

依赖：

| 依赖 | 用来做什么 |
|---|---|
| Claude Code | 运行技能 |
| Node.js 18+ 和 npm | 用 KaTeX 组装讲义 |
| Python 3（3.8+） | lint、抽清单 |
| PyMuPDF（`python3 -m pip install --user pymupdf`） | 论文 PDF 逐页转图、截图切片、数 PDF 页数 |
| Chrome 或 Chromium（Ubuntu 别用 snap 版） | 截图、打印 A4 PDF |
| curl、tar、gzip | 下载并解开 arXiv 的 PDF 和源码 |
| rsync | 远端模式下同步项目 |

脚本会在 macOS 的「应用程序」和 PATH 里的 `google-chrome`、`chromium` 中找浏览器。找不到时，在技能目录下建一个 `config.sh`，只写一行 `CHROME="浏览器路径"`（路径带空格时引号不能省）。只写这一行不会开远端模式。

PyMuPDF 要装进 PATH 里那个 `python3`。装的时候报 externally-managed-environment，Debian / Ubuntu 用 `sudo apt install python3-fitz`，macOS 加 `--break-system-packages`。

讲义用系统自带的中文字体。macOS 不用管；Linux 要装 Noto Sans CJK（Debian / Ubuntu 的包名是 fonts-noto-cjk），不然 PDF 里的中文会缺字。Windows 请在 WSL 里用，按 Linux 处理。

## 怎么用

在 Claude Code 里直接说，例如：

> 把 arXiv 2xxx.xxxxx 做成精读讲义，读者是修过线性代数和概率论的本科生，组会前要读懂完整证明，大概 25 页。

技能会自动触发。读者是谁、拿来干什么、证明讲到什么程度、多少页，说了就照说的做。

没说页数时按论文长度估：正文 8 到 10 页的会议论文，讲义约 20 到 30 页。A4 一页按约 600 个中文字算。

没有 arXiv 编号也行，把 PDF 给它。这时公式和图表以 PDF 的页面截图为准核对。

3 章以上的讲义会用 Workflow 工具跑 `workflow.js`，各章并行写、审、改。当前会话没有 Workflow 工具时，Claude 用普通子代理逐章写，检查、两路审校和通读照做。

项目目录建在当前会话的临时目录里。成品是 `out/<标题>.html` 和 `out/<标题>.pdf`，交付时拷到当前工作目录；要放到别处，跟 Claude 说一声。

交付时的回复会写清页数、清单覆盖了几条、不讲的条目和理由，以及论文本身的错误和歧义。

## 远端模式（可选）

本机装不了 Node，或者想把讲义项目集中存在一台机器上，可以把组装放到另一台机器。

```bash
cd ~/.claude/skills/paper-notes
cp config.example.sh config.sh     # 再解开并改 REMOTE_HOST、REMOTE_BASE
bash tools/setup.sh
```

- `REMOTE_HOST`：`~/.ssh/config` 里的主机名，要能免密 ssh。
- `REMOTE_BASE`：远端目录。每个项目在它下面存一份同名目录，组装工具装在它下面的 `paper-notes-kit`。
- 远端要有 Node.js 18+ 和 npm。非交互 ssh 找不到 node 时，用 `REMOTE_PATH` 补上 node 所在的目录。

配了远端以后，每次检查和组装前，项目会先同步到远端，在远端组装 HTML，再拉回本机。截图和打印 PDF 仍在本机做。

换了会话、本地项目目录没了，用 `tools/sync.sh --pull <新本地目录> <远端项目目录>` 拉回来。

`config.sh` 写在 `.gitignore` 里，不会进仓库。

## 目录里各文件

| 文件 | 作用 |
|---|---|
| `SKILL.md` | 技能入口，Claude 照它走完整个流程 |
| `写作规范.md` | 写法规则，写作者和审校者都照它做；每个项目开工时拷一份进项目目录，填上读者和用途 |
| `审校要求.md` | 两路审校和通读的做法，修改指令的格式 |
| `workflow.js` | 3 章以上用的工作流：写、两路审、改、通读、通读后再改 |
| `templates/清单.md` | 必讲清单的模板 |
| `templates/大纲.md` | 大纲的模板 |
| `tools/lint.py` | 自动检查，有错误时退出码为 1 |
| `tools/inventory_tex.py` | 从 LaTeX 源码抽清单草稿，导出论文的自定义宏给 KaTeX |
| `tools/fetch_arxiv.sh` | 下载 arXiv 的 PDF 和 LaTeX 源码 |
| `tools/pages.py` | PDF 逐页转成图片和文字 |
| `tools/new_project.sh` | 建项目目录 |
| `tools/check_section.sh` | 单章检查：lint、KaTeX 组装、截图切片 |
| `tools/tiles.py` | 把长截图切成小图 |
| `tools/build_all.sh` | 全文组装，打印 A4 PDF，报页数 |
| `tools/setup.sh` | 装 KaTeX，检查依赖 |
| `tools/sync.sh` | 远端模式下和远端同步 |
| `tools/common.sh` | 各脚本共用的设置 |
| `kit/build.js` | 把各章片段拼成单文件 HTML，公式用 KaTeX 预排 |
| `kit/template.html` | 讲义的版式，含 A4 打印样式 |
| `kit/package.json` | 组装工具的依赖（KaTeX） |
| `config.example.sh` | 可选配置的示例：浏览器路径、node 路径、远端模式 |

## 想调什么改哪里

- 长度阈值在 `tools/lint.py` 顶部。默认按 A4、一行约 40 个汉字定：段落 170 字提醒、240 字报错；句子 75 字提醒、110 字报错；连续纯文字 500 字提醒；超出大纲字数上限 10% 报错。
- 套话和 AI 腔的词表也在 `tools/lint.py` 顶部。
- 写法规则在 `写作规范.md`。新的写法要求补进这里；能用程序判断的，同时在 `lint.py` 里加一条规则。
- 审校查什么、修改指令怎么写，在 `审校要求.md`。
- 版式在 `kit/template.html`。只想改某一个项目，就把它拷到项目的 `src/` 下再改。远端模式下改了 `kit/` 要重跑 `setup.sh`。
- 每页字数的估算和默认页数，在 `SKILL.md` 第 0 步。

## 借鉴的项目

下面这些项目只借了做法，没有用它们的代码。

- Ai2 ScholarQA（<https://github.com/allenai/ai2-scholarqa-lib>）：先列必讲清单，每条分给一章。
- DeepPaperNote（<https://github.com/917Dhj/DeepPaperNote>）：同样是先列清单，再按章分配。
- LongWriter 的 AgentWrite（<https://github.com/THUDM/LongWriter>）：每章先定字数上限，再动笔写。
- FineSurE（<https://github.com/DISL-Lab/FineSurE-ACL24>）：按关键事实对齐来算完整度，这里变成清单条目和 cov 标记对账。
- PaperForge（<https://github.com/FeijiangHan/PaperForge>）：讲义里的话分四类信息来写，推断不能写成论文的结论。
- paper-reading-skills（<https://github.com/Agentchengfeng/paper-reading-skills>）：一个正文段落只讲一件事。
- grapeot/writing-skill（<https://github.com/grapeot/writing-skill>）：审校报告必须贴 lint 的原始输出，只说「检查过了」不算数。

## 许可证

MIT，见 [LICENSE](LICENSE)。
