#include "../src/humanlike_time.h"

#include <iostream>

namespace {

bool checkOrdinaryClockAllocation() {
    const int usable = rodent::humanLikeUsableClockTime(60000, 40, 1000);
    const int complexity = rodent::humanLikeComplexityPercent(8, false);
    const int first = rodent::applyHumanLikeTimeFactor(1000, usable, complexity);
    const int second = rodent::applyHumanLikeTimeFactor(1000, usable, complexity);
    return usable == 59000 && complexity == 6 && first == 1060 && first == second;
}

bool checkLowClockClamp() {
    const int usable = rodent::humanLikeUsableClockTime(250, 1, 10);
    return usable == 215 &&
           rodent::applyHumanLikeTimeFactor(200, usable, 12) == usable;
}

bool checkMovesToGoFallback() {
    return rodent::normalizeHumanLikeMovesToGo(0) == 40 &&
           rodent::normalizeHumanLikeMovesToGo(-7) == 40 &&
           rodent::normalizeHumanLikeMovesToGo(12) == 12 &&
           rodent::humanLikeUsableClockTime(60000, 40, 1000) == 59000;
}

bool checkFactorAndClockBoundaries() {
    return rodent::humanLikeComplexityPercent(-1, false) == 0 &&
           rodent::humanLikeComplexityPercent(100, true) == 12 &&
           rodent::applyHumanLikeTimeFactor(100, 1000, -5) == 100 &&
           rodent::applyHumanLikeTimeFactor(100, 1000, 100) == 112 &&
           rodent::applyHumanLikeTimeFactor(500, 300, 12) == 300 &&
           rodent::applyHumanLikeTimeFactor(100, 0, 12) == 0 &&
           rodent::humanLikeUsableClockTime(-1, 40, 10) == -1;
}

} // namespace

int main() {
    if (!checkOrdinaryClockAllocation() ||
        !checkLowClockClamp() ||
        !checkMovesToGoFallback() ||
        !checkFactorAndClockBoundaries()) {
        std::cerr << "Human-like clock allocation checks failed\n";
        return 1;
    }

    std::cout << "Human-like clock allocation checks passed\n";
    return 0;
}
