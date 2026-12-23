-- All records are rebuildable. Personal drafts live in a different writable SQLite file.
CREATE TABLE objects(sha TEXT PRIMARY KEY, offset INTEGER NOT NULL, size INTEGER NOT NULL CHECK(size>0)) WITHOUT ROWID;
CREATE TABLE assets(id TEXT PRIMARY KEY, sha TEXT NOT NULL REFERENCES objects, kind TEXT NOT NULL, mime TEXT NOT NULL) WITHOUT ROWID;
CREATE INDEX assets_kind ON assets(kind);
CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE structures(path TEXT PRIMARY KEY, label TEXT, tag TEXT, tier TEXT, item TEXT, geometry TEXT REFERENCES assets) WITHOUT ROWID;
CREATE INDEX structures_tag ON structures(tag,tier);
CREATE TABLE surfaces(name TEXT PRIMARY KEY, asset TEXT NOT NULL REFERENCES assets) WITHOUT ROWID;
CREATE TABLE sources(plugin TEXT PRIMARY KEY, modId TEXT NOT NULL, version TEXT, title TEXT) WITHOUT ROWID;
CREATE TABLE skins(id INTEGER PRIMARY KEY, plugin TEXT REFERENCES sources, title TEXT, path TEXT, cosmeticId INTEGER, modId TEXT);
CREATE TABLE looks(id INTEGER PRIMARY KEY, skin INTEGER NOT NULL REFERENCES skins, variant INTEGER, tag TEXT, decor INTEGER, title TEXT, series INTEGER);
CREATE INDEX looks_by_skin ON looks(skin,variant,tag);
CREATE TABLE look_meshes(appearance INTEGER REFERENCES looks, part INTEGER, mesh TEXT REFERENCES assets, PRIMARY KEY(appearance,part)) WITHOUT ROWID;
CREATE TABLE works(id TEXT PRIMARY KEY, title TEXT, author TEXT, mode TEXT, cover TEXT REFERENCES assets, pieces INTEGER) WITHOUT ROWID;
CREATE TABLE templates(work TEXT REFERENCES works, part INTEGER, original TEXT REFERENCES assets, pieces INTEGER, model TEXT REFERENCES assets, PRIMARY KEY(work,part)) WITHOUT ROWID;
CREATE TABLE terrain(name TEXT PRIMARY KEY, heights TEXT REFERENCES assets, foliage TEXT REFERENCES assets, scenery TEXT REFERENCES assets) WITHOUT ROWID;
