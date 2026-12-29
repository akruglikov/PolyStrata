// CPU-only exercise of the real ranker. Build in place of the CLI's main.cpp.
#include "engine.hpp"
#include "swap_profile.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <stdexcept>
#include <thread>

namespace strata::poly {

class RankBench final : public Engine {
    uint8_t occupied_ = 1;
    std::vector<uint8_t> resident_;
    std::vector<SwapPair> pairs_;
    std::vector<float> base_;

    void load_geometry() override {}
    void load_layer(int) override {}
    size_t recurrent_floats() const override { return 0; }
    void alloc_caches() override {}
    size_t card_row_bytes() const override { return 0; }
    void save_card_rows(int64_t, int64_t, uint8_t*) override {}
    void load_card_rows(const uint8_t*, int64_t, int64_t, int64_t, int64_t) override {}
    void assign_scratch() override {}
    int widest() const override { return 1; }
    int streams() const override { return 1; }
    void layer_head(Layer&, int, int) override {}
    void layer_tail(Layer&, int, int) override {}
    void output_rows(int, int, float*) override {}
    void route(int, const float*, int32_t, int*, float*, float*) const override {}
    void moe_shared(const Layer&, int, int) override {}
    void save_layer(int, int64_t, uint8_t*) override {}

    void foreground() {
        resident_.assign(recent_.size(), 0);
        for (size_t il = 0; il < layers_.size(); ++il)
            for (int e = 0; e < n_expert_; ++e)
                if (layers_[il].slot[e]) resident_[il * n_expert_ + e] = 1;
        rank_swaps_fast(recent_, resident_, coming_, n_swap_, pairs_);
    }

public:
    RankBench() {
        n_layer_ = 40;
        n_moe_ = n_layer_ + 1;
        n_expert_ = 256;
        draft_ = true;
        opt_.draft_cache_boost = 3.0f;
        n_trade_ = 2;
        layers_.resize(n_moe_);
        std::mt19937 gen(5060);
        // Match the two tuned .18 runs' resident count, with synthetic placement.
        int remaining = n_moe_ * n_expert_;
        int slots = 3769;
        for (int il = 0; il < n_moe_; ++il) {
            auto& layer = layers_[il];
            layer.trade = il % n_trade_;
            for (int e = 0; e < n_expert_; ++e) {
                const bool resident = (int) (gen() % remaining--) < slots;
                layer.slot.push_back(resident ? &occupied_ : nullptr);
                slots -= resident;
                cached_ += resident;
                base_.push_back((gen() % 32) * 0.125f);
                prior_.push_back(gen() % 1000);
            }
        }
        coming_.resize(base_.size());
        n_swap_ = 4;
        start_async_ranker();
    }

    ~RankBench() override {
        stop_async_ranker();
        n_swap_ = 0;  // This fixture has no GPU swap slots.
    }

    // A measured gap lets the worker run before take. Exclude that interval in both modes.
    void run(const char* scenario, int hit_every, int steps, bool verify, int requests = 1, int gap_us = 0) {
        const bool sync = swap_profile::flag("STRATA_POLY_SYNC_RANK");
        const auto before = swap_profile::totals;
        int hits = 0;
        uint64_t checksum = 0;
        using Clock = std::chrono::steady_clock;
        Clock::duration excluded{};
        const auto t0 = Clock::now();
        for (int i = 0; i < steps; ++i) {
            recent_ = base_;
            recent_[(i * 47u) % recent_.size()] += 6.0f;
            const bool match = hit_every > 0 && i % hit_every == 0;
            const int written = 1 + i % 4;
            for (int j = 1; j < requests; ++j) kick_async_rank(written + j);
            kick_async_rank((match || i % 2) ? written : written + 1);
            if (gap_us) {
                const auto start = Clock::now();
                const auto until = start + std::chrono::microseconds(gap_us);
                while (Clock::now() < until) std::this_thread::yield();
                excluded += Clock::now() - start;
            }
            const float keep = std::exp2(-(float) written / (float) swap_half());
            for (float& r : recent_) r *= keep;
            if (!match && i % 2) recent_.back() += 1.0f;
            const bool used = take_async_rank(written, n_swap_, pairs_);
            if (used != (match && !sync)) throw std::runtime_error("unexpected reuse");
            hits += used;
            if (!used) foreground();
            if (pairs_.size() != (size_t) n_swap_) throw std::runtime_error("missing swaps");
            if (verify && used) {
                const auto actual = pairs_;
                foreground();
                if (pairs_.size() != actual.size()) throw std::runtime_error("pair count");
                for (size_t k = 0; k < pairs_.size(); ++k) {
                    const auto& a = actual[k];
                    const auto& b = pairs_[k];
                    if (a.in_il != b.in_il || a.in_e != b.in_e || a.out_il != b.out_il ||
                        a.out_e != b.out_e || a.gain != b.gain) throw std::runtime_error("pair mismatch");
                }
            }
            for (const auto& p : pairs_)
                checksum = checksum * 31u + ((p.in_il * 256u + p.in_e) * 65536u + p.out_il * 256u + p.out_e);
        }
        const double us = std::chrono::duration<double, std::micro>(Clock::now() - t0 - excluded).count();
        if (swap_profile::enabled()) {
            const auto& after = swap_profile::totals;
            if (after.kicks - before.kicks != (sync ? 0 : steps * requests) ||
                after.hits - before.hits != hits ||
                after.shape - before.shape + after.state - before.state != (sync ? 0 : steps - hits))
                throw std::runtime_error("profile counter mismatch");
        }
        if (!verify)
            std::printf("%s,%s,%d,%d,%.3f,%llu\n", sync ? "foreground" : "async", scenario, steps,
                        hits, us / steps, (unsigned long long) checksum);
    }
};

}  // namespace strata::poly

int main() {
    try {
        strata::poly::RankBench bench;
        bench.run("validation", 1, 256, true);
        bench.run("no_reuse", 0, 2000, false);
        bench.run("sparse_reuse", 44, 2000, false);
        bench.run("full_reuse", 1, 2000, false);
        bench.run("three_kicks", 44, 2000, false, 3);
        bench.run("sparse_gap", 44, 2000, false, 1, 500);
        bench.run("full_gap", 1, 2000, false, 1, 500);
    } catch (const std::exception& e) {
        std::fprintf(stderr, "rank benchmark: %s\n", e.what());
        return 1;
    }
}
