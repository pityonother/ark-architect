#include "skin_flow.hpp"
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <tuple>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#include <winsqlite/winsqlite3.h>
#else
#include <sqlite3.h>
#endif

using namespace hammer;
namespace fs = std::filesystem;
using std::vector;
using Error = std::runtime_error;

class Db {
    sqlite3* db = nullptr;
public:
    explicit Db(const string& file) {
        int rc = sqlite3_open_v2(file.c_str(), &db, SQLITE_OPEN_READONLY, nullptr);
        if (rc != SQLITE_OK) {
            string msg = db ? sqlite3_errmsg(db) : "SQLite open failed";
            sqlite3_close(db);
            throw Error(msg);
        }
    }
    Db(const Db&) = delete;
    ~Db() { sqlite3_close(db); }
    sqlite3* get() const { return db; }
};
class Query {
    sqlite3_stmt* s = nullptr;
public:
    Query(Db& db, const char* sql, const string& value="") {
        if (sqlite3_prepare_v2(db.get(),sql,-1,&s,nullptr)!=SQLITE_OK) throw Error(sqlite3_errmsg(db.get()));
        if (sqlite3_bind_parameter_count(s) && sqlite3_bind_text(s,1,value.c_str(),-1,SQLITE_TRANSIENT)!=SQLITE_OK) {
            sqlite3_finalize(s);
            throw Error("SQL parameter");
        }
    }
    Query(const Query&) = delete;
    ~Query() { sqlite3_finalize(s); }
    bool next() {
        int rc = sqlite3_step(s);
        if (rc==SQLITE_ROW) return true;
        if (rc==SQLITE_DONE) return false;
        throw Error(sqlite3_errmsg(sqlite3_db_handle(s)));
    }
    string text(int i) const {
        if (sqlite3_column_type(s,i)!=SQLITE_TEXT) throw Error("missing text in column "+std::to_string(i));
        return reinterpret_cast<const char*>(sqlite3_column_text(s,i));
    }
    int64_t number(int i) const {
        if (sqlite3_column_type(s,i)!=SQLITE_INTEGER) throw Error("missing integer in column "+std::to_string(i));
        return sqlite3_column_int64(s,i);
    }
    int index(int i) const {
        auto n=number(i);
        if (n<0 || n>INT32_MAX) throw Error("index out of range");
        return static_cast<int>(n);
    }
    Appearance appearance(int i) const {
        return {{text(i),number(i+1),number(i+2)},text(i+3)};
    }
};

#include "finish_search.hpp"

