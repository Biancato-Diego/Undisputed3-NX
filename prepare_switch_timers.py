"""Preserve SDK timer scheduling while fixing validation and callback lifetime.

Only C++ sources change: generated PPC units and public SDK headers stay fixed.
"""
from pathlib import Path

def patch_timer_imports(text):
    include='#include <rex/system/xtimer.h>'
    assert include in text
    text=text.replace(include,include+'\nnamespace rex::system { X_STATUS CancelSwitchTimerWithState(XTimer*, uint32_t*); }',1)
    at=text.index('u32 NtCreateTimer_entry(')
    text=text[:at]+'''static bool TimerRange(uint32_t address,uint32_t size,bool write) {
  if(!address||!size||uint64_t(address)+size>0x100000000ull)return false;
  auto* memory=REX_KERNEL_MEMORY();auto* heap=memory->LookupHeap(address);
  if(!heap||memory->LookupHeap(address+size-1)!=heap)return false;
  const auto want=write?memory::PageAccess::kReadWrite:memory::PageAccess::kReadOnly;
  return (uint32_t(heap->QueryRangeAccess(address,address+size-1))&uint32_t(want))==uint32_t(want);
}
static bool TimerAttributes(uint32_t address,bool& named) {
  named=false;if(!address)return true;
  if(!TimerRange(address,sizeof(X_OBJECT_ATTRIBUTES),false))return false;
  auto* attrs=REX_KERNEL_MEMORY()->TranslateVirtual<X_OBJECT_ATTRIBUTES*>(address);
  if(attrs->root_directory)return false;
  const uint32_t p=attrs->name_ptr;if(!p)return true;
  if(!TimerRange(p,sizeof(X_ANSI_STRING),false))return false;
  auto* name=REX_KERNEL_MEMORY()->TranslateVirtual<X_ANSI_STRING*>(p);
  if(name->length>name->maximum_length)return false;
  named=name->length!=0;
  return !named||TimerRange(name->pointer,name->length,false);
}
''' + text[at:]
    at=text.index('u32 NtCreateTimer_entry(');end=text.index('\nvoid KeInitializeTimerEx_entry(',at)
    section=text[at:end]
    anchor='  // timer_type = NotificationTimer (0) or SynchronizationTimer (1)'
    section=section.replace(anchor,'''  bool named=false;
  if(timer_type>1||!TimerRange(handle_ptr.guest_address(),4,true)||
     !TimerAttributes(obj_attributes_ptr.guest_address(),named))return X_STATUS_INVALID_PARAMETER;
'''+anchor,1)
    section=section.replace('LookupNamedObject<XTimer>(REX_KERNEL_STATE(), obj_attributes_ptr.guest_address())',
        'LookupNamedObject<XTimer>(REX_KERNEL_STATE(), named?obj_attributes_ptr.guest_address():0)')
    section=section.replace('if (obj_attributes_ptr) {','if (named) {')
    text=text[:at]+section+text[end:]
    at=text.index('u32 NtSetTimerEx_entry(');end=text.index('\nu32 NtCancelTimer_entry(',at)
    section=text[at:end].replace('  assert_true(unk_one == 1);\n  assert_true(unk_zero == 0);',
'''  if(unk_one!=1||unk_zero||period_ms>INT32_MAX||
     !TimerRange(due_time_ptr.guest_address(),8,false))return X_STATUS_INVALID_PARAMETER;''')
    section=section.replace('  uint64_t due_time = *due_time_ptr;',
'''  uint64_t due_time = *due_time_ptr;
  if(due_time==0x8000000000000000ull)return X_STATUS_INVALID_PARAMETER;''')
    text=text[:at]+section+text[end:]
    at=text.index('u32 NtCancelTimer_entry(');end=text.index('\nuint32_t xeKeWaitForSingleObject(',at)
    text=text[:at]+'''u32 NtCancelTimer_entry(u32 timer_handle, mapped_u32 current_state_ptr) {
  if(current_state_ptr&&!TimerRange(current_state_ptr.guest_address(),4,true))return X_STATUS_INVALID_PARAMETER;
  auto timer=REX_KERNEL_OBJECTS()->LookupObject<XTimer>(timer_handle);
  if(!timer)return X_STATUS_INVALID_HANDLE;
  uint32_t current=0;
  const auto status=CancelSwitchTimerWithState(timer.get(),&current);
  if(XSUCCEEDED(status)&&current_state_ptr)*current_state_ptr=current;
  return status;
}
''' + text[end:]
    # A timer queue worker has no bound PPC thread. It must never borrow or
    # change the target's running context/PCR while adding a guest APC.
    at=text.index('uint32_t xeKeInsertQueueApc(');end=text.index('\nu32 KfAcquireSpinLock_entry(',at)
    section=text[at:end]
    section=section.replace('  auto old_irql = xeKeKfAcquireSpinLock(ctx, &target_thread->apc_lock);',
'''  uint32_t old_irql=0;
  if(ctx)old_irql=xeKeKfAcquireSpinLock(ctx,&target_thread->apc_lock);
  else ufc3::nx::LockNativeApc(&target_thread->apc_lock.prcb_of_owner.value);''',1)
    section=section.replace('  xeKeKfReleaseSpinLock(ctx, &target_thread->apc_lock, old_irql);',
'''  if(ctx)xeKeKfReleaseSpinLock(ctx,&target_thread->apc_lock,old_irql);
  else ufc3::nx::UnlockNativeApc(&target_thread->apc_lock.prcb_of_owner.value);''',1)
    text=text[:at]+section+text[end:]
    return '#include "native_apc_lock.inc"\n'+text

