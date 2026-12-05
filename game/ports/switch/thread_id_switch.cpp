#include <switch.h>
#include <cstdint>
#include <cstdlib>
namespace rex::thread {
uint32_t current_thread_system_id() {
    u64 id;
    if (R_FAILED(svcGetThreadId(&id, CUR_THREAD_HANDLE))) std::abort();
    return static_cast<uint32_t>(id);
}
}
