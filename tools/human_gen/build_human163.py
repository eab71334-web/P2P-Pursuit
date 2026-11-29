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
SKIN=(0.80,0.58,0.46); SHIRT=(0.18,0.42,0.78); JEANS=(0.12,0.16,0.28); SHOE=(0.10,0.10,0.11); HAIR=(0.06,0.04,0.03)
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
# --- gltf buffers
buf=bytearray()
views=[]; accs=[]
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
pos=b''.join(struct.pack('<3f',*p) for p in P)
a_pos=addacc(addview(pos,34962),5126,NB,'VEC3',[min(p[i] for p in P) for i in range(3)],[max(p[i] for p in P) for i in range(3)])
a_nrm=addacc(addview(b''.join(struct.pack('<3f',*n) for n in N),34962),5126,NB,'VEC3')
a_col=addacc(addview(b''.join(struct.pack('<4f',*c,1.0) for c in C),34962),5126,NB,'VEC4')
a_j=addacc(addview(b''.join(struct.pack('<4H',*j) for j in J),34962),5123,NB,'VEC4')
a_w=addacc(addview(b''.join(struct.pack('<4f',*w) for w in W),34962),5126,NB,'VEC4')
idx=b''.join(struct.pack('<3I',remap[a],remap[b],remap[c]) for a,b,c in faces)
a_idx=addacc(addview(idx,34963),5125,len(faces)*3,'SCALAR')
ibm=b''
for b in order:
    h=head[b]
    ibm+=struct.pack('<16f',1,0,0,0, 0,1,0,0, 0,0,1,0, -h[0],-h[1],-h[2],1)
a_ibm=addacc(addview(ibm),5126,len(order),'MAT4')
nodes=[]
# node 0 = skin mesh, then bones
nodes.append({'name':'Body','mesh':0,'skin':0})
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
armature={'name':'Armature','children':roots}
nodes.append(armature)
arm=len(nodes)-1
scene_nodes=[0,arm]
g={'asset':{'version':'2.0','generator':'mkchar'},
 'scene':0,'scenes':[{'nodes':scene_nodes}],'nodes':nodes,
 'meshes':[{'name':'Body','primitives':[{'attributes':{'POSITION':a_pos,'NORMAL':a_nrm,'COLOR_0':a_col,'JOINTS_0':a_j,'WEIGHTS_0':a_w},'indices':a_idx,'material':0}]}],
 'materials':[{'name':'Skin','pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0.0,'roughnessFactor':0.75}}],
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
