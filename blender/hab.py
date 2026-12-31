"""Kestrel orbital habitat. All dimensions in metres, +Y points to the cupola."""
import bpy, bmesh, math, random, gzip, json
from math import sin, cos, pi
from mathutils import Vector, Matrix
from pathlib import Path
import numpy as np

import sys,os
sys.path.insert(0,str(Path(__file__).parent))
import lighting
root = Path(__file__).resolve().parents[1] / 'public'
root.mkdir(exist_ok=True)
(root.parent/"tmp").mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(41)
# Swatches in sRGB, metalness, perceptual roughness
palette = {
    'shell': ('d6d4c6', .09, .42), 'porcelain': ('f4f1df', .04,.33),
    'alloy': ('78838a',.56,.38), 'nickel': ('c2c4ba',.79,.27),
    'rubber': ('19212a',.04,.66), 'slate': ('394654',.32,.4),
    'ink': ('0b1017',.15,.47), 'deck': ('656e72',.38,.51),
    'rescue': ('e4561c',.1,.41), 'brass': ('f6ab30',.34,.33),
    'canvas': ('365b64',0,.92), 'linen': ('cdc1a7',0,.9),
    'leaf': ('63914d',0,.65), 'fern': ('385c34',0,.64),
    'lamp': ('ffebc9',0,.4), 'ice': ('98eaff',0,.4),
    'led': ('66fbc1',0,.4), 'amber': ('ff8422',0,.4)
}
batches = {}
spans = {}
objects = []
cache = {}
marks = []
# Compact baked ambient visibility field. Blockers are stamped in a 4 cm grid.
grid = np.zeros((150,224,100),np.float32)
base = np.array([75,112,12])
def stamp(p,d):
    a,b = [np.clip(np.round((np.array(p)+np.array(d)*s)*25+base).astype(int),0,grid.shape) for s in (-.5,.5)]
    grid[a[0]:b[0],a[1]:b[1],a[2]:b[2]] = 1

def part(m, p, d, bevel=.006, rot=None, sides=0, soft=False):
    r = min(bevel,min(d)*.46)
    key = (d,r,sides,soft)
    if key not in cache:
        bm=bmesh.new()
        if sides:
            bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=sides,
                radius1=.5,radius2=.5,depth=1)
        else:
            bmesh.ops.create_cube(bm,size=1)
        bmesh.ops.scale(bm,vec=d,verts=list(bm.verts))
        if r:
            edges = [e for e in bm.edges if not sides or abs(e.verts[0].co.z-e.verts[1].co.z)<1e-6]
            bmesh.ops.bevel(bm,geom=edges,offset=r,segments=5 if soft else 3 if r>.014 else 2 if r>.003 else 1,profile=.5,affect='EDGES')
        if soft:
            bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=3,use_grid_fill=True)
            for v in bm.verts:
                x,y,z=v.co
                v.co.z += min(.011,d[2]*.045)*sin(22*y+sin(7*x))*cos(x*9+6*y)
        bm.verts.index_update()
        cache[key]=([v.co.copy() for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces])
        bm.free()
    verts,faces=cache[key]
    zone='aft' if p[1]<-1.15 else 'bow' if p[1]>1.15 else 'mid'
    group=m+'_'+zone
    vs,fs=batches.setdefault(group,([],[]))
    ranges=spans.setdefault(group,[])
    first=ranges[-1][1] if ranges else 0
    ranges.append((first,first+sum(map(len,faces))))
    offset=len(vs)
    if not rot and min(d)>.035:
        stamp(p,d)
    c=Vector(p)
    vs.extend(c+(rot@v if rot else v) for v in verts)
    fs.extend(tuple(offset+i for i in f) for f in faces)

def tube(m,a,b,r,n=16,bevel=.002):
    a,b=Vector(a),Vector(b)
    part(m,tuple((a+b)*.5),(2*r,2*r,(a-b).length),bevel,(b-a).to_track_quat('Z','Y').to_matrix(),n)

