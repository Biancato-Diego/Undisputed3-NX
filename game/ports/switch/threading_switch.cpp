// SDK synchronization for Horizon. All wait predicates and consumption share
// one lock so WaitAll and SignalAndWait do not partially consume objects.
#include <switch.h>
#include <rex/thread.h>
#include <rex/logging.h>
#include <rex/thread/mutex.h>
#include <rex/chrono/chrono_steady_cast.h>
#include <algorithm>
#include <bit>
#include <deque>
#include <unordered_set>
#include <unordered_map>
#include <limits>
#include <malloc.h>
#include "scheduler_policy.inc"
#include "thread_suspend_switch.h"
#include "audio_thread_policy.h"
#include "timer_deadline.inc"
#include "cpu_sampling_api.inc"

namespace rex::thread {
namespace {
using Clock = std::chrono::steady_clock;
class NxThread;
enum class Kind { Event, Semaphore, Mutant, Thread };
struct State {
    explicit State(Kind type) : kind(type) {}
    ~State();
    Kind kind;
    bool manual = false, signaled = false, abandoned = false;
    int count = 0, maximum = 0;
    u64 owner = 0;
    uint32_t recursion = 0;
    ::Thread storage{};
    ::Thread* native = nullptr;
    bool owned = false, started = false, closed = false, exited = false, kernel_paused = false;
    uint32_t suspended = 0;
    u64 id = 0;
    int32_t sdk_priority = 0;
    int service_priority = -1;
    std::function<void()> entry;
    std::deque<std::function<void()>> callbacks;
    std::unordered_map<TlsHandle, uintptr_t> tls;
    std::unique_ptr<NxThread> view;
};
struct Record {
    std::vector<std::shared_ptr<State>> states;
    State* caller;
    bool all, alertable, done = false;
    WaitResult result = WaitResult::kFailed;
    size_t index = 0;
    std::condition_variable changed; // one sleeping native thread per wait record
};
struct Hub {
    std::mutex mutex;
    std::condition_variable changed;
    std::vector<Record*> waits;
    std::vector<std::shared_ptr<State>> threads;
    std::vector<std::weak_ptr<State>> mutants;
    std::unordered_set<TlsHandle> tls_handles;
    TlsHandle next_tls = 0;
};
Hub& Sync() { static Hub value; return value; }
thread_local State* current = nullptr;
u64 Identity() { u64 id = 0; if (R_FAILED(svcGetThreadId(&id, CUR_THREAD_HANDLE))) std::abort(); return id; }
State& Current();
bool Ready(State& state, u64 id) {
    switch (state.kind) {
        case Kind::Event: return state.signaled;
        case Kind::Semaphore: return state.count > 0;
        case Kind::Mutant: return !state.owner || (state.owner == id && state.recursion < UINT32_MAX);
        case Kind::Thread:
            if (state.closed || (!state.owned && state.exited)) return true;
            if (!state.started || !state.native) return false;
            return R_SUCCEEDED(waitSingleHandle(state.native->handle, 0));
    }
    return false;
}
bool Consume(State& state, u64 id) {
    bool abandoned = false;
    switch (state.kind) {
        case Kind::Event: if (!state.manual) state.signaled = false; break;
        case Kind::Semaphore: --state.count; break;
        case Kind::Mutant:
            abandoned = state.abandoned;
            state.abandoned = false;
            state.owner = id;
            ++state.recursion;
            break;
        case Kind::Thread: break;
    }
    return abandoned;
}
bool Evaluate(Record& record) {
    if (record.alertable && !record.caller->callbacks.empty()) return false;
    if (record.all) {
        for (auto& state : record.states) if (!Ready(*state, record.caller->id)) return false;
        bool abandoned = false;
        for (size_t i = 0; i < record.states.size(); ++i) {
            if (Consume(*record.states[i], record.caller->id) && !abandoned) {
                abandoned = true;
                record.index = i;
            }
        }
        record.result = abandoned ? WaitResult::kAbandoned : WaitResult::kSuccess;
        return record.done = true;
    }
    for (size_t i = 0; i < record.states.size(); ++i) {
        if (!Ready(*record.states[i], record.caller->id)) continue;
        record.result = Consume(*record.states[i], record.caller->id) ? WaitResult::kAbandoned : WaitResult::kSuccess;
        record.index = i;
        return record.done = true;
    }
    return false;
}
void Dispatch() {
    auto& hub = Sync();
    for (auto* record : hub.waits) {
        if (record->done) continue;
        if (Evaluate(*record) || (record->alertable && !record->caller->callbacks.empty()))
            record->changed.notify_one();
    }
    // Reserved for cooperative self-suspend/resume; ordinary object waits
    // use their own condition variable and never join this broadcast.
    hub.changed.notify_all();
}
void Abandon(u64 id) {
    auto& mutants = Sync().mutants;
    std::erase_if(mutants, [id](auto& weak) {
        auto state = weak.lock();
        if (!state) return true;
        if (state->owner == id) {
            state->owner = 0; state->recursion = 0; state->abandoned = true;
        }
        return false;
    });
}
void OnThreadExit(void* pointer) {
    auto& state = *static_cast<State*>(pointer);
    std::lock_guard lock(Sync().mutex);
    state.exited = true;
    state.tls.clear();
    state.callbacks.clear();
    if (!state.owned) state.native = nullptr;
    Abandon(state.id);
    current = nullptr;
    Dispatch();
}
int NativeTlsSlot() {
    static int slot = [] {
        int result = threadTlsAlloc(OnThreadExit);
        if (result < 0) std::abort();
        return result;
    }();
    return slot;
}
struct Access {
    virtual ~Access() = default;
    virtual std::shared_ptr<State> Shared() const = 0;
};
std::shared_ptr<State> Of(WaitHandle* object) {
    auto* access = dynamic_cast<Access*>(object);
    return access ? access->Shared() : nullptr;
}
Clock::time_point Deadline(std::chrono::milliseconds timeout) {
    const auto now = Clock::now();
    if (timeout == std::chrono::milliseconds::max() ||
        timeout >= std::chrono::duration_cast<std::chrono::milliseconds>(Clock::time_point::max() - now))
        return Clock::time_point::max();
    return now + std::max(timeout, std::chrono::milliseconds::zero());
}
bool Signal(State& state, u64 id) {
    switch (state.kind) {
        case Kind::Event: state.signaled = true; break;
        case Kind::Semaphore: if (state.count == state.maximum) return false; ++state.count; break;
        case Kind::Mutant:
            if (state.owner != id || !state.recursion) return false;
            if (!--state.recursion) state.owner = 0;
            break;
        default: return false;
    }
    Dispatch();
    return true;
}
std::pair<WaitResult, size_t> Await(std::vector<std::shared_ptr<State>> states, bool all,
                                  bool alertable, std::chrono::milliseconds timeout,
                                  std::shared_ptr<State> signal = nullptr) {
    if (states.size() > 64) return {WaitResult::kFailed, 0};
    for (size_t i = 0; i < states.size(); ++i) {
        if (!states[i]) return {WaitResult::kFailed, i};
        if (all) for (size_t j = 0; j < i; ++j)
            if (states[i] == states[j]) return {WaitResult::kFailed, i};
    }
    auto& caller = Current();
    Record record{std::move(states), &caller, all, alertable};
    const auto deadline = Deadline(timeout);
    auto& hub = Sync();
    std::unique_lock lock(hub.mutex);
    // Allocate the queue entry before signaling changes kernel-visible state.
    hub.waits.push_back(&record);
    struct Unlink {
        Hub& hub; Record* record;
        bool active = true;
        ~Unlink() { if (active) std::erase(hub.waits, record); }
    } unlink{hub, &record};
    if (signal && !Signal(*signal, caller.id)) return {WaitResult::kFailed, 0};
    for (;;) {
        if (record.done) return {record.result, record.index};
        if (alertable && !caller.callbacks.empty()) {
            std::deque<std::function<void()>> callbacks;
            callbacks.swap(caller.callbacks);
            std::erase(hub.waits, &record);
            unlink.active = false;
            lock.unlock();
            for (auto& callback : callbacks) callback();
            lock.lock();
            return {WaitResult::kUserCallback, 0};
        }
        if (!record.states.empty() && Evaluate(record)) return {record.result, record.index};
        const auto now = Clock::now();
        if (now >= deadline) return {WaitResult::kTimeout, 0};
        // Thread objects become signaled in the kernel after TLS cleanup.
        // Poll only that boundary; ordinary object waits sleep until notified.
        const bool kernel_thread = std::any_of(record.states.begin(), record.states.end(),
            [](auto& state) { return state->kind == Kind::Thread; });
        record.changed.wait_until(lock, kernel_thread ? std::min(deadline, now + std::chrono::milliseconds(1)) : deadline);
    }
}

template<class Base> class Object : public Base, public Access {
public:
    explicit Object(std::shared_ptr<State> state) : state_(std::move(state)) {}
    void* native_handle() const override { return state_.get(); }
    std::shared_ptr<State> Shared() const override { return state_; }
protected:
    std::shared_ptr<State> state_;
};
class NxEvent final : public Object<Event> {
public:
    NxEvent(bool manual, bool initial) : Object(std::make_shared<State>(Kind::Event)) {
        state_->manual = manual; state_->signaled = initial;
    }
    void Set() override { std::lock_guard lock(Sync().mutex); Signal(*state_, 0); }
    void Reset() override { std::lock_guard lock(Sync().mutex); state_->signaled = false; }
    void Pulse() override {
        std::lock_guard lock(Sync().mutex);
        state_->signaled = true;
        Dispatch(); // Satisfy only waits already queued while the pulse exists.
        state_->signaled = false;
    }
};
class NxSemaphore final : public Object<Semaphore> {
public:
    NxSemaphore(int count, int maximum) : Object(std::make_shared<State>(Kind::Semaphore)) {
        state_->count = count; state_->maximum = maximum;
    }
    bool Release(int count, int* previous) override {
        std::lock_guard lock(Sync().mutex);
        if (count <= 0 || count > state_->maximum - state_->count) return false;
        if (previous) *previous = state_->count;
        state_->count += count;
        Dispatch();
        return true;
    }
};
class NxMutant final : public Object<Mutant> {
public:
    explicit NxMutant(bool owned) : Object(std::make_shared<State>(Kind::Mutant)) {
        if (owned) { auto& thread = Current(); state_->owner = thread.id; state_->recursion = 1; }
        std::lock_guard lock(Sync().mutex);
        Sync().mutants.push_back(state_);
    }
    bool Release() override {
        auto& caller = Current();
        std::lock_guard lock(Sync().mutex);
        return Signal(*state_, caller.id);
    }
};

struct TimerControl {
    explicit TimerControl(std::shared_ptr<State> value) : signal(std::move(value)) {}
    std::shared_ptr<State> signal;
    std::mutex mutex;
    std::condition_variable changed;
    std::weak_ptr<TimerQueueWaitItem> item;
    uint64_t generation = 0;
    unsigned active = 0;
    std::thread::id executing;
    std::function<void()> callback;
};
class NxTimer final : public Object<Timer> {
public:
    explicit NxTimer(bool manual) : Object(std::make_shared<State>(Kind::Event)), control_(std::make_shared<TimerControl>(state_)) {
        state_->manual = manual;
    }
    ~NxTimer() override { Cancel(); }
    bool Cancel() override {
        auto control = control_;
        std::shared_ptr<TimerQueueWaitItem> item;
        {
            std::lock_guard lock(control->mutex);
            ++control->generation;
            item = control->item.lock();
            control->item.reset();
        }
        if (item) item->Disarm();
        std::unique_lock lock(control->mutex);
        if (control->executing != std::this_thread::get_id())
            control->changed.wait(lock, [&] { return !control->active; });
        auto retired=std::move(control->callback);
        lock.unlock();
        retired={}; // Release guest thread ownership outside the timer lock.
        return true; // Cancellation preserves an already signaled timer.
    }
    bool CancelAndReadState(uint32_t* output) {
        if(!Cancel())return false;
        if(output){std::lock_guard lock(Sync().mutex);*output=state_->signaled?1:0;}
        return true; // Snapshot under the same lock as waits; do not consume it.
    }
    bool SetOnceAfter(rex::chrono::hundrednanoseconds delay, std::function<void()> callback) override {
        return SetOnceAt(GClock_::now() + delay, std::move(callback));
    }
    bool SetOnceAt(WClock_::time_point due, std::function<void()> callback) override {
        return SetOnceAt(ufc3::nx::TimerQueueDeadline<GClock_,WClock_>(due), std::move(callback));
    }
    bool SetOnceAt(GClock_::time_point due, std::function<void()> callback) override {
        return Configure(due, std::chrono::milliseconds::zero(), std::move(callback));
    }
    bool SetRepeatingAfter(rex::chrono::hundrednanoseconds delay, std::chrono::milliseconds period, std::function<void()> callback) override {
        return SetRepeatingAt(GClock_::now() + delay, period, std::move(callback));
    }
    bool SetRepeatingAt(WClock_::time_point due, std::chrono::milliseconds period, std::function<void()> callback) override {
        return SetRepeatingAt(ufc3::nx::TimerQueueDeadline<GClock_,WClock_>(due), period, std::move(callback));
    }
    bool SetRepeatingAt(GClock_::time_point due, std::chrono::milliseconds period, std::function<void()> callback) override {
        if (period <= std::chrono::milliseconds::zero()) return false;
        return Configure(due, period, std::move(callback));
    }
private:
    bool Configure(GClock_::time_point due, std::chrono::milliseconds period, std::function<void()> callback) {
        Cancel();
        auto control = control_;
        uint64_t generation;
        { std::lock_guard lock(control->mutex); generation = ++control->generation;control->callback=std::move(callback); }
        { std::lock_guard lock(Sync().mutex); state_->signaled = false; }
        auto fire = [control, generation](void*) {
            std::function<void()> callback;
            {
                std::lock_guard lock(control->mutex);
                if (generation != control->generation) return;
                ++control->active;
                control->executing = std::this_thread::get_id();
                callback=control->callback;
            }
            struct Finished {
                std::shared_ptr<TimerControl> control;
                ~Finished() {
                    std::lock_guard lock(control->mutex);
                    if (!--control->active) control->executing = {};
                    control->changed.notify_all();
                }
            } finished{control};
            { std::lock_guard lock(Sync().mutex); control->signal->signaled = true; Dispatch(); }
            // As with the SDK POSIX backend, this host callback runs on the
            // timer queue. XTimer uses it to enqueue the guest APC separately.
            if (callback) callback();
        };
        auto item = period == std::chrono::milliseconds::zero()
            ? QueueTimerOnce(std::move(fire), nullptr, due)
            : QueueTimerRecurring(std::move(fire), nullptr, due, period);
        bool keep;
        {
            std::lock_guard lock(control->mutex);
            keep = control->generation == generation;
            if (keep) control->item = item;
        }
        if (!keep) { if (auto task = item.lock()) task->Disarm(); }
        return keep;
    }
    std::shared_ptr<TimerControl> control_;
};

u64 AllowedCores() {
    u64 result = 0;
    if (R_FAILED(svcGetInfo(&result, InfoType_CoreMask, CUR_PROCESS_HANDLE, 0)) || !result) std::abort();
    return result;
}
int HostPriority(int32_t priority) {
    (void)priority;  // logical SDK priority is retained in State::sdk_priority
    u64 allowed = 0;
    if (R_FAILED(svcGetInfo(&allowed, InfoType_PriorityMask, CUR_PROCESS_HANDLE, 0))) std::abort();
    const int host = ufc3::nx::scheduler::WorkerPriority(allowed);
    if (host < 0) { REXLOG_ERROR("Horizon preemptive worker priority 0x3B is not permitted"); std::abort(); }
    return host;
}
class NxThread final : public Thread, public Access {
public:
    explicit NxThread(std::shared_ptr<State> state) : state_(state.get()), owner_(std::move(state)) {}
    explicit NxThread(State* state) : state_(state) {}
    void* native_handle() const override { return state_; }
    std::shared_ptr<State> Shared() const override {
        if (owner_) return owner_;
        std::lock_guard lock(Sync().mutex);
        for (auto& state : Sync().threads) if (state.get() == state_) return state;
        return nullptr;
    }
    uint32_t system_id() const override { return static_cast<uint32_t>(state_->id); }
    int32_t priority() override { std::lock_guard lock(Sync().mutex); return state_->sdk_priority; }
    void set_priority(int32_t priority) override {
        int host = HostPriority(priority);
        std::lock_guard lock(Sync().mutex);
        if (state_->service_priority>=0) host=state_->service_priority;
        if (state_->native && R_SUCCEEDED(svcSetThreadPriority(state_->native->handle, host))) state_->sdk_priority = priority;
        else REXLOG_ERROR("Cannot set Horizon thread priority");
    }
    uint64_t affinity_mask() override {
        std::lock_guard lock(Sync().mutex);
        s32 preferred; u64 mask = 0;
        if (state_->native) svcGetThreadCoreMask(&preferred, &mask, state_->native->handle);
        return mask;
    }
    void set_affinity_mask(uint64_t mask) override {
        if (!mask || (mask & ~AllowedCores())) { REXLOG_ERROR("Thread affinity outside allowed Horizon cores"); return; }
        std::lock_guard lock(Sync().mutex);
        if (!state_->native || R_FAILED(svcSetThreadCoreMask(state_->native->handle, -1, static_cast<u32>(mask))))
            REXLOG_ERROR("Cannot set Horizon thread affinity");
    }
    void QueueUserCallback(std::function<void()> callback) override {
        if (!callback) return;
        std::lock_guard lock(Sync().mutex);
        if (state_->exited) return;
        state_->callbacks.push_back(std::move(callback));
        Dispatch();
    }
    bool Resume(uint32_t* previous) override {
        std::lock_guard lock(Sync().mutex);
        if (!state_->native || state_->exited) return false;
        if (previous) *previous = state_->suspended;
        if (!state_->suspended) return true;
        if (state_->suspended > 1) { --state_->suspended; return true; }
        Result rc = 0;
        if (!state_->started) rc = threadStart(state_->native);
        else if (state_->kernel_paused) rc = threadResume(state_->native);
        if (R_FAILED(rc)) return false;
        state_->started = true; state_->kernel_paused = false; state_->suspended = 0;
        Dispatch();
        return true;
    }
    bool Suspend(uint32_t* previous) override {
        auto& caller = Current();
        auto global = global_critical_region::AcquireDirect();
        std::unique_lock lock(Sync().mutex);
        if (!state_->native || state_->exited || state_->suspended == UINT32_MAX) return false;
        if (previous) *previous = state_->suspended;
        if (state_->id == caller.id) {
            // Release the global critical region before sleeping so another
            // SDK thread can enter the kernel and resume this thread.
            ++state_->suspended;
            global.unlock();
            Sync().changed.wait(lock, [&] { return state_->suspended == 0; });
            return true;
        }
        if (!state_->suspended && state_->started) {
            if (!envIsSyscallHinted(0x32) || R_FAILED(threadPause(state_->native))) return false;
            state_->kernel_paused = true;
        }
        ++state_->suspended;
        return true;
    }
    void Terminate(int exit_code) override;
private:
    State* state_;
    std::shared_ptr<State> owner_;
};
void CloseNative(State& state) {
    if (!state.owned || !state.native || state.closed) return;
    if (R_FAILED(threadClose(state.native))) { rex::FlushLogging(); svcExitProcess(); }
    state.native = nullptr; state.closed = state.exited = true;
}
State::~State() {
    if (owned && native && !closed) {
        if (started && R_FAILED(waitSingleHandle(native->handle, 0))) svcExitProcess();
        CloseNative(*this);
    }
}
State& Current() {
    if (current) return *current;
    auto state = std::make_shared<State>(Kind::Thread);
    state->id = Identity(); state->native = threadGetSelf(); state->started = true;
    state->view = std::make_unique<NxThread>(state.get());
    { std::lock_guard lock(Sync().mutex); Sync().threads.push_back(state); }
    current = state.get();
    threadTlsSet(NativeTlsSlot(), current);
    return *current;
}
[[noreturn]] void ExitCurrent(int) {
    auto& state = Current();
    state.entry = {}; // No C++ unwinding is promised by Thread::Exit.
    ::threadExit();
}
void NxThread::Terminate(int exit_code) {
    if (state_->id == Identity()) ExitCurrent(exit_code);
    // Horizon has no arbitrary-thread termination SVC. Returning here would
    // report a termination that never occurred and allow live code to unload.
    REXLOG_ERROR("Cross-thread forced termination requires a cooperative guest shutdown path");
    rex::FlushLogging();
    svcExitProcess();
}
void Entry(void* pointer) {
    auto& state = *static_cast<State*>(pointer);
    current = &state;
    threadTlsSet(NativeTlsSlot(), &state);
    try { state.entry(); }
    catch (const std::exception& error) { REXLOG_ERROR("Uncaught native worker exception: {}", error.what()); std::abort(); }
    catch (...) { std::abort(); }
    state.entry = {};
    // libnx invokes the TLS destructor and signals the kernel thread object.
}
void Collect() {
    auto& hub = Sync();
    std::lock_guard lock(hub.mutex);
    for (auto& state : hub.threads) {
        if (!state->owned || state->closed || !state->native) continue;
        if (!state->started || R_SUCCEEDED(waitSingleHandle(state->native->handle, 0))) {
            // Unstarted objects are still owned by their public Thread wrapper.
            if (!state->started && state.use_count() != 1) continue;
            CloseNative(*state);
        }
    }
    std::erase_if(hub.threads, [](auto& state) { return state->exited && state.use_count() == 1; });
}
}

void EnableAffinityConfiguration() { (void)AllowedCores(); REXLOG_INFO("[sync-targeted] per-record object wakeups; global wait-all consumption and APC ordering retained"); }
extern "C" size_t Ufc3SampleCpu(Ufc3CpuSample* output,size_t capacity){
    if(!output||!capacity)return 0;
    size_t count=0;
    static size_t cursor=0;
    // Serialize with the SDK's suspend/resume and handle collection. No locks,
    // logging, memory allocation or file calls are taken while a target is paused.
    std::lock_guard lock(Sync().mutex);
    auto& threads=Sync().threads;
    for(size_t tried=0;tried<threads.size()&&count<capacity;++tried){
        if(cursor>=threads.size())cursor=0;
        const auto& target=threads[cursor++];
        if(!target->native||!target->started||target->suspended||target->kernel_paused||target->exited||target->closed)continue;
        const Handle handle=target->native->handle;
        u64 cpu_ticks=UINT64_MAX;
        if(R_FAILED(svcGetInfo(&cpu_ticks,InfoType_ThreadTickCount,handle,UINT64_MAX)) &&
           R_FAILED(svcGetInfo(&cpu_ticks,InfoType_ThreadTickCountDeprecated,handle,UINT64_MAX)))cpu_ticks=UINT64_MAX;
        if(R_FAILED(svcSetThreadActivity(handle,ThreadActivity_Paused)))continue;
        ThreadContext context{};
        const Result captured=svcGetThreadContext3(&context,handle);
        const Result resumed=svcSetThreadActivity(handle,ThreadActivity_Runnable);
        if(R_SUCCEEDED(captured)&&R_SUCCEEDED(resumed))output[count++]={target->id,context.pc.x,context.lr,cpu_ticks};
    }
    return count;
}
void MaybeYield() { svcSleepThread(0); std::atomic_thread_fence(std::memory_order_seq_cst); }
void SyncMemory() { std::atomic_thread_fence(std::memory_order_seq_cst); }
void Sleep(std::chrono::microseconds duration) {
    if (duration.count() <= 0) { MaybeYield(); return; }
    constexpr auto max = INT64_MAX / 1000;
    svcSleepThread(duration.count() > max ? INT64_MAX : duration.count() * 1000);
}
SleepResult AlertableSleep(std::chrono::microseconds duration) {
    const auto milliseconds = std::chrono::ceil<std::chrono::milliseconds>(std::max(duration, std::chrono::microseconds::zero()));
    return Await({}, false, true, milliseconds).first == WaitResult::kUserCallback ? SleepResult::kAlerted : SleepResult::kSuccess;
}
TlsHandle AllocateTlsHandle() {
    std::lock_guard lock(Sync().mutex);
    auto& hub = Sync();
    if (hub.next_tls == kInvalidTlsHandle) return kInvalidTlsHandle;
    const auto handle = hub.next_tls++;
    hub.tls_handles.insert(handle);
    return handle;
}
bool FreeTlsHandle(TlsHandle handle) {
    std::lock_guard lock(Sync().mutex);
    if (!Sync().tls_handles.erase(handle)) return false;
    for (auto& state : Sync().threads) state->tls.erase(handle);
    return true;
}
uintptr_t GetTlsValue(TlsHandle handle) {
    auto& state = Current();
    std::lock_guard lock(Sync().mutex);
    if (!Sync().tls_handles.contains(handle)) return 0;
    const auto it = state.tls.find(handle);
    return it == state.tls.end() ? 0 : it->second;
}
bool SetTlsValue(TlsHandle handle, uintptr_t value) {
    auto& state = Current();
    std::lock_guard lock(Sync().mutex);
    if (!Sync().tls_handles.contains(handle)) return false;
    state.tls[handle] = value;
    return true;
}
WaitResult Wait(WaitHandle* handle, bool alertable, std::chrono::milliseconds timeout) {
    return Await({Of(handle)}, false, alertable, timeout).first;
}
std::pair<WaitResult, size_t> WaitMultiple(WaitHandle* handles[], size_t count, bool all, bool alertable,
                                        std::chrono::milliseconds timeout) {
    if (!handles || !count || count > 64) return {WaitResult::kFailed, 0};
    std::vector<std::shared_ptr<State>> states;
    states.reserve(count);
    for (size_t i = 0; i < count; ++i) states.push_back(Of(handles[i]));
    return Await(std::move(states), all, alertable, timeout);
}
WaitResult SignalAndWait(WaitHandle* signal, WaitHandle* wait, bool alertable, std::chrono::milliseconds timeout) {
    auto state = Of(signal);
    if (!state) return WaitResult::kFailed;
    return Await({Of(wait)}, false, alertable, timeout, std::move(state)).first;
}
std::unique_ptr<Event> Event::CreateManualResetEvent(bool initial) { return std::make_unique<NxEvent>(true, initial); }
std::unique_ptr<Event> Event::CreateAutoResetEvent(bool initial) { return std::make_unique<NxEvent>(false, initial); }
std::unique_ptr<Semaphore> Semaphore::Create(int initial, int maximum) {
    if (initial < 0 || maximum <= 0 || initial > maximum) return nullptr;
    return std::make_unique<NxSemaphore>(initial, maximum);
}
std::unique_ptr<Mutant> Mutant::Create(bool initial) { return std::make_unique<NxMutant>(initial); }
std::unique_ptr<Timer> Timer::CreateManualResetTimer() { return std::make_unique<NxTimer>(true); }
std::unique_ptr<Timer> Timer::CreateSynchronizationTimer() { return std::make_unique<NxTimer>(false); }
std::unique_ptr<Thread> Thread::Create(CreationParameters parameters, std::function<void()> entry) {
    if (!entry || parameters.stack_size > SIZE_MAX - 0xfff) return nullptr;
    Collect();
    NativeTlsSlot();
    auto state = std::make_shared<State>(Kind::Thread);
    state->owned = true; state->entry = std::move(entry); state->sdk_priority = parameters.initial_priority;
    state->suspended = parameters.create_suspended ? 1 : 0;
    state->view = std::make_unique<NxThread>(state.get());
    state->native = &state->storage;
    const auto size = (std::max(parameters.stack_size, size_t(65536)) + 0xfff) & ~size_t(0xfff);
    const auto rc = threadCreate(state->native, Entry, state.get(), nullptr, size, HostPriority(parameters.initial_priority), -2);
    if (R_FAILED(rc)) {
        state->native = nullptr;
        const auto heap=mallinfo();
        size_t live=0,exited=0,reserved=0;
        { std::lock_guard lock(Sync().mutex);
          for(const auto& t:Sync().threads)if(t->owned&&t->native&&!t->closed){
            ++live;exited+=t->exited;reserved+=t->native->stack_sz;
          }
        }
        REXLOG_ERROR("Horizon thread creation failed: {:08X}; requested={} KiB live={} exiting={} reserved-stacks={} MiB heap-used={} MiB heap-free={} MiB; original failure retained",rc,size>>10,live,exited,reserved>>20,heap.uordblks>>20,heap.fordblks>>20);
        return nullptr;
    }
    const uint64_t cores = AllowedCores();
    if (R_FAILED(svcSetThreadCoreMask(state->native->handle, -1, cores))) {
        CloseNative(*state); REXLOG_ERROR("Cannot assign allowed Horizon worker cores"); return nullptr;
    }
    if (R_FAILED(svcGetThreadId(&state->id, state->native->handle))) { CloseNative(*state); return nullptr; }
    auto object = std::make_unique<NxThread>(state);
    try { std::lock_guard lock(Sync().mutex); Sync().threads.push_back(state); }
    catch (...) { CloseNative(*state); throw; }
    if (!parameters.create_suspended) {
        std::lock_guard lock(Sync().mutex);
        if (R_FAILED(threadStart(state->native))) { CloseNative(*state); return nullptr; }
        state->started = true;
    }
    return object;
}
Thread* Thread::GetCurrentThread() { return Current().view.get(); }
void Thread::Exit(int code) { ExitCurrent(code); }
void set_current_thread_name(std::string_view name) { Thread::GetCurrentThread()->set_name(std::string(name)); }
// Atomically observe/change event state for Xbox Set/Reset/Pulse/Query.
// Query must not consume an auto-reset signal or race a waiter by re-setting it.
uint32_t ExchangeEventState(Event* event, unsigned action) {
    auto state = Of(event);
    if (!state || state->kind != Kind::Event || action > 3) std::abort();
    std::lock_guard lock(Sync().mutex);
    const uint32_t previous = state->signaled ? 1 : 0;
    if (action == 0 || action == 2) Signal(*state, 0);
    if (action == 1 || action == 2) state->signaled = false;
    return previous;
}
} // namespace rex::thread

