// Title-side network bootstrap backed by Horizon's BSD service. This does not
// implement Xbox Live, encrypted System Link, or the guarded guest socket APIs.
#include <switch.h>
#include <rex/hook.h>
#include <rex/kernel/xam/private.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xthread.h>
#include <rex/logging.h>
#include <rex/types.h>
#include <array>
#include <cstring>
#include <mutex>
#include <sys/socket.h>
#include <sys/select.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>

namespace {
constexpr uint32_t kFault = 10014, kInvalid = 10022, kNoBuffers = 10055;
constexpr uint32_t kSystemNotReady = 10091, kVersionNotSupported = 10092, kNotInitialized = 10093;
struct State {
    std::mutex mutex;
    bool native = false;
    uint32_t xnet = 0, wsa = 0;
    std::array<uint8_t, 13> params{};
} state;

bool GuestRange(uint32_t address, uint32_t bytes, bool writing) {
    if (!address || !bytes || uint64_t(address) + bytes > 0x100000000ull) return false;
    auto* memory = REX_KERNEL_MEMORY();
    auto* heap = memory->LookupHeap(address);
    if (!heap || memory->LookupHeap(address + bytes - 1) != heap) return false;
    const auto access = heap->QueryRangeAccess(address, address + bytes - 1);
    const auto required = writing ? rex::memory::PageAccess::kReadWrite : rex::memory::PageAccess::kReadOnly;
    return (uint32_t(access) & uint32_t(required)) == uint32_t(required);
}

uint32_t EnsureNative() {
    if (state.native) return 0;
    const Result result = socketInitializeDefault();
    if (R_FAILED(result)) {
        REXLOG_ERROR("Horizon BSD service initialization failed: {:08X}", result);
        return kSystemNotReady;
    }
    state.native = true;
    REXLOG_INFO("Horizon BSD service initialized for title network bootstrap");
    return 0;
}

void ReleaseUnusedNative() {
    if (state.native && !state.xnet && !state.wsa) {
        socketExit();
        state.native = false;
        state.params.fill(0);
        REXLOG_INFO("Horizon BSD service released after balanced network cleanup");
    }
}

struct GuestWsaData {
    rex::be<uint16_t> version, high_version;
    char description[257], status[129];
    rex::be<uint16_t> max_sockets, max_udp;
    rex::be<uint32_t> vendor;
};
// Preserve the SDK's declared 32-bit WSADATA layout. Its legacy Windows
// helper also touches a word at +0x190; that word is outside this structure
// and must remain untouched by this provider.
static_assert(sizeof(GuestWsaData) == 0x190 && offsetof(GuestWsaData, vendor) == 0x18C);
}

