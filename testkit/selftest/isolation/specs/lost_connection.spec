setup { CREATE TABLE lost (value int); }

session t1
step t1_begin { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step t1_leave { SELECT pg_terminate_backend(pg_backend_pid()); }
step t1_commit { COMMIT; }

session final
step final { SELECT * FROM lost; }

permutation t1_begin t1_leave t1_commit final
