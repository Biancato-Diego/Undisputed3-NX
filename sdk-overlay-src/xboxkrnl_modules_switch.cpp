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

#include <rex/kernel/xboxkrnl/private.h>
#include <rex/logging.h>
#include <rex/hook.h>
#include <rex/thread/mutex.h>
#include <rex/types.h>
#include <rex/system/kernel_state.h>
#include <rex/system/kernel_module.h>
#include <rex/system/function_dispatcher.h>
#include <rex/system/user_module.h>
#include <rex/system/xexception.h>
#include <rex/system/xthread.h>
#include <rex/system/xtypes.h>

namespace rex::kernel::xboxkrnl {
using namespace rex::system;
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


u32 XexCheckExecutablePrivilege_entry(u32 privilege) {
  REXKRNL_IMPORT_TRACE("XexCheckExecutablePrivilege", "priv={}", (uint32_t)privilege);
  // BOOL
  // DWORD Privilege

  // Privilege is bit position in xe_xex2_system_flags enum - so:
  // Privilege=6 -> 0x00000040 -> XEX_SYSTEM_INSECURE_SOCKETS
  uint32_t mask = 1 << privilege;

  auto module = REX_KERNEL_STATE()->GetExecutableModule();
  if (!module) {
    return 0;
  }

  uint32_t flags = 0;
  module->GetOptHeader<uint32_t>(XEX_HEADER_SYSTEM_FLAGS, &flags);

  return (flags & mask) > 0;
}

u32 XexGetModuleHandle_entry(mapped_string module_name, mapped_u32 hmodule_ptr) {
  object_ref<XModule> module;

  if (!module_name) {
    module = REX_KERNEL_STATE()->GetExecutableModule();
  } else {
    module = REX_KERNEL_STATE()->GetModule(module_name.value());
  }

  if (!module) {
    *hmodule_ptr = 0;
    return X_ERROR_NOT_FOUND;
  }

  // NOTE: we don't retain the handle for return.
  *hmodule_ptr = module->hmodule_ptr();

  return X_ERROR_SUCCESS;
}

u32 XexGetModuleSection_entry(mapped_void hmodule, mapped_string name, mapped_u32 data_ptr,
                              mapped_u32 size_ptr) {
  X_STATUS result = X_STATUS_SUCCESS;

  auto module = XModule::GetFromHModule(REX_KERNEL_STATE(), hmodule);
  if (module) {
    uint32_t section_data = 0;
    uint32_t section_size = 0;
    result = module->GetSection(name.value(), &section_data, &section_size);
    if (XSUCCEEDED(result)) {
      *data_ptr = section_data;
      *size_ptr = section_size;
    }
  } else {
    result = X_STATUS_INVALID_HANDLE;
  }

  return result;
}

u32 XexLoadImage_entry(mapped_string module_name, u32 module_flags, u32 min_version,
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

u32 XexGetProcedureAddress_entry(mapped_void hmodule, u32 ordinal, mapped_u32 out_function_ptr) {
  if (!out_function_ptr) return X_STATUS_INVALID_PARAMETER;
  *out_function_ptr = 0;
  if (!ordinal) return X_STATUS_INVALID_PARAMETER;

  uint32_t caller_address = 0;
  auto* thread = XThread::GetCurrentThread();
  if (thread && thread->thread_state() && thread->thread_state()->context()) {
    caller_address = static_cast<uint32_t>(thread->thread_state()->context()->lr);
  }

#if defined(UFC3_STARTUP_PROBE)
  REXKRNL_INFO("UFC3 dynamic lookup begin: hmodule={:08X} ordinal/name={:08X} guest_lr={:08X}",
               hmodule.guest_address(), uint32_t(ordinal), caller_address);
  rex::FlushLogging();
#endif
  bool is_string_name = (ordinal & 0xFFFF0000) != 0;
  auto string_name = reinterpret_cast<const char*>(REX_KERNEL_MEMORY()->TranslateVirtual(ordinal));

  X_STATUS result = X_STATUS_INVALID_HANDLE;

  object_ref<XModule> module;
  if (!hmodule) {
    module = REX_KERNEL_STATE()->GetExecutableModule();
  } else {
    module = FindNativeModule(hmodule);
  }
  if (module) {
    uint32_t ptr;
    if (is_string_name) {
      ptr = module->GetProcAddressByName(string_name);
    } else {
      ptr = module->GetProcAddressByOrdinal(ordinal, caller_address);
    }
    if (ptr) {
      *out_function_ptr = ptr;
      result = X_STATUS_SUCCESS;
    } else {
      if (is_string_name) {
        REXKRNL_WARN("ERROR: XexGetProcedureAddress export '{}' in '{}' not found!", string_name,
                     module->name());
      } else {
        REXKRNL_WARN(
            "ERROR: XexGetProcedureAddress ordinal {} (0x{:X}) in '{}' not "
            "found!",
            ordinal, ordinal, module->name());
      }
      *out_function_ptr = 0;
      result = X_STATUS_DRIVER_ENTRYPOINT_NOT_FOUND;
    }
  }

#if defined(UFC3_STARTUP_PROBE)
  REXKRNL_INFO("UFC3 dynamic lookup end: ordinal/name={:08X} status={:08X} address={:08X}",
               uint32_t(ordinal), uint32_t(result), uint32_t(*out_function_ptr));
  rex::FlushLogging();
#endif
  return result;
}

void ExRegisterTitleTerminateNotification_entry(ppc_ptr_t<X_EX_TITLE_TERMINATE_REGISTRATION> reg,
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

u32 XexLoadImageHeaders_entry(mapped_string path, mapped_void headers) {
  REXKRNL_DEBUG("XexLoadImageHeaders({}) - stub", path.value());
  return X_STATUS_NOT_IMPLEMENTED;
}

}  // namespace rex::kernel::xboxkrnl

REX_EXPORT(__imp__XexCheckExecutablePrivilege,
           rex::kernel::xboxkrnl::XexCheckExecutablePrivilege_entry)
REX_EXPORT(__imp__XexGetModuleHandle, rex::kernel::xboxkrnl::XexGetModuleHandle_entry)
REX_EXPORT(__imp__XexGetModuleSection, rex::kernel::xboxkrnl::XexGetModuleSection_entry)
REX_EXPORT(__imp__XexLoadImage, rex::kernel::xboxkrnl::XexLoadImage_entry)
REX_EXPORT(__imp__XexUnloadImage, rex::kernel::xboxkrnl::XexUnloadImage_entry)
REX_EXPORT(__imp__XexGetProcedureAddress, rex::kernel::xboxkrnl::XexGetProcedureAddress_entry)
REX_EXPORT(__imp__ExRegisterTitleTerminateNotification,
           rex::kernel::xboxkrnl::ExRegisterTitleTerminateNotification_entry)
REX_EXPORT(__imp__XexLoadImageHeaders, rex::kernel::xboxkrnl::XexLoadImageHeaders_entry)

REX_EXPORT_STUB(__imp__XexLoadExecutable);
REX_EXPORT_STUB(__imp__XexLoadImageFromMemory);
REX_EXPORT_STUB(__imp__XexPcToFileHeader);
REX_EXPORT_STUB(__imp__XexRegisterPatchDescriptor);
REX_EXPORT_STUB(__imp__XexSendDeferredNotifications);
REX_EXPORT_STUB(__imp__XexStartExecutable);
REX_EXPORT_STUB(__imp__XexUnloadImageAndExitThread);
REX_EXPORT_STUB(__imp__XexUnloadTitleModules);
REX_EXPORT_STUB(__imp__XexVerifyImageHeaders);
REX_EXPORT_STUB(__imp__XexGetModuleImportVersions);
REX_EXPORT_STUB(__imp__XexActivationGetNonce);
REX_EXPORT_STUB(__imp__XexActivationSetLicense);
REX_EXPORT_STUB(__imp__XexActivationVerifyOwnership);
REX_EXPORT_STUB(__imp__XexDisableVerboseDbgPrint);
REX_EXPORT_STUB(__imp__XexImportTraceEnable);
REX_EXPORT_STUB(__imp__XexSetExecutablePrivilege);
REX_EXPORT_STUB(__imp__XexSetLastKdcTime);
REX_EXPORT_STUB(__imp__XexTransformImageKey);
REX_EXPORT_STUB(__imp__XexShimDisable);
REX_EXPORT_STUB(__imp__XexShimEnable);
REX_EXPORT_STUB(__imp__XexShimEntryDisable);
REX_EXPORT_STUB(__imp__XexShimEntryEnable);
REX_EXPORT_STUB(__imp__XexShimEntryRegister);
REX_EXPORT_STUB(__imp__XexShimLock);
REX_EXPORT_STUB(__imp__XexTitleHash);
REX_EXPORT_STUB(__imp__XexTitleHashClose);
REX_EXPORT_STUB(__imp__XexTitleHashContinue);
REX_EXPORT_STUB(__imp__XexTitleHashOpen);
REX_EXPORT_STUB(__imp__XexReserveCodeBuffer);
REX_EXPORT_STUB(__imp__XexCommitCodeBuffer);
REX_EXPORT_STUB(__imp__XexRegisterUsermodeModule);
REX_EXPORT_STUB(__imp__LDICreateDecompression);
REX_EXPORT_STUB(__imp__LDIDecompress);
REX_EXPORT_STUB(__imp__LDIDestroyDecompression);
REX_EXPORT_STUB(__imp__LDIResetDecompression);
