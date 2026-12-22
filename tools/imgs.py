import numpy as np,vbin
def pal(b): p=np.frombuffer(b,'<u2').astype(int); return np.stack([(p&31)*255//31,(p>>5&31)*255//31,(p>>10&31)*255//31],1)
def pals(n,w=256): d=open('work/disc/'+n,'rb').read(); return [(i,pal(d[r[4]:r[4]+w*2])) for i,r in enumerate(vbin.rects(d)[0]) if r[2]==w and r[3]==1]
def best(a,P):
    """이웃 화소 색 차이가 가장 작은 팔레트"""
    s=a[::2,::1]; return min(P,key=lambda t:np.abs(np.diff(t[1][s].astype(int),axis=1)).mean()+ (999 if t[1].max()==0 else 0))
