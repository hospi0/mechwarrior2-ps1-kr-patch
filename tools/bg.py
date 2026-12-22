# -*- coding: utf-8 -*-
"""S/BG.BIN 배경에 박힌 글자 → 한글. 글자 화소만 걷어 내고(주변 색으로 메움) 같은 색으로 한글을 얹은 뒤 그 배경 팔레트로 되돌림."""
import os,sys,numpy as np,cv2
from PIL import Image,ImageDraw
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE)
from vbin import rects; from gfx import aa,aatop,NB
# (배경, 안쪽 x0,y0,x1,y1, 글, 정렬, 크기)
B=[(0,17,215,66,223,'X=결정','c',10),(0,252,215,303,223,'상/하=선택','c',10),
(1,83,149,132,157,'상/하=선택','c',10),(1,187,149,236,157,'좌/우=변경','c',10),(1,83,161,132,169,'X=결정','c',10),(1,187,161,236,169,'△=뒤로','c',10),
(2,17,215,66,223,'X=결정','c',10),(2,134,215,185,223,'상/하=선택','c',10),(2,254,215,303,223,'△=뒤로','c',10),
(3,17,203,109,211,'좌/우=자리 선택','c',10),(3,17,215,66,223,'X=결정','c',10),(3,211,203,303,211,'상/하=글자 선택','c',10),(3,254,215,303,223,'△=뒤로','c',10),
(4,17,203,99,211,'상/하=행성 선택','c',10),(4,17,215,66,223,'X=결정','c',10),(4,221,203,303,211,'좌/우=메크 선택','c',10),(4,254,215,303,223,'△=뒤로','c',10)]
for g in(7,11): B+=[(g,24,194,132,204,'상/하=캠페인 선택','c',11),(g,24,208,81,218,'X =결정','c',11),(g,188,194,296,204,'좌/우=메크 선택','c',11),(g,240,208,296,218,'△=뒤로','c',11)]
T=[(3,92,16,226,37,'암호 입력','c',16),(3,20,84,51,95,'계급','l',11),(3,244,84,301,95,'캠페인','r',11),(3,20,123,53,134,'메크','l',11),(3,255,123,301,134,'임무','r',11),(6,24,18,293,41,'출격할 메크를 고르십시오','c',18)]
def pal(d,R,i):
    x,y,w,h,o,_=R[i]; p=np.frombuffer(d,'<u2',w*h,o)[:256].astype(int); return p,np.stack([(p&31),(p>>5&31),(p>>10&31)],1)*255/31
