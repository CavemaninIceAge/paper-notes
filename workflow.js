export const meta = {
  name: 'paper-notes-write',
  description: '论文精读讲义：每章写作并自查 → 对照原文、读者视角两路审校 → 修改 → 全文通读 → 跨章修改',
  phases: [
    { title: '写作', detail: '每章一个写作者，写完跑 check_section 到通过' },
    { title: '审校', detail: '每章两路：对照原文 / 读者视角' },
    { title: '修改', detail: '按两份修改指令改，重跑检查' },
    { title: '通读', detail: '组装全文，查跨章一致、重复、覆盖' },
    { title: '通读修改', detail: '按通读意见改各章' },
  ],
}

// args: { dir: 本地项目目录, skill: 技能目录, source: 论文原文在哪、以什么为准, chapters: [{ file: 'ch1.html', title: '第 1 章 …' }] }
const D = args.dir
const K = args.skill
const SRC = args.source
const CH = args.chapters

const BASE = `项目目录：${D}
技能目录：${K}
必读：${D}/写作规范.md（全文照做，尤其「读者和用途」和「绝对不要的东西」）、${D}/大纲.md、${D}/清单.md。
论文原文：${SRC}
只改分配给你的那一个片段文件，别的文件一律不动。不要等任何人回复，做完就返回。`

const WRITE_SCHEMA = {
  type: 'object',
  properties: {
    file: { type: 'string' },
    chars: { type: 'number', description: '中文正文字数（lint 报的）' },
    passed: { type: 'boolean', description: 'check_section.sh 最后一次退出码是否为 0' },
    last_check_output: { type: 'string', description: '最后一次 check_section.sh 输出的最后 15 行，原样贴' },
    notes: { type: 'string', description: '没解决的问题、对大纲的疑问、论文的歧义（没有写「无」）' },
  },
  required: ['file', 'chars', 'passed', 'last_check_output', 'notes'],
}
const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    instructions: { type: 'array', items: { type: 'string' }, description: '修改指令，一条一行，格式见审校要求.md' },
    coverage: { type: 'array', items: { type: 'string' }, description: '甲填：编号｜等级｜一句话；乙填空数组' },
    lint_output: { type: 'string', description: '乙填：lint 原样输出；甲可空' },
  },
  required: ['instructions', 'coverage', 'lint_output'],
}
const GLOBAL_SCHEMA = {
  type: 'object',
  properties: {
    pages: { type: 'number' },
    by_chapter: {
      type: 'array',
      items: {
        type: 'object',
        properties: { file: { type: 'string' }, instructions: { type: 'array', items: { type: 'string' } } },
        required: ['file', 'instructions'],
      },
    },
    summary: { type: 'string' },
  },
  required: ['pages', 'by_chapter', 'summary'],
}

phase('写作')
const perChapter = await pipeline(
  CH,
  c => agent(`${BASE}

你的任务：写讲义 ${c.title}，文件 ${D}/src/sections/${c.file}。
1. 读大纲里本章那一段，读清单.md 里分给本章的每一条，再读论文原文对应部分（公式、图表以原文为准）。
2. 按写作规范写这一章的 HTML 片段。讲到清单条目的地方打 <!-- cov: 编号 --> 标记。
3. 跑 bash ${K}/tools/check_section.sh ${D} ${c.file}。它会报 lint 问题和公式错误，并把截图切成 ${D}/check/${c.file.replace('.html', '')}/tile-NN.png，用 Read 看截图检查版面。
4. 有「错误」就改，重跑，直到退出码 0；「提醒」逐条看，合理的照改。最多来回 5 轮。`, { label: `写:${c.file}`, phase: '写作', schema: WRITE_SCHEMA }),

  (w, c) => parallel([
    () => agent(`${BASE}

你是「甲：对照原文审」的审校者。先读 ${K}/审校要求.md，按里面「甲」和「共同的输出格式」做。
审的是 ${c.title}，片段 ${D}/src/sections/${c.file}。其他章在 ${D}/src/sections/ 下（可能还在写，只用来查重复和前后说法）。只出修改指令，不改任何文件。`, { label: `审甲:${c.file}`, phase: '审校', schema: REVIEW_SCHEMA }),
    () => agent(`${BASE}

你是「乙：读者视角审」的审校者。先读 ${K}/审校要求.md，按里面「乙」和「共同的输出格式」做。**不要看论文原文。**
审的是 ${c.title}，片段 ${D}/src/sections/${c.file}，截图在 ${D}/check/${c.file.replace('.html', '')}/tile-NN.png（没有就先跑 bash ${K}/tools/check_section.sh ${D} ${c.file}）。只出修改指令，不改片段。`, { label: `审乙:${c.file}`, phase: '审校', schema: REVIEW_SCHEMA }),
  ]).then(rs => ({ write: w, a: rs[0], b: rs[1] })),

  (r, c) => agent(`${BASE}

你负责按审校意见修改 ${c.title}，片段 ${D}/src/sections/${c.file}。先读 ${K}/审校要求.md 的「修改的人」。

甲（对照原文）的修改指令：
${(r.a && r.a.instructions || []).join('\n') || '（无）'}

甲的清单对账：
${(r.a && r.a.coverage || []).join('\n') || '（无）'}

乙（读者视角）的修改指令：
${(r.b && r.b.instructions || []).join('\n') || '（无）'}

逐条执行（不认同的写理由）。改完跑 bash ${K}/tools/check_section.sh ${D} ${c.file} 到退出码 0，字数回到大纲上限之内。`, { label: `改:${c.file}`, phase: '修改', schema: WRITE_SCHEMA })
    .then(f => ({ file: c.file, title: c.title, write: r.write, fix: f, reviewA: r.a, reviewB: r.b })),
)

phase('通读')
const g = await agent(`${BASE}

所有章节已经写完、审完、改完。你负责全文通读。先读 ${K}/审校要求.md 的「通读」。
1. 跑 bash ${K}/tools/build_all.sh ${D}，记下 lint 结果、公式错误和 A4 页数。
2. 再跑 python3 ${K}/tools/lint.py ${D}（全文模式，含提醒），重点看「重复」「漏讲」「覆盖」。
3. 按 src/order.txt 的顺序通读 src/sections/ 下全部片段，只查跨章问题。
只出按章分组的修改指令，不改任何文件。`, { label: '通读', phase: '通读', schema: GLOBAL_SCHEMA })

phase('通读修改')
const todo = (g && g.by_chapter || []).filter(x => x.instructions && x.instructions.length)
const gfix = await parallel(todo.map(x => () => agent(`${BASE}

全文通读后，对片段 ${D}/src/sections/${x.file} 提了下面这些跨章修改指令，逐条执行（不认同的写理由）：
${x.instructions.join('\n')}

改完跑 bash ${K}/tools/check_section.sh ${D} ${x.file} 到退出码 0。`, { label: `通读改:${x.file}`, phase: '通读修改', schema: WRITE_SCHEMA })))

return { chapters: perChapter.filter(Boolean).map(c => ({ file: c.file, chars: c.fix && c.fix.chars, passed: c.fix && c.fix.passed, notes: c.fix && c.fix.notes })), global: g, globalFixes: gfix.filter(Boolean) }
