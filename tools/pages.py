# 用法：python3 pages.py <论文.pdf> <输出目录> [缩放=1.6]
# 每页存一张 PNG（看公式、图表以它为准）和一份文字（抽出的文字会丢负号、求和号，只当索引用）。
import fitz, os, sys
pdf, out = sys.argv[1], sys.argv[2]
z = float(sys.argv[3]) if len(sys.argv) > 3 else 1.6
os.makedirs(out, exist_ok=True)
d = fitz.open(pdf)
for i, p in enumerate(d, 1):
    p.get_pixmap(matrix=fitz.Matrix(z, z)).save(f'{out}/p{i:02d}.png')
    open(f'{out}/p{i:02d}.txt', 'w', encoding='utf-8').write(p.get_text())
print(f'{d.page_count} 页 → {out}/p01.png …')
