"""Run linked cameras and rectangle constructors with modeled allocation services.
Compare original bytes, allowing only the selected full-screen rectangles to shrink.
"""
from pathlib import Path
loader=Path(__file__).with_name('check_portuguese_language.py').read_text()
exec(compile(loader[:loader.index('\ngate=')],str(Path(__file__).with_name('check_portuguese_language.py')),'exec'),globals())
assert '#include "graphics/canvas_rectangles.inc"' in (root/'game/ports/switch/video_mode_switch.cpp').read_text()
image=(root/'game/local-image/ufc3-image.bin').read_bytes()
uc.mem_map(guest_base+0x82000000,(len(image)+4095)&~4095);uc.mem_write(guest_base+0x82000000,image)
value=symbols['_ZZN4ufc33gpu5video10Startup540EvE5value'][0]
guard=symbols['_ZGVZN4ufc33gpu5video10Startup540EvE5value'][0]
def ret():uc.reg_write(UC_ARM64_REG_PC,uc.reg_read(UC_ARM64_REG_X30))
kind='camera';allocator=0;allocations=[];snapshots=[];resource=0
def boundary(uc,address,size,user_data):
 global resource
 if address in gates:raise AssertionError('Game entry reached import gate')
 name=services.get(address)
 if not name:return
 if name=='sub_8279D3B0':put(3,allocator)
 elif name in ('sub_8279CF88','sub_8279DD90'):
  p=0x8000+len(allocations)*0x1000;allocations.append(p);put(3,p)
 elif name=='sub_82F02D70':put(3,2)
 elif name=='sub_82C4EA00':resource+=1;put(3,0x600+resource)
 elif name=='sub_82EFCAC0':
  uc.mem_write(guest_base+get(3),bytes(uc.mem_read(guest_base+get(4),get(5))))
 elif name=='sub_82E828A8':pass
 elif name=='sub_82E828F0':
  assert kind=='constructor';p=get(4)
  source=struct.unpack('>I',uc.mem_read(guest_base+p+32,4))[0]
  snapshots.append(bytes(uc.mem_read(guest_base+source,60)))
 ret()