def rot(axis,angle):
    return Matrix.Rotation(angle,3,axis)

def tag(face,p,w,h,label,bg='clear',fg='#17232b'):
    marks.append([face,p,w,h,label,bg,fg])

def bolt(p,axis):
    c=Vector(p)
    v=Vector(axis)
    tube('rubber',c,c+v*.004,.016,12,0)
    tube('nickel',c+v*.003,c+v*.009,.011,6,.001)
    tube('ink',c+v*.009,c+v*.010,.005,6,0)

# Floor tiles / access trenches
B=part
B('rubber',(0,0,-.08),(5.2,8.2,.1))
for i in range(8):
    y=i-3.5
    for x in [-1.94,-.56,.56,1.94]:
        width=1.10
        B('deck',(x,y,-.027),(width,.984,.052),.009)
        B('slate',(x,y,-.002),(width-.09,.896,.009),.004)
        B('deck',(x,y,.001),(width-.118,.868,.01),.004)
        for s in [-1,1]:
            B('ink',(x+s*.385,y,.008),(.057,.19,.006))
            B('alloy',(x+s*.385,y,.012),(.026,.128,.006))
            for t in [-1,1]:
                bolt((x+.456*s,y+.408*t,.005),(0,0,1))
    for s in [-1,1]:
        B('ink',(1.25*s,y,-.015),(.25,.99,.032))
        for k in range(22):
            B('alloy',(1.25*s,y-.462+k*.044,.001),(.21,.017,.017),.003)
        B('brass',(1.099*s,y,.002),(.024,.83,.004))
        B('nickel',(1.384*s,y,0),(.032,.99,.013))
    if i in (1,4,6):
        tag('floor',(0,y,.014),.75,.17,'▲   FWD    /    07','clear','#e3d9bd')

# Shell, bays, strip lighting and overhead service lines
for s in [-1,1]:
    B('slate',(s*2.56,0,1.5),(.12,8,3.2))
    for i in range(8):
        y=i-3.5
        B('shell',(s*2.47,y,1.36),(.08,.985,2.58),.018)
        B('alloy',(s*2.33,y,2.79),(.13,.982,.68),.018,rot('Y',-s*.76))
        B('shell',(s*2.30,y,2.77),(.14,.933,.57),.02,rot('Y',-s*.76))
        B('porcelain',(s*1.48,y,3.075),(1.13,.985,.095),.018)
        B('slate',(s*.78,y,3.04),(.32,.987,.13),.018)
        B('ink',(s*.78,y,2.977),(.235,.91,.04))
        B('lamp',(s*.78,y,2.952),(.17,.835,.02))
        for j in [-1,1]:
            B('alloy',(s*.78,y+j*.436,2.949),(.215,.021,.026))
        B('shell',(s*.298,y,3.02),(.58,.977,.105),.012)
        for k in range(7):
            B('slate',(s*.32,y+.05*k-.15,2.966),(.32,.021,.008))
        B('rubber',(s*1.48,y,3.023),(.7,.74,.022))
        B('shell',(s*1.48,y,3.01),(.674,.719,.024))
    for j,(x,z,r,m) in enumerate([(2.18,2.72,.072,'nickel'),(2.07,2.84,.042,'rescue'),(1.95,2.93,.049,'rubber'),(1.85,2.938,.022,'brass'),(.588,2.983,.019,'alloy')]):
        tube(m,(s*x,-4,z),(s*x,4,z),r,24)
        for y in [-3.7,-2.25,-.28,1.77,3.53]:
            for t in [-.046,.046]:
                tube('slate',(s*x,y+t-.018,z),(s*x,y+t+.018,z),r+.011)
            tube('alloy',(s*x,y-.029,z),(s*x,y+.029,z),r+.018)
    for y in [-3.91,-2,0,2,3.91]:
        B('slate',(1.01*s,y,2.975),(2.065,.122,.21),.024)
        B('shell',(1.01*s,y,2.951),(2.04,.14,.204),.025)
        B('shell',(2.13*s,y,2.67),(.25,.15,.67),.03,rot('Y',-s*.73))
        B('alloy',(2.375*s,y,1.36),(.19,.132,2.31),.019)
        for x in [.12,1.73]:
            bolt((s*x,y,2.85),(0,0,-1))
