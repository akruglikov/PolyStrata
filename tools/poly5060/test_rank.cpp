#include "../../engine/src/poly/small_swap.hpp"
#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <random>

using namespace strata::poly;
struct Pick { int il, e; float recent; int64_t prior; };
using Bucket = std::array<std::vector<Pick>, 3>;
using Table = std::array<Bucket, 4>;
static auto more = [](const Pick& a, const Pick& b) {
    if (a.recent != b.recent) return a.recent > b.recent;
    if (a.prior != b.prior) return a.prior > b.prior;
    return a.il != b.il ? a.il < b.il : a.e < b.e;
};
static auto less = [](const Pick& a, const Pick& b) {
    if (a.recent != b.recent) return a.recent < b.recent;
    if (a.prior != b.prior) return a.prior < b.prior;
    return a.il != b.il ? a.il < b.il : a.e < b.e;
};
struct Input {
    static constexpr int ne=256, layers=41, n=layers*ne;
    float use[n];
    int64_t prior[n];
    uint8_t resident[n], coming[n];
    void fill(std::mt19937& g, int m) {
        for (int i=0;i<n;i++) {
            resident[i]=(g()%100 < (m==0 ? 0 : m==1 ? 100 : 35));
            coming[i]=(g()%80==0);
            use[i]= m==2 ? 1.f : m==3 ? 2.f : (g()%100<25 ? 0.f : float(g()%500)/100.f);
            prior[i]=g()%16;
        }
    }
    template<bool fast>
    void run(Table& t, size_t k, int groups, bool scores, float boost) const {
        for (auto& b:t) for (auto& v:b) v.clear();
        for (int l=0;l<layers;l++) {
            auto& b=t[l%groups];
            const int off=l*ne;
            const float mult=l==layers-1 ? boost : 1.f;
            if (fast) {
                small_swap::collect(l,ne,k,use+off,mult,resident+off,coming+off,scores?prior+off:nullptr,
                                    2.f,b[0],b[1],b[2],more,less);
            } else {
                for (int e=0;e<ne;e++) {
                    int i=off+e;
                    float r=use[i]*mult;
                    const Pick p{l,e,r,scores?prior[i]:0};
                    if (resident[i]) b[0].push_back(p);
                    else if (!coming[i] && r>=2.f) b[1].push_back(p);
                    else if (!coming[i] && r>=1.f) b[2].push_back(p);
                }
            }
        }
        auto prefix = [k](std::vector<Pick>& v, auto cmp) {
            if (v.size() > k) {
                std::nth_element(v.begin(), v.begin()+k, v.end(), cmp);
                v.resize(k);
            }
            std::sort(v.begin(), v.end(), cmp);
        };
        for (auto& b:t) {
            prefix(b[0], less);
            prefix(b[1], more);
            prefix(b[2], more);
        }
    }
};
int main() {
    std::mt19937 g(5060);
    Table a,b;
    Input x;
    for(int test=0;test<1000;test++) {
        x.fill(g,test%24);
        int k=test%17, groups=1+g()%4;
        bool scores=g()%2;
        float boost=g()%2?1.f:3.f;
        x.run<false>(a,k,groups,scores,boost);
        x.run<true>(b,k,groups,scores,boost);
        for(int c=0;c<groups;c++)for(int j=0;j<3;j++) {
            if(a[c][j].size()!=b[c][j].size()) return 1;
            for(size_t i=0;i<a[c][j].size();i++) {
                auto &p=a[c][j][i], &q=b[c][j][i];
                if(p.il!=q.il || p.e!=q.e || p.recent!=q.recent || p.prior!=q.prior) return 2;
            }
        }
    }
    std::puts("1000 exact prefix checks passed");
    x.fill(g,5);
    for (int k : {4, 8, 9, 16}) {
        for (int j=0;j<4;j++) {
            bool fast=j==1 || j==2;
            auto start=std::chrono::steady_clock::now();
            for(int i=0;i<1500;i++) {
                if (fast) x.run<true>(b,k,3,true,1.f);
                else x.run<false>(a,k,3,true,1.f);
            }
            auto us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
            std::printf("k=%d %s %.2f us\n",k,fast?"bounded":"full",us/1500.);
        }
    }
}
