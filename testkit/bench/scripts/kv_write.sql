\set k random(1, :rows)
INSERT INTO kv VALUES (:k, 1, lpad(:k::bigint::text, 100, 'x')) ON CONFLICT (k) DO UPDATE SET n = kv.n + 1, v = excluded.v;
