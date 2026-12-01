#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace nand_demo {
using Command = std::vector<std::uint8_t>;

struct Timing {
    std::string bound;
    double ns;
    std::string condition;
};

struct Profile {
    std::string vendor;
    std::string model;
    Command read;
    Command program;
    Command erase;
    Timing t_cls;
    Timing t_wp;
    Timing t_wh;
};

const std::vector<Profile>& profiles();
const Profile* lookup(const std::string& model);
}  // namespace nand_demo
