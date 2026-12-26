\set id random(1, :rows)
SELECT name FROM bench_rows WHERE id = :id;
