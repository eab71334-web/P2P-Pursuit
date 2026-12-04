import json, struct, math, sys, re
D='/tmp/mh/makehuman/data/'
# --- mesh (body group only)
verts=[]; faces=[]; grp=None
for ln in open(D+'3dobjs/base.obj'):
    if ln.startswith('v '):
        verts.append(tuple(map(float,ln.split()[1:4])))
    elif ln.startswith('g '):
        grp=ln.split()[1]
    elif ln.startswith('f ') and grp=='body':
        idx=[int(t.split('/')[0])-1 for t in ln.split()[1:]]
        for k in range(1,len(idx)-1):
            faces.append((idx[0],idx[k],idx[k+1]))
used=sorted({i for f in faces for i in f})
remap={o:n for n,o in enumerate(used)}
NB=len(used)
print('body verts',NB,'tris',len(faces))
S=0.1
ymin=min(verts[o][1] for o in used)*S
P=[(verts[o][0]*S,verts[o][1]*S-ymin,verts[o][2]*S) for o in used]
# --- skeleton
sk=json.load(open(D+'rigs/default.mhskel'))
joints=sk['joints']
def jpos(name):
    vs=joints[name]
    n=len(vs)
    t=[sum(verts[v][i] for v in vs)/n*S for i in range(3)]
    t[1]-=ymin
    return tuple(t)
bones=sk['bones']
names=list(bones.keys())
# order: parents first
order=[]; seen=set()
def add(b):
    if b in seen: return
    p=bones[b]['parent']
    if p: add(p)
    seen.add(b); order.append(b)
for b in names: add(b)
bidx={b:i for i,b in enumerate(order)}
head={b:jpos(bones[b]['head']) for b in order}
print('bones',len(order))
# --- weights
wj=json.load(open(D+'rigs/default_weights.mhw'))['weights']
vw=[[] for _ in range(NB)]
for b,lst in wj.items():
    if b not in bidx: continue
    for v,w in lst:
        if v in remap: vw[remap[v]].append((bidx[b],w))
J=[];W=[]
dom=[None]*NB
for i,l in enumerate(vw):
    l.sort(key=lambda t:-t[1]); l=l[:4]
    if not l: l=[(bidx['root'] if 'root' in bidx else 0,1.0)]
    tot=sum(w for _,w in l); l=[(b,w/tot) for b,w in l]
    dom[i]=order[l[0][0]]
    while len(l)<4: l.append((0,0.0))
    J.append([b for b,_ in l]); W.append([w for _,w in l])
# --- normals
N=[[0.0,0.0,0.0] for _ in range(NB)]
for a,b,c in faces:
    A,B,C=remap[a],remap[b],remap[c]
    ux=[P[B][i]-P[A][i] for i in range(3)]; vx=[P[C][i]-P[A][i] for i in range(3)]
    n=[ux[1]*vx[2]-ux[2]*vx[1],ux[2]*vx[0]-ux[0]*vx[2],ux[0]*vx[1]-ux[1]*vx[0]]
    for k in (A,B,C):
        for i in range(3): N[k][i]+=n[i]
for n in N:
    l=math.sqrt(sum(x*x for x in n)) or 1
    for i in range(3): n[i]/=l
# --- outfit by dominant bone (vertex colours)
SKIN=(0.97,0.95,0.94); SHIRT=SKIN; JEANS=SKIN; SHOE=SKIN; HAIR=SKIN   # near-white vertex colours: the game tints each material at runtime
def colour(i):
    b=dom[i]; y=P[i][1]
    if re.match(r'(spine|clavicle|breast|shoulder)',b) or b.startswith('upperarm') or b.startswith('lowerarm') and False:
        return SHIRT
    if b.startswith('upperarm'): return SHIRT
    if b.startswith('upperleg') or b.startswith('pelvis') or b=='root' or b.startswith('lowerleg') or b.startswith('special0') and False:
        return JEANS
    if b.startswith('foot') or b.startswith('toe'): return SHOE
    return SKIN
C=[colour(i) for i in range(NB)]
# hair cap: head vertices above y threshold
ys=[p[1] for p in P]; top=max(ys)
for i in range(NB):
    if dom[i] in ('head','neck03','neck02','neck01','special04','special06','special01','special03','special05.L','special05.R') or dom[i].startswith('jaw') is False and False:
        pass
for i in range(NB):
    if P[i][1]>top-0.095 and abs(P[i][2])<0.2 and dom[i]=='head' and P[i][1]>top-0.10:
        C[i]=HAIR

import random
def noisy(c,pos,amt=0.05):
    h=(math.sin(pos[0]*91.7+pos[1]*57.3+pos[2]*33.1)*43758.5453)%1.0
    f=1.0+(h-0.5)*2*amt
    return (min(1,c[0]*f),min(1,c[1]*f),min(1,c[2]*f))
prims=[]   # each: dict(P,N,C,UV,J,W,idx,mat)
prims.append(dict(P=P,N=N,C=C,UV=None,J=J,W=W,idx=[(remap[a],remap[b],remap[c]) for a,b,c in faces],mat=0))