B('rubber',(0,0,3.19),(5.1,8.2,.18))

# Window surround: overlapping mitres with a deep pressure seal
def frame(y,z,w,h,cut,th,depth,m):
    for s in [-1,1]:
        B(m,(s*w,y,z),(th,depth,2*(h-cut)+.84*th),.012)
        B(m,(0,y,z+s*h),(2*(w-cut)+.84*th,depth,th),.012)
        for t in [-1,1]:
            B(m,(s*(w-cut/2),y,z+t*(h-cut/2)),(th,depth,cut*1.414+.8*th),.012,rot('Y',-s*t*pi/4))

B('slate',(0,4.04,.48),(5.3,.24,.96))
B('slate',(0,4.04,2.88),(5.3,.24,.64))
for s in [-1,1]:
    B('slate',(s*2.19,4.04,1.78),(.88,.24,1.72))
    for t in [-1,1]:
        B('slate',(s*1.72,4.04,1.76+t*.76),(.38,.24,.53),.014,rot('Y',-s*t*pi/4))
    B('shell',(s*2.17,3.86,1.64),(.46,.2,2.27),.038)
    B('rubber',(s*2.17,3.75,1.66),(.255,.06,1.52),.024)
    B('lamp',(s*2.17,3.712,1.66),(.095,.03,1.333))
    for z in [1.08,2.24]:
        B('slate',(s*2.17,3.69,z),(.24,.05,.04))
    tube('brass',(s*1.94,3.36,1.18),(s*1.94,3.36,2.06),.031)
    for z in [1.18,2.06]:
        tube('slate',(s*1.94,3.33,z),(s*1.94,3.81,z),.047)
for m,y,w,h,c,t,d in [('shell',3.85,1.75,.8,.31,.32,.28),('rescue',3.69,1.743,.798,.31,.126,.075),('nickel',3.76,1.633,.688,.258,.112,.12),('rubber',3.87,1.55,.605,.213,.106,.23)]:
    frame(y,1.76,w,h,c,t,d,m)
for s in [-1,1]:
    for k in range(11):
        bolt((-1.35+k*.27,3.65,1.76+s*.8),(0,-1,0))
B('shell',(0,3.79,2.778),(3.75,.29,.25),.029)
tag('front',(0,3.641,2.768),1.62,.125,'K E S T R E L    /    O R B I T A L')
# Window sill flight terminal
for i in range(4):
    x=(i-1.5)*.92
    B('slate',(x,3.674,.42),(.915,.606,.84),.036)
    B('alloy',(x,3.368,.45),(.848,.043,.644),.015)
    B('shell',(x,3.337,.45),(.793,.036,.588))
    for j in range(8):
        B('slate',(x-.28+j*.08,3.315,.45),(.027,.012,.34))
B('ink',(0,3.55,.839),(3.85,.82,.122),.045)
B('deck',(0,3.56,.91),(3.8,.813,.054),.012)
B('ice',(0,3.136,.846),(3.53,.008,.014))
def terminal(x,y,z,w,h):
    B('rubber',(x,y,z),(w,.106,h),.032)
    B('alloy',(x,y-.055,z),(w-.035,.028,h-.03),.012)
    B('ink',(x,y-.074,z),(w-.053,.028,h-.048),.011)
    tag('front',(x,y-.091,z),w-.104,h-.093,'@orbit')
    for j in range(4):
        B('led' if j==0 else 'nickel',(x+w*.34-j*.028,y-.09,z-h*.5+.026),(.018,.01,.009))
