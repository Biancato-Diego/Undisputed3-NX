"""Create a small Switch header overlay; retain upstream SDK unmodified."""
from pathlib import Path

root = Path(__file__).resolve().parent
sdk = root / 'external/rexglue-win/win-amd64'
source = sdk / 'include/rex/platform.h'
target = root / 'sdk-overlay/rex/platform.h'
text = source.read_text(encoding='utf-8')
anchor = '#if defined(TARGET_OS_MAC) && TARGET_OS_MAC'
if text.count(anchor) != 1:
    raise SystemExit('Unexpected ReXGlue platform header; review upstream before patching')
text = text.replace(anchor, '#if defined(__SWITCH__)\n#define REX_PLATFORM_SWITCH 1\n#elif defined(TARGET_OS_MAC) && TARGET_OS_MAC')
anchor = '#ifndef REX_PLATFORM_MAC'
text = text.replace(anchor, '#ifndef REX_PLATFORM_SWITCH\n#define REX_PLATFORM_SWITCH 0\n#endif\n' + anchor, 1)
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(text, encoding='utf-8')

# Source overlay: Horizon reserves its own ASLR arena and commits pages lazily.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/xmemory.cpp'
text = source.read_text(encoding='utf-8')
anchor = '#include <rex/system/xmemory.h>'
if text.count(anchor) != 1: raise SystemExit('Unexpected xmemory includes')
text = text.replace(anchor, anchor + '\n#if REX_PLATFORM_SWITCH\n#include "sdk_memory_bridge.h"\n#endif', 1)
anchor = '#if REX_PLATFORM_MAC\n  // On macOS, reserve'
replacement = '''#if REX_PLATFORM_SWITCH
  mapping_base_ = rex::memory::nx::MappingBase(mapping_);
  if (!mapping_base_) return false;
  // Views are reserved here, then materialized by AllocFixed/guest commits.
  constexpr uint64_t offsets[] = {0, 0x40000000ull, 0x7F000000ull, 0x80000000ull,
      0x90000000ull, 0xA0000000ull, 0xC0000000ull, 0xE0000000ull, 0x100000000ull};
  static_assert(sizeof(offsets) / sizeof(offsets[0]) == sizeof(views_.all_views) / sizeof(views_.all_views[0]));
  for (size_t i = 0; i < rex::countof(views_.all_views); ++i)
    views_.all_views[i] = mapping_base_ + offsets[i];
#elif REX_PLATFORM_MAC
  // On macOS, reserve'''
if text.count(anchor) != 1: raise SystemExit('Unexpected xmemory initialization')
text = text.replace(anchor, replacement, 1)
anchor = 'void Memory::UnmapViews() {\n'
text = text.replace(anchor, anchor + '''#if REX_PLATFORM_SWITCH
  if (!rex::memory::nx::ReleaseMappingPages(mapping_)) std::abort();
  for (auto& view : views_.all_views) view = nullptr;
#else
''', 1)
anchor = '\nvoid Memory::Reset() {'
text = text.replace(anchor, '\nvoid Memory::Reset() {', 1)
start = text.index('void Memory::UnmapViews() {')
end = text.index('\nvoid Memory::Reset() {', start)
section = text[start:end]
last = section.rfind('}')
section = section[:last] + '#endif\n' + section[last:]
text = text[:start] + section + text[end:]
anchor = 'void BaseHeap::Dispose() {\n'
text = text.replace(anchor, anchor + '''#if REX_PLATFORM_SWITCH
  // Alias ownership belongs to the arena. Freeing an individual heap's view
  // would invalidate other heaps that share the same physical backing.
  page_table_.clear();
#else
''', 1)
start = text.index('void BaseHeap::Dispose() {')
end = text.index('\nvoid BaseHeap::DumpMap()', start)
section = text[start:end]
last = section.rfind('}')
section = section[:last] + '#endif\n' + section[last:]
text = text[:start] + section + text[end:]
# This failure used to be ignored; on a constrained target it must abort init.
anchor = '''  rex::memory::AllocFixed(heaps_.physical.TranslateRelative(0), heaps_.physical.heap_size(),
                          rex::memory::AllocationType::kCommit,
                          rex::memory::PageAccess::kReadWrite);'''
if text.count(anchor) != 1: raise SystemExit('Unexpected physical precommit')
text = text.replace(anchor, '''  if (!rex::memory::AllocFixed(heaps_.physical.TranslateRelative(0), heaps_.physical.heap_size(),
                          rex::memory::AllocationType::kCommit,
                          rex::memory::PageAccess::kReadWrite)) return false;''', 1)
# Required setup allocations must not fail silently on a constrained host.
for call, description in [
        ('heaps_.v00000000.AllocFixed(', 'zero-page allocation'),
        ('heaps_.physical.AllocFixed(', 'physical end reservation'),
        ('heaps_.vC0000000.AllocFixed(', 'GPU writeback allocation'),
        ('heaps_.vA0000000.Alloc(', 'physical system reservation'),
        ('heaps_.v80000000.Alloc(', 'XEX system allocation')]:
    begin = text.index(call, text.index('bool Memory::Initialize()'))
    cursor = text.index('(', begin) + 1
    depth = 1
    while depth:
        if text[cursor] == '(': depth += 1
        elif text[cursor] == ')': depth -= 1
        cursor += 1
    if text[cursor] != ';': raise SystemExit('Unexpected SDK allocation expression')
    expression = text[begin:cursor]
    text = text[:begin] + f'if (!{expression}) {{ REXSYS_ERROR("Failed {description}"); return false; }}' + text[cursor + 1:]

# AllocRange's upper bound is inclusive, not an aligned-up base address.
# Rounding it up previously let physical allocations escape a caller's range.
begin = text.index('bool BaseHeap::AllocRange(')
end = text.index('\nbool BaseHeap::Decommit(', begin)
section = text[begin:end]
anchor = '''  low_address = std::max(heap_base_, rex::align(low_address, alignment));
  high_address = std::min(heap_base_ + (heap_size_ - 1), rex::align(high_address, alignment));'''
assert section.count(anchor) == 1
section = section.replace(anchor, '''  const uint64_t aligned_low = (uint64_t(low_address) + alignment - 1) / alignment * alignment;
  const uint64_t end_exclusive = std::min(uint64_t(heap_base_) + heap_size_,
      (uint64_t(high_address) + 1) / page_size_ * page_size_);
  if (aligned_low > UINT32_MAX || end_exclusive <= aligned_low || end_exclusive <= heap_base_)
    return false;
  low_address = std::max(heap_base_, static_cast<uint32_t>(aligned_low));
  high_address = static_cast<uint32_t>(end_exclusive - 1);''', 1)
section = section.replace('    assert_always("Heap exhausted!");', '    // Exhaustion is a normal allocation failure; preserve the caller error path.', 1)
text = text[:begin] + section + text[end:]
# Failed child pinning must release the allocation just obtained from parent.
begin = text.index('bool PhysicalHeap::AllocRange(')
end = text.index('\nbool PhysicalHeap::AllocSystemHeap(', begin)
section = text[begin:end]
anchor = '    // TODO(benvanik): don\'t leak parent memory.'
assert section.count(anchor) == 1
section = section.replace(anchor, '''    if (!parent_heap_->Release(parent_address)) {
      REXSYS_ERROR("PhysicalHeap::AllocRange rollback failed");
      std::abort();
    }''', 1)
text = text[:begin] + section + text[end:]
# Generated PPC MMIO instructions call CheckLoad/CheckStore explicitly. The
# Horizon 7F view shares physical backing with A/C/E, whose permissions cannot
# be changed as a private MMIO reservation. Register handlers directly.
begin = text.index('bool Memory::AddVirtualMappedRange(')
end = text.index('\nruntime::MMIORange* Memory::LookupVirtualMappedRange(', begin)
text = text[:begin] + '''bool Memory::AddVirtualMappedRange(uint32_t virtual_address, uint32_t mask, uint32_t size,
                                   void* context, runtime::MMIOReadCallback read_callback,
                                   runtime::MMIOWriteCallback write_callback) {
  if (!mmio_handler_ || !read_callback || !write_callback || !size ||
      virtual_address < 0x7F000000u || virtual_address >= 0x80000000u ||
      size > 0x80000000u - virtual_address) {
    REXSYS_ERROR("Invalid Horizon MMIO handler range: base={:08X} size={:X}", virtual_address, size);
    return false;
  }
  return mmio_handler_->RegisterRange(virtual_address, mask, size, context, read_callback,
                                      write_callback);
}
''' + text[end:]
target = root / 'sdk-overlay-src/xmemory_switch.cpp'
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(text, encoding='utf-8')
print('Switch SDK overlays prepared')
source = sdk / 'include/rex/platform/dynlib.h'
text = source.read_text(encoding='utf-8')
anchor = '#if REX_PLATFORM_WIN32'
if text.count(anchor) != 1:
    raise SystemExit('Unexpected dynamic library header')
text = text.replace(anchor, '''#if REX_PLATFORM_SWITCH
// Horizon has no desktop Vulkan/RenderDoc/SPIRV-Tools shared libraries.
// Intentionally declare no loader names: a graphics port must provide a
// real backend rather than accidentally selecting the Linux loader.
#elif REX_PLATFORM_WIN32''')
target = root / 'sdk-overlay/rex/platform/dynlib.h'
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(text, encoding='utf-8')

source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/thirdparty/crypto/sha256.cpp'
text = source.read_text(encoding='utf-8')
text = text.replace('#include "sha256.h"', '#include "crypto/sha256.h"', 1)
text = text.replace('#include <endian.h>', '#include <sys/endian.h>', 1)
(root / 'sdk-overlay-src/sha256_switch.cpp').write_text(text, encoding='utf-8')

# Isolate only the SDK's implemented incremental SHA256 exports. Other crypto
# algorithms and stubs are not silently enabled by compiling xboxkrnl_crypt.
crypt_source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_crypt.cpp'
crypt = crypt_source.read_text(encoding='utf-8')
start = crypt.index('// TODO: Size of this struct')
end = crypt.index('// Byteswaps each 8 bytes', start)
sha_entries = crypt[start:end]
prefix = crypt[:crypt.index('*/') + 2] + '\n#include <algorithm>\n#include <rex/hook.h>\n#include "crypto/sha256.h"\nnamespace rex::kernel::xboxkrnl {\n'
exports = ''.join(f'REX_EXPORT(__imp__XeCryptSha256{part}, rex::kernel::xboxkrnl::XeCryptSha256{part}_entry)\n' for part in ('Init', 'Update', 'Final'))
(root / 'sdk-overlay-src/xboxkrnl_sha256_switch.cpp').write_text(
    prefix + sha_entries + '\nstatic_assert(sizeof(XECRYPT_SHA256_STATE)==0x64);\n}\n' + exports,
    encoding='utf-8')

# Retain the SDK's real BE achievement record and UTF16 serializer; isolate it
# from unrelated user/session stubs. The provider validates and selects records.
user_source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xam/xam_user.cpp'
user = user_source.read_text(encoding='utf-8')
begin = user.index('// TODO(gibbed): probably a FILETIME')
end = user.index('u32 XamUserCreateAchievementEnumerator_entry(', begin)
serializer = user[begin:end]
prefix = user[:user.index('*/') + 2] + '''
#include <rex/hook.h>
#include <rex/cvar.h>
#include <rex/string.h>
#include <rex/kernel/xam/private.h>
#include <rex/system/xam/user_profile.h>
#include <rex/system/xenumerator.h>
#include <rex/system/flags.h>
namespace rex::kernel::xam { using namespace rex::system;
'''
(root / 'sdk-overlay-src/xam_achievements_switch.cpp').write_text(
    prefix+serializer+'\n}\n#include "achievement_provider.inc"\n', encoding='utf-8')

