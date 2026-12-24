#pragma once
// Included after the existing read-only SQLite adapter. The wire request and
// the intended appearance have different roles. Never resolve slots from goal.
#include <algorithm>
#include <limits>

namespace finish_lab {
struct Row {
    Entry wire;
    Appearance goal, before, after;
};
using Slots = vector<string>;
struct Case {
    vector<Row> rows;
    Slots chosen;
    std::map<string,Skin> available;
    std::map<std::pair<string,string>,bool> valid;
    std::map<string,string> byPath;

    string label(const Skin& s) const {
        if (!s.present()) {
            if (s != Skin{}) throw Error("ambiguous empty identity");
            return "-";
        }
        auto id = byPath.at(s.path);
        if (available.at(id)!=s) throw Error("path and IDs disagree");
        return id;
    }
    bool accepts(const Entry& e,const Skin& s) const {
        return valid.at({e.structure,label(s)});
    }
};
inline string sequence(const Slots& slots) {
    string s;
    for (const auto& k:slots) s+=(s.empty()?"":">")+k;
    return s;
}
struct Tally {
    int hits=0, dressed=0, bare=0, changed=0, mismatch=0, first=-1, at=-1, switchId=-1;
    bool exact() const { return changed==0 && hits==dressed; }
};
inline Tally simulate(const Case& c,const Slots& keys, std::ostream* detail=nullptr) {
    vector<Slot> slots;
    std::set<string> used;
    for (const string& k:keys) {
        if (!used.insert(k).second) throw Error("duplicate menu slot");
        slots.push_back(k=="T" ? Slot{} : Slot{c.available.at(k)});
    }
    if (slots.empty()) throw Error("missing menu");
    Eligible valid=[&](const Entry& e,const Skin& s){return c.accepts(e,s);};
    Tally t;
    for (auto& row:c.rows) {
        const auto& e=row.wire;
        // One list per hammer. Application batches never recreate the list.
        auto x=atCompletion(e,atPlacement(e,{},valid),{},slots,valid);
        if (x.resolved) {
            if (t.at!=-1) throw Error("multiple template resolutions");
            t.at=e.built;
            t.switchId=e.id;
        }
        const bool hit=x.after==row.goal;
        if (row.goal.skin.present()) { ++t.dressed; t.hits+=hit; }
        else { ++t.bare; t.changed+=!hit; }
        if (!hit && t.first<0) t.first=e.id;
        t.mismatch+=(x.before!=row.before || x.after!=row.after);
        if (detail) *detail<<e.stage<<'\t'<<e.built<<'\t'<<e.id<<'\t'<<e.press<<'\t'<<sequence(keys)
           <<'\t'<<c.label(e.requested.skin)<<'\t'<<x.resolved<<'\t'<<x.slot<<'\t'<<c.label(row.goal.skin)
           <<'\t'<<c.label(x.after.skin)<<'\t'<<c.label(row.after.skin)<<'\t'<<hit<<'\t'<<x.after.data
           <<'\t'<<row.goal.data<<'\t'<<row.after.data<<'\n';
    }
    return t;
}
inline std::map<int,Case> loadCases(Db& db,const string& run) {
    Case base;
    Query skins(db,"SELECT label,path,mod,series FROM family WHERE run=? ORDER BY label",run);
    while (skins.next()) {
        string id=skins.text(0);
        Skin skin{skins.text(1),skins.number(2),skins.number(3)};
        if (id.empty() || id=="T" || id=="-" || id.find_first_not_of("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_")!=string::npos
            || !skin.present() || !base.available.emplace(id,skin).second
            || !base.byPath.emplace(skin.path,id).second) throw Error("invalid family table");
    }
    if (base.available.empty() || base.available.size()>5) throw Error("expected one to five independent families");
    Query matrix(db,"SELECT structure,label,valid FROM allowed WHERE run=?",run);
    while (matrix.next()) {
        int flag=matrix.index(2);
        if (flag>1 || !base.available.count(matrix.text(1))
            || !base.valid.emplace(std::make_pair(matrix.text(0),matrix.text(1)),flag==1).second)
            throw Error("invalid applicability");
    }
    std::map<int,Case> cases;
    std::set<int> ids;
    Query rows(db,"SELECT stage,built,id,press,structure,wire_skin,wire_mod,wire_series,wire_data,"
        "target_skin,target_mod,target_series,target_data,before_skin,before_mod,before_series,before_data,"
        "after_skin,after_mod,after_series,after_data FROM evidence WHERE run=? ORDER BY stage,built",run);
    while(rows.next()) {
        int stage=rows.index(0);
        auto& group=cases.try_emplace(stage,base).first->second;
        Row r{{stage,rows.index(2),rows.index(1),rows.index(3),false,true,rows.text(4),rows.appearance(5)},
              rows.appearance(9),rows.appearance(13),rows.appearance(17)};
        if (stage<1 || r.wire.built!=static_cast<int>(group.rows.size()) || r.wire.press<1
           || (!group.rows.empty() && group.rows.back().wire.press>r.wire.press)
           || !ids.insert(r.wire.id).second || r.before!=Appearance{} || group.rows.size()>=2000)
            throw Error("incomplete or non-menu evidence");
        for (auto& a : {r.wire.requested,r.goal,r.after}) base.label(a.skin);
        for (auto& [id,skin]:base.available) (void)base.accepts(r.wire,skin);
        group.rows.push_back(r);
    }
    Query choice(db,"SELECT stage,position,label FROM selected WHERE run=? ORDER BY stage,position",run);
    while(choice.next()) {
        auto& v=cases.at(choice.index(0)).chosen;
        if (choice.index(1)!=static_cast<int>(v.size())) throw Error("missing choice");
        v.push_back(choice.text(2));
    }
    Query meta(db,"SELECT total,stages FROM experiment WHERE run=? AND default_collision=1 AND confirmed=1",run);
    if (!meta.next() || ids.empty() || static_cast<int>(ids.size())!=meta.index(0)
        || static_cast<int>(cases.size())!=meta.index(1) || cases.rbegin()->first!=meta.index(1) || meta.next())
        throw Error("need complete observations with default collision");
    return cases;
}
inline int run(Db& db,const string& key,const string& name) {
    auto cases=loadCases(db,key);
    for (const auto& [stage,c]:cases) {
        const auto t=simulate(c,c.chosen);
        std::cout<<key<<" stage="<<stage<<" observed_menu="<<sequence(c.chosen)
                 <<" rows="<<c.rows.size()<<" disagreements="<<t.mismatch
                 <<" target="<<t.hits<<"/"<<t.dressed<<" bare_changed="<<t.changed<<"/"<<t.bare
                 <<" bind_at="<<t.at<<" id="<<t.switchId<<'\n';
        if(t.mismatch) throw Error("stock replay disagrees with observation, refusing projection");
    }
    std::ofstream file;
    if (!name.empty()) {
        fs::path out(std::u8string(name.begin(),name.end()));
        if (fs::exists(out)) throw Error("report already exists");
        file.exceptions(std::ios::badbit | std::ios::failbit);
        file.open(out,std::ios::binary);
        file<<"stage\tbuilt\tid\tpress\tchoices\twire\tbind\tslot\ttarget\tpredicted\tobserved\tcorrect\tpredicted_data\ttarget_data\tobserved_data\n";
    }
    for (const auto& [stage,c]:cases) {
        Slots menu{"T"},prefix,best;
        for(auto& [id,skin]:c.available) menu.push_back(id);
        int tested=0,exact=0,minimum=0;
        size_t least=std::numeric_limits<size_t>::max();
        vector<string> examples;
        std::function<void()> search=[&](){
            for(const auto& slot:menu) {
                if(std::find(prefix.begin(),prefix.end(),slot)!=prefix.end()) continue;
                prefix.push_back(slot);
                auto t=simulate(c,prefix);
                ++tested;
                if(t.exact()) {
                    ++exact;
                    if (prefix.size()<least) {
                        least=prefix.size(); minimum=0; examples.clear(); best=prefix;
                    }
                    if (prefix.size()==least) {
                        ++minimum;
                        if(examples.size()<5) examples.push_back(sequence(prefix));
                    }
                }
                search();
                prefix.pop_back();
            }
        };
        search();
        std::cout<<"  conditional stage="<<stage<<" tested="<<tested<<" exact="<<exact
                 <<" shortest_length="<<best.size()<<" shortest_count="<<minimum;
        for(const auto& v:examples) std::cout<<" "<<v;
        std::cout<<'\n';
        auto result=simulate(c,best.empty()?c.chosen:best,file.is_open()?&file:nullptr);
        std::cout<<"  "<<(best.empty()?"no_exact_menu":"conditional_best")<<" target="<<result.hits<<"/"<<result.dressed
                 <<" bare_changed="<<result.changed<<"/"<<result.bare<<" bind_at="<<result.at<<" id="<<result.switchId<<'\n';
    }
    if(file.is_open()) file.close();
    return 0;
}
} // namespace finish_lab
