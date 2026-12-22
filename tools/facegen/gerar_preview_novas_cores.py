from PIL import Image, ImageDraw, ImageFont
import os
W,H,S=172,320,4
def F(sz,bold=False):
    p="/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
    if not os.path.exists(p): p="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p,sz*S)
def grad(c1,c2,diag=True):
    im=Image.new("RGB",(W*S,H*S))
    px=im.load()
    for y in range(H*S):
        for x in range(0,W*S,4):
            t=(x/(W*S)*0.4+y/(H*S)*0.6) if diag else y/(H*S)
            c=tuple(int(c1[i]+(c2[i]-c1[i])*t) for i in range(3))
            for dx in range(4): px[x+dx,y]=c
    return im
def txt(d,x,y,s,f,c,anchor="mm"): d.text((x*S,y*S),s,font=f,fill=c,anchor=anchor)
def pill(d,x,y,w,h,c): d.rounded_rectangle([x*S,y*S,(x+w)*S,(y+h)*S],radius=h*S//2,fill=c)
def card(d,x,y,w,h,c): d.rounded_rectangle([x*S,y*S,(x+w)*S,(y+h)*S],radius=12*S,fill=c)
def base(bg,accent,label,val):
    im=bg; d=ImageDraw.Draw(im,"RGBA")
    pill(d,18,14,58,20,(255,255,255,35)); txt(d,47,24,"22/12",F(12,True),(255,255,255))
    pill(d,96,14,58,20,accent); txt(d,125,24,"TER",F(12,True),(10,10,20))
    txt(d,86,78,"19:32",F(46,True),(255,255,255))
    d.rounded_rectangle([46*S,108*S,126*S,112*S],radius=2*S,fill=accent)
    card(d,14,126,68,64,(0,0,0,90)); card(d,90,126,68,64,(0,0,0,90))
    txt(d,48,140,"PASSOS",F(9,True),accent); txt(d,48,164,"8432",F(20,True),(255,255,255))
    txt(d,124,140,"PULSO",F(9,True),(255,120,140)); txt(d,124,164,"72",F(20,True),(255,255,255)); txt(d,124,182,"bpm",F(9),(200,200,200))
    card(d,14,202,144,44,(0,0,0,90))
    txt(d,52,224,label,F(12,True),accent); txt(d,122,224,val,F(18,True),(255,255,255))
    card(d,14,258,144,30,(0,0,0,90))
    d.rounded_rectangle([24*S,270*S,104*S,276*S],radius=3*S,fill=(255,255,255,60))
    d.rounded_rectangle([24*S,270*S,92*S,276*S],radius=3*S,fill=(80,230,120))
    txt(d,132,273,"85%",F(13,True),(255,255,255))
    txt(d,86,306,"KUSTER GAMES",F(9,True),(255,255,255,180))
    return im
faces=[]
# 1 autoral: aurora teal/violeta
faces.append(("autoral-aurora",base(grad((4,30,40),(40,10,70)),(0,255,200),"KCAL","386")))
# 2 vermelho magma
faces.append(("magma",base(grad((40,4,4),(120,20,0)),(255,170,0),"SEG.","45")))
# 3 verde floresta/lima
faces.append(("floresta",base(grad((4,40,20),(10,80,40)),(170,255,60),"KCAL","386")))
# 4 rosa/sakura claro escuro
faces.append(("sakura",base(grad((50,10,40),(110,30,70)),(255,150,200),"SEG.","45")))
sheet=Image.new("RGB",(W*S*4+50,H*S+80),(15,15,20))
d=ImageDraw.Draw(sheet)
names=["AUTORAL AURORA","MAGMA","FLORESTA","SAKURA"]
for i,(slug,im) in enumerate(faces):
    im.save(f"./preview-novas-{slug}.png")
    im.resize((W,H)).convert("RGB").save(f"./preview-novas-{slug}-172.png")
    x=10+i*(W*S+10); sheet.paste(im,(x,10))
    d.text((x+W*S//2,H*S+40),names[i],font=F(14,True),fill=(255,255,255),anchor="mm")
sheet.save("./preview-novas-cores-todas.png")
print("ok")
