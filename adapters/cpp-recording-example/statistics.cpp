#include "statistics.hpp"

#include <algorithm>
#include <stdexcept>

namespace recording {

Statistics summarize(const std::vector<Sample>& samples) {
    if (samples.empty()) {
        throw std::invalid_argument("recording has no samples");
    }
    Statistics result{};
    result.samples = samples.size();
    result.duration_s = samples.back().time_s - samples.front().time_s;
    double total = 0;
    for (const auto& sample : samples) {
        if (sample.speed_mps) {
            const auto speed = *sample.speed_mps;
            ++result.speed_samples;
            total += speed;
            result.min_speed_mps = std::min(result.min_speed_mps.value_or(speed), speed);
            result.max_speed_mps = std::max(result.max_speed_mps.value_or(speed), speed);
        }
    }
    if (result.speed_samples != 0) {
        result.mean_speed_mps = total / static_cast<double>(result.speed_samples);
    }
    return result;
}

}  // namespace recording
