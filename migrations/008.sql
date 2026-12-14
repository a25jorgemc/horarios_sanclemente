CREATE TABLE student_cohorts(student INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,cohort INTEGER NOT NULL REFERENCES cohorts, repeating INTEGER NOT NULL DEFAULT 0 CHECK(repeating IN (0,1)), PRIMARY KEY(student,cohort));
INSERT INTO student_cohorts(student,cohort,repeating) SELECT id,cohort,repeating FROM users WHERE role='student' AND cohort IS NOT NULL;
INSERT INTO student_cohorts(student,cohort,repeating) SELECT DISTINCT e.student,e.cohort,0 FROM enrollments e JOIN users u ON u.id=e.student JOIN cohorts h ON h.id=u.cohort JOIN cohorts g ON g.id=e.cohort WHERE g.cycle<>h.cycle AND NOT EXISTS (SELECT 1 FROM enrollments e2 JOIN cohorts g2 ON g2.id=e2.cohort WHERE e2.student=e.student AND g2.cycle=g.cycle AND (g2.year>g.year OR (g2.year=g.year AND g2.id<g.id))) ON CONFLICT DO NOTHING;
UPDATE student_cohorts SET repeating=1 WHERE cohort IN (SELECT id FROM cohorts WHERE year=2) AND EXISTS (SELECT 1 FROM enrollments e JOIN cohorts g ON g.id=e.cohort JOIN cohorts home ON home.id=student_cohorts.cohort WHERE e.student=student_cohorts.student AND g.cycle=home.cycle AND g.year=1);
CREATE TABLE enrollments_new(student INTEGER REFERENCES users ON DELETE CASCADE,module INTEGER REFERENCES modules ON DELETE CASCADE,cohort INTEGER NOT NULL REFERENCES cohorts,selected INTEGER NOT NULL DEFAULT 1,color TEXT,PRIMARY KEY(student,module,cohort));
INSERT INTO enrollments_new(student,module,cohort,selected,color) SELECT student,module,cohort,selected,color FROM enrollments;
DROP TABLE enrollments;
ALTER TABLE enrollments_new RENAME TO enrollments;
