#!/usr/bin/env python3
"""Prévias das 4 faces: hora menor + clima compacto (ícone+temp) + estresse.

Clima e estresse: slots DESCONHECIDOS -> "--°"/"--" estáticos no
fundo (placeholder honesto, não atualiza). Dinâmicos: data, semana,
hora, passos, batimento, bateria. Só prévias, nenhum .bin/APK.
"""
import math
from pathlib import Path
import gerar_preview_faces as f
import gerar_preview_melhorada as base

HERE = Path(__file__).resolve().parent
W, H, SS = 172, 320, f.SS
WHITE = f.WHITE

def icon_stress(im, cx, cy, size, color):
    """Onda calma dentro de círculo (símbolo de estresse/relaxamento)."""
    d = f.draw(im); r = size/2
    d.ellipse([f.S(cx-r), f.S(cy-r), f.S(cx+r), f.S(cy+r)],
              outline=color+(255,), width=round(f.S(1.6)))
    pts=[]
    for i in range(41):
        x = cx - r*0.62 + (r*1.24)*i/40
        y = cy + math.sin(i/40*math.pi*2)*r*0.30
        pts.append((f.S(x), f.S(y)))
    d.line(pts, fill=color+(255,), width=round(f.S(2)), joint="curve")

def minimal():
    im = f.bg_canvas([(0,(8,10,14)),(1,(0,0,0))], "vert")
    blue=(96,180,255); soft=(203,213,225); muted=(128,140,155)
    f.text(im,(58,30),"22/12",f.DISPLAY_MD,15,soft+(255,))
    f.card(im,(92,20,140,39),9,(13,32,54,255),(30,64,110,255))
    f.text(im,(116,30),"TER",f.DISPLAY_SB,12,blue+(255,),tracking=1)
    f.text(im,(86,72),"19:32",f.DISPLAY_SB,40,WHITE+(255,),tracking=1)
    f.icon_sun_cloud(im,66,104,0.72)
    f.text(im,(102,106),"--°",f.DISPLAY_SB,17,(255,224,150,255))
    f.card(im,(28,124,144,126),1,(100,116,139,160))
    # passos
    f.ring(im,44,152,24,5,0.84,[(0,base.BLUE_DEEP),(1,blue)],track=(24,42,66,255))
    f.icon_steps(im,44,152,20,blue)
    f.text(im,(112,152),"8432",f.DISPLAY_SB,27,WHITE+(255,))
    # batimento
    f.icon_heart(im,44,202,34,(255,140,160),(255,84,112))
    f.text(im,(96,202),"72",f.DISPLAY_SB,27,WHITE+(255,))
    f.text(im,(124,207),"bpm",f.DISPLAY_MD,11,muted+(255,),anchor="lm")
    # estresse placeholder
    icon_stress(im,44,248,30,(74,222,160))
    f.text(im,(74,248),"ESTRESSE",f.DISPLAY_SB,10,(140,200,180,255),anchor="lm",tracking=1.5)
    f.text(im,(140,248),"--",f.DISPLAY_SB,24,muted+(255,))
    # bateria
    f.progress_bar(im,(34,282,104,290),0.85,[(0,(22,163,120)),(1,(74,222,160))],track=(40,50,66,255))
    f.text(im,(126,287),"85%",f.DISPLAY_MD,15,soft+(255,))
    return im

