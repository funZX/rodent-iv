#ifndef HUMANLIKE_RNG_H
#define HUMANLIKE_RNG_H

#include <cstdint>

namespace rodent {

// A small, explicitly seeded generator kept independent of Rodent's rand() state.
class HumanLikeRng {
public:
    explicit HumanLikeRng(std::uint64_t seed) : state_(seed) {}

    void seed(std::uint64_t value) {
        state_ = value;
    }

    std::uint64_t next() {
        // SplitMix64 has a defined full-width sequence for every seed, including zero.
        std::uint64_t value = (state_ += UINT64_C(0x9E3779B97F4A7C15));
        value = (value ^ (value >> 30)) * UINT64_C(0xBF58476D1CE4E5B9);
        value = (value ^ (value >> 27)) * UINT64_C(0x94D049BB133111EB);
        return value ^ (value >> 31);
    }

private:
    std::uint64_t state_;
};

} // namespace rodent

#endif // HUMANLIKE_RNG_H
