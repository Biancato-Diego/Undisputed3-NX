// Exercise original XFile/NT I/O against the verified game on SD. No writes.
#include "file_import_checks.h"
#include "startup_asset_manifest.h"
#include "kernel_imports_switch.h"
#include "xex_image_reference.h"
#include "crypto/sha256.h"
#include <switch.h>
#include <rex/runtime.h>
#include <rex/logging.h>
#include <rex/system/xfile.h>
#include <rex/system/xthread.h>
#include <rex/system/function_dispatcher.h>
#include <rex/system/info/file.h>
#include <rex/string.h>
#include <algorithm>
#include <cstring>
#include <vector>

namespace ufc3::nx {
using namespace rex::system;
using rex::X_STATUS;
namespace {
constexpr uint64_t kFileSize = 20856832;
uint32_t completion_probe = 0;
[[noreturn]] void Fail(const char* reason) {
    REXLOG_ERROR("File-import stage failed: {}; exiting with guest resources still mapped", reason);
    rex::FlushLogging(); svcExitProcess(); __builtin_unreachable();
}
void Check(bool condition, const char* reason) { if (!condition) Fail(reason); }
void FileCompletion(PPCContext& ctx, uint8_t*) {
    auto* memory = rex::Runtime::instance()->memory();
    auto* record = memory->TranslateVirtual<rex::be<uint32_t>*>(ctx.r3.u32);
    Check(uint32_t(record[0]) == 0x46494C45 && uint32_t(record[1]) == ctx.r4.u32 &&
          uint32_t(record[2]) == XThread::GetCurrentThreadId() && ctx.r5.u32 == 0,
          "read APC context/thread/arguments");
    auto* iosb = memory->TranslateVirtual<X_IO_STATUS_BLOCK*>(ctx.r4.u32);
    Check(uint32_t(iosb->status) == X_STATUS_SUCCESS && uint32_t(iosb->information) == 8,
          "read APC completion status");
    record[3] = uint32_t(record[3]) + 1;
    ctx.r3.u32 = 0;
}
}
bool PrepareFileImportChecks(rex::Runtime& runtime) {
    completion_probe = runtime.function_dispatcher()->AllocateThunk(&FileCompletion, 0);
    return completion_probe != 0;
}
bool VerifyFileImports(PPCContext& ctx, uint8_t* base, unsigned worker_index) {
    auto* memory = rex::Runtime::instance()->memory();
    const uint32_t scratch = memory->SystemHeapAlloc(4096);
    const uint32_t data = memory->SystemHeapAlloc(65536, 4096, rex::memory::kSystemHeapPhysical);
    Check(scratch && data && completion_probe, "scratch/physical read buffer allocation");
    const uint64_t saved_sp = ctx.r1.u64;
    ctx.r1.u64 -= 0x100;
    auto* pcr = memory->TranslateVirtual<X_KPCR*>(ctx.r13.u32);
    Check(ctx.r1.u32 > uint32_t(pcr->stack_end_ptr), "PPC nine-argument call frame");
    struct RestoreStack { PPCContext& context; uint64_t saved; ~RestoreStack() { context.r1.u64 = saved; } } restore{ctx, saved_sp};
    const auto attrs_ptr = scratch, name_ptr = scratch + 16, text_ptr = scratch + 128;
    const auto handle_ptr = scratch + 32, iosb_ptr = scratch + 40, offset_ptr = scratch + 48;
    const auto info_ptr = scratch + 256, timeout_ptr = scratch + 56, apc_ptr = scratch + 64;
    auto* attrs = memory->TranslateVirtual<X_OBJECT_ATTRIBUTES*>(attrs_ptr);
    auto* name = memory->TranslateVirtual<X_ANSI_STRING*>(name_ptr);
    auto* iosb = memory->TranslateVirtual<X_IO_STATUS_BLOCK*>(iosb_ptr);
    auto read32 = [&](uint32_t address) { return uint32_t(*memory->TranslateVirtual<rex::be<uint32_t>*>(address)); };
    auto write32 = [&](uint32_t address, uint32_t value) { *memory->TranslateVirtual<rex::be<uint32_t>*>(address) = value; };
    auto write64 = [&](uint32_t address, uint64_t value) { *memory->TranslateVirtual<rex::be<uint64_t>*>(address) = value; };
    auto set_path = [&](const char* path, uint32_t root = 0) {
        const auto length = std::strlen(path);
        Check(length < 100, "test path extent");
        std::memcpy(memory->TranslateVirtual(text_ptr), path, length + 1);
        name->length = length; name->maximum_length = length + 1; name->pointer = text_ptr;
        attrs->root_directory = root; attrs->name_ptr = name_ptr; attrs->attributes = 64;
    };
    std::vector<uint32_t> handles;
    auto create = [&](uint32_t options) {
        ctx.r3.u32 = handle_ptr; ctx.r4.u32 = 0x80100000; ctx.r5.u32 = attrs_ptr; ctx.r6.u32 = iosb_ptr;
        ctx.r7.u32 = 0; ctx.r8.u32 = 0; ctx.r9.u32 = 1; ctx.r10.u32 = 1;
        write32(ctx.r1.u32 + 0x54, options); // actual ninth PPC argument
        InvokeTitleImport("NtCreateFile", ctx, base);
        Check(ctx.r3.u32 == X_STATUS_SUCCESS && uint32_t(iosb->status) == X_STATUS_SUCCESS,
              "NtCreateFile nine-argument ABI");
        const uint32_t handle = read32(handle_ptr); Check(handle && handle != UINT32_MAX, "file handle output");
        handles.push_back(handle); return handle;
    };
    auto open = [&](uint32_t options) {
        ctx.r3.u32 = handle_ptr; ctx.r4.u32 = 0x80100000; ctx.r5.u32 = attrs_ptr; ctx.r6.u32 = iosb_ptr; ctx.r7.u32 = options;
        InvokeTitleImport("NtOpenFile", ctx, base);
        Check(ctx.r3.u32 == X_STATUS_SUCCESS, "NtOpenFile");
        const uint32_t handle = read32(handle_ptr); handles.push_back(handle); return handle;
    };
    auto read = [&](uint32_t handle, uint32_t length, bool explicit_offset, uint64_t offset,
                    uint32_t event = 0, uint32_t apc = 0, uint32_t apc_context = 0) {
        write64(offset_ptr, offset);
        ctx.r3.u32 = handle; ctx.r4.u32 = event; ctx.r5.u32 = apc; ctx.r6.u32 = apc_context;
        ctx.r7.u32 = iosb_ptr; ctx.r8.u32 = length ? data : 0; ctx.r9.u32 = length;
        ctx.r10.u32 = explicit_offset ? offset_ptr : 0;
        InvokeTitleImport("NtReadFile", ctx, base); return ctx.r3.u32;
    };
    auto query = [&](uint32_t handle, uint32_t info_class, uint32_t size) {
        ctx.r3.u32 = handle; ctx.r4.u32 = iosb_ptr; ctx.r5.u32 = info_ptr; ctx.r6.u32 = size; ctx.r7.u32 = info_class;
        InvokeTitleImport("NtQueryInformationFile", ctx, base);
        Check(ctx.r3.u32 == X_STATUS_SUCCESS && uint32_t(iosb->status) == X_STATUS_SUCCESS,
              "NtQueryInformationFile");
    };
    auto position = [&](uint32_t handle) {
        query(handle, XFilePositionInformation, sizeof(X_FILE_POSITION_INFORMATION));
        return uint64_t(memory->TranslateVirtual<X_FILE_POSITION_INFORMATION*>(info_ptr)->current_byte_offset);
    };
    auto close = [&](uint32_t handle) {
        ctx.r3.u32 = handle; InvokeTitleImport("NtClose", ctx, base);
        Check(ctx.r3.u32 == X_STATUS_SUCCESS, "file/event close");
        std::erase(handles, handle);
    };
    set_path("game:\\DEFAULT.XEX");
    const uint32_t file = create(0x60); // non-directory + synchronous nonalertable
    query(file, XFileNetworkOpenInformation, sizeof(X_FILE_NETWORK_OPEN_INFORMATION));
    Check(uint64_t(memory->TranslateVirtual<X_FILE_NETWORK_OPEN_INFORMATION*>(info_ptr)->end_of_file) == kFileSize,
          "file size through kernel information API");
    Check(read(file, 8, true, 32) == X_STATUS_SUCCESS && uint32_t(iosb->information) == 8 && position(file) == 40,
          "explicit nonzero read position");
    Check(read(file, 8, true, 0) == X_STATUS_SUCCESS && uint32_t(iosb->information) == 8 &&
          !std::memcmp(memory->TranslateVirtual(data), "XEX2", 4) && position(file) == 8,
          "explicit offset-zero read position");
    auto* heap = static_cast<rex::memory::PhysicalHeap*>(memory->LookupHeap(data));
    Check(!std::memcmp(memory->TranslateVirtual(data), memory->TranslatePhysical(heap->GetPhysicalAddress(data)), 8),
          "physical read buffer alias");
    write64(info_ptr, 16);
    ctx.r3.u32 = file; ctx.r4.u32 = iosb_ptr; ctx.r5.u32 = info_ptr; ctx.r6.u32 = 8; ctx.r7.u32 = XFilePositionInformation;
    InvokeTitleImport("NtSetInformationFile", ctx, base);
    Check(ctx.r3.u32 == X_STATUS_SUCCESS && position(file) == 16, "file seek information");
    Check(read(file, 8, false, 0) == X_STATUS_SUCCESS && position(file) == 24, "implicit file-position read");
    Check(read(file, 8, true, kFileSize - 4) == X_STATUS_SUCCESS && uint32_t(iosb->information) == 4 && position(file) == kFileSize,
          "short read at file tail");
    Check(read(file, 8, false, 0) == X_STATUS_END_OF_FILE && uint32_t(iosb->information) == 0, "end of file status");
    Check(read(file, 8, true, (uint64_t(1) << 32) + 64) == X_STATUS_END_OF_FILE && position(file) == kFileSize,
          "64-bit read offset must not wrap at 4 GiB");
    Check(read(file, 0, true, 0) == X_STATUS_SUCCESS && uint32_t(iosb->information) == 0, "zero-length file read");
    if (worker_index == 0) {
        sha256::SHA256 sha;
        for (uint64_t offset = 0; offset < kFileSize;) {
            const uint32_t count = static_cast<uint32_t>(std::min(uint64_t(65536), kFileSize - offset));
            Check(read(file, count, true, offset) == X_STATUS_SUCCESS && uint32_t(iosb->information) == count,
                  "streaming NtReadFile");
            sha.add(memory->TranslateVirtual(data), count); offset += count;
        }
        Check(sha.getHash() == kExpectedXexSha256, "full XEX hash through kernel file imports");
        REXLOG_INFO("Original XFile + bound NtReadFile full XEX SHA256 / physical buffers: PASS ({} bytes)", kFileSize);
        for (const auto& asset : kStartupAssets) {
            set_path(asset.path);
            const uint32_t asset_file=open(0x60);
            query(asset_file,XFileNetworkOpenInformation,sizeof(X_FILE_NETWORK_OPEN_INFORMATION));
            Check(uint64_t(memory->TranslateVirtual<X_FILE_NETWORK_OPEN_INFORMATION*>(info_ptr)->end_of_file)==asset.bytes,
                  "startup menu/font asset size mismatch");
            sha256::SHA256 asset_hash;
            for (uint64_t offset=0;offset<asset.bytes;) {
                const uint32_t count=uint32_t(std::min(uint64_t(65536),asset.bytes-offset));
                Check(read(asset_file,count,true,offset)==X_STATUS_SUCCESS && uint32_t(iosb->information)==count,
                      "startup menu/font asset read failed");
                asset_hash.add(memory->TranslateVirtual(data),count);offset+=count;
            }
            Check(asset_hash.getHash()==asset.sha256,"startup menu/font asset hash mismatch");
            close(asset_file);
            REXLOG_INFO("Startup asset verified through original NT file imports: {} ({} bytes)",asset.path,asset.bytes);
        }
        REXLOG_INFO("Original NT file imports / required menu and font assets / full SHA256: PASS ({} files)",std::size(kStartupAssets));

    }
    set_path("game:\\");
    const auto directory = create(0x21);
    set_path("DEFAULT.XEX", directory);
    ctx.r3.u32 = attrs_ptr; ctx.r4.u32 = info_ptr; InvokeTitleImport("NtQueryFullAttributesFile", ctx, base);
    Check(ctx.r3.u32 == X_STATUS_SUCCESS &&
          uint64_t(memory->TranslateVirtual<X_FILE_NETWORK_OPEN_INFORMATION*>(info_ptr)->end_of_file) == kFileSize,
          "relative-root full file attributes");
    const auto relative = open(0x60);
    Check(read(relative, 8, true, 0) == X_STATUS_SUCCESS && !std::memcmp(memory->TranslateVirtual(data), "XEX2", 4),
          "file open relative to directory handle"); close(relative);
    // name_ptr is also the directory query filter; the SDK matcher ignores ASCII case.
    ctx.r3.u32 = directory; ctx.r4.u32 = 0; ctx.r5.u32 = 0; ctx.r6.u32 = 0; ctx.r7.u32 = iosb_ptr;
    ctx.r8.u32 = info_ptr; ctx.r9.u32 = 512; ctx.r10.u32 = name_ptr;
    write32(ctx.r1.u32 + 0x54, 1); InvokeTitleImport("NtQueryDirectoryFile", ctx, base);
    auto* entry = memory->TranslateVirtual<X_FILE_DIRECTORY_INFORMATION*>(info_ptr);
    Check(ctx.r3.u32 == X_STATUS_SUCCESS && uint64_t(entry->end_of_file) == kFileSize &&
          uint32_t(iosb->information) == offsetof(X_FILE_DIRECTORY_INFORMATION, file_name) + uint32_t(entry->file_name_length) &&
          rex::string::utf8_equal_case(std::string_view(entry->file_name, uint32_t(entry->file_name_length)), "default.xex"),
          "directory enumeration and exact byte count");
    close(directory);
    set_path("game:\\default.xex");
    const auto asynchronous = open(0x40);
    ctx.r3.u32 = handle_ptr; ctx.r4.u32 = 0; ctx.r5.u32 = 1; ctx.r6.u32 = 0;
    InvokeTitleImport("NtCreateEvent", ctx, base);
    Check(ctx.r3.u32 == X_STATUS_SUCCESS, "read completion event creation");
    const auto event = read32(handle_ptr); handles.push_back(event);
    write32(apc_ptr, 0x46494C45); write32(apc_ptr + 4, iosb_ptr);
    write32(apc_ptr + 8, XThread::GetCurrentThreadId()); write32(apc_ptr + 12, 0);
    Check(read(asynchronous, 8, true, 0, event, completion_probe, apc_ptr) == X_STATUS_PENDING &&
          uint32_t(iosb->status) == X_STATUS_SUCCESS && uint32_t(iosb->information) == 8 && read32(apc_ptr + 12) == 0,
          "immediate-completion async read result and deferred APC");
    auto wait = [&](bool alertable) {
        ctx.r3.u32 = event; ctx.r4.u32 = 0; ctx.r5.u32 = alertable; ctx.r6.u32 = timeout_ptr;
        InvokeTitleImport("NtWaitForSingleObjectEx", ctx, base); return ctx.r3.u32;
    };
    Check(wait(false) == X_STATUS_SUCCESS && read32(apc_ptr + 12) == 0, "nonalertable I/O event wait");
    Check(wait(true) == X_STATUS_USER_APC && read32(apc_ptr + 12) == 1, "read completion APC delivery");
    close(event); close(asynchronous); close(file);
    Check(handles.empty(), "kernel file handle cleanup");
    Check(read(file, 8, true, 0) == X_STATUS_INVALID_HANDLE && uint32_t(iosb->information) == 0, "closed file read rejection");
    memory->SystemHeapFree(data); memory->SystemHeapFree(scratch);
    REXLOG_INFO("Bound file imports / PPC stack argument / seek / EOF / 64-bit offsets / directory / read event and guest APC: PASS (worker {})", worker_index);
    return true;
}
}
