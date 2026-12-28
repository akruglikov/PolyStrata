#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace strata::poly::small_swap {

// At most k pairs can be consumed across all classes and both phases. Keep the
// worst retained element at the root so rejected experts never enter scratch.
// The engine sorts these prefixes before pairing, using the same total order.
template<class T, class Better>
inline void offer(std::vector<T>& v, size_t k, const T& item, Better better) {
    if (v.size() < k) {
        v.push_back(item);
        if (v.size() == k) std::make_heap(v.begin(), v.end(), better);
    } else if (better(item, v.front())) {
        std::pop_heap(v.begin(), v.end(), better);
        v.back() = item;
        std::push_heap(v.begin(), v.end(), better);
    }
}

// Called once per layer, with the same buffers reused across layers of a class.
template<class T, class More, class Less>
inline void collect(int il, int ne, size_t cap, const float* recent, float boost,
                    const uint8_t* resident, const uint8_t* coming, const int64_t* prior,
                    float min_use, std::vector<T>& victims, std::vector<T>& candidates,
                    std::vector<T>& once, More more, Less less) {
    if (!cap) return;
    for (int e = 0; e < ne; ++e) {
        const float r = boost > 1.f ? recent[e] * boost : recent[e];
        if (resident[e]) {
            if (victims.size() == cap && r > victims.front().recent) continue;
            offer(victims, cap, T{il, e, r, prior ? prior[e] : 0}, less);
        } else if (!coming[e] && r >= 1.f) {
            auto& dest = r >= min_use ? candidates : once;
            if (dest.size() == cap && r < dest.front().recent) continue;
            offer(dest, cap, T{il, e, r, prior ? prior[e] : 0}, more);
        }
    }
}

} // namespace strata::poly::small_swap