def prepare_timer_object(root:Path):
    xthread=root/'sdk-overlay-src/xthread_switch.cpp'
    thread=xthread.read_text(encoding='utf-8')
    old='runtime::ThreadState::Get() ? runtime::current_ppc_context() : thread_state_->context();'
    assert thread.count(old)==1
    thread=thread.replace(old,'runtime::ThreadState::Get() ? runtime::current_ppc_context() : nullptr;',1)
    xthread.write_text(thread,encoding='utf-8')
    source=root/'external/rexglue-source/rexglue-sdk-0.10.0/src/system/xtimer.cpp'
    text=source.read_text(encoding='utf-8')
    at=text.index('namespace rex::system {')
    prefix='''namespace rex::thread { bool CancelNativeTimerWithState(Timer*, uint32_t*); }
'''
    text=text[:at]+prefix+text[at:]
    text=text.replace('namespace rex::system {','''namespace rex::system {
namespace { thread_local uint32_t last_switch_timer_cancel_state=0; }
X_STATUS CancelSwitchTimerWithState(XTimer* timer,uint32_t* output) {
  const auto result=timer->Cancel();
  if(XSUCCEEDED(result)&&output)*output=last_switch_timer_cancel_state;
  return result;
}
''',1)
    text=text.replace('XTimer::~XTimer() = default;',
                      'XTimer::~XTimer() { if(timer_)Cancel(); }',1)
    text=text.replace('''  if (resume) {
    return X_STATUS_TIMER_RESUME_IGNORED;
  }''','''  // Horizon cannot wake suspended hardware; still arm the timer and return
  // the informational resume-ignored result after successful programming.''',1)
    at=text.index('  // Stash routine for callback.');end=text.index('\n  bool result;',at)
    text=text[:at]+'''  // The queued callback owns the creator until cancellation/dispatch finishes.
  // Capture values rather than this: rearming cannot retarget an old callback.
  std::function<void()> callback;
  if(routine){
    auto creator=retain_object(XThread::GetCurrentThread());
    callback=[creator=std::move(creator),routine,routine_arg]() {
      const uint64_t time=rex::chrono::Clock::QueryGuestSystemTime();
      creator->EnqueueApc(routine,routine_arg,uint32_t(time),uint32_t(time>>32));
    };
  }
''' + text[end:]
    text=text.replace('return result ? X_STATUS_SUCCESS : X_STATUS_UNSUCCESSFUL;',
        'return result ? (resume?X_STATUS_TIMER_RESUME_IGNORED:X_STATUS_SUCCESS) : X_STATUS_UNSUCCESSFUL;',1)
    text=text.replace('return timer_->Cancel() ? X_STATUS_SUCCESS : X_STATUS_UNSUCCESSFUL;',
        'return rex::thread::CancelNativeTimerWithState(timer_.get(),&last_switch_timer_cancel_state) ? X_STATUS_SUCCESS : X_STATUS_UNSUCCESSFUL;',1)
    (root/'sdk-overlay-src/xtimer_switch.cpp').write_text(text,encoding='utf-8')
