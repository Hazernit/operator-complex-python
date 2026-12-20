#include "recording.hpp"
#include "statistics.hpp"

#include <exception>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <locale>
#include <optional>

namespace {

void print_speed(const char* label, std::optional<double> value) {
    std::cout << label << '=';
    if (value) {
        std::cout << *value;
    } else {
        std::cout << "null";
    }
    std::cout << '\n';
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: recording_stats INPUT.csv\n";
        return 2;
    }

    try {
        std::ifstream input(argv[1], std::ios::binary);
        if (!input) {
            std::cerr << "error: could not open input file\n";
            return 1;
        }
        const auto stats = recording::summarize(recording::read_csv(input));
        std::cout.imbue(std::locale::classic());
        std::cout << std::fixed << std::setprecision(6)
                  << "samples=" << stats.samples << '\n'
                  << "speed_samples=" << stats.speed_samples << '\n'
                  << "duration_s=" << stats.duration_s << '\n';
        print_speed("min_speed_mps", stats.min_speed_mps);
        print_speed("max_speed_mps", stats.max_speed_mps);
        print_speed("mean_speed_mps", stats.mean_speed_mps);
        return std::cout ? 0 : 1;
    } catch (const std::exception& error) {
        std::cerr << "error: " << error.what() << '\n';
        return 1;
    }
}