for x in [-1.14,1.14]:
    B('slate',(x,3.49,1.06),(.102,.11,.253))
    terminal(x,3.45,1.27,.797,.454)
    for k in range(13):
        for j in range(3):
            B('rescue' if k==12 else 'rubber',(x-.27+k*.045,3.2+j*.044,.95),(.041,.038,.022))

# Four sleeping capsules. Ribbed fabric, rails, status plates and reading lights.
for i,y in enumerate([-1.18,1.18]):
    B('rubber',(-2.367,y,1.29),(.14,2.339,2.58),.044)
    for k in [0,1]:
        z=.34+k*1.098
        B('canvas',(-2.28,y,z+.515),(.34,2.207,.932),.037)
        for j in range(9):
            B('canvas',(-2.086,y-.94+.234*j,z+.543),(.11,.215,.83),.046)
        B('shell',(-1.79,y,z),(.95,2.35,.168),.04)
        B('linen',(-1.767,y,z+.16),(.811,2.115,.164),.064,soft=True)
        B('porcelain',(-1.762,y+.759,z+.293),(.612,.448,.172),.08,rot('X',.15),soft=True)
        for j in range(8):
            B('canvas',(-1.753,y-.963+j*.18,z+.264),(.82,.207,.111),.047,soft=True)
        B('rescue',(-1.74,y-.611,z+.321),(.83,.304,.056),.022,soft=True)
        for j in [-1,1]:
            B('linen',(-1.74,y-.611+j*.114,z+.351),(.816,.017,.008))
        B('slate',(-1.302,y,z),(.04,2.149,.102))
        B('lamp',(-1.714,y+.507,z+.981),(.063,.803,.026))
        B('rescue',(-1.271,y-.807,z),(.027,.47,.118))
        tag('left',(-1.256,y-.807,z),.44,.084,'BUNK    0'+str(i*2+k+1),'clear','#fff')
        tube('nickel',(-1.294,y-.367,z+.39),(-1.294,y+.49,z+.39),.019)
        for dy in [-.368,.49]:
            tube('alloy',(-1.294,y+dy,z),(-1.294,y+dy,z+.39),.023)
            bolt((-1.264,y+dy,z),(1,0,0))
        for j in range(5):
            B('led' if j==1 else 'ink',(-1.274,y+.77+j*.05,z),(.026,.035,.034))
    B('shell',(-1.78,y,2.553),(.98,2.34,.217),.041)
    B('ink',(-1.78,y,.119),(.95,2.33,.236),.018)
    for j in [-1,1]:
        B('alloy',(-1.317,y+j*.574,.14),(.074,1.089,.197))
        B('rubber',(-1.27,y+j*.574,.15),(.028,.22,.064))
for y in [-2.36,0,2.36]:
    B('shell',(-1.858,y,1.39),(1.12,.137,2.56),.037)
    B('alloy',(-1.299,y,1.4),(.137,.183,2.444),.031)
    for z in [.36,1.46,2.48]:
        B('rescue',(-1.215,y,z),(.057,.18,.204),.014)
for y in [-.165,.165]:
    tube('nickel',(-1.107,y,.076),(-1.107,y,1.95),.025)
    for z in [.083,1.914]:
        tube('slate',(-1.08,y,z),(-1.382,y,z),.036)
for i in range(5):
    B('slate',(-1.105,0,.28+i*.28),(.088,.36,.046),.01)

# Kitchen, coffee dispenser, dry stores
B('ink',(2.302,.52,1.4),(.315,3.56,2.45))
for j in range(13):
    B('alloy',(2.129,-1.105+.27*j,1.47),(.046,.26,1.055))
