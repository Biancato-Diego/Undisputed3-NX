"""Reject common private/game/build artifacts before publishing this source tree."""
from pathlib import Path
import argparse,hashlib,json,re,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--tracked',action='store_true');args=p.parse_args()
if args.tracked:
 proc=subprocess.run(['git','ls-files','-z'],cwd=ROOT,capture_output=True,check=True)
 files=[ROOT/x.decode('utf-8')for x in proc.stdout.split(b'\0')if x]
else:files=[x for x in ROOT.rglob('*')if x.is_file()and '.git'not in x.relative_to(ROOT).parts]
banned_ext={'.xex','.xexp','.iso','.dat','.pac','.xpr','.ytx','.tex','.bik','.bin','.dslib','.spv','.dksh','.nro','.nsp','.nca','.nso','.npdm','.elf','.o','.obj','.a','.lib','.exe','.dll','.zip','.rar','.7z','.log','.dmp','.keys','.key','.pem','.pfx','.pyc'}
banned_names={'precompiled_instances.inc','precompiled_variants.inc','bootstrap_packets.inc','driver_initializer.inc','me_init_packet.inc','xex_image_reference.h'}
banned_dirs={'private','generated','local-image','graphics-shaders','build','dist','runtime-dist','bootstrap-dist','reports','saves','logs','cache','assets','__pycache__'}
issues=[]
for path in files:
 rel=path.relative_to(ROOT);name=rel.as_posix()
 if path.is_symlink():issues.append((name,'symlink'));continue
 if path.suffix.lower()in banned_ext or path.name in banned_names or set(rel.parts[:-1])&banned_dirs or path.name.startswith('.env'):
  issues.append((name,'private/generated/binary artifact'));continue
 data=path.read_bytes()
 if b'\0'in data:issues.append((name,'binary contents'));continue
 if len(data)>10*1024*1024:issues.append((name,'unexpectedly large source'))
 try:text=data.decode('utf-8-sig')
 except UnicodeDecodeError:issues.append((name,'non-UTF8 contents'));continue
 if re.search(r'[A-Za-z]:[/\\]+Users[/\\]+(?!USER\b|PUBLIC\b|Default\b)[^/\\\s\x22\x27]+',text,re.I):issues.append((name,'personal home path'))
 if re.search(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',text):issues.append((name,'private key block'))
 if re.search(r'\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b',text):issues.append((name,'access token'))
 if re.search(r'\bxe_xex2_retail_key\s*\[\s*16\s*\]\s*=\s*\{',text):issues.append((name,'embedded key declaration'))
 if re.search(r'\bufc3_recomp[._]',path.name):issues.append((name,'recompiled title source'))
summary=dict(result='FAIL'if issues else'PASS',files_checked=len(files),tracked_only=args.tracked,issues=[dict(file=n,reason=why)for n,why in issues],scope='heuristic audit; not a legal or complete secret-scanning guarantee')
print(json.dumps(summary,indent=2,ensure_ascii=False))
sys.exit(bool(issues))
