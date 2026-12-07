from prepare_material_formats import once
def patch(t):
 a=t.index('      case xenos::PM4_WAIT_REG_MEM:');b=t.index('      case xenos::PM4_REG_RMW:',a)
 section=t[a:b]
 section=once(section,'const auto yield_until = start + std::chrono::milliseconds(1);',
              'const auto yield_until = start + std::chrono::microseconds(50);')
 section=once(section,'// The first millisecond yielding instead of sleeping:',
              '// Yield briefly (50 us), then sleep with the predicate rechecked:')
 section=once(section,'        bool waited = false;','        bool waited = false;\n        uint64_t measured_sleep_ns=0;uint32_t measured_polls=0,measured_sleeps=0;')
 section=once(section,'        for (;;) {','        for (;;) {\n          ++measured_polls;')
 section=once(section,'            rex::thread::Sleep(std::chrono::microseconds(100));','''            const auto sleep_started=Clock::now();
            rex::thread::Sleep(std::chrono::microseconds(100));
            measured_sleep_ns+=uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-sleep_started).count());
            ++measured_sleeps;''')
 anchor='          ++reg_mem_waits_;'
 section=once(section,anchor,anchor+'''
          if(reg_mem_waits_<=8||(reg_mem_waits_%120)==0)REXLOG_INFO(
            "[gpu-wait] info={:08X} poll={:08X} ref={:08X} mask={:08X} elapsed-ms={:.3f} sleeps={} actual-sleep-ms={:.3f} polls={}; predicate and timeout unchanged",
            info,poll,reference,mask,double(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count())/1e6,
            measured_sleeps,double(measured_sleep_ns)/1e6,measured_polls);''')
 section=section.replace('predicate and timeout unchanged','predicate and timeout unchanged; spin budget 50us')
 section=section.replace('rex::thread::Sleep(std::chrono::microseconds(100));','rex::thread::Sleep(std::chrono::microseconds(250));')
 section=section.replace('predicate and timeout unchanged; spin budget 50us','predicate and timeout unchanged; spin budget 50us; sleep poll 250us')

 section=section.replace('        const auto yield_until = start + std::chrono::microseconds(50);\n','')
 start=section.index('          // Yield briefly (50 us)')
 end=section.index('\n        }\n        if (waited)',start)
 section=section[:start]+'''          // A single short initial sleep replaces rapid scheduler-yield calls.
          // Later probes retain the bounded interval and original predicate.
          const auto sleep_started=Clock::now();
          rex::thread::Sleep(std::chrono::microseconds(measured_sleeps?250:50));
          measured_sleep_ns+=uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-sleep_started).count());
          ++measured_sleeps;'''+section[end:]
 section=section.replace('spin budget 50us; sleep poll 250us','initial sleep 50us; sleep poll 250us; no yield polling')
 return t[:a]+section+t[b:]
