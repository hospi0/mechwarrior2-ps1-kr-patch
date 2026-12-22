# -*- coding: utf-8 -*-
"""조각 목록 → 번호 달린 견본. items=[(이름표, 회색배열 0~255)]"""
from PIL import Image,ImageDraw
import numpy as np
def sheet(items,out,z=2,W=1800,H=1400):
    P=[];S=Image.new('RGB',(W,H),(40,40,70));D=ImageDraw.Draw(S);x=y=rh=0;n=0
    for t,a in items:
        im=Image.fromarray(a.astype('u1')) if a.ndim==2 else Image.fromarray(a.astype('u1'))
        im=im.convert('RGB').resize((im.width*z,im.height*z),0); w=max(im.width,34); h=im.height+11
        if x+w>W: x=0;y+=rh+3;rh=0
        if y+h>H and y: S.save(f'{out}{n}.png');n+=1;S=Image.new('RGB',(W,H),(40,40,70));D=ImageDraw.Draw(S);x=y=rh=0
        D.text((x,y),t,fill=(255,255,0));S.paste(im,(x,y+11));x+=w+4;rh=max(rh,h)
    S.save(f'{out}{n}.png');return n+1
