"""Map a bounded console sample to the exact release ELF (no guest memory needed)."""
from pathlib import Path
import argparse,struct,json,re,bisect,collections,hashlib,csv
parser=argparse.ArgumentParser();parser.add_argument('samples',type=Path);parser.add_argument('--version');parser.add_argument('--output',type=Path);parser.add_argument('--quiet',action='store_true');args=parser.parse_args()
lines=args.samples.read_text().splitlines()
match=re.match(r'UFC3 (\d+\.\d+) native CPU samples;',lines[0] if lines else '')
if not match:parser.error('Cabecalho de amostragem UFC3 invalido')
measured_version=match[1]
if args.version and args.version!=measured_version:parser.error('A versao solicitada difere do cabecalho; nao usar simbolos de outra versao')
args.version=measured_version
root=Path(__file__).resolve().parent;elf=root/('build/startup-symbols-'+args.version+'/kernel-probe.elf')
data=elf.read_bytes();assert data[:6]==b'\x7fELF\x02\x01'
offset=struct.unpack_from('<Q',data,40)[0];entry,count=struct.unpack_from('<HH',data,58)
sections=[struct.unpack_from('<IIQQQQIIQQ',data,offset+i*entry) for i in range(count)];functions={};module_start=None;zero_size={}
for s in sections:
 if s[1]!=2:continue
 st=sections[s[6]];strings=data[st[4]:st[4]+st[5]]
 for at in range(s[4],s[4]+s[5],s[9]):
  name,info,other,index,address,size=struct.unpack_from('<IBBHQQ',data,at)
  if not index or not name:continue
  n=strings[name:strings.find(b'\0',name)].decode('utf-8')
  if n=='_start':module_start=address
  if info&15==2 and size:
   previous=functions.get(address)
   if not previous or n.startswith('__imp__sub_'):functions[address]=(size,n)
  elif not size and index<len(sections) and sections[index][2]&4 and (info&15==2 or n.startswith('svc')):
   zero_size.setdefault(address,n)
assert module_start is not None
boundaries=sorted(set(functions)|set(zero_size))
for address,name in zero_size.items():
 if address in functions:continue
 i=bisect.bisect_right(boundaries,address)
 # libnx SVC assembly symbols may omit .size; bound them by the next text
 # symbol and at most 64 bytes, rather than assigning an unbounded interval.
 size=min(64,boundaries[i]-address) if i<len(boundaries) else 4
 functions[address]=(size,name)
starts=sorted(functions)
def lookup(pc):
 if pc==(1<<64)-1:return '<outside module>'
 address=pc+module_start;i=bisect.bisect_right(starts,address)-1
 if i<0:return '<unresolved>'
 size,name=functions[starts[i]]
 return name if address<starts[i]+size else '<unresolved>'
assert lines[0].startswith('UFC3 '+args.version+' native CPU samples;')
wall=int(re.search(r'wall_ticks=(\d+)',lines[0])[1]);hz=int(re.search(r'tick_hz=(\d+)',lines[0])[1])
counts=collections.Counter();threads={};rows=0
for line in lines[2:]:
 tid,pc,lr,ticks=[int(x,16) for x in line.split()];rows+=1
 counts[(tid,lookup(pc),lookup(max(0,lr-4)))]+=1
 t=threads.setdefault(tid,dict(samples=0,first=None,last=None));t['samples']+=1
 if ticks!=(1<<64)-1:
  if t['first'] is None:t['first']=ticks
  t['last']=ticks
result=dict(version=args.version,samples=rows,wall_seconds=wall/hz,elf=str(elf),
 pc_samples_are_wall_observations_not_function_cpu_time=True,
 threads=[dict(tid=tid,samples=t['samples'],approx_one_core_percent=100*(t['last']-t['first'])/wall if t['first'] is not None and wall else None) for tid,t in threads.items()],
 top_wall_pc_samples=[dict(tid=tid,function=fn,caller=lr,samples=n) for (tid,fn,lr),n in counts.most_common(60)],
 all_wall_pc_samples=[dict(tid=tid,function=fn,caller=lr,samples=n) for (tid,fn,lr),n in counts.most_common()])

by_function=collections.Counter()
for (tid,fn,lr),count in counts.items():by_function[fn]+=count
symbol_addresses={n:a for a,(size,n) in functions.items()}
def details(fn,count):
 address=symbol_addresses.get(fn)
 ppc=re.search(r'(?:__imp__)?sub_([0-9A-Fa-f]{8})',fn)
 blocking=any(word in fn for word in ['svcSleepThread','svcWaitSynchronization','svcWaitForAddress','svcArbitrateLock','svcWaitProcessWideKeyAtomic'])
 return dict(native_symbol=fn,native_elf_address=hex(address) if address is not None else None,original_ppc_address='0x'+ppc[1] if ppc else None,observations=count,observation_percent=100*count/rows if rows else 0,known_blocking_service=blocking)
result.update(elf_sha256=hashlib.sha256(data).hexdigest(),version_from_sample_header=True,top30_observed_functions=[details(fn,n) for fn,n in by_function.most_common(30)],known_blocking_service_observations=sum(n for fn,n in by_function.items() if details(fn,n)['known_blocking_service']),limitations=['PC observations are not measured function CPU milliseconds','Thread ticks estimate time on one core; samples do not identify execution core','No physics/AI labels without symbol/caller evidence','No cache-miss or hardware-counter data in this sampler'])
out=args.output or args.samples.with_suffix('.analysis.json');out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2))
with out.with_suffix('.top30.csv').open('w',newline='',encoding='utf-8-sig') as f:
 fields=['native_symbol','native_elf_address','original_ppc_address','observations','observation_percent','known_blocking_service']
 writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(result['top30_observed_functions'])
if not args.quiet:print(json.dumps(result,indent=2))

