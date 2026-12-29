// Optional wall timers for a single decoder thread. No extra stream barriers.
#pragma once

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

namespace strata::poly::swap_profile {

inline bool flag(const char* name) {
    const char* v = std::getenv(name);
    return v && v[0] == '1' && v[1] == '\0';
}

inline bool enabled() {
    static const bool value = flag("STRATA_POLY_SWAP_PROFILE");
    return value;
}

struct Counters {
    int kicks = 0, hits = 0, shape = 0, state = 0, fallback = 0;
    int64_t kick_ns = 0, take_ns = 0, wait_ns = 0, fallback_ns = 0;
    int64_t bell_ns = 0, sync_ns = 0, use_ns = 0;
};

inline thread_local Counters totals;

class Timer {
    using Clock = std::chrono::steady_clock;
    int64_t* dst_ = nullptr;
    Clock::time_point start_{};

public:
    explicit Timer(int64_t Counters::*field) {
        if (enabled()) {
            dst_ = &(totals.*field);
            start_ = Clock::now();
        }
    }
    ~Timer() {
        if (dst_) *dst_ += std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start_).count();
    }
    Timer(const Timer&) = delete;
    Timer& operator=(const Timer&) = delete;
};

// Capture deltas only for the same interval as the engine's decode_ms.
template <typename Stats>
void report(const Counters& before, const Stats& a, const Stats& b, int64_t tokens, double decode_ms) {
    const auto& c = totals;
    std::fprintf(stderr,
        "poly-swap-profile tokens=%lld decode_ms=%.3f kicks=%d hits=%d shape=%d state=%d fallback=%d "
        "kick_ms=%.4f take_ms=%.4f wait_ms=%.4f fallback_ms=%.4f bell_ms=%.4f sync_ms=%.4f use_ms=%.4f "
        "cpu_ms=%.4f route_wait_ms=%.4f stage_wait_ms=%.4f gpu_experts=%lld cpu_experts=%lld "
        "htod_bytes=%lld htod_count=%lld swapped=%lld\n",
        (long long) tokens, decode_ms, c.kicks - before.kicks, c.hits - before.hits,
        c.shape - before.shape, c.state - before.state, c.fallback - before.fallback,
        (c.kick_ns - before.kick_ns) / 1e6, (c.take_ns - before.take_ns) / 1e6,
        (c.wait_ns - before.wait_ns) / 1e6, (c.fallback_ns - before.fallback_ns) / 1e6,
        (c.bell_ns - before.bell_ns) / 1e6, (c.sync_ns - before.sync_ns) / 1e6,
        (c.use_ns - before.use_ns) / 1e6, b.cpu_ms - a.cpu_ms,
        b.route_wait_ms - a.route_wait_ms, b.stage_wait_ms - a.stage_wait_ms,
        (long long) (b.gpu_experts - a.gpu_experts), (long long) (b.cpu_experts - a.cpu_experts),
        (long long) (b.htod_bytes - a.htod_bytes), (long long) (b.htod_count - a.htod_count),
        (long long) (b.swapped_experts - a.swapped_experts));
}

}  // namespace strata::poly::swap_profile
