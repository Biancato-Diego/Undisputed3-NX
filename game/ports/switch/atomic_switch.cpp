// Sequentially consistent guest synchronization on Cortex-A57.
#include <rex/thread/atomic.h>
namespace rex::thread {
int32_t atomic_inc(volatile int32_t* value) { return __atomic_add_fetch(value, 1, __ATOMIC_SEQ_CST); }
int32_t atomic_dec(volatile int32_t* value) { return __atomic_sub_fetch(value, 1, __ATOMIC_SEQ_CST); }
int32_t atomic_exchange(int32_t value, volatile int32_t* target) { return __atomic_exchange_n(target, value, __ATOMIC_SEQ_CST); }
int64_t atomic_exchange(int64_t value, volatile int64_t* target) { return __atomic_exchange_n(target, value, __ATOMIC_SEQ_CST); }
int32_t atomic_exchange_add(int32_t value, volatile int32_t* target) { return __atomic_fetch_add(target, value, __ATOMIC_SEQ_CST); }
int64_t atomic_exchange_add(int64_t value, volatile int64_t* target) { return __atomic_fetch_add(target, value, __ATOMIC_SEQ_CST); }
bool atomic_cas(int32_t old_value, int32_t new_value, volatile int32_t* target) {
    return __atomic_compare_exchange_n(target, &old_value, new_value, false, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST);
}
bool atomic_cas(int64_t old_value, int64_t new_value, volatile int64_t* target) {
    return __atomic_compare_exchange_n(target, &old_value, new_value, false, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST);
}
void atomic_store_release(int32_t value, volatile int32_t* target) { __atomic_store_n(target, value, __ATOMIC_RELEASE); }
} // namespace rex::thread
