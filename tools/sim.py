# -*- coding: utf-8 -*-
"""빌드본 바이트로 훅 흉내: 적재 스텁(CD 실패 1회 포함)·그리기 훅(받은 스테이트 RAM), 레지스터 보존, 꾸러미 사슬, 화면 합성."""
import os,sys,struct,json,numpy as np
from unicorn import *; from unicorn.mips_const import *
from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import iso,hook,build
MEM='--mem' in sys.argv   # 디스크를 만들기 전, 메모리에서 만든 훅으로 검사
R=[globals()['UC_MIPS_REG_%d'%i] for i in range(32)]
H=hook.build(); B=H['info']
if MEM: EXE=hook.patch_exe(iso.Iso().rd('SLUS_004.01'),H); BL=H['blob']
else: J=iso.Iso(build.OUT); EXE=J.rd('SLUS_004.01'); BL=b''.join(J.sec(hook.LBA0+i) for i in range(30)); assert BL==H['blob']
X=hook.RES; HOOK=H['addr']['code']
def mk(ram):
    u=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32+UC_MODE_LITTLE_ENDIAN); u.mem_map(0,0x200000)   # KSEG0 0x80000000 → 물리 0
    u.mem_write(0,bytes(ram)); return u
def w32(u,a,v): u.mem_write(a&0x1fffff,struct.pack('<I',v&0xffffffff))
def r32(u,a): return struct.unpack('<I',u.mem_read(a&0x1fffff,4))[0]
STOP=0x80000f00
def call(u,pc,funcs,regs):
    """funcs: 주소→함수(u)→v0 . 부른 함수는 임시 레지스터를 쓰레기로 덮어 놓고 돌아감"""
    log=[]
    def h(u,a,s,_):
        a|=0x80000000
        if a==STOP: u.emu_stop(); return
        if a in funcs:
            v=funcs[a](u,[u.reg_read(R[i]) for i in(4,5,6,7)]); log.append(a)
            for i in list(range(1,16))+[24,25]: u.reg_write(R[i],0xdead0000|i)
            u.reg_write(R[2],v or 0); u.reg_write(UC_MIPS_REG_PC,u.reg_read(R[31]))
    k=u.hook_add(UC_HOOK_CODE,h)
    for i,v in regs.items(): u.reg_write(R[i],v)
    u.reg_write(R[31],STOP); u.emu_start(pc,0,count=200000); u.hook_del(k); return log
def exe_in(ram):
    ram=bytearray(ram)
    for a,n in((hook.STUB,0x100),(0x800319f8,8),(0x80021fe4,4)): o=a&0x1fffff; e=a-0x80010000+0x800; ram[o:o+n]=EXE[e:e+n]
    return ram
def boot(ram):
    u=mk(exe_in(ram)); st={'n':0}
    def cdread(u,a):
        st['n']+=1
        if st['n']==1: return 0
        assert a[0]==30 and a[1]==X and a[2]==0x80 and st['pos']==hook.LBA0; u.mem_write(X&0x1fffff,BL); return 1
    def pos(u,a): st['pos']=a[0]; st['p']=a[1]; return a[1]
    def ctl(u,a): 
        if a[0]==2: assert a[1]==st['p']
        return 1
    end={}
    def back(u,a): end.update({i:u.reg_read(R[i]) for i in range(32)}); u.emu_stop(); return 0
    reg={i:0x11110000+i for i in list(range(16,24))+[28,30]}; reg.update({4:0x123,29:0x801ff000}); f={0x8004a118:pos,0x80049c14:ctl,0x8004a098:cdread,0x8004a078:lambda u,a:0,0x80049940:lambda u,a:1,0xa0|0x80000000:lambda u,a:0,0x80031a00:back}
    call(u,0x800319f8,f,reg); assert end[4]==0x123 and end[29]==0x801ff000-0x60 and end[31]==STOP and all(end[i]==reg[i] for i in reg if i not in(4,29)); assert r32(u,0x801ff000-0x60+0x58)==reg[18]
    assert bytes(u.mem_read(X&0x1fffff,len(BL)))==BL; n1=st['n']; call(u,0x800319f8,f,reg); assert st['n']==n1; return n1
