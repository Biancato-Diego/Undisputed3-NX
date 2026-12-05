"""Local SDL2 Switch audio fix; installed library remains byte-identical.

The installed backend's wait-for-Playing misses a buffer completed between
polls. Accept Playing OR Done; when neither wave buffer plays, do not index -1.
Exact object/section/opcodes are checked before the three condition changes.
"""
from pathlib import Path
import hashlib,json,shutil,struct,subprocess
ROOT=Path(__file__).resolve().parent;WORK=ROOT/'build/sdl-audio-0.74'
DK=Path('C:/devkitPro/devkitA64/bin');SDL=Path('C:/devkitPro/portlibs/switch/lib/libSDL2.a')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def section(data,name):
    off=struct.unpack_from('<Q',data,40)[0];size,count,strings=struct.unpack_from('<HHH',data,58)
    rows=[struct.unpack_from('<IIQQQQIIQQ',data,off+i*size) for i in range(count)]
    r=rows[strings];names=data[r[4]:r[4]+r[5]]
    for row in rows:
        if names[row[0]:names.find(b'\0',row[0])].decode()==name:return row
    raise ValueError(name)
def main():
    WORK.mkdir(parents=True,exist_ok=True)
    subprocess.run([str(DK/'aarch64-none-elf-ar.exe'),'x',str(SDL),'SDL_switchaudio.o'],cwd=WORK,check=True)
    original=WORK/'SDL_switchaudio.o';before=original.read_bytes()
    part=section(before,'.text.SWITCHAUDIO_PlayDevice');start,size=part[4:6];assert size==0x17c
    # Source equivalent: while(state != Playing && state != Done); if(current<0)return.
    patches={0x124:(0x54000100,0x54000102),0x140:(0x54ffff41,0x54ffff43),0x60:(0x3940e002,0x1400000f)}
    after=bytearray(before)
    for offset,(expected,replacement) in patches.items():
        assert struct.unpack_from('<I',before,start+offset)[0]==expected
        struct.pack_into('<I',after,start+offset,replacement)
    modified=WORK/'patched/SDL_switchaudio.o';modified.parent.mkdir(exist_ok=True);modified.write_bytes(after)
    library=WORK/'libSDL2-ufc3.a'
    prior=ROOT/'reports/sdl-audio-patch-0.74.json'
    if prior.exists() and library.exists():
        cached=json.loads(prior.read_text())
        if cached['installed_library_sha256']==sha(SDL) and cached['patched_object_sha256']==sha(modified) and cached['library_sha256']==sha(library):
            print(json.dumps(cached,indent=2))
            return library
    shutil.copyfile(SDL,library)
    subprocess.run([str(DK/'aarch64-none-elf-ar.exe'),'r',str(library),str(modified)],check=True)
    disassembly=subprocess.check_output([str(DK/'aarch64-none-elf-objdump.exe'),'-dr','--disassemble=SWITCHAUDIO_PlayDevice',str(modified)],text=True)
    (WORK/'patched-disassembly.txt').write_text(disassembly)
    assert 'b.cs' in disassembly and 'b.cc' in disassembly
    # Every other archive member is preserved; read the archive member bytes via ar p.
    members=subprocess.check_output([str(DK/'aarch64-none-elf-ar.exe'),'t',str(SDL)],text=True).splitlines()
    original_members=subprocess.check_output([str(DK/'aarch64-none-elf-ar.exe'),'t',str(library)],text=True).splitlines()
    assert members==original_members
    def archive_members(path):
        data=path.read_bytes();assert data[:8]==b'!<arch>\n';offset=8;result={}
        long_names=b''
        while offset<len(data):
            header=data[offset:offset+60];assert header[58:60]==b'`\n'
            name=header[:16].decode().strip();size=int(header[48:58]);offset+=60
            payload=data[offset:offset+size]
            if name=='//':long_names=payload
            elif name!='/':
                if name.startswith('/') and name[1:].isdigit():
                    start_name=int(name[1:]);name=long_names[start_name:long_names.index(b'/\n',start_name)].decode()
                else:name=name.removesuffix('/')
                result[name]=payload
            offset+=size+(size&1)
        return result
    old_members,new_members=archive_members(SDL),archive_members(library)
    # GNU ar may rebuild symbol and long-name tables; all object payloads stay exact.
    assert old_members.keys()==new_members.keys()
    assert [name for name in old_members if old_members[name]!=new_members[name]]==['SDL_switchaudio.o']
    result=dict(result='PASS',version='0.74.0',installed_library_sha256=sha(SDL),library=str(library.relative_to(ROOT)),
      library_sha256=sha(library),original_object_sha256=sha(original),patched_object_sha256=sha(modified),
      section_offset=start,section_size=size,patches={hex(k):[hex(a),hex(b)] for k,(a,b) in patches.items()},
      other_sdl_members_preserved=True,installed_library_unchanged=True,
      source_reference='https://github.com/devkitPro/SDL/blob/switch-sdl-2.28/src/audio/switch/SDL_switchaudio.c',
      scope='Three exact instruction replacements in local copy, requires matching installed SDL2 backend')
    (ROOT/'reports/sdl-audio-patch-0.74.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
    return library
if __name__=='__main__':main()
