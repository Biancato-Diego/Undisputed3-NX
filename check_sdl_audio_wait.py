"""Execute real old/new AArch64 SDL PlayDevice body under controlled audio updates."""
from pathlib import Path
import hashlib,json,struct,sys
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'build/verification-python'))
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE,UC_PROT_ALL
from unicorn.arm64_const import *
from prepare_sdl_audio import section,WORK
BASE=0x100000;MEM=0x200000;STACK=0x400000;END=BASE+0x1000
def execute(path,states,buffers=(0,4),expected_timeout=False):
    data=path.read_bytes();sec=section(data,'.text.SWITCHAUDIO_PlayDevice');code=data[sec[4]:sec[4]+sec[5]]
    uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM);uc.mem_map(BASE,0x2000);uc.mem_write(BASE,code)
    uc.mem_map(MEM,0x10000);uc.mem_map(STACK,0x10000);uc.reg_write(UC_ARM64_REG_SP,STACK+0xF000)
    uc.reg_write(UC_ARM64_REG_X0,MEM);uc.reg_write(UC_ARM64_REG_LR,END)
    hidden=MEM+0x1000;uc.mem_write(MEM+144,struct.pack('<Q',hidden));uc.mem_write(MEM+20,struct.pack('<I',4096))
    uc.mem_write(hidden+184,struct.pack('<QQ',MEM+0x4000,MEM+0x6000))
    uc.mem_write(hidden+48,struct.pack('<Q',MEM+0x3000))
    uc.mem_write(hidden+112,bytes([buffers[0]]));uc.mem_write(hidden+168,bytes([buffers[1]]))
    update=0;steps=0;returned=False
    # BL relocations are external boundary stubs; all remaining instructions execute unchanged.
    calls={0x34:'isplaying',0x40:'update',0x80:'update',0x84:'wait',0xb8:'update',
           0xe0:'memcpy',0xe8:'flush',0xf8:'queue',0x100:'update',0x128:'update',0x12c:'wait'}
    def hook(uc,address,size,user):
        nonlocal steps,update,returned
        steps+=1
        if address==END:returned=True;uc.emu_stop();return
        if steps>500:uc.emu_stop();return
        offset=address-BASE
        if offset not in calls:return
        name=calls[offset]
        if name=='update':
            state=states[min(update,len(states)-1)];update+=1
            if state is not None:
                uc.mem_write(hidden+112,bytes([state]));uc.mem_write(hidden+168,bytes([state]))
        if name=='queue':
            p=uc.reg_read(UC_ARM64_REG_X2);uc.mem_write(p+40,b'\x02')
        if name=='isplaying':uc.reg_write(UC_ARM64_REG_X0,1)
        if name=='memcpy':
            a,b,n=[uc.reg_read(r) for r in [UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2]]
            uc.mem_write(a,bytes(uc.mem_read(b,n)))
        uc.reg_write(UC_ARM64_REG_PC,address+4)
    uc.hook_add(UC_HOOK_CODE,hook);uc.emu_start(BASE,END+4,count=600)
    return returned,steps
def main():
    old=WORK/'SDL_switchaudio.o';new=WORK/'patched/SDL_switchaudio.o';cases=0
    for sequence in [[3],[2,3],[1,2,3],[4],[2,4],[1,2,4]]:
        returned,_=execute(new,sequence);assert returned,sequence;cases+=1
        if sequence[-1]==4:
            returned,_=execute(old,sequence);assert not returned,sequence;cases+=1
    # No free buffers and no currently Playing buffer: old negative-index access,
    # now returns without probing bytes before either AudioDriverWaveBuf.
    returned,_=execute(new,[2],buffers=(2,2));assert returned;cases+=1
    report=dict(result='PASS',version='0.74.0',cases=cases,old_done_wait_reproduced=3,
     actual_aarch64_backend_executed=True,scope='Real SDL body, modeled external audrv updates and buffer state transitions; no hardware audio',
     original_object_sha256=hashlib.sha256(old.read_bytes()).hexdigest(),patched_object_sha256=hashlib.sha256(new.read_bytes()).hexdigest())
    (ROOT/'reports/sdl-audio-wait-emulator-verification-0.74.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
