# -*- coding: utf-8 -*-
"""V.BIN = 머리 0x60(0x38 개수, 0x3c 자료 크기) + 사각형 16B(0,x,y,w,h,0,0,0) × 개수 + 화소(차례로 w*h*2)"""
import struct,glob,numpy as np
def rects(d):
    n,z=struct.unpack_from('<2I',d,0x38); o=0x60+n*16; out=[]
    for i in range(n):
        a,x,y,w,h,b,c,e=struct.unpack_from('<8H',d,0x60+16*i); out.append((x,y,w,h,o,(a,b,c,e))); o+=w*h*2
    return out,o,z
def px4(b,w,h): a=np.frombuffer(b,'u1').reshape(h,w*2); return np.stack([a&15,a>>4],2).reshape(h,w*4)
def allv(): return sorted(p.replace('\\','/')[10:] for p in glob.glob('work/disc/*/**/V.BIN',recursive=True))
