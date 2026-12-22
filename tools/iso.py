# -*- coding: utf-8 -*-
"""PS1 원본 트랙 1(MODE2/2352) 읽기 전용: files() = [(LBA,크기,이름)], rd(이름), raw(이름)"""
import struct
G='MechWarrior 2 - 31st Century Combat - Arcade Combat Edition (USA)'
DIR='D:/hospi/My Documents/한글패치/PS1/ps/'+G+'/'; T1=G+' (Track 01).bin'
class Iso:
    def __init__(s,p=DIR+T1):
        s.f=open(p,'rb'); s.f.seek(0,2); s.nsec=s.f.tell()//2352; r=s.sec(16)[156:190]; s.L=[]; s.go(struct.unpack_from('<I',r,2)[0],struct.unpack_from('<I',r,10)[0],''); s.L.sort(); s.F={n:(l,z) for l,z,n in s.L}
    def rawsec(s,l): s.f.seek(l*2352); return s.f.read(2352)
    def sec(s,l): return s.rawsec(l)[24:2072]
    def go(s,l,z,p):
        for i in range((z+2047)//2048):
            d=s.sec(l+i); q=0
            while q<2048 and d[q]:
                n=d[q]; a,z2=struct.unpack_from('<I',d,q+2)[0],struct.unpack_from('<I',d,q+10)[0]; m=d[q+33:q+33+d[q+32]]
                if m not in(b'\0',b'\1'):
                    m=m.decode('latin1').split(';')[0]
                    if d[q+25]&2: s.go(a,z2,p+m+'/')
                    else: s.L.append((a,z2,p+m))
                q+=n
    def rd(s,n): l,z=s.F[n]; return b''.join(s.sec(l+i) for i in range((z+2047)//2048))[:z]
    def raw(s,n): l,z=s.F[n]; s.f.seek(l*2352); return s.f.read((z+2047)//2048*2352)
