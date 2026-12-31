"""Deterministic tileable albedo, tangent-space normals and ORM multipliers."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from lighting import png

root=Path(__file__).resolve().parents[1]/'public'
rng=np.random.default_rng(2027)
def tile(size,kind):
    y,x=np.mgrid[:size,:size].astype('f')
    def noise(nx,ny):
        a=rng.normal(size=(ny,nx)).astype('f')
        u,v=x*(nx/size),y*(ny/size)
        i,j=u.astype(int),v.astype(int)
        u-=i
        v-=j
        u,v=u*u*(3-2*u),v*v*(3-2*v)
        return (1-v)*((1-u)*a[j,i]+u*a[j,(i+1)%nx])+v*((1-u)*a[(j+1)%ny,i]+u*a[(j+1)%ny,(i+1)%nx])
    fine=noise(size,size)
    grime=noise(6,6)*.42+noise(18,18)*.33+noise(42,42)*.24+noise(130,130)*.15
    dust=np.clip(grime+.1,0,1)
    scratch=np.zeros_like(fine)
    for _ in range(size):
        ox,oy=rng.integers(size,size=2)
        k=np.arange(1+int(rng.random()**5*size*.14))
        a=rng.normal()*.4
        scratch[(oy+np.rint(k*np.sin(a)).astype(int))%size,(ox+k)%size]=rng.uniform(.1,1)
    tone=.95-.072*dust+.019*fine
    rough=.79+.16*grime+.06*fine
    relief=.044*fine-.22*scratch
    if kind=='fabric':
        threads=np.sin(x*np.pi/2)*np.cos(y*np.pi/2)+.38*np.cos((x+y)*np.pi/4)
        relief=.21*threads+.056*fine
        tone=.86+.114*threads+.037*fine+.039*grime
        rough=.94+.045*threads
    elif kind=='brush':
        grain=noise(6,size)
        tone+=.036*grain-.14*scratch
        relief+=.061*grain
        rough+=.11*grain-.15*scratch
    elif kind=='tread':
        # Pressed anti-slip diamonds arranged on a 32-pixel repeat.
        u,v=(x+y)%32,(x-y)%32
        plate=np.clip((np.minimum(abs(u-16),abs(v-16))-1)/2,0,1)
        relief+=.28*plate
        tone+=.096*(plate-1)-.22*scratch-.052*dust
        rough+=.13*(1-plate)-.22*scratch
    else:
        relief+=.025*noise(size//2,size//2)
        tone-=.26*scratch
        rough-=.28*scratch
    dx=np.roll(relief,1,1)-np.roll(relief,-1,1)
    dy=np.roll(relief,-1,0)-np.roll(relief,1,0)
    z=np.ones_like(dx)
    n=np.stack([dx,dy,z],2)
    n=.5+.5*n/np.linalg.norm(n,axis=2,keepdims=True)
    orm=np.stack([1-.1*dust,rough,1-.14*dust],2)
    for suffix,a in [('base',tone[:,:,None]*[1,.998,.99]),('normal',n),('orm',orm)]:
        png(root/f'{kind}-{suffix}.png',np.uint8(a.clip(0,1)*255+.5))

for name in ['fabric','brush','tread','enamel']:
    tile(512,name)
