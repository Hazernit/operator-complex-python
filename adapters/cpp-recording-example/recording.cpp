#include "recording.hpp"

#include <algorithm>
#include <cmath>
#include <locale>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>

namespace recording {
namespace {

constexpr std::size_t max_rows = 1024;
constexpr std::size_t max_line_bytes = 64;

[[noreturn]] void reject(std::size_t number, const char* reason) {
    throw std::runtime_error("line " + std::to_string(number) + ": " + reason);
}

bool read_line(std::istream& source, std::string& line, std::size_t number) {
    line.clear();
    char byte;
    while (source.get(byte)) {
        if (byte == '\n') {
            return true;
        }
        if (byte == '\r') {
            if (!source.get(byte) || byte != '\n') {
                reject(number, "expected LF after CR");
            }
            return true;
        }
        if (line.size() == max_line_bytes) {
            reject(number, "line exceeds 64 bytes");
        }
        line.push_back(byte);
    }
    if (source.bad() || !source.eof()) {
        reject(number, "input read failed");
    }
    return !line.empty();
}

bool digits(std::string_view value) {
    return !value.empty() && std::all_of(value.begin(), value.end(), [](char c) {
        return c >= '0' && c <= '9';
    });
}

double number(std::string_view value, std::size_t line, const char* reason) {
    const auto point = value.find('.');
    if (!digits(value.substr(0, point)) ||
        (point != std::string_view::npos && !digits(value.substr(point + 1)))) {
        reject(line, reason);
    }
    std::istringstream input{std::string(value)};
    input.imbue(std::locale::classic());
    double result;
    if (!(input >> std::noskipws >> result) || !input.eof() || !std::isfinite(result)) {
        reject(line, reason);
    }
    return result;
}

Sample read_sample(std::string_view row, std::size_t line) {
    const auto comma = row.find(',');
    if (comma == std::string_view::npos || row.find(',', comma + 1) != std::string_view::npos) {
        reject(line, "expected two comma-separated fields");
    }
    const auto time = number(row.substr(0, comma), line, "invalid time_s");
    const auto speed = row.substr(comma + 1);
    return {time, speed.empty() ? std::nullopt
                              : std::optional<double>{number(speed, line, "invalid speed_mps")}};
}

}  // namespace

std::vector<Sample> read_csv(std::istream& source) {
    std::string line;
    if (!read_line(source, line, 1) || line != "time_s,speed_mps") {
        reject(1, "expected header time_s,speed_mps");
    }

    std::vector<Sample> samples;
    for (std::size_t number = 2; read_line(source, line, number); ++number) {
        if (samples.size() == max_rows) {
            reject(number, "recording exceeds 1024 samples");
        }
        const auto sample = read_sample(line, number);
        if (!samples.empty() && sample.time_s <= samples.back().time_s) {
            reject(number, "time_s must strictly increase");
        }
        samples.push_back(sample);
    }
    if (samples.empty()) {
        reject(2, "recording has no samples");
    }
    return samples;
}

}  // namespace recording
