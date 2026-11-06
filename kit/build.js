// 用法：node build.js <src 目录> <输出.html>
// src 目录里：order.txt（每行一个片段文件名；「#h2 标题」插入一个章标题；# 开头的其他行忽略）、sections/*.html、
//   title.txt（讲义标题，一行）、可选 macros.json（论文自定义宏，{"\\R": "\\mathbb{R}"}）、可选 template.html（不放就用本脚本旁边的）。
// 公式用 KaTeX 预排（字体内嵌）；片段里的 HTML 注释（如 <!-- cov: D1 -->）组装时删掉。公式出错 → 退出码 2。
const fs = require('fs')
const path = require('path')
const katex = require('katex')

const [, , SRC, OUT] = process.argv
if (!SRC || !OUT) { console.error('用法：node build.js <src 目录> <输出.html>'); process.exit(1) }
const KDIST = path.join(__dirname, 'node_modules/katex/dist')
const errors = []
const macrosPath = path.join(SRC, 'macros.json')
const MACROS = fs.existsSync(macrosPath) ? JSON.parse(fs.readFileSync(macrosPath, 'utf8')) : {}

function decodeEntities(s) {
  return s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&')
}

function renderMath(html, where) {
  const keep = []
  html = html.replace(/<(pre|code|svg|script|style)\b[\s\S]*?<\/\1>/gi, m => { keep.push(m); return `\u0000${keep.length - 1}\u0000` })
  const tex = (src, display) => {
    const t = decodeEntities(src.trim())
    try {
      return katex.renderToString(t, { displayMode: display, throwOnError: true, strict: 'ignore', output: 'htmlAndMathml', trust: false, macros: { ...MACROS } })
    } catch (e) {
      errors.push(`${where}: ${e.message}\n    ${t.slice(0, 160)}`)
      return `<span class="tex-err">${src}</span>`
    }
  }
  const P = '[，。；：、）！？」]*'
  html = html.replace(/\$\$([\s\S]+?)\$\$/g, (_, t) => tex(t, true))
  html = html.replace(/\\\[([\s\S]+?)\\\]/g, (_, t) => tex(t, true))
  html = html.replace(new RegExp('(?<!\\\\)\\$([^\\$\\n]+?)\\$(' + P + ')', 'g'), (_, t, pu) => (pu && t.length < 40 ? '<span class="nobr">' + tex(t, false) + pu + '</span>' : tex(t, false) + pu))
  html = html.replace(new RegExp('\\\\\\(([\\s\\S]+?)\\\\\\)(' + P + ')', 'g'), (_, t, pu) => (pu && t.length < 40 ? '<span class="nobr">' + tex(t, false) + pu + '</span>' : tex(t, false) + pu))
  html = html.replace(/\\\$/g, '$')
  html = html.replace(/\u0000(\d+)\u0000/g, (_, i) => keep[+i])
  return html
}

let body = ''
const toc = []
let hid = 0
const order = fs.readFileSync(path.join(SRC, 'order.txt'), 'utf8').split('\n').map(s => s.trim()).filter(Boolean)
for (const line of order) {
  if (line.startsWith('#h2 ')) { body += `\n<h2>${line.slice(4)}</h2>\n`; continue }
  if (line.startsWith('#')) continue
  let h = fs.readFileSync(path.join(SRC, 'sections', line), 'utf8')
  h = h.replace(/<!--[\s\S]*?-->/g, '')
  h = renderMath(h, line)
  body += `\n<section class="sec">\n${h}\n</section>\n`
}

body = body.replace(/<h([23])(\s[^>]*)?>([\s\S]*?)<\/h\1>/g, (m, lvl, attrs, inner) => {
  const id = 's' + (++hid)
  toc.push({ lvl: +lvl, id, text: inner.replace(/<[^>]+>/g, '').trim() })
  const a = (attrs || '').replace(/\sid="[^"]*"/, '')
  return `<h${lvl} id="${id}"${a}>${inner}</h${lvl}>`
})

let tocHtml = '', open = false
for (const t of toc) {
  if (t.lvl === 2) { if (open) tocHtml += '</ol></li>'; tocHtml += `<li><a href="#${t.id}">${t.text}</a><ol>`; open = true }
  else tocHtml += `<li><a href="#${t.id}">${t.text}</a></li>`
}
if (open) tocHtml += '</ol></li>'

let css = fs.readFileSync(path.join(KDIST, 'katex.min.css'), 'utf8')
css = css.replace(/src:url\(fonts\/([^)]+?)\.woff2\) format\("woff2"\)(,url\([^)]+\) format\("[^"]+"\))*/g, (m, name) => {
  const b64 = fs.readFileSync(path.join(KDIST, 'fonts', name + '.woff2')).toString('base64')
  return `src:url(data:font/woff2;base64,${b64}) format("woff2")`
})

const tplPath = fs.existsSync(path.join(SRC, 'template.html')) ? path.join(SRC, 'template.html') : path.join(__dirname, 'template.html')
const titlePath = path.join(SRC, 'title.txt')
const title = fs.existsSync(titlePath) ? fs.readFileSync(titlePath, 'utf8').trim() : '论文精读讲义'
let tpl = fs.readFileSync(tplPath, 'utf8')
tpl = tpl.replace('/*KATEX_CSS*/', () => css).replace('<!--TOC-->', () => tocHtml).replace('<!--BODY-->', () => body).split('<!--TITLE-->').join(title)
fs.mkdirSync(path.dirname(OUT), { recursive: true })
fs.writeFileSync(OUT, tpl)
console.log(`写出 ${OUT}，${(tpl.length / 1024).toFixed(0)} KB，目录 ${toc.length} 项`)
if (errors.length) { console.log(`公式错误 ${errors.length} 处：\n` + errors.join('\n')); process.exitCode = 2 }
