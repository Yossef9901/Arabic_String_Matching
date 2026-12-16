#include "match.hpp"
#include "../tests/test.hpp"
#include <chrono>
#include <fstream>
#include <iostream>
#include <memory>
#include <numeric>

using namespace exact;
using Clock = std::chrono::steady_clock;
volatile Index sink = 0;

double elapsed(Clock::time_point start) {
    return std::chrono::duration<double, std::nano>(Clock::now() - start).count();
}

std::string read_blob(std::istream& input) {
    Index length;
    if (!(input >> length) || input.get() != '\n' || length > 10000000)
        throw std::runtime_error("Invalid benchmark blob length");
    std::string value(length, '\0');
    if (!input.read(value.data(), length)) throw std::runtime_error("Truncated benchmark blob");
    return value;
}

struct Sample { double prep; double search; Index hits; };

template<class Matcher, class S>
Sample measure(const S& text, const std::vector<S>& patterns) {
    auto start = Clock::now();
    Matcher matcher(patterns);
    const double prep = elapsed(start);
    Index matches = 0;
    Index unused = 0;
    start = Clock::now();
    matcher.template scan<false>(text, [&](Index, Index) { ++matches; }, unused);
    const double search = elapsed(start);
    sink = matches;
    return {prep, search, matches};
}

struct Job {
    const char* name;
    std::function<Sample()> sample;
    Index work;
    bool library;
};

template<class Matcher, class S>
Job setup(const char* name, const S& text, const std::vector<S>& patterns, const Hits& expected,
          bool library = false) {
    const Matcher matcher(patterns);
    if (collect(matcher, text) != expected)
        throw std::runtime_error(std::string("Pre-timing position check failed: ") + name);
    Index work = 0;
    if (!library) matcher.template scan<true>(text, [](Index, Index) {}, work);
    return {name, [&text, &patterns] { return measure<Matcher>(text, patterns); }, work, library};
}

template<class S>
std::vector<Job> jobs(const S& text, const std::vector<S>& patterns, const Hits& expected) {
    return {
        setup<Repeated<Naive<S>>>("Naive", text, patterns, expected),
        setup<Repeated<KMP<S>>>("KMP", text, patterns, expected),
        setup<Repeated<BMH<S>>>("BMH", text, patterns, expected),
        setup<Repeated<LibraryBMH<S>>>("StdBMH", text, patterns, expected, true),
        setup<AC<S>>("AC_hash", text, patterns, expected),
        setup<AC<S, std::map>>("AC_tree", text, patterns, expected)
    };
}

void benchmark(const std::string& path, int repetitions) {
    std::ifstream input(path, std::ios::binary);
    auto text = read_blob(input);
    Index count;
    if (!(input >> count) || input.get() != '\n' || count > 1000)
        throw std::runtime_error("Invalid benchmark pattern count");
    std::vector<std::string> patterns;
    for (Index i = 0; i < count; ++i) patterns.push_back(read_blob(input));

    const auto expected = collect(Repeated<Naive<std::string>>(patterns), text);
    const auto mapping = decode(text, true).offsets;
    auto expected_cp = expected;
    for (auto& [id, pos] : expected_cp) {
        const auto it = std::lower_bound(mapping.begin(), mapping.end(), pos);
        if (it == mapping.end() || *it != pos) throw std::runtime_error("Misaligned UTF-8 match");
        pos = static_cast<Index>(it - mapping.begin());
    }
    auto codepoints = decode(text).symbols;
    std::vector<std::u32string> decoded;
    for (const auto& pattern : patterns) decoded.push_back(decode(pattern).symbols);
    auto byte_jobs = jobs(text, patterns, expected);
    auto point_jobs = jobs(codepoints, decoded, expected_cp);
    std::vector<unsigned> order(byte_jobs.size() + point_jobs.size());
    std::iota(order.begin(), order.end(), 0U);
    std::mt19937 rng(1502026);
    for (int rep = -3; rep < repetitions; ++rep) {
        auto start = Clock::now();
        auto converted = decode(text).symbols;
        sink = converted.size();
        const double text_decode = elapsed(start);
        start = Clock::now();
        Index symbols = 0;
        for (const auto& p : patterns) symbols += decode(p).symbols.size();
        sink = symbols;
        const double pattern_decode = elapsed(start);
        std::shuffle(order.begin(), order.end(), rng);
        std::vector<Sample> samples(order.size());
        for (auto i : order) {
            const bool byte = i < byte_jobs.size();
            const auto& job = byte ? byte_jobs[i] : point_jobs[i - byte_jobs.size()];
            samples[i] = job.sample();
            if (samples[i].hits != expected.size()) throw std::runtime_error("Timed hit count disagrees");
        }
        if (rep < 0) continue;
        for (unsigned i = 0; i < samples.size(); ++i) {
            const bool byte = i < byte_jobs.size();
            const auto& job = byte ? byte_jobs[i] : point_jobs[i - byte_jobs.size()];
            const auto& sample = samples[i];
            std::cout << (byte ? "bytes" : "points") << ',' << job.name << ',' << rep << ','
                      << sample.prep << ',' << sample.search << ',' << sample.hits << ',';
            if (!job.library) std::cout << job.work;
            std::cout << ',' << text.size() << ',' << codepoints.size() << ','
                      << (byte ? 0 : text_decode) << ',' << (byte ? 0 : pattern_decode) << '\n';
        }
    }
}

int main(int argc, char** argv) try {
    if (argc == 2 && std::string(argv[1]) == "--test") {
        tests();
        std::cout << "PASS: 8 fixed cases, 7 malformed UTF-8 inputs, 1000 randomized cases, and an explicit overlap oracle\n";
    } else if (argc == 3) {
        const int repetitions = std::stoi(argv[2]);
        if (repetitions < 5) throw std::runtime_error("At least five repetitions are required");
        benchmark(argv[1], repetitions);
    } else {
        throw std::runtime_error("Usage: matcher --test | matcher INSTANCE REPETITIONS");
    }
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}