TERM=0x6fdc8; PK=(H['addr']['pk0']&0x1fffff,2*B['pksz'])   # 프레임이 바뀌어도 남는 것: 라이브러리 고정 끝 꾸러미, 우리 꾸러미
KEEP=[bytes(4)]; NG=[0]; SNAP=b''; CUR=H['addr']['cur']&0x1fffff
def chain(ram):
    g=lambda a:struct.unpack_from('<I',ram,a&0x1fffff)[0]; a=g(g(0x80076f14)); n=0
    while not a&0x800000: a=g(a); n+=1
    return n
def frame(u,buf,rec,mis,timer):
    tab=r32(u,0x80076ed4); w32(u,0x80076e0c,mis); w32(u,0x8007df34,tab+rec*32); u.mem_write(0x7df30,struct.pack('<h',timer)); w32(u,0x80076ecc,buf); ot=r32(u,0x80076f14); w32(u,0x80076ecc,buf); up=[]; dr=[]; keep=[(TERM,bytes(u.mem_read(TERM,20))),(PK[0],bytes(u.mem_read(*PK)))]; u.mem_write(0,SNAP); [u.mem_write(*k) for k in keep]; [u.mem_write(k&0x1fffff,struct.pack('<I',v)) for k,v in((0x80076e0c,mis),(0x8007df34,tab+rec*32),(0x80076ecc,buf))]; u.mem_write(0x7df30,struct.pack('<h',timer)); u.mem_write(CUR,KEEP[0])
    def li(u,a): up.append((struct.unpack('<4h',u.mem_read(a[0]&0x1fffff,8)),a[1])); return 0
    reg={i:0x22220000+i for i in list(range(16,24))+[30]}; reg.update({4:ot+0x3ffc,28:0x80076cac,29:0x801ff000}); call(u,HOOK,{0x80044380:li,0x800446bc:lambda u,a:dr.append(a[0])},reg)
    assert dr==[ot+0x3ffc] and u.reg_read(R[29])==0x801ff000 and all(u.reg_read(R[i])==reg[i] for i in reg if i not in(4,29))
    KEEP[0]=bytes(u.mem_read(CUR,4)); W=[]; a=r32(u,ot)          # 실제 사슬: 게임 것 전부 → 우리 것 → 고정 끝 꾸러미(손대지 않은 채)
    while not a&0x800000:
        a&=0xffffff; W.append((a,struct.unpack('<10I',u.mem_read(a,40)))); a=W[-1][1][0]; assert len(W)<5000,'사슬 고리'
    ours=[(a,p) for a,p in W if PK[0]<=a<PK[0]+PK[1]]; assert len(W)-len(ours)==NG[0],('남은 자막',len(W),len(ours),NG)
    assert W[-1][0]==TERM and W[NG[0]-1:-1]==ours and bytes(u.mem_read(TERM,20))==SNAP[TERM:TERM+20],'끝 꾸러미 바뀜'
    P=[p for _,p in ours]; assert all(a|0x80000000>=H['load'] and p[0]>>24==9 and p[1]==0x2c808080 for a,p in ours)
    return up,P