for i in range(4):
    y=-.795+.875*i
    B('slate',(1.955,y,.47),(.922,.868,.863),.041)
    for j in range(3):
        z=.245+j*.255
        B('shell',(1.487,y,z),(.057,.829,.239),.017)
        B('rubber',(1.45,y,z+.043),(.027,.338,.055))
        B('nickel',(1.428,y,z+.05),(.022,.296,.021))
        B('rescue',(1.451,y-.335,z),(.022,.058,.102))
    B('rubber',(1.97,y,2.295),(.819,.875,.668),.041)
    B('porcelain',(1.578,y,2.32),(.166,.841,.586),.044)
    B('shell',(1.488,y,2.337),(.028,.738,.441))
    B('slate',(1.462,y,2.182),(.052,.287,.068))
    tag('right',(1.47,y,2.409),.455,.103,['RATIONS','MED  +','WATER','SUPPLY'][i])
    for t in [-1,1]:
        for v in [-1,1]:
            bolt((1.474,y+t*.335,2.338+v*.17),(-1,0,0))
    B('lamp',(1.744,y,1.946),(.114,.77,.032))
    B('ice',(1.501,y,.093),(.022,.678,.02))
B('nickel',(1.898,.518,.928),(1.012,3.577,.081),.023)
B('rubber',(1.884,.518,.978),(.947,3.555,.026))
# Espresso unit
B('rescue',(1.95,1.64,1.402),(.557,.788,.825),.075)
B('ink',(1.661,1.64,1.39),(.058,.642,.626),.024)
B('slate',(1.58,1.64,1.586),(.218,.684,.236),.039)
B('ice',(1.464,1.755,1.58),(.018,.281,.089))
B('alloy',(1.57,1.64,1.079),(.333,.686,.06))
for y in [1.49,1.64]:
    tube('nickel',(1.44,y,1.59),(1.5,y,1.59),.05,28)
tube('nickel',(1.55,1.64,1.41),(1.55,1.64,1.47),.046)
def mug(x,y,z):
    for m,d,r,h in [('porcelain',0,.067,.155),('nickel',.147,.069,.01),('ink',.156,.058,.002)]:
        tube(m,(x,y,z+d),(x,y,z+d+h),r,32)
    for dz in [.032,.129]:
        B('porcelain',(x,y+.084,z+dz),(.024,.062,.023))
    B('porcelain',(x,y+.114,z+.079),(.025,.022,.121))
mug(1.55,1.64,1.11)
mug(1.57,.41,.994)
mug(.387,3.31,.94)
for i in range(6):
    y=-1.009+.147*i
    for z,r,m,h in [(.999,.066,['shell','rescue','alloy'][i%3],.241),(1.24,.058,'ink',.022),(1.052,.068,'brass',.031)]:
        tube(m,(1.91,y,z),(1.91,y,z+h),r,24)
B('rubber',(2.051,.388,1.535),(.116,1.211,.651),.027)
tag('right',(1.99,.388,1.535),1.12,.563,'@water')
# Greenhouse accents
def plant(x,y,z):
    tube('shell',(x,y,z),(x,y,z+.184),.126,32)
    tube('ink',(x,y,z+.18),(x,y,z+.192),.118,24)
    for j in range(27):
        a=j*2.4
        tilt=random.uniform(.28,1.43)
        axis=rot('Z',a)@rot('Y',tilt)
        l=random.uniform(.18,.361)
        p=Vector((x,y,z+.18))+axis@Vector((0,0,l*.5))
        B(['fern','leaf'][j%2],tuple(p),(.015,.069,l),.007,axis,8)
plant(1.816,.948,.998)
plant(-.46,3.525,.947)

# Tall storage modules
for s,ys in [(-1,[-3.49,-2.81,2.827,3.484]),(1,[-3.51,-2.89,-2.265,-1.64,2.705,3.333])]:
    for i,y in enumerate(ys):
        B('rubber',(2.106*s,y,1.304),(.72,.619,2.546),.041)
        for z,h in [(.363,.533),(1.626,1.916)]:
            B('rescue' if i==1 and z>1 else 'shell',(1.711*s,y,z),(.147,.604,h),.029)
            B('slate',(1.631*s,y-.151,z),(.041,.113,.31),.016)
            B('nickel',(1.601*s,y-.151,z),(.035,.042,.221))
        for j in range(6):
            B('rubber',(1.635*s,y,2.109+j*.044),(.02,.379,.022))
        tag('left' if s<0 else 'right',(1.633*s,y,1.92),.392,.132,'S  /  0'+str(i+1))
        B('ink',(1.63*s,y,.95),(.018,.512,.08))
        B('led',(1.614*s,y,.95),(.016,.065,.02))