struct Observation { Appearance before, after; };
struct Input {
    std::map<int,vector<Entry>> stages;
    std::map<int,Observation> measured;
    std::map<std::tuple<string,int64_t,int64_t>,bool> matrix;
    std::map<int64_t,Skin> choices;
    bool eligible(const Entry& e, const Skin& c) const {
        auto it=matrix.find({e.structure,c.mod,c.series});
        if(it==matrix.end()) throw Error("missing eligibility "+e.structure+" / "+std::to_string(c.series));
        return it->second;
    }
};
static Input readDb(Db& db,const string& key) {
    Input data;
    Query eligibility(db,"SELECT structure,mod,series,applicable FROM eligibility");
    while(eligibility.next()) {
        data.matrix[{eligibility.text(0),eligibility.number(1),eligibility.number(2)}]=eligibility.index(3)!=0;
    }
    Query rows(db,"SELECT stage,id,built_idx,press,apply_skin,menu,structure,skin,mod,series,params,"
                  "before_skin,before_mod,before_series,before_params,actual_skin,actual_mod,actual_series,actual_params "
                  "FROM replay WHERE run=? ORDER BY stage,built_idx",key);
    while(rows.next()) {
        const Entry e{rows.index(0),rows.index(1),rows.index(2),rows.index(3),rows.index(4)!=0,
                      rows.index(5)!=0,rows.text(6),rows.appearance(7)};
        if (e.press<1 || e.stage<1 || data.measured.count(e.id)) throw Error("incomplete event stream");
        data.stages[e.stage].push_back(e);
        // Keep the observed results out of the input to the two functions.
        data.measured[e.id]={rows.appearance(11),rows.appearance(15)};
        const Skin& c=e.requested.skin;
        if(c.present()) {
            auto [at,added]=data.choices.emplace(c.series,c);
            if(!added && at->second!=c) throw Error("ambiguous series");
        }
    }
    Query total(db,"SELECT planned FROM run WHERE run=? AND collision=1",key);
    if(data.stages.empty() || !total.next() || total.number(0)!=static_cast<int64_t>(data.measured.size()))
        throw Error("need complete, ordered native results with default collision");
    return data;
}
static string quote(string v) {
    string s="\"";
    for(char c:v) {
        if(c=='"') s+='"';
        s+=c;
    }
    return s+"\"";
}
static string display(const Appearance& a) {
    if (!a.skin.present()) return "bare";
    string s=a.skin.series ? std::to_string(a.skin.series) : a.skin.path;
    if(a.data==empty) return s+"/empty";
    const auto i=a.data.find("VRT^");
    return s+"/"+(i==string::npos?a.data:a.data.substr(i,a.data.find('"',i)-i));
}
static const std::map<string,Policy> policies{
    {"stock",{}},{"build-copy",{true,false}},{"per-entry",{false,true}},{"both",{true,true}}
};
static bool replay(const Input& data, const string& run, const string& path, const string& version,
                   const vector<Slot>& choices, bool custom, int trace, std::ostream* csv) {
    const Policy policy=policies.at(version);
    const auto begin=std::chrono::steady_clock::now();
    int target=0, match=0, bare=0, affected=0, sameBefore=0, sameAfter=0, seen=0;
    const bool baseline=!custom && path=="recorded" && version=="stock";
    std::ostringstream detail;
    for(auto [stage,rows] : data.stages) {
        for (Entry& row : rows) {
            if(path!="recorded") {
                row.apply=path=="build";
                row.finish=path=="menu";
            }
        }
        const auto results=hammerPass(rows,policy,choices,[&](const Entry& e,const Skin& c){
            return data.eligible(e,c);
        });
        for(const auto& e:rows) {
            const auto& x=results.at(e.built);
            const auto& obs=data.measured.at(e.id);
            const bool before=x.before==obs.before, after=x.after==obs.after;
            ++seen;
            sameBefore+=before;
            sameAfter+=after;
            const bool correct=x.after==e.requested;
            if(e.requested.skin.present()) { ++target; match+=correct; }
            else { ++bare; affected+=!correct; }
            if(e.id==trace || (baseline && (!before || !after) && seen-sameAfter<4 && seen-sameBefore<4))
                detail<<"  #"<<e.id<<" hammer="<<stage<<" built="<<e.built<<" press="<<e.press
                    <<" skinOn="<<e.apply<<" target="<<display(e.requested)
                    <<" -> "<<display(x.before)<<" -> "<<x.decision
                    <<" "<<display(x.after)<<" | PIE "<<display(obs.before)<<" -> "<<display(obs.after)<<'\n';
            if(csv) *csv<<quote(run)<<','<<path<<','<<version<<','<<stage<<','<<e.id<<','<<e.built
                        <<','<<e.press<<','<<e.apply<<','<<e.finish<<','<<quote(e.structure)
                        <<','<<quote(display(e.requested))<<','<<quote(display(x.before))
                        <<','<<x.decision<<','<<x.slot<<','<<x.resolved<<','<<quote(display(x.after))
                        <<','<<quote(display(obs.before))<<','<<quote(display(obs.after))
                        <<','<<before<<','<<after<<','<<correct<<'\n';
        }
    }
    const auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-begin);
    std::cout<<run<<' '<<path<<' '<<version<<(custom?" explicit":"")
             <<" target="<<match<<'/'<<target<<" bare_changed="<<affected<<'/'<<bare
             <<" agrees_before="<<sameBefore<<'/'<<seen<<" agrees_final="<<sameAfter<<'/'<<seen
             <<" us="<<us.count()<<'\n'<<detail.str();
    return !baseline || (sameBefore==seen && sameAfter==seen);
}

