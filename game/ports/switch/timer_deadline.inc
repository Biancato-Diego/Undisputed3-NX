// WinSystemClock uses signed 100ns FILETIME ticks; the queue uses signed ns.
// Never convert a negative centuries-long delta to nanoseconds. Saturate a
// future deadline before multiplying, and make every expired deadline due now.
namespace ufc3::nx {
constexpr int64_t TimerSteadyDeadlineNs(int64_t due_ticks,uint64_t wall_now_ticks,
                                        int64_t steady_now_ns) {
    if(due_ticks<=0||uint64_t(due_ticks)<=wall_now_ticks)return steady_now_ns;
    const uint64_t delta=uint64_t(due_ticks)-wall_now_ticks;
    const uint64_t room=uint64_t(INT64_MAX)-uint64_t(steady_now_ns);
    if(delta>room/100)return INT64_MAX;
    return int64_t(uint64_t(steady_now_ns)+delta*100);
}
template<class QueueClock,class WallClock>
typename QueueClock::time_point TimerQueueDeadline(typename WallClock::time_point due) {
    using Tick=std::chrono::duration<int64_t,std::ratio<1,10000000>>;
    using Ns=std::chrono::nanoseconds;
    const auto wall_now=WallClock::now();const auto queue_now=QueueClock::now();
    const int64_t ticks=std::chrono::duration_cast<Tick>(due.time_since_epoch()).count();
    const uint64_t now_ticks=uint64_t(std::chrono::duration_cast<Tick>(wall_now.time_since_epoch()).count());
    const int64_t now_ns=std::chrono::duration_cast<Ns>(queue_now.time_since_epoch()).count();
    const int64_t when=TimerSteadyDeadlineNs(ticks,now_ticks,now_ns);
    return typename QueueClock::time_point(std::chrono::duration_cast<typename QueueClock::duration>(Ns(when)));
}
}
