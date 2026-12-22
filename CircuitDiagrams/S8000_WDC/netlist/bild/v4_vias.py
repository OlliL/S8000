import cv2,numpy as np,json
from multiprocessing import Pool
import os; S=os.environ['WDC_TMP'].rstrip('/')+'/'
XY=json.load(open(S+'nets_b.json'))['xy']; V=np.array([p for k,p in XY.items() if k[0]=='V' and 330<p[0]<8980 and 740<p[1]<8100])
yy,xx=np.mgrid[-34:35,-34:35]; rr=np.hypot(xx,yy); TPL=np.where(rr<=19,200,np.where(rr<=24,110,0)).astype(np.uint8)
def f(k):
    cv2.setNumThreads(2); o=np.load(S+f'topa{k}.npy'); mn=cv2.GaussianBlur(o.min(2),(0,0),1.5); n=cv2.matchTemplate(mn,TPL,cv2.TM_CCOEFF_NORMED); return cv2.copyMakeBorder(np.clip(n*255,0,255).astype(np.uint8),34,34,34,34,cv2.BORDER_CONSTANT)
if __name__=='__main__':
    with Pool(3) as p: E=np.sort(np.stack(p.map(f,range(1,7))),0)
    e=((E[-1].astype(np.uint16)+E[-2]+E[-3])//3).astype(np.uint8); np.save(S+'viascore.npy',e)
    Q=70
    # je Region: aufsummierte Trefferkarte der Vias -> gemeinsame Verschiebung
    print('Region x,y: Verschiebung, Guete (Spitze/2.Spitze), Vias')
    for cy in range(1300,8100,1100):
        z=[]
        for cx in range(700,9000,900):
            s=V[(abs(V[:,0]-cx)<650)&(abs(V[:,1]-cy)<750)]; a=np.zeros((2*Q+1,2*Q+1))
            for x,y in s.round().astype(int):
                if Q<x<9276-Q and Q<y<8899-Q: a+=np.clip(e[y-Q:y+Q+1,x-Q:x+Q+1].astype(float)-120,0,None)
            a=cv2.GaussianBlur(a,(0,0),2.5); j=np.unravel_index(a.argmax(),a.shape); b=a.copy(); b[max(0,j[0]-12):j[0]+13,max(0,j[1]-12):j[1]+13]=0
            z.append(f'{j[1]-Q:+3d},{j[0]-Q:+3d} {a.max()/max(b.max(),1):.1f} n{len(s):<3d}')
        print(cy,' | '.join(z))