# Keep the four existing SDK voice functions verbatim, without registering
# unrelated STUB exports as newly discoverable dynamic procedures.
voice = (root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xam/xam_voice.cpp').read_text(encoding='utf-8')
voice = voice[:voice.index('REX_EXPORT_STUB(')]
assert voice.count('REX_EXPORT(') == 4
voice_path = root / 'sdk-overlay-src/xam_voice_switch.cpp'
if not voice_path.exists() or voice_path.read_text(encoding='utf-8') != voice:
    voice_path.write_text(voice, encoding='utf-8')

# A lazy timer queue avoids starting a worker during static initialization.
# Explicit stop lets Horizon join it before unloading the NRO's code/TLS.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/core/timer_queue.cpp'
text = source.read_text(encoding='utf-8')
anchor = 'rex::thread::TimerQueue timer_queue_;'
if text.count(anchor) != 1: raise SystemExit('Unexpected SDK timer queue owner')
text = text.replace(anchor, '''namespace {
std::mutex switch_timer_mutex;
std::unique_ptr<TimerQueue> switch_timer_queue;
bool switch_timer_stopped = false;
TimerQueue& SwitchTimerQueue() {
  std::lock_guard lock(switch_timer_mutex);
  if (switch_timer_stopped) std::abort();
  if (!switch_timer_queue) switch_timer_queue = std::make_unique<TimerQueue>();
  return *switch_timer_queue;
}
}
void ShutdownSwitchTimerQueue() {
  std::unique_ptr<TimerQueue> queue;
  {
    std::lock_guard lock(switch_timer_mutex);
    switch_timer_stopped = true;
    queue = std::move(switch_timer_queue);
  }
  queue.reset();
}''', 1)
text = text.replace('timer_queue_.QueueTimer(', 'SwitchTimerQueue().QueueTimer(')
text = text.replace('&timer_queue_', '&SwitchTimerQueue()')
(root / 'sdk-overlay-src/timer_queue_switch.cpp').write_text(text, encoding='utf-8')

# Kernel/runtime paths use devoptab roots such as sdmc:/, not POSIX roots.
for name in ['runtime', 'kernel_state']:
    source = root / ('external/rexglue-source/rexglue-sdk-0.10.0/src/system/' + name + '.cpp')
    text = source.read_text(encoding='utf-8')
    if 'std::filesystem::absolute(' not in text: raise SystemExit('Unexpected SDK host paths')
    text = '#include "host_path_switch.h"\n' + text.replace('std::filesystem::absolute(', 'ufc3::nx::AbsoluteHostPath(')
    if name == 'runtime':
        begin = text.index('  // Setup NullDevice for raw HDD partition accesses')
        end = text.index('  // NOTE: Do NOT register a device for cache: paths', begin)
        text = text[:begin] + '  // Raw HDD/cache devices remain unmounted on Horizon.\n' + text[end:]
    if name == 'kernel_state':
        # Synchronize shutdown with the wait predicate. A bare notify can be
        # lost before wait(), and a spurious wake must not pop an empty queue.
        anchor = '''    dispatch_thread_running_ = false;
    dispatch_cond_.notify_all();'''
        if text.count(anchor) != 1: raise SystemExit('Unexpected dispatch shutdown')
        text = text.replace(anchor, '''    {
      auto lock = global_critical_region_.Acquire();
      dispatch_thread_running_ = false;
      dispatch_cond_.notify_all();
    }''', 1)
        anchor = '          dispatch_cond_.wait(global_lock);'
        if text.count(anchor) != 1: raise SystemExit('Unexpected dispatch wait')
        text = text.replace(anchor, '''          dispatch_cond_.wait(global_lock, [this] {
            return !dispatch_thread_running_ || !dispatch_queue_.empty();
          });''', 1)
        for signature in (
            'void KernelState::RegisterTitleTerminateNotification(uint32_t routine, uint32_t priority) {',
            'void KernelState::RemoveTitleTerminateNotification(uint32_t routine) {',
        ):
            if text.count(signature) != 1: raise SystemExit('Unexpected title notification registry')
            text = text.replace(signature, signature + '\n  auto lock = global_critical_region_.Acquire();', 1)
    (root / ('sdk-overlay-src/' + name + '_switch.cpp')).write_text(text, encoding='utf-8')

source = sdk / 'include/rex/filesystem/devices/stfs_xbox.h'
text = source.read_text(encoding='utf-8')
anchor = '#include <time.h>'
text = text.replace(anchor, anchor + '\n#include "fat_time_switch.h"', 1)
anchor = '  time_t timet = timegm(&tm);'
if text.count(anchor) != 1: raise SystemExit('Unexpected SDK FAT calendar conversion')
text = text.replace(anchor, '  time_t timet = static_cast<time_t>(ufc3::nx::FatCalendarUtc(tm));', 1)
target = root / 'sdk-overlay/rex/filesystem/devices/stfs_xbox.h'
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(text, encoding='utf-8')

# Keep the original optional-header parser separate while the full SDK XEX
# loader (including LZX) is not part of the native kernel-core link yet.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/xex_module.cpp'
text = source.read_text(encoding='utf-8')
notice = text[:text.index('*/') + 2]
begin = text.index('bool XexModule::GetOptHeader(const xex2_header*')
end = text.index('const void* XexModule::GetSecurityInfo', begin)
text = notice + '\n#include <rex/system/xex_module.h>\n#include <rex/assert.h>\nnamespace rex::runtime {\n' + text[begin:end] + '\n}\n'
(root / 'sdk-overlay-src/xex_headers_switch.cpp').write_text(text, encoding='utf-8')

# The SDK creates the correct host event but omitted its own mode field.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/xevent.cpp'
text = source.read_text(encoding='utf-8')
anchor = '  this->CreateNative<X_KEVENT>();'
if text.count(anchor) != 1: raise SystemExit('Unexpected SDK XEvent initialization')
text = text.replace(anchor, '  manual_reset_ = manual_reset;\n' + anchor, 1)
(root / 'sdk-overlay-src/xevent_switch.cpp').write_text(text, encoding='utf-8')

# Horizon threadExit does not unwind C++ frames. Guest exits instead unwind to
# the SDK-owned entry lambda, which releases its self handle and returns through
# the normal native thread/TLS cleanup path. This is C++ control flow only;
# hardware fault unwinding remains unsupported.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/xthread.cpp'
text = source.read_text(encoding='utf-8')
anchor = 'namespace rex::system {'
text = text.replace(anchor, anchor + '\nnamespace { struct SwitchGuestThreadExit {}; }', 1)
assert text.count('params.stack_size = 16_MiB;')==2
text=text.replace('params.stack_size = 16_MiB;', 'params.stack_size = 8_MiB;')
anchor='''  if (!thread_) {
    // TODO(benvanik): translate error?
    REXSYS_ERROR("CreateThread failed");
    return X_STATUS_NO_MEMORY;
  }'''
assert text.count(anchor)==1
text=text.replace(anchor,'''  if (!thread_) {
    REXSYS_ERROR("CreateThread failed; releasing unstarted thread resources");
    auto failed_thread=guest_object<X_KTHREAD>();
    const uint32_t process_guest=failed_thread->process;
    if(process_guest){
      auto* failed_context=thread_state_->context();
      auto process=memory()->TranslateVirtual<X_KPROCESS*>(process_guest);
      const auto old_irql=kernel::xboxkrnl::xeKeKfAcquireSpinLock(failed_context,&process->thread_list_spinlock);
      util::XeRemoveEntryList(&failed_thread->process_threads,memory());
      process->thread_count=process->thread_count-1;
      kernel::xboxkrnl::xeKeKfReleaseSpinLock(failed_context,&process->thread_list_spinlock,old_irql);
      failed_thread->process=0;
    }
    failed_thread->terminated=1;
    failed_thread->header.signal_state=1;
    failed_thread->exit_status=X_STATUS_NO_MEMORY;
    FreeStack();
    ReleaseHandle(); // cancel the self-reference reserved above
    Delete();        // no guest handle was returned to the caller
    return X_STATUS_NO_MEMORY;
  }''',1)
anchor = '    Execute();\n    running_ = false;'
if text.count(anchor) != 1: raise SystemExit('Unexpected guest thread entry')
text = text.replace(anchor, '''    try {
      Execute();
    } catch (const SwitchGuestThreadExit&) {
      // Exit() completed guest bookkeeping. Return through native cleanup.
    }
    running_ = false;''', 1)
begin = text.index('X_STATUS XThread::Exit(int exit_code) {')
end = text.index('\nX_STATUS XThread::Terminate(', begin)
section = text[begin:end]
section = section.replace('  auto self = retain_object(this);',
                          '  // The entry lambda retains the self handle until this unwind completes.', 1)
section = section.replace('  ReleaseHandle();', '  // Released once by the entry lambda after catching SwitchGuestThreadExit.', 1)
section = section.replace('  rex::thread::Thread::Exit(exit_code);', '  throw SwitchGuestThreadExit{};', 1)
comment_start = section.index('  // Keep the object alive until Thread::Exit()')
comment_end = section.index('\n  // Mark as terminated', comment_start)
section = section[:comment_start] + '  // The entry lambda holds its self handle through all C++ unwinding.\n' + section[comment_end:]
cleanup_start = section.index('  // The guest stack belongs to the thread')
cleanup_end = section.index('  // NOTE: this does not return!', cleanup_start)
section = section[:cleanup_start] + '''  // Keep the stack, bound XThread and PPC context alive until destructors
  // have finished. The entry lambda releases them after catching the exit.
''' + section[cleanup_end:]
text = text[:begin] + section + text[end:]
anchor = '    // Release the self-reference to the thread.\n    ReleaseHandle();'
if text.count(anchor) != 1: raise SystemExit('Unexpected guest thread self handle')
text = text.replace(anchor, '''    // The guest frames have unwound; stacks may now be released even when
    // the title keeps the thread handle open after completion.
    FreeStack();
    // Release the self-reference to the thread.
    ReleaseHandle();''', 1)
begin = text.index('X_STATUS XThread::Terminate(int exit_code) {')
end = text.index('\nvoid XThread::Execute()', begin)
section = text[begin:end]
a = section.index('  if (XThread::IsInThread(this)) {')
b = section.index('  } else {', a)
section = section[:a] + '''  if (XThread::IsInThread(this)) {
    return Exit(exit_code);
''' + section[b:]
text = text[:begin] + section + text[end:]
# Check the dynamic-slot capacity before multiplication, including UINT_MAX.
text = text.replace('if (slot * 4 > tls_total_size_) {',
                    'if (slot >= (tls_total_size_ - (tls_dynamic_address_ - tls_static_address_)) / 4) {', 1)
text = text.replace('if (slot * 4 >= tls_total_size_) {',
                    'if (slot >= (tls_total_size_ - (tls_dynamic_address_ - tls_static_address_)) / 4) {', 1)
anchor = '''  heap->Protect(stack_alloc_base_, padding / 2, memory::kMemoryProtectNoAccess);
  heap->Protect(stack_base_, padding / 2, memory::kMemoryProtectNoAccess);'''
if text.count(anchor) != 1: raise SystemExit('Unexpected guest stack guards')
text = text.replace(anchor, '''  const bool lower_guard = heap->Protect(stack_alloc_base_, padding / 2, memory::kMemoryProtectNoAccess);
  const bool upper_guard = heap->Protect(stack_base_, padding / 2, memory::kMemoryProtectNoAccess);
  if (!lower_guard || !upper_guard)
    REXSYS_WARN("Horizon guest stack padding is mapped RW; hardware guard pages unavailable");''', 1)
begin = text.index('X_STATUS XThread::Delay(')
end = text.index('\n', text.index('\n}', begin) + 2)
text = text[:begin] + '''X_STATUS XThread::Delay(uint32_t processor_mode, uint32_t alertable, uint64_t interval) {
  const int64_t ticks = static_cast<int64_t>(interval);
  const bool absolute = ticks > 0;
  uint64_t remaining = ticks < 0 ? uint64_t{0} - interval : 0;
  do {
    CheckTitleTermination();
    if (absolute) {
      const auto now = chrono::Clock::QueryGuestSystemTime();
      remaining = interval > now ? interval - now : 0;
    }
    // Sleep in bounded chunks to avoid overflowing the SDK time scaler and
    // to keep shutdown responsive. Round nonzero intervals up to milliseconds.
    constexpr uint64_t max_chunk = 60ULL * 1000 * 10000;
    const uint64_t chunk = std::min(remaining, max_chunk);
    const uint32_t milliseconds = chunk ? std::max(1u,
        chrono::Clock::ScaleGuestDurationMillis(uint32_t((chunk + 9999) / 10000))) : 0;
    if (alertable) {
      const auto result = rex::thread::AlertableSleep(std::chrono::milliseconds(milliseconds));
      CheckTitleTermination();
      if (result == rex::thread::SleepResult::kAlerted) return X_STATUS_USER_APC;
    } else if (milliseconds) {
      rex::thread::Sleep(std::chrono::milliseconds(milliseconds));
    } else if (priority_ <= rex::thread::ThreadPriority::kBelowNormal) {
      rex::thread::Sleep(std::chrono::microseconds(100));
    } else {
      rex::thread::MaybeYield();
    }
    CheckTitleTermination();
    remaining -= chunk;
    if (absolute && chunk) {
      const auto now = chrono::Clock::QueryGuestSystemTime();
      remaining = interval > now ? interval - now : 0;
    }
  } while (remaining);
  return X_STATUS_SUCCESS;
}''' + text[end:]
# Fold the six virtual CPUs onto permitted Horizon cores. The native backend
# keeps workers at a preemptive shared priority; KTHREAD priorities stay logical.
start = text.index('  if (rex::thread::logical_processor_count() >= 6) {')
end = text.index('\n}', start)
text = text[:start] + '''  if (thread_ && !REXCVAR_GET(ignore_thread_affinities)) {
    thread_->set_affinity_mask(rex::thread::SwitchCoreMaskForGuestCpu(cpu_index));
  }''' + text[end:]
text = '#include <cstdint>\nnamespace rex::thread { uint64_t SwitchCoreMaskForGuestCpu(uint32_t); }\n' + text
# Keep the native and KTHREAD suspend counts atomic with respect to each
# other, including self-suspend and native-call failure. Never wrap uint8_t.
text = '#include "thread_suspend_switch.h"\n' + text
anchor='uint32_t XThread::suspend_count() {\n  return guest_object<X_KTHREAD>()->suspend_count;\n}'
assert text.count(anchor)==1
text=text.replace(anchor,'''uint32_t XThread::suspend_count() {
#if REX_PLATFORM_SWITCH
  return rex::thread::ReadGuestSuspendCount(&guest_object<X_KTHREAD>()->suspend_count);
#else
  return guest_object<X_KTHREAD>()->suspend_count;
#endif
}''')
begin=text.index('X_STATUS XThread::Resume(')
end=text.index('\n#if REX_PLATFORM_LINUX || REX_PLATFORM_MAC\nuint32_t XThread::SelfSuspend()',begin)
old_suspend_methods=text[begin:end]
new_suspend_methods='''#if REX_PLATFORM_SWITCH
static X_STATUS SwitchSuspendStatus(rex::thread::GuestSuspendResult result) {
  using R=rex::thread::GuestSuspendResult;
  if (result==R::kSuccess) return X_STATUS_SUCCESS;
  if (result==R::kLimitExceeded) return static_cast<X_STATUS>(0xC000004A);
  if (result==R::kTerminating) return X_STATUS_THREAD_IS_TERMINATING;
  return X_STATUS_UNSUCCESSFUL;
}
X_STATUS XThread::Resume(uint32_t* out_suspend_count) {
  return SwitchSuspendStatus(rex::thread::ChangeGuestThreadSuspend(
      thread_.get(),true,&guest_object<X_KTHREAD>()->suspend_count,out_suspend_count));
}
X_STATUS XThread::Suspend(uint32_t* out_suspend_count) {
  return SwitchSuspendStatus(rex::thread::ChangeGuestThreadSuspend(
      thread_.get(),false,&guest_object<X_KTHREAD>()->suspend_count,out_suspend_count));
}
#else
'''+old_suspend_methods+'\n#endif\n'
text=text[:begin]+new_suspend_methods+text[end:]
(root / 'sdk-overlay-src/xthread_switch.cpp').write_text(text, encoding='utf-8')

# Use the SDK's real XEX/UserModule loader for this exact local game build.
# Unsupported formats fail explicitly; no LZX or ELF success shims are linked.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/xex_module.cpp'
text = source.read_text(encoding='utf-8')
text = text.replace('#include "crypto/rijndael-alg-fst.c"', '#include "crypto/sha256.h"\n#include "xex_image_reference.h"', 1)
begin = text.index('static const uint8_t xe_xex2_retail_key[16]')
end = text.index('static const uint8_t xe_xex2_devkit_key[16]', begin)
text = text[:begin] + text[end:]
begin = text.index('int XexModule::ApplyPatch(')
end = text.index('int XexModule::ReadImage(', begin)
text = text[:begin] + '''int XexModule::ApplyPatch(XexModule*) {
  REXLOG_ERROR("XEX delta patches are not supported by the Horizon loader");
  return 1;
}

''' + text[end:]
begin = text.index('int XexModule::ReadImageCompressed(')
end = text.index('int XexModule::ReadPEHeaders()', begin)
text = text[:begin] + '''int XexModule::ReadImageCompressed(const void*, size_t) {
  REXLOG_ERROR("LZX XEX input is not supported by the Horizon loader");
  return 1;
}

''' + text[end:]
text = text.replace('  memory()->LookupHeap(base_address_)->Reset();',
                    '  // Preserve live heap reservations; this loader does not reset the XEX heap.', 1)
anchor = '''  auto src_header = reinterpret_cast<const xex2_header*>(xex_addr);'''
if text.count(anchor) != 1: raise SystemExit('Unexpected SDK XEX loader entry')
text = text.replace(anchor, '''  sha256::SHA256 input_sha;
  if (!xex_addr || xex_length != 20856832 ||
      input_sha(xex_addr, xex_length) != kExpectedXexSha256) {
    REXLOG_ERROR("Horizon XEX module loader accepts only the verified UFC3 default.xex build");
    return false;
  }
  REXLOG_INFO("Original SDK XexModule input SHA256: PASS ({} bytes)", xex_length);
''' + anchor, 1)
# SharedCode aliases cannot be made read-only. Keep this explicit and leave
# data RW rather than silently treating the SDK's ignored Protect failure as success.
anchor = '        heap->Protect(address, size, memory::kMemoryProtectRead);'
text = text.replace(anchor, '        REXLOG_WARN("Horizon XEX section remains RW; read-only protection unavailable at {:08X}", address);', 1)
anchor = '        heap->Protect(address, size, memory::kMemoryProtectRead | memory::kMemoryProtectWrite);'
text = text.replace(anchor, '        if (!heap->Protect(address, size, memory::kMemoryProtectRead | memory::kMemoryProtectWrite)) return false;', 1)
# Imports are parsed by the SDK but must remain honestly unbound until the
# full kernel module export tables are integrated. No garbage variable pointers.
anchor = '''            *record_slot = 0xD000BEEF | (kernel_export->ordinal & 0xFFF) << 16;'''
if text.count(anchor) != 1: raise SystemExit('Unexpected unresolved variable import policy')
text = text.replace(anchor, '            // Leave the original import record intact; do not invent a variable address.', 1)
(root / 'sdk-overlay-src/xex_module_switch.cpp').write_text(text, encoding='utf-8')

source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/user_module.cpp'
text = source.read_text(encoding='utf-8')
begin = text.index('  } else if (module_format_ == kModuleFormatElf) {', text.index('X_STATUS UserModule::LoadFromMemory('))
end = text.index('\n  return X_STATUS_UNSUCCESSFUL;', begin)
text = text[:begin] + '''  } else if (module_format_ == kModuleFormatElf) {
    REXSYS_ERROR("ELF user modules are not supported by the Horizon loader");
    return X_STATUS_NOT_IMPLEMENTED;
  }
''' + text[end:]
text = text.replace('''UserModule::~UserModule() {
  Unload();
}''', '''UserModule::~UserModule() {
  Unload();
  delete processor_module_;
  processor_module_ = nullptr;
  memory()->SystemHeapFree(guest_xex_header_);
  guest_xex_header_ = 0;
}''', 1)
anchor = '    // Read entire file into memory.\n'
text = text.replace(anchor, '''    auto close_file = [](rex::filesystem::File* value) { if (value) value->Destroy(); };
    std::unique_ptr<rex::filesystem::File, decltype(close_file)> owned_file(file, close_file);
''' + anchor, 1)
text = text.replace('    // Close the file.\n    file->Destroy();', '    // owned_file closes on every success and failure path.', 1)
anchor = '  guest_xex_header_ = memory()->SystemHeapAlloc(header->header_size);'
text = text.replace(anchor, anchor + '\n  if (!guest_xex_header_) return X_STATUS_NO_MEMORY;', 1)
(root / 'sdk-overlay-src/user_module_switch.cpp').write_text(text, encoding='utf-8')

# KernelState metadata loading uses this genuine SDK cvar. Split its definition
# from xam_user until the whole XAM user service is linked; do not register
# service exports or claim XAM support merely to obtain the setting.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xam/xam_user.cpp'
text = source.read_text(encoding='utf-8')
notice = text[:text.index('*/') + 2]
definitions = [line for line in text.splitlines() if line.startswith('REXCVAR_DEFINE_UINT32(user_language,')]
if len(definitions) != 1: raise SystemExit('Unexpected SDK language setting')
(root / 'sdk-overlay-src/kernel_settings_switch.cpp').write_text(
    notice + '\n#include <rex/cvar.h>\n' + definitions[0].replace('user_language, 1,','user_language, 9,') + '\n', encoding='utf-8')

# Select the Portuguese text resources already present in the original DAT.
info_source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xam/xam_info.cpp'
info = info_source.read_text(encoding='utf-8')
info = info.replace('#include <rex/types.h>', '#include <rex/types.h>\n#include <rex/system/flags.h>', 1)
begin = info.index('u32 XGetLanguage_entry() {')
end = info.index('\nu32 XamGetCurrentTitleId_entry()', begin)
info = info[:begin] + """u32 XGetLanguage_entry() {
  const uint32_t language = REXCVAR_GET(user_language);
  return language >= 1 && language <= 12 ? language : uint32_t(XLanguage::kEnglish);
}
""" + info[end:]
info_target = root / 'sdk-overlay-src/xam_info_switch.cpp'
if not info_target.exists() or info_target.read_text(encoding='utf-8') != info:
    info_target.write_text(info, encoding='utf-8')

# Original kernel module/export tables. Only the video-variable initializer is
# split out; no video command handlers or dummy graphics backend are selected.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_module.cpp'
text = source.read_text(encoding='utf-8')
text = text.replace('#include "../export_table_pre.inc"', '#include "' + (source.parent.parent / 'export_table_pre.inc').as_posix() + '"')
text = text.replace('#include "../export_table_post.inc"', '#include "' + (source.parent.parent / 'export_table_post.inc').as_posix() + '"')
text = text.replace('#include "export_table.inc"', '#include "' + (source.parent / 'export_table.inc').as_posix() + '"')
(root / 'sdk-overlay-src/xboxkrnl_module_switch.cpp').write_text(text, encoding='utf-8')
source = source.parent / 'xboxkrnl_video.cpp'
text = source.read_text(encoding='utf-8')
notice = text[:text.index('*/') + 2]
begin = text.index('void RegisterVideoExports(')
end = text.index('\n}  // namespace rex::kernel::xboxkrnl', begin)
text = notice + '''
#include <rex/system/kernel_state.h>
#include <rex/system/export_resolver.h>
#include <rex/kernel/xboxkrnl/rtl.h>
namespace rex::kernel::xboxkrnl {
using namespace rex::system;
''' + text[begin:end] + '\n}\n'
(root / 'sdk-overlay-src/video_variables_switch.cpp').write_text(text, encoding='utf-8')

# Dynamic lookups must obey the same implementation allowlist as static title
# bindings. The SDK registry also contains STUBs and unrelated linked services.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/kernel_module.cpp'
text = source.read_text(encoding='utf-8')
anchor = '  if (export_entry->type == rex::runtime::Export::Type::kVariable) {'
text = text.replace(anchor, '''  if (!export_entry->is_implemented() ||
      (export_entry->tags & rex::runtime::ExportTag::kStub)) return 0;
''' + anchor, 1)
(root / 'sdk-overlay-src/kernel_module_switch.cpp').write_text(text, encoding='utf-8')

text = (root / 'sdk-overlay-src/xevent_switch.cpp').read_text(encoding='utf-8')
text = 'namespace rex::thread { class Event; unsigned ExchangeEventState(Event*, unsigned); }\n' + text
begin = text.index('  if (out_state) {', text.index('void XEvent::Query('))
end = text.index('\n}\n', begin)
text = text[:begin] + '  if (out_state) *out_state = rex::thread::ExchangeEventState(event_.get(), 3);' + text[end:]
for call, action in [('Set', 0), ('Pulse', 2), ('Reset', 1)]:
    anchor = f'  event_->{call}();\n  return 1;'
    if text.count(anchor) != 1: raise SystemExit('Unexpected XEvent state exchange')
    text = text.replace(anchor, f'  return rex::thread::ExchangeEventState(event_.get(), {action});', 1)
begin = text.index('void XEvent::InitializeNative(')
end = text.index('\n}', begin)
text = text[:end] + '''
  // Keep the exact guest address for subsequent pointer-based kernel calls.
  // The storage is owned by the caller, unlike CreateNative allocations.
  SetNativePointer(memory()->HostToGuestVirtual(native_ptr), true);''' + text[end:]
(root / 'sdk-overlay-src/xevent_imports_switch.cpp').write_text(text, encoding='utf-8')

# One warning summarizes the known RO limitation, instead of one per page.
path = root / 'sdk-overlay-src/xex_module_switch.cpp'
text = path.read_text(encoding='utf-8')
text = text.replace('  // Setup memory protection.\n', '  // Setup memory protection.\n  uint32_t unprotected_pages = 0;\n', 1)
anchor = '        REXLOG_WARN("Horizon XEX section remains RW; read-only protection unavailable at {:08X}", address);'
if text.count(anchor) != 1: raise SystemExit('Unexpected XEX RO warning')
text = text.replace(anchor, '        unprotected_pages += desc.page_count;', 1)
text = text.replace('  // Populate binary introspection data', '''  if (unprotected_pages) REXLOG_WARN("Horizon XEX RO protection unavailable; {} pages remain RW", unprotected_pages);
  // Populate binary introspection data''', 1)
path.write_text(text, encoding='utf-8')

# C++20 char8_t literals are not std::string_view. This path prefix is ASCII
# and the SDK UTF-8 helper takes ordinary char bytes.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_ob.cpp'
text = source.read_text(encoding='utf-8')
if text.count('u8"') != 1: raise SystemExit('Unexpected SDK object path literal')
text = text.replace('u8"', '"', 1)
text = text.replace('#include <rex/types.h>', '#include <rex/types.h>\n#include <rex/thread/mutex.h>', 1)
anchor = 'using namespace rex::system;'
assert text.count(anchor) == 1
text = text.replace(anchor, anchor + '''
object_ref<XObject> LookupRegisteredDispatcherObject(uint32_t address);
static bool WritableObjectOutput(mapped_u32 output) {
  const uint32_t address = output.guest_address();
  if (!address || (address & 3) || address > UINT32_MAX - 3) return false;
  auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
  return heap && heap->QueryRangeAccess(address, address + 3) == memory::PageAccess::kReadWrite;
}
''', 1)
begin = text.index('u32 ObOpenObjectByPointer_entry(')
end = text.index('\nu32 ObLookupThreadByThreadId_entry(', begin)
text = text[:begin] + '''u32 ObOpenObjectByPointer_entry(mapped_void object_ptr, mapped_u32 out_handle_ptr) {
  if (!WritableObjectOutput(out_handle_ptr)) return X_STATUS_INVALID_PARAMETER;
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  auto object = LookupRegisteredDispatcherObject(object_ptr.guest_address());
  if (!object || object->handles().empty()) return X_STATUS_INVALID_HANDLE;
  const auto handle = object->handle();
  const auto result = REX_KERNEL_OBJECTS()->RetainHandle(handle);
  if (result == X_STATUS_SUCCESS) *out_handle_ptr = handle;
  return result;
}
''' + text[end:]
begin = text.index('u32 ObLookupThreadByThreadId_entry(')
end = text.index('\nu32 ObReferenceObjectByHandle_entry(', begin)
text = text[:begin] + '''u32 ObLookupThreadByThreadId_entry(u32 thread_id, mapped_u32 out_object_ptr) {
  if (!WritableObjectOutput(out_object_ptr)) return X_STATUS_INVALID_PARAMETER;
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  auto thread = REX_KERNEL_STATE()->GetThreadByID(thread_id);
  if (!thread || thread->handles().empty()) return X_STATUS_NOT_FOUND;
  const auto result = REX_KERNEL_OBJECTS()->RetainHandle(thread->handle());
  if (result == X_STATUS_SUCCESS) *out_object_ptr = thread->guest_object();
  return result;
}
''' + text[end:]
anchor = 'u32 ObReferenceObjectByHandle_entry('
begin = text.index(anchor)
text = text[:begin] + '''// Read a registered dispatcher object without lazily constructing a new one.
object_ref<XObject> LookupRegisteredDispatcherObject(uint32_t address) {
  if (!address || (address & 3) || address > UINT32_MAX - sizeof(X_DISPATCH_HEADER) + 1)
    return {};
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  auto* guest_memory = REX_KERNEL_MEMORY();
  auto* heap = guest_memory->LookupHeap(address);
  if (!heap || heap->QueryRangeAccess(address, address + sizeof(X_DISPATCH_HEADER) - 1) ==
                   memory::PageAccess::kNoAccess)
    return {};
  const auto* header = guest_memory->TranslateVirtual<const X_DISPATCH_HEADER*>(address);
  if (header->wait_list_flink != kXObjSignature) return {};
  auto object = REX_KERNEL_OBJECTS()->LookupObject<XObject>(header->wait_list_blink);
  if (!object || object->guest_object() != address) return {};
  return object;
}

''' + text[begin:]
begin = text.index(anchor)
end = text.index('\nu32 ObReferenceObjectByName_entry(', begin)
section = text[begin:end]
section = section.replace('  object_ref<XObject> object;', '''  if (!out_object_ptr) return X_STATUS_INVALID_PARAMETER;
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  object_ref<XObject> object;''', 1)
section = section.replace('  uint32_t native_ptr = object->guest_object();', '''  uint32_t native_ptr = object->guest_object();
  if (!native_ptr) return X_STATUS_INVALID_HANDLE;''', 1)
section = section.replace('if (expected_type && object_type_ptr != expected_type)', 'if (object_type_ptr != expected_type)', 1)
section = section.replace('''  if (out_object_ptr.guest_address()) {
    *out_object_ptr = native_ptr;
  }''', '  *out_object_ptr = native_ptr;', 1)
text = text[:begin] + section + text[end:]
begin = text.index('u32 ObDereferenceObject_entry(')
end = text.index('\n}', begin) + 2
text = text[:begin] + '''u32 ObDereferenceObject_entry(u32 native_ptr) {
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  if (auto object = LookupRegisteredDispatcherObject(native_ptr)) object->ReleaseHandle();
  return 0;
}''' + text[end:]
text = text.replace('#include <rex/types.h>', '#include <rex/types.h>\n#include <rex/system/xnotifylistener.h>', 1)
anchor = '  auto result = REX_KERNEL_OBJECTS()->ReleaseHandle(handle);'
assert text.count(anchor) == 1
text = text.replace(anchor, '''  auto lock = rex::thread::global_critical_region::AcquireDirect();
  auto listener = REX_KERNEL_OBJECTS()->LookupObject<XNotifyListener>(handle);
  auto result = REX_KERNEL_OBJECTS()->ReleaseHandle(handle);
  if (result == X_STATUS_SUCCESS && listener && listener->handles().empty())
    REX_KERNEL_STATE()->UnregisterNotifyListener(listener.get());''', 1)
(root / 'sdk-overlay-src/xboxkrnl_ob_switch.cpp').write_text(text, encoding='utf-8')

# Kernel XFile reads translate VFS EOF into the Xbox status and update explicit
# offset zero correctly. Directory retries must not lose the current entry.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/xfile.cpp'
text = source.read_text(encoding='utf-8')
anchor = '''          if (XSUCCEEDED(result)) {
            if (buffer_physical_heap) {'''
if text.count(anchor) != 1: raise SystemExit('Unexpected XFile read completion')
text = text.replace(anchor, '''          if (XSUCCEEDED(result) && bytes_read == 0) result = X_STATUS_END_OF_FILE;
          if (XSUCCEEDED(result)) {
            if (buffer_physical_heap) {''', 1)
anchor = '''            if (byte_offset) {
              position_ = byte_offset;
            }
            position_ += bytes_read;'''
if text.count(anchor) != 1: raise SystemExit('Unexpected XFile read position')
text = text.replace(anchor, '            position_ = byte_offset + bytes_read;', 1)
anchor = '    position_ += bytes_written;'
assert text.count(anchor)==1
text = text.replace(anchor,'    position_ = byte_offset + bytes_written;',1)
anchor = '  rex::filesystem::Entry* entry = nullptr;'
text = text.replace(anchor, '  const auto previous_index = find_index_;\n' + anchor, 1)
text = text.replace('''    assert_always("Buffer overflow?");
    return X_STATUS_NO_SUCH_FILE;''', '''    find_index_ = previous_index;
    return X_STATUS_BUFFER_OVERFLOW;''', 1)
(root / 'sdk-overlay-src/xfile_switch.cpp').write_text(text, encoding='utf-8')

source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_io.cpp'
text = source.read_text(encoding='utf-8')
text = text.replace('#include <rex/types.h>', '#include <rex/types.h>\nnamespace ufc3::nx { rex::X_STATUS FlushGuestStorageFile(uint32_t); }',1)
begin = text.index('u32 NtWriteFile_entry(')
text = text[:begin] + '''static bool GuestFileIoRange(uint32_t address,uint32_t bytes,bool write) {
  if(!address||!bytes||uint64_t(address)+bytes>0x100000000ull)return false;
  auto* memory=REX_KERNEL_MEMORY();auto* heap=memory->LookupHeap(address);
  if(!heap||memory->LookupHeap(address+bytes-1)!=heap)return false;
  const auto want=write?memory::PageAccess::kReadWrite:memory::PageAccess::kReadOnly;
  return (uint32_t(heap->QueryRangeAccess(address,address+bytes-1))&uint32_t(want))==uint32_t(want);
}

''' + text[begin:]
begin = text.index('u32 NtWriteFile_entry(')
at = text.index('  X_STATUS result = X_STATUS_SUCCESS;',begin)
text = text[:at] + '''  if((buffer_length&&!GuestFileIoRange(buffer.guest_address(),buffer_length,false)) ||
     (io_status_block&&!GuestFileIoRange(io_status_block.guest_address(),sizeof(X_IO_STATUS_BLOCK),true)) ||
     (byte_offset_ptr&&!GuestFileIoRange(byte_offset_ptr.guest_address(),8,false)))return X_STATUS_INVALID_PARAMETER;
''' + text[at:]
begin = text.index('u32 NtFlushBuffersFile_entry(')
end = text.index('// https://docs.microsoft.com/en-us/windows/win32/devnotes/ntopensymboliclinkobject',begin)
text = text[:begin] + '''u32 NtFlushBuffersFile_entry(u32 file_handle,ppc_ptr_t<X_IO_STATUS_BLOCK> io_status_block_ptr) {
  if(io_status_block_ptr&&!GuestFileIoRange(io_status_block_ptr.guest_address(),sizeof(X_IO_STATUS_BLOCK),true))return X_STATUS_INVALID_PARAMETER;
  const auto result=ufc3::nx::FlushGuestStorageFile(file_handle);
  if(io_status_block_ptr){io_status_block_ptr->status=result;io_status_block_ptr->information=0;}
  return result;
}

''' + text[end:]
text = text.replace('  if (!object_attrs) {', '  if (!object_attrs || !handle_out || !object_attrs->name_ptr) {', 1)
anchor = '''    assert_not_null(root_file);
    assert_true(root_file->type() == XObject::Type::File);

    root_entry = root_file->entry();'''
if text.count(anchor) != 1: raise SystemExit('Unexpected file root lookup')
text = text.replace(anchor, '''    if (!root_file) {
      if (io_status_block) { io_status_block->status = X_STATUS_INVALID_HANDLE; io_status_block->information = 0; }
      *handle_out = X_INVALID_HANDLE_VALUE;
      return X_STATUS_INVALID_HANDLE;
    }
    root_entry = root_file->entry();''', 1)
text = text.replace('  rex::filesystem::FileAction file_action;', '  rex::filesystem::FileAction file_action = rex::filesystem::FileAction::kDoesNotExist;', 1)
begin = text.index('u32 NtQueryFullAttributesFile_entry(')
end = text.index('\nu32 NtQueryDirectoryFile_entry(', begin)
section = text[begin:end]
section = section.replace('  auto object_name =', '  if (!obj_attribs || !obj_attribs->name_ptr || !file_info) return X_STATUS_INVALID_PARAMETER;\n  auto object_name =', 1)
section = section.replace('''    assert_not_null(root_file);
    assert_true(root_file->type() == XObject::Type::File);
    assert_always();''', '    if (!root_file) return X_STATUS_INVALID_HANDLE;', 1)
section = section.replace('  // Resolve the file using the virtual file system.', '''  if (root_file) target_path = rex::string::utf8_join_guest_paths(root_file->entry()->absolute_path(), target_path);
  // Resolve the file using the virtual file system.''', 1)
section = section.replace('    // Found.', '    entry->update();\n    // Found.', 1)
text = text[:begin] + section + text[end:]
begin = text.index('u32 NtQueryDirectoryFile_entry(')
end = text.index('\nu32 NtFlushBuffersFile_entry(', begin)
section = text[begin:end]
section = section.replace('  if (length < 72) {', '''  if (event_handle || apc_routine || apc_context) return X_STATUS_NOT_IMPLEMENTED;
  if (!file_info_ptr) return X_STATUS_INVALID_PARAMETER;
  if (length < 72) {''', 1)
section = section.replace('    // X_FILE_DIRECTORY_INFORMATION dir_info = {0};', '    std::memset(file_info_ptr.host_address(), 0, length);', 1)
section = section.replace('      info = length;', '      info = offsetof(X_FILE_DIRECTORY_INFORMATION, file_name) + uint32_t(file_info_ptr->file_name_length);', 1)
section = section.replace('    result = X_STATUS_NO_SUCH_FILE;', '    result = X_STATUS_INVALID_HANDLE;', 1)
text = text[:begin] + section + text[end:]
begin = text.index('u32 FscSetCacheElementCount_entry(')
end = text.index('\nu32 NtDeviceIoControlFile_entry(', begin)
text = text[:begin] + '''u32 FscSetCacheElementCount_entry(u32 cache_selector, u32 count) {
  // The Horizon VFS reads through the SD service and has no Xbox filesystem
  // cache to resize. Let the title's optional-cache fallback handle this.
  REXKRNL_INFO("FscSetCacheElementCount: selector={} pages={}; SD backend uses direct positional reads",
               uint32_t(cache_selector), uint32_t(count));
  return X_STATUS_NOT_SUPPORTED;
}
''' + text[end:]
(root / 'sdk-overlay-src/xboxkrnl_io_switch.cpp').write_text(text, encoding='utf-8')

# Keep unsupported information classes explicit instead of returning success
# with an empty result. Mutating file metadata is not part of this stage.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_io_info.cpp'
text = source.read_text(encoding='utf-8')
begin = text.index('u32 NtQueryInformationFile_entry(')
end = text.index('\nuint32_t GetSetFileInfoMinimumLength(', begin)
section = text[begin:end]
anchor = '  uint32_t minimum_length = GetQueryFileInfoMinimumLength(info_class);'
section = section.replace(anchor, '''  if (!info_ptr) return X_STATUS_INVALID_PARAMETER;
  if (info_class != XFilePositionInformation && info_class != XFileNetworkOpenInformation &&
      info_class != XFileInternalInformation && info_class != XFileAlignmentInformation)
    return X_STATUS_INVALID_INFO_CLASS;
''' + anchor, 1)
text = text[:begin] + section + text[end:]
begin = text.index('u32 NtSetInformationFile_entry(')
end = text.index('\nuint32_t GetQueryVolumeInfoMinimumLength(', begin)
section = text[begin:end]
anchor = '  uint32_t minimum_length = GetSetFileInfoMinimumLength(info_class);'
section = section.replace(anchor, '''  if (!info_ptr) return X_STATUS_INVALID_PARAMETER;
  if (info_class != XFilePositionInformation && info_class != XFileCompletionInformation &&
      info_class != XFileEndOfFileInformation)
    return X_STATUS_INVALID_INFO_CLASS;
''' + anchor, 1)
section = section.replace('''      assert_always();
      out_length = 0;''', '''      result = X_STATUS_INVALID_INFO_CLASS;
      out_length = 0;''', 1)
text = text[:begin] + section + text[end:]
(root / 'sdk-overlay-src/xboxkrnl_io_info_switch.cpp').write_text(text, encoding='utf-8')

# Native Read returns false only for a real failure; EOF is a successful read
# of zero bytes. Preserve that distinction above the platform backend.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/filesystem/devices/host_path_file.cpp'
text = source.read_text(encoding='utf-8')
begin = text.index('X_STATUS HostPathFile::ReadSync(')
end = text.index('\nX_STATUS HostPathFile::WriteSync(', begin)
part = text[begin:end].replace('return X_STATUS_END_OF_FILE;', 'return X_STATUS_UNSUCCESSFUL;')
text = text[:begin] + part + text[end:]
(root / 'sdk-overlay-src/host_path_file_switch.cpp').write_text(text, encoding='utf-8')

# Debug startup policy applies to every compiled SDK hook, raw hook and STUB.
# Generated game functions keep their original implementations and ABI.
source = sdk / 'include/rex/hook.h'
text = source.read_text(encoding='utf-8') + r'''
#if defined(UFC3_STARTUP_PROBE)
#include "startup_gate.h"
#undef REX_HOOK
#define REX_HOOK(name, function) \
  extern "C" REX_FUNC(name) { \
    ufc3::nx::RequireSupportedGuestImport(#name, ctx); \
    rex::ppc::HostToGuestFunction<function>(ctx, base); \
  }
#undef REX_HOOK_RAW
#define REX_HOOK_RAW(name) \
  static REX_FUNC(ufc3_raw_##name); \
  extern "C" REX_FUNC(name) { \
    ufc3::nx::RequireSupportedGuestImport(#name, ctx); \
    ufc3_raw_##name(ctx, base); \
  } \
  static rex::ppc::detail::PPCFuncRegistrar ufc3_raw_reg_##name(#name, &name); \
  static REX_FUNC(ufc3_raw_##name)
#undef REX_STUB
#define REX_STUB(name) \
  extern "C" REX_FUNC(name) { ufc3::nx::UnsupportedGuestImport(#name, ctx); }
#undef REX_STUB_LOG
#define REX_STUB_LOG(name, message) REX_STUB(name)
#undef REX_STUB_RETURN
#define REX_STUB_RETURN(name, value) REX_STUB(name)
#endif
'''
target = root / 'sdk-overlay/rex/hook.h'
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(text, encoding='utf-8')

# The SDK XConfig reader also needs the original country setting definition.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xam/xam_locale.cpp'
text = source.read_text(encoding='utf-8')
definitions = [line for line in text.splitlines() if line.startswith('REXCVAR_DEFINE_UINT32(user_country,')]
if len(definitions) != 1: raise SystemExit('Unexpected SDK country setting')
target = root / 'sdk-overlay-src/kernel_settings_switch.cpp'
target.write_text(target.read_text(encoding='utf-8') + definitions[0] + '\n', encoding='utf-8')

# A missing indirect target must retain its caller context in the startup log.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/function_dispatcher.cpp'
text = source.read_text(encoding='utf-8')
text = text.replace('#include <rex/logging.h>', '#include <rex/logging.h>\n#include <switch.h>', 1)
text = text.replace('static void InvalidFunctionTrap(', 'void InvalidFunctionTrap(', 1)
anchor = '''  REX_FATAL("Call to invalid or unregistered function at guest address 0x{:08X}",
            ctx.last_indirect_target);'''
if text.count(anchor) != 1: raise SystemExit('Unexpected invalid-function trap')
text = text.replace(anchor, '''  REXLOG_ERROR("UFC3 startup stopped: unregistered guest target {:08X} (LR={:08X}, r1={:08X}, r3={:08X})",
               ctx.last_indirect_target, uint32_t(ctx.lr), ctx.r1.u32, ctx.r3.u32);
  rex::FlushLogging();
  svcExitProcess();
  __builtin_unreachable();''', 1)
from prepare_switch_dpc import patch_dpc_dispatcher, patch_dpc_threading
text = patch_dpc_dispatcher(text)
(root / 'sdk-overlay-src/function_dispatcher_startup.cpp').write_text(text, encoding='utf-8')

# Resolve names through the real ordinal table and the existing support gate.
# Serialize the shared thunk cache used by concurrent guest lookups.
target = root / 'sdk-overlay-src/kernel_module_switch.cpp'
text = target.read_text(encoding='utf-8')
text = text.replace('#include <rex/thread/mutex.h>', '#include <rex/thread/mutex.h>\n#include <rex/system/xthread.h>\n#include <rex/system/thread_state.h>', 1)
text = text.replace('  OnLoad();', '  memory_->TranslateVirtual<X_LDR_DATA_TABLE_ENTRY*>(hmodule_ptr_)->load_count = 0;\n  OnLoad();', 1)
anchor = 'uint32_t KernelModule::GetProcAddressByOrdinal(uint16_t ordinal, uint32_t caller_address) {'
text = text.replace(anchor, anchor + '\n  auto lookup_lock = rex::thread::global_critical_region::AcquireDirect();', 1)
begin = text.index('uint32_t KernelModule::GetProcAddressByName(')
end = text.index('\nvoid KernelModule::InvalidateThunkCacheInRange(', begin)
text = text[:begin] + '''uint32_t KernelModule::GetProcAddressByName(const std::string_view name) {
  auto lookup_lock = rex::thread::global_critical_region::AcquireDirect();
  uint32_t caller_address = 0;
  auto* thread = XThread::GetCurrentThread();
  if (thread && thread->thread_state() && thread->thread_state()->context())
    caller_address = uint32_t(thread->thread_state()->context()->lr);
  for (const auto& table : export_resolver_->tables()) {
    if (table.module_name() != name_) continue;
    for (auto* entry : table.exports_by_name())
      if (entry && name == entry->name)
        return GetProcAddressByOrdinal(entry->ordinal, caller_address);
  }
  return 0;
}
''' + text[end:]
target.write_text(text, encoding='utf-8')

# This stage can acquire the already resident kernel modules, not load a new
# guest DLL or unload running guest code. Handles refer to the real SDK LDR
# objects. Kernel module references are balanced while the modules stay pinned.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_modules.cpp'
text = source.read_text(encoding='utf-8')
text = text.replace('#include <rex/system/kernel_state.h>', '#include <rex/system/kernel_state.h>\n#include <rex/system/kernel_module.h>', 1)
text = text.replace('#include <rex/system/kernel_module.h>',
                    '#include <rex/system/kernel_module.h>\n#include <rex/system/function_dispatcher.h>', 1)
anchor = 'using namespace rex::system;'
text = text.replace(anchor, anchor + '''
static object_ref<XModule> FindNativeModule(mapped_void hmodule) {
  if (!hmodule) return nullptr;
  for (const auto* name : {"xam.xex", "xboxkrnl.exe"}) {
    auto module = REX_KERNEL_STATE()->GetModule(name);
    if (module && module->hmodule_ptr() == hmodule.guest_address()) return module;
  }
  auto executable = REX_KERNEL_STATE()->GetExecutableModule();
  if (executable && executable->hmodule_ptr() == hmodule.guest_address())
    return retain_object(static_cast<XModule*>(executable.get()));
  return nullptr;
}
''', 1)
begin = text.index('u32 XexLoadImage_entry(')
end = text.index('\nu32 XexGetProcedureAddress_entry(', begin)
text = text[:begin] + '''u32 XexLoadImage_entry(mapped_string module_name, u32 module_flags, u32 min_version,
                       mapped_u32 hmodule_ptr) {
  if (!hmodule_ptr) return X_STATUS_INVALID_PARAMETER;
  *hmodule_ptr = 0;
  if (!module_name) return X_STATUS_INVALID_PARAMETER;
  if ((module_flags & ~9u) || min_version) return X_STATUS_NOT_IMPLEMENTED;
  auto lock = rex::thread::global_critical_region::AcquireDirect();
  if (!REX_KERNEL_STATE()->IsKernelModule(module_name.value())) {
    REXKRNL_WARN("Horizon XexLoadImage: new guest DLL loading unavailable for '{}'", module_name.value());
    return X_STATUS_NOT_IMPLEMENTED;
  }
  auto module = REX_KERNEL_STATE()->GetKernelModule(module_name.value());
  if (!module || module->module_type() != XModule::ModuleType::kKernelModule) {
    REXKRNL_WARN("Horizon XexLoadImage: new guest DLL loading unavailable for '{}'", module_name.value());
    return X_STATUS_NOT_IMPLEMENTED;
  }
  auto* ldr = REX_KERNEL_MEMORY()->TranslateVirtual<X_LDR_DATA_TABLE_ENTRY*>(module->hmodule_ptr());
  const uint16_t count = ldr->load_count;
  if (count == 0xFFFF) return X_STATUS_INSUFFICIENT_RESOURCES;
  ldr->load_count = count + 1;
  *hmodule_ptr = module->hmodule_ptr();
  return X_STATUS_SUCCESS;
}

u32 XexUnloadImage_entry(mapped_void hmodule) {
  auto lock = rex::thread::global_critical_region::AcquireDirect();
  auto module = FindNativeModule(hmodule);
  if (!module) return X_STATUS_INVALID_HANDLE;
  if (module->module_type() != XModule::ModuleType::kKernelModule)
    return X_STATUS_NOT_IMPLEMENTED;
  auto* ldr = REX_KERNEL_MEMORY()->TranslateVirtual<X_LDR_DATA_TABLE_ENTRY*>(module->hmodule_ptr());
  const uint16_t count = ldr->load_count;
  if (count) ldr->load_count = count - 1;
  // The HLE kernel module stays resident even when no explicit references remain.
  return X_STATUS_SUCCESS;
}
''' + text[end:]
begin = text.index('u32 XexGetProcedureAddress_entry(')
end = text.index('\nvoid ExRegisterTitleTerminateNotification_entry(', begin)
section = text[begin:end]
section = section.replace('  // May be entry point?\n  assert_not_zero(ordinal);', '''  if (!out_function_ptr) return X_STATUS_INVALID_PARAMETER;
  *out_function_ptr = 0;
  if (!ordinal) return X_STATUS_INVALID_PARAMETER;''', 1)
section = section.replace('module = XModule::GetFromHModule(REX_KERNEL_STATE(), hmodule);', 'module = FindNativeModule(hmodule);', 1)
section = section.replace('  bool is_string_name =', '''#if defined(UFC3_STARTUP_PROBE)
  REXKRNL_INFO("UFC3 dynamic lookup begin: hmodule={:08X} ordinal/name={:08X} guest_lr={:08X}",
               hmodule.guest_address(), uint32_t(ordinal), caller_address);
  rex::FlushLogging();
#endif
  bool is_string_name =''', 1)
section = section.replace('  return result;', '''#if defined(UFC3_STARTUP_PROBE)
  REXKRNL_INFO("UFC3 dynamic lookup end: ordinal/name={:08X} status={:08X} address={:08X}",
               uint32_t(ordinal), uint32_t(result), uint32_t(*out_function_ptr));
  rex::FlushLogging();
#endif
  return result;''', 1)
text = text[:begin] + section + text[end:]
begin = text.index('void ExRegisterTitleTerminateNotification_entry(')
end = text.index('\nu32 XexLoadImageHeaders_entry(', begin)
text = text[:begin] + '''void ExRegisterTitleTerminateNotification_entry(ppc_ptr_t<X_EX_TITLE_TERMINATE_REGISTRATION> reg,
                                                u32 create) {
  constexpr uint32_t record_size = sizeof(X_EX_TITLE_TERMINATE_REGISTRATION);
  const uint32_t address = reg.guest_address();
  auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
  if (!reg || (address & 3) || address > UINT32_MAX - (record_size - 1) || !heap ||
      heap->QueryRangeAccess(address, address + record_size - 1) == memory::PageAccess::kNoAccess) {
    REXKRNL_WARN("Title termination notification has invalid registration {:08X}", address);
    return;
  }
  const uint32_t routine = reg->notification_routine;
  if (!routine || (routine & 3) ||
      (create && !REX_KERNEL_STATE()->function_dispatcher()->GetFunction(routine))) {
    REXKRNL_WARN("Title termination notification has invalid guest callback {:08X}", routine);
    return;
  }
  if (create) {
    REX_KERNEL_STATE()->RegisterTitleTerminateNotification(routine, reg->priority);
    REXKRNL_INFO("Title termination notification registered: callback={:08X} priority={:08X}",
                 routine, uint32_t(reg->priority));
  } else {
    REX_KERNEL_STATE()->RemoveTitleTerminateNotification(routine);
    REXKRNL_INFO("Title termination notification removed: callback={:08X}", routine);
  }
}
''' + text[end:]
(root / 'sdk-overlay-src/xboxkrnl_modules_switch.cpp').write_text(text, encoding='utf-8')

# Keep NT calendar conversion in 100 ns/day units. Converting through the
# host's nanosecond system_clock overflows at valid NT dates such as 1601
# and 2400. Preserve the upstream layout, exports and other RTL functions.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_rtl.cpp'
text = source.read_text(encoding='utf-8')
begin = text.index('void RtlTimeToTimeFields_entry(')
end = text.index('\nstatic uint32_t crc32_table', begin)
text = text[:begin] + '''void RtlTimeToTimeFields_entry(mapped_u64 time_ptr, ppc_ptr_t<X_TIME_FIELDS> fields) {
  constexpr uint64_t ticks_per_day = 864000000000ULL;
  const uint64_t ticks = time_ptr.value();
  const std::chrono::sys_days epoch{std::chrono::year{1601} / 1 / 1};
  const auto date = epoch + std::chrono::days{static_cast<int64_t>(ticks / ticks_per_day)};
  const std::chrono::year_month_day ymd{date};
  uint64_t remainder = ticks % ticks_per_day;
  fields->year = static_cast<int>(ymd.year());
  fields->month = static_cast<unsigned>(ymd.month());
  fields->day = static_cast<unsigned>(ymd.day());
  fields->weekday = std::chrono::weekday{date}.c_encoding();
  fields->hour = remainder / 36000000000ULL;
  remainder %= 36000000000ULL;
  fields->minute = remainder / 600000000ULL;
  remainder %= 600000000ULL;
  fields->second = remainder / 10000000ULL;
  fields->milliseconds = (remainder % 10000000ULL) / 10000ULL;
}

u32 RtlTimeFieldsToTime_entry(ppc_ptr_t<X_TIME_FIELDS> fields, mapped_u64 time_ptr) {
  const uint32_t year = fields->year, month = fields->month, day = fields->day;
  const uint32_t hour = fields->hour, minute = fields->minute, second = fields->second;
  const uint32_t ms = fields->milliseconds;
  if (year < 1601 || year > 32767 || month < 1 || month > 12 || day < 1 || day > 31 ||
      hour > 23 || minute > 59 || second > 59 || ms > 999) return 0;
  const std::chrono::year_month_day ymd{std::chrono::year{static_cast<int>(year)},
      std::chrono::month{month}, std::chrono::day{day}};
  if (!ymd.ok()) return 0;
  const std::chrono::sys_days epoch{std::chrono::year{1601} / 1 / 1};
  const uint64_t days = (std::chrono::sys_days{ymd} - epoch).count();
  // Even year 32767 fits unsigned 64-bit arithmetic here. Only nonnegative
  // signed NT absolute times are representable by the output LARGE_INTEGER.
  const uint64_t ticks = days * 864000000000ULL + uint64_t(hour) * 36000000000ULL +
      uint64_t(minute) * 600000000ULL + uint64_t(second) * 10000000ULL + uint64_t(ms) * 10000ULL;
  if (ticks > 0x7FFFFFFFFFFFFFFFULL) return 0;
  *time_ptr = ticks;
  return 1;
}
''' + text[end:]
# Counted strings borrow guest storage. Bound the scan before narrowing to
# USHORT, and count UTF-16 in bytes without decoding or modifying its payload.
# Contracts: Microsoft Learn RtlInitAnsiString / RtlInitUnicodeString (wdm.h).
begin = text.index('void RtlInitAnsiString_entry(')
end = text.index('\n// https://msdn.microsoft.com/en-us/library/ff561899', begin)
text = text[:begin] + '''void RtlInitAnsiString_entry(ppc_ptr_t<X_ANSI_STRING> destination, mapped_string source) {
  if (!source) { destination->reset(); return; }
  uint32_t length = 0;
  while (length < 0xFFFE && source[length] != 0) ++length;
  destination->length = static_cast<uint16_t>(length);
  destination->maximum_length = static_cast<uint16_t>(length + 1);
  destination->pointer = source.guest_address();
}
''' + text[end:]
begin = text.index('void RtlInitUnicodeString_entry(')
end = text.index('\n// https://msdn.microsoft.com/en-us/library/ff561903', begin)
text = text[:begin] + '''void RtlInitUnicodeString_entry(ppc_ptr_t<X_UNICODE_STRING> destination, mapped_wstring source) {
  if (!source) { destination->reset(); return; }
  const auto* units = source.as<const be<uint16_t>*>();
  uint32_t count = 0;
  while (count < 0x7FFE && uint16_t(units[count]) != 0) ++count;
  destination->length = static_cast<uint16_t>(count * 2);
  destination->maximum_length = static_cast<uint16_t>(count * 2 + 2);
  destination->pointer = source.guest_address();
}
''' + text[end:]
begin=text.index('u32 RtlCompareMemoryUlong_entry(')
end=text.index('// https://msdn.microsoft.com/en-us/library/ff552263',begin)
text=text[:begin]+'u32 RtlCompareMemoryUlong_entry(mapped_void source, u32 length, u32 pattern) {\n  if (source.guest_address()%4 || length%4) return 0;\n  const auto* words=source.as<const be<uint32_t>*>();\n  uint32_t matched=0;\n  while (matched<uint32_t(length)/4 && uint32_t(words[matched])==uint32_t(pattern)) ++matched;\n  return matched*4;\n}\n\n'+text[end:]
# Preserve the SDK's single-byte/BE-UTF16 conversion profile, with explicit
# no-access behavior for empty copies and rejection of null buffers used by
# nonempty copies. Optional written-count pointers remain optional.
for name,next_name in [('RtlMultiByteToUnicodeN','RtlUnicodeToMultiByteN'),('RtlUnicodeToMultiByteN','RtlImageNtHeader')]:
    begin=text.index('u32 '+name+'_entry(')
    end=text.index('u32 '+next_name+'_entry(',begin)
    section=text[begin:end]
    marker='  // TODO(benvanik):'
    at=section.index(marker)
    section=section[:at]+'''  if (copy_len && (!destination_ptr.guest_address() || !source_ptr.guest_address()))
    return X_STATUS_INVALID_PARAMETER;

'''+section[at:]
    text=text[:begin]+section+text[end:]
(root / 'sdk-overlay-src/xboxkrnl_rtl_switch.cpp').write_text(text, encoding='utf-8')

# Physical memory APIs retain the SDK parent/child heaps and real Horizon
# backing. Validate widths/ranges before entering the page allocator.
source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_memory.cpp'
text = source.read_text(encoding='utf-8')
text = text.replace('#include <cstring>', '#include <cstring>\n#include <algorithm>\n#include <cstdlib>\n#include <rex/thread/mutex.h>', 1)
begin = text.index('u32 MmAllocatePhysicalMemoryEx_entry(')
end = text.index('\nu32 MmAllocatePhysicalMemory_entry(', begin)
text = text[:begin] + '''u32 MmAllocatePhysicalMemoryEx_entry(u32 flags, u32 region_size, u32 protect_bits,
                                     u32 min_addr_range, u32 max_addr_range, u32 alignment) {
  const uint32_t bits = protect_bits;
  constexpr uint32_t supported = X_PAGE_READONLY | X_PAGE_READWRITE | X_PAGE_NOCACHE |
      X_PAGE_WRITECOMBINE | X_MEM_LARGE_PAGES | X_MEM_16MB_PAGES;
  const uint32_t access = bits & 0xFF;
  if (!region_size || (access != X_PAGE_READONLY && access != X_PAGE_READWRITE) ||
      (bits & ~supported) || ((bits & X_MEM_LARGE_PAGES) && (bits & X_MEM_16MB_PAGES)) ||
      ((bits & X_PAGE_NOCACHE) && (bits & X_PAGE_WRITECOMBINE)) ||
      (alignment && !rex::is_pow2(uint32_t(alignment))) || min_addr_range > max_addr_range)
    return 0;
  const uint32_t page = (bits & X_MEM_16MB_PAGES) ? 0x1000000 :
      ((bits & X_MEM_LARGE_PAGES) ? 0x10000 : 0x1000);
  const uint64_t size = (uint64_t(region_size) + page - 1) / page * page;
  const uint32_t align = std::max(page, uint32_t(alignment));
  auto* guest_memory = REX_KERNEL_MEMORY();
  auto* heap = static_cast<memory::PhysicalHeap*>(guest_memory->LookupHeapByType(true, page));
  const uint32_t heap_base = heap->heap_base();
  const uint32_t physical_offset = heap->GetPhysicalAddress(heap_base);
  const uint64_t low = std::max(uint64_t(min_addr_range), uint64_t(physical_offset));
  const uint64_t high = std::min(uint64_t(max_addr_range),
      uint64_t(physical_offset) + heap->heap_size() - 1);
  const uint64_t first = (low + align - 1) / align * align;
  if (low > high || !size || size > heap->heap_size() || first > high || size > high - first + 1)
    return 0;
  uint32_t address = 0;
  if (!heap->AllocRange(heap_base + uint32_t(low - physical_offset),
      heap_base + uint32_t(high - physical_offset), uint32_t(size), align,
      memory::kMemoryAllocationReserve | memory::kMemoryAllocationCommit,
      FromXdkProtectFlags(bits), true, &address)) return 0;
  const uint64_t physical = heap->GetPhysicalAddress(address);
  if (physical < low || physical + size - 1 > high || physical % align) {
    REXKRNL_ERROR("Physical allocation violated range/alignment: guest={:08X} physical={:08X} size={:X} align={:X} range={:X}-{:X}; releasing it",
        address, physical, size, align, low, high);
    if (!heap->Release(address)) std::abort();
    return 0;
  }
  if (region_size >= 0x100000)
    REXKRNL_INFO("MmAllocatePhysicalMemoryEx: flags={:X} request={:X} size={:X} protect={:X} align={:X} range={:X}-{:X} guest={:08X} physical={:08X}",
        uint32_t(flags), uint32_t(region_size), size, bits, align, low, high, address, physical);
  return address;
}
''' + text[end:]
begin = text.index('void MmFreePhysicalMemory_entry(')
end = text.index('\nvoid MmSetAddressProtect_entry(', begin)
text = text[:begin] + '''void MmFreePhysicalMemory_entry(u32 type, u32 base_address) {
  // Use the same recursive global lock as PhysicalHeap: validation and release
  // must remain atomic if two guest threads try to release the same region.
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  auto* heap = REX_KERNEL_MEMORY()->LookupHeap(base_address);
  memory::HeapAllocationInfo info{};
  if (!heap || heap->heap_type() != memory::HeapType::kGuestPhysical ||
      base_address < heap->heap_base() || base_address - heap->heap_base() >= heap->heap_size() ||
      !heap->QueryRegionInfo(base_address, &info) || !info.state || !info.allocation_size ||
      info.allocation_base != base_address) {
    REXKRNL_WARN("MmFreePhysicalMemory: ignoring invalid region base {:08X}", uint32_t(base_address));
    return;
  }
  if (!heap->Release(base_address)) {
    REXKRNL_ERROR("MmFreePhysicalMemory: release failed at {:08X}", uint32_t(base_address));
    std::abort();
  }
}

u32 MmQueryAddressProtect_entry(u32 base_address) {
  auto* heap = REX_KERNEL_MEMORY()->LookupHeap(base_address);
  uint32_t access = 0;
  if (!heap || base_address < heap->heap_base() || base_address - heap->heap_base() >= heap->heap_size() ||
      !heap->QueryProtect(base_address, &access)) return 0;
  return access ? ToXdkProtectFlags(access) : 0;
}
''' + text[end:]
begin = text.index('u32 MmQueryAllocationSize_entry(')
end = text.index('\n// https://code.google.com/', begin)
text = text[:begin] + '''u32 MmQueryAllocationSize_entry(mapped_void base_address) {
  const uint32_t address = base_address.guest_address();
  auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
  uint32_t size = 0;
  if (!heap || address < heap->heap_base() || address - heap->heap_base() >= heap->heap_size() ||
      !heap->QuerySize(address, &size)) return 0;
  return size;
}
''' + text[end:]
begin = text.index('u32 MmGetPhysicalAddress_entry(')
end = text.index('\nu32 MmMapIoSpace_entry(', begin)
text = text[:begin] + '''u32 MmGetPhysicalAddress_entry(u32 base_address) {
  const uint32_t physical = REX_KERNEL_MEMORY()->GetPhysicalAddress(base_address);
  if (physical == UINT32_MAX) {
    REXKRNL_WARN("MmGetPhysicalAddress: nonphysical guest address {:08X}", uint32_t(base_address));
    return 0;
  }
  return physical;
}
''' + text[end:]
anchor = 'namespace rex::kernel::xboxkrnl {'
text = text.replace(anchor, 'namespace ufc3::nx { uint32_t MapXmaContextPhysical(uint32_t physical); }\n\n' + anchor, 1)
begin = text.index('u32 MmMapIoSpace_entry(')
end = text.index('\nstruct X_POOL_ALLOC_HEADER', begin)
text = text[:begin] + '''u32 MmMapIoSpace_entry(u32 type, u32 physical, u32 size, u32 flags) {
  // UFC3 maps one XMA context using the physical address from MmGetPhysicalAddress.
  if (type != 2 || size != 0x40 || flags != 0x404) return 0;
  return ufc3::nx::MapXmaContextPhysical(physical);
}
''' + text[end:]
(root / 'sdk-overlay-src/xboxkrnl_memory_switch.cpp').write_text(text, encoding='utf-8')

source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/kernel/xboxkrnl/xboxkrnl_threading.cpp'
text = source.read_text(encoding='utf-8')
anchor = 'u32 KeSetAffinityThread_entry('
begin = text.index(anchor)
end = text.index('\nu32 KeQueryBasePriorityThread_entry(', begin)
text = text[:begin] + '''object_ref<XObject> LookupRegisteredDispatcherObject(uint32_t address);

u32 KeSetAffinityThread_entry(mapped_void thread_ptr, u32 affinity,
                              mapped_u32 previous_affinity_ptr) {
  const uint32_t mask = affinity;
  if (!mask || (mask & ~0x3Fu) || (mask & (mask - 1))) return X_STATUS_INVALID_PARAMETER;
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  auto object = LookupRegisteredDispatcherObject(thread_ptr.guest_address());
  if (!object || object->type() != XObject::Type::Thread) return X_STATUS_INVALID_HANDLE;
  auto* thread = static_cast<XThread*>(object.get());
  if (previous_affinity_ptr) *previous_affinity_ptr = 1u << thread->active_cpu();
  thread->SetAffinity(mask);
  return X_STATUS_SUCCESS;
}
''' + text[end:]
begin = text.index('u32 KeQueryBasePriorityThread_entry(')
end = text.index('\nu32 KeSetBasePriorityThread_entry(', begin)
text = text[:begin] + '''u32 KeQueryBasePriorityThread_entry(mapped_void thread_ptr) {
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  auto object = LookupRegisteredDispatcherObject(thread_ptr.guest_address());
  if (!object || object->type() != XObject::Type::Thread) return 0;
  // Match the guest increment recorded by KeSetBasePriorityThread, rather
  // than exposing the host scheduler's normalized priority enum.
  return static_cast<uint32_t>(static_cast<XThread*>(object.get())->priority());
}
''' + text[end:]
begin = text.index('u32 KeSetEvent_entry(')
end = text.index('\nu32 KePulseEvent_entry(', begin)
text = text[:begin] + '''static object_ref<XEvent> LookupSignalEvent(ppc_ptr_t<X_KEVENT> event_ptr) {
  const uint32_t address = event_ptr.guest_address();
  constexpr uint32_t size = sizeof(X_KEVENT);
  auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
  if (!event_ptr || (address & 3) || address > UINT32_MAX - (size - 1) || !heap ||
      heap->QueryRangeAccess(address, address + size - 1) != memory::PageAccess::kReadWrite)
    return {};
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  if (auto object = LookupRegisteredDispatcherObject(address)) {
    if (object->type() == XObject::Type::Event)
      return object_ref<XEvent>(static_cast<XEvent*>(object.release()));
    return {};
  }
  if (event_ptr->header.type > 1 || event_ptr->header.wait_list_flink == kXObjSignature)
    return {};
  return XObject::GetNativeObject<XEvent>(REX_KERNEL_STATE(), event_ptr);
}

u32 KeSetEvent_entry(ppc_ptr_t<X_KEVENT> event_ptr, u32 increment, u32 wait) {
  auto event = LookupSignalEvent(event_ptr);
  return event ? event->Set(increment, !!wait) : 0;
}
''' + text[end:]
begin = text.index('u32 KeResetEvent_entry(')
end = text.index('\nu32 NtCreateEvent_entry(', begin)
text = text[:begin] + '''u32 KeResetEvent_entry(ppc_ptr_t<X_KEVENT> event_ptr) {
  auto event = LookupSignalEvent(event_ptr);
  return event ? event->Reset() : 0;
}
''' + text[end:]
begin = text.index('u32 KeSetBasePriorityThread_entry(')
end = text.index('\nu32 KeSetDisableBoostThread_entry(', begin)
text = text[:begin] + '''u32 KeSetBasePriorityThread_entry(mapped_void thread_ptr, u32 increment) {
  auto global_lock = rex::thread::global_critical_region::AcquireDirect();
  auto object = LookupRegisteredDispatcherObject(thread_ptr.guest_address());
  if (!object || object->type() != XObject::Type::Thread) return 0;
  auto* thread = static_cast<XThread*>(object.get());
  const int32_t previous = thread->priority();
  thread->SetPriority(static_cast<int32_t>(increment));
  return static_cast<uint32_t>(previous);
}
''' + text[end:]
begin = text.index('u32 KeWaitForSingleObject_entry(')
end = text.index('\nu32 NtWaitForSingleObjectEx_entry(', begin)
text = text[:begin] + '''u32 KeWaitForSingleObject_entry(mapped_void object_ptr, u32 wait_reason, u32 processor_mode,
                                u32 alertable, mapped_u64 timeout_ptr) {
  auto object = LookupRegisteredDispatcherObject(object_ptr.guest_address());
  if (!object) return X_STATUS_INVALID_HANDLE;
  switch (object->type()) {
    case XObject::Type::Event:
    case XObject::Type::Mutant:
    case XObject::Type::Semaphore:
    case XObject::Type::Thread:
    case XObject::Type::Timer:
      break;
    default:
      return X_STATUS_OBJECT_TYPE_MISMATCH;
  }
  uint64_t timeout = timeout_ptr ? uint64_t(*timeout_ptr) : 0;
  if (static_cast<int64_t>(timeout) > 0) {
    const uint64_t now = chrono::Clock::QueryGuestSystemTime();
    timeout = timeout > now ? uint64_t{0} - (timeout - now) : 0;
  }
  if (timeout == (uint64_t{1} << 63)) {
    // The guest Sleep/Wait helpers use INT64_MIN for an infinite interval.
    timeout_ptr = nullptr;
  }
  const auto result = object->Wait(wait_reason, processor_mode, alertable,
                                   timeout_ptr ? &timeout : nullptr);
  if (alertable && result == X_STATUS_USER_APC) XThread::GetCurrentThread()->DeliverAPCs();
  return result;
}
''' + text[end:]
begin = text.index('u32 KeWaitForMultipleObjects_entry(')
end = text.index('\nuint32_t xeNtWaitForMultipleObjectsEx(', begin)
text = text[:begin] + '''static bool ReadableWaitArgument(uint32_t address, uint32_t size, uint32_t alignment) {
  if (!address || (address & (alignment - 1)) || address > UINT32_MAX - (size - 1)) return false;
  auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
  return heap && heap->QueryRangeAccess(address, address + size - 1) != memory::PageAccess::kNoAccess;
}

template <typename ResolveObject>
static X_STATUS WaitOnDispatcherObjects(uint32_t count, mapped_u32 entries, uint32_t wait_type,
                                        uint32_t reason, uint32_t mode, uint32_t alertable,
                                        mapped_u64 timeout_ptr, ResolveObject resolve) {
  if (!count || count > 64 || wait_type > 1 || mode > 1 ||
      !ReadableWaitArgument(entries.guest_address(), count * sizeof(uint32_t), alignof(uint32_t)))
    return X_STATUS_INVALID_PARAMETER;
  if (timeout_ptr && !ReadableWaitArgument(timeout_ptr.guest_address(), sizeof(uint64_t), alignof(uint64_t)))
    return X_STATUS_INVALID_PARAMETER;

  // Keep the objects alive while waiting, using a separate array for the raw
  // pointers rather than depending on the layout of object_ref.
  std::array<object_ref<XObject>, 64> references;
  std::array<XObject*, 64> objects{};
  for (uint32_t i = 0; i < count; ++i) {
    references[i] = resolve(entries[i]);
    if (!references[i]) return X_STATUS_INVALID_HANDLE;
    switch (references[i]->type()) {
      case XObject::Type::Event:
      case XObject::Type::Mutant:
      case XObject::Type::Semaphore:
      case XObject::Type::Thread:
      case XObject::Type::Timer:
      case XObject::Type::NotifyListener:
        break;
      default:
        return X_STATUS_OBJECT_TYPE_MISMATCH;
    }
    objects[i] = references[i].get();
    if (!wait_type && std::find(objects.begin(), objects.begin() + i, objects[i]) != objects.begin() + i)
      return X_STATUS_INVALID_PARAMETER;
  }
  uint64_t timeout = timeout_ptr ? uint64_t(*timeout_ptr) : 0;
  if (static_cast<int64_t>(timeout) > 0) {
    const uint64_t now = chrono::Clock::QueryGuestSystemTime();
    timeout = timeout > now ? uint64_t{0} - (timeout - now) : 0;
  }
  const bool finite = timeout_ptr && timeout != (uint64_t{1} << 63);
  const auto result = XObject::WaitMultiple(count, objects.data(), wait_type, reason, mode,
                                           alertable, finite ? &timeout : nullptr);
  if (alertable && result == X_STATUS_USER_APC)
    XThread::GetCurrentThread()->DeliverAPCs();
  return result;
}

u32 KeWaitForMultipleObjects_entry(u32 count, mapped_u32 objects_ptr, u32 wait_type,
                                   u32 wait_reason, u32 processor_mode, u32 alertable,
                                   mapped_u64 timeout_ptr, mapped_void wait_block_array_ptr) {
  // The host wait implementation owns its wait records. The guest array is
  // opaque working storage, including the original caller's stack array.
  return WaitOnDispatcherObjects(count, objects_ptr, wait_type, wait_reason, processor_mode,
                                 alertable, timeout_ptr, [](uint32_t address) -> object_ref<XObject> {
    if (auto object = LookupRegisteredDispatcherObject(address)) return object;
    // Games can initialize events inline. Adopt them via the same registry as
    // KeSetEvent and KeResetEvent so the waiter and signaler share one object.
    if (!ReadableWaitArgument(address, sizeof(X_KEVENT), alignof(uint32_t))) return {};
    return LookupSignalEvent({REX_KERNEL_MEMORY()->TranslateVirtual<X_KEVENT*>(address), address});
  });
}
''' + text[end:]
begin = text.index('u32 NtWaitForMultipleObjectsEx_entry(')
end = text.index('\nu32 NtSignalAndWaitForSingleObjectEx_entry(', begin)
text = text[:begin] + '''u32 NtWaitForMultipleObjectsEx_entry(u32 count, mapped_u32 handles, u32 wait_type, u32 wait_mode,
                                     u32 alertable, mapped_u64 timeout_ptr) {
  return WaitOnDispatcherObjects(count, handles, wait_type, 6, wait_mode, alertable, timeout_ptr,
                                 [](uint32_t handle) { return REX_KERNEL_OBJECTS()->LookupObject<XObject>(handle); });
}
''' + text[end:]
text = text.replace('#include <algorithm>', '#include <algorithm>\n#include <array>', 1)
anchor = '''u32 KeDelayExecutionThread_entry(u32 processor_mode, u32 alertable, mapped_u64 interval_ptr) {
  XThread* thread = XThread::GetCurrentThread();'''
assert text.count(anchor) == 1
text = text.replace(anchor, anchor + '''
  if (!thread || !interval_ptr || processor_mode > 1) return X_STATUS_INVALID_PARAMETER;
  // Deliver pending guest APCs through the same zero-time alertable wait
  // used by other kernel waits. Report the APC before entering the delay.
  if (alertable && thread->Delay(processor_mode, alertable, 0) == X_STATUS_USER_APC) {
    thread->DeliverAPCs();
    return X_STATUS_USER_APC;
  }''', 1)
anchor = '''  if (alertable) {
    thread->DeliverAPCs();
  }

  X_STATUS result = thread->Delay(processor_mode, alertable, *interval_ptr);'''
assert text.count(anchor) == 1
text = text.replace(anchor, '  X_STATUS result = thread->Delay(processor_mode, alertable, *interval_ptr);', 1)
anchor = '''                            u32 limit) {
  // Check for an existing semaphore with the same name.'''
assert text.count(anchor) == 1
text = text.replace(anchor, '''                            u32 limit) {
  if (!handle_ptr || !limit || limit > INT32_MAX || count > limit)
    return X_STATUS_INVALID_PARAMETER;
  // Check for an existing semaphore with the same name.''', 1)
anchor = '''  X_STATUS result = X_STATUS_SUCCESS;
  int32_t previous_count = 0;

  auto sem = REX_KERNEL_OBJECTS()->LookupObject<XSemaphore>(sem_handle);'''
assert text.count(anchor) == 1
text = text.replace(anchor, '''  if (!release_count || release_count > INT32_MAX) return X_STATUS_INVALID_PARAMETER;
''' + anchor, 1)
legacy_me_init = '''u32 KiApcNormalRoutineNop_entry(u32 unk0 /* output? */, u32 unk1 /* 0x13 */) {
  return 0;
}'''
assert text.count(legacy_me_init) == 1
text = text.replace(legacy_me_init, '''u32 KiApcNormalRoutineNop_entry(u32 packet_address, u32 word_count) {
  return ufc3::gpu::VerifyLegacyMeInit(packet_address, word_count);
}''')
text = '#include <cstdint>\nnamespace ufc3::gpu { uint32_t VerifyLegacyMeInit(uint32_t, uint32_t); }\n' + text
# The Xbox release ABI's second argument is reserved, not a host count pointer.
text=text.replace('  assert_zero(unknown);\n  uint32_t priority_increment = 0;',
                  '  if (uint32_t(unknown)) return X_STATUS_INVALID_PARAMETER;\n  uint32_t priority_increment = 0;',1)
# Typed object lookup already rejects nonthreads; reject terminated threads too.
begin=text.index('u32 NtResumeThread_entry(')
end=text.index('\nu32 KeResumeThread_entry(',begin)
section=text[begin:end]
anchor='  if (thread) {\n'
assert section.count(anchor)==1
section=section.replace(anchor,anchor+'''    if (thread->guest_object<X_KTHREAD>()->terminated) return X_STATUS_THREAD_IS_TERMINATING;
''')
text=text[:begin]+section+text[end:]
text = patch_dpc_threading(text)
from prepare_switch_timers import patch_timer_imports, prepare_timer_object
text = patch_timer_imports(text)
prepare_timer_object(root)
(root / 'sdk-overlay-src/xboxkrnl_threading_switch.cpp').write_text(text, encoding='utf-8')
