#pragma once
// Independent reconstruction of two skin-routing branches observed in 5.8.3.
// It accepts already placed and authorized inputs. No editor or game APIs.
#include <cstdint>
#include <functional>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace hammer {
using std::string;
inline const string empty = R"({"floatParams":[],"nameParams":[],"objectParams":[],"stringParams":[]})";

struct Skin {
    string path = "None";
    int64_t mod = 0, series = 0;
    bool present() const { return path != "None" && !path.empty(); }
    bool operator==(const Skin&) const = default;
};

struct Appearance {
    Skin skin;
    string data = empty; // One opaque, canonical payload. Do not interpret VRT as an array subscript.
    bool operator==(const Appearance&) const = default;
};

struct Entry {
    int stage, id, built, press;
    bool apply, finish;
    string structure;
    Appearance requested;
};
struct Policy {
    bool buildCopy = false;
    bool localTemplate = false;
};
using Slot = std::optional<Skin>;         // nullopt = unresolved Template Skins
using Eligible = std::function<bool(const Entry&, const Skin&)>;
struct Outcome {
    Appearance before, after;
    string decision;
    int slot = -1;
    bool resolved = false;
};

// Only the *current* network batch is cleared between presses. The immutable
// template and the placed entries are separate. There is no VRT queue.
inline Appearance atPlacement(const Entry& e, Policy policy, const Eligible& valid) {
    if (!e.apply || !e.requested.skin.present()) return {};
    // Model domain: families that actually passed this stage's checks.
    // A proposed change must not silently grant an unsupported family.
    if (!valid(e, e.requested.skin)) throw std::runtime_error("unverified placement eligibility");
    // Break here at #366. The modeled stock path supplies the skin identity
    // without its persistent payload. The buildCopy experiment carries both.
    return {e.requested.skin, policy.buildCopy ? e.requested.data : empty};
}

inline Outcome atCompletion(const Entry& e, const Appearance& before, Policy policy,
                            std::vector<Slot>& slots, const Eligible& valid) {
    Outcome out{before, before, "no-menu"};
    if (!e.finish) return out;
    if (before.skin.present()) {
        out.decision = "skip-skinned";
        return out;
    }
    out.decision = "no-match";
    for (size_t j = 0; j < slots.size(); ++j) {
        Slot candidate = slots[j];
        if (!candidate) {
            if (!e.requested.skin.present()) continue;
            candidate = e.requested.skin;
            out.resolved = true;
            // Stock resolution persists even when the current target rejects it.
            // The localTemplate experiment resolves only this entry.
            if (!policy.localTemplate) slots[j] = candidate;
        }
        if (!valid(e, *candidate)) continue;
        out.slot = static_cast<int>(j);
        out.decision = "menu";
        out.after = {*candidate, e.requested.data};
        break;
    }
    return out;
}

inline std::vector<Outcome> hammerPass(const std::vector<Entry>& entries, Policy policy,
                                       std::vector<Slot> slots, const Eligible& valid) {
    std::vector<Appearance> placed;
    std::vector<Outcome> result;
    if (entries.empty()) throw std::runtime_error("empty stage");
    int press = 0;
    for (const Entry& e : entries) {
        if (e.built != static_cast<int>(placed.size()) || e.stage != entries.front().stage ||
            e.finish != entries.front().finish || e.press < press)
            throw std::runtime_error("missing, repeated or inconsistent indices");
        press = e.press;
        placed.push_back(atPlacement(e, policy, valid));
    }
    for (const Entry& e : entries) {
        result.push_back(atCompletion(e, placed.at(e.built), policy, slots, valid));
    }
    return result;
}
} // namespace hammer