gates={a for n,(a,s) in symbols.items() if 'RequireSupportedGuestImport' in n}
names=['sub_8279D3B0','sub_8279CF88','sub_8279DD90','sub_8279DFD0','sub_82F02D70','sub_82CC4258','sub_82C4EA00','sub_82E828A8','sub_82E82D08','sub_82EFCAC0']
services={symbols[n][0]:n for n in names}
uc.hook_add(UC_HOOK_CODE,boundary)
def w(at,values):uc.mem_write(guest_base+at,struct.pack('>'+str(len(values))+'I',*values))
def run(name,args,low):
 global allocations,snapshots,resource
 allocations=[];snapshots=[];resource=0
 uc.mem_write(context,b'\0'*0x4000);put(1,guest_sp)
 for i,arg in enumerate(args,3):put(i,arg)
 for i in range(14,32):put(i,0x1234567800000000+i)
 uc.mem_write(context+256,struct.pack('<Q',0x82123450))
 uc.mem_write(value,bytes([low]));uc.mem_write(guard,b'\1'+b'\0'*7)
 uc.reg_write(UC_ARM64_REG_SP,native_stack-16);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.reg_write(UC_ARM64_REG_X0,context);uc.reg_write(UC_ARM64_REG_X1,guest_base)
 uc.emu_start(symbols[name][0],halt,count=200000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and get(1)==guest_sp
 assert uc.reg_read(UC_ARM64_REG_SP)==native_stack-16
 assert all(get(i)==0x1234567800000000+i for i in range(14,32))
 return bytes(uc.mem_read(guest_base+0x1000,0xe000)),snapshots.copy()
cases=0;config=((-31916<<16)+8160)&0xffffffff
for low in (False,True):
 for mode in range(7):
  for alternate in range(5):
   w(config+20,[mode]);w(config+20732,[alternate]);w(((-31940<<16)-26440)&0xffffffff,[0x1800]);w(0x1800+164,[1280,720])
   uc.mem_write(guest_base+0x2000,b'\xA5'*1024)
   baseline,_=run('__imp__sub_82CD3328',[0x2000],low)
   expected=bytearray(baseline)
   if low and max(mode,alternate)==1:
    expected[0x2000-0x1000+804:0x2000-0x1000+812]=struct.pack('>2I',960,540)
   uc.mem_write(guest_base+0x2000,b'\xA5'*1024)
   actual,_=run('sub_82CD3328',[0x2000],low)
   assert actual==expected,(low,mode,alternate);cases+=1
kind='viewport'
for low in (False,True):
 for allocator in (0,1):
  for count in (0,1,3,8):
   def setup():
    uc.mem_write(guest_base+0x1000,b'\xA5'*0xe000);w(0x2000+48,[0,0]);w(0x3000+32,[0x4000,count])
    records=b''.join(struct.pack('>5I',i,4,8,960 if low else 1280,540 if low else 720) for i in range(count))
    uc.mem_write(guest_base+0x4000,records)
   setup();baseline,_=run('__imp__sub_82E828F0',[0x2000,0x3000],low)
   setup();actual,_=run('sub_82E828F0',[0x2000,0x3000],low)
   expected=bytearray(baseline)
   if low:
    # Allocated viewport records: preserve all bytes except full-screen width/height.
    expected[0x7000:]=expected[0x7000:].replace(struct.pack('>2I',1280,720),struct.pack('>2I',960,540))
   assert actual==expected,(low,count,[(hex(i+0x1000),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:24])
   assert actual[0x7000:0x7000+count*20]==actual[0x3000:0x3000+count*20];cases+=1
kind='constructor';services[symbols['sub_82E828F0'][0]]='sub_82E828F0'
for low in (False,True):
 for allocator in (0,1):
  for width,height in ((2560,720),(1920,540),(1280,480),(2048,768)):
   def setup():
    uc.mem_write(guest_base+0x1000,b'\xA5'*0xe000);w(0x2000+64,[0x6000]);w(0x3000,[1,2,3])
    uc.mem_write(guest_base+0x4000+16,struct.pack('>2H',width,height))
   setup();baseline,old=run('__imp__sub_82CC4658',[0x2000,0x3000,0x4000],low)
   setup();actual,new=run('sub_82CC4658',[0x2000,0x3000,0x4000],low)
   expected=bytearray(baseline);records=bytearray(old[0]);assert len(old)==len(new)==1
   if low:
    expected[0x7000:]=expected[0x7000:].replace(struct.pack('>2I',1280,720),struct.pack('>2I',960,540))
    records=records.replace(struct.pack('>2I',1280,720),struct.pack('>2I',960,540))
    if (width//2,height)==(1280,720):
     # The second side-by-side viewport starts at the first viewport's width.
     expected[0x7000+24:0x7000+28]=struct.pack('>I',960)
     records[24:28]=struct.pack('>I',960)
   assert actual==expected and new[0]==records,(low,allocator,width,height,[(hex(i+0x1000),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:32],new[0].hex(),records.hex())
   for i in range(3):assert struct.unpack('>2I',new[0][i*20+12:i*20+20])==((960,540) if low and (width//2,height)==(1280,720) else (width//2,height))
   cases+=1
r=dict(result='PASS',version=version+'.0',cases=cases,camera_and_viewport_dimensions_verified=True,default_fullscreen_rectangles_follow_selected_canvas=True,actual_linked_aarch64_executed=True,original_bodies_compared=True,non_fullscreen_dimensions_preserved=True,abi_and_canaries_preserved=True,allocation_and_resource_services_modeled=True,source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/canvas_rectangles.inc').read_bytes()).hexdigest(),elf_sha256=hashlib.sha256(data).hexdigest(),switch_images_verified=False)
(root/('reports/canvas-rectangles-native-'+version+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
