#!/usr/bin/env python3
"""Prévia Kuster Minimal COM CLIMA (pedido Everson 2026-12-22).
Só design: slot de clima no firmware ainda desconhecido.
Valores de exemplo: 22/12 TER, 19:32, 28° ensolarado, 8432 passos,
72 bpm, bateria 85%."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import gerar_preview_melhorada as base

HERE = Path(__file__).resolve().parent
SS = base.SS
AMBER = (255, 196, 64); AMBER_DEEP = (245, 158, 11)
CLOUD = (226, 238, 250); CLOUD_SH = (148, 184, 220)

def weather_icon(w=34, h=30):
    im = base.canvas(w, h); d = ImageDraw.Draw(im)
    # sol com raios suaves atrás, canto superior esquerdo
    cx, cy, r = 12*SS, 11*SS, 6.5*SS
    import math
    for a in range(0, 360, 45):
        x1 = cx + (r+2*SS)*math.cos(math.radians(a)); y1 = cy + (r+2*SS)*math.sin(math.radians(a))
        x2 = cx + (r+4.5*SS)*math.cos(math.radians(a)); y2 = cy + (r+4.5*SS)*math.sin(math.radians(a))
        d.line([x1,y1,x2,y2], fill=AMBER, width=2*SS)
    for rr in range(int(r), 0, -1):
        d.ellipse([cx-rr, cy-rr, cx+rr, cy+rr], fill=base.lerp(AMBER_DEEP, (255,224,130), 1-rr/r))
    # nuvem arredondada com gradiente via máscara
    mask = Image.new("L", (w*SS, h*SS), 0); md = ImageDraw.Draw(mask)
    md.ellipse([10*SS,14*SS,24*SS,27*SS], fill=255)
    md.ellipse([17*SS,11*SS,31*SS,26*SS], fill=255)
    md.rounded_rectangle([9*SS,19*SS,32*SS,28*SS], 4*SS, fill=255)
    grad = Image.new("RGB", (w*SS, h*SS)); gd = ImageDraw.Draw(grad)
    for y in range(h*SS):
        gd.line([0,y,w*SS,y], fill=base.lerp(CLOUD, CLOUD_SH, y/(h*SS)))
    im.paste(grad, (0,0), mask)
    return base.finish(im, w, h)

def background():
    W,H = 172,320
    im = base.canvas(W,H); d = ImageDraw.Draw(im)
    for cy in (70, 88):  # hora y=52..100
        d.ellipse([(86-3.2)*SS,(cy-3.2)*SS,(86+3.2)*SS,(cy+3.2)*SS], fill=base.SOFT)
    # pílula do clima centrada y=112..140
    d.rounded_rectangle([38*SS,112*SS,134*SS,140*SS], 14*SS,
                        fill=(26,24,16), outline=(92,72,28), width=SS)
    # divisor fade y=154
    for x in range(26,147):
        t = 1-abs(x-86)/60
        col = base.lerp((10,13,18),(100,116,139), max(t,0)**1.5)
        d.line([x*SS,154*SS,x*SS,154*SS+SS-1], fill=col)
    im = base.finish(im,W,H)
    icon = Image.new("RGB",(172,320),(0,0,0)); icon.paste(weather_icon(),(46,111))
    temp = Image.new("RGB",(172,320),(0,0,0))
    temp.paste(base.text_cell(34,22,"28°",base.DISPLAY_SB,19,(255,224,150)),(82,115))
    im = ImageChops.lighter(ImageChops.lighter(im,icon),temp)
    im.paste(base.heart_img(), (30,214))
    im.paste(base.text_cell(30,16,"bpm",base.DISPLAY_MD,11,base.MUTED),(118,227))
    return im

def compose(bg, a):
    im = bg.copy()
    def put(n,i,x,y): im.paste(a[n][i],(x,y))
    def num(n,v,x,y,places):
        s=str(v).rjust(places); w=a[n][0].width
        for i,ch in enumerate(s):
            if ch!=" ": put(n,int(ch),x+i*w,y)
    num("date_digits",22,30,20,2); put("date_sep",0,50,20)
    num("date_digits",12,56,20,2); put("weekday",1,86,20)
    for x,dig in ((10,1),(44,9),(96,3),(130,2)): put("time_digits",dig,x,52)
    put("steps_ring",8,30,164); num("small_digits",8432,76,171,5)
    num("small_digits",72,76,221,3)
    put("battery_bar",9,34,282); num("battery_digits",85,90,278,3)
    put("percent",0,122,278)
    return im

def main():
    face = compose(background(), base.build_arrays()).convert("RGB")
    px = face.load()
    for y in range(face.height):
        for x in range(face.width):
            r,g,b = px[x,y]
            px[x,y]=((r>>3)*255//31,(g>>2)*255//63,(b>>3)*255//31)
    face.save(HERE/"preview-clima-172.png")
    face.resize((688,1280), Image.LANCZOS).save(HERE/"preview-clima.png")
    print("ok", HERE/"preview-clima.png")

if __name__=="__main__": main()
