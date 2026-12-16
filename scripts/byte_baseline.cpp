// Supplemental byte-only benchmark. Reuses the original matching interface.
#include "../tests/test.hpp"
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stringzilla/find.h>

using namespace exact;

struct StringZilla {
    const std::string& pattern;

    explicit StringZilla(const std::string& p) : pattern(p) {}

    template<bool, class Emit>
    void scan(const std::string& text, Emit emit, Index&) const {
        if (pattern.empty() || pattern.size() > text.size()) return;
        const char* begin = text.data();
        const char* end = begin + text.size();
        for (auto cursor = begin; static_cast<Index>(end - cursor) >= pattern.size();) {
            const char* hit = sz_find_haswell(cursor, end - cursor, pattern.data(), pattern.size());
            if (!hit) break;
            emit(hit - begin);
            cursor = hit + 1;  // Retain overlapping occurrences.
        }
    }
};

void verify_stringzilla() {
    const auto check_case = [](const std::string& t, const std::vector<std::string>& p) {
        if (collect(Repeated<StringZilla>(p), t) != collect(Repeated<Naive<std::string>>(p), t))
            throw std::runtime_error("StringZilla position mismatch");
    };
    check_case("", {"", "a"});
    check_case("aaaa", {"aa", "aa", "longer", ""});
    check_case(u8"سَلَام سلام سَلَام", {u8"سلام", u8"سَلَام", u8"َ"});
    check_case(std::string("a\0a\0", 4), {std::string("a\0", 2), std::string("\0", 1)});
    std::mt19937 rng(1502026);
    auto sample = [&rng](std::string::size_type n) {
        std::string value(n, '\0');
        for (char& c : value) c = "aabbbc"[rng() % 6];
        return value;
    };
    for (int i = 0; i < 1000; ++i)
        check_case(sample(rng() % 300), {sample(rng() % 40), sample(rng() % 4)});
}

std::string read_blob(std::istream& stream) {
    Index length;
    if (!(stream >> length) || stream.get() != '\n' || length > 10000000)
        throw std::runtime_error("Invalid benchmark field");
    std::string value(length, '\0');
    if (!stream.read(value.data(), length)) throw std::runtime_error("Truncated benchmark field");
    return value;
}

volatile Index sink = 0;
using Clock = std::chrono::steady_clock;

template<class Matcher>
double time_search(const Matcher& matcher, const std::string& text, Index expected) {
    Index matches = 0;
    Index unused = 0;
    const auto start = Clock::now();
    matcher.template scan<false>(text, [&](Index, Index) { ++matches; }, unused);
    const auto stop = Clock::now();
    sink = matches;
    if (matches != expected) throw std::runtime_error("Unexpected timed match count");
    return std::chrono::duration<double, std::nano>(stop - start).count();
}

int main(int argc, char** argv) try {
    if (argc == 2 && std::string(argv[1]) == "--test") {
        tests();
        verify_stringzilla();
        std::cout << "PASS: original tests and StringZilla fixed and 1,000 random cases\n";
        return 0;
    }
    if (argc != 2) throw std::runtime_error("Use --test or give one binary benchmark instance");
    std::ifstream input(argv[1], std::ios::binary);
    const auto text = read_blob(input);
    Index count;
    if (!(input >> count) || input.get() != '\n' || count > 16)
        throw std::runtime_error("Invalid pattern count");
    std::vector<std::string> patterns;
    for (Index i = 0; i < count; ++i) patterns.push_back(read_blob(input));

    const auto expected = collect(Repeated<Naive<std::string>>(patterns), text);
    const Repeated<BMH<std::string>> bmh(patterns);
    const Repeated<LibraryBMH<std::string>> library(patterns);
    const Repeated<StringZilla> simd(patterns);
    if (collect(bmh, text) != expected || collect(library, text) != expected ||
        collect(simd, text) != expected)
        throw std::runtime_error("Pre-timing position mismatch in supplemental instance");

    const std::array<const char*, 3> names{"BMH", "StdBMH", "StringZilla"};
    std::array<unsigned, 3> order{0, 1, 2};
    std::mt19937 rng(1502026);
    std::cout << std::fixed << std::setprecision(1);
    for (int rep = -3; rep < 9; ++rep) {
        std::shuffle(order.begin(), order.end(), rng);
        for (unsigned index : order) {
            double time;
            switch (index) {
                case 0: time = time_search(bmh, text, expected.size()); break;
                case 1: time = time_search(library, text, expected.size()); break;
                default: time = time_search(simd, text, expected.size());
            }
            if (rep >= 0) std::cout << names[index] << ',' << rep << ',' << time
                                    << ',' << expected.size() << '\n';
        }
    }
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}

