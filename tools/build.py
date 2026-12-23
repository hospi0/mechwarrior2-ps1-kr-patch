# -*- coding: utf-8 -*-
"""원본 트랙 1 → work/build/mw2_kr.bin. 모든 파일 제자리(크기 그대로), EDC/ECC 다시 계산, 되읽기·범위 밖 검산."""
import os,sys,struct,hashlib,shutil,numpy as np
from multiprocessing import Pool
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE)
import iso,gfx,bg,hook,cdecc,li; from vbin import rects,allv
MD5='fbff3c92fbecfbf51b548990582e852d'; OUT=ROOT+'/work/build/mw2_kr.bin'
def fix(a):
    l,b=a; s=bytearray(b); cdecc.fix_sector(s); return l,bytes(s)
def main():
    src=iso.DIR+iso.T1; I=iso.Iso(); new={}; form1={}
    assert hashlib.md5(open(src,'rb').read()).hexdigest()==MD5
    sv=I.rd('S/V.BIN'); new['S/V.BIN']=gfx.build_menu(sv)[0]; new['S/BG.BIN']=bg.build(I.rd('S/BG.BIN'),sv)[0]
    H,flat,out=gfx.build_battle(); cnt=0; V={}
    for k,a in out.items():
        w,h,md=k
        for f,n,x,y in H[k]:
            if f not in V: V[f]=(I.rd(f),bytearray(I.rd(f)))
            r=rects(V[f][0])[0][n]; assert r[:4]==(x,y,w,h); o=r[4]; assert hashlib.md5(V[f][0][o:o+w*h*2]).hexdigest()==md; assert a.shape==(h,w*4); V[f][1][o:o+w*h*2]=gfx.pack(a); cnt+=1
    for f,(a,b) in V.items(): new[f]=bytes(b)
    new.update(li.build()[0])
    HK=hook.build(); new['SLUS_004.01']=hook.patch_exe(I.rd('SLUS_004.01'),HK)
    secs={}   # lba → 새 사용자 자료(서브헤더 8 + 2048)
    for f,b in new.items():
        l,z=I.F[f]; o=I.rd(f); assert len(b)==len(o),f
        for i in range((z+2047)//2048):
            q=b[i*2048:i*2048+2048]
            if q!=o[i*2048:i*2048+2048]: s=bytearray(I.rawsec(l+i)); s[24:24+len(q)]=q; secs[l+i]=bytes(s)
    for n in('IN','FI','WI','FW','WW'):
        l,z=I.F[f'V/{n}.STR']; b=open(f'{ROOT}/work/movie/kr/{n}.STR','rb').read(); o=I.raw(f'V/{n}.STR'); assert len(b)==len(o)
        for i in range(len(b)//2352):
            q=b[i*2352:i*2352+2352]
            if q!=o[i*2352:i*2352+2352]: assert q[:24]==o[i*2352:i*2352+24]; secs[l+i]=q
    b=HK['blob']
    for i in range(HK['ns']):
        L=hook.LBA0+i; s=bytearray(I.rawsec(L)); assert not any(s[24:2352]) and L<I.nsec-20; s[16:24]=b'\0\0\x08\0\0\0\x08\0'; s[24:2072]=b[i*2048:i*2048+2048]; secs[L]=bytes(s)
    # 규약 검산: 원본 섹터를 다시 계산해 같아야 함
    for l in(100,46467,113117): assert fix((l,I.rawsec(l)))[1]==I.rawsec(l),('EDC 규약',l)
    os.makedirs(os.path.dirname(OUT),exist_ok=True); shutil.copyfile(src,OUT)
    with Pool(12) as p: R=p.map(fix,sorted(secs.items()),chunksize=64)
    with open(OUT,'r+b') as f:
        for l,s in R: f.seek(l*2352); f.write(s)
    # 되읽기
    J=iso.Iso(OUT); bad=[f for f,b in new.items() if J.rd(f)!=b]; assert not bad,bad
    assert b''.join(J.sec(hook.LBA0+i) for i in range(HK['ns']))==HK['blob']
    A=np.memmap(src,'u1','r').reshape(-1,2352); B=np.memmap(OUT,'u1','r').reshape(-1,2352); d=set(); 
    for i in range(0,len(A),8192): d|=set((i+np.nonzero((A[i:i+8192]!=B[i:i+8192]).any(1))[0]).tolist())
    assert d<=set(secs),len(d-set(secs)); print('바뀐 섹터',len(d),'범위 밖 0 · 전투 조각 교체',cnt,'곳/',len(V),'파일 · 상주',HK['ns'],'섹터 · md5',hashlib.md5(open(OUT,'rb').read()).hexdigest().upper())
if __name__=='__main__': main()
