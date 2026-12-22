#!/usr/bin/env python3
"""Prévia única 'tudo que dá' — pedido Everson 2026-12-22.
Hora+segundos, data/semana, passos, batimento, calorias,
estresse/SpO2 (candidato 583, placeholder --) e bateria.
Só prévia, nenhum .bin/APK. Valores são exemplos."""
from pathlib import Path
from PIL import Image
import gerar_preview_faces as f
from gerar_preview_sem_clima_variadas import icon_flame
from gerar_preview_sem_clima_estresse import icon_stress

HERE = Path(__file__).resolve().parent
W, H, SS = 172, 320, f.SS
WHITE = f.WHITE

def tudo():
    im = f.bg_canvas([(0,(2,8,28)),(0.55,(3,18,54)),(1,(0,0,0))], "vert")
    f.glow(im, 155, 40, 60, (0,180,255), 70)
    f.glow(im, 8, 300, 60, (140,0,255), 60)
    cyan, lime, pink, orange = (0,229,255),(163,255,18),(255,64,140),(255,140,0)
    glass, line = (4,16,44,190),(90,190,255,255)
    # data/semana
    f.card(im,(10,10,84,36),12,glass,line)
    f.text(im,(47,24),"22/12",f.DISPLAY_SB,14,WHITE+(255,))
    f.card(im,(92,10,162,36),12,(0,229,255,235))
    f.text(im,(127,24),"TER",f.DISPLAY_XB,13,(2,20,50,255),tracking=2)
    # hora + segundos
    f.gradient_text(im,(72,72),"19:32",f.DISPLAY_BLK,48,
        [(0,(140,240,255)),(0.5,(255,255,255)),(1,(170,200,255))])
    f.text(im,(148,88),"45",f.DISPLAY_XB,19,cyan+(255,))
    f.text(im,(150,62),"SEG",f.DISPLAY_SB,8,(140,240,255,255),tracking=1.5)
    f.card(im,(44,102,128,107),2.5,(255,255,255,255),
        grad_stops=[(0,cyan),(0.35,lime),(0.65,(255,214,0)),(1,pink)])
    # grade 2x2
    cells=[(10,118,82,188,cyan,"PASSOS","8432"),(90,118,162,188,pink,"PULSO","72"),
           (10,196,82,266,orange,"KCAL","386"),(90,196,162,266,lime,"ESTRES.","--")]
    for x0,y0,x1,y1,col,label,val in cells:
        f.card(im,(x0,y0,x1,y1),15,glass,col+(255,))
        f.text(im,(x0+9,y0+13),label,f.DISPLAY_SB,8.5,col+(255,),anchor="lm",tracking=1.1)
        f.text(im,((x0+x1)//2,y0+42),val,f.DISPLAY_XB,24,WHITE+(255,))
    f.icon_steps(im,68,131,16,cyan)
    f.icon_heart(im,148,131,15,(255,170,205),pink)
    icon_flame(im,68,209,18,orange)
    icon_stress(im,148,209,20,lime)
    f.text(im,(126,252),"SpO2?",f.DISPLAY_MD,9,(190,255,210,255))
    # bateria
    f.card(im,(10,274,162,302),13,glass,line)
    f.icon_bolt(im,28,288,16,(255,214,0))
    f.progress_bar(im,(42,283,116,293),0.85,[(0,(0,230,140)),(1,lime)],track=(255,255,255,55))
    f.text(im,(140,289),"85%",f.DISPLAY_XB,14,WHITE+(255,))
    f.text(im,(86,313),"KUSTER GAMES",f.DISPLAY_SB,8,(170,220,255,220),tracking=3)
    return im

if __name__=="__main__":
    f.save_face("preview-tudo", tudo())
    print("preview-tudo.png + preview-tudo-172.png")
