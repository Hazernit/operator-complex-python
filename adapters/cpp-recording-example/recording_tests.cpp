#include "recording.hpp"
#include "statistics.hpp"

#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>

namespace {

constexpr const char* header = "time_s,speed_mps\n";

void check(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

std::vector<recording::Sample> parse(const std::string& text) {
    std::istringstream input(text);
    return recording::read_csv(input);
}

void expect_error(const std::string& text, std::string_view expected) {
    try {
        parse(text);
    } catch (const std::runtime_error& error) {
        if (std::string_view(error.what()).find(expected) == std::string_view::npos) {
            throw;
        }
        return;
    }
    throw std::runtime_error("invalid recording was accepted");
}

void test_statistics() {
    const auto stats = recording::summarize(parse("time_s,speed_mps\r\n2,0\r\n3,\r\n5,2.25"));
    check(stats.samples == 3 && stats.speed_samples == 2, "zero and missing speed differ");
    check(stats.duration_s == 3.0, "duration is relative to the first sample");
    check(stats.min_speed_mps == 0.0 && stats.max_speed_mps == 2.25, "incorrect extrema");
    check(stats.mean_speed_mps == 1.125, "missing speeds must not contribute to the mean");

    const auto unknown = recording::summarize(parse(std::string(header) + "0,"));
    check(unknown.samples == 1 && unknown.speed_samples == 0 && unknown.duration_s == 0.0,
          "single sample with a missing speed");
    check(!unknown.min_speed_mps && !unknown.max_speed_mps && !unknown.mean_speed_mps,
          "missing speeds alone must result in missing statistics");
}

void test_rejections() {
    expect_error("", "line 1: expected header");
    expect_error("time_s,velocity\n0,0\n", "line 1: expected header");
    expect_error(header, "line 2: recording has no samples");
    expect_error(std::string(header) + "0,0\n\n", "line 3: expected two");
    expect_error(std::string(header) + "0,0\r", "line 2: expected LF");
    expect_error(std::string(header) + "0,0,1\n", "line 2: expected two");
    expect_error(std::string(header) + ",0\n", "line 2: invalid time_s");
    expect_error(std::string(header) + "1,0\n1,0\n", "line 3: time_s must strictly increase");
    expect_error(std::string(header) + "2,0\n1,0\n", "line 3: time_s must strictly increase");
    for (const char* invalid : {"-1", "inf", "NaN", "1.5x", "1e2", ".1", "1.", " 0", "\"2\""}) {
        expect_error(std::string(header) + "0," + invalid + "\n", "line 2: invalid speed_mps");
    }
}

void test_bounds() {
    const std::string maximum_line = "0," + std::string(62, '1');
    check(parse(std::string(header) + maximum_line).size() == 1, "64-byte line must be accepted");
    expect_error(std::string(header) + maximum_line + '1', "line 2: line exceeds 64 bytes");

    std::string maximum_recording = header;
    for (int time = 0; time < 1024; ++time) {
        maximum_recording += std::to_string(time) + ",1\n";
    }
    check(parse(maximum_recording).size() == 1024, "1024 samples must be accepted");
    expect_error(maximum_recording + "1024,1\n", "line 1026: recording exceeds 1024 samples");
}

}  // namespace

int main() {
    try {
        test_statistics();
        test_rejections();
        test_bounds();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
