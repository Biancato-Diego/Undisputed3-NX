"""Execute the produced decoder-output block and Consume; reproduce126 tail loss."""
from pathlib import Path
import json,hashlib,subprocess
r=Path(__file__).resolve().parent;w=r/'build/xma-completion-0127';w.mkdir(exist_ok=True)
old=(r/'build/xma-context-before-0.127.cpp').read_text();new=(r/'build/audio-sdk/xma_context_switch.cpp').read_text()
def block(s):
 a=s.index('void XmaContext::Decode(');b=s.index('  // Compute where to go next.',a)
 a=s.index('  decoded_frame_.fill(0);' if '  decoded_frame_.fill(0);' in s[a:b] else '  raw_frame_.fill(0);',a)
 return s[a:b]
a=new.index('void XmaContext::Consume(');b=new.index('int XmaContext::PrepareDecoder(',a);consume=new[a:b]
cpp=r'''
#include <array>
#include <algorithm>
#include <cstring>
#include <vector>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
unsigned checks=0;void Check(bool v){++checks;if(!v)std::abort();}
namespace memory{struct RingBuffer{std::vector<uint8_t> bytes;void Write(const uint8_t*p,size_t n){bytes.insert(bytes.end(),p,p+n);}};}
struct XMA_CONTEXT_DATA{unsigned sample_rate=0,is_stereo=0,error_status=0,loop_subframe_end=3,loop_subframe_skip=0,subframe_decode_count=1,output_buffer_padding=0;};
struct Frame{uint8_t* data[8]{};};
struct XmaContext{
 static constexpr unsigned kBytesPerFrameChannel=1024,kOutputBytesPerBlock=256,kDecoderStartPadding=192,kBytesPerSample=2;
 std::array<uint8_t,4096> raw_frame_{},decoded_frame_{},carry_frame_{};
 bool carry_valid_=false,loop_start_skip_pending_=false,decode_ok=true;int decoder_result=0;
 uint8_t pending_output_limit_=0,pending_start_skip_=0,current_frame_remaining_subframes_=0,loop_frame_output_limit_=0;
 int remaining_subframe_blocks_in_output_buffer_=64;uint8_t pattern=1;Frame frame;Frame* av_frame_=&frame;void*av_context_=nullptr;void*av_packet_=nullptr;
 int PrepareDecoder(unsigned,bool){return decoder_result;}
 void PreparePacket(unsigned,int){}
 bool DecodePacket(void*,void*,Frame*){return decode_ok;}
 void ConvertFrame(const uint8_t**,bool stereo,uint8_t*out){memset(out,pattern,kBytesPerFrameChannel<<stereo);}
 void Consume(memory::RingBuffer*,const XMA_CONTEXT_DATA*);
 void Old(XMA_CONTEXT_DATA*data,bool is_loop_end_frame){struct{unsigned current_frame_size_=1;}packet_info;int padding_start=0;
'''+block(old)+r'''}
 void New(XMA_CONTEXT_DATA*data,bool is_loop_end_frame){struct{unsigned current_frame_size_=1;}packet_info;int padding_start=0;
'''+block(new)+r'''}
};
'''+consume+r'''
void Drain(XmaContext&c,XMA_CONTEXT_DATA&d,memory::RingBuffer&out){
 unsigned loops=0;while(c.current_frame_remaining_subframes_){Check(++loops<=16);c.Consume(&out,&d);}
}
int main(){
 for(unsigned stereo=0;stereo<2;++stereo)for(unsigned n=1;n<=64;++n)for(unsigned sdc=0;sdc<=8;++sdc){
  XMA_CONTEXT_DATA d;d.is_stereo=stereo;d.subframe_decode_count=sdc;XmaContext old,current;memory::RingBuffer a,b;
  for(unsigned frame=1;frame<=n;++frame){old.pattern=current.pattern=uint8_t(frame);old.remaining_subframe_blocks_in_output_buffer_=current.remaining_subframe_blocks_in_output_buffer_=64;
   old.Old(&d,false);current.New(&d,false);Drain(old,d,a);size_t start=b.bytes.size();Drain(current,d,b);
   Check(b.bytes.size()-start==(1024u<<stereo));for(size_t i=start;i<b.bytes.size();++i)Check(b.bytes[i]==uint8_t(frame));
  }
  Check(a.bytes.size()==((n-1)*1024u<<stereo));Check(b.bytes.size()==(n*1024u<<stereo));
 }
 for(unsigned stereo=0;stereo<2;++stereo)for(unsigned skip=0;skip<=4;++skip)for(unsigned end=0;end<4;++end){
  XmaContext c;XMA_CONTEXT_DATA d;d.is_stereo=stereo;d.loop_subframe_skip=skip;d.loop_subframe_end=end;c.loop_start_skip_pending_=true;
  c.New(&d,true);memory::RingBuffer out;Drain(c,d,out);
  unsigned count=end+1>skip?end+1-skip:0;Check(out.bytes.size()==size_t(count*256u<<stereo));
 }
 {XmaContext c;XMA_CONTEXT_DATA d;c.decoder_result=-1;c.New(&d,false);Check(d.error_status==4&&c.current_frame_remaining_subframes_==0);}
 {XmaContext c;XMA_CONTEXT_DATA d;c.decode_ok=false;c.New(&d,false);Check(c.current_frame_remaining_subframes_==0);}
 printf("PASS %u checks;1152 finite streams;mono/stereo;last512 samples preserved;40 loop/skip cases\n",checks);
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
out=subprocess.check_output([str(w/'test.exe')],cwd=w,text=True).strip();assert out.startswith('PASS'),out
report=dict(result='PASS',version='0.127.0',finite_streams=1152,loop_cases=40,output=out,production_output_and_consume_executed=True,old_final_block_loss_reproduced=True,ffmpeg_codec_modeled=True,narrator_hardware_fixed=False,source_sha256=hashlib.sha256((r/'build/audio-sdk/xma_context_switch.cpp').read_bytes()).hexdigest(),output_block_sha256=hashlib.sha256(block(new).encode()).hexdigest())
(r/'reports/xma-completion-host-0.127.json').write_text(json.dumps(report,indent=2));print(out)
