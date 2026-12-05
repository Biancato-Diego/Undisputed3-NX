// Independent of SDK locks, UI presentation and log mutexes. Only the
// emergency writer is used on timeout, followed by process reclamation.
class StartupWatchdog {
 public:
    enum Stage : uint32_t { Setup, Preflight, Graphics, Launch, Applet, Paint, MainWait, Input, Sleep };
    StartupWatchdog() {
        if (R_FAILED(svcGetThreadPriority(&main_priority_, CUR_THREAD_HANDLE))) Stop("watchdog priority query");
        u64 mask=0;
        if (R_FAILED(svcGetInfo(&mask,InfoType_CoreMask,CUR_PROCESS_HANDLE,0)) || !mask) Stop("watchdog cores");
        deadline_.store(armGetSystemTick()+armNsToTicks(5000000ull));
        if (R_FAILED(threadCreate(&thread_, Run, this, nullptr, 64*1024, main_priority_, -2))) Stop("watchdog create");
        if (R_FAILED(svcSetThreadCoreMask(thread_.handle,-1,mask)) || R_FAILED(threadStart(&thread_))) Stop("watchdog start");
        const auto end=armGetSystemTick()+armNsToTicks(1000000000ull);
        while (!probe_.load(std::memory_order_acquire) && armGetSystemTick()<end) svcSleepThread(1000000);
        if (!probe_.load(std::memory_order_acquire)) Stop("independent watchdog dispatch test");
        Arm(120,Setup);
        REXLOG_INFO("Independent Horizon watchdog dispatch: PASS (native priority {}, allowed cores {:X})",main_priority_,mask);
    }
    ~StartupWatchdog() {
        stop_.store(true,std::memory_order_release);
        threadWaitForExit(&thread_); threadClose(&thread_);
    }
    void Arm(uint32_t seconds, Stage stage) {
        stage_.store(stage,std::memory_order_relaxed);
        deadline_.store(armGetSystemTick()+armNsToTicks(uint64_t(seconds)*1000000000ull),std::memory_order_release);
        armed_.store(true,std::memory_order_release);
    }
    void SetStage(Stage stage) { stage_.store(stage,std::memory_order_relaxed); }
    void RestoreMainPriority() {
        if (R_FAILED(svcSetThreadPriority(CUR_THREAD_HANDLE,main_priority_))) Stop("restore UI priority");
    }
 private:
    static void Run(void* data) {
        auto& self=*static_cast<StartupWatchdog*>(data);
        for (;;) {
            if (self.stop_.load(std::memory_order_acquire)) return;
            if (armGetSystemTick()>=self.deadline_.load(std::memory_order_acquire)) {
                if (!self.armed_.load(std::memory_order_acquire)) {
                    self.probe_.store(true,std::memory_order_release);
                } else {
                    constexpr const char* reasons[]{"watchdog_setup","watchdog_preflight","watchdog_graphics",
                        "watchdog_launch","watchdog_applet","watchdog_paint","watchdog_main_wait","watchdog_input","watchdog_sleep"};
                    const uint32_t stage=self.stage_.load(std::memory_order_relaxed);
                    ufc3::nx::RecordNativeTermination(reasons[stage<9?stage:0],stage,
                        reinterpret_cast<uintptr_t>(__builtin_return_address(0)));
                    svcExitProcess();
                }
            }
            svcSleepThread(self.probe_.load(std::memory_order_relaxed)?100000000:1000000);
        }
    }
    ::Thread thread_{};
    s32 main_priority_=0x2C;
    std::atomic<uint64_t> deadline_{0};
    std::atomic<uint32_t> stage_{Setup};
    std::atomic<bool> stop_{false}, probe_{false}, armed_{false};
};
