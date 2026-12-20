#ifndef OPERATOR_CPP_RECORDING_RECORDING_HPP
#define OPERATOR_CPP_RECORDING_RECORDING_HPP

#include <istream>
#include <optional>
#include <vector>

namespace recording {

struct Sample {
    double time_s;
    std::optional<double> speed_mps;
};

std::vector<Sample> read_csv(std::istream& source);

}  // namespace recording

#endif
