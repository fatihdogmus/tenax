\set size :rows / 5
\set start random(0, 4) * :size + 1
\set one random(0, :size - 1)
\set other (:one + random(1, :size - 1)) % :size
\set gives :start + :one
\set takes :start + :other
UPDATE scanned SET n = n + CASE WHEN id = :takes THEN 1 ELSE -1 END, changes = changes + 1 WHERE id IN (:gives, :takes);
