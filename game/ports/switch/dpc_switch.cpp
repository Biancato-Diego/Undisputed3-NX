// Deferred guest callbacks on the originating PCR lane. Logical CPU selection
// uses the SDK's cooperative SetActiveCpu abstraction, as GPU interrupts do;
// this is not a physical CPU scheduler. No callback runs within an ISR or when
// IRQL is DISPATCH or higher; requeues run after the current callback returns.
#include <switch.h>
#include <rex/runtime.h>
#include <rex/logging.h>
#include <rex/system/kernel_state.h>
#include <rex/system/function_dispatcher.h>
#include <rex/system/thread_state.h>
#include <rex/system/xthread.h>
#include <rex/thread/mutex.h>
#include <array>
#include <mutex>
#include "dpc_queue.inc"

namespace ufc3::nx {
namespace {
using namespace rex::system;
detail::DpcQueue pending;
std::array<std::recursive_mutex, 6> cpu_execution;
thread_local uint32_t interrupt_depth = 0;
thread_local bool draining = false;
[[noreturn]] void BadDpc(const char* message, uint32_t address) {
  REXLOG_ERROR("DPC dispatch stopped: {} ({:08X})", message, address);
  rex::FlushLogging(); svcExitProcess(); __builtin_unreachable();
}
XDPC* Object(uint32_t address) {
  auto* memory = rex::Runtime::instance()->memory();
  if (!address || (address & 3) || uint64_t(address) + sizeof(XDPC) > 0x100000000ull)
    BadDpc("invalid object range", address);
  auto* heap = memory->LookupHeap(address);
  if (!heap || heap != memory->LookupHeap(address + sizeof(XDPC) - 1) ||
      heap->QueryRangeAccess(address, address + sizeof(XDPC) - 1) != rex::memory::PageAccess::kReadWrite)
    BadDpc("object is not writable", address);
  return memory->TranslateVirtual<XDPC*>(address);
}
void Unlink(const detail::RemovedDpc& removed) {
  if (removed.previous) Object(removed.previous)->list_entry.flink_ptr = removed.next ? removed.next + 4 : 0;
  if (removed.next) Object(removed.next)->list_entry.blink_ptr = removed.previous ? removed.previous + 4 : 0;
  auto* object = Object(removed.work.address);
  object->list_entry.flink_ptr = 0; object->list_entry.blink_ptr = 0;
}
}

void DrainGuestDpcs() {
  auto* thread = XThread::GetCurrentThread();
  if (!thread || interrupt_depth || draining) return;
  auto* memory = rex::Runtime::instance()->memory();
  auto* ctx = thread->thread_state()->context();
  auto* pcr = memory->TranslateVirtual<X_KPCR*>(ctx->r13.u32);
  if (pcr->current_irql >= IRQL_DISPATCH) return;
  struct Restore {
    PPCContext* ctx; PPCContext saved; X_KPCR* pcr; uint32_t tls; uint8_t irql;
    XThread* thread; uint8_t cpu;
    ~Restore() {
      *ctx = saved; ctx->fpscr.restoreGuestBits(saved.fpscr.csr);
      pcr->tls_ptr = tls; pcr->current_irql = irql; draining = false;
      if (thread->active_cpu() != cpu) thread->SetActiveCpu(cpu);
    }
  } restore{ctx, *ctx, pcr, uint32_t(pcr->tls_ptr), pcr->current_irql, thread, thread->active_cpu()};
  draining = true;
  auto* dispatcher = rex::Runtime::instance()->function_dispatcher();
  for (unsigned budget = 0; ; ++budget) {
    std::optional<detail::RemovedDpc> next;
    {
      auto lock = rex::thread::global_critical_region::AcquireDirect();
      next = pending.Take(restore.saved.r13.u32);
      if (!next) break;
      Unlink(*next);  // dequeue before execution: cancellation is now false
    }
    if (budget == 4096) BadDpc("callback requeue budget exhausted", next->work.address);
    const auto& work = next->work;
    if (!dispatcher->GetFunction(work.routine)) BadDpc("unregistered routine", work.routine);
    // Serialize callbacks for a logical target, without holding queue/global
    // locks across guest code. The caller thread supplies the actual stack.
    std::lock_guard execution(cpu_execution[work.cpu]);
    if (thread->active_cpu() != work.cpu) thread->SetActiveCpu(uint8_t(work.cpu));
    pcr->current_irql = IRQL_DISPATCH; pcr->tls_ptr = 0;
    uint64_t args[]{work.address, work.context, work.arg1, work.arg2};
    dispatcher->ExecuteTrap(thread->thread_state(), work.routine, args, 4);
    if (thread->active_cpu() != restore.cpu) thread->SetActiveCpu(restore.cpu);
    pcr->current_irql = restore.irql; pcr->tls_ptr = restore.tls;
  }
}
void EnterDpcInterrupt() { ++interrupt_depth; }
void LeaveDpcInterrupt(bool dispatch) {
  if (!interrupt_depth) BadDpc("unbalanced interrupt scope", 0);
  --interrupt_depth;
  if (dispatch) DrainGuestDpcs();
}
void InitializeGuestDpc(uint32_t address, uint32_t routine, uint32_t context) {
  auto lock = rex::thread::global_critical_region::AcquireDirect();
  auto* object = Object(address);
  if (pending.Contains(address)) BadDpc("reinitializing a queued object", address);
  if (!rex::Runtime::instance()->function_dispatcher()->GetFunction(routine)) BadDpc("unregistered routine", routine);
  *object = {};
  object->Initialize(routine, context);
}
uint32_t InsertGuestDpc(uint32_t address, uint32_t arg1, uint32_t arg2) {
  {
    auto lock = rex::thread::global_critical_region::AcquireDirect();
    auto* object = Object(address);
    if (uint16_t(object->type) != 19) BadDpc("uninitialized object", address);
    if (pending.Contains(address)) return 0;  // preserve the first arguments
    if (object->desired_cpu_number > 6) BadDpc("invalid logical CPU target", address);
    auto* ctx = rex::runtime::current_ppc_context();
    if (!ctx || !ctx->r13.u32) BadDpc("missing PCR lane", address);
    const uint32_t previous = pending.Tail(ctx->r13.u32);
    auto* thread = XThread::GetCurrentThread();
    if (!thread) BadDpc("missing submitting thread", address);
    const uint32_t cpu = object->desired_cpu_number ? object->desired_cpu_number - 1 : thread->active_cpu();
    if (cpu >= 6) BadDpc("invalid submitting CPU", address);
    pending.Insert({address, ctx->r13.u32, uint32_t(object->routine), uint32_t(object->context), arg1, arg2, cpu});
    object->arg1 = arg1; object->arg2 = arg2;
    object->list_entry.blink_ptr = previous ? previous + 4 : 0;
    object->list_entry.flink_ptr = 0;
    if (previous) Object(previous)->list_entry.flink_ptr = address + 4;
  }
  DrainGuestDpcs();
  return 1;
}
uint32_t RemoveGuestDpc(uint32_t address) {
  auto lock = rex::thread::global_critical_region::AcquireDirect();
  Object(address);
  auto removed = pending.Remove(address);
  if (!removed) return 0;
  Unlink(*removed);
  return 1;
}
}
