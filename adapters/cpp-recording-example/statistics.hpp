#ifndef OPERATOR_CPP_RECORDING_STATISTICS_HPP
#define OPERATOR_CPP_RECORDING_STATISTICS_HPP

#include "recording.hpp"

#include <cstddef>

namespace recording {

struct Statistics {
    std::size_t samples;
    std::size_t speed_samples = 0;
    double duration_s;
    std::optional<double> min_speed_mps;
    std::optional<double> max_speed_mps;
    std::optional<double> mean_speed_mps;
};

Statistics summarize(const std::vector<Sample>& samples);

}  // namespace recording

#endif