# Aft airlock
B('slate',(0,-4.088,1.5),(5.26,.21,3.4))
frame(-3.84,1.319,1.093,1.296,.323,.245,.242,'shell')
frame(-3.707,1.319,1.093,1.296,.323,.065,.042,'rescue')
for s in [-1,1]:
    B('alloy',(s*.47,-3.907,1.264),(.925,.18,2.366),.043)
    B('shell',(s*.477,-3.787,1.284),(.841,.096,2.118),.043)
    B('ink',(s*.473,-3.727,1.64),(.564,.048,.396),.021)
    B('slate',(s*.473,-3.701,1.64),(.491,.031,.324))
    for j in range(9):
        B('slate',(s*.471,-3.723,.512+j*.032),(.496,.04,.015))
    tag('back',(s*.47,-3.731,1.114),.656,.24,'07' if s<0 else 'HAB')
    tube('brass',(1.372*s,-3.709,.821),(1.372*s,-3.709,2.083),.031)
    for z in [.821,2.083]:
        tube('alloy',(1.372*s,-3.697,z),(1.372*s,-4,z),.045)
B('lamp',(0,-3.66,2.628),(1.16,.048,.088))

# Flexible utility umbilicals with regular support collars.
def line(path,material,r):
    for i,(a,b) in enumerate(zip(path,path[1:])):
        delta=Vector(b)-Vector(a)
        tube(material,Vector(a)-delta*.06,Vector(b)+delta*.06,r,12,0)
        if i%12==0:
            tube('alloy',Vector(a)-delta*.135,Vector(a)+delta*.135,r+.006,12)
for s in [-1,1]:
    for j in range(4):
        line([(s*(1.374+j*.056),-.01+k*.06,2.778-.06*sin(k*pi/34)+j*.016) for k in range(-63,64)],
             ['rubber','alloy','rescue','rubber'][j],.023)
    for y in [-3.23,-1.863,0,1.863,3.23]:
        B('slate',(1.457*s,y,2.656-.06*sin(y*pi/2.04)+.06),(.308,.047,.048))
        for x in [1.306,1.606]:
            B('nickel',(x*s,y,2.83-.03*sin(y*pi/2.04)),(.027,.047,.312+.06*sin(y*pi/2.04)))
for y in [-1.18,1.18]:
    for z in [.34,1.438]:
        for i in range(3):
            B('rubber',(-1.59,y-.928,z+.643+i*.06),(.272,.039,.022))
        # Bedside handset and a segmented reading light
        B('slate',(-1.83,y+.985,z+.573),(.367,.15,.321),.036)
        for j in range(5):
            B('ice' if j==0 else 'rubber',(-1.932+.052*j,y+.903,z+.531),(.042,.019,.041))
        B('lamp',(-1.828,y+.903,z+.631),(.241,.034,.081))
        for j in range(10):
            B('alloy',(-1.276,y+.222+j*.04,z),(.021,.017,.071))
    for j in range(2):
        yc=y-.498+j*.998
        B('slate',(-1.276,yc,2.56),(.038,.929,.146),.014)
        B('shell',(-1.25,yc,2.56),(.032,.889,.123))
        for k in range(15):
            B('slate',(-1.229,yc-.351+k*.05,2.56),(.019,.019,.074))
# Utility piping and pressure gauges under the observation sill
for j in range(3):
    tube(['nickel','brass','rubber'][j],(-1.688,3.232,.243+j*.092),(1.688,3.232,.243+j*.092),.035,24)
    for x in [-1.46,-.62,.62,1.46]:
        tube('slate',(x-.046,3.232,.243+j*.092),(x+.046,3.232,.243+j*.092),.053,16)