def vibrante():
    im = f.bg_canvas([(0,(43,6,110)),(0.42,(168,24,150)),(0.72,(238,62,110)),(1,(255,122,24))])
    f.glow(im,158,34,62,(0,220,255),90); f.glow(im,8,300,70,(255,214,0),80)
    glass=(24,8,56,168); line=(235,225,255,255)
    f.card(im,(10,12,84,39),13,glass,line)
    f.text(im,(47,26),"22/12",f.DISPLAY_SB,15,WHITE+(255,))
    f.card(im,(92,12,162,39),13,(255,214,0,235))
    f.text(im,(127,26),"TER",f.DISPLAY_XB,14,(74,20,110,255),tracking=2)
    f.gradient_text(im,(86,74),"19:32",f.DISPLAY_BLK,46,
        [(0.08,(0,229,255)),(0.42,(255,255,255)),(0.68,(255,240,170)),(0.95,(255,196,0))])
    f.card(im,(52,100,120,104),2,(255,255,255,255),
        grad_stops=[(0,(0,229,255)),(0.35,(0,255,170)),(0.65,(255,214,0)),(1,(255,64,160))])
    f.card(im,(48,110,124,134),12,glass,line)
    f.icon_sun_cloud(im,70,120,0.68)
    f.text(im,(102,123),"--°",f.DISPLAY_XB,16,(255,236,170,255))
    # cartões
    f.card(im,(10,138,82,214),16,glass,(0,229,255,255))
    f.text(im,(19,152),"PASSOS",f.DISPLAY_SB,8.5,(140,240,255,255),anchor="lm",tracking=1.2)
    f.icon_steps(im,68,152,17,(0,229,255))
    f.text(im,(46,180),"8432",f.DISPLAY_XB,24,WHITE+(255,))
    f.progress_bar(im,(19,198,73,205),0.84,[(0,(0,180,255)),(1,(0,255,190))])
    f.card(im,(90,138,162,214),16,glass,(255,110,170,255))
    f.text(im,(99,152),"PULSO",f.DISPLAY_SB,8.5,(255,180,205,255),anchor="lm",tracking=1.2)
    f.icon_heart(im,148,152,16,(255,170,190),(255,64,110))
    f.text(im,(114,180),"72",f.DISPLAY_XB,24,WHITE+(255,))
    f.text(im,(133,184),"bpm",f.DISPLAY_MD,10.5,(255,200,220,255),anchor="lm")
    f.progress_bar(im,(99,198,153,205),0.62,[(0,(255,140,60)),(1,(255,64,140))])
    # estresse largo
    f.card(im,(10,224,162,258),17,glass,(120,255,200,255))
    icon_stress(im,34,241,26,(120,255,200))
    f.text(im,(54,241),"ESTRESSE",f.DISPLAY_SB,11,(190,255,225,255),anchor="lm",tracking=1.5)
    f.text(im,(140,241),"--",f.DISPLAY_XB,22,(220,230,240,255))
    # bateria
    f.card(im,(10,266,162,294),14,glass,line)
    f.icon_bolt(im,28,280,17,(255,214,0))
    f.progress_bar(im,(42,275,116,285),0.85,[(0,(0,230,140)),(1,(190,255,60))],track=(255,255,255,60))
    f.text(im,(140,281),"85%",f.DISPLAY_XB,15,WHITE+(255,))
    return im

def elegante():
    im = f.bg_canvas([(0,(21,23,31)),(0.55,(10,11,17)),(1,(4,5,8))],"radial")
    gold=(212,175,105); champ=(240,222,180); soft=(232,234,240); muted=(150,152,165)
    d=f.draw(im)
    d.rounded_rectangle([f.S(7),f.S(7),f.S(W-8),f.S(H-8)],f.S(18),outline=(148,124,74,255),width=SS)
    f.text(im,(86,34),"TER · 22/12",f.DISPLAY_RG,13.5,champ+(255,),tracking=3)
    for x0,x1 in ((34,76),(96,138)):
        d.line([f.S(x0),f.S(54),f.S(x1),f.S(54)],fill=(138,114,68,255),width=SS)
    d.polygon([(f.S(86),f.S(50)),(f.S(90),f.S(54)),(f.S(86),f.S(58)),(f.S(82),f.S(54))],fill=gold+(255,))
    f.gradient_text(im,(86,92),"19:32",f.DISPLAY_XL,48,
        [(0.15,(255,255,255)),(0.85,champ)],tracking=1,shadow=(0,0,0,120))
    f.icon_sun_cloud(im,68,132,0.68,sun=(232,196,120),sun_deep=(196,152,76),cloud=(244,240,232),cloud_sh=(196,190,175))
    f.text(im,(102,134),"--°",f.DISPLAY_LT,17,champ+(255,))
    d.line([f.S(34),f.S(152),f.S(138),f.S(152)],fill=(112,92,56,255),width=SS)
    # grade 2x2: passos, bpm, estresse, bateria
    cells=[(48,180,"8432","PASSOS"),(124,180,"72","BPM"),
           (48,242,"--","ESTRESSE"),(124,242,"85%","BATERIA")]
    f.icon_steps(im,48,178,20,gold)
    f.icon_heart(im,124,178,19,(240,214,160),(196,152,76))
    icon_stress(im,48,232,22,gold)
    f.icon_battery(im,124,232,28,14,0.85,gold,champ)
    for cx,cy,val,label in cells:
        f.text(im,(cx,cy+22),val,f.DISPLAY_MD,18,soft+(255,))
        f.text(im,(cx,cy+42),label,f.DISPLAY_RG,8,muted+(255,),tracking=1.6)
    d.line([f.S(86),f.S(166),f.S(86),f.S(286)],fill=(78,66,44,255),width=SS)
    d.line([f.S(28),f.S(230),f.S(144),f.S(230)],fill=(78,66,44,255),width=SS)
    f.text(im,(86,300),"KUSTER",f.DISPLAY_RG,9.5,(186,154,96,255),tracking=5)
    return im

