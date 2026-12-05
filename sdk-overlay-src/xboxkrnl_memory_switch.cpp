/**
 ******************************************************************************
 * Xenia : Xbox 360 Emulator Research Project                                 *
 ******************************************************************************
 * Copyright 2022 Ben Vanik. All rights reserved.                             *
 * Released under the BSD license - see LICENSE in the root for more details. *
 ******************************************************************************
 *
 * @modified    Tom Clay, 2026 - Adapted for ReXGlue runtime
 */

// Disable warnings about unused parameters for kernel functions
#pragma GCC diagnostic ignored "-Wunused-parameter"

#include <cstring>
#include <algorithm>
#include <cstdlib>
#include <rex/thread/mutex.h>

#include <rex/assert.h>
#include <rex/kernel/xboxkrnl/private.h>
#include <rex/logging.h>
#include <rex/math.h>
#include <rex/hook.h>
#include <rex/types.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xtypes.h>

namespace ufc3::nx { uint32_t MapXmaContextPhysical(uint32_t physical); }

namespace rex::kernel::xboxkrnl {
using namespace rex::system;

uint32_t ToXdkProtectFlags(uint32_t protect) {
  uint32_t result = 0;
  if (!(protect & memory::kMemoryProtectRead) && !(protect & memory::kMemoryProtectWrite)) {
    result = X_PAGE_NOACCESS;
  } else if ((protect & memory::kMemoryProtectRead) && !(protect & memory::kMemoryProtectWrite)) {
    result = X_PAGE_READONLY;
  } else {
    result = X_PAGE_READWRITE;
  }
  if (protect & memory::kMemoryProtectNoCache) {
    result |= X_PAGE_NOCACHE;
  }
  if (protect & memory::kMemoryProtectWriteCombine) {
    result |= X_PAGE_WRITECOMBINE;
  }
  return result;
}

uint32_t FromXdkProtectFlags(uint32_t protect) {
  uint32_t result = 0;
  if ((protect & X_PAGE_READONLY) | (protect & X_PAGE_EXECUTE_READ)) {
    result = memory::kMemoryProtectRead;
  } else if ((protect & X_PAGE_READWRITE) | (protect & X_PAGE_EXECUTE_READWRITE)) {
    result = memory::kMemoryProtectRead | memory::kMemoryProtectWrite;
  }
  if (protect & X_PAGE_NOCACHE) {
    result |= memory::kMemoryProtectNoCache;
  }
  if (protect & X_PAGE_WRITECOMBINE) {
    result |= memory::kMemoryProtectWriteCombine;
  }
  return result;
}

u32 NtAllocateVirtualMemory_entry(mapped_u32 base_addr_ptr, mapped_u32 region_size_ptr,
                                  u32 alloc_type, u32 protect_bits, u32 debug_memory) {
  uint32_t input_base = base_addr_ptr ? static_cast<uint32_t>(*base_addr_ptr) : 0;
  uint32_t input_size = region_size_ptr ? static_cast<uint32_t>(*region_size_ptr) : 0;
  REXKRNL_IMPORT_TRACE(
      "NtAllocateVirtualMemory", "base={:#x} size={:#x} type={:#x} protect={:#x} debug={}",
      input_base, input_size, (uint32_t)alloc_type, (uint32_t)protect_bits, (uint32_t)debug_memory);

  // NTSTATUS
  // _Inout_  PVOID *BaseAddress,
  // _Inout_  PSIZE_T RegionSize,
  // _In_     ULONG AllocationType,
  // _In_     ULONG Protect
  // _In_     BOOLEAN DebugMemory

  assert_not_null(base_addr_ptr);
  assert_not_null(region_size_ptr);

  // Set to TRUE when allocation is from devkit memory area.
  // assert_true(debug_memory == 0);
  // just warn tf am i gunna do about it
  if ((uint32_t)debug_memory != 0)
    REXKRNL_WARN("attmpted allocation to devkit memory area (debug_memory={})",
                 (uint32_t)debug_memory);

  // This allocates memory from the kernel heap, which is initialized on startup
  // and shared by both the kernel implementation and user code.
  // The xe_memory_ref object is used to actually get the memory, and although
  // it's simple today we could extend it to do better things in the future.

  // Must request a size.
  if (!base_addr_ptr || !region_size_ptr || !*region_size_ptr) {
    return X_STATUS_INVALID_PARAMETER;
  }
  // Check allocation type.
  if (!(alloc_type & (X_MEM_COMMIT | X_MEM_RESET | X_MEM_RESERVE))) {
    return X_STATUS_INVALID_PARAMETER;
  }
  // If MEM_RESET is set only MEM_RESET can be set.
  if (alloc_type & X_MEM_RESET && (alloc_type & ~X_MEM_RESET)) {
    return X_STATUS_INVALID_PARAMETER;
  }
  // Don't allow games to set execute bits.
  if (protect_bits & (X_PAGE_EXECUTE | X_PAGE_EXECUTE_READ | X_PAGE_EXECUTE_READWRITE |
                      X_PAGE_EXECUTE_WRITECOPY)) {
    REXKRNL_WARN("Game setting EXECUTE bit on allocation");
  }

  uint32_t page_size;
  if (*base_addr_ptr != 0) {
    // ignore specified page size when base address is specified.
    auto heap = REX_KERNEL_MEMORY()->LookupHeap(*base_addr_ptr);
    if (!heap || heap->heap_type() != memory::HeapType::kGuestVirtual) {
      return X_STATUS_INVALID_PARAMETER;
    }
    page_size = heap->page_size();
  } else {
    // Adjust size.
    page_size = 4 * 1024;
    if (alloc_type & X_MEM_LARGE_PAGES) {
      page_size = 64 * 1024;
    }
  }

  // Round the base address down to the nearest page boundary.
  uint32_t adjusted_base = *base_addr_ptr - (*base_addr_ptr % page_size);
  // For some reason, some games pass in negative sizes.
  uint32_t adjusted_size =
      int32_t(*region_size_ptr) < 0 ? -int32_t(region_size_ptr.value()) : region_size_ptr.value();
  // Use 64KB allocation granularity when no base address is specified,
  // matching Xbox 360 behavior. With a base address, use the heap's page size.
  adjusted_size = rex::round_up(adjusted_size, adjusted_base ? page_size : 64 * 1024);

  // Allocate.
  uint32_t allocation_type = 0;
  if (alloc_type & X_MEM_RESERVE) {
    allocation_type |= memory::kMemoryAllocationReserve;
  }
  if (alloc_type & X_MEM_COMMIT) {
    allocation_type |= memory::kMemoryAllocationCommit;
  }
  if (alloc_type & X_MEM_RESET) {
    REXKRNL_ERROR("X_MEM_RESET not implemented");
    assert_always();
  }
  uint32_t protect = FromXdkProtectFlags(protect_bits);
  uint32_t address = 0;
  memory::BaseHeap* heap;
  memory::HeapAllocationInfo prev_alloc_info = {};
  bool was_commited = false;

  if (adjusted_base != 0) {
    heap = REX_KERNEL_MEMORY()->LookupHeap(adjusted_base);
    if (!heap) {
      return X_STATUS_INVALID_PARAMETER;
    }
    if (heap->page_size() != page_size) {
      // Specified the wrong page size for the wrong heap.
      return X_STATUS_ACCESS_DENIED;
    }
    was_commited = heap->QueryRegionInfo(adjusted_base, &prev_alloc_info) &&
                   (prev_alloc_info.state & memory::kMemoryAllocationCommit) != 0;

    if (heap->AllocFixed(adjusted_base, adjusted_size, page_size, allocation_type, protect)) {
      address = adjusted_base;
    }
  } else {
    bool top_down = !!(alloc_type & X_MEM_TOP_DOWN);
    heap = REX_KERNEL_MEMORY()->LookupHeapByType(false, page_size);
    heap->Alloc(adjusted_size, page_size, allocation_type, protect, top_down, &address);
  }
  if (!address) {
    // Failed - assume no memory available.
    return X_STATUS_NO_MEMORY;
  }

  // Zero memory, if needed.
  if (address && !(alloc_type & X_MEM_NOZERO)) {
    if (alloc_type & X_MEM_COMMIT) {
      if (!(protect & memory::kMemoryProtectWrite)) {
        heap->Protect(address, adjusted_size,
                      memory::kMemoryProtectRead | memory::kMemoryProtectWrite);
      }
      if (!was_commited) {
        REX_KERNEL_MEMORY()->Zero(address, adjusted_size);
      }
      if (!(protect & memory::kMemoryProtectWrite)) {
        heap->Protect(address, adjusted_size, protect);
      }
    }
  }
  // Stash back.
  // Maybe set X_STATUS_ALREADY_COMMITTED if MEM_COMMIT?
  *base_addr_ptr = address;
  *region_size_ptr = adjusted_size;
  REXKRNL_IMPORT_RESULT("NtAllocateVirtualMemory", "0x0 addr={:#x} size={:#x}", address,
                        adjusted_size);
  return X_STATUS_SUCCESS;
}

u32 NtProtectVirtualMemory_entry(mapped_u32 base_addr_ptr, mapped_u32 region_size_ptr,
                                 u32 protect_bits, mapped_u32 old_protect, u32 debug_memory) {
  // Set to TRUE when this memory refers to devkit memory area.
  assert_true(debug_memory == 0);

  // Must request a size.
  if (!base_addr_ptr || !region_size_ptr || !*region_size_ptr) {
    return X_STATUS_INVALID_PARAMETER;
  }

  // Don't allow games to set execute bits.
  if (protect_bits & (X_PAGE_EXECUTE | X_PAGE_EXECUTE_READ | X_PAGE_EXECUTE_READWRITE |
                      X_PAGE_EXECUTE_WRITECOPY)) {
    REXKRNL_WARN("Game setting EXECUTE bit on protect");
    return X_STATUS_INVALID_PAGE_PROTECTION;
  }

  auto heap = REX_KERNEL_MEMORY()->LookupHeap(*base_addr_ptr);
  if (heap->heap_type() != memory::HeapType::kGuestVirtual) {
    return X_STATUS_INVALID_PARAMETER;
  }
  // Adjust the base downwards to the nearest page boundary.
  uint32_t adjusted_base = *base_addr_ptr - (*base_addr_ptr % heap->page_size());
  uint32_t adjusted_size = rex::round_up(*region_size_ptr, heap->page_size());
  uint32_t protect = FromXdkProtectFlags(protect_bits);

  uint32_t tmp_old_protect = 0;

  // FIXME: I think it's valid for NtProtectVirtualMemory to span regions, but
  // as of now our implementation will fail in this case. Need to verify.
  if (!heap->Protect(adjusted_base, adjusted_size, protect, &tmp_old_protect)) {
    return X_STATUS_ACCESS_DENIED;
  }

  // Write back output variables.
  *base_addr_ptr = adjusted_base;
  *region_size_ptr = adjusted_size;

  if (old_protect) {
    *old_protect = tmp_old_protect;
  }

  return X_STATUS_SUCCESS;
}

u32 NtFreeVirtualMemory_entry(mapped_u32 base_addr_ptr, mapped_u32 region_size_ptr, u32 free_type,
                              u32 debug_memory) {
  uint32_t base_addr_value = *base_addr_ptr;
  uint32_t region_size_value = *region_size_ptr;
  REXKRNL_IMPORT_TRACE("NtFreeVirtualMemory", "base={:#x} size={:#x} type={:#x} debug={}",
                       base_addr_value, region_size_value, (uint32_t)free_type,
                       (uint32_t)debug_memory);
  // X_MEM_DECOMMIT | X_MEM_RELEASE

  // NTSTATUS
  // _Inout_  PVOID *BaseAddress,
  // _Inout_  PSIZE_T RegionSize,
  // _In_     ULONG FreeType
  // _In_     BOOLEAN DebugMemory

  // Set to TRUE when freeing external devkit memory.
  assert_true(debug_memory == 0);

  if (!base_addr_value) {
    return X_STATUS_MEMORY_NOT_ALLOCATED;
  }

  auto heap = REX_KERNEL_MEMORY()->LookupHeap(base_addr_value);
  if (heap->heap_type() != memory::HeapType::kGuestVirtual) {
    return X_STATUS_INVALID_PARAMETER;
  }
  bool result = false;
  if (free_type == X_MEM_DECOMMIT) {
    // If zero, we may need to query size (free whole region).
    assert_not_zero(region_size_value);

    region_size_value = rex::round_up(region_size_value, heap->page_size());
    result = heap->Decommit(base_addr_value, region_size_value);
  } else {
    result = heap->Release(base_addr_value, &region_size_value);
  }
  if (!result) {
    return X_STATUS_UNSUCCESSFUL;
  }

  *base_addr_ptr = base_addr_value;
  *region_size_ptr = region_size_value;
  REXKRNL_IMPORT_RESULT("NtFreeVirtualMemory", "0x0");
  return X_STATUS_SUCCESS;
}

struct X_MEMORY_BASIC_INFORMATION {
  be<uint32_t> base_address;
  be<uint32_t> allocation_base;
  be<uint32_t> allocation_protect;
  be<uint32_t> region_size;
  be<uint32_t> state;
  be<uint32_t> protect;
  be<uint32_t> type;
};

u32 NtQueryVirtualMemory_entry(u32 base_address,
                               ppc_ptr_t<X_MEMORY_BASIC_INFORMATION> memory_basic_information_ptr,
                               u32 region_type) {
  switch ((uint32_t)region_type) {
    case 0:
    case 1:
    case 2:
      break;
    default:
      return X_STATUS_INVALID_PARAMETER;
  }

  auto heap = REX_KERNEL_MEMORY()->LookupHeap(base_address);
  memory::HeapAllocationInfo alloc_info;
  if (heap == nullptr || !heap->QueryRegionInfo(base_address, &alloc_info)) {
    return X_STATUS_INVALID_PARAMETER;
  }

  memory_basic_information_ptr->base_address = alloc_info.base_address;
  memory_basic_information_ptr->allocation_base = alloc_info.allocation_base;
  memory_basic_information_ptr->allocation_protect =
      ToXdkProtectFlags(alloc_info.allocation_protect);
  memory_basic_information_ptr->region_size = alloc_info.region_size;
  // https://docs.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-memory_basic_information
  // State: ... This member can be one of the following values: MEM_COMMIT,
  // MEM_FREE, MEM_RESERVE.
  // State queried by Beautiful Katamari before displaying the loading screen.
  uint32_t x_state;
  if (alloc_info.state & memory::kMemoryAllocationCommit) {
    assert_not_zero(alloc_info.state & memory::kMemoryAllocationReserve);
    x_state = X_MEM_COMMIT;
  } else if (alloc_info.state & memory::kMemoryAllocationReserve) {
    x_state = X_MEM_RESERVE;
  } else {
    x_state = X_MEM_FREE;
  }
  memory_basic_information_ptr->state = x_state;
  memory_basic_information_ptr->protect = ToXdkProtectFlags(alloc_info.protect);
  memory_basic_information_ptr->type = X_MEM_PRIVATE;

  return X_STATUS_SUCCESS;
}

u32 MmAllocatePhysicalMemoryEx_entry(u32 flags, u32 region_size, u32 protect_bits,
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

u32 MmAllocatePhysicalMemory_entry(u32 flags, u32 region_size, u32 protect_bits) {
  return MmAllocatePhysicalMemoryEx_entry(flags, region_size, protect_bits, 0, 0xFFFFFFFFu, 0);
}

void MmFreePhysicalMemory_entry(u32 type, u32 base_address) {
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

void MmSetAddressProtect_entry(mapped_void base_address, u32 region_size, u32 protect_bits) {
  constexpr uint32_t required_protect_bits = X_PAGE_NOACCESS | X_PAGE_READONLY | X_PAGE_READWRITE |
                                             X_PAGE_EXECUTE_READ | X_PAGE_EXECUTE_READWRITE;

  if (rex::bit_count(uint32_t(protect_bits) & required_protect_bits) != 1) {
    assert_false(rex::bit_count(uint32_t(protect_bits) & required_protect_bits) > 1);
    return;
  }

  uint32_t protect = FromXdkProtectFlags(protect_bits);
  auto heap = REX_KERNEL_MEMORY()->LookupHeap(base_address.guest_address());
  if (!heap) {
    return;
  }
  if (heap->heap_type() == memory::HeapType::kGuestXex) {
    return;
  }

  heap->Protect(base_address.guest_address(), region_size, protect);
}

u32 MmQueryAllocationSize_entry(mapped_void base_address) {
  const uint32_t address = base_address.guest_address();
  auto* heap = REX_KERNEL_MEMORY()->LookupHeap(address);
  uint32_t size = 0;
  if (!heap || address < heap->heap_base() || address - heap->heap_base() >= heap->heap_size() ||
      !heap->QuerySize(address, &size)) return 0;
  return size;
}

// https://code.google.com/p/vdash/source/browse/trunk/vdash/include/kernel.h
struct X_MM_QUERY_STATISTICS_SECTION {
  rex::be<uint32_t> available_pages;
  rex::be<uint32_t> total_virtual_memory_bytes;
  rex::be<uint32_t> reserved_virtual_memory_bytes;
  rex::be<uint32_t> physical_pages;
  rex::be<uint32_t> pool_pages;
  rex::be<uint32_t> stack_pages;
  rex::be<uint32_t> image_pages;
  rex::be<uint32_t> heap_pages;
  rex::be<uint32_t> virtual_pages;
  rex::be<uint32_t> page_table_pages;
  rex::be<uint32_t> cache_pages;
};

struct X_MM_QUERY_STATISTICS_RESULT {
  rex::be<uint32_t> size;
  rex::be<uint32_t> total_physical_pages;
  rex::be<uint32_t> kernel_pages;
  X_MM_QUERY_STATISTICS_SECTION title;
  X_MM_QUERY_STATISTICS_SECTION system;
  rex::be<uint32_t> highest_physical_page;
};
static_assert_size(X_MM_QUERY_STATISTICS_RESULT, 104);

u32 MmQueryStatistics_entry(ppc_ptr_t<X_MM_QUERY_STATISTICS_RESULT> stats_ptr) {
  if (!stats_ptr) {
    return X_STATUS_INVALID_PARAMETER;
  }

  const uint32_t size = sizeof(X_MM_QUERY_STATISTICS_RESULT);

  if (stats_ptr->size != size) {
    return X_STATUS_BUFFER_TOO_SMALL;
  }

  // Zero out the struct.
  stats_ptr.Zero();

  // Set the constants the game is likely asking for.
  // These numbers are mostly guessed. If the game is just checking for
  // memory, this should satisfy it. If it's actually verifying things
  // this won't work :/
  stats_ptr->size = size;

  stats_ptr->total_physical_pages = 0x00020000;  // 512mb / 4kb pages
  stats_ptr->kernel_pages = 0x00000100;

  uint32_t reserved_pages = 0;
  uint32_t unreserved_pages = 0;
  uint32_t used_pages = 0;
  uint32_t reserved_pages_bytes = 0;
  const memory::BaseHeap* physical_heaps[3] = {
      REX_KERNEL_MEMORY()->LookupHeapByType(true, 0x1000),
      REX_KERNEL_MEMORY()->LookupHeapByType(true, 0x10000),
      REX_KERNEL_MEMORY()->LookupHeapByType(true, 0x1000000)};

  REX_KERNEL_MEMORY()->GetHeapsPageStatsSummary(physical_heaps, std::size(physical_heaps),
                                                unreserved_pages, reserved_pages, used_pages,
                                                reserved_pages_bytes);

  assert_true(used_pages < stats_ptr->total_physical_pages);

  stats_ptr->title.available_pages =
      stats_ptr->total_physical_pages - stats_ptr->kernel_pages - used_pages;
  stats_ptr->title.total_virtual_memory_bytes = 0x2FFE0000;
  stats_ptr->title.reserved_virtual_memory_bytes = reserved_pages_bytes;
  stats_ptr->title.physical_pages = 0x00001000;  // TODO(gibbed): FIXME
  stats_ptr->title.pool_pages = 0x00000010;
  stats_ptr->title.stack_pages = 0x00000100;
  stats_ptr->title.image_pages = 0x00000100;
  stats_ptr->title.heap_pages = 0x00000100;
  stats_ptr->title.virtual_pages = 0x00000100;
  stats_ptr->title.page_table_pages = 0x00000100;
  stats_ptr->title.cache_pages = 0x00000100;

  stats_ptr->system.available_pages = 0x00000000;
  stats_ptr->system.total_virtual_memory_bytes = 0x00000000;
  stats_ptr->system.reserved_virtual_memory_bytes = 0x00000000;
  stats_ptr->system.physical_pages = 0x00000000;
  stats_ptr->system.pool_pages = 0x00000000;
  stats_ptr->system.stack_pages = 0x00000000;
  stats_ptr->system.image_pages = 0x00000000;
  stats_ptr->system.heap_pages = 0x00000000;
  stats_ptr->system.virtual_pages = 0x00000000;
  stats_ptr->system.page_table_pages = 0x00000000;
  stats_ptr->system.cache_pages = 0x00000000;

  stats_ptr->highest_physical_page = 0x0001FFFF;

  return X_STATUS_SUCCESS;
}

// https://msdn.microsoft.com/en-us/library/windows/hardware/ff554547(v=vs.85).aspx
u32 MmGetPhysicalAddress_entry(u32 base_address) {
  const uint32_t physical = REX_KERNEL_MEMORY()->GetPhysicalAddress(base_address);
  if (physical == UINT32_MAX) {
    REXKRNL_WARN("MmGetPhysicalAddress: nonphysical guest address {:08X}", uint32_t(base_address));
    return 0;
  }
  return physical;
}

u32 MmMapIoSpace_entry(u32 type, u32 physical, u32 size, u32 flags) {
  // UFC3 maps one XMA context using the physical address from MmGetPhysicalAddress.
  if (type != 2 || size != 0x40 || flags != 0x404) return 0;
  return ufc3::nx::MapXmaContextPhysical(physical);
}

struct X_POOL_ALLOC_HEADER {
  uint8_t unk_0;
  uint8_t unk_1;
  uint8_t unk_2;
  uint8_t unk_3;
  rex::be<uint32_t> tag;
};
static_assert_size(X_POOL_ALLOC_HEADER, 8);

u32 ExAllocatePoolTypeWithTag_entry(u32 size, u32 tag, u32 zero) {
  if (size <= 0xFD8) {
    uint32_t adjusted_size = size + sizeof(X_POOL_ALLOC_HEADER);
    uint32_t addr = REX_KERNEL_MEMORY()->SystemHeapAlloc(adjusted_size, 64);
    if (!addr)
      return 0;
    auto header = REX_KERNEL_MEMORY()->TranslateVirtual<X_POOL_ALLOC_HEADER*>(addr);
    header->unk_2 = 170;  // magic marker
    header->tag = (uint32_t)tag;
    return addr + sizeof(X_POOL_ALLOC_HEADER);
  } else {
    return REX_KERNEL_MEMORY()->SystemHeapAlloc(size, 4096);
  }
}

u32 ExAllocatePool_entry(u32 size) {
  const uint32_t none = 0x656E6F4E;  // 'None'
  return ExAllocatePoolTypeWithTag_entry(size, none, 0);
}

void ExFreePool_entry(mapped_void base_address) {
  uint32_t addr = base_address.guest_address();
  if ((addr & (4096 - 1)) == 0) {
    // Page-aligned: large allocation with no pool header.
    REX_KERNEL_MEMORY()->SystemHeapFree(addr);
  } else {
    // Small allocation: subtract pool header to get real alloc base.
    REX_KERNEL_MEMORY()->SystemHeapFree(addr - sizeof(X_POOL_ALLOC_HEADER));
  }
}

u32 KeGetImagePageTableEntry_entry(mapped_void address) {
  auto heap = REX_KERNEL_MEMORY()->LookupHeap(address.guest_address());
  if (!heap || heap->heap_type() != memory::HeapType::kGuestXex) {
    return 0;
  }
  uint32_t result = address.guest_address() - heap->heap_base();
  result /= heap->page_size();
  if (heap->page_size() < 65536) {
    result |= 0x40000000;
  }
  return result & 0x400FFFFF;
}

u32 KeLockL2_entry() {
  // TODO
  return 0;
}

void KeUnlockL2_entry() {}

u32 MmCreateKernelStack_entry(u32 stack_size, u32 r4) {
  assert_zero(r4);  // Unknown argument.

  auto stack_size_aligned = (stack_size + 0xFFF) & 0xFFFFF000;
  uint32_t stack_alignment = (stack_size & 0xF000) ? 0x1000 : 0x10000;

  uint32_t stack_address;
  REX_KERNEL_STATE()
      ->memory()
      ->LookupHeap(0x70000000)
      ->AllocRange(0x70000000, 0x7F000000, stack_size_aligned, stack_alignment,
                   memory::kMemoryAllocationReserve | memory::kMemoryAllocationCommit,
                   memory::kMemoryProtectRead | memory::kMemoryProtectWrite, false, &stack_address);
  return stack_address + stack_size;
}

u32 MmDeleteKernelStack_entry(mapped_void stack_base, mapped_void stack_end) {
  // Release the stack (where stack_end is the low address)
  if (REX_KERNEL_STATE()->memory()->LookupHeap(0x70000000)->Release(stack_end.guest_address())) {
    return X_STATUS_SUCCESS;
  }

  return X_STATUS_UNSUCCESSFUL;
}

u32 ExAllocatePoolWithTag_entry(u32 numbytes, u32 tag, u32 zero) {
  return ExAllocatePoolTypeWithTag_entry(numbytes, tag, zero);
}

u32 MmIsAddressValid_entry(u32 address) {
  auto heap = REX_KERNEL_MEMORY()->LookupHeap(address);
  if (!heap) {
    return 0;
  }
  return heap->QueryRangeAccess(address, address) != rex::memory::PageAccess::kNoAccess;
}

u32 NtAllocateEncryptedMemory_entry(u32 unk, u32 region_size, mapped_u32 base_addr_ptr) {
  if (!region_size) {
    return X_STATUS_INVALID_PARAMETER;
  }

  const uint32_t region_size_adjusted = rex::round_up(uint32_t(region_size), 64 * 1024);
  if (region_size_adjusted > 16 * 1024 * 1024) {
    return X_STATUS_INVALID_PARAMETER;
  }

  uint32_t out_address = 0;
  auto heap = REX_KERNEL_MEMORY()->LookupHeap(0x8C000000);
  if (!heap) {
    return X_STATUS_UNSUCCESSFUL;
  }
  if (!heap->AllocRange(
          0x8C000000, 0x8FFFFFFF, region_size_adjusted, 64 * 1024, memory::kMemoryAllocationCommit,
          memory::kMemoryProtectRead | memory::kMemoryProtectWrite, false, &out_address)) {
    return X_STATUS_UNSUCCESSFUL;
  }

  REXKRNL_IMPORT_RESULT("NtAllocateEncryptedMemory", "addr={:#x}", out_address);
  *base_addr_ptr = out_address;
  return X_STATUS_SUCCESS;
}

u32 NtFreeEncryptedMemory_entry(u32 region_type, mapped_u32 base_address_ptr) {
  if (!base_address_ptr) {
    return X_STATUS_INVALID_PARAMETER;
  }

  auto heap = REX_KERNEL_MEMORY()->LookupHeap(0x80000000);
  if (!heap) {
    return X_STATUS_INVALID_PARAMETER;
  }
  const uint32_t encrypt_address = heap->heap_base() + heap->page_size() * (*base_address_ptr);

  auto encrypt_heap = REX_KERNEL_MEMORY()->LookupHeap(encrypt_address);
  if (!encrypt_heap || encrypt_heap->heap_type() != memory::HeapType::kGuestXex) {
    return X_STATUS_INVALID_PARAMETER;
  }

  REX_KERNEL_MEMORY()->SystemHeapFree(encrypt_address);
  return X_STATUS_SUCCESS;
}

}  // namespace rex::kernel::xboxkrnl

REX_EXPORT(__imp__NtAllocateVirtualMemory, rex::kernel::xboxkrnl::NtAllocateVirtualMemory_entry)
REX_EXPORT(__imp__NtProtectVirtualMemory, rex::kernel::xboxkrnl::NtProtectVirtualMemory_entry)
REX_EXPORT(__imp__NtFreeVirtualMemory, rex::kernel::xboxkrnl::NtFreeVirtualMemory_entry)
REX_EXPORT(__imp__NtQueryVirtualMemory, rex::kernel::xboxkrnl::NtQueryVirtualMemory_entry)
REX_EXPORT(__imp__MmAllocatePhysicalMemoryEx,
           rex::kernel::xboxkrnl::MmAllocatePhysicalMemoryEx_entry)
REX_EXPORT(__imp__MmAllocatePhysicalMemory, rex::kernel::xboxkrnl::MmAllocatePhysicalMemory_entry)
REX_EXPORT(__imp__MmFreePhysicalMemory, rex::kernel::xboxkrnl::MmFreePhysicalMemory_entry)
REX_EXPORT(__imp__MmQueryAddressProtect, rex::kernel::xboxkrnl::MmQueryAddressProtect_entry)
REX_EXPORT(__imp__MmSetAddressProtect, rex::kernel::xboxkrnl::MmSetAddressProtect_entry)
REX_EXPORT(__imp__MmQueryAllocationSize, rex::kernel::xboxkrnl::MmQueryAllocationSize_entry)
REX_EXPORT(__imp__MmQueryStatistics, rex::kernel::xboxkrnl::MmQueryStatistics_entry)
REX_EXPORT(__imp__MmGetPhysicalAddress, rex::kernel::xboxkrnl::MmGetPhysicalAddress_entry)
REX_EXPORT(__imp__MmMapIoSpace, rex::kernel::xboxkrnl::MmMapIoSpace_entry)
REX_EXPORT(__imp__ExAllocatePoolTypeWithTag, rex::kernel::xboxkrnl::ExAllocatePoolTypeWithTag_entry)
REX_EXPORT(__imp__ExAllocatePool, rex::kernel::xboxkrnl::ExAllocatePool_entry)
REX_EXPORT(__imp__ExFreePool, rex::kernel::xboxkrnl::ExFreePool_entry)
REX_EXPORT(__imp__KeGetImagePageTableEntry, rex::kernel::xboxkrnl::KeGetImagePageTableEntry_entry)
REX_EXPORT(__imp__KeLockL2, rex::kernel::xboxkrnl::KeLockL2_entry)
REX_EXPORT(__imp__KeUnlockL2, rex::kernel::xboxkrnl::KeUnlockL2_entry)
REX_EXPORT(__imp__MmCreateKernelStack, rex::kernel::xboxkrnl::MmCreateKernelStack_entry)
REX_EXPORT(__imp__MmDeleteKernelStack, rex::kernel::xboxkrnl::MmDeleteKernelStack_entry)

REX_EXPORT(__imp__ExAllocatePoolWithTag, rex::kernel::xboxkrnl::ExAllocatePoolWithTag_entry)
REX_EXPORT_STUB(__imp__ExQueryPoolBlockSize);
REX_EXPORT_STUB(__imp__MmDoubleMapMemory);
REX_EXPORT_STUB(__imp__MmUnmapMemory);
REX_EXPORT(__imp__MmIsAddressValid, rex::kernel::xboxkrnl::MmIsAddressValid_entry)
REX_EXPORT_STUB(__imp__MmLockAndMapSegmentArray);
REX_EXPORT_STUB(__imp__MmLockUnlockBufferPages);
REX_EXPORT_STUB(__imp__MmPersistPhysicalMemoryAllocation);
REX_EXPORT_STUB(__imp__MmSplitPhysicalMemoryAllocation);
REX_EXPORT_STUB(__imp__MmUnlockAndUnmapSegmentArray);
REX_EXPORT_STUB(__imp__MmUnmapIoSpace);
REX_EXPORT(__imp__NtAllocateEncryptedMemory, rex::kernel::xboxkrnl::NtAllocateEncryptedMemory_entry)
REX_EXPORT(__imp__NtFreeEncryptedMemory, rex::kernel::xboxkrnl::NtFreeEncryptedMemory_entry)
REX_EXPORT_STUB(__imp__ExDebugMonitorService);
REX_EXPORT_STUB(__imp__MmDbgReadCheck);
REX_EXPORT_STUB(__imp__MmDbgReleaseAddress);
REX_EXPORT_STUB(__imp__MmDbgWriteCheck);
REX_EXPORT_STUB(__imp__MmGetPoolPagesType);
REX_EXPORT_STUB(__imp__ExExpansionInstall);
REX_EXPORT_STUB(__imp__ExExpansionCall);
REX_EXPORT_STUB(__imp__MmResetLowestAvailablePages);
