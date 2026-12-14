ALTER TABLE module_cycles ADD COLUMN year INTEGER NOT NULL DEFAULT 1 CHECK(year IN (1,2));
UPDATE module_cycles SET year=(SELECT m.year FROM modules m WHERE m.id=module_cycles.module);
