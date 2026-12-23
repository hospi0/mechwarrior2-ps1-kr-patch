# -*- coding: utf-8 -*-
"""전투 음성 자막 훅.
  상주 구역 RES=0x800D3390(BSS 끝) — 시작 코드의 힙 시작을 SIZE 만큼 늦춰 확보. 자료(코드+글꼴판+글)는 트랙 1 끝 빈 섹터 LBA0~.
  부트: 소리 묶음 적재 함수 0x800319F8 입구 → 디버그 문자열 자리(0x80010340~)의 스텁이 한 번만 읽어 둠.
  그리기: 전투 화면 0x80021FE4 의 DrawOTag 호출 → 현재 음성(0x8007DF34 레코드, 0x8007DF30 남은 1/60초)을 보고 글자 POLY_FT4 를 OT[0] 앞에 걺."""
import os,sys,struct,json,numpy as np,keystone,capstone
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE)
RES=0x800D3390; SIZE=0x10000; STUB=0x80010340; STUBEND=0x80010440; LBA0=113330; MAGIC=0x4B52324D
AX,AY,AW,AH=512,400,192,104; CX,CY=704,400; CELL=13; PER=19; ROWS=8
MIS=[('F/'+c) for c in 'ABCDEFGHIJKLMNOPQRSTUVWX']; YB=(137,150); LINE=300
def order(): return ['S','V','S']+['F/'+c for c in 'ABCDEFGHIJKLMNOPQRSTUVWX']+['W/'+c for c in 'ABCDEFGHIJKLMNOPQRSTUVWX']+['T/'+c for c in 'DAFBCE']+['I/'+c for c in 'ABCDEFGHIJ']+['T/'+c for c in 'GHIJK']
def asm(src,base):
    ks=keystone.Ks(keystone.KS_ARCH_MIPS,keystone.KS_MODE_MIPS32+keystone.KS_MODE_LITTLE_ENDIAN); L=[l.split('#')[0].strip() for l in src.split('\n')]; L=[l for l in L if l]; lab={}; out=[]
    n=0
    for l in L:
        if l.endswith(':'): lab[l[:-1]]=base+n*4
        else: n+=1
    pc=base
    for l in L:
        if l.endswith(':'): continue
        for k in sorted(lab,key=len,reverse=True): l=l.replace('@'+k,hex(lab[k]))
        b=branch(l,pc) or bytes(ks.asm('.set noreorder\n.set noat\n'+l,pc)[0])
        assert len(b)==4,(l,b.hex()); out.append(b); pc+=4
    return b''.join(out),lab
