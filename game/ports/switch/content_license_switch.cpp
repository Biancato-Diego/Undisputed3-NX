/**
 * Xenia : Xbox 360 Emulator Research Project
 * Copyright 2022 Ben Vanik. All rights reserved.
 * Released under the BSD license - see the SDK LICENSE.
 * Horizon adaptation of the SDK's default, zero-activated-license profile.
 */
#include <rex/kernel/xam/private.h>
#include <rex/hook.h>
#include <rex/system/kernel_state.h>

namespace rex::kernel::xam {
u32 XamContentGetLicenseMask_entry(mapped_u32 mask, mapped_void overlapped) {
    if (!mask) return X_ERROR_INVALID_PARAMETER;
    // No content licenses are activated in this port's profile. In contrast
    // to the SDK cvar, do not expose an override that grants license bits.
    *mask = 0;
    if (overlapped) {
        REX_KERNEL_STATE()->CompleteOverlappedImmediate(overlapped.guest_address(), X_ERROR_SUCCESS);
        return X_ERROR_IO_PENDING;
    }
    return X_ERROR_SUCCESS;
}
}
REX_EXPORT(__imp__XamContentGetLicenseMask, rex::kernel::xam::XamContentGetLicenseMask_entry)
