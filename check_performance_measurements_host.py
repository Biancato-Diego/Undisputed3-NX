"""Execute production recorder; validate deltas, candidate keys, bounds and I/O failure."""
from pathlib import Path
import argparse,csv,hashlib,json,subprocess
p=argparse.ArgumentParser();p.add_argument('--version',default='0.142');version=p.parse_args().version
root=Path(__file__).resolve().parent
w=root/'build/performance-measurements-host';w.mkdir(exist_ok=True)
header=root/'game/ports/switch/graphics/performance_measurements.inc'
source=r'''
#include "HEADER"
#include <cstdlib>
#include <fstream>
#include <iostream>
using namespace ufc3::gpu::measure;
unsigned checks=0;
void check(bool v){++checks;if(!v){std::cerr<<"failed "<<checks;std::abort();}}
int main(int argc,char** argv){
 check(argc==2);const std::string path=argv[1];
 Recorder disabled;Request q{0x1372F000,960,540,1024,15u<<7,0,0,0,0,77,9,20};
 disabled.Queue(q,4096);disabled.Add(RingParse,44);disabled.Sample(q.base);disabled.Writeback(q.base);
 check(disabled.total.requests==0&&disabled.total.ns[RingParse]==0&&disabled.total.samples==0);
 check(disabled.Open(path+"/normal"));check(disabled.Open(path+"/must-not-exist"));
 disabled.Queue(q,4096);disabled.Queue(q,4096);check(disabled.total.duplicates==1);
 // Every identity component matters. Similarity never suppresses an actual copy.
 for(unsigned i=0;i<13;++i){Request b=q;
  switch(i){case 0:++b.base;break;case 1:++b.width;break;case 2:++b.height;break;case 3:++b.pitch;break;case 4:++b.info;break;
   case 5:++b.x;break;case 6:++b.y;break;case 7:++b.dx;break;case 8:++b.dy;break;case 9:++b.source;break;case 10:++b.version;break;case 11:++b.work;break;case 12:b.pitch|=1u<<16;break;}
  check(!q.Same(b));disabled.Queue(b,4096);disabled.Queue(q,4096);
 }
 check(disabled.total.requests==28&&disabled.total.duplicates==1);
 disabled.Sample(q.base);disabled.Writeback(q.base);disabled.Sample(q.base+1);disabled.Writeback(q.base+1);
 check(disabled.rows[Recorder::Slot(q.base)].gpu_samples==1&&disabled.rows[Recorder::Slot(q.base)].writes==1);
 disabled.Batch(71);disabled.Add(RingParse,2000000);disabled.Add(ReadbackCpu,1000000);
 Frame f;f.seconds=10;f.frames=400;f.draws=400000;f.width=960;f.height=540;f.out_width=1280;f.out_height=720;
 f.target=60;f.fsr=1;f.fsr_active=1;f.capture=1;f.detail=1;f.draw_cpu_us={1,2,3,4,5,6};f.fsr_ms={.5,2,.6};
 check(disabled.Record(f));check(disabled.Record(f));check(disabled.records==2);
 check(disabled.total.requests==28);disabled.Close();
 // Saturation of the direct-mapped table never grows storage.
 Recorder bounded;check(bounded.Open(path+"/bounded"));
 for(unsigned i=0;i<4096;++i){q.base=i*4096;bounded.Queue(q,4096);}
 check(bounded.total.requests==4096&&bounded.total.replacements>=4096-128);
 check(bounded.rows.size()==128);
 for(unsigned i=0;i<Recorder::kMaxRecords;++i)check(bounded.Record(f));
 check(!bounded.enabled&&bounded.records==Recorder::kMaxRecords&&!bounded.Record(f));
 const auto count=bounded.total.requests;bounded.Queue(q,44);check(bounded.total.requests==count);
 // A file at the desired directory path is a real storage failure; no retry loop.
 std::ofstream(path+"/blocked")<<"block";Recorder failed;
 check(!failed.Open(path+"/blocked/child")&&failed.failed&&!failed.enabled);
 check(!failed.Open(path+"/unexpected-retry"));failed.Queue(q,44);check(failed.total.requests==0);
 {Scope off(RingWait);}check(!recorder.attempted);
 check(recorder.Open(path+"/scope"));{Scope on(RingWait);}check(recorder.total.calls[RingWait]==1);
 {Scope suppressed(DrawDispatch,false,120);}check(recorder.total.calls[DrawDispatch]==0);
 {Scope sampled(DrawDispatch,true,120);}check(recorder.total.calls[DrawDispatch]==1&&recorder.total.ns[DrawDispatch]%120==0);recorder.Close();
 std::cout<<checks;
}
'''.replace('HEADER',header.as_posix())
(w/'test.cpp').write_text(source)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','test.cpp','/Fe:test.exe']
cmd=w/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
proc=subprocess.run(['cmd.exe','/d','/c',str(cmd)],capture_output=True,text=True);assert proc.returncode==0,proc.stdout+proc.stderr
# Unique output directory makes repeated checks independent without deleting captures.
import time
out=w/('run-'+str(time.time_ns()));out.mkdir()
proc=subprocess.run([str(w/'test.exe'),str(out)],cwd=w,capture_output=True,text=True);assert proc.returncode==0,proc.stdout+proc.stderr
with (out/'normal/medicoes.csv').open() as f:rows=list(csv.reader(f))
assert len(rows)==3 and len(set(map(len,rows)))==1
values=[dict(zip(rows[0],r)) for r in rows[1:]]
assert float(values[0]['fps'])==40 and int(values[0]['readback_requests'])==28
assert float(values[0]['ring_parse_wall_ms'])==2 and float(values[0]['readback_cpu_wall_ms'])==1
assert float(values[1]['ring_parse_wall_ms'])==0 and int(values[1]['readback_requests'])==0
assert values[0]['capture_changed']==values[0]['detail_changed']=='1'
assert values[1]['capture_changed']==values[1]['detail_changed']=='0'
assert float(values[0]['diagnostic_io_previous_ms'])==0 and float(values[1]['diagnostic_io_previous_ms'])>0
with (out/'bounded/medicoes.csv').open() as f:assert len(list(csv.reader(f)))==241
with (out/'bounded/recursos.csv').open() as f:resource_rows=list(csv.reader(f))
assert len(resource_rows)==1+240*16 and all(len(row)==12 for row in resource_rows)
assert max(p.stat().st_size for p in out.rglob('*.csv'))<1<<20
assert not (out/'must-not-exist').exists() and not (out/'unexpected-retry').exists()
gpu=(root/'game/ports/switch/graphics/ufc3_gpu.cpp').read_text()
destinos=(root/'game/ports/switch/graphics/destinos.cpp').read_text()
textures=(root/'game/ports/switch/graphics/texturas.cpp').read_text()
assert 'Scope measured_parse' in gpu and 'Scope measured_wait' in gpu and 'Scope measured_upload' in gpu
assert 'Scope measured_draw_dispatch' in gpu and 'Scope measured_copy_dispatch' in gpu and 'Scope measured_shader_dispatch' in gpu
assert 'Scope measured_register_wait' in gpu and 'recorder.Batch((reader.pos-read)&reader.mask)' in gpu
assert 'Scope measured_readback' in destinos and 'recorder.Queue({' in destinos and 'recorder.Writeback(' in destinos
assert 'recorder.Sample(base & 0x1FFFFFFF)' in textures
assert 'recorder.Record(f)' in destinos and 'f.detail_active=perfilando_||perfil_pendiente_||Ufc3CpuSamplingState()==1' in destinos
files=['prepare_performance_measurements.py','game/ports/switch/graphics/performance_measurements.inc','game/ports/switch/graphics/ufc3_gpu.cpp','game/ports/switch/graphics/destinos.cpp','game/ports/switch/graphics/texturas.cpp']
r=dict(result='PASS',version=version+'.0',checks=int(proc.stdout)+18,csv_columns=len(rows[0]),max_records=240,max_resource_rows=128,top_resource_rows_per_record=16,production_recorder_executed=True,storage_failure_disables_recording=True,no_copy_suppression=True,no_new_gpu_fences=True,readback_candidates_are_not_proven_redundancy=True,hardware_overhead_measured=False,files={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in files})
(root/('reports/performance-measurements-host-'+version+'.json')).write_text(json.dumps(r,indent=2))
print(json.dumps(r,indent=2))
