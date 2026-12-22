# -*- coding: utf-8 -*-
"""S.BIN = u32 개수, u32 자료 크기, 32B 레코드(깃발,우선,높이u16,길이,0,0,SPU 주소,…) + SPU ADPCM.
전투 = 앞쪽 소리는 S/SM.BIN(공통, SPU 0x1010~0x3e430), 0x3e430 부터 미션 S.BIN. 메뉴·동영상 = 0x1010 부터 제 파일."""
import struct,numpy as np
F=((0,0),(60,0),(115,-52),(98,-55),(122,-60))
def recs(d): n,t=struct.unpack_from('<2I',d,0); return n,t,[struct.unpack_from('<BBHI2IIHHII',d,8+32*i) for i in range(n)]
def dec(d):
    o=[];a=b=0
    for i in range(0,len(d)-15,16):
        h,f=d[i],d[i+1]; s=h&15; k=min(h>>4,4); f0,f1=F[k]
        for x in d[i+2:i+16]:
            for q in(x&15,x>>4):
                q=(q-16 if q>7 else q)<<12; v=(q>>s)+((a*f0+b*f1+32)>>6); v=max(-32768,min(32767,v)); b,a=a,v; o.append(v)
        if f&1: break
    return np.array(o,'<i2')
