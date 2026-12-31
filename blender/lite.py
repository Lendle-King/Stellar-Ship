"""Cull only faces invisible throughout the camera volume; preserve baked UVs.

The exporter emits a flat, untransformed triangle list per material/zone.
Reject incompatible input rather than applying world-space bounds to local data.
"""
import gzip
import json
import struct
from pathlib import Path
import numpy as np

root=Path(__file__).resolve().parents[1]/'public'
buf=gzip.decompress((root/'hab.bin').read_bytes())
length=struct.unpack_from('<I',buf,12)[0]
doc=json.loads(buf[20:20+length])
data=memoryview(buf)[28+length:]
assert all(not set(('matrix','rotation','translation','scale','children')).intersection(n) for n in doc['nodes'])
access=doc['accessors']
views=doc['bufferViews']
output=bytearray()
written=set()

def read(i):
    a=access[i]
    v=views[a['bufferView']]
    assert 'byteStride' not in v and 'sparse' not in a and i not in written
    dtype={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']]
    size={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    return np.frombuffer(data,dtype=dtype,count=size*a['count'],
       offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,size)

def write(i,values):
    a=access[i]
    v=views[a['bufferView']]
    written.add(i)
    a['count']=len(values)
    a.pop('byteOffset',None)
    if 'min' in a:a['min']=values.min(axis=0).tolist()
    if 'max' in a:a['max']=values.max(axis=0).tolist()
    v.update(byteOffset=len(output),byteLength=values.nbytes)
    output.extend(values.tobytes())
    output.extend(b'\0'*(-len(output)%4))

# Babylon coordinates. This AABB encloses every walkable position with margin.
lo=np.array([-1.42,1.48,-2.95])
hi=np.array([1.42,1.72,3.47])
count=0
for mesh in doc['meshes']:
    for part in mesh['primitives']:
        assert part.get('mode',4)==4
        pos=read(part['attributes']['POSITION'])
        ids=read(part['indices']).reshape(-1,3)
        a,b,c=pos[ids].transpose(1,0,2).astype('d')
        normal=np.cross(b-a,c-a)
        # Support point maximises dot(normal, eye - a) over the entire box.
        support=np.where(normal>0,hi,lo)
        keep=(normal*(support-a)).sum(axis=1)>=0
        used,renumber=np.unique(ids[keep].ravel(),return_inverse=True)
        if len(used)==0: # Retain the original batch if wholly back-facing.
            count+=len(ids)
            continue
        for key in part['attributes'].values():
            write(key,read(key)[used])
        write(part['indices'],renumber.reshape(-1,1).astype(ids.dtype))
        count+=int(keep.sum())
assert len(written)==len(access)
doc['buffers'][0]['byteLength']=len(output)
info=json.dumps(doc,separators=(',',':')).encode()
info+=b' '*(-len(info)%4)
out=struct.pack('<4sIII4s',b'glTF',2,28+len(info)+len(output),len(info),b'JSON')
out+=info+struct.pack('<I4s',len(output),b'BIN\0')+output
(root/'lite.bin').write_bytes(gzip.compress(out,compresslevel=6,mtime=0))
print('Lite triangles',count)
