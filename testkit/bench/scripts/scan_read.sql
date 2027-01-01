\set size :rows / 5
\set first random(0, 4) * :size + 1
\set last :first + :size - 1
BEGIN;
SELECT count(*) AS rows_seen, sum(n) AS total FROM scanned WHERE id BETWEEN :first AND :last \gset
INSERT INTO scan_results (rows_seen, total) VALUES (:rows_seen, :total);
COMMIT;
