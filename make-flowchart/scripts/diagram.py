"""Create the white diagram and composite its exterior over the supplied grid."""
import argparse
import json
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageOps

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
DEFAULT_GRID = ASSETS / '空白网格.png'
S = 3

def font_path(user):
    candidates = [user] if user else [
        Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/msyh.ttc',
        '/System/Library/Fonts/PingFang.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
    ]
    for p in candidates:
        if Path(p).is_file():
            return str(p)
    raise ValueError('没有找到中文字体，请用 --font 指定支持中文的字体文件。')

def fit_label(g, value, width, height, size, face):
    if not isinstance(value,str) or not value.strip():
        raise ValueError('节点文字不能为空。')
    for n in range(size,16,-1):
        f=ImageFont.truetype(face,n*S)
        bb=g.multiline_textbbox((0,0),value,font=f,spacing=6*S,align='center')
        if bb[2]-bb[0] <= (width-20)*S and bb[3]-bb[1] <= (height-12)*S:
            return f,bb
    raise ValueError('文字超出节点，请换行、精简文字或拆图：'+value)

def draw(spec,face):
    w,h=1302,781
    img=Image.new('RGB',(w*S,h*S),'white')
    g=ImageDraw.Draw(img)
    def box(x,y,bw,bh,value,size=24):
        corners=[round(t*S) for t in (x-bw/2,y-bh/2,x+bw/2,y+bh/2)]
        g.rounded_rectangle(corners,radius=8*S,outline='black',fill='white',width=7)
        f,(l,t,r,b)=fit_label(g,value,bw,bh,size,face)
        g.multiline_text((x*S-(l+r)/2,y*S-(t+b)/2),value,font=f,fill='black',spacing=6*S,align='center')
    def line(x,y,X,Y):
        g.line(tuple(round(t*S) for t in (x,y,X,Y)),fill='black',width=8)
    def tip(x,y,dx,dy):
        g.polygon([(round(a*S),round(b*S)) for a,b in [(x,y),(x-12*dx+6*dy,y-12*dy-6*dx),(x-12*dx-6*dy,y-12*dy+6*dx)]],fill='black')
    def down(x,y,Y):
        line(x,y,x,Y)
        tip(x,Y,0,1)
    if spec['type']=='wiring':
        rows=spec['rows']
        heads=spec['headers']
        if len(heads)!=3 or not 1<=len(rows)<=8:
            raise ValueError('接线图需 3 个列名、1 至 8 行。更多信号请分组。')
        centers=(244,651,1058)
        box(651,65,660,72,spec['title'],27)
        down(651,101,134)
        for x,v in zip(centers,heads):
            box(x,165,334,62,v,25)
        step=min(104,552/len(rows))
        for i,row in enumerate(rows):
            left,middle,right,direction=row
            if direction not in ('in','out','both','line'):
                raise ValueError('方向须为 in、out、both 或 line。')
            y=214+step*(i+.5)
            for x,v in zip(centers,(left,middle,right)):
                box(x,y,334,min(66,step-12),v)
            line(411,y,484,y)
            line(818,y,891,y)
            if direction in ('out','both'):tip(412,y,-1,0)
            if direction in ('in','both'):tip(483,y,1,0)
    elif spec['type']=='flow':
        steps=spec['steps']
        lanes=spec['lanes']
        if not 1<=len(steps)<=3 or not 1<=len(lanes)<=4 or any(not c for c in lanes):
            raise ValueError('流程图支持 1 至 3 个公共节点和 1 至 4 列非空分支。')
        top=29
        for i,v in enumerate(steps):
            if i:down(651,top-30,top)
            box(651,top+35,854,70,v,26)
            top+=100
        bh=top+36
        n=len(lanes)
        step=min(1082/n,665)
        xs=[651+(i-(n-1)/2)*step for i in range(n)]
        count=max(map(len,lanes))
        max_height=min(84,(753-bh-27*(count-1))/count)
        if max_height<48:raise ValueError('分支过长，请将流程拆成多张图。')
        line(651,top-30,651,top)
        if n>1:line(xs[0],top,xs[-1],top)
        for x,steps_in_lane in zip(xs,lanes):
            down(x,top,bh)
            y=bh
            for j,v in enumerate(steps_in_lane):
                height=min(max_height,64 if '\n' not in v else 84)
                if j:
                    down(x,y,y+27)
                    y+=27
                box(x,y+height/2,step-24,height,v,25 if j==0 else 24)
                y+=height
    else:
        raise ValueError('type 应为 flow 或 wiring。')
    return img

