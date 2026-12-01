#include "registry.hpp"

namespace nand_demo {
const std::vector<Profile>& profiles() {
    static const std::vector<Profile> entries = {
        {"Samsung-demo", "SIM-A",
         {0x00, 0x30}, {0x80, 0x10}, {0x60, 0xD0},
         {"min", 12.0, "demo-mode-A"}, {"min", 15.0, "demo-mode-A"},
         {"min", 10.0, "demo-mode-A"}},
        // Add NAND profiles here
    };
    return entries;
}

const Profile* lookup(const std::string& model) {
    for (const auto& profile : profiles()) {
        if (profile.model == model) {
            return &profile;
        }
    }
    return nullptr;
}
}  // namespace nand_demo
