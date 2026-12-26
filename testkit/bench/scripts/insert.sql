\set n :n + 1
\set id :client_id * 10000000 + :n
INSERT INTO bench_crowd VALUES (:id, 'a row that one of many clients writes');
