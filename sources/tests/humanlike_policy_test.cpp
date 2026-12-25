#include "../src/humanlike_policy.h"
#include "../src/humanlike_rng.h"

#include <cstdint>
#include <iostream>
#include <vector>

namespace {

class SequenceRng {
public:
    explicit SequenceRng(const std::vector<std::uint64_t>& values)
        : values_(values), index_(0) {}

    std::uint64_t next() {
        const std::uint64_t value = values_[index_];
        ++index_;
        return value;
    }

    std::size_t calls() const {
        return index_;
    }

private:
    std::vector<std::uint64_t> values_;
    std::size_t index_;
};

bool checkSkillEndpoints() {
    const std::vector<rodent::HumanLikeCandidate> candidates = {
        {11, 10}, {22, 30}, {33, 20}
    };
    SequenceRng lowSkillRng({0, 0});
    SequenceRng highSkillRng({99, 2});
    SequenceRng negativeSkillRng({99, 0});
    SequenceRng overSkillRng({99, 2});

    return rodent::selectHumanLikeCandidate(candidates, 0, lowSkillRng) == 11 &&
           rodent::selectHumanLikeCandidate(candidates, 100, highSkillRng) == 22 &&
           rodent::selectHumanLikeCandidate(candidates, -20, negativeSkillRng) == 11 &&
           rodent::selectHumanLikeCandidate(candidates, 120, overSkillRng) == 22;
}

bool checkCandidateValidityAndFallback() {
    const std::vector<rodent::HumanLikeCandidate> candidates = {
        {0, 1000}, {7, 5}, {0, 2000}, {9, 8}
    };
    SequenceRng randomInvalidRng({99, 3});
    SequenceRng bestRng({0, 0});
    const std::vector<rodent::HumanLikeCandidate> empty;
    const std::vector<rodent::HumanLikeCandidate> invalid = {
        {0, 100}, {0, -100}
    };
    SequenceRng unusedEmptyRng({0, 0});
    SequenceRng unusedInvalidRng({0, 0});

    return rodent::selectHumanLikeCandidate(candidates, 0, randomInvalidRng) == 9 &&
           rodent::selectHumanLikeCandidate(candidates, 100, bestRng) == 9 &&
           rodent::selectHumanLikeCandidate(empty, 50, unusedEmptyRng) == 0 &&
           rodent::selectHumanLikeCandidate(invalid, 50, unusedInvalidRng) == 0;
}

bool checkSingleRootCandidateAndScorePerspective() {
    const std::vector<rodent::HumanLikeCandidate> forcedMove = {
        {17, -40}
    };
    SequenceRng unusedRng({99, 99});
    if (rodent::selectHumanLikeCandidate(forcedMove, 0, unusedRng) != 17 ||
        unusedRng.calls() != 0)
        return false;

    // Root scores are from the side-to-move perspective: positive is better.
    // The zero move is not a searched legal candidate and must not win by score.
    const std::vector<rodent::HumanLikeCandidate> searchedRootMoves = {
        {0, 10000}, {12, -350}, {34, 250}, {56, 100}
    };
    SequenceRng bestRng({0, 0});
    return rodent::selectHumanLikeCandidate(searchedRootMoves, 100, bestRng) == 34;
}

std::vector<std::uint64_t> makeSkillSamples() {
    std::vector<std::uint64_t> values;
    for (std::uint64_t decision = 0; decision < 100; ++decision) {
        values.push_back(decision);
        values.push_back(decision % 4);
    }
    return values;
}

int countBestSelections(int skill) {
    const std::vector<rodent::HumanLikeCandidate> candidates = {
        {11, 10}, {22, 30}, {33, 20}, {44, 0}
    };
    const std::vector<std::uint64_t> values = makeSkillSamples();
    SequenceRng rng(values);
    int bestSelections = 0;

    for (int i = 0; i < 100; ++i) {
        if (rodent::selectHumanLikeCandidate(candidates, skill, rng) == 22)
            ++bestSelections;
    }
    return bestSelections;
}

bool checkMonotonicSkillAndRepeatability() {
    const int skillLevels[] = {0, 25, 50, 75, 100};
    int previousBestSelections = -1;
    for (std::size_t i = 0; i < sizeof(skillLevels) / sizeof(skillLevels[0]); ++i) {
        const int skill = skillLevels[i];
        const int first = countBestSelections(skill);
        const int second = countBestSelections(skill);
        if (first != second || first < previousBestSelections)
            return false;
        previousBestSelections = first;
    }

    rodent::HumanLikeRng firstRng(8675309);
    rodent::HumanLikeRng secondRng(8675309);
    const std::vector<rodent::HumanLikeCandidate> candidates = {
        {11, 10}, {22, 30}, {33, 20}
    };
    for (int i = 0; i < 32; ++i) {
        if (rodent::selectHumanLikeCandidate(candidates, 60, firstRng) !=
            rodent::selectHumanLikeCandidate(candidates, 60, secondRng))
            return false;
    }
    return true;
}

} // namespace

int main() {
    if (!checkSkillEndpoints()) {
        std::cerr << "skill endpoint or clamping check failed\n";
        return 1;
    }
    if (!checkCandidateValidityAndFallback()) {
        std::cerr << "candidate validity or fallback check failed\n";
        return 1;
    }
    if (!checkSingleRootCandidateAndScorePerspective()) {
        std::cerr << "single-root-candidate or score-perspective check failed\n";
        return 1;
    }
    if (!checkMonotonicSkillAndRepeatability()) {
        std::cerr << "skill monotonicity or repeatability check failed\n";
        return 1;
    }

    std::cout << "Human-like candidate policy checks passed\n";
    return 0;
}
