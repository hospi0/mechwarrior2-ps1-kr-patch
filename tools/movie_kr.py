# -*- coding: utf-8 -*-
"""동영상 자막: 자막이 뜨는 프레임만 다시 인코드(psxavenc sbs, 같은 섹터 안)해 원본 섹터의 영상 자료만 바꿈. 나머지 섹터는 원본 그대로.
소리는 V/*.BIN 에 따로 있음. 프레임 시각 = 첫 섹터/150 초.  python tools/movie_kr.py IN FI …"""
import os,sys,struct,subprocess,functools,numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); FF='C:/claude/utils/ps1/ffmpeg.exe'; ENC='C:/claude/utils/ps1/psxavenc.exe'
FT=ImageFont.truetype('C:/claude/utils/font/nanum-gothic/NanumGothicBold.ttf',15*4); W,H=320,240; LINE=296; LH=18; BOT=228
def tw(s): return FT.getlength(s)/4
def wrap(t,k=None):
    ws=t.split(' '); n=len(ws)
    for L in(1,2,3,4):
        @functools.lru_cache(None)
        def f(i,k):
            if k==1: w=tw(' '.join(ws[i:])); return (w*w,(n,)) if w<=LINE and i<n else (9e18,())
            r=(9e18,())
            for j in range(i+1,n):
                w=tw(' '.join(ws[i:j]))
                if w>LINE: break
                c,q=f(j,k-1)
                if c+w*w<r[0]: r=(c+w*w,(j,)+q)
            return r
        c,q=f(0,L)
        if c<9e17:
            o=[];i=0
            for j in q: o.append(' '.join(ws[i:j])); i=j
            return o
    raise SystemExit('폭 넘침 '+t)
def cues(n):
    o=[]
    for l in open(ROOT+'/trans/movie.tsv',encoding='utf-8'):
        m,a,b,t=l.rstrip('\n').split('\t')
        if m==n:
            L=wrap(t); assert len(L)<=2,('세 줄',t); o.append((float(a),float(b),L))
    return o
def draw(fr,L):
    im=Image.new('L',(W*4,H*4)); d=ImageDraw.Draw(im); y0=BOT-LH*len(L)
    for k,l in enumerate(L): d.text(((W*4-FT.getlength(l))/2,(y0+k*LH)*4),l,font=FT,fill=255)
    a=np.asarray(im.resize((W,H),Image.LANCZOS),'f4')/255; o=np.clip(cv2.GaussianBlur(cv2.dilate(a,np.ones((3,3),'u1')),(3,3),.7)*2,0,1)
    out=fr.astype('f4')*(1-o[...,None]*.92); return np.clip(out*(1-a[...,None])+245*a[...,None],0,255).astype('u1')
def dec(p):
    r=subprocess.run([FF,'-v','error','-f','psxstr','-i',p,'-map','0:v','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE).stdout
    return np.frombuffer(r,'u1').reshape(-1,H,W,3)
def index(d):
    F={}
    for i in range(len(d)//2352):
        k,t,f=struct.unpack_from('<2HI',d,i*2352+28); F.setdefault(f,[]).append(i)
    return F
def run(n):
    src=f'{ROOT}/work/movie/{n}.STR'; d=bytearray(open(src,'rb').read()); F=index(d); fr=dec(src); assert len(fr)==len(F); C=cues(n); ns=10 if n=='IN' else 15
    sel=[]
    for f,S in sorted(F.items()):
        t=S[0]/150; L=next((L for a,b,L in C if a<=t<b),None)
        if L: sel.append((f,L))
    want=[draw(fr[f-1],L) for f,L in sel]; tmp=f'{ROOT}/work/movie/kr/{n}'
    p=subprocess.Popen([FF,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','320x240','-r','15','-i','-','-c:v','ffv1','-pix_fmt','bgr0',tmp+'.avi'],stdin=subprocess.PIPE)
    for a in want+[want[-1]]*2: p.stdin.write(a.tobytes()*4)   # psxavenc 가 한 장씩 밀 수 있어 4번씩 넣고 가운데를 씀
    p.stdin.close(); p.wait(); sz=ns*2016
    subprocess.run([ENC,'-q','-t','sbs','-v','v2','-s','320x240','-a',str(sz),tmp+'.avi',tmp+'.sbs'],check=True); b=open(tmp+'.sbs','rb').read(); assert len(b)//sz>=len(sel)*4,(len(b)//sz,len(sel))
    maxw=max(struct.unpack_from('<H',d,S[0]*2352+44)[0] for S in F.values()); mw=0
    ALT={}
    def alt(r):
        if r not in ALT:
            z2=int(sz*r)//16*16; subprocess.run([ENC,'-q','-t','sbs','-v','v2','-s','320x240','-a',str(z2),tmp+'.avi',tmp+f'.sbs{r}'],check=True); ALT[r]=(z2,open(tmp+f'.sbs{r}','rb').read()); os.remove(tmp+f'.sbs{r}')
        return ALT[r]
    for k,(f,L) in enumerate(sel):
        K=4*k+2; q=b[K*sz:K*sz+sz]
        for r in(.9,.8,.7,.6):       # 원본 최대 코드 수를 넘는 프레임은 더 작게(해독 버퍼 보호)
            if struct.unpack_from('<H',q)[0]<=maxw: break
            z2,b2=alt(r); q=b2[K*z2:K*z2+z2].ljust(sz,b'\0')
        assert struct.unpack_from('<H',q)[0]<=maxw
        hw,mg,qs,ver=struct.unpack_from('<4H',q); assert mg==0x3800 and ver==2,(hex(mg),ver); mw=max(mw,hw); e=len(q.rstrip(b'\0')); z=min(sz,(e+7)//4*4)
        for j,i in enumerate(F[f]):
            o=i*2352+24; assert struct.unpack_from('<H',d,o+4)[0]==j; struct.pack_into('<I',d,o+12,z); d[o+20:o+28]=q[:8]; d[o+32:o+2048]=q[j*2016:j*2016+2016].ljust(2016,b'\0')
    open(tmp+'.STR','wb').write(d); g=dec(tmp+'.STR'); assert len(g)==len(fr)
    ps=[10*np.log10(65025/max(.01,((g[f-1].astype('f4')-w)**2).mean())) for (f,_),w in zip(sel,want)]; same=all((g[i]==fr[i]).all() for i in range(len(fr)) if i+1 not in {f for f,_ in sel})
    T=[]
    for a,b2,L in C:
        f=[f for f,S in F.items() if a<=S[0]/150<b2]; T.append(Image.fromarray(g[f[len(f)//2]-1]))
    sh=Image.new('RGB',(320*5,240*(-(-len(T)//5))))
    for k,t in enumerate(T): sh.paste(t,(k%5*320,k//5*240))
    sh.save(f'{ROOT}/work/pv/mv_{n}.png'); lo=[(sel[i][0],round(float(x),1)) for i,x in enumerate(ps) if x<24]; print(n,'24dB 미만',len(lo),lo[:6]); print(n,'자막 프레임',len(sel),'/',len(fr),'화질 최저 %.1f 평균 %.1f dB'%(min(ps),np.mean(ps)),'나머지 같음',same,'코드 수 최대 원본',maxw,'새',mw)
if __name__=='__main__':
    for n in sys.argv[1:]: run(n)