def flatten(im):
    layer=ImageOps.exif_transpose(im).convert('RGBA')
    base=Image.new('RGB',layer.size,'white')
    base.paste(layer,mask=layer.getchannel('A'))
    return base

def compose(ink,bg,keep=False):
    # Only exterior white is removed. Interior white remains opaque, including closed nodes.
    im=flatten(ink)
    grid=flatten(bg)
    if keep:
        grid=ImageOps.fit(grid,im.size,method=Image.Resampling.LANCZOS)
    else:
        w,h=grid.size
        rect=ImageChops.invert(im.convert('L')).point(lambda v:255 if v>65 else 0).getbbox()
        if rect is None:raise ValueError('输入图为空白。')
        im=im.crop(rect)
        scale=min(w*0.92/im.width,h*0.928/im.height)
        W,H=max(1,round(im.width*scale)),max(1,round(im.height*scale))
        im=im.resize((W,H),Image.Resampling.LANCZOS)
    boundary=ImageOps.expand(im.convert('L'),border=2,fill=255).point(lambda v:255 if v>128 else 0)
    ImageDraw.floodfill(boundary,(0,0),128)
    inside=boundary.crop((2,2,im.width+2,im.height+2)).point(lambda v:0 if v==128 else 255)
    if not ImageChops.invert(im.convert('L')).getbbox():raise ValueError('输入图为空白。')
    x=(grid.width-im.width)//2
    y=(grid.height-im.height)//2
    region=grid.crop((x,y,x+im.width,y+im.height))
    merged=ImageChops.darker(im,Image.composite(Image.new('RGB',im.size,'white'),region,inside))
    grid.paste(merged,(x,y))
    return grid

def main():
    p=argparse.ArgumentParser(description='按两种图片模板生成黑白框图，或把已有白底框图放上网格。')
    p.add_argument('source',type=Path,help='模板 JSON 或未铺网格的白底框图')
    p.add_argument('output',type=Path,help='网格成图 PNG')
    p.add_argument('--plain',type=Path,help='另存白底 PNG')
    p.add_argument('--canvas',type=Path,default=DEFAULT_GRID)
    p.add_argument('--font')
    p.add_argument('--keep-size',action='store_true',help='沿用已有图的像素尺寸和内容位置')
    args=p.parse_args()
    try:
        targets=[args.output]+([args.plain] if args.plain else [])
        if len({a.resolve() for a in targets})!=len(targets):
            raise ValueError('白底图与网格图必须使用不同路径。')
        for a in targets:
            if a.suffix.lower()!='.png' or a.exists():
                raise ValueError('请使用新的 PNG 输出路径：'+str(a))
        if args.source.suffix.lower()=='.json':
            spec=json.loads(args.source.read_text(encoding='utf-8-sig'))
            ink=draw(spec,font_path(args.font))
            if args.keep_size:
                ink=ink.resize((1302,781),Image.Resampling.LANCZOS)
        else:
            with Image.open(args.source) as src:
                ink=flatten(src)
        with Image.open(args.canvas) as canvas:
            result=compose(ink,canvas,args.keep_size)
        for dest,im in [(args.output,result),(args.plain,ink)]:
            if dest:
                dest.parent.mkdir(parents=True,exist_ok=True)
                with dest.open('xb') as f:im.save(f,format='PNG',optimize=True)
                print(dest,im.size)
    except (OSError,KeyError,ValueError,TypeError) as e:p.error(str(e))

if __name__=='__main__':
    main()