def luma(c): return c@np.array([.3,.59,.11])
def build(bgb,vd):
    b=bytearray(bgb); R=rects(vd)[0]; out={}
    for n in sorted({t[0] for t in B+T}):
        o=0x800+n*0x13000; a=np.frombuffer(bgb,'u1',76800,o).reshape(240,320).copy(); raw,P=pal(vd,R,n+14); C=P[a].astype('f4'); N=C.copy(); chg=np.zeros((240,320),bool)
        for t in B+T:
            if t[0]!=n: continue
            _,x0,y0,x1,y1,s,al,sz=t; title=t in T; box=C[y0:y1+1,x0:x1+1]; L=luma(box); col=np.percentile(box.reshape(-1,3)[L.ravel()>=np.percentile(L,93)],50,axis=0)
            if title:
                m=(L>120)&(box.max(2)-box.min(2)<60); 
                if n==3 and y1<40: m=(L>110)&(box.max(2)-box.min(2)<45)
                k=np.zeros((5,5),'u1'); k[0:4,0:4]=1; m=cv2.dilate(m.astype('u1'),k,anchor=(2,2)); r=3
            else:
                sat=box.max(2)-box.min(2); d2=np.abs(box-col).max(2); base=np.percentile(L,20); th=base+(luma(col)-base)*.38
                loc=cv2.erode(cv2.GaussianBlur(L,(0,0),.1),np.ones((3,5),'u1')); m=((L>th)&(L-loc>14)).astype('u1'); m=cv2.dilate(m,np.array([[0,1,0],[1,1,1],[0,1,0]],'u1')); r=2
            pad=6 if title else 1; Y0,Y1,X0,X1=max(0,y0-pad),min(240,y1+1+(pad if sz>12 else 0)),max(0,x0-pad),min(320,x1+1+pad); M=np.zeros((240,320),'u1'); M[y0:y1+1,x0:x1+1]=m*255
            if not title:   # 상자 테두리 색이 안으로 번지지 않게 안쪽만으로 메움
                f=cv2.inpaint(np.clip(C[y0:y1+1,x0:x1+1],0,255).astype('u1'),M[y0:y1+1,x0:x1+1],r,cv2.INPAINT_TELEA); N[y0:y1+1,x0:x1+1]=np.where(m[...,None]>0,f,box)
            else:
                f=cv2.inpaint(np.clip(C[Y0:Y1,X0:X1],0,255).astype('u1'),M[Y0:Y1,X0:X1],r,cv2.INPAINT_TELEA); q=M[Y0:Y1,X0:X1]>0; N[Y0:Y1,X0:X1][q]=f[q]
            chg[y0:y1+1,x0:x1+1]|=m>0
            c,ty=aa(s,sz,NB); h,w=c.shape; W=x1-x0+1; H=y1-y0+1; assert w<=W,(s,w,W); assert h<=H+1,(s,h,H)
            X=x0+(W-w)//2 if al=='c' else(x0+1 if al=='l' else x1-w); Y=y0+(H-h)//2-(1 if not title else 0)-(1 if title and sz<12 else 0)
            if title:       # 원본처럼 오른쪽 아래 검은 그림자
                e=np.zeros((h+2,w+2)); e[1:h+1,1:w+1]=c; e[2:,2:]=np.maximum(e[2:,2:],c) if sz>12 else e[2:,2:]; e=np.clip(e*1.2,0,1)[...,None]; N[Y:Y+h+2,X:X+w+2]=N[Y:Y+h+2,X:X+w+2]*(1-e); chg[Y:Y+h+2,X:X+w+2]=1
            al2=np.clip(c*1.15,0,1)[...,None]; N[Y:Y+h,X:X+w]=N[Y:Y+h,X:X+w]*(1-al2)+col*al2; chg[Y:Y+h,X:X+w]=1
        ok=np.array([i for i in range(256) if raw[i]!=0 or (a==i).any()]); ys,xs=np.nonzero(chg)
        dist=((N[ys,xs][:,None,:]-P[ok][None])**2*np.array([.3,.59,.11])).sum(2); a2=a.copy(); a2[ys,xs]=ok[dist.argmin(1)]
        b[o:o+76800]=a2.tobytes(); out[n]=(P[a].astype('u1'),P[a2].astype('u1'))
    return bytes(b),out
if __name__=='__main__':
    from iso import Iso; I=Iso(); _,o=build(I.rd('S/BG.BIN'),I.rd('S/V.BIN')); Z=4
    im=[];
    for n,(p,q) in o.items():
        for t in B+T:
            if t[0]==n:
                x0,y0,x1,y1=max(0,t[1]-6),t[2]-5,min(320,t[3]+7),t[4]+6
                im.append((n,np.concatenate([p[y0:y1,x0:x1],q[y0:y1,x0:x1]],0)))
    S=Image.new('RGB',(1900,1500),(40,40,70)); x=y=rh=0
    for n,a in im:
        g=Image.fromarray(a); g=g.resize((g.width*Z,g.height*Z),0)
        if x+g.width>1900: x=0;y+=rh+6;rh=0
        S.paste(g,(x,y)); x+=g.width+6; rh=max(rh,g.height)
    S.crop((0,0,1900,y+rh)).save(ROOT+'/work/pv/bk.png'); print(y+rh)