def shell(sel,off,color,mat,amt=0.05,extra_ok=None):
    ids=sorted(set())
    inset=set(sel)
    tris=[(remap[a],remap[b],remap[c]) for a,b,c in faces if remap[a] in inset and remap[b] in inset and remap[c] in inset]
    used_v=sorted({v for t in tris for v in t})
    m={o:n for n,o in enumerate(used_v)}
    PP=[tuple(P[v][k]+N[v][k]*(off(v) if callable(off) else off) for k in range(3)) for v in used_v]
    prims.append(dict(P=PP,N=[N[v] for v in used_v],C=[noisy(color(v) if callable(color) else color,P[v],amt) for v in used_v],UV=None,
        J=[J[v] for v in used_v],W=[W[v] for v in used_v],idx=[(m[a],m[b],m[c]) for a,b,c in tris],mat=mat))
    print('shell',len(used_v),'verts',len(tris),'tris')

def isb(i,*pre):
    return any(dom[i].startswith(p) for p in pre)
H_SHIRT=H_JEANS=H_SHOE=H_HAIR=(0.95,0.95,0.95)
shoe=set(i for i in range(NB) if isb(i,'foot','toe') or (isb(i,'lowerleg') and P[i][1]<0.09))
shirt=set(i for i in range(NB) if isb(i,'spine','clavicle','breast','shoulder','upperarm'))
pants=set(i for i in range(NB) if (dom[i]=='root' or isb(i,'pelvis','upperleg','lowerleg')) and i not in shoe)
shell(shirt,0.010,H_SHIRT,1,0.06)
shell(pants,0.007,H_JEANS,2,0.05)
shell(shoe,0.012,H_SHOE,3,0.03)
# hair: scalp shell above the hairline, longer at the back/sides
top=max(p[1] for p in P)
hair=set()
for i in range(NB):
    if dom[i] in ('head','neck01','neck02','neck03') or dom[i].startswith('special') or dom[i].startswith('jaw'):
        y=P[i][1]; z=P[i][2]
        if y>top-0.085 or (z<0.005 and y>top-0.175 and abs(P[i][0])<0.11):
            hair.add(i)
shell(hair,0.016,H_HAIR,4,0.10)
# eyes (MakeHuman high-poly eyes, fitted to the base mesh through the .mhclo barycentric table)
E=D+'eyes/high-poly/'
ev=[];evt=[];ef=[]
for ln in open(E+'high-poly.obj'):
    if ln.startswith('v '): ev.append(tuple(map(float,ln.split()[1:4])))
    elif ln.startswith('vt '): evt.append(tuple(map(float,ln.split()[1:3])))
    elif ln.startswith('f '): ef.append([tuple(int(x)-1 if x else -1 for x in t.split('/')[:2]) for t in ln.split()[1:]])
fit=[];scale={}
sec=False
for ln in open(E+'high-poly.mhclo'):
    t=ln.split()
    if not t or ln.startswith('#'): continue
    if t[0] in ('x_scale','y_scale','z_scale'): scale[t[0][0]]=(int(t[1]),int(t[2]),float(t[3]))
    elif t[0]=='verts': sec=True
    elif sec and len(t)==9: fit.append(t)
    elif sec and t[0] in ('delete_verts','material','z_depth') : pass
def sc(ax):
    a,b,ref=scale[ax]; k={'x':0,'y':1,'z':2}[ax]
    return abs(verts[a][k]-verts[b][k])/ref
sx,sy,sz=sc('x'),sc('y'),sc('z')
print('eye scales',sx,sy,sz,'fit rows',len(fit),'eye verts',len(ev))
EP=[]
for t in fit:
    a,b,c=int(t[0]),int(t[1]),int(t[2]); w=[float(x) for x in t[3:6]]; o=[float(x) for x in t[6:9]]
    p=[w[0]*verts[a][k]+w[1]*verts[b][k]+w[2]*verts[c][k] for k in range(3)]
    p[0]+=o[0]*sx; p[1]+=o[1]*sy; p[2]+=o[2]*sz
    EP.append((p[0]*S,p[1]*S-ymin,p[2]*S))
# expand to (v,vt) pairs
pm={};EPP=[];EUV=[];EIDX=[]
for f in ef:
    ids=[]
    for v,vt in f:
        key=(v,vt)
        if key not in pm:
            pm[key]=len(EPP); EPP.append(EP[v]); EUV.append((evt[vt][0],1-evt[vt][1]) if vt>=0 else (0,0))
        ids.append(pm[key])
    for k in range(1,len(ids)-1): EIDX.append((ids[0],ids[k],ids[k+1]))
bL=bidx['eye.L']; bR=bidx['eye.R']
mid=0.0
EJ=[[bL if p[0]>0 else bR,0,0,0] for p in EPP]
EW=[[1.0,0,0,0] for _ in EPP]
# normals
EN=[[0.0,0.0,0.0] for _ in EPP]
for a,b,c in EIDX:
    ux=[EPP[b][i]-EPP[a][i] for i in range(3)]; vx=[EPP[c][i]-EPP[a][i] for i in range(3)]
    n=[ux[1]*vx[2]-ux[2]*vx[1],ux[2]*vx[0]-ux[0]*vx[2],ux[0]*vx[1]-ux[1]*vx[0]]
    for k in (a,b,c):
        for i in range(3): EN[k][i]+=n[i]
