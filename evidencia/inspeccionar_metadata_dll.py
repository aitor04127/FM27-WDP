import struct, pathlib, json, hashlib
u16=lambda b,p:struct.unpack_from('<H',b,p)[0]
u32=lambda b,p:struct.unpack_from('<I',b,p)[0]
u64=lambda b,p:struct.unpack_from('<Q',b,p)[0]
class Metadata:
 def __init__(self,path):
  b=path.read_bytes();self.b=b;self.path=path
  pe=u32(b,60);n=u16(b,pe+6);opt=pe+24;size=u16(b,pe+20);dd=opt+(96 if u16(b,opt)==0x10b else 112)
  sections=[]
  for i in range(n):
   p=opt+size+40*i; sections.append((u32(b,p+12),max(u32(b,p+8),u32(b,p+16)),u32(b,p+20)))
  self.sections=sections
  cli=self.offset(u32(b,dd+14*8));md=self.offset(u32(b,cli+8));p=md+16+u32(b,md+12);p=(p+3)&~3
  ns=u16(b,p+2);p+=4;streams={}
  for i in range(ns):
   off,sz=struct.unpack_from('<II',b,p);p+=8;end=b.index(0,p);name=b[p:end].decode();p=(end+4)&~3;streams[name]=b[md+off:md+off+sz]
  self.s=streams['#Strings'];self.blob=streams['#Blob'];t=streams.get('#~',streams.get('#-'));h=t[6];valid=u64(t,8);p=24;counts={}
  for i in range(64):
   if valid>>i&1: counts[i]=u32(t,p);p+=4
  self.counts=counts
  # ECMA-335 tables through Constant (0x0b); later tables not needed.
  idx=lambda k: 4 if counts.get(k,0)>=65536 else 2
  coded=lambda bits,*ks:4 if max([counts.get(k,0) for k in ks])>=1<<(16-bits) else 2
  s=4 if h&1 else 2;g=4 if h&2 else 2;bl=4 if h&4 else 2
  td=coded(2,2,1,27);scope=coded(2,0,26,35,1)
  schemas={0:[2,s,g,g,g],1:[scope,s,s],2:[4,s,s,td,idx(4),idx(6)],3:[idx(4)],4:[2,s,bl],5:[idx(6)],6:[4,2,2,s,bl,idx(8)],7:[idx(8)],8:[2,2,s],9:[idx(2),td],10:[coded(3,2,1,26,6,27),s,bl],11:[2,coded(2,4,8,23),bl],12:[coded(5,6,4,1,2,8,9,10,0,14,23,20,17,26,27,32,35,38,39,40,42,44,43),coded(3,6,10),bl],13:[coded(1,4,8),bl],14:[2,coded(2,2,6,32),bl],15:[2,4,idx(2)],16:[4,idx(4)],17:[bl],18:[idx(2),idx(20)],19:[idx(20)],20:[2,s,td],21:[idx(2),idx(23)],22:[idx(23)],23:[2,s,bl],24:[2,idx(6),coded(1,20,23)],25:[idx(2),coded(1,6,10),coded(1,6,10)],26:[s],27:[bl],28:[2,coded(1,4,6),s,idx(26)],29:[4,idx(4)],30:[4,4],31:[4],32:[4,2,2,2,2,4,bl,s,s],33:[4],34:[4,4,4],35:[2,2,2,2,4,bl,s,s,bl],36:[4,idx(35)],37:[4,4,4,idx(35)],38:[4,s,bl],39:[4,4,s,s,coded(2,38,35,39)],40:[4,4,s,coded(2,38,35,39)],41:[idx(2),idx(2)]}
  self.tables={}
  for k,sc in schemas.items():
   fmt='<'+''.join('H' if z==2 else 'I' for z in sc);sz=sum(sc);self.tables[k]=[struct.unpack_from(fmt,t,p+i*sz) for i in range(counts.get(k,0))];p+=sz*counts.get(k,0)
 def offset(self,rva):
  for va,sz,raw in self.sections:
   if va<=rva<va+sz:return raw+rva-va
  raise ValueError(rva)
 def string(self,i):return self.s[i:self.s.index(0,i)].decode('utf-8',errors='replace')
 def getblob(self,i):
  b=self.blob;a=b[i];n=a if a<128 else ((a&63)<<8|b[i+1]) if a<192 else ((a&31)<<24|b[i+1]<<16|b[i+2]<<8|b[i+3]);start=i+(1 if a<128 else 2 if a<192 else 4);return b[start:start+n]
 def fullname(self,i):
  t=self.tables[2][i-1];name=self.string(t[1]);ns=self.string(t[2]);parent=self.parents.get(i)
  return self.fullname(parent)+'+'+name if parent else (ns+'.' if ns else '')+name
 def types(self):
  self.parents=dict(self.tables[41])
  ts=self.tables[2];fs=self.tables[4];ms=self.tables[6];const={par>>2:(typ&255,self.getblob(v)) for typ,par,v in self.tables[11] if par&3==0}
  for i,(flags,name,ns,ext,fi,mi) in enumerate(ts):
   fend=ts[i+1][4] if i+1<len(ts) else len(fs)+1;mend=ts[i+1][5] if i+1<len(ts) else len(ms)+1
   fields=[]
   for j in range(fi,fend):
    f,n,s=fs[j-1];value=const.get(j);v=None
    if value and value[0] in (2,3,4,5,6,7,8,9,10,11):v=int.from_bytes(value[1],'little',signed=value[0] in (4,6,8,10))
    fields.append({'name':self.string(n),'constant':v,'flags':f})
   methods=[{'name':self.string(ms[j-1][3]),'flags':ms[j-1][2],'sig':self.getblob(ms[j-1][4]).hex()} for j in range(mi,mend)]
   yield {'name':self.fullname(i+1),'fields':fields,'methods':methods}
if __name__=='__main__':
 import sys,re
 paths=[pathlib.Path('/mnt/data')/(x+'.dll') for x in ('FM.UI','SI.Core','SI.Interop','SI.Bindable','SI.Bindable.Reference.Core','FM.GamePlugin','FM.GameSimulation')]
 out={}
 for p in paths:
  m=Metadata(p);ts=list(m.types());selected=[]
  for t in ts:
   n=t['name'];f=[x for x in t['fields'] if re.search(r'(EventFmx(Save|Load|AutoSave)|SaveGame|LoadGame)',x['name']) and x['constant'] is not None];
   if f or n in ('SI.Core.Record','SI.Core.TypedValue','SI.Core.Key','SI.Interop.EventFromPlugin','SI.Interop.InteropReference','FM.UI.SaveGameHandlerModule','FM.UI.LoadGameHandlerModule','FM.UI.SaveGameEvent','FM.UI.SaveGameReference','FM.UI.SaveGameSummaryReference','SI.Bindable.Reference.Core.ReferenceID') or n.endswith('.EventBase`1'):
    selected.append({'name':n,'fields':[x for x in t['fields'] if not x['name'].startswith('Native') and (not f or x in f)],'methods':t['methods'] if not f else []})
  out[p.name]={'sha256':hashlib.sha256(m.b).hexdigest(),'types':len(ts),'selected':selected}
 print(json.dumps(out,indent=2))
