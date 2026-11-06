import fitz,sys
png,outdir,tile_px=sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 1300
native=fitz.Pixmap(png)
doc=fitz.open(png); pg=doc[0]; W,H=pg.rect.width,pg.rect.height
zoom=native.width/W
# 找最后一行有内容的位置，裁掉底部空白（右侧 220px 有固定按钮，不算）
# 遇到一大段连续背景就停：无头 Chrome 偶尔在长图最底部画出目录框的残影，不能当成正文末尾
bg=native.pixel(5,5); last=0; gap=0
step=max(1,native.height//3000)
for y in range(0,native.height,step):
    if any(native.pixel(x,y)!=bg for x in range(0,native.width-220,7)): last=y; gap=0
    else:
        gap+=step
        if last and gap>=1200: break
end=min(H,(last+40)/zoom); th=tile_px/zoom; n=0; y=0
while y<end:
    n+=1
    pg.get_pixmap(matrix=fitz.Matrix(zoom,zoom),clip=fitz.Rect(0,y,W,min(end,y+th))).save(f'{outdir}/tile-{n:02d}.png'); y+=th
print(f'{n} 张截图：{outdir}/tile-01.png … tile-{n:02d}.png')