REG={n:i for i,n in enumerate('zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split())}
def branch(l,pc):
    """분기·점프는 직접 부호화(keystone 이 절대 주소 분기를 못 받거나 여러 명령으로 펼침)"""
    m,o=l.split(None,1) if ' ' in l else (l,''); o=[x.strip() for x in o.split(',')]
    if m in('j','jal'): t=int(o[0],16); assert t>>28==(pc+4)>>28; return struct.pack('<I',(2 if m=='j' else 3)<<26|(t>>2&0x3ffffff))
    r=lambda x:REG[x.strip('$')]
    if m in('beq','bne','beqz','bnez','blez','bgtz','bltz','bgez'):
        d=(int(o[-1],16)-(pc+4))//4; assert -32768<=d<32768; rs=r(o[0]); rt=r(o[1]) if m in('beq','bne') else (1 if m=='bgez' else 0); op={'beq':4,'beqz':4,'bne':5,'bnez':5,'blez':6,'bgtz':7,'bltz':1,'bgez':1}[m]
        return struct.pack('<I',op<<26|rs<<21|rt<<16|d&0xffff)
def hi(a): return (a+0x8000)>>16&0xffff
def lo(a): return ((a&0xffff)^0x8000)-0x8000
# ---- 글
def tsv():
    T={}
    for l in open(ROOT+'/trans/voice.tsv',encoding='utf-8'):
        h,t=l.rstrip('\n').split('\t'); assert h not in T; T[h]=t
    return T
def wrap(t,w):
    ws=t.split(' ')
    for n in(1,2):
        best=None
        if n==1:
            if w(t)<=LINE: return [t]
        else:
            for j in range(1,len(ws)):
                a,b=' '.join(ws[:j]),' '.join(ws[j:]); m=max(w(a),w(b))
                if m<=LINE and(best is None or m<best[0]): best=(m,[a,b])
            if best: return best[1]
    raise SystemExit(('두 줄 넘침',t))
def blob():
    from gfx import Bdf; G=Bdf('Galmuri11'); J=json.load(open(ROOT+'/work/voice/idx.json',encoding='utf-8')); T=tsv()
    w=lambda s:G.width(s)
    texts=[]; ids={}
    for h,t in T.items():
        p=t.split('|'); pages=[(0.0,p[0])]+[(float(p[i]),p[i+1]) for i in range(1,len(p),2)]; m=J[h]; L=max(u[3] for u in m['use']); assert L-min(u[3] for u in m['use'])<=12 or len(pages)==1,(h,t)
        P=[]
        for k,(st,s) in enumerate(pages):
            end=0 if k+1==len(pages) else max(1,round(L-pages[k+1][0]*60)); assert st<m['sec']; P.append((end,wrap(s,w)))
        assert all(P[k][0]>P[k+1][0] for k in range(len(P)-1)); ids[h]=len(texts)+1; texts.append(P)
    chars=sorted({c for P in texts for _,ls in P for l in ls for c in l if c!=' '}); assert len(chars)<=PER*ROWS*3,len(chars); gi={c:i for i,c in enumerate(chars)}
    A=np.zeros((AH,AW*4),'u1')
    for c,i in gi.items():
        pg,r=divmod(i,PER*ROWS); y,x=divmod(r,PER); X=pg*256+x*CELL; Y=y*CELL
        adv,(bw,bh,bx,by),R=G.G[ord(c)]; m=np.zeros((CELL,CELL),bool); top=1+10-(by+bh)      # 글꼴 기준선 = 셀 위에서 11행
        for j,rr in enumerate(R):
            for q in range(bw):
                if rr>>(31-q)&1: m[top+j,1+bx+q]=1
        e=np.zeros_like(m)
        for dy in(-1,0,1):
            for dx in(-1,0,1):
                z=np.zeros_like(m); z[max(0,dy):CELL+min(0,dy),max(0,dx):CELL+min(0,dx)]=m[max(0,-dy):CELL+min(0,-dy),max(0,-dx):CELL+min(0,-dx)]; e|=z
        A[Y:Y+CELL,X:X+CELL]=np.where(m,2,np.where(e,1,0))
    atlas=(A[:,0::2]|A[:,1::2]<<4).tobytes(); assert len(atlas)==AW*AH*2
    clut=struct.pack('<16H',0,0x8000,0x7fff,*[0x7fff]*13)
    body=b''; offs=[0]; mx=0
    for P in texts:
        offs.append(len(body)); 
        for end,ls in P:
            it=[]
            for k,l in enumerate(ls):
                x=(320-w(l))//2; ln=k if len(ls)==2 else 1
                for c in l:
                    if c!=' ':
                        pg,r=divmod(gi[c],PER*ROWS); y,xx=divmod(r,PER); assert 0<=x-1<512; it.append((x-1)|ln<<9|pg<<10|(xx*CELL)<<16|(AY-256+y*CELL)<<24)
                    x+=G.G[ord(c)][0]
            mx=max(mx,len(it)); body+=struct.pack('<HH',end,len(it))+struct.pack(f'<{len(it)}I',*it)
    # 미션×레코드(23~54) → 글 번호
    O=order(); tab=bytearray(len(O)*32); n=0
    for h,m in J.items():
        if h not in ids: continue
        for f,i,_,_ in m['use']:
            f=f[:-6]
            if f in O[3:]: assert 23<=i<55; tab[O.index(f)*32+i-23]=ids[h]; n+=1
    return dict(atlas=atlas,clut=clut,body=body,offs=offs,tab=bytes(tab),mx=mx,texts=texts,ids=ids,chars=chars,nm=len(O),n=n,A=A)
def code(B,addr):
    a=addr; s=f'''
entry:
 addiu $sp,$sp,-40
 sw $ra,32($sp)
 sw $a0,28($sp)
 sw $s0,24($sp)
 sw $s1,20($sp)
 lui $s0,{hi(a['cur'])}
 lui $t0,0x8008
 lh $t1,-0x20d0($t0)
 lw $t2,-0x20cc($t0)
 lui $t3,0x8007
 blez $t1,@none
 lw $t4,0x6ed4($t3)
 lw $t5,0x6e0c($t3)
 subu $t2,$t2,$t4
 srl $t2,$t2,5
 addiu $t2,$t2,-23
 sltiu $t6,$t2,32
 beqz $t6,@none
 sltiu $t6,$t5,{B['nm']}
 beqz $t6,@none
 sll $t5,$t5,5
 addu $t5,$t5,$t2
 lui $t6,{hi(a['tab'])}
 addu $t6,$t6,$t5
 lbu $s1,{lo(a['tab'])}($t6)
 nop
 beqz $s1,@none
 lw $t7,{lo(a['cur'])}($s0)
 nop
 beq $t7,$s1,@draw
 nop
 sw $s1,{lo(a['cur'])}($s0)
 lui $a0,{hi(a['r1'])}
 addiu $a0,$a0,{lo(a['r1'])}
 lui $a1,{hi(a['atlas'])}
 jal 0x80044380
 addiu $a1,$a1,{lo(a['atlas'])}
 lui $a0,{hi(a['r2'])}
 addiu $a0,$a0,{lo(a['r2'])}
 lui $a1,{hi(a['clut'])}
 jal 0x80044380
 addiu $a1,$a1,{lo(a['clut'])}
draw:
 lui $t0,0x8008
 lh $t1,-0x20d0($t0)
 sll $t2,$s1,2
 lui $t3,{hi(a['ptr'])}
 addu $t3,$t3,$t2
 lw $t3,{lo(a['ptr'])}($t3)
page:
 nop
 lhu $t4,0($t3)
 lhu $t5,2($t3)
 slt $t6,$t4,$t1
 bnez $t6,@found
 sll $t7,$t5,2
 beqz $t4,@out
 addu $t3,$t3,$t7
 j @page
 addiu $t3,$t3,4
found:
 addiu $t3,$t3,4
 lui $t0,0x8007
 lw $t1,0x6ecc($t0)
 lw $t9,0x6f14($t0)
 lui $t8,{hi(a['pk0'])}
 beqz $t1,@b0
 addiu $t8,$t8,{lo(a['pk0'])}
 addiu $t8,$t8,{B['pksz']}
b0:
 lui $t0,0x00ff
 ori $t0,$t0,0xffff
 lui $t2,0x0080
 ori $t7,$zero,0x4000
tail:                      # 사슬 맨 끝(ClearOTagR 의 고정 끝 꾸러미 0x8006fdc8)은 프레임마다 새로 안 만들어지므로 절대 고치지 않고 «그 앞»에 끼움
 lw $a3,0($t9)
 addiu $t7,$t7,-1
 and $t4,$a3,$t2
 bnez $t4,@tend
 and $a2,$a3,$t0
 beqz $t7,@out
 lui $t1,0x8000
 or $t6,$a2,$t1
 lui $t4,{hi(a['pk0'])}
 addiu $t4,$t4,{lo(a['pk0'])}
 subu $t4,$t6,$t4
 sltiu $t4,$t4,{2*B['pksz']}
 bnez $t4,@out              # 이미 우리 자막이 걸려 있음(목록을 새로 안 만든 프레임)
 nop
 lw $t4,0($t6)
 nop
 and $t4,$t4,$t2
 bnez $t4,@tend
 nop
 j @tail
 or $t9,$t6,$zero
tend:
 lui $t1,0x0900
 lui $a1,0x2c80
 ori $a1,$a1,0x8080
glyph:
 beqz $t5,@link
 addiu $t5,$t5,-1
 lw $t2,0($t3)
 addiu $t3,$t3,4
 or $t4,$a2,$t1
 sw $t4,0($t8)
 sw $a1,4($t8)
 and $a2,$t8,$t0
 andi $t4,$t2,0x1ff
 srl $t6,$t2,9
 andi $t6,$t6,1
 beqz $t6,@y0
 ori $t7,$zero,{YB[0]}
 ori $t7,$zero,{YB[1]}
y0:
 sll $t7,$t7,16
 or $t4,$t4,$t7
 sw $t4,8($t8)
 addiu $t6,$t4,{CELL}
 sw $t6,16($t8)
 lui $t7,{CELL}
 addu $t6,$t4,$t7
 sw $t6,24($t8)
 addiu $t6,$t6,{CELL}
 sw $t6,32($t8)
 srl $t4,$t2,10
 andi $t4,$t4,3
 addiu $t4,$t4,{0x10|AX//64}
 sll $t4,$t4,16
 srl $t2,$t2,16
 lui $t6,{CY<<6|CX>>4}
 or $t6,$t6,$t2
 sw $t6,12($t8)
 addiu $t6,$t2,{CELL}
 or $t6,$t6,$t4
 sw $t6,20($t8)
 addiu $t2,$t2,{CELL<<8}
 sw $t2,28($t8)
 addiu $t2,$t2,{CELL}
 sw $t2,36($t8)
 j @glyph
 addiu $t8,$t8,40
link:
 lui $t1,0xff00
 and $a3,$a3,$t1
 or $a3,$a3,$a2
 j @out
 sw $a3,0($t9)
none:
 sw $zero,{lo(a['cur'])}($s0)
out:
 lw $a0,28($sp)
 jal 0x800446bc
 nop
 lw $ra,32($sp)
 lw $s0,24($sp)
 lw $s1,20($sp)
 jr $ra
 addiu $sp,$sp,40
'''
    return asm(s,a['code'])
def build():
    B=blob(); B['pksz']=B['mx']*40; a={k:RES+16 for k in('cur','tab','r1','r2','atlas','clut','ptr','pk0','code')}; n=len(code(B,a)[0]); q=RES+4
    def put(k,l,al=4):
        nonlocal q; q=(q+al-1)//al*al; a[k]=q; q+=l
    put('cur',4); put('code',n); put('r1',8); put('r2',8); put('clut',32); put('tab',len(B['tab'])); put('ptr',4*len(B['offs'])); put('body',len(B['body'])); put('atlas',len(B['atlas'])); load=q; put('pk0',2*B['pksz'])
    assert q<=RES+SIZE,(hex(q-RES),hex(SIZE)); c,lab=code(B,a); assert len(c)==n
    b=bytearray(load-RES); 
    def w(k,x): b[a[k]-RES:a[k]-RES+len(x)]=x
    struct.pack_into('<I',b,0,MAGIC); w('code',c); w('r1',struct.pack('<4h',AX,AY,AW,AH)); w('r2',struct.pack('<4h',CX,CY,16,1)); w('clut',B['clut']); w('tab',B['tab']); w('ptr',struct.pack(f"<{len(B['offs'])}I",0,*[a['body']+o for o in B['offs'][1:]])); w('body',B['body']); w('atlas',B['atlas'])
    ns=(len(b)+2047)//2048; b=bytes(b).ljust(ns*2048,b'\0')
    # 섹터 끝까지 읽어도 상주 구역 안이어야 함
    assert ns*2048<=SIZE
    st,_=asm(f'''
stub:
 addiu $sp,$sp,-0x28
 sw $ra,0x20($sp)
 sw $a0,0x1c($sp)
chk:
 lui $t0,{hi(RES)}
 lw $t1,{lo(RES)}($t0)
 lui $t2,{MAGIC>>16}
 ori $t2,$t2,{MAGIC&0xffff}
 beq $t1,$t2,@done
 nop
load:
 lui $a0,{LBA0>>16}
 ori $a0,$a0,{LBA0&0xffff}
 jal 0x8004a118
 addiu $a1,$sp,0x10
 ori $a0,$zero,2
 addiu $a1,$sp,0x10
 jal 0x80049c14
 or $a2,$zero,$zero
 beqz $v0,@retry
 ori $a0,$zero,{ns}
 lui $a1,{hi(RES)}
 addiu $a1,$a1,{lo(RES)}
 jal 0x8004a098
 ori $a2,$zero,0x80
 beqz $v0,@retry
 or $a0,$zero,$zero
 jal 0x8004a078
 or $a1,$zero,$zero
 bltz $v0,@retry
 ori $t2,$zero,0xa0
 jalr $t2
 ori $t1,$zero,0x44
 j @done
 nop
retry:
 jal 0x80049940
 nop
 ori $a0,$zero,0xa
 or $a1,$zero,$zero
 jal 0x80049c14
 or $a2,$zero,$zero
 j @load
 nop
done:
 lw $ra,0x20($sp)
 lw $a0,0x1c($sp)
 addiu $sp,$sp,0x28
 addiu $sp,$sp,-0x60
 j 0x80031a00
 sw $s2,0x58($sp)
''',STUB)
    assert len(st)<=STUBEND-STUB,(len(st),STUBEND-STUB)
    return dict(blob=b,stub=st,addr=a,info=B,ns=ns,load=load,end=q)
def patch_exe(exe,H):
    e=bytearray(exe)
    def rd(a): return struct.unpack_from('<I',e,a-0x80010000+0x800)[0]
    def wr(a,b): e[a-0x80010000+0x800:a-0x80010000+0x800+len(b)]=b
    assert bytes(e[0xb40:0xb40+8])==b'Callback' or b'Callback(' in e[0xb30:0xb50],e[0xb30:0xb50]
    wr(STUB,H['stub'])
    assert (rd(0x800319f8),rd(0x800319fc))==(0x27bdffa0,0xafb20058); wr(0x800319f8,asm(f'j {STUB:#x}\nnop',0x800319f8)[0])
    N=RES+SIZE; assert (rd(0x8004ec40),rd(0x8004ec44))==(0x3c04800d,0x24843390); wr(0x8004ec40,asm(f'lui $a0,{hi(N)}\naddiu $a0,$a0,{lo(N)}',0x8004ec40)[0])
    assert rd(0x80021fe4)==0x0c0111af,hex(rd(0x80021fe4)); wr(0x80021fe4,asm(f"jal {H['addr']['code']:#x}",0x80021fe4)[0])
    return bytes(e)
if __name__=='__main__':
    H=build(); B=H['info']; print('글',len(B['texts']),'자리',B['n'],'글자',len(B['chars']),'한 쪽 최대',B['mx'],'자료',hex(H['load']-RES),'섹터',H['ns'],'끝',hex(H['end']-RES),'스텁',len(H['stub']))
    md=capstone.Cs(capstone.CS_ARCH_MIPS,capstone.CS_MODE_MIPS32+capstone.CS_MODE_LITTLE_ENDIAN)
    I=list(md.disasm(H['stub'],STUB)); C=H['addr']['code']; I2=list(md.disasm(H['blob'][C-RES:H['addr']['r1']-RES],C)); print(len(I)*4==len(H['stub']))
    # 로드 지연 검사
    for L in(I,I2):
        for p,q in zip(L,L[1:]):
            if p.mnemonic in('lw','lh','lhu','lbu','lb'):
                r=p.op_str.split(',')[0]; ops=q.op_str.split(','); src=ops[1:] if q.mnemonic not in('sw','sh','sb','beqz','bnez','blez','bgtz','bltz','beq','bne','jr') else ops
                if any(r in o for o in src): print('로드 지연!',hex(p.address),p.mnemonic,p.op_str,'→',q.mnemonic,q.op_str)
    if len(sys.argv)>1:
        for i in I+I2: print('%08x %-6s %s'%(i.address,i.mnemonic,i.op_str))
