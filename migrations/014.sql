CREATE TABLE published_plans (
    plan INTEGER PRIMARY KEY REFERENCES plans(id) ON DELETE CASCADE,
    timing TEXT NOT NULL,
    lesson_count INTEGER NOT NULL CHECK(lesson_count>0)
);
CREATE TABLE published_lessons (
    plan INTEGER NOT NULL REFERENCES published_plans(plan) ON DELETE CASCADE,
    lesson_id INTEGER NOT NULL,
    module INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    room INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    teacher INTEGER NOT NULL REFERENCES teachers(id) ON DELETE CASCADE,
    day INTEGER NOT NULL CHECK(day BETWEEN 0 AND 4),
    slot INTEGER NOT NULL,
    PRIMARY KEY(plan,lesson_id), UNIQUE(plan,day,slot)
);
