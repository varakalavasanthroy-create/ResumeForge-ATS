"""Private profile and application journal inside the owned local job directory."""
import hashlib
import json
import sqlite3
from contextlib import closing

from .optimizer import validate
from .records import Application, application_key, journal


class LocalWorkspace:
    def __init__(self, manager):
        self.manager = manager
        self.path = manager.root / "career.sqlite"

    def _connect(self):
        if self.path.is_symlink():
            raise ValueError("Career journal must be an owned regular file")
        if self.path.exists() and self.path.stat().st_size > 10_000_000:
            raise ValueError("Private career journal exceeds its retention budget")
        return sqlite3.connect(self.path, timeout=2)

    def profile(self, facts=None, expected=None):
        with self.manager.lock, closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS profiles(id INTEGER PRIMARY KEY, sha TEXT, payload TEXT)"
            )
            current = connection.execute(
                "SELECT sha,payload FROM profiles ORDER BY id DESC LIMIT 1"
            ).fetchone()
            revision, current_facts = ("", []) if current is None else (current[0], json.loads(current[1]))
            if current is not None:
                if hashlib.sha256(current[1].encode("utf-8")).hexdigest() != revision:
                    raise ValueError("Stored profile integrity mismatch")
                validate(current_facts)
            if facts is not None:
                if expected != revision:
                    raise ValueError("Profile changed; reload before saving")
                if not isinstance(facts, list) or len(facts) > 100:
                    raise ValueError("Profile supports at most one hundred evidence records")
                validate(facts)
                payload = json.dumps(facts, sort_keys=True, ensure_ascii=False)
                if len(payload.encode("utf-8")) > 250_000:
                    raise ValueError("Profile exceeds its byte budget")
                revision = hashlib.sha256(payload.encode("utf-8")).hexdigest()
                connection.execute("INSERT INTO profiles(sha,payload) VALUES(?,?)", (revision, payload))
                connection.execute("DELETE FROM profiles WHERE id NOT IN "
                                   "(SELECT id FROM profiles ORDER BY id DESC LIMIT 20)")
                current_facts = facts
            return {"revision": revision, "evidence": current_facts,
                    "source_authenticity_verified": False, "local_only": True}

    def record(self, model=None):
        with self.manager.lock:
            with closing(self._connect()) as connection, connection:
                names = {row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                queries = {"entries": "SELECT COUNT(*) FROM entries",
                           "application_events": "SELECT COUNT(*) FROM application_events"}
                count = sum(connection.execute(query).fetchone()[0]
                            for table, query in queries.items() if table in names)
                if model is not None and count >= 1000:
                    raise ValueError("Career journal event retention limit reached")
            return journal(self.path, model)

    def applications(self):
        with self.manager.lock, closing(self._connect()) as connection, connection:
            table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='application_events'"
            ).fetchone()
            latest = {}
            if table:
                for payload, in connection.execute(
                    "SELECT payload FROM application_events ORDER BY id"
                ):
                    record = Application.model_validate_json(payload)
                    latest[application_key(record)] = record
            return [record.model_dump(mode="json") for record in latest.values()]

    def delete(self):
        with self.manager.lock:
            self.path.unlink(missing_ok=True)
