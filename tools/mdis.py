# -*- coding: utf-8 -*-
"""SLUS_004.01 역어셈: python tools/mdis.py 0x80012345 [바이트 16진] / xref 0x80076e18"""
import sys,struct,capstone
d=open('work/disc/SLUS_004.01','rb').read(); BASE=0x80010000; T=d[0x800:]
md=capstone.Cs(capstone.CS_ARCH_MIPS,capstone.CS_MODE_MIPS32+capstone.CS_MODE_LITTLE_ENDIAN); md.skipdata=True
W=struct.unpack(f'<{len(T)//4}I',T)
def s16(x): return x-0x10000 if x&0x8000 else x
def xref(a):
    o=[];hi={}
    for i,w in enumerate(W):
        op=w>>26; rs=w>>21&31; rt=w>>16&31; im=w&0xffff
        if w==a: o.append((BASE+i*4,'자료'))
        if op in(2,3) and ((w&0x3ffffff)<<2|0x80000000)==a: o.append((BASE+i*4,'jal' if op==3 else 'j'))
        if op==15: hi[rt]=(im<<16,i)
        elif op in(9,8,13,32,33,35,36,37,40,41,43) and rs in hi and i-hi[rs][1]<24:
            v=(hi[rs][0]+(im if op==13 else s16(im)))&0xffffffff
            if v==a: o.append((BASE+i*4,{9:'주소',8:'주소',13:'주소',35:'lw',43:'sw',40:'sb',41:'sh',36:'lbu',37:'lhu',33:'lh',32:'lb'}[op]))
        if op in(35,43,40,41,36,37,33,32,9) and rs==28 and (GP+s16(im))&0xffffffff==a: o.append((BASE+i*4,'gp '+{35:'lw',43:'sw',40:'sb',41:'sh',36:'lbu',37:'lhu',33:'lh',32:'lb',9:'주소'}[op]))
    return o
GP=0
for i in range((0x8004ec04-BASE)//4,(0x8004ec04-BASE)//4+60):
    w=W[i]
    if w>>16==0x3c1c: h=(w&0xffff)<<16
    if w>>16==0x279c: GP=h+s16(w&0xffff)
def dis(a,n=0x80):
    for i in md.disasm(T[a-BASE:a-BASE+n],a):
        t=i.op_str; g=''
        if '($gp)' in t: g='   ; [%08x]'%(GP+int(t.split(',')[-1].split('(')[0].strip() or '0',0))
        print('%08x %-8s %s%s'%(i.address,i.mnemonic,t,g))
if __name__=='__main__':
    if sys.argv[1]=='xref':
        print('gp',hex(GP))
        for a in sys.argv[2:]: print(a,[(hex(x),k) for x,k in xref(int(a,16))])
    else: dis(int(sys.argv[1],16),int(sys.argv[2],16) if len(sys.argv)>2 else 0x80)
