"""One-off: move draft-v1.5 rows (file='draft15:all') written by earlier draft test runs out of the frozen revision_log
into revision_log_draft15 (copied first, then deleted). Prints counts."""
import spine_db as S
con = S.connect()
con.execute("CREATE TABLE IF NOT EXISTS revision_log_draft15 AS SELECT * FROM revision_log WHERE 0")
n = con.execute("SELECT COUNT(*) FROM revision_log WHERE file='draft15:all'").fetchone()[0]
con.execute("INSERT INTO revision_log_draft15 SELECT * FROM revision_log WHERE file='draft15:all'")
con.execute("DELETE FROM revision_log WHERE file='draft15:all'")
con.commit()
print("moved", n, "rows; revision_log_draft15 now", con.execute("SELECT COUNT(*) FROM revision_log_draft15").fetchone()[0])
