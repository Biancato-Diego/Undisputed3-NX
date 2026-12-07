"""Build a 39-bit NRO forwarder from pinned, inspectable loader sources.
Read console keys from an external path; never include them in outputs.
"""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,struct,subprocess,sys,types
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'build/verification-python'))
spec=importlib.util.spec_from_file_location('nsp_formats',root/'external/forwarder-tools/build_full_nsp.py')
pack=importlib.util.module_from_spec(spec);spec.loader.exec_module(pack)
p=argparse.ArgumentParser();p.add_argument('--keys',required=True);p.add_argument('--version',default='0.114');args=p.parse_args()
keys=pack.load_keys(args.keys)
work=root/'build/forwarder';work.mkdir(exist_ok=True)
loader=root/'external/forwarder-tools/loader'
source=(loader/'source/main.c').read_text().replace('void NORETURN ','void __attribute__((noreturn)) ')
# Forwarded NROs must use the applet exit handshake when returning home.
source=source.replace('u32 __nx_applet_type = AppletType_SystemApplication;','u32 __nx_applet_type = AppletType_SystemApplication;\nu32 __nx_applet_exit_mode = 1;')
(work/'main.c').write_text(source)
dk=Path('C:/devkitPro');gcc=dk/'devkitA64/bin/aarch64-none-elf-gcc.exe'
common=['-march=armv8-a','-mtune=cortex-a57','-mtp=soft','-fPIE','-O2','-ffunction-sections','-D__SWITCH__','-DVERSION="v2.4.3-ufc3"','-I'+str(dk/'libnx/include')]
def command(cmd):
 env=os.environ.copy();env['DEVKITPRO']='C:/devkitPro'
 r=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,env=env)
 if r.returncode:raise RuntimeError(r.stdout+r.stderr)
