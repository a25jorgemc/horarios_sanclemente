ALTER TABLE users ADD COLUMN first_surname TEXT;
ALTER TABLE users ADD COLUMN second_surname TEXT NOT NULL DEFAULT '';
UPDATE users SET first_surname=surname;
ALTER TABLE cycles ADD COLUMN duration_years INTEGER NOT NULL DEFAULT 2 CHECK(duration_years BETWEEN 1 AND 2);
ALTER TABLE cycles ADD COLUMN description TEXT NOT NULL DEFAULT '';
