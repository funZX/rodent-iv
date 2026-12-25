#ifndef HUMANLIKE_POLICY_H
#define HUMANLIKE_POLICY_H

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace rodent {

struct HumanLikeCandidate {
    int move;
    int score;
};

// Skill is clamped to [0, 100]. Zero samples every valid candidate uniformly;
// increasing skill increasingly chooses the highest-scoring candidate, and 100
// always chooses it. A zero move is Rodent's no-move sentinel; when no valid
// candidates are supplied, the defined fallback is that sentinel.
template <typename Rng>
int selectHumanLikeCandidate(const std::vector<HumanLikeCandidate>& candidates,
                             int skill,
                             Rng& rng) {
    const int clampedSkill = std::max(0, std::min(100, skill));
    std::vector<const HumanLikeCandidate*> validCandidates;
    const HumanLikeCandidate* bestCandidate = 0;

    for (std::size_t i = 0; i < candidates.size(); ++i) {
        const HumanLikeCandidate& candidate = candidates[i];
        if (candidate.move == 0)
            continue;
        validCandidates.push_back(&candidate);
        if (bestCandidate == 0 || candidate.score > bestCandidate->score)
            bestCandidate = &candidate;
    }

    if (bestCandidate == 0)
        return 0;
    if (validCandidates.size() == 1)
        return bestCandidate->move;

    const std::uint64_t decision = rng.next();
    const std::uint64_t randomCandidate = rng.next();
    if (decision % UINT64_C(100) < static_cast<std::uint64_t>(clampedSkill))
        return bestCandidate->move;

    const std::size_t index = static_cast<std::size_t>(
        randomCandidate % static_cast<std::uint64_t>(validCandidates.size()));
    return validCandidates[index]->move;
}

} // namespace rodent

#endif // HUMANLIKE_POLICY_H
