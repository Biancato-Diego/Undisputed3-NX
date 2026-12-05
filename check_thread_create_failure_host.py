"""Fault-inject the production failed-XThread-create branch; preserve real failure."""
from pathlib import Path
import subprocess,json,hashlib
r=Path(__file__).resolve().parent;w=r/'build/thread-create-failure-0125';w.mkdir(exist_ok=True)
p=r/'sdk-overlay-src/xthread_switch.cpp';s=p.read_text()
def branch(text):
 a=text.index('  if (!thread_) {',text.index('X_STATUS XThread::Create()'))
 b=text.index('  // Set the thread name',a)
 return text[a:b]
new=branch(s);old=branch((r/'build/startup-symbols-0.124/xthread_switch.cpp').read_text())
assert s.count('params.stack_size = 8_MiB;')==2 and 'params.stack_size = 16_MiB;' not in s
cpp=r'''
#include <cstdint>
#include <cstdlib>
#include <cstdio>
using X_STATUS=uint32_t;constexpr X_STATUS X_STATUS_NO_MEMORY=0xC0000017,X_STATUS_SUCCESS=0;
#define REXSYS_ERROR(...) ((void)0)
struct Node{Node*prev;Node*next;};
struct X_KTHREAD{uint32_t process=0;Node process_threads{};int terminated=0;struct{int signal_state=0;}header;uint32_t exit_status=0;};
struct X_KPROCESS{int thread_count=0,thread_list_spinlock=0;Node head{};};
struct Context{};struct TS{Context c;Context*context(){return &c;}};
struct Memory{X_KPROCESS*p;template<class T>T TranslateVirtual(uint32_t a){if(a!=0x100)std::abort();return reinterpret_cast<T>(p);}};
bool locked=false;unsigned unlinks=0;
namespace kernel::xboxkrnl{
int xeKeKfAcquireSpinLock(Context*,int*){if(locked)std::abort();locked=true;return 7;}
void xeKeKfReleaseSpinLock(Context*,int*,int old){if(!locked||old!=7)std::abort();locked=false;}
}
namespace util{void XeRemoveEntryList(Node*n,Memory*){if(!locked)std::abort();n->prev->next=n->next;n->next->prev=n->prev;++unlinks;}}
struct XThread{
 bool thread_=false,stack=true;int refs=2,freed=0,release=0,deleted=0;
 X_KTHREAD guest;X_KPROCESS process;TS ts;TS*thread_state_=&ts;Memory mem{&process};
 XThread(bool linked){process.head={&process.head,&process.head};if(linked){guest.process=0x100;guest.process_threads={&process.head,&process.head};process.head={&guest.process_threads,&guest.process_threads};process.thread_count=1;}}
 template<class T>T*guest_object(){return reinterpret_cast<T*>(&guest);}Memory*memory(){return &mem;}
 void FreeStack(){if(!stack)std::abort();stack=false;++freed;}
 void ReleaseHandle(){if(refs!=2)std::abort();--refs;++release;}
 void Delete(){if(refs!=1)std::abort();--refs;++deleted;}
 X_STATUS Candidate(){
'''+new+r'''return X_STATUS_SUCCESS;}
 X_STATUS Baseline(){
'''+old+r'''return X_STATUS_SUCCESS;}
};
void check(bool b){if(!b)std::abort();}
int main(){unsigned cases=0;
 for(unsigned i=0;i<1000;++i)for(bool linked:{false,true}){
  XThread a(linked);check(a.Baseline()==X_STATUS_NO_MEMORY&&a.refs==2&&a.stack);++cases;
  XThread b(linked);auto before=unlinks;check(b.Candidate()==X_STATUS_NO_MEMORY);check(!b.stack&&b.refs==0&&b.freed==1&&b.release==1&&b.deleted==1);
  check(b.process.thread_count==0&&b.process.head.next==&b.process.head&&b.process.head.prev==&b.process.head);
  check(unlinks==before+unsigned(linked)&&!locked&&b.guest.process==0&&b.guest.terminated&&b.guest.header.signal_state==1&&b.guest.exit_status==X_STATUS_NO_MEMORY);++cases;
 }
 XThread success(true);success.thread_=true;check(success.Candidate()==X_STATUS_SUCCESS&&success.stack&&success.refs==2&&success.process.thread_count==1&&success.release==0);++cases;
 printf("%u\n",cases);
}
'''
# initializer_list is required for the loop independently of SDK headers.
cpp='#include <initializer_list>\n'+cpp
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2',str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
t=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert t.returncode==0,t.stdout+t.stderr
t=subprocess.run([str(w/'test.exe')],capture_output=True,text=True);assert t.returncode==0,t.stdout+t.stderr
d=dict(result='PASS',version='0.125',cases=int(t.stdout),production_failed_create_branch_executed=True,old_failure_retained_resources_reproduced=True,real_no_memory_status_retained=True,self_and_initial_handle_references_released=True,guest_process_list_unlinked=True,success_path_unchanged=True,host_stack_bytes=8388608,previous_host_stack_bytes=16777216,native_stack_depth_hardware_verified=False,branch_sha256=hashlib.sha256(new.encode()).hexdigest(),source_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
(r/'reports/thread-create-failure-host-0.125.json').write_text(json.dumps(d,indent=2));print(json.dumps(d,indent=2))
