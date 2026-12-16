#pragma once
#include <algorithm>
#include <array>
#include <functional>
#include <map>
#include <queue>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace exact {
using Index = std::size_t;

// Empty patterns have no matches. Duplicates keep distinct pattern IDs.
template<bool Count> void probe(Index& work) {
    if constexpr (Count) ++work;
}

template<class S> struct Naive {
    S pattern;
    explicit Naive(const S& p) : pattern(p) {}
    template<bool Count, class Emit>
    void scan(const S& text, Emit emit, Index& work) const {
        const Index m = pattern.size();
        if (!m || m > text.size()) return;
        for (Index start = 0; start <= text.size() - m; ++start) {
            Index j = 0;
            while (j < m) {
                probe<Count>(work);
                if (text[start + j] != pattern[j]) break;
                ++j;
            }
            if (j == m) emit(start);
        }
    }
};

template<class S> struct KMP {
    S pattern;
    std::vector<Index> prefix;
    explicit KMP(const S& p) : pattern(p), prefix(p.size()) {
        for (Index i = 1, j = 0; i < p.size(); ++i) {
            while (j && p[i] != p[j]) j = prefix[j - 1];
            if (p[i] == p[j]) ++j;
            prefix[i] = j;
        }
    }
    template<bool Count, class Emit>
    void scan(const S& text, Emit emit, Index& work) const {
        const Index m = pattern.size();
        if (!m || m > text.size()) return;
        Index j = 0;
        for (Index i = 0; i < text.size(); ++i) {
            for (;;) {
                probe<Count>(work);
                if (text[i] == pattern[j]) { ++j; break; }
                if (!j) break;
                j = prefix[j - 1];
            }
            if (j == m) {
                emit(i + 1 - m);
                j = prefix[j - 1];
            }
        }
    }
};

template<class C> struct Shifts {
    std::unordered_map<C, Index> values;
    Index fallback;
    explicit Shifts(Index m) : fallback(m) {}
    void set(C c, Index n) { values[c] = n; }
    Index get(C c) const {
        const auto it = values.find(c);
        return it == values.end() ? fallback : it->second;
    }
};

template<> struct Shifts<char> {
    std::array<Index, 256> values;
    explicit Shifts(Index m) { values.fill(m); }
    void set(char c, Index n) { values[static_cast<unsigned char>(c)] = n; }
    Index get(char c) const { return values[static_cast<unsigned char>(c)]; }
};

template<class S> struct BMH {
    S pattern;
    Shifts<typename S::value_type> shift;
    explicit BMH(const S& p) : pattern(p), shift(p.size()) {
        for (Index j = 1; j < p.size(); ++j) shift.set(p[j - 1], p.size() - j);
    }
    template<bool Count, class Emit>
    void scan(const S& text, Emit emit, Index& work) const {
        const Index m = pattern.size();
        if (!m || m > text.size()) return;
        for (Index start = 0; start <= text.size() - m; start += shift.get(text[start + m - 1])) {
            Index j = m;
            while (j) {
                probe<Count>(work);
                if (pattern[j - 1] != text[start + j - 1]) break;
                --j;
            }
            if (!j) emit(start);
        }
    }
};

template<class S> struct LibraryBMH {
    using It = typename S::const_iterator;
    // Patterns are owned by the caller and outlive each searcher.
    std::boyer_moore_horspool_searcher<It> searcher;
    Index length;
    explicit LibraryBMH(const S& p) : searcher(p.cbegin(), p.cend()), length(p.size()) {}
    template<bool Count, class Emit>
    void scan(const S& text, Emit emit, Index&) const {
        if (!length || length > text.size()) return;
        auto first = text.cbegin();
        const auto last = text.cend();
        while (last - first >= static_cast<typename S::difference_type>(length)) {
            const auto match = searcher(first, last).first;
            if (match == last) break;
            emit(static_cast<Index>(match - text.cbegin()));
            first = match + 1;
        }
    }
};

template<class S, template<class...> class Edges = std::unordered_map> class AC {
    using C = typename S::value_type;
    struct Node {
        Edges<C, Index> next;
        Index fail = 0;
        Index output = 0;
        std::vector<Index> ids;
    };
    std::vector<Node> nodes{1};
    std::vector<Index> lengths;

    template<bool Count>
    Index advance(Index state, C c, Index& work) const {
        for (;;) {
            probe<Count>(work);
            const auto it = nodes[state].next.find(c);
            if (it != nodes[state].next.end()) return it->second;
            if (!state) return 0;
            state = nodes[state].fail;
        }
    }
public:
    explicit AC(const std::vector<S>& patterns) {
        for (Index id = 0; id < patterns.size(); ++id) {
            lengths.push_back(patterns[id].size());
            if (patterns[id].empty()) continue;
            Index state = 0;
            for (C c : patterns[id]) {
                const auto [it, inserted] = nodes[state].next.emplace(c, nodes.size());
                state = it->second;
                if (inserted) nodes.emplace_back();
            }
            nodes[state].ids.push_back(id);
        }
        std::queue<Index> queue;
        for (const auto& edge : nodes[0].next) queue.push(edge.second);
        Index unused = 0;
        while (!queue.empty()) {
            const Index state = queue.front();
            queue.pop();
            for (const auto& [c, child] : nodes[state].next) {
                const Index fail = advance<false>(nodes[state].fail, c, unused);
                nodes[child].fail = fail;
                nodes[child].output = nodes[fail].ids.empty() ? nodes[fail].output : fail;
                queue.push(child);
            }
        }
    }
    template<bool Count, class Emit>
    void scan(const S& text, Emit emit, Index& work) const {
        Index state = 0;
        for (Index i = 0; i < text.size(); ++i) {
            state = advance<Count>(state, text[i], work);
            for (Index output = state; output; output = nodes[output].output) {
                for (Index id : nodes[output].ids) emit(id, i + 1 - lengths[id]);
            }
        }
    }
};

template<class Matcher> struct Repeated {
    std::vector<Matcher> matchers;
    template<class S> explicit Repeated(const std::vector<S>& patterns) {
        matchers.reserve(patterns.size());
        for (const auto& p : patterns) matchers.emplace_back(p);
    }
    template<bool Count, class S, class Emit>
    void scan(const S& text, Emit emit, Index& work) const {
        for (Index id = 0; id < matchers.size(); ++id) {
            matchers[id].template scan<Count>(text, [&](Index pos) { emit(id, pos); }, work);
        }
    }
};
}

