#include "skin_flow.hpp"
#include <iostream>
using namespace hammer;

static void require(bool v, const char* message) {
    if (!v) throw std::runtime_error(message);
}
int main() {
    Skin a{"A",10,20}, b{"B",10,21};
    Appearance first{a, R"({"floatParams":[12.5],"nameParams":["label"],"objectParams":["/object"],"stringParams":["VRT^59"]})"};
    Appearance second{b,"VRT^1"};
    std::vector<Entry> entries = {{1,366,0,1,true,true,"wall",first},
                                  {1,367,1,1,false,true,"wall",second},
                                  {1,368,2,2,false,true,"wall",first},
                                  {1,369,3,3,false,true,"wall",{}}};
    auto allow = [](auto&, auto&) { return true; };
    auto run = [&](Policy p) { return hammerPass(entries, p, {{}}, allow); };
    auto x = run({});
    require(x[0].after.skin == a && x[0].after.data == empty, "class only, already skinned");
    require(x[1].after == second && x[1].resolved, "resolve placeholder");
    require(x[2].after.skin == b && x[2].after.data == first.data, "shared slot, parameters per entry");
    require(x[3].after.skin == b && x[3].after.data == empty, "compatible bare row");
    auto y = run({true,false});
    require(y[0].after == first && y[2].after != first, "buildCopy does not fix finish");
    auto z = run({false,true});
    require(z[0].after != first && z[2].after == first && !z[3].after.skin.present(), "per-entry only");
    auto q = run({true,true});
    for (size_t i=0; i<entries.size(); ++i) require(q[i].after == entries[i].requested, "both fixes");
    auto fixed = hammerPass(entries, {true,true}, {b,a}, allow);
    require(fixed[2].after.skin == b, "explicit first valid choice has priority");
    auto blocked = hammerPass(entries, {}, {b,a}, [&](const Entry&, const Skin& s){return s==a;});
    require(blocked[2].slot == 1 && blocked[1].after.skin == a, "eligibility applies");
    // Controls from actual Frontier / Steampunk clicks. A blank class
    // retains VRT, including 0. The first successful bind crosses a 10-piece
    // tick, and a later blank cannot clear the already-bound template slot.
    std::vector<Entry> prefix;
    for (int i=0; i<14; ++i) {
        Appearance wire{i==11 ? a : i==13 ? b : Skin{}, i%2 ? "VRT^0" : "VRT^1"};
        prefix.push_back({1,500+i,i,i<6 ? 1 : 2,false,true,"floor",wire});
    }
    auto late=hammerPass(prefix,{}, {Slot{},b},allow);
    auto early=hammerPass(prefix,{}, {b,Slot{}},allow);
    for (int i=0;i<14;++i) {
        require(late[i].after.skin==(i<11 ? b : a), "empty prefix and one binding");
        require(late[i].after.data==prefix[i].requested.data, "wire data is retained");
        require(late[i].resolved==(i==11), "resolve only once per hammer");
        require(early[i].after.skin==b && !early[i].resolved, "first eligible slot wins");
    }
    auto ignored = hammerPass(entries, {}, {}, allow);
    require(!ignored[1].after.skin.present(), "no candidate");
    for (auto& e : entries) e.press = 1;
    auto noBreak = run({});
    for (size_t i=0; i<x.size(); ++i) require(noBreak[i].after == x[i].after, "no reset after pause");
    bool refused = false;
    try { hammerPass(entries, {true,true}, {{}}, [](auto&,auto&){return false;}); }
    catch (const std::exception&) { refused=true; }
    require(refused, "no unsupported grant");
    entries[2].built = 3;
    try { run({}); return 1; } catch (const std::exception&) {}
    std::cout<<"Skin flow controls passed.\n";
}