namespace rex::kernel::xam {
using rex::system::XThread;

u32 NetDll_XNetStartup_entry(u32 caller, mapped_void params) {
    if (caller != 1) return kInvalid;
    std::array<uint8_t, 13> requested{};
    requested[0] = uint8_t(requested.size());
    if (params) {
        if (!GuestRange(params.guest_address(), 1, false)) return kFault;
        if (params.as<const uint8_t*>()[0] != requested.size()) return kInvalid;
        if (!GuestRange(params.guest_address(), requested.size(), false)) return kFault;
        std::memcpy(requested.data(), params.as<const void*>(), requested.size());
    }
    std::lock_guard lock(state.mutex);
    if (state.xnet == UINT32_MAX) return kNoBuffers;
    if (const auto error = EnsureNative()) return error;
    state.params = requested;
    ++state.xnet;
    REXLOG_INFO("Title XNet bootstrap: refs={} flags={:02X} datagram_limit={} stream_limit={}",
                state.xnet, requested[1], requested[2], requested[3]);
    return 0;
}

u32 NetDll_XNetCleanup_entry(u32 caller) {
    if (caller != 1) return kInvalid;
    std::lock_guard lock(state.mutex);
    if (!state.xnet) return kNotInitialized;
    --state.xnet;
    ReleaseUnusedNative();
    return 0;
}

u32 NetDll_WSAStartup_entry(u32 caller, u16 version, mapped_void output) {
    if (caller != 1) return kInvalid;
    if (!GuestRange(output.guest_address(), sizeof(GuestWsaData), true)) return kFault;
    const unsigned major = uint16_t(version) & 0xFF, minor = uint16_t(version) >> 8;
    // The guest provider exposes the Winsock 2 bootstrap ABI only. Older
    // versions are explicitly rejected rather than supplying guessed limits.
    if (major < 2) return kVersionNotSupported;
    const uint16_t negotiated = major > 2 || minor >= 2 ? 0x0202 : uint16_t((minor << 8) | 2);
    std::lock_guard lock(state.mutex);
    if (state.wsa == UINT32_MAX) return kNoBuffers;
    if (const auto error = EnsureNative()) return error;
    auto* data = output.as<GuestWsaData*>();
    const uint32_t vendor = data->vendor;
    std::memset(data, 0, sizeof(*data));
    data->vendor = vendor;
    data->version = negotiated;
    data->high_version = 0x0202;
    std::strcpy(data->description, "Horizon BSD socket bootstrap; partial guest network API");
    std::strcpy(data->status, "Native BSD service initialized");
    ++state.wsa;
    REXLOG_INFO("Title Winsock bootstrap: refs={} requested={:04X} negotiated={:04X}",
                state.wsa, uint16_t(version), negotiated);
    return 0;
}

u32 NetDll_WSACleanup_entry(u32 caller) {
    std::lock_guard lock(state.mutex);
    if (caller != 1 || !state.wsa) {
        XThread::SetLastError(caller != 1 ? kInvalid : kNotInitialized);
        return UINT32_MAX;
    }
    --state.wsa;
    ReleaseUnusedNative();
    return 0;
}

u32 NetDll_WSAGetLastError_entry(u32 caller) {
    return caller == 1 ? XThread::GetLastError() : kInvalid;
}
}

namespace ufc3::nx {
bool VerifySwitchNetworkLoopback() {
    std::lock_guard lock(state.mutex);
    if (!state.native) return false;
    const int fd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (fd < 0) return false;
    if (fd >= FD_SETSIZE) { close(fd); return false; }
    sockaddr_in address{};
    address.sin_family = AF_INET;
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    bool ok = bind(fd, reinterpret_cast<const sockaddr*>(&address), sizeof(address)) == 0;
    socklen_t length = sizeof(address);
    if (ok) ok = getsockname(fd, reinterpret_cast<sockaddr*>(&address), &length) == 0 && address.sin_port;
    constexpr std::array<uint8_t, 8> sent{0x55, 0x46, 0x43, 0x33, 0x00, 0xFF, 0x81, 0x38};
    if (ok) ok = sendto(fd, sent.data(), sent.size(), 0,
                        reinterpret_cast<const sockaddr*>(&address), sizeof(address)) == ssize_t(sent.size());
    fd_set readable;
    FD_ZERO(&readable); FD_SET(fd, &readable);
    timeval timeout{1, 0};
    if (ok) ok = select(fd + 1, &readable, nullptr, nullptr, &timeout) == 1;
    std::array<uint8_t, 8> received{};
    if (ok) ok = recv(fd, received.data(), received.size(), 0) == ssize_t(received.size()) && received == sent;
    close(fd);
    return ok;
}

bool VerifySwitchNetworkState(uint32_t xnet, uint32_t wsa, const uint8_t* expected_params) {
    std::lock_guard lock(state.mutex);
    return state.xnet == xnet && state.wsa == wsa && state.native == bool(xnet || wsa) &&
           (!expected_params || std::memcmp(state.params.data(), expected_params, state.params.size()) == 0);
}
}

REX_EXPORT(__imp__NetDll_XNetStartup, rex::kernel::xam::NetDll_XNetStartup_entry)
REX_EXPORT(__imp__NetDll_XNetCleanup, rex::kernel::xam::NetDll_XNetCleanup_entry)
REX_EXPORT(__imp__NetDll_WSAStartup, rex::kernel::xam::NetDll_WSAStartup_entry)
REX_EXPORT(__imp__NetDll_WSACleanup, rex::kernel::xam::NetDll_WSACleanup_entry)
REX_EXPORT(__imp__NetDll_WSAGetLastError, rex::kernel::xam::NetDll_WSAGetLastError_entry)
#include "network_link.inc"
#include "network_logon.inc"
