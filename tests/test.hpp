#pragma once
#include "../src/match.hpp"
#include "../src/utf8.hpp"
#include <random>
#include <stdexcept>

namespace exact {
using Hits = std::vector<std::pair<Index, Index>>;

template<class Matcher, class S>
Hits collect(const Matcher& matcher, const S& text) {
    Hits hits;
    Index unused = 0;
    matcher.template scan<false>(text, [&](Index id, Index pos) { hits.emplace_back(id, pos); }, unused);
    std::sort(hits.begin(), hits.end());
    return hits;
}

template<class S>
void verify(const S& text, const std::vector<S>& patterns, const Hits& expected) {
    if (collect(Repeated<KMP<S>>(patterns), text) != expected ||
        collect(Repeated<BMH<S>>(patterns), text) != expected ||
        collect(Repeated<LibraryBMH<S>>(patterns), text) != expected ||
        collect(AC<S>(patterns), text) != expected ||
        collect(AC<S, std::map>(patterns), text) != expected)
        throw std::runtime_error("Matcher disagrees with naive reference");
}

inline void check(const std::string& text, const std::vector<std::string>& patterns) {
    const auto unicode = decode(text, true);
    std::vector<std::u32string> decoded;
    for (const auto& p : patterns) decoded.push_back(decode(p).symbols);
    const auto expected = collect(Repeated<Naive<std::string>>(patterns), text);
    verify(text, patterns, expected);
    auto codepoints = collect(Repeated<Naive<std::u32string>>(decoded), unicode.symbols);
    verify(unicode.symbols, decoded, codepoints);
    for (auto& hit : codepoints) hit.second = unicode.offsets.at(hit.second);
    if (codepoints != expected) throw std::runtime_error("Byte coordinates disagree");
}

inline void tests() {
    if (collect(Repeated<Naive<std::string>>(std::vector<std::string>{"aa", "aa", "", "z"}), std::string("aaa")) !=
        Hits{{0, 0}, {0, 1}, {1, 0}, {1, 1}})
        throw std::runtime_error("Incorrect fixed overlap/duplicate oracle");
    check("", {"", "abc"});
    check("a", {});
    check("a", {"aa", "", "a", "z"});
    check("aaaaa", {"aa", "aaa", "a", "aa", "aaaaaa"});
    check("ushers she sells sea shells", {"he", "she", "hers", "his", "shells"});
    check(u8"سَلَام سلام سَلَام 😀 Café Cafe\u0301", {u8"سلام", u8"سَلَام", u8"َ", u8"😀", u8"é", u8"e\u0301"});
    check(std::string("A\0B\0", 4), {std::string("\0", 1), std::string("A\0", 2)});
    for (const std::string invalid : {"\x80", "\xc0\xaf", "\xe0\x80\x80", "\xed\xa0\x80", "\xf4\x90\x80\x80", "\xe2\x82", "\xc2x"}) {
        bool rejected = false;
        try { decode(invalid); } catch (const std::invalid_argument&) { rejected = true; }
        if (!rejected) throw std::runtime_error("Accepted invalid UTF-8");
    }
    std::mt19937 rng(1502026);
    const std::array<std::string, 8> alphabet = {"a", "b", "a", " ", u8"س", u8"َ", u8"م", u8"😀"};
    auto word = [&](unsigned n) {
        std::string value;
        while (n--) value += alphabet[rng() % alphabet.size()];
        return value;
    };
    for (int trial = 0; trial < 1000; ++trial) {
        const auto text = word(rng() % 100);
        std::vector<std::string> patterns;
        for (unsigned k = 0, n = rng() % 15; k < n; ++k) patterns.push_back(word(rng() % 14));
        check(text, patterns);
    }
}
}


