#pragma once

// Compile-time diagnostic for single-GPU CUDA --follow runs with the
// ordinary (non-deferred) doorbell. The two clocks are never subtracted.
#include <atomic>
#include <chrono>
#include <cstdio>

namespace strata::poly::bell_timing {
using Tick = std::chrono::steady_clock;
using Count = unsigned long long;
inline std::atomic<Count> jobs{}, experts{}, host_ns{}, ready_ns{}, batches{}, tail_ns{};
inline thread_local bool observing = false;
inline thread_local Tick::time_point last;

inline Count ns(Tick::time_point a, Tick::time_point b) {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(b - a).count();
}

struct Observe {
    Tick::time_point start = Tick::now();
    int n = 0;
    Observe() {
        last = start;
        observing = true;
    }
    ~Observe() {
        const auto end = Tick::now();
        observing = false;
        if (!n) return;
        ++jobs;
        experts += n;
        host_ns += ns(start, end);
        if (last != start) ready_ns += ns(start, last);
    }
};

// Defined in kernels.cu. One sample per single-block add kernel.
bool snapshot(Count* values);

inline void boundary(bool report) {
    Count gpu[3]{};
    const bool ok = snapshot(gpu);
    const auto j = jobs.exchange(0), e = experts.exchange(0), h = host_ns.exchange(0);
    const auto r = ready_ns.exchange(0), b = batches.exchange(0), t = tail_ns.exchange(0);
    if (!ok) std::fprintf(stderr, "bell timing: GPU counter read failed\n");
    if (report)
        std::fprintf(stderr, "bell timing: jobs=%llu experts=%llu host_ns=%llu ready_ns=%llu "
                     "batches=%llu tail_ns=%llu waits=%llu wait_ns=%llu max_ns=%llu\n",
                     j, e, h, r, b, t, gpu[0], gpu[1], gpu[2]);
}
}  // namespace strata::poly::bell_timing