static int mainUtf8(const vector<string>& args) {
    if(args.size()<2 || args.at(1)=="--help") {
        std::cout<<"HammerLab placements.sqlite --run source [--trace 366] [--all] [--csv new.csv]\n"
                   "  [--path recorded|build|menu] [--policy stock|build-copy|per-entry|both]\n"
                   "  [--choices 48117,48115,48121]  (explicit candidates, hypothetical)\n"
                   "HammerLab finish.sqlite --finish RUN [--tsv new.tsv]  (verify then search)\n";
        return args.size()<2 ? 2 : 0;
    }
    try {
        if(args.size()>=3 && args[2]=="--finish") {
            if(args.size()!=4 && !(args.size()==6 && args[4]=="--tsv"))
                throw Error("use --finish RUN [--tsv new.tsv]");
            Db db(args[1]);
            return finish_lab::run(db,args[3],args.size()==6?args[5]:"");
        }
        string key="source", path="recorded", version="stock", file, priority;
        int trace=-1;
        bool all=false;
        for(size_t i=2; i<args.size(); ++i) {
            const string a=args[i];
            if (a=="--all") { all=true; continue; }
            if (++i>=args.size()) throw Error("value required: "+a);
            if(a=="--run") key=args[i];
            else if(a=="--path") path=args[i];
            else if(a=="--policy") version=args[i];
            else if(a=="--trace") trace=std::stoi(args[i]);
            else if(a=="--csv") file=args[i];
            else if(a=="--choices") priority=args[i];
            else throw Error("unknown argument: "+a);
        }
        if(path!="recorded" && path!="build" && path!="menu") throw Error("unknown path");
        if(!policies.count(version)) throw Error("unknown policy");
        Db db(args.at(1));
        const Input data=readDb(db,key);
        if(trace>=0 && !data.measured.count(trace)) throw Error("trace ID not in data");
        vector<Slot> slots;
        if (priority.empty()) slots.emplace_back();
        else {
            std::istringstream input(priority);
            string token;
            std::set<int64_t> used;
            while(std::getline(input,token,',')) {
                size_t consumed=0;
                auto id=std::stoll(token,&consumed);
                if(consumed!=token.size() || !used.insert(id).second || !data.choices.count(id))
                    throw Error("invalid candidate");
                slots.emplace_back(data.choices.at(id));
            }
        }
        std::ofstream csv;
        if(!file.empty()) {
            const fs::path dest(std::u8string(file.begin(),file.end()));
            if(fs::exists(dest)) throw Error("output exists, please provide a new filename");
            csv.exceptions(std::ios::badbit | std::ios::failbit);
            csv.open(dest,std::ios::binary);
            csv<<"\xef\xbb\xbf" "run,path,policy,stage,id,built,press,apply,menu,structure,target,predicted_before,"
                 "decision,slot,resolved,predicted_final,measured_before,measured_final,same_before,same_final,as_requested\n";
        }
        bool ok=true;
        for (const string& p : (all ? vector<string>{"recorded","build","menu"} : vector<string>{path}))
            for (const string& v : (all ? vector<string>{"stock","build-copy","per-entry","both"} : vector<string>{version}))
                if(!replay(data,key,p,v,slots,!priority.empty(),trace,file.empty()?nullptr:&csv)) ok=false;
        if(csv.is_open()) csv.close();
        return ok ? 0 : 3;
    } catch(const std::exception& ex) {
        std::cerr<<"HammerLab: "<<ex.what()<<'\n';
        return 2;
    }
}

#ifdef _WIN32
int wmain(int argc, wchar_t** argv) {
    vector<string> args;
    for(int i=0; i<argc; ++i) {
        auto t=fs::path(argv[i]).u8string();
        args.emplace_back(reinterpret_cast<const char*>(t.data()),t.size());
    }
    return mainUtf8(args);
}
#else
int main(int argc, char** argv) {
    return mainUtf8(vector<string>(argv,argv+argc));
}
#endif