for n in EN:
    l=math.sqrt(sum(x*x for x in n)) or 1
    for i in range(3): n[i]/=l
prims.append(dict(P=EPP,N=EN,C=None,UV=EUV,J=EJ,W=EW,idx=EIDX,mat=5))
# eyebrows: dark thin patches painted on the face (vertex colour of the base mesh above the eyes)
# --- gltf buffers
buf=bytearray(); views=[]; accs=[]
def addview(data,target=None):
    while len(buf)%4: buf.append(0)
    off=len(buf); buf.extend(data)
    v={'buffer':0,'byteOffset':off,'byteLength':len(data)}
    if target: v['target']=target
    views.append(v); return len(views)-1
def addacc(view,ct,count,t,mn=None,mx=None):
    a={'bufferView':view,'componentType':ct,'count':count,'type':t}
    if mn: a['min']=mn; a['max']=mx
    accs.append(a); return len(accs)-1
gp=[]
for pr in prims:
    n=len(pr['P']); at={}
    at['POSITION']=addacc(addview(b''.join(struct.pack('<3f',*p) for p in pr['P']),34962),5126,n,'VEC3',[min(p[i] for p in pr['P']) for i in range(3)],[max(p[i] for p in pr['P']) for i in range(3)])
    at['NORMAL']=addacc(addview(b''.join(struct.pack('<3f',*q) for q in pr['N']),34962),5126,n,'VEC3')
    if pr['C'] is not None: at['COLOR_0']=addacc(addview(b''.join(struct.pack('<4f',*c,1.0) for c in pr['C']),34962),5126,n,'VEC4')
    if pr['UV'] is not None: at['TEXCOORD_0']=addacc(addview(b''.join(struct.pack('<2f',*u) for u in pr['UV']),34962),5126,n,'VEC2')
    at['JOINTS_0']=addacc(addview(b''.join(struct.pack('<4H',*j) for j in pr['J']),34962),5123,n,'VEC4')
    at['WEIGHTS_0']=addacc(addview(b''.join(struct.pack('<4f',*w) for w in pr['W']),34962),5126,n,'VEC4')
    ia=addacc(addview(b''.join(struct.pack('<3I',*t) for t in pr['idx']),34963),5125,len(pr['idx'])*3,'SCALAR')
    gp.append({'attributes':at,'indices':ia,'material':pr['mat']})
ibm=b''
for b in order:
    h=head[b]
    ibm+=struct.pack('<16f',1,0,0,0, 0,1,0,0, 0,0,1,0, -h[0],-h[1],-h[2],1)
a_ibm=addacc(addview(ibm),5126,len(order),'MAT4')
png=open(D+'eyes/materials/brown_eye.png','rb').read()
img_view=addview(png)
nodes=[{'name':'Body','mesh':0,'skin':0}]
base=1
for b in order:
    p=bones[b]['parent']; h=head[b]
    ph=head[p] if p else (0,0,0)
    nodes.append({'name':b,'translation':[h[i]-ph[i] for i in range(3)],'children':[]})
roots=[]
for b in order:
    p=bones[b]['parent']
    if p: nodes[base+bidx[p]]['children'].append(base+bidx[b])
    else: roots.append(base+bidx[b])
for n in nodes:
    if 'children' in n and not n['children']: del n['children']
nodes.append({'name':'Armature','children':roots}); arm=len(nodes)-1
g={'asset':{'version':'2.0','generator':'mkchar'},'scene':0,'scenes':[{'nodes':[0,arm]}],'nodes':nodes,
 'meshes':[{'name':'Body','primitives':gp}],
 'materials':[{'name':'Skin','pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0.0,'roughnessFactor':0.7}},
   {'name':'Shirt','pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0.0,'roughnessFactor':0.95}},
   {'name':'Pants','pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0.0,'roughnessFactor':0.9}},
   {'name':'Shoes','pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0.0,'roughnessFactor':0.6}},
   {'name':'Hair','pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0.0,'roughnessFactor':0.5}},
   {'name':'Eye','pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicFactor':0.0,'roughnessFactor':0.15}}],
 'images':[{'bufferView':img_view,'mimeType':'image/png'}],'textures':[{'source':0}],
 'skins':[{'joints':[base+i for i in range(len(order))],'inverseBindMatrices':a_ibm,'skeleton':arm}],
 'accessors':accs,'bufferViews':views,'buffers':[{'byteLength':len(buf)}]}
js=json.dumps(g).encode()
while len(js)%4: js+=b' '
out=bytearray()
out+=struct.pack('<4sII',b'glTF',2,12+8+len(js)+8+len(buf))
out+=struct.pack('<I4s',len(js),b'JSON')+js
out+=struct.pack('<I4s',len(buf),b'BIN\0')+bytes(buf)
open(sys.argv[1],'wb').write(out)
print('wrote',sys.argv[1],len(out)//1024,'KB; height',top)
