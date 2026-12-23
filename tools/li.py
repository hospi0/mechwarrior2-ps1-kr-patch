# -*- coding: utf-8 -*-
"""LI.BIN = 임무 브리핑·성공·실패 글 그림. 0x68 부터 240×360 4bpp(120B×360줄) 3장, 뒤 10,120B 는 다른 자료(안 건드림)"""
import sys,os,hashlib,pickle,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import iso
B0=0x68; SZ=120*360
def pages(d): return [np.frombuffer(d[B0+i*SZ:B0+(i+1)*SZ],'u1').reshape(360,120) for i in range(3)]
def un(a): return np.stack([a&15,a>>4],2).reshape(360,240)
def collect():
    I=iso.Iso(); U={}
    for f in sorted(f for f in I.F if f.endswith('/LI.BIN')):
        d=I.rd(f); assert len(d)==139824
        for i,p in enumerate(pages(d)): U.setdefault(hashlib.md5(p.tobytes()).hexdigest()[:8],([],un(p)))[0].append((f[:-7],i))
    return U
# ---- 한글 그리기
import gfx
from PIL import ImageFont
SIZE=12; X0,X1=10,232; LH=14; _F=ImageFont.truetype(gfx.NB,SIZE*8)
def tw(s): return _F.getlength(s)/8
def wrap(t,w):
    """낱말 단위. 마지막 줄에 짧은 낱말 하나만 남으면 앞줄에서 하나 내림"""
    L=[]; c=[]
    for x in t.split(' '):
        if c and tw(' '.join(c+[x]))>w: L.append(c); c=[]
        c.append(x)
    L.append(c)
    if len(L)>1 and len(L[-1])==1 and len(L[-2])>2 and tw(L[-1][0])<w*.3: L[-1].insert(0,L[-2].pop())
    r=[' '.join(x) for x in L]; assert all(tw(x)<=w for x in r),r; return r
def layout(t):
    """→ [(줄 번호, x 또는 None(가운데), 글)]"""
    out=[]; n=0
    for k,P in enumerate(t.split('/')):
        if k: n+=1
        if P in('S','F'): P={'S':'임무 성공','F':'임무 실패'}[P]
        if P[0]=='{':
            a=P.strip('{}').split(';'); assert len(a)==4,P; P='|'.join(f'{h}: {v}' for h,v in zip(('작전명','행성','지형','시각'),a))
        for q in P.split('|'):
            if q[0]=='^': out.append((n,None,q[1:])); n+=1; continue
            ind=0
            if q[0]=='@':
                h='주 목표: '; ind=round(tw(h)); W=wrap(q[1:],X1-X0-ind); out.append((n,X0,h.strip()))
                for x in W: out.append((n,X0+ind,x)); n+=1
                continue
            for x in wrap(q,X1-X0): out.append((n,X0,x)); n+=1
    return out,n
def draw(t,blank=LH):
    a=np.zeros((360,240),int); out,n=layout(t); y0=32
    rows={}; y=y0; used={r for r,_,_ in out}
    if y0+n*LH+2>360: blank=8
    for r in range(n):
        rows[r]=y; y+=LH if r in used else blank
    assert y<=359,('쪽 넘침',y,t[:30])
    for r,x,s in [(None,None,'--- 암호 통신 수신 ---')]+out:
        c,t0=gfx.aa(s,SIZE); xx=(240-c.shape[1])//2 if x is None else x; gfx.putaa(a,xx,(5 if r is None else rows[r])+t0-gfx.aatop(SIZE),c,15,False)
    return a,y
def trans():
    T={}
    for l in open(gfx.ROOT+'/trans/brief.tsv',encoding='utf-8'):
        if l[0]=='#': continue
        k,t=l.rstrip('\n').split('\t'); T[int(k)]=t
    return {k:T[int(t[1:])] if t[0]=='=' else t for k,t in T.items()}
def build():
    """→ {LI.BIN 이름: 새 바이트}, [(원본, 새 그림)]"""
    U=collect(); K=sorted(U,key=lambda k:(U[k][0][0][1],U[k][0][0][0])); T=trans(); assert set(T)==set(range(len(K))); I=iso.Iso(); D={}; P=[]
    for n,k in enumerate(K):
        e=int(np.nonzero((U[k][1]>3).any(1))[0].max()); a,y=draw(T[n]); a,y=(a,y) if y-3<=e else draw(T[n],10); assert y-3<=e,(n,y,e); P.append((n,U[k][1],a,y,e))
        for f,i in U[k][0]:
            f+='/LI.BIN'
            if f not in D: D[f]=bytearray(I.rd(f))
            D[f][B0+i*SZ:B0+(i+1)*SZ]=gfx.pack(a)
    assert len(D)==69; return {f:bytes(b) for f,b in D.items()},P
