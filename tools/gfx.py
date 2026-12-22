# -*- coding: utf-8 -*-
"""그림 글자 한글화: S/V.BIN(메뉴)·미션 V.BIN(전투). 되도록 원본 색 단계·정렬·크기 그대로."""
import os,sys,struct,pickle,hashlib,numpy as np
from PIL import Image,ImageDraw,ImageFont
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE)
from vbin import rects,px4 as _px4
def px4(b,w,h): return _px4(b,w,h).astype(int)
F='C:/claude/utils/font/'; NB=F+'nanum-gothic/NanumGothicBold.ttf'; NE=F+'nanum-gothic/NanumGothicExtraBold.ttf'
def tsv(n): return [l.rstrip('\n').split('\t') for l in open(f'{ROOT}/trans/{n}.tsv',encoding='utf-8') if l.strip()]
def pack(a): a=a.astype('u1'); return (a[:,0::2]|a[:,1::2]<<4).tobytes()
# --- 비트맵 글꼴(갈무리)
class Bdf:
    def __init__(s,n):
        s.G={}; cur=None
        for l in open(F+f'Galmuri-v2.40.3/{n}.bdf',encoding='utf-8',errors='replace'):
            p=l.split()
            if not p: continue
            if p[0]=='FONT_ASCENT': s.asc=int(p[1])
            elif p[0]=='ENCODING': cur=int(p[1])
            elif p[0]=='DWIDTH': adv=int(p[1])
            elif p[0]=='BBX': bb=list(map(int,p[1:5]))
            elif p[0]=='BITMAP': rows=[]; s.G[cur]=(adv,bb,rows); on=1; continue
            elif p[0]=='ENDCHAR': on=0
            elif len(p)==1 and cur in s.G and s.G[cur][2] is not None and len(s.G[cur][2])<s.G[cur][1][1]: s.G[cur][2].append(int(p[0],16)<<(32-4*len(p[0])))
    def width(s,t): return sum(s.G[ord(c)][0] for c in t)
    def mask(s,t):
        w=s.width(t)+2; m=np.zeros((24,w),bool); x=0
        for c in t:
            adv,(bw,bh,bx,by),R=s.G[ord(c)]
            for j,r in enumerate(R):
                for i in range(bw):
                    if r>>(31-i)&1:
                        yy=16-by-bh+j; xx=x+bx+i
                        if 0<=yy<24 and 0<=xx<w: m[yy,xx]=1
            x+=adv
        return m          # 기준선 = 16행 위
G9=Bdf('Galmuri9'); G7=Bdf('Galmuri7')
def pix(a,x,y,t,f,col=14,sh=1):
    """(x,y)=잉크 왼쪽 위(한글 기준). 그림자 (+1,+1)"""
    m=f.mask(t); ref=f.mask('를'); top=np.nonzero(ref.any(1))[0][0]; ys,xs=np.nonzero(m); H,W=a.shape; x0=xs.min()
    P=[(y+j-top,x+i-x0) for j,i in zip(ys,xs)]
    for j,i in P:
        if sh is not None and 0<=j+1<H and 0<=i+1<W: a[j+1,i+1]=sh
    for j,i in P:
        assert 0<=j<H and 0<=i<W,('넘침',t,j,i,a.shape); a[j,i]=col
    return xs.max()-x0+1
