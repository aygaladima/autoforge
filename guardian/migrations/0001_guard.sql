CREATE TABLE guard (
 id INTEGER PRIMARY KEY CHECK(id=1), seq INTEGER NOT NULL DEFAULT 0,
 seen INTEGER NOT NULL DEFAULT 0, approved INTEGER NOT NULL DEFAULT 0,
 deadline INTEGER NOT NULL DEFAULT 0, snapshot TEXT NOT NULL DEFAULT '',
 backup INTEGER NOT NULL DEFAULT 0, digest TEXT NOT NULL DEFAULT '',
 stopped INTEGER NOT NULL DEFAULT 0, reason TEXT NOT NULL DEFAULT 'awaiting first heartbeat',
 cron INTEGER NOT NULL DEFAULT 0
);
INSERT INTO guard(id) VALUES(1);
CREATE TABLE events (
 id INTEGER PRIMARY KEY, at INTEGER NOT NULL, kind TEXT NOT NULL,
 seq INTEGER NOT NULL, until_time INTEGER NOT NULL, evidence TEXT NOT NULL
);
CREATE INDEX events_age ON events(at);
CREATE TRIGGER record_beat AFTER UPDATE OF seq ON guard WHEN NEW.seq>OLD.seq BEGIN
 INSERT INTO events(at,kind,seq,until_time,evidence) VALUES(NEW.seen,'heartbeat',NEW.seq,NEW.deadline,'');
 INSERT INTO events(at,kind,seq,until_time,evidence) SELECT NEW.seen,'authorization',NEW.seq,NEW.deadline,NEW.snapshot WHERE NEW.approved>OLD.approved;
 INSERT INTO events(at,kind,seq,until_time,evidence) SELECT NEW.seen,'backup',NEW.seq,NEW.deadline,NEW.digest WHERE NEW.backup>OLD.backup;
END;
CREATE TRIGGER record_stop AFTER UPDATE OF stopped ON guard WHEN NEW.stopped>OLD.stopped BEGIN
 INSERT INTO events(at,kind,seq,until_time,evidence) VALUES(NEW.stopped,'suspended',NEW.seq,NEW.deadline,NEW.reason);
END;