def esportiva():
    im = f.bg_canvas([(0,(10,18,34)),(0.6,(5,10,20)),(1,(2,4,10))],"vert")
    lime=(163,255,18); cyan=(0,220,255); orange=(255,140,0); pink=(255,45,120)
    for i,col in enumerate((lime,cyan,pink)):
        x=76+i*11
        f.translucent_polygon(im,[(x+12,4),(x+18,4),(x,40),(x-6,40)],col+(215,))
    f.text(im,(12,24),"22/12",f.COND_SB,17,WHITE+(255,),anchor="lm")
    f.card(im,(112,12,160,37),8,(163,255,18,26),lime+(255,),width=1.3)
    f.text(im,(136,25),"TER",f.COND_XB_IT,15,lime+(255,),tracking=1.5)
    f.gradient_text(im,(86,70),"19:32",f.COND_XB_IT,50,[(0,(255,255,255)),(1,(210,235,255))],shadow=(0,0,0,130))
    f.card(im,(14,98,104,103),2.5,(255,255,255,255),grad_stops=[(0,lime),(1,cyan)])
    f.card(im,(110,98,132,103),2.5,pink+(255,))
    f.card(im,(52,108,120,130),9,(16,28,48,225),(90,140,200,255))
    f.icon_sun_cloud(im,70,117,0.66)
    f.text(im,(100,120),"--°",f.COND_XB_IT,16,(255,224,130,255))
    # anéis
    f.ring(im,46,172,38,8,0.84,[(0,lime),(1,cyan)])
    f.icon_steps(im,46,150,19,lime)
    f.text(im,(46,173),"8432",f.COND_BD,21,WHITE+(255,))
    f.text(im,(46,190),"PASSOS",f.COND_SB,8.5,(170,230,160,255),tracking=1.6)
    f.ring(im,126,172,38,8,0.62,[(0,orange),(1,pink)])
    f.icon_heart(im,126,150,17,(255,170,190),pink)
    f.text(im,(126,173),"72",f.COND_BD,25,WHITE+(255,))
    f.text(im,(126,190),"BPM",f.COND_SB,8.5,(255,180,200,255),tracking=1.6)
    # estresse
    f.card(im,(10,224,162,254),10,(16,28,48,225),(90,200,160,255))
    icon_stress(im,34,239,24,(120,255,200))
    f.text(im,(56,239),"ESTRESSE",f.COND_SB,12,(190,255,225,255),anchor="lm",tracking=2)
    f.text(im,(146,239),"--",f.COND_XB_IT,22,(220,230,240,255),anchor="rm")
    # bateria
    f.icon_bolt(im,17,274,16,lime)
    f.text(im,(27,274),"BATERIA",f.COND_SB,10.5,(170,195,220,255),anchor="lm",tracking=2)
    f.text(im,(160,274),"85%",f.COND_XB_IT,17,WHITE+(255,),anchor="rm")
    f.progress_bar(im,(12,286,160,296),0.85,[(0,(0,220,140)),(1,lime)],track=(40,58,84,255))
    f.text(im,(86,310),"KUSTER SPORT",f.COND_SB,9,(150,175,205,255),tracking=3)
    return im

def main():
    f.save_face("preview-clima-compacto-minimal", minimal())
    f.save_face("preview-clima-compacto-vibrante", vibrante())
    f.save_face("preview-clima-compacto-elegante", elegante())
    f.save_face("preview-clima-compacto-esportiva", esportiva())

if __name__ == "__main__":
    main()
