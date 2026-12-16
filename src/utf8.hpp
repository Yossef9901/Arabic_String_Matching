#pragma once
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace exact {
struct Unicode {
    std::u32string symbols;
    std::vector<std::size_t> offsets;
};

inline Unicode decode(std::string_view bytes, bool record_offsets = false) {
    Unicode output;
    output.symbols.reserve(bytes.size());
    for (std::size_t i = 0; i < bytes.size();) {
        if (record_offsets) output.offsets.push_back(i);
        const auto lead = static_cast<unsigned char>(bytes[i++]);
        char32_t value;
        unsigned extra;
        if (lead < 0x80) { value = lead; extra = 0; }
        else if (lead >= 0xC2 && lead <= 0xDF) { value = lead & 0x1F; extra = 1; }
        else if (lead >= 0xE0 && lead <= 0xEF) { value = lead & 0x0F; extra = 2; }
        else if (lead >= 0xF0 && lead <= 0xF4) { value = lead & 0x07; extra = 3; }
        else throw std::invalid_argument("Invalid UTF-8 leading byte");
        if (extra > bytes.size() - i) throw std::invalid_argument("Truncated UTF-8");
        for (unsigned j = 0; j < extra; ++j) {
            const auto tail = static_cast<unsigned char>(bytes[i++]);
            if ((tail & 0xC0) != 0x80) throw std::invalid_argument("Invalid UTF-8 continuation");
            value = (value << 6) | (tail & 0x3F);
        }
        constexpr char32_t minimum[] = {0, 0x80, 0x800, 0x10000};
        if (value < minimum[extra] || value > 0x10FFFF || (value >= 0xD800 && value <= 0xDFFF))
            throw std::invalid_argument("Invalid Unicode scalar value");
        output.symbols.push_back(value);
    }
    return output;
}
}

