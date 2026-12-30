import sys;sys.path.insert(0,'araclar')
import denetim as D, numpy as np
from scipy.spatial import cKDTree
name=sys.argv[1]; tr=D.Trick(name)
for k in map(int,sys.argv[2:]):
    P,N=tr.points(k); print('KARE',k,round(k/60,2))
    V=np.concatenate([tr.skin[s][0][k] for s in('Sag','Sol')]);M=np.concatenate([tr.skin[s][1][k] for s in('Sag','Sol')])
    pt=np.concatenate([np.char.add(s+' ',tr.hands[s].part) for s in('Sag','Sol')])
    t=cKDTree(V)
    A=(tr.points(k-3)[0]-2*P+tr.points(k+3)[0])/(3/60)**2
    for g in D.groups(P,N,tr.T):
        if len(g)<10: continue
        q=P[g].reshape(-1,3); d,i=t.query(q); s=((q-V[i])*M[i]).sum(1); d=np.where(s<0,0,d); c=q.mean(0)
        print(' paket',g[0],g[-1],'n',len(g),'orta',c.round(2),'normal',N[g[len(g)//2],58].round(2),'ivme/g',(A[g].mean((0,1))/98).round(2),'min z',q[:,2].min().round(3))
        for x in np.unique(pt[i]):
            m=(pt[i]==x)
            if d[m].min()<.05: 
                j=m&(d<.022); print('   ',x,'uzak',(d[m].min()*100).round(1),'n',j.sum(), 'yer',(q[j].mean(0)-c).round(2) if j.any() else '', 'dik',M[i[j]].mean(0).round(2) if j.any() else '')