command([gcc,*common,'-c',work/'main.c','-o',work/'main.o'])
command([gcc,*common,'-c',loader/'source/trampoline.s','-o',work/'trampoline.o'])
command([gcc,*common,'-specs='+str(dk/'libnx/switch.specs'),'-Wl,-wrap,exit',work/'main.o',work/'trampoline.o','-L'+str(dk/'libnx/lib'),'-lnx','-o',work/'forwarder.elf'])
command([dk/'tools/bin/elf2nso.exe',work/'forwarder.elf',work/'main'])
nro=pack.Nro((root/'runtime-dist/switch/ufc3/ufc3-runtime.nro').read_bytes())
icon=(root/'runtime/assets/ufc3-icon.jpg').read_bytes();assert nro.assets['icon']==icon
languages=('AmericanEnglish','BritishEnglish','Japanese','French','German','LatinAmericanSpanish','Spanish','Italian','Dutch','CanadianFrench','Portuguese','Russian','Korean','TraditionalChinese','SimplifiedChinese','BrazilianPortuguese')
out=root/('ufc3-forwarder-39bit-'+args.version);out.mkdir(exist_ok=True)
results=[]
for cores,title in [(3,0x01F3C00300000000),(4,0x01F3C00400000000)]:
 cfg=json.loads((loader/'hbl.json').read_text());cfg['name']='UFC3';cfg['address_space_type']=3
 for key in ('title_id','title_id_range_min','title_id_range_max'):cfg[key]=hex(title)
 for old,new in [('title_id','program_id'),('title_id_range_min','program_id_range_min'),('title_id_range_max','program_id_range_max')]:cfg[new]=cfg[old]
 for cap in cfg['kernel_capabilities']:
  if cap['type']=='kernel_flags':cap['value']['highest_cpu_id']=cores-1
  if cap['type']=='debug_flags':cap['value']={'allow_debug':False,'force_debug':True,'force_debug_prod':False}
 config=work/f'cpu{cores}.json';config.write_text(json.dumps(cfg,indent=2))
 npdm=work/f'cpu{cores}.npdm';command([dk/'tools/bin/npdmtool.exe',config,npdm])
 desc=npdm.read_bytes();assert desc[:4]==b'META' and (desc[12]&0xf)==7
 aci=struct.unpack_from('<I',desc,0x70)[0];assert desc[aci:aci+4]==b'ACI0'
 kacoff,kacsize=struct.unpack_from('<II',desc,aci+0x30)
 caps=struct.unpack('<'+str(kacsize//4)+'I',desc[aci+kacoff:aci+kacoff+kacsize])
 threadcap=[v for v in caps if v&15==7];assert len(threadcap)==1
 assert (threadcap[0]>>24)&255==cores-1 and (threadcap[0]>>16)&255==0
 exefs=pack.pfs0_section(pack.pfs0_bytes([('main',(work/'main').read_bytes()),('main.npdm',desc)]),pack.EXEFS_HASH_BLOCK)
 romfs=pack.Romfs();target=b'sdmc:/switch/ufc3/ufc3-runtime.nro'
 for name in ('nextNroPath','nextArgv'):romfs.add(name,pack.RomfsSource(len(target),data=target))
 program=pack.NcaBuilder(keys,title,pack.CONTENT_PROGRAM,[exefs,pack.romfs_section(romfs)])
 controls=pack.Romfs();nacp=pack.patch_nacp(nro.assets['nacp'],'UFC 3 Undisputed',args.version,title)
 controls.add('control.nacp',pack.RomfsSource(len(nacp),data=nacp))
 for language in languages:controls.add('icon_'+language+'.dat',pack.RomfsSource(len(icon),data=icon))
 control_section=pack.romfs_section(controls)
 expected_control=b''.join(control_section.chunks());assert len(expected_control)==control_section.size
 control=pack.NcaBuilder(keys,title,pack.CONTENT_CONTROL,[control_section]).to_bytes()
 def meta(ph,ps,ch):
  cnmt=pack.build_cnmt(title,65536,[(ph,ps,pack.CNMT_PROGRAM),(ch,len(control),pack.CNMT_CONTROL)])
  return pack.NcaBuilder(keys,title,pack.CONTENT_META,[pack.pfs0_section(pack.pfs0_bytes([(f'Application_{title:016x}.cnmt',cnmt)]),pack.META_HASH_BLOCK)]).to_bytes()
 output=out/f'UFC3-39bit-CPU{cores}.nsp'
 pack.write_nsp(types.SimpleNamespace(output=str(output),split=False),program,control,meta,lambda _:lambda *a:None,{},lambda *a:None)
 # Read the resulting encrypted container back and validate all NCA names,
 # headers, title IDs and the exact ExeFS payload from its Program NCA.
 src=pack.InputFile(str(output));entries=pack.read_pfs0_entries(src)
 assert len(entries)==3
 for name,offset,size in entries:
  payload=src.read(offset,size);assert hashlib.sha256(payload).hexdigest().startswith(name[:32])
  nca=pack.NcaReader(src,offset,keys);assert nca.title_id==title and nca.size==size
  if nca.content_type==pack.CONTENT_PROGRAM:
   section=nca.read_section(0,0,exefs.size);fs=exefs.fs_header
   pfsoff=struct.unpack_from('<Q',fs,0x40)[0]
   assert section[pfsoff:pfsoff+4]==b'PFS0'
   assert desc in section and (work/'main').read_bytes() in section
  if nca.content_type==pack.CONTENT_CONTROL:
   section=nca.read_section(0,0,control_section.size);assert section==expected_control
   assert nacp in section and section.count(icon)==len(languages)
   for language in languages:assert ('icon_'+language+'.dat').encode() in section

 results.append(dict(file=output.relative_to(root).as_posix(),bytes=output.stat().st_size,sha256=hashlib.sha256(output.read_bytes()).hexdigest(),title_id=f'{title:016X}',address_space_bits=39,content_version=65536,requested_core_mask=(1<<cores)-1,npdm_cpu_range=[0,cores-1],nro_path=target.decode(),encrypted_nca_roundtrip_verified=True,all_16_language_icons_verified=True,control_icon_sha256=hashlib.sha256(icon).hexdigest(),hardware_launch_verified=False))
(out/'LICENSE-loader.txt').write_bytes((loader/'LICENSE.md').read_bytes())
(out/'LEIA-ME.txt').write_text('Atalhos para sdmc:/switch/ufc3/ufc3-runtime.nro. Copie o NRO atualizado e preserve os dados.\nCPU4 solicita nucleos 0-3; depende da permissao do sistema. CPU3 e a alternativa 0-2.\nAmbos solicitam 39 bits e incluem o novo icone UFC3 em todos os idiomas do menu HOME. Os IDs sao os mesmos dos atalhos 0.104, preservando a associacao dos perfis do sys-clk. Nao incluem chaves nem dados do jogo. Instalacao nao foi executada.\n',encoding='utf-8')
(out/'ufc3-icon.jpg').write_bytes(icon)
(out/'PROMPT-DO-ICONE.txt').write_bytes((root/'runtime/assets/icon-generation.txt').read_bytes())
report=dict(result='PASS',version=args.version,loader_commit='9853bd9167d5a7f0c5fdf935864245c1fbcf8282',packer_source=json.loads((root/'external/forwarder-tools/SOURCE.json').read_text()),keys_distributed=False,outputs=results)
(root/f'reports/forwarder-39bit-{args.version}.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
