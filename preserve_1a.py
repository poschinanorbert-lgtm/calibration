import spine_db as S
c = S.connect()
c.execute("DROP TABLE IF EXISTS cov_slice1a_year_v1")
c.execute("CREATE TABLE cov_slice1a_year_v1 AS SELECT * FROM cov_slice1a_year")
c.commit()
print("cov_slice1a_year_v1 rows", c.execute("SELECT COUNT(*) FROM cov_slice1a_year_v1").fetchone()[0])