for x in [-1.46,-.62,.62,1.46]:
    B('alloy',(x,3.173,.337),(.092,.038,.417))
    for z in [.161,.512]:
        bolt((x,3.15,z),(0,-1,0))
for x in [-.342,.342]:
    B('slate',(x,3.096,.826),(.548,.084,.08))
    tag('front',(x,3.051,.826),.522,.057,'CAUTION   //   HIGH VOLTAGE','clear','#ffbc52')
# Books, strapped cargo cases and a maintenance panel
for i in range(4):
    B(['rescue','shell','canvas','brass'][i],(1.627,-.728,1.017+i*.049),(.292,.429,.046),.008,rot('Z',i*.06))
    B('linen',(1.626,-.728,1.019+i*.049),(.294,.436,.024),.003,rot('Z',i*.06))
for s in [-1,1]:
    for j in range(6):
        B('slate',(s*1.233,-3.659,1.492+j*.067),(.035,.033,.039),.003)
    for k in range(6):
        B('brass',(s*(.155+k*.114),-3.72,.773),(.066,.032,.107),.002,rot('Y',s*.35))
    for z in [.963,2.03]:
        B('slate',(s*.85,-3.732,z),(.087,.083,.279))
        for a in [-1,1]:
            bolt((s*.85,-3.682,z+a*.097),(0,1,0))

# Multi-scale box-filtered accessibility, sampled out along the surface normal.
def blur(field,r):
    for axis in range(3):
        values=field.swapaxes(0,axis)
        padded=np.pad(values,((r+1,r),(0,0),(0,0)),mode='edge')
        sums=np.cumsum(padded,axis=0)
        field=((sums[2*r+1:]-sums[:-2*r-1])/(2*r+1)).swapaxes(0,axis)
    return field

fields=[(r,blur(grid,r)) for r in [2,6,14]]
for name,(verts,faces) in batches.items():
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    objects.append(obj)
    name=name.split("_")[0]
    hexcode,metal,rough=palette[name]
    mat=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color=(*[(c/255.)**2.2 for c in bytes.fromhex(hexcode)],1)
    mat.metallic=metal
    mat.roughness=rough
    mesh.materials.append(mat)
    n=len(mesh.loops)
    indices=np.empty(n,np.int32)
    mesh.loops.foreach_get('vertex_index',indices)
    points=np.asarray(verts,dtype=np.float32)[indices]
    normals=np.empty((n,3),np.float32)
    mesh.loops.foreach_get('normal',normals.ravel())
    axis=np.abs(normals).argmax(axis=1)
    uv=np.stack([np.where(axis==0,points[:,1],points[:,0]),np.where(axis==2,points[:,1],points[:,2])],1)
    mesh.uv_layers.new(name='Tile').data.foreach_set('uv',uv.ravel())
    colors=np.ones((n,4),np.float32)
    for r,f in fields:
        xyz=(points*25+base+normals*r*.87).astype(int).clip(0,np.array(grid.shape)-1)
        colors[:,:3]*=1-.72*f[tuple(xyz.T)][:,None]
    layer=mesh.color_attributes.new(name='Bounce',type='BYTE_COLOR',domain='CORNER')
    layer.data.foreach_set('color',colors.ravel())
    mesh.color_attributes.active_color=layer

lighting.atlas(objects,spans)
out=root/'hab.glb'
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',export_yup=True,
    export_attributes=True,export_texcoords=True,export_vertex_color='ACTIVE',export_all_vertex_colors=True)
(root/'hab.bin').write_bytes(gzip.compress(out.read_bytes(),compresslevel=6,mtime=0))
out.unlink()
(root/'labels.json').write_text(json.dumps(marks,ensure_ascii=False,indent=1))
print('Exported',len(batches),'batches',sum(len(f) for v,f in batches.values()),'polygons')

sc=lighting.setup(objects)
lighting.capture(sc,root)
lighting.bake(sc,objects,root)
