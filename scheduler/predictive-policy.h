/*
 * SPDX-License-Identifier: GPL-2.0-only
 * Project-side, side-effect-free decision model for the pinned ns-3.49 patch.
 * This header deliberately has no simulator dependency so its search and
 * probability calculations can be tested independently.
 */
#ifndef PREDICTIVE_OFDMA_POLICY_H
#define PREDICTIVE_OFDMA_POLICY_H

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace ns3::predictive
{

struct Candidate
{
    uint16_t aid{};
    bool ll{};
    uint32_t queueBytes{};
    uint32_t headBytes{};
    int64_t generationNs{};
    int64_t macTimestampNs{};
    double creditUs{};
    std::size_t rrOrder{};
};

struct TimingSample
{
    double serviceNs;
    double opportunityNs;
};

struct History
{
    double opportunityEwmaNs{1000000.0};
    double serviceEwmaNs{800000.0};
    std::vector<TimingSample> timingSamples;
    std::map<std::size_t, std::vector<TimingSample>> timingByBeCount;
    std::map<std::size_t, double> serviceEwmaByBeCount;
    std::map<uint16_t, double> beDebtBytes;
};

inline void
RecordService(History& history, double serviceNs, double opportunityNs, std::size_t beCount)
{
    history.serviceEwmaNs = 0.2 * serviceNs + 0.8 * history.serviceEwmaNs;
    auto [it, inserted] = history.serviceEwmaByBeCount.try_emplace(beCount, serviceNs);
    if (!inserted)
    {
        it->second = 0.2 * serviceNs + 0.8 * it->second;
    }
    if (opportunityNs <= 0.0)
    {
        return; // the first opportunity has no preceding interval
    }
    auto append = [sample = TimingSample{serviceNs, opportunityNs}](auto& samples) {
        if (samples.size() == 64)
        {
            samples.erase(samples.begin());
        }
        samples.push_back(sample);
    };
    append(history.timingSamples);
    append(history.timingByBeCount[beCount]);
}

inline const std::vector<TimingSample>*
RiskSamples(const History& history, std::size_t beCount, std::size_t minimum, bool conditional)
{
    const auto it = history.timingByBeCount.find(beCount);
    const auto* samples = conditional ?
        (it == history.timingByBeCount.end() ? nullptr : &it->second) : &history.timingSamples;
    return samples && !samples->empty() && samples->size() >= minimum ? samples : nullptr;
}

struct Config
{
    int64_t llDeadlineNs{10000000};
    std::size_t maxStations{4};
    std::size_t searchLimit{12};
    std::size_t minRiskSamples{8};
    double beTargetBytesPerSecond{1000000.0};
    bool conditionalHistory{false};
};

struct Result
{
    std::vector<uint16_t> selected;
    std::size_t evaluated{};
    bool riskFallback{};
    double score{};
    double predictedServiceNs{};
};

inline double
Clamp01(double value)
{
    return std::clamp(value, 0.0, 1.0);
}

inline bool
IsRisk(const std::string& policy)
{
    return policy.rfind("rap-", 0) == 0;
}

inline bool
IsFair(const std::string& policy)
{
    return policy == "ll-aware-fairness" || policy == "dabs-fair" || policy == "rap-fair";
}

inline bool
IsGreedy(const std::string& policy)
{
    return policy == "dabs-greedy" || policy == "rap-greedy";
}

inline bool
IsPredictive(const std::string& policy)
{
    static const std::set<std::string> names{"edf", "ll-aware", "ll-aware-fairness",
                                              "dabs-greedy", "dabs-batch", "dabs-fair",
                                              "rap-greedy", "rap-batch", "rap-fair"};
    return names.contains(policy);
}

// A conservative, action-dependent proxy: simultaneous equal-RU users share the
// PPDU duration, so the largest projected PSDU dominates its data portion.
// Fixed 120 us control/ACK term and 600 ns/byte are cold-start parameters; the
// measured service EWMA scales the proxy once feedback is available.
inline double
PredictedServiceNs(const std::vector<const Candidate*>& batch,
                   const History& history,
                   bool conditionalHistory = false)
{
    if (batch.empty())
    {
        return 0.0;
    }
    uint32_t maxBytes = 0;
    for (const auto* candidate : batch)
    {
        maxBytes = std::max(maxBytes,
                            std::min<uint32_t>(candidate->queueBytes,
                                               std::max<uint32_t>(candidate->headBytes, 4096)));
    }
    const double cold = 120000.0 + 600.0 * maxBytes * batch.size() / 4.0;
    const auto beCount = std::count_if(batch.begin(), batch.end(),
                                      [](const Candidate* candidate) { return !candidate->ll; });
    const auto conditional = history.serviceEwmaByBeCount.find(beCount);
    const double measured = !conditionalHistory || conditional == history.serviceEwmaByBeCount.end() ?
        history.serviceEwmaNs : conditional->second;
    return std::clamp(0.5 * cold + 0.5 * measured, 100000.0, 5500000.0);
}

inline double
EmpiricalProbability(double slackNs,
                     double projectedServiceNs,
                     const History& history,
                     bool deferred,
                     bool useRisk,
                     std::size_t beCount = 0,
                     std::size_t minRiskSamples = 8,
                     bool conditionalHistory = false)
{
    if (slackNs <= 0.0)
    {
        return 0.0;
    }
    const double opportunity = deferred ? history.opportunityEwmaNs : 0.0;
    const auto* samples = useRisk ?
        RiskSamples(history, beCount, minRiskSamples, conditionalHistory) : nullptr;
    if (!samples)
    {
        return projectedServiceNs + opportunity <= slackNs ? 1.0 : 0.0;
    }
    std::size_t success = 0;
    const auto meanIt = history.serviceEwmaByBeCount.find(beCount);
    const double mean = !conditionalHistory || meanIt == history.serviceEwmaByBeCount.end() ?
        history.serviceEwmaNs : meanIt->second;
    const double scale = projectedServiceNs / std::max(mean, 1.0);
    for (const auto& sample : *samples)
    {
        const double time = sample.serviceNs * scale + (deferred ? sample.opportunityNs : 0.0);
        success += (time <= slackNs);
    }
    return static_cast<double>(success) / samples->size();
}

inline double
Score(const std::vector<const Candidate*>& batch,
      const std::vector<Candidate>& all,
      const History& history,
      const Config& config,
      const std::string& policy,
      int64_t nowNs,
      bool useRisk)
{
    if (batch.empty())
    {
        return -std::numeric_limits<double>::infinity();
    }
    const double serviceNs = PredictedServiceNs(batch, history, config.conditionalHistory);
    const auto beCount = std::count_if(batch.begin(), batch.end(),
                                      [](const Candidate* candidate) { return !candidate->ll; });
    double utility = 0.0;
    std::set<uint16_t> selected;
    for (const auto* candidate : batch)
    {
        selected.insert(candidate->aid);
    }
    for (const auto& candidate : all)
    {
        if (!candidate.ll || candidate.generationNs < 0)
        {
            continue;
        }
        const double slack = static_cast<double>(candidate.generationNs +
                                                 config.llDeadlineNs - nowNs);
        const bool inBatch = selected.contains(candidate.aid);
        if (slack <= 0.0)
        {
            // A packet that has missed its deadline must still receive service.
            // Zero utility here creates a permanent starvation trap under load.
            if (inBatch)
            {
                utility += 4.0;
            }
            continue;
        }
        if (policy == "edf")
        {
            if (inBatch)
            {
                utility += 0.5 + 1.0 / (1.0 + slack / 1000000.0);
            }
            continue;
        }
        if (policy == "ll-aware" || policy == "ll-aware-fairness")
        {
            if (inBatch)
            {
                const double age = static_cast<double>(nowNs - candidate.generationNs);
                utility += 0.35 + 2.0 * Clamp01(age / config.llDeadlineNs);
            }
            continue;
        }
        if (inBatch)
        {
            const double pServe = EmpiricalProbability(slack, serviceNs, history, false, useRisk,
                                                       beCount, config.minRiskSamples,
                                                       config.conditionalHistory);
            const double pDefer = EmpiricalProbability(slack,
                                                        serviceNs,
                                                        history,
                                                        true,
                                                        useRisk,
                                                        beCount,
                                                        config.minRiskSamples,
                                                        config.conditionalHistory);
            utility += 5.0 * std::max(0.0, pServe - pDefer) + 4.0 * pServe;
        }
    }
    for (const auto* candidate : batch)
    {
        if (!candidate->ll)
        {
            const double expectedBytes = std::min<uint32_t>(candidate->queueBytes, 1200);
            utility += 0.25 * expectedBytes / 1200.0;
            if (IsFair(policy))
            {
                const auto it = history.beDebtBytes.find(candidate->aid);
                const double debt = it == history.beDebtBytes.end() ? 0.0 : it->second;
                utility += 0.15 * std::min(debt / 1200.0, 4.0);
            }
        }
    }
    // Per-batch airtime cost and RR tie preference are dimensionless. The
    // microsecond term is deliberately small compared with a saved deadline.
    utility -= 0.05 * serviceNs / 1000000.0;
    for (const auto* candidate : batch)
    {
        utility += 0.000001 / (1.0 + candidate->rrOrder);
    }
    return utility;
}

inline Result
Choose(const std::vector<Candidate>& candidates,
       const History& history,
       const Config& config,
       const std::string& policy,
       int64_t nowNs)
{
    Result result;
    if (candidates.empty() || !IsPredictive(policy) || config.maxStations == 0)
    {
        return result;
    }
    const bool useRisk = IsRisk(policy);
    std::vector<const Candidate*> pool;
    for (const auto& candidate : candidates)
    {
        if (candidate.queueBytes && candidate.headBytes)
        {
            pool.push_back(&candidate);
        }
    }
    // Bound factorial work for large STA counts using the original RR order.
    if (pool.size() > config.searchLimit)
    {
        pool.resize(config.searchLimit);
    }
    const auto maxCount = std::min(config.maxStations, pool.size());
    if (!maxCount)
    {
        return result;
    }
    auto updateBest = [&](const std::vector<const Candidate*>& batch) {
        ++result.evaluated;
        const double score = Score(batch, candidates, history, config, policy, nowNs, useRisk);
        std::vector<uint16_t> aids;
        for (const auto* candidate : batch)
        {
            aids.push_back(candidate->aid);
        }
        if (result.selected.empty() || score > result.score + 1e-12 ||
            (std::abs(score - result.score) <= 1e-12 && aids < result.selected))
        {
            result.selected = std::move(aids);
            result.score = score;
            result.predictedServiceNs = PredictedServiceNs(batch, history,
                                                           config.conditionalHistory);
        }
    };
    if (IsGreedy(policy))
    {
        std::vector<const Candidate*> batch;
        for (std::size_t step = 0; step < maxCount; ++step)
        {
            const Candidate* next = nullptr;
            double bestGain = -std::numeric_limits<double>::infinity();
            const double current = batch.empty() ? 0.0 :
                Score(batch, candidates, history, config, policy, nowNs, useRisk);
            for (const auto* candidate : pool)
            {
                if (std::find(batch.begin(), batch.end(), candidate) != batch.end())
                {
                    continue;
                }
                auto trial = batch;
                trial.push_back(candidate);
                const double gain = Score(trial, candidates, history, config, policy, nowNs,
                                          useRisk) - current;
                ++result.evaluated;
                if (gain > bestGain + 1e-12 ||
                    (std::abs(gain - bestGain) <= 1e-12 &&
                     (!next || candidate->aid < next->aid)))
                {
                    bestGain = gain;
                    next = candidate;
                }
            }
            if (!next || (step && bestGain <= 0.0))
            {
                break;
            }
            batch.push_back(next);
        }
        if (!batch.empty())
        {
            result.selected.clear();
            updateBest(batch);
        }
    }
    else
    {
        // Exhaustive enumeration of 1..K subsets. At 8 STAs and K=4 this
        // evaluates 162 batches; at larger N the RR-order bound limits work.
        const std::size_t n = pool.size();
        for (std::size_t mask = 1; mask < (std::size_t{1} << n); ++mask)
        {
            if (static_cast<std::size_t>(__builtin_popcountll(mask)) > maxCount)
            {
                continue;
            }
            std::vector<const Candidate*> batch;
            for (std::size_t i = 0; i < n; ++i)
            {
                if (mask & (std::size_t{1} << i))
                {
                    batch.push_back(pool[i]);
                }
            }
            updateBest(batch);
        }
    }
    if (useRisk)
    {
        std::size_t beCount = 0;
        for (const auto& candidate : candidates)
        {
            if (!candidate.ll && std::find(result.selected.begin(), result.selected.end(),
                                           candidate.aid) != result.selected.end())
            {
                ++beCount;
            }
        }
        result.riskFallback =
            !RiskSamples(history, beCount, config.minRiskSamples, config.conditionalHistory);
    }
    return result;
}

inline void
UpdateDebt(History& history,
           const std::vector<Candidate>& candidates,
           const std::map<uint16_t, uint64_t>& acknowledgedBytes,
           double elapsedSeconds,
           const Config& config)
{
    elapsedSeconds = std::clamp(elapsedSeconds, 0.0, 1.0);
    for (const auto& candidate : candidates)
    {
        if (candidate.ll)
        {
            continue;
        }
        history.beDebtBytes[candidate.aid] +=
            std::min(config.beTargetBytesPerSecond * elapsedSeconds,
                     static_cast<double>(candidate.queueBytes));
    }
    for (auto& [aid, debt] : history.beDebtBytes)
    {
        const auto it = acknowledgedBytes.find(aid);
        const double acknowledged = it == acknowledgedBytes.end() ? 0.0 : it->second;
        debt = std::clamp(debt - acknowledged, 0.0, 100000.0);
    }
}

} // namespace ns3::predictive

#endif
