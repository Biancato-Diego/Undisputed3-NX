  bool VerifyCompilerUnderLoad() {
    std::atomic<bool> stop{false}, policy_ok{true};
    std::atomic<uint32_t> ready{0};
    std::array<std::unique_ptr<rex::thread::Thread>,3> workers;
    struct Join {
      std::atomic<bool>& stop;
      decltype(workers)& threads;
      ~Join() {
        stop.store(true,std::memory_order_release);
        for (auto& thread:threads) if (thread && rex::thread::Wait(thread.get(),false,std::chrono::seconds(3))!=rex::thread::WaitResult::kSuccess) {
          REXLOG_ERROR("Native compiler load-test worker did not stop"); rex::FlushLogging(); svcExitProcess();
        }
      }
    } join{stop,workers};
    constexpr int32_t priorities[]{17,31,-2};
    for (uint32_t i=0;i<workers.size();++i) {
      rex::thread::Thread::CreationParameters params;
      params.stack_size=65536; params.initial_priority=priorities[i];
      workers[i]=rex::thread::Thread::Create(params,[&] {
        s32 native_priority=-1;
        if (R_FAILED(svcGetThreadPriority(&native_priority,CUR_THREAD_HANDLE)) || native_priority!=0x3B)
          policy_ok.store(false,std::memory_order_relaxed);
        ready.fetch_add(1,std::memory_order_release);
        // Deliberately no sleep/SVC yield: this reproduces a busy guest CPU.
        while (!stop.load(std::memory_order_acquire)) __asm__ __volatile__("yield");
      });
      if (!workers[i] || workers[i]->priority()!=priorities[i]) return false;
    }
    const auto deadline=Clock::now()+std::chrono::seconds(2);
    while (ready.load(std::memory_order_acquire)!=workers.size() && Clock::now()<deadline)
      svcSleepThread(1000000);
    if (ready.load(std::memory_order_acquire)!=workers.size()) return false;
    auto& compiler=static_cast<rex::deko3d::ProveedorDeko3d*>(provider_.get())->compilador();
    const auto start=Clock::now();
    const auto result=compiler.Compilar(false,"#version 460\nlayout(location=0) out vec4 color; void main(){color=vec4(0.25,0.5,0.75,1.0);}\n");
    const double milliseconds=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
    const bool okay=policy_ok.load() && result.ok && result.dksh.size()>=32 &&
      std::memcmp(result.dksh.data(),"DKSH",4)==0 && milliseconds<5000;
    REXLOG_INFO("Native shader compiler under three busy guest workers / real Horizon priority / logical priority preservation: {} ({:.1f} ms)",okay ? "PASS" : "FAIL",milliseconds);
    return okay;
  }
