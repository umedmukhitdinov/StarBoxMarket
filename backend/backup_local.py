"""Make a consistent snapshot and verify it by restoring to a second SQLite file."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile

folder = Path(__file__).resolve().parents[1] / ".local"
source = folder / "market.db"
if not source.is_file():
    raise SystemExit("Start the local server first")
target = folder / datetime.now(timezone.utc).strftime("market-%Y%m%d-%H%M%S-%f.db")
with sqlite3.connect(source) as original, sqlite3.connect(target) as snapshot:
    original.backup(snapshot)
    with tempfile.TemporaryDirectory() as temp:
        restored = sqlite3.connect(Path(temp) / "restored.db")
        try:
            snapshot.backup(restored)
            if restored.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("Integrity check failed")
            if restored.execute("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("Broken foreign key")
            if list(snapshot.iterdump()) != list(restored.iterdump()):
                raise RuntimeError("Restored data differs")
        finally:
            restored.close()
print("Verified", target.name)