def rast(P,vr,bg):
    im=bg.copy()
    for p in P:
        x,y=p[2]&0xffff,p[2]>>16; uu,v=p[3]&255,p[3]>>8&255; cl=p[3]>>16; tp=p[5]>>16; assert (p[4]&0xffff)-x==13 and (p[6]>>16)-y==13 and (p[8]&0xffff)-x==13 and p[5]&255==uu+13 and p[7]>>8&255==v+13 and 0<=x and x+13<=320
        bx=(tp&15)*64; by=(tp>>4&1)*256; c=vr[cl>>6,(cl&63)*16:(cl&63)*16+16]
        for j in range(13):
            for i in range(13):
                t=c[vr[by+v+j,bx+(uu+i)//4]>>((uu+i)%4*4)&15]
                if t: im[y+j,x+i]=[(t&31)*255//31,(t>>5&31)*255//31,(t>>10&31)*255//31]
    return im
def scr(n):
    v=np.load(f'work/st/{n}.npy').astype(int); import glob; b=v[0:240,0:320]; return np.stack([(b>>s&31)*255//31 for s in(0,5,10)],-1).astype('u1'),v
if __name__=='__main__':
    print('적재 스텁: 읽기',boot(open('work/st/3.ram','rb').read()),'번(첫 실패 뒤 성공)·두 번째 호출은 안 읽음')
    JV=json.load(open('work/voice/idx.json',encoding='utf-8')); O=hook.order(); T=hook.tsv(); out=[]; tot=0
    for n in(3,5):
        ram=exe_in(open(f'work/st/{n}.ram','rb').read()); assert struct.unpack_from('<I',ram,TERM)[0]==0x4ffffff; rec=(struct.unpack_from('<I',ram,0x7df34)[0]-struct.unpack_from('<I',ram,0x76ed4)[0])//32; mis=struct.unpack_from('<I',ram,0x76e0c)[0]; tm=struct.unpack_from('<h',ram,0x7df30)[0]
        ram[X&0x1fffff:(X&0x1fffff)+len(BL)]=BL; SNAP=bytes(ram); NG[0]=chain(ram); KEEP[0]=bytes(4); u=mk(ram); bg,vr=scr(n); print('게임 꾸러미',NG[0])
        up,P=frame(u,0,rec,mis,tm); assert len(up)==2
        for (x,y,w,h),a in up: vr[y:y+h,x:x+w]=np.frombuffer(bytes(u.mem_read(a&0x1fffff,w*h*2)),'<u2').reshape(h,w)
        hh=[h for h,m in JV.items() if [O[mis]+'/S.BIN',rec] in [z[:2] for z in m['use']]]; print(n,O[mis],rec,tm,T[hh[0]],'글자',len(P)); out.append(rast(P,vr,bg))
        up2,_=frame(u,1,rec,mis,tm); assert not up2; assert not frame(u,0,rec,mis,0)[1] and not frame(u,0,5,mis,99)[1]; assert len(frame(u,0,rec,mis,tm)[0])==2
        for k in range(400):                                   # 음성 나옴→글 바뀜→끝남을 이어서, 두 버퍼 번갈아
            q=k//25%4; _,p=frame(u,k&1,(rec,23,rec,24)[q],mis,0 if k%25>19 else tm-k%20); assert bool(p) or k%25>19 or q%2,k
        # 목록을 새로 안 만들고 같은 목록을 다시 그려도 고리·겹침 없음
        frame(u,0,rec,mis,tm); ot=r32(u,0x80076f14); a=bytes(u.mem_read(0,0x200000)); call(u,HOOK,{0x80044380:lambda u,a:0,0x800446bc:lambda u,a:0},{4:ot+0x3ffc,28:0x80076cac,29:0x801ff000}); b=bytes(u.mem_read(0,0x200000)); assert a[TERM:TERM+20]==b[TERM:TERM+20] and a[ot&0x1fffff:(ot&0x1fffff)+0x4000]==b[ot&0x1fffff:(ot&0x1fffff)+0x4000] and a[PK[0]:sum(PK)]==b[PK[0]:sum(PK)]
        print('이어 돌리기 400프레임·다시 그리기 통과')
    # 모든 미션×레코드×쪽: 실제 표로 뽑힌 글자 수가 번역과 같은지
    V={}
    for h,m in JV.items():
        if h not in T: continue
        pg=B['texts'][B['ids'][h]-1]
        for f,i,_,L in m['use']:
            if f[:-6] not in O[3:]: V.setdefault('밖',set()).add(f); continue
            t=L
            for k,(end,ls) in enumerate(pg):
                for tt in{end+1,(pg[k-1][0] if k else max(L,end+1))}:
                    _,P=frame(u,tot&1,i,O.index(f[:-6]),tt); assert len(P)==len(''.join(ls).replace(' ','')),(f,i,k,tt,len(P)); tot+=1
    print('전수',tot,'회 통과',V)
    big=sorted(range(len(B['texts'])),key=lambda i:-max(sum(map(len,p[1])) for p in B['texts'][i]))[:4]; inv={v:k for k,v in B['ids'].items()}
    for i in big:
        m=next(z for z in JV[inv[i+1]]['use'] if z[0][:-6] in O[3:]); bg,_=scr(3 if len(out)%2 else 5); k=max(range(len(B['texts'][i])),key=lambda k:sum(map(len,B['texts'][i][k][1]))); _,P=frame(u,0,m[1],O.index(m[0][:-6]),B['texts'][i][k][0]+1); out.append(rast(P,vr,bg))
    I=np.concatenate([np.concatenate(out[:3],1),np.concatenate(out[3:6],1)]); Image.fromarray(I).resize((1920,960),0).save('work/pv/sim.png')