namespace ufc3::nx {
bool ShutdownNativeThreads() {
    using namespace rex::thread;
    Collect();
    std::lock_guard lock(Sync().mutex);
    for (auto& state : Sync().threads)
        if ((state->owned && !state->closed) || (!state->owned && !state->exited && state.get() != current)) return false;
    if (!Sync().waits.empty()) return false;
    threadTlsSet(NativeTlsSlot(), nullptr);
    threadTlsFree(NativeTlsSlot());
    current = nullptr;
    Sync().threads.clear();
    Sync().tls_handles.clear();
    Sync().mutants.clear();
    return true;
}
}

namespace rex::thread {
#include "guest_suspend_bridge.inc"
bool ConfigureAudioServiceThread(Thread* thread,bool decoder) {
    auto state=Of(thread);
    if (!state) return false;
    u64 priorities=0;
    if (R_FAILED(svcGetInfo(&priorities,InfoType_PriorityMask,CUR_PROCESS_HANDLE,0))) return false;
    const int wanted=ufc3::nx::scheduler::AudioServicePriority(priorities,decoder);
    const u64 cores=AllowedCores();
    if (wanted<0) return false;
    s32 actual=-1;u64 mask=0;Result priority_rc=1,affinity_rc=1;
    {
        std::lock_guard lock(Sync().mutex);
        if (!state->native || state->closed || state->exited) return false;
        priority_rc=svcSetThreadPriority(state->native->handle,wanted);
        affinity_rc=svcSetThreadCoreMask(state->native->handle,-1,cores);
        if (R_SUCCEEDED(priority_rc)) state->service_priority=wanted;
        svcGetThreadPriority(&actual,state->native->handle);
        s32 preferred=0;svcGetThreadCoreMask(&preferred,&mask,state->native->handle);
    }
    const bool okay=R_SUCCEEDED(priority_rc) && R_SUCCEEDED(affinity_rc) && actual==wanted && mask==cores;
    REXLOG_INFO("Audio service native scheduling: {} priority {} cores {:X} ({})",decoder?"decoder":"producer",actual,mask,okay?"PASS":"FALLBACK");
    return okay;
}

uint64_t SwitchCoreMaskForGuestCpu(uint32_t cpu) {
    return ufc3::nx::scheduler::GuestCore(AllowedCores(),cpu);
}
bool CancelNativeTimerWithState(Timer* timer,uint32_t* output) {
    auto* native=dynamic_cast<NxTimer*>(timer);
    return native&&native->CancelAndReadState(output);
}
}
