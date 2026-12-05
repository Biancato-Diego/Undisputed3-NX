"""Patch only audited DPC entries and the interrupt dispatch boundary."""
def patch_dpc_threading(text):
    start = text.index('void KeInitializeDpc_entry(')
    end = text.index('// https://github.com/Cxbx-Reloaded/', start)
    assert 'DPC does not dispatch yet' in text[start:end]
    text = text[:start] + '''void KeInitializeDpc_entry(ppc_ptr_t<XDPC> dpc, mapped_void routine, mapped_void context) {
  ufc3::nx::InitializeGuestDpc(dpc.guest_address(), routine.guest_address(), context.guest_address());
}
u32 KeInsertQueueDpc_entry(ppc_ptr_t<XDPC> dpc, u32 arg1, u32 arg2) {
  return ufc3::nx::InsertGuestDpc(dpc.guest_address(), arg1, arg2);
}
u32 KeRemoveQueueDpc_entry(ppc_ptr_t<XDPC> dpc) {
  return ufc3::nx::RemoveGuestDpc(dpc.guest_address());
}

''' + text[end:]
    anchor = '  xeKeKfReleaseSpinLock(current_ppc_context(), lock, old_irql);'
    assert text.count(anchor) == 1
    text = text.replace(anchor, anchor + '\n  ufc3::nx::DrainGuestDpcs();')
    anchor = '''  xeKfLowerIrql(current_ppc_context(),
                static_cast<unsigned char>(static_cast<uint32_t>(old_value)));'''
    assert text.count(anchor) == 1
    text = text.replace(anchor, anchor + '\n  ufc3::nx::DrainGuestDpcs();')
    return '''#include <cstdint>
namespace ufc3::nx {
void InitializeGuestDpc(uint32_t, uint32_t, uint32_t);
uint32_t InsertGuestDpc(uint32_t, uint32_t, uint32_t);
uint32_t RemoveGuestDpc(uint32_t);
void DrainGuestDpcs();
}
''' + text

def patch_dpc_dispatcher(text):
    start = text.index('uint64_t FunctionDispatcher::ExecuteInterrupt(')
    end = text.index('// rexglue function table management', start)
    body = text[start:end]
    anchor = '  auto global_lock = global_critical_region_.Acquire();'
    assert body.count(anchor) == 1
    body = body.replace('// Hold the global lock during interrupt dispatch.', '// Serialize interrupts per virtual CPU; kernel state has its own locks.')
    body = body.replace(anchor, '''  // An ISR can wait on a guest spinlock whose owner needs the kernel lock.
  // Serialize only interrupts for this virtual CPU, never that kernel lock.
  const auto* interrupt_ctx=thread_state->context();
  const auto* interrupt_pcr=memory_->TranslateVirtual<rex::system::X_KPCR*>(interrupt_ctx->r13.u32);
  const uint32_t cpu=interrupt_pcr->prcb_data.current_cpu;
  if (cpu>=6) { REXLOG_ERROR("Invalid guest interrupt CPU {}",cpu); rex::FlushLogging(); svcExitProcess(); }
  std::unique_lock<std::recursive_mutex> irq_lock(ufc3_irq_locks[cpu]);''')
    anchor = '''  if (!Execute(thread_state, address)) {
    return 0xDEADBABE;
  }

  // Restore TLS ptr.
  memory::store_and_swap<uint32_t>(pcr_address, old_tls_ptr);

  return ctx->r3.u64;'''
    assert body.count(anchor) == 1
    body = body.replace(anchor, '''  ufc3::nx::EnterDpcInterrupt();
  bool executed;
  try {
    executed = Execute(thread_state, address);
  } catch (...) {
    memory::store_and_swap<uint32_t>(pcr_address, old_tls_ptr);
    ufc3::nx::LeaveDpcInterrupt(false);
    throw;
  }
  memory::store_and_swap<uint32_t>(pcr_address, old_tls_ptr);
  const uint64_t result = executed ? ctx->r3.u64 : 0xDEADBABE;
  // An ISR must finish and release its virtual CPU interrupt lock before
  // deferred callbacks can run. Nested interrupt scopes defer to the outer boundary.
  irq_lock.unlock();
  ufc3::nx::LeaveDpcInterrupt(executed);
  return result;''')
    return '''#include <array>
#include <mutex>
#include <rex/system/xthread.h>
namespace { std::array<std::recursive_mutex,6> ufc3_irq_locks; }
namespace ufc3::nx {
void EnterDpcInterrupt(); void LeaveDpcInterrupt(bool);
}
''' + text[:start] + body + text[end:]
