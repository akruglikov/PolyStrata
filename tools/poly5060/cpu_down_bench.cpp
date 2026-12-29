// Standalone CPU fixture. Link instead of main.cpp in the strata-poly target.
#include "cpu_experts.hpp"

#include <array>
#include <charconv>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <random>
#include <vector>

namespace {
constexpr int hidden = 2048, intermediate = 512, pool = 64;
using Bytes = std::vector<uint8_t>;

// Synthetic GGUF blocks. Q4_K and Q5_K start with two half scales.
// Q6_K stores its half scale in the last two bytes.
Bytes matrix(int type, std::mt19937& rng) {
    const size_t stride = type == 12 ? 144 : type == 13 ? 176 : 210;
    Bytes bytes(pool * (hidden * intermediate / 256) * stride);
    const uint16_t scale = 0x1400;
    for (size_t i = 0; i < bytes.size(); i += stride) {
        for (size_t k = 0; k < stride; ++k) bytes[i + k] = uint8_t(rng());
        if (type == 14) {
            std::memcpy(bytes.data() + i + stride - 2, &scale, 2);
        } else {
            std::memcpy(bytes.data() + i, &scale, 2);
            std::memcpy(bytes.data() + i + 2, &scale, 2);
        }
    }
    return bytes;
}
}  // namespace

int main(int argc, char** argv) {
    int threads = 6;
    if (argc == 2) {
        const char* end = argv[1] + std::strlen(argv[1]);
        const auto arg = std::from_chars(argv[1], end, threads);
        if (arg.ec != std::errc{} || arg.ptr != end || threads < 1 || threads > 12) {
            std::fputs("Expected a thread count in [1, 12] for this fixture.\n", stderr);
            return 2;
        }
    } else if (argc != 1) {
        std::fputs("Usage: cpu_down_bench [threads]\n", stderr);
        return 2;
    }
    using namespace strata::poly;
    std::mt19937 rng(42);
    Workers workers(threads);
    std::puts("gate,down,rows,uses,calls,us_per_call,checksum");
    for (int gu : {12, 13}) {
        const int d = gu == 12 ? 14 : 13;
        const Bytes gate = matrix(gu, rng), up = matrix(gu, rng), down = matrix(d, rng);
        for (int rows : {1, 3, 6}) {
            const int n = rows * 2;
            std::vector<float> x(hidden * rows), out(x.size());
            for (float& v : x) v = float(int(rng() % 201) - 100) * 0.01f;
            std::array<CpuExpert, 12> e{};
            auto run = [&](int iter) {
                for (int j = 0; j < n; ++j) {
                    // Repeat the first expert across rows, rotate the other experts.
                    const int id = (iter * 13 + (j % 2 ? j : 0)) % pool;
                    const size_t a = id * (gate.size() / pool), b = id * (down.size() / pool);
                    e[j] = CpuExpert{gate.data() + a, up.data() + a, down.data() + b, 0.25f, j / 2};
                }
                cpu_experts(workers, e.data(), n, rows, gu, gu, d, hidden, intermediate,
                            x.data(), 0.f, false, out.data());
            };
            uint64_t hash = 14695981039346656037ULL;
            for (int i = 0; i < pool; ++i) {
                run(i);
                for (float v : out) {
                    if (!std::isfinite(v)) return 2;
                    uint32_t bits;
                    std::memcpy(&bits, &v, sizeof(bits));
                    hash = (hash ^ bits) * 1099511628211ULL;
                }
            }
            constexpr int count = 512;
            const auto t0 = std::chrono::steady_clock::now();
            for (int i = 0; i < count; ++i) run(i);
            const std::chrono::duration<double, std::micro> elapsed = std::chrono::steady_clock::now() - t0;
            std::printf("%d,%d,%d,%d,%d,%.3f,%llu\n", gu, d, rows, n, count,
                        elapsed.count() / count, static_cast<unsigned long long>(hash));
        }
    }
}
