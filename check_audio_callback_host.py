"""Compare production callbacks for PCM, partial frames, silence and exact credits."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;out=root/'build/audio-callback-host';out.mkdir(exist_ok=True)
source=(root/'game/ports/switch/audio_switch.cpp').read_text();old=(root/'build/startup-symbols-0.112/audio_switch.cpp').read_text()
def render(t,name):
 t=t[t.index('void Audio::Render('):t.index('} // namespace ufc3::nx')];return t.replace('Audio::Render',name+'::Render')
prefix=r'''#include <array>
#include <deque>
#include <mutex>
#include <condition_variable>
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <random>
#include <vector>
#include <cstdio>
#include <cstdlib>
#include "audio_delivery.inc"
using Uint8=uint8_t;bool audio_mute=false;
#define REXCVAR_GET(x) (x)
namespace rex::audio {
float GetStereoFold(){return 1;}float GetOutputGain(){return 1;}
namespace conversion {void sequential_6_BE_to_interleaved_2_LE(float* dst,const float* src,size_t n,float,float){for(size_t i=0;i<n;++i){dst[i*2]=src[i];dst[i*2+1]=src[i+n];}}}
}
namespace ufc3::nx {
struct Semaphore{int credits=0,calls=0;bool Release(int n,void*){credits+=n;++calls;return true;}};
struct Fields {
 static constexpr size_t kSamples=256;using Frame=std::array<float,kSamples*6>;
 Semaphore sem;Semaphore* semaphore_=&sem;bool closing_=false;
 std::mutex mutex_;std::condition_variable space_;std::deque<Frame> frames_;
 std::array<float,kSamples*2> stereo_{};size_t stereo_offset_=sizeof(stereo_);
 uint64_t consumed_=0,missing_samples_=0;
};
struct Baseline:Fields{void Render(Uint8*,int);};struct Candidate:Fields{void Render(Uint8*,int);};
'''
main=r'''
}
void check(bool v){if(!v)std::abort();}
int main(){using namespace ufc3::nx;std::mt19937 random(113);Baseline a;Candidate b;unsigned cases=0;int before_calls=0,after_calls=0;
 for(int i=0;i<5000;++i){
  for(unsigned j=0,n=random()%10;j<n;++j){Fields::Frame f;for(auto& x:f)x=float(int(random()%2000)-1000)/1000.f;a.frames_.push_back(f);b.frames_.push_back(f);}
  audio_mute=i%17==0;a.closing_=b.closing_=i%31==0;
  int length=int(random()%1800)*8;std::vector<uint8_t> x(length+32,0xA5),y=x;int olda=a.sem.calls,oldb=b.sem.calls;
  a.Render(x.data()+16,length);b.Render(y.data()+16,length);
  check(x==y&&a.frames_==b.frames_&&a.stereo_offset_==b.stereo_offset_&&a.stereo_==b.stereo_&&a.consumed_==b.consumed_&&a.missing_samples_==b.missing_samples_&&a.sem.credits==b.sem.credits);
  check(b.sem.calls-oldb<=1);before_calls+=a.sem.calls-olda;after_calls+=b.sem.calls-oldb;++cases;
 }
 check(after_calls<before_calls);printf("%u %d %d\n",cases,before_calls,after_calls);
}
'''
cpp=out/'callback.cpp';cpp.write_text(prefix+render(old,'Baseline')+render(source,'Candidate')+main)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch'),cpp.name,'/Fe:callback.exe']
cmd=out/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(cmd)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(out/'callback.exe')],capture_output=True,text=True,timeout=30);assert p.returncode==0,p.stdout+p.stderr
cases,oldcalls,newcalls=map(int,p.stdout.split());r=dict(result='PASS',version='0.113.0',cases=cases,production_render_bodies_executed=True,pcm_buffers_and_redzones_exact=True,partial_frame_mute_closing_and_starvation_exact=True,semaphore_credits_exact=True,baseline_semaphore_calls=oldcalls,batched_semaphore_calls=newcalls,maximum_one_release_per_callback=True,conversion_and_semaphore_service_boundaries_modeled=True,source_sha256=hashlib.sha256((root/'game/ports/switch/audio_switch.cpp').read_bytes()).hexdigest(),hardware_audio_verified=False)
(root/'reports/audio-callback-host-0.113.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