def aa(t,size,font=NB,ss=8):
    f=ImageFont.truetype(font,size*ss); L=f.getlength(t); im=Image.new('L',(int(L)+8*ss,(size+8)*ss)); ImageDraw.Draw(im).text((4*ss,2*ss),t,255,f)
    w=-(-im.width//ss); im2=Image.new('L',(w*ss,im.height)); im2.paste(im); c=np.asarray(im2,'f4').reshape(size+8,ss,w,ss).mean((1,3))/255
    ys,xs=np.nonzero(c>.12); return c[ys.min():ys.max()+1,xs.min():xs.max()+1],ys.min()
REF={}
def aatop(size,font=NB):
    if (size,font) not in REF: REF[size,font]=aa('를',size,font)[1]
    return REF[size,font]
def putaa(a,x,y,c,hi,out):
    H,W=a.shape; h,w=c.shape; assert x>=0 and x+w<=W and y>=0 and y+h<=H,('넘침',x,w,W,y,h,H)
    v=np.where(c<.1,0,np.clip(np.round(2+(np.clip(c*1.15,0,1))*(hi-2)),2,hi)).astype(int); R=a[y:y+h,x:x+w]; np.maximum(R,v,out=R)
    if out:
        s=a>=4; n=np.zeros_like(s)
        for dy in(-1,0,1):
            for dx in(-1,0,1):
                q=np.roll(np.roll(s,dy,0),dx,1)
                if dy==1:q[0]=0
                if dy==-1:q[-1]=0
                if dx==1:q[:,0]=0
                if dx==-1:q[:,-1]=0
                n|=q
        a[(a==0)&n]=1
def eqcol(a):
    """원본 조각에서 '=' 위치(왼쪽,오른쪽 끝+1)"""
    b=a>=3; H,W=a.shape
    for x in range(W-6):
        c=b[:,x+1:x+5]
        r=np.nonzero(c.all(1))[0]; o=np.nonzero(c.any(1))[0]
        if len(o) and set(o)==set(r) and 2<=len(r)<=5 and r[-1]-r[0]<=6 and any(k not in r for k in range(r[0],r[-1])):
            return x,x+7
def menu(a,t,size=12):
    hi=int(a.max()); out=hi<=11; W=a.shape[1]; ys,xs=np.nonzero(a>=3); L,Rr=xs.min(),xs.max(); n=np.zeros_like(a)
    if t.startswith('= '):
        e=eqcol(a); assert e,('= 못 찾음',t); n[:,:e[1]+1]=a[:,:e[1]+1]; c,y0=aa(t[2:],size); x=e[1]+6
    else:
        c,y0=aa(t,size); w=c.shape[1]
        x=L if L<=3 else max(1,round((L+Rr+1-w)/2))
        if L>3 and abs((W-1-Rr)-L)<=6: x=(W-w)//2
    y=1+y0-aatop(size)
    if x+c.shape[1]>W-(1 if out else 0) and size>9: return menu(a,t,size-1)
    putaa(n,x,y,c,hi,out); return n
def build_menu(d):
    D=bytearray(d); R=rects(d)[0]; ch={}
    def old(i): x,y,w,h,o,_=R[i]; return px4(d[o:o+w*h*2],w,h)
    for i,t in tsv('menu'): i=int(i); ch[i]=menu(old(i),t) if i!=295 else None
    ch.pop(295,None)
    for i,t in tsv('ctrl'):
        i=int(i); a=np.zeros_like(old(i))
        for k,s in enumerate(t.split('/')if t!='방향 전환/좌·우' else ['방향 전환','좌·우']):
            m=G9.mask(s); w=np.ptp(np.nonzero(m)[1])+1; pix(a,(64-w)//2,1+k*11,s,G9)
        ch[i]=a
    # 295 중량 초과 창
    a=old(295).copy(); a[2:14,3:141]=np.where(a[2:14,3:141]>=0,1,1); c,y0=aa('메크 중량 초과',11); t=np.zeros((12,138),int); putaa(t,(138-c.shape[1])//2,0,c,11,False); a[2:14,3:141]=np.maximum(a[2:14,3:141],t); ch[295]=a
    # 347 삭제 확인
    o=old(347); a=np.zeros_like(o); c,_=aa('메크워리어를 삭제할까요?',11); putaa(a,(144-c.shape[1])//2,1,c,11,False)
    b=np.zeros_like(o); b[15:]=o[15:]; e=[x for x in range(len(b[0])-6) if (b[:,x+1:x+5]>=3).sum()>=8 and set(np.nonzero((b[:,x+1:x+5]>=3).any(1))[0])<=set((18,19,20,21,22,23)) and (b[:,x+1:x+5]>=3).all(1).sum()>=2]
    ch['e347']=e
    x1=e[0]; x2=[q for q in e if q>x1+20][0]
    a[15:,:x1+7]=o[15:,:x1+7]; a[15:,88:x2+7]=o[15:,88:x2+7]
    for x,s in((x1+9,'예'),(x2+9,'아니요')): c,y0=aa(s,11); putaa(a,x,15+y0-aatop(11),c,11,False)
    putaa(a,0,0,np.zeros((1,1)),11,True); ch[347]=a
    # 269 결과 글
    o=old(269); hi=int(o.max()); a=np.zeros_like(o); print('269',sorted(set(o.ravel().tolist())))
    for y,s,ctr in((5,'--- 암호 통신 수신 ---',1),(32,'임무 성공',0),(60,'사분면을 공격하던 적은 저지되었고',0),(74,'산업 시설은 안전하다. 다만 수비대는',0),(88,'후퇴하여 재편성할 수밖에 없었다.',0),(116,'전장에서 보인 그대의 결단력은 케시크도',0),(130,'주목했다. 그대의 실력에 견줄 것은',0),(144,'그대의 명예뿐이다.',0)):
        c,y0=aa(s,12); putaa(a,(240-c.shape[1])//2 if ctr else 10,y+y0-aatop(12),c,hi,False)
    ch[269]=a
    o=old(396); b=o.copy(); from collections import Counter; g=Counter(o.ravel().tolist()).most_common(4); print('396',g)
    two=[v for v,_ in g if 0<v<hi][0]; m=o==two
    import cv2; k,lb,st,_=cv2.connectedComponentsWithStats(m.astype('u1')); big=cv2.morphologyEx((lb==1+int(np.argmax(st[1:,4]))).astype('u1'),cv2.MORPH_CLOSE,np.ones((5,5),'u1')); big=cv2.morphologyEx(big,cv2.MORPH_OPEN,np.ones((3,3),'u1'))>0; s=a[70:70+106].copy(); s[big]=two; ch[396]=s
    # 메모리 카드 창
    W={95:(['저장하려면 1블록이 필요합니다.','남은 블록이 없습니다.','','저장하지 않고 게임을 계속할까요?'],'X = 계속'),
       96:(['슬롯 1에 메모리 카드를 넣거나','X를 눌러 저장하지 않고','게임을 계속하십시오.'],None),
       97:(['빈 슬롯이 없습니다.','게임이 저장되지 않았습니다.','저장하지 않고 계속할까요?'],'X = 계속|△ = 아니요'),
       98:(['슬롯 1에 새 메모리 카드가','들어왔습니다.','-','X: 현재 게임을 카드에 저장','','○: 카드에서 불러오기'],None),
       377:(['메모리 카드가 포맷되지 않았습니다.','지금 포맷할까요?'],'□ = 예|△ = 아니요')}
    for i,(L,b) in W.items(): ch[i]=window(old(i),L,b,i)
    # 379 출격 절차
    ch[379]=launch(old(379))
    e=ch.pop('e347')
    for i,a in ch.items():
        x,y,w,h,o,_=R[i]; assert a.shape==(h,w*4) and a.max()<16; D[o:o+w*h*2]=pack(a)
    return bytes(D),ch,{i:old(i) for i in ch}
def window(o,L,b,i):
    from collections import Counter
    a=o.copy(); pan=[v for v,_ in Counter(o.ravel().tolist()).most_common(3) if v][0]; ys,xs=np.nonzero(o==pan)
    y0,y1,x0,x1=ys.min(),ys.max(),xs.min(),xs.max()
    # 모서리 장식(9x9)과 테두리는 남기고 안쪽 글자만 지움
    txt=(o==o.max())|(o!=pan); M=np.zeros_like(o,bool); M[y0+1:y1,x0+9:x1-8]=1; M[y0+10:y1-9,x0+1:x1]=1
    keep=np.zeros_like(M)
    if i==98:
        r=[y for y in range(y0+5,y1-5) if (o[y,x0+12:x1-12]!=pan).mean()>.95]; keep[min(r):max(r)+2]=1; line=min(r)
    a[M&~keep]=pan
    if i==377: a[y0+7,x0+7]=2; a[y0+7,x0+8]=a[y0+8,x0+8]=pan      # 왼쪽 위 장식에 걸친 T 획 찌꺼기(96번 창과 같게)
    lines=[s for s in L]; n=len(lines); tot=y1-y0-(14 if b else 0)
    if i==98: Y=[y0+6,y0+18,None,line+10,None,line+27]
    else: st=min(12,(tot-2)//n); Y=[y0+(tot-st*n)//2+2+st*k for k in range(n)]
    for y,s in zip(Y,lines):
        if not s or s=='-': continue
        w=np.ptp(np.nonzero(G9.mask(s))[1])+1; pix(a,(x0+x1+1-w)//2,y,s,G9,int(o.max()),SH[i])
    if b:
        P=b.split('|'); y=y1-13
        for k,s in enumerate(P):
            w=np.ptp(np.nonzero(G9.mask(s))[1])+1; cx=(x0+x1+1)//2+(0 if len(P)==1 else (-38 if k==0 else 38)); pix(a,cx-w//2,y,s,G9,int(o.max()),SH[i])
    return a
SH={95:1,96:1,97:1,98:1,377:1}
def launch(o):
    """원본 = 어두운 속(4~9) + 밝은 테두리(14)"""
    a=np.zeros_like(o)
    for k,t in enumerate(('출격 절차','개시')):
        c,_=aa(t,11,NB); h,w=c.shape; h=min(h,11); m=np.zeros((13,w+2),bool); m[1:1+h,1:1+w]=c[:h]>.42; e=np.zeros_like(m)
        for dy in(-1,0,1):
            for dx in(-1,0,1): e|=np.roll(np.roll(m,dy,0),dx,1)
        g=np.where(m,np.clip(4+np.arange(13)[:,None]*.45,4,9).round().astype(int),np.where(e,14,0)); x=93-(w+2); a[k*13:k*13+13,x:x+w+2]=g
    return a
def build_battle():
    H,flat=pickle.load(open(ROOT+'/work/mis.pkl','rb')); T={int(i):t for i,t in tsv('battle')}; out={}
    for i,k in enumerate(flat):
        w,h,_=k; f,n,x,y=H[k][0]
        if i in T:
            a=np.zeros((h,w*4),int)
            two=h==20
            if i in(3,4,5,6,8,11,14,17,33,39,41,38,69):
                t=T[i]; m=G9.mask(t); ww=np.ptp(np.nonzero(m)[1])+1; pix(a,(w*4-ww)//2 if i==69 else 0,0 if i in(3,4,5) else 1,t,G9)
            else:
                for q,s in enumerate(T[i].split('/')): pix(a,0,q*10,s,G9)
            out[k]=a
        elif i in(57,125): out[k]=plate(h,w*4,'일시정지' if i==57 else '데모',2 if i==57 else 3)
        elif 64<=i<=68:
            import json; f,n,x,y=H[k][0]
            if f not in VC:
                from iso import Iso; VC[f]=Iso().rd(f)
            r=rects(VC[f])[0][n]; a=px4(VC[f][r[4]:r[4]+w*h*2],w,h); t={64:'게임 종료?',65:'아니요',66:'예',67:'종료',68:'계속'}[i]; R=66 if i==64 else w*4-2
            a[1:9,1:R]=3; a[9:][a[9:]==14]=1; a[9:][a[9:]==0]=1; ww=np.ptp(np.nonzero(G7.mask(t))[1])+1; pix(a,(R+1-ww)//2,1,t,G7); out[k]=a
    return H,flat,out
VC={}
def plate(h,w,t,sh):
    a=np.zeros((h,w),int); c,_=aa(t,15,NE); H,W=c.shape; x=(w-W-2)//2; y=max(0,(h-H-2)//2); c=np.clip(c*1.2,0,1)
    ramp=np.interp(np.arange(H),[0,2,H*.55,H-1],[10,13,14,9])
    for d in(2,1):
        m=c>.45; R=a[y+d:y+d+H,x+d:x+d+W]; R[m]=sh
    R=a[y:y+H,x:x+W]; v=np.round(ramp[:,None]*np.clip(c,.45,1)).astype(int); R[c>.3]=v[c>.3]
    return a
if __name__=='__main__':
    from iso import Iso; I=Iso(); d=I.rd('S/V.BIN'); D,ch,old=build_menu(d)
    def sheet(it,p,Z=2,W=1800):
        x=y=rh=0; P=[]
        for n,a,b in it:
            h,w=b.shape; 
            if x+w*Z*2+30>W: x=0;y+=rh+14;rh=0
            P.append((x,y,n,a,b)); x+=w*Z*2+30; rh=max(rh,h*Z)
        im=Image.new('RGB',(W,y+rh+14),(40,40,70)); dr=ImageDraw.Draw(im)
        for x,y,n,a,b in P:
            for q,c in enumerate((a,b)):
                g=Image.fromarray((c*17).astype('u1')).resize((c.shape[1]*Z,c.shape[0]*Z),0); im.paste(g,(x+q*(c.shape[1]*Z+4),y+12))
            dr.text((x,y),str(n),(255,255,0))
        im.save(p); print(p,im.size)
    big=[i for i in ch if old[i].size>4000]; sm=[i for i in sorted(ch) if i not in big]
    sheet([(i,old[i],ch[i]) for i in sm[:110]],ROOT+'/work/pv/k0.png'); sheet([(i,old[i],ch[i]) for i in sm[110:]],ROOT+'/work/pv/k1.png'); sheet([(i,old[i],ch[i]) for i in sorted(big)],ROOT+'/work/pv/k2.png')
    H,flat,out=build_battle(); V={}
    def og(k): 
        f,n,x,y=H[k][0]; V.setdefault(f,I.rd(f)); r=rects(V[f])[0][n]; w,h,o=r[2:5]; return px4(V[f][o:o+w*h*2],w,h)
    sheet([(flat.index(k),og(k),a) for k,a in out.items()],ROOT+'/work/pv/k3.png',2,1700)
