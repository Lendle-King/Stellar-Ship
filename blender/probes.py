"""Bake Babylon ENV v2 files from Cycles linear OpenEXR panoramas, offline."""
import bpy, sys, math, json
import numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from lighting import png, zones

def sample(im,v):
    # Right-handed Babylon reverses cubemap Z. +Z here points to the bow.
    h,w,_=im.shape
    u=(np.arctan2(v[...,0],v[...,2])/(2*np.pi)+.5)*w-.5
    y=(np.arcsin(np.clip(v[...,1],-1,1))/np.pi+.5)*h-.5
    i=np.floor(u).astype(int)
    j=np.floor(y).astype(int).clip(0,h-2)
    a,b=(u-i)[...,None],(y-j).clip(0,1)[...,None]
    return (1-b)*((1-a)*im[j,i%w]+a*im[j,(i+1)%w])+b*((1-a)*im[j+1,i%w]+a*im[j+1,(i+1)%w])

def unit(v):
    return v/np.linalg.norm(v,axis=-1,keepdims=True)

def prefilter(im,n,alpha,count):
    # GGX half-vector importance sampling, weighted by N.L with V=N.
    if not alpha:return sample(im,n)
    tangent=unit(np.cross(np.where(abs(n[...,1:2])<.97,[0,1,0],[1,0,0]),n))
    bitangent=np.cross(n,tangent)
    total=np.zeros(n.shape)
    weights=0
    for i in range(count):
        u=(i+.5)/count
        cos2=(1-u)/(1-u+alpha**2*u)
        z=2*cos2-1
        if z<=0:continue
        phi=2.39996323*i
        offset=math.sqrt(1-z*z)*(tangent*math.cos(phi)+bitangent*math.sin(phi))
        total+=sample(im,z*n+offset)*z
        weights+=z
    return total/weights

def env(im,path,size=256):
    data=bytearray()
    spec={'mipmaps':[],'lodGenerationScale':.8}
    # Direct & indirect diffuse are supplied separately by the UV atlas.
    sh={k:[0,0,0] for k in ['x','y','z','xx','yy','zz','xy','yz','zx']}
    header=dict(version=2,width=size,imageType='image/png',irradiance=sh,specular=spec)
    for level in range(int(math.log2(size))+1):
        m=size>>level
        u,v=np.meshgrid((np.arange(m)+.5)*2/m-1,1-(np.arange(m)+.5)*2/m)
        a=np.ones_like(u)
        faces=[(a,-v,-u),(-a,-v,u),(u,a,v),(u,-a,-v),(u,-v,a),(-u,-v,-a)]
        for face in faces:
            n=unit(np.stack(face,-1))
            alpha=min(1,2**(level/.8)/size) if level else 0
            rgb=prefilter(im,n,alpha,min(480,12*2**level))
            d=np.floor(255/np.maximum(1,rgb.max(-1,keepdims=True)))
            rgba=np.concatenate([255*(rgb*d/255)**(1/2.2),d],axis=2)
            chunk=png(None,np.uint8(np.clip(rgba+.5,0,255)))
            spec['mipmaps'].append(dict(position=len(data),length=len(chunk)))
            data.extend(chunk)
    path.write_bytes(bytes.fromhex('86168796f6d69636')+json.dumps(header).encode()+b'\0'+data)
    print('Wrote',path,len(data),flush=True)

root=Path(__file__).resolve().parents[1]
for name in zones:
    src=bpy.data.images.load(str(root/'tmp'/(name+'.exr')))
    im=np.empty((src.size[1],src.size[0],4),np.float32)
    src.pixels.foreach_get(im.ravel())
    im=im[:,:,:3].clip(0,12)
    # Suppress isolated high-energy path samples before building the mip chain.
    for axis in [0,1]*2:
        im=(np.roll(im,1,axis)+2*im+np.roll(im,-1,axis))*.25
    assert im.max()>1, 'Expected linear HDR capture'
    env(im,root/'public'/(name+'.env'))
