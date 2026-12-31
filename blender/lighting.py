"""Static diffuse transport and HDR captures for a sealed, metre-scale habitat."""
import bpy, math, os, time, json
import numpy as np
from mathutils import Vector
from pathlib import Path

SIZE=int(os.getenv('ATLAS',2048))
SAMPLES=int(os.getenv('SPP',40))
zones={'aft':-2.24,'mid':0.,'bow':2.24}

def atlas(objects, spans):
    # Project each convex component along signed major normals, then shelf pack.
    # Micro fittings use the reserved black texel and get IBL + practical lights.
    charts=[]
    coords={}
    for ob in objects:
        me=ob.data
        name,zone=ob.name.split('_')
        n=len(me.loops)
        uv=np.zeros((n,2),np.float32)
        coords[ob]=uv
        if name in ('lamp','ice','led','amber'):continue
        normal=np.empty((n,3),np.float32)
        idx=np.empty(n,np.int32)
        pt=np.empty((len(me.vertices),3),np.float32)
        me.vertices.foreach_get('co',pt.ravel())
        me.loops.foreach_get('normal',normal.ravel())
        me.loops.foreach_get('vertex_index',idx)
        pos=pt[idx]
        axis=np.abs(normal).argmax(1)
        code=axis*2+(normal[np.arange(n),axis]<0)
        for start,end in spans[ob.name]:
            if end<=start:continue
            extent=np.ptp(pos[start:end],axis=0)
            if np.prod(np.sort(extent)[1:])<.011:continue
            for d in range(6):
                ids=np.flatnonzero(code[start:end]==d)+start
                if not len(ids):continue
                xy=np.delete(pos[ids],d//2,axis=1)
                xy-=xy.min(0)
                w,h=xy.max(0)
                if w*h<.006 or min(w,h)<.024:continue
                if w<h:w,h,xy=h,w,xy[:,::-1]
                charts.append((w,h,uv,ids,xy))
    charts.sort(key=lambda a:-a[1])
    for density in range(int(SIZE/16),7,-1):
        x,y,row=16,16,0
        boxes=[]
        for w,h,*_ in charts:
            W,H=math.ceil(w*density)+8,math.ceil(h*density)+8
            if x+W>SIZE:
                x,y,row=0,y+row,0
            if y+H>SIZE or W>SIZE:break
            boxes.append((x+4,y+4))
            row=max(row,H)
            x+=W
        else:break
    assert len(boxes)==len(charts)
    print('Atlas:',len(charts),'charts at',density,'px/m',flush=True)
    global islands
    islands=[(x,y,math.ceil(w*density),math.ceil(h*density)) for (w,h,*_), (x,y) in zip(charts,boxes)]
    for (_,_,uv,ids,xy),p in zip(charts,boxes):
        uv[ids]=(xy*density+p)/SIZE
    for ob,uv in coords.items():
        layer=ob.data.uv_layers.new(name='Radiance')
        layer.data.foreach_set('uv',uv.ravel())
        ob.data.uv_layers.active=ob.data.uv_layers['Tile']
        ob.data.uv_layers['Tile'].active_render=True

def setup(objects):
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'
    sc.cycles.samples=SAMPLES
    sc.cycles.max_bounces=5
    sc.cycles.diffuse_bounces=4
    sc.cycles.glossy_bounces=2
    sc.cycles.sample_clamp_indirect=4
    sc.cycles.use_denoising=False
    sc.world=bpy.data.worlds.new('Orbital fill')
    sc.world.color=(.048,.135,.32)
    for ob in objects:
        mat=ob.active_material
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=mat.diffuse_color
        bs.inputs['Metallic'].default_value=mat.metallic
        bs.inputs['Roughness'].default_value=mat.roughness
        if mat.name in ['lamp','led','ice','amber']:
            bs.inputs['Emission Color'].default_value=mat.diffuse_color
            bs.inputs['Emission Strength'].default_value=3.8
            mat.cycles.emission_sampling='NONE'
    def area(p,target,w,h,watts,color):
        lamp=bpy.data.lights.new('Practical','AREA')
        lamp.energy=watts
        lamp.color=color
        lamp.shape='RECTANGLE'
        lamp.size=w
        lamp.size_y=h
        ob=bpy.data.objects.new('Emitter',lamp)
        sc.collection.objects.link(ob)
        ob.location=p
        ob.rotation_euler=(Vector(target)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    for s in [-1,1]:
        for i in range(4):
            y=-3+2*i
            area((s*.78,y,2.814),(s*1.1,y,0),.19,1.65,21,(1,.82,.65))
        for z in (1.27,2.367):
            area((-1.7,s*1.18+.45,z),(-1.88,s*1.18,z-.83),.12,.63,4.5,(1,.67,.42))
    area((0,3.96,1.72),(-.4,0,.65),2.66,1,97,(.29,.63,1))
    area((1.75,.47,1.895),(1.75,.47,.95),.11,3.24,25,(1,.74,.49))
    area((0,-3.5,2.53),(0,-2.6,0),1,.18,16,(.54,.8,1))
    return sc

def bake(sc,objects,root):
    sc.cycles.samples=SAMPLES
    # Area lights already represent the luminous panels. Keep the emissive
    # geometry visible in the HDR captures only, avoiding diffuse fireflies.
    for ob in objects:
        bs=ob.active_material.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Emission Strength'].default_value=0
    img=bpy.data.images.new('Bounce',SIZE,SIZE,alpha=False,float_buffer=True)
    img.colorspace_settings.name='Non-Color'
    for ob in objects:
        ob.select_set(True)
        ob.data.uv_layers.active_index=1
        ob.data.uv_layers[1].active_render=True
        tree=ob.active_material.node_tree
        active=tree.nodes.new('ShaderNodeTexImage')
        active.image=img
        tree.nodes.active=active
    bpy.context.view_layer.objects.active=objects[0]
    print('Cycles diffuse bake',time.ctime(),flush=True)
    bpy.ops.object.bake(type='DIFFUSE',pass_filter={'DIRECT','INDIRECT','COLOR'},
        margin=3,margin_type='EXTEND',use_clear=True,uv_layer='Radiance')
    # Encode linear radiance via square root. Preserve headroom to 2.25.
    a=np.empty((SIZE,SIZE,4),np.float32)
    img.pixels.foreach_get(a.ravel())
    print('Lightmap stats',np.percentile(a[:,:,:3],[50,80,95,99,100]),flush=True)
    assert np.max(a[:,:,:3])>.02
    np.save(root.parent/'tmp'/'raw.npy',a[:,:,:3])
    (root.parent/'tmp'/'islands.json').write_text(json.dumps(islands))
    denoise(a[:,:,:3],islands,root)

def denoise(source,rects,root):
    # Filter each chart separately. No cross-island glow. Clamp outliers
    # against the local mean before applying separable binomial filters.
    rgb=np.zeros_like(source)
    for x,y,w,h in rects:
        patch=source[y:y+h,x:x+w].clip(0,2.25)
        def smooth(a,passes):
            for _ in range(passes):
                for ax in [0,1]:
                    v=a.swapaxes(0,ax)
                    b=v*2
                    b[1:]+=v[:-1]
                    b[:-1]+=v[1:]
                    b[0]+=v[0]
                    b[-1]+=v[-1]
                    a=b.swapaxes(0,ax)*.25
            return a
        ref=smooth(patch,5)
        smooth_rgb=smooth(np.minimum(patch,ref*1.8+.022),4)
        rgb[y-3:y+h+3,x-3:x+w+3]=np.pad(smooth_rgb,((3,3),(3,3),(0,0)),mode='edge')
    png(root/'bounce.png',np.uint8((rgb[::-1]/2.25)**(1/2.2)*255+.5))

def png(path,arr):
    import struct,zlib
    def chunk(name,payload):
        return struct.pack('>I',len(payload))+name+payload+struct.pack('>I',zlib.crc32(name+payload))
    h,w,c=arr.shape
    encoded=(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2 if c==3 else 6,0,0,0))+
        chunk(b'IDAT',zlib.compress(b''.join(b'\0'+row.tobytes() for row in arr),6))+chunk(b'IEND',b''))
    if path:path.write_bytes(encoded)
    return encoded

def capture(sc,root):
    cam=bpy.data.cameras.new('Capture')
    cam.type='PANO'
    cam.panorama_type='EQUIRECTANGULAR'
    sc.camera=bpy.data.objects.new('Capture',cam)
    sc.collection.objects.link(sc.camera)
    sc.camera.rotation_euler=(math.pi/2,0,0)
    sc.render.resolution_x=1024
    sc.render.resolution_y=512
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='OPEN_EXR'
    sc.render.image_settings.color_depth='16'
    sc.cycles.samples=12
    sc.render.use_persistent_data=False
    for zone,y in zones.items():
        sc.camera.location=(0,y,1.56)
        sc.render.filepath=str(root.parent/'tmp'/(zone+'.exr'))
        bpy.ops.render.render(write_still=True)
    (root/'probes.json').write_text(json.dumps(zones))
