# Adapted from src/test/isolation/specs/project-manager.spec of PostgreSQL 18.6.
# Project Manager test
#
# Ensure that the person who is on the project as a manager
# is flagged as a project manager in the person table.
#
# Any overlap between the transactions must cause a serialization failure.

setup { CREATE TABLE person (person_id int NOT NULL PRIMARY KEY, name text NOT NULL, is_project_manager bool NOT NULL); INSERT INTO person VALUES (1, 'Robert Haas', true); CREATE TABLE project (project_no int NOT NULL PRIMARY KEY, description text NOT NULL, project_manager int NOT NULL); }
teardown { DROP TABLE person, project; }

session s1
step b1 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step rx1 { SELECT count(*) FROM person WHERE person_id = 1 AND is_project_manager; }
step wy1 { INSERT INTO project VALUES (101, 'Build Great Wall', 1); }
step c1 { COMMIT; }

session s2
step b2 { BEGIN ISOLATION LEVEL SERIALIZABLE; }
step ry2 { SELECT count(*) FROM project WHERE project_manager = 1; }
step wx2 { UPDATE person SET is_project_manager = false WHERE person_id = 1; }
step c2 { COMMIT; }

session final
step final { SELECT 'person' AS tbl, person_id::text AS v1, name::text AS v2, is_project_manager::text AS v3 FROM person UNION ALL SELECT 'project', project_no::text, description::text, project_manager::text FROM project ORDER BY 1, 2, 3, 4; }

permutation b1 b2 rx1 wy1 c1 ry2 wx2 c2 final
permutation b1 b2 rx1 wy1 ry2 c1 wx2 c2 final
permutation b1 b2 rx1 wy1 ry2 wx2 c1 c2 final
permutation b1 b2 rx1 wy1 ry2 wx2 c2 c1 final
permutation b1 b2 rx1 ry2 wy1 c1 wx2 c2 final
permutation b1 b2 rx1 ry2 wy1 wx2 c1 c2 final
permutation b1 b2 rx1 ry2 wy1 wx2 c2 c1 final
permutation b1 b2 rx1 ry2 wx2 wy1 c1 c2 final
permutation b1 b2 rx1 ry2 wx2 wy1 c2 c1 final
permutation b1 b2 rx1 ry2 wx2 c2 wy1 c1 final
permutation b1 b2 ry2 rx1 wy1 c1 wx2 c2 final
permutation b1 b2 ry2 rx1 wy1 wx2 c1 c2 final
permutation b1 b2 ry2 rx1 wy1 wx2 c2 c1 final
permutation b1 b2 ry2 rx1 wx2 wy1 c1 c2 final
permutation b1 b2 ry2 rx1 wx2 wy1 c2 c1 final
permutation b1 b2 ry2 rx1 wx2 c2 wy1 c1 final
permutation b1 b2 ry2 wx2 rx1 wy1 c1 c2 final
permutation b1 b2 ry2 wx2 rx1 wy1 c2 c1 final
permutation b1 b2 ry2 wx2 rx1 c2 wy1 c1 final
permutation b1 b2 ry2 wx2 c2 rx1 wy1 c1 final
