#include "../src/humanlike_rng.h"

#include <cstdlib>
#include <iostream>

namespace {

bool sameSequence(std::uint64_t seed, std::uint64_t otherSeed) {
    rodent::HumanLikeRng first(seed);
    rodent::HumanLikeRng second(otherSeed);

    for (int i = 0; i < 16; ++i) {
        if (first.next() != second.next())
            return false;
    }
    return true;
}

bool differentSequence(std::uint64_t seed, std::uint64_t otherSeed) {
    rodent::HumanLikeRng first(seed);
    rodent::HumanLikeRng second(otherSeed);

    for (int i = 0; i < 16; ++i) {
        if (first.next() != second.next())
            return true;
    }
    return false;
}

bool checkGlobalRandIsolation() {
    std::srand(12345);
    (void)std::rand();
    const int expectedNext = std::rand();

    std::srand(12345);
    (void)std::rand();
    rodent::HumanLikeRng rng(67890);
    for (int i = 0; i < 16; ++i)
        (void)rng.next();
    return std::rand() == expectedNext;
}

} // namespace

int main() {
    if (!sameSequence(0, 0) || !sameSequence(42, 42)) {
        std::cerr << "equal seeds did not produce equal sequences\n";
        return 1;
    }
    if (!differentSequence(0, 1) || !differentSequence(42, 43)) {
        std::cerr << "different seeds did not produce different sequences\n";
        return 1;
    }
    if (!checkGlobalRandIsolation()) {
        std::cerr << "HumanLike RNG changed the global rand() sequence\n";
        return 1;
    }

    std::cout << "HumanLike RNG determinism and isolation checks passed\n";
    return 0;
}
