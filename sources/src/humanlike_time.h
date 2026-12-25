#ifndef HUMANLIKE_TIME_H
#define HUMANLIKE_TIME_H

#include <algorithm>
#include <cstdint>

namespace rodent {

static const int HUMANLIKE_MAX_TIME_BONUS_PERCENT = 12;
static const int HUMANLIKE_DEFAULT_MOVES_TO_GO = 40;

inline int normalizeHumanLikeMovesToGo(int movesToGo) {
    return movesToGo > 0 ? movesToGo : HUMANLIKE_DEFAULT_MOVES_TO_GO;
}

// This is not human-calibrated; it uses cheap root-position features, not another search.
inline int humanLikeComplexityPercent(int nonPawnPieces, bool inCheck) {
    const int extraPieces = std::max(0, nonPawnPieces - 2);
    const int checkBonus = inCheck ? 2 : 0;
    return std::min(HUMANLIKE_MAX_TIME_BONUS_PERCENT, extraPieces + checkBonus);
}

inline int humanLikeUsableClockTime(int base, int movesToGo, int timeBuffer) {
    if (base < 0)
        return -1;

    int adjustedBase = base;
    if (movesToGo == 1)
        adjustedBase -= std::min(1000, adjustedBase / 10);

    return std::max(0, adjustedBase - std::max(0, timeBuffer));
}

inline int applyHumanLikeTimeFactor(int allocated, int usable, int complexityPercent) {
    if (allocated <= 0 || usable <= 0)
        return 0;

    const int boundedPercent = std::max(
        0, std::min(HUMANLIKE_MAX_TIME_BONUS_PERCENT, complexityPercent));
    const std::int64_t scaled = static_cast<std::int64_t>(allocated) *
                                (100 + boundedPercent) / 100;
    return static_cast<int>(std::min<std::int64_t>(scaled, usable));
}

} // namespace rodent

#endif // HUMANLIKE_TIME_H
