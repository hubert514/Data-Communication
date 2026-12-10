/* SPDX-License-Identifier: GPL-2.0-only */
#include "../scheduler/predictive-policy.h"

#include <cassert>
#include <cmath>
#include <iostream>
#include <set>

using namespace ns3::predictive;

int
main()
{
    Config config;
    History history;
    const int64_t now = 20000000;
    assert(Choose({}, history, config, "dabs-batch", now).selected.empty());
    assert(Choose({}, history, config, "rap-batch", now).selected.empty());
    assert(!IsPredictive("rr") && IsPredictive("rap-fair"));
    assert(IsFair("dabs-fair") && !IsFair("dabs-batch"));

    std::vector<Candidate> eight;
    for (uint16_t aid = 1; aid <= 8; ++aid)
    {
        eight.push_back({aid,
                         aid <= 4,
                         aid <= 4 ? 200u : 1200u,
                         aid <= 4 ? 200u : 1200u,
                         now - 9000000,
                         now - 8000000,
                         0.0,
                         static_cast<std::size_t>(aid - 1)});
    }
    const auto batch = Choose(eight, history, config, "dabs-batch", now);
    assert(batch.evaluated == 162);
    assert(!batch.selected.empty() && batch.selected.size() <= 4);
    assert(std::set<uint16_t>(batch.selected.begin(), batch.selected.end()).size() ==
           batch.selected.size());
    const auto repeated = Choose(eight, history, config, "dabs-batch", now);
    assert(batch.selected == repeated.selected);
    auto noQueue = eight;
    for (auto& candidate : noQueue)
    {
        candidate.queueBytes = 0;
    }
    assert(Choose(noQueue, history, config, "dabs-batch", now).selected.empty());
    auto many = eight;
    for (uint16_t aid = 9; aid <= 16; ++aid)
    {
        auto candidate = eight.back();
        candidate.aid = aid;
        candidate.rrOrder = aid - 1;
        many.push_back(candidate);
    }
    assert(Choose(many, history, config, "dabs-batch", now).evaluated == 793);
    auto onlyTwo = eight;
    config.maxStations = 2;
    assert(Choose(onlyTwo, history, config, "dabs-batch", now).selected.size() <= 2);
    config.maxStations = 4;

    const auto greedy = Choose(eight, history, config, "dabs-greedy", now);
    assert(!greedy.selected.empty() && greedy.selected.size() <= 4);
    assert(greedy.evaluated > 1 && greedy.evaluated < batch.evaluated);
    const auto edf = Choose(eight, history, config, "edf", now);
    assert(!edf.selected.empty() && edf.selected.front() <= 4);
    auto differentiated = eight;
    differentiated[0].generationNs = now - 1000000;
    differentiated[1].generationNs = now - 8000000;
    for (std::size_t index = 2; index < differentiated.size(); ++index)
    {
        differentiated[index].queueBytes = 0;
    }
    config.maxStations = 1;
    assert(Choose(differentiated, history, config, "edf", now).selected.front() == 2);
    config.maxStations = 4;

    auto expired = eight;
    for (auto& candidate : expired)
    {
        if (candidate.ll)
        {
            candidate.generationNs = 0;
        }
    }
    assert(Choose(expired, history, config, "dabs-batch", now).evaluated == 162);
    const auto recovery = Choose(expired, history, config, "dabs-fair", now);
    assert(std::any_of(recovery.selected.begin(), recovery.selected.end(),
                       [](uint16_t aid) { return aid <= 4; }));
    auto allBe = eight;
    for (auto& candidate : allBe)
    {
        candidate.ll = false;
    }
    assert(!Choose(allBe, history, config, "dabs-fair", now).selected.empty());
    auto allLl = eight;
    for (auto& candidate : allLl)
    {
        candidate.ll = true;
    }
    assert(!Choose(allLl, history, config, "dabs-fair", now).selected.empty());

    const auto cold = Choose(eight, history, config, "rap-batch", now);
    assert(cold.riskFallback);
    // A finalized PPDU with no preceding opportunity cannot form a timing pair.
    RecordService(history, 800000.0, 0.0, 0);
    assert(history.timingSamples.empty() && history.timingByBeCount.empty());
    for (std::size_t beCount = 0; beCount <= 4; ++beCount)
    {
        for (int sample = 0; sample < 8; ++sample)
        {
            RecordService(history, 800000.0, 1000000.0, beCount);
        }
    }
    const auto warm = Choose(eight, history, config, "rap-batch", now);
    assert(!warm.riskFallback);
    config.conditionalHistory = true;
    const auto conditionalWarm = Choose(eight, history, config, "rap-batch", now);
    assert(!conditionalWarm.riskFallback);
    config.conditionalHistory = false;
    assert(EmpiricalProbability(500000.0, 800000.0, history, false, true) == 0.0);
    assert(EmpiricalProbability(1000000.0, 800000.0, history, false, true) == 1.0);
    assert(EmpiricalProbability(1000000.0, 800000.0, history, false, true,
                                0, 8, true) == 1.0);
    assert(EmpiricalProbability(-1.0, 800000.0, history, false, true) == 0.0);

    History paired;
    RecordService(paired, 200000.0, 100000.0, 1);
    RecordService(paired, 800000.0, 900000.0, 1);
    assert(!RiskSamples(paired, 1, 3, true));
    assert(!RiskSamples(paired, 2, 2, true));
    assert(EmpiricalProbability(1200000.0, paired.serviceEwmaNs, paired, true,
                                true, 1, 2) == 0.5);
    assert(EmpiricalProbability(1200000.0, paired.serviceEwmaByBeCount.at(1), paired,
                                true, true, 1, 2, true) == 0.5);
    for (int sample = 1; sample <= 65; ++sample)
    {
        RecordService(paired, 1000.0 * sample, 2000.0 * sample, 1);
    }
    for (const auto* samples : {&paired.timingSamples, &paired.timingByBeCount.at(1)})
    {
        assert(samples->size() == 64 && samples->front().serviceNs == 2000.0);
        for (const auto& sample : *samples)
        {
            assert(sample.opportunityNs == 2.0 * sample.serviceNs);
        }
    }

    history.beDebtBytes.clear();
    std::map<uint16_t, uint64_t> acknowledged{{5, 300}};
    UpdateDebt(history, eight, acknowledged, 0.01, config);
    assert(std::abs(history.beDebtBytes[5] - 900.0) < 1e-9);
    assert(std::abs(history.beDebtBytes[6] - 1200.0) < 1e-9);
    auto drained = eight;
    drained.erase(drained.begin() + 4);
    UpdateDebt(history, drained, {{5, 300}, {1, 500}}, 0.0, config);
    assert(history.beDebtBytes[5] == 600.0 && !history.beDebtBytes.contains(1));
    auto idle = eight;
    idle[4].queueBytes = 0;
    UpdateDebt(history, idle, {{5, 900}}, 0.02, config);
    assert(history.beDebtBytes[5] == 0.0);
    const double previous = history.beDebtBytes[6];
    UpdateDebt(history, idle, {}, 0.001, config);
    assert(history.beDebtBytes[6] > previous);
    history.beDebtBytes[6] = 99999.0;
    UpdateDebt(history, idle, {}, 1.0, config);
    assert(history.beDebtBytes[6] == 100000.0);

    // Even a saturated BE debt must not erase service for a saveable LL head.
    for (uint16_t aid = 5; aid <= 8; ++aid)
    {
        history.beDebtBytes[aid] = 100000.0;
    }
    const auto protectedLl = Choose(eight, history, config, "rap-fair", now);
    assert(std::any_of(protectedLl.selected.begin(), protectedLl.selected.end(),
                       [](uint16_t aid) { return aid <= 4; }));

    std::cout << "predictive policy unit checks passed\n";
}
