#include "registry.hpp"

#include <iomanip>
#include <iostream>
#include <limits>
#include <set>

using namespace nand_demo;

void print_command(const char* key, const Command& bytes) {
    std::cout << key;
    for (auto byte : bytes) {
        std::cout << "\t0x" << std::hex << std::uppercase << std::setw(2)
                  << std::setfill('0') << static_cast<int>(byte);
    }
    std::cout << std::dec << '\n';
}

void print_timing(const char* key, const Timing& timing) {
    std::cout << key << '\t' << timing.bound << '\t'
              << std::setprecision(std::numeric_limits<double>::max_digits10)
              << timing.ns << '\t' << timing.condition << '\n';
}

int main(int argc, char** argv) {
    if (argc != 2) return 1;
    std::set<std::string> seen;
    for (const auto& profile : profiles()) {
        if (!seen.insert(profile.model).second) {
            std::cerr << "Duplicate model: " << profile.model << '\n';
            return 3;
        }
    }
    const Profile* p = lookup(argv[1]);
    if (!p) return 2;
    std::cout << "vendor\t" << p->vendor << "\nmodel\t" << p->model << '\n';
    print_command("command.read", p->read);
    print_command("command.program", p->program);
    print_command("command.erase", p->erase);
    print_timing("timing.tCLS", p->t_cls);
    print_timing("timing.tWP", p->t_wp);
    print_timing("timing.tWH", p->t_wh);
}
