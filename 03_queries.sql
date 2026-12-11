/* Purpose: Every query the application needs, grouped by user role and screen.

   How to read this file
   - Each query starts with a header:  Qnn  [screen]  what it does.
   - The DECLARE lines at the top of a query are the parameters the web
     application passes in. The values shown are sample values so that
     each query can be run on its own in SSMS.
   - Queries that change data check ownership themselves (for example, an
     instructor can only grade submissions of his or her own classes).
   - Passwords are never compared in SQL. The application recomputes
     SHA-256(salt + password) and compares it with password_hash.
   - 'today' is passed in by the application as @today.
*/
USE ExperimentLogbook;
GO


-- PART A - ACCOUNTS (all users)

-- Q01 [Login] Fetch the account for a username (app checks salt+hash, role and is_active)
DECLARE @username NVARCHAR(50) = N'hana.mostafa';
SELECT user_id, username, full_name, role, password_salt, password_hash, is_active
FROM Users
WHERE username = @username;
GO

-- Q02 [Sign up] Check that the username and e-mail are still free
DECLARE @username NVARCHAR(50) = N'new.student';
DECLARE @email NVARCHAR(100) = N'new.student@students.example.edu';
SELECT COUNT(*) AS already_taken
FROM Users
WHERE username = @username OR email = @email;
GO

-- Q03 [Sign up] Register a new student (account row + student row, all or nothing)
DECLARE @username NVARCHAR(50) = N'new.student';
DECLARE @full_name NVARCHAR(100) = N'New Student';
DECLARE @email NVARCHAR(100) = N'new.student@students.example.edu';
DECLARE @salt CHAR(32) = 'a1b2c3d4e5f60718293a4b5c6d7e8f90';
DECLARE @hash CHAR(64) = '0000000000000000000000000000000000000000000000000000000000000000';
DECLARE @student_number NVARCHAR(20) = N'202599001';
DECLARE @major NVARCHAR(80) = N'Physics';
DECLARE @study_level NVARCHAR(20) = N'Year 2';
SET XACT_ABORT ON;
BEGIN TRANSACTION;
    INSERT INTO Users (username, full_name, email, password_salt, password_hash, role)
    VALUES (@username, @full_name, @email, @salt, @hash, 'Student');
    DECLARE @new_id INT = SCOPE_IDENTITY();
    INSERT INTO Student (user_id, student_number, major, study_level)
    VALUES (@new_id, @student_number, @major, @study_level);
COMMIT TRANSACTION;
GO

-- Q04 [Sign up] Register a new instructor (account row + instructor row)
DECLARE @username NVARCHAR(50) = N'new.instructor';
DECLARE @full_name NVARCHAR(100) = N'Dr. New Instructor';
DECLARE @email NVARCHAR(100) = N'new.instructor@logbook.example.edu';
DECLARE @salt CHAR(32) = 'a1b2c3d4e5f60718293a4b5c6d7e8f90';
DECLARE @hash CHAR(64) = '0000000000000000000000000000000000000000000000000000000000000000';
DECLARE @department NVARCHAR(80) = N'Physics';
DECLARE @academic_title NVARCHAR(40) = N'Lecturer';
SET XACT_ABORT ON;
BEGIN TRANSACTION;
    INSERT INTO Users (username, full_name, email, password_salt, password_hash, role)
    VALUES (@username, @full_name, @email, @salt, @hash, 'Instructor');
    DECLARE @new_id INT = SCOPE_IDENTITY();
    INSERT INTO Instructor (user_id, department, academic_title)
    VALUES (@new_id, @department, @academic_title);
COMMIT TRANSACTION;
GO

-- Q05 [Change password] Set a new password only if the current one was entered correctly
DECLARE @user_id INT = 9;
DECLARE @current_hash CHAR(64) = (SELECT password_hash FROM Users WHERE user_id = 9);
DECLARE @new_salt CHAR(32) = 'ffffffffffffffffffffffffffffffff';
DECLARE @new_hash CHAR(64) = '1111111111111111111111111111111111111111111111111111111111111111';
UPDATE Users
SET password_salt = @new_salt, password_hash = @new_hash
WHERE user_id = @user_id AND password_hash = @current_hash;
GO



-- PART B - ADMIN

-- Q06 [Admin dashboard] Overall numbers for the whole application (managerial report)
SELECT
    (SELECT COUNT(*) FROM Student)                                   AS students,
    (SELECT COUNT(*) FROM Instructor)                                AS instructors,
    (SELECT COUNT(*) FROM Class)                                     AS classes,
    (SELECT COUNT(*) FROM Experiment)                                AS experiments,
    (SELECT COUNT(*) FROM Equipment WHERE condition_status <> 'Retired') AS equipment_in_service,
    (SELECT COUNT(*) FROM Submission WHERE status = 'Submitted')     AS waiting_for_grading,
    (SELECT ROUND(AVG(s.grade * 100.0 / a.max_grade), 1)
       FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id
      WHERE s.status = 'Graded')                                     AS average_grade_percent;
GO

-- Q07 [Admin dashboard] Students per class
SELECT c.course_code, c.class_name, u.full_name AS instructor, COUNT(e.student_id) AS students
FROM Class c
JOIN Users u ON u.user_id = c.instructor_id
LEFT JOIN Enrollment e ON e.class_id = c.class_id
GROUP BY c.class_id, c.course_code, c.class_name, u.full_name
ORDER BY students DESC, c.course_code;
GO

-- Q08 [Admin dashboard] Number of experiments per field
SELECT f.field_name, COUNT(x.experiment_id) AS experiments
FROM Field f
LEFT JOIN Experiment x ON x.field_id = f.field_id
GROUP BY f.field_id, f.field_name
ORDER BY experiments DESC, f.field_name;
GO

-- Q09 [Admin dashboard] Average grade per class (percent of the maximum grade)
SELECT c.course_code, c.class_name,
       COUNT(s.submission_id)                          AS graded_reports,
       ROUND(AVG(s.grade * 100.0 / a.max_grade), 1)    AS average_percent
FROM Class c
JOIN Assignment a ON a.class_id = c.class_id
JOIN Submission s ON s.assignment_id = a.assignment_id AND s.status = 'Graded'
GROUP BY c.class_id, c.course_code, c.class_name
ORDER BY average_percent DESC;
GO

-- Q10 [Admin dashboard] Grade distribution across the whole system
SELECT band, COUNT(*) AS reports
FROM (
    SELECT CASE WHEN pct >= 90 THEN 'A (90-100%)'
                WHEN pct >= 80 THEN 'B (80-89%)'
                WHEN pct >= 70 THEN 'C (70-79%)'
                WHEN pct >= 60 THEN 'D (60-69%)'
                ELSE 'F (below 60%)' END AS band
    FROM (SELECT s.grade * 100.0 / a.max_grade AS pct
          FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id
          WHERE s.status = 'Graded') AS t
) AS bands
GROUP BY band
ORDER BY band;
GO

-- Q11 [Admin dashboard] Report status summary (draft / submitted / graded)
SELECT status, COUNT(*) AS reports
FROM Submission
GROUP BY status
ORDER BY reports DESC;
GO

-- Q12 [Admin dashboard] Five most used pieces of equipment (by assignments that need them)
SELECT TOP (5) eq.equipment_name, eq.lab_location, COUNT(DISTINCT a.assignment_id) AS times_needed
FROM Equipment eq
JOIN ExperimentEquipment ee ON ee.equipment_id = eq.equipment_id
JOIN Assignment a ON a.experiment_id = ee.experiment_id
GROUP BY eq.equipment_id, eq.equipment_name, eq.lab_location
ORDER BY times_needed DESC, eq.equipment_name;
GO

-- Q13 [Manage users] Search and filter accounts (blank filters are passed as NULL)
DECLARE @role NVARCHAR(20) = NULL;
DECLARE @search NVARCHAR(100) = N'ha';
SELECT u.user_id, u.username, u.full_name, u.email, u.role, u.is_active, u.created_at
FROM Users u
WHERE (@role IS NULL OR u.role = @role)
  AND (@search IS NULL OR u.full_name LIKE CONCAT('%', @search, '%') OR u.username LIKE CONCAT('%', @search, '%'))
ORDER BY u.role, u.full_name;
GO

-- Q14 [Manage users] Activate or suspend an account (an admin cannot suspend himself)
DECLARE @user_id INT = 12;
DECLARE @is_active BIT = 0;
DECLARE @acting_admin_id INT = 1;
UPDATE Users
SET is_active = @is_active
WHERE user_id = @user_id AND user_id <> @acting_admin_id;
GO

-- Q15 [Manage users] Delete an account that has no data attached to it
-- (Changes 0 rows when the account owns reports, classes or experiments. This protects the history; suspend the account instead with Q14.)
DECLARE @user_id INT = 45;
DECLARE @acting_admin_id INT = 1;
DELETE FROM Users
WHERE user_id = @user_id
  AND user_id <> @acting_admin_id
  AND NOT EXISTS (SELECT 1 FROM Submission WHERE student_id = @user_id OR graded_by = @user_id)
  AND NOT EXISTS (SELECT 1 FROM Class WHERE instructor_id = @user_id)
  AND NOT EXISTS (SELECT 1 FROM Experiment WHERE created_by = @user_id);
GO

-- Q16 [Create admin] Create another admin account (account row + admin row)
DECLARE @username NVARCHAR(50) = N'second.admin';
DECLARE @full_name NVARCHAR(100) = N'Second Admin';
DECLARE @email NVARCHAR(100) = N'second.admin@logbook.example.edu';
DECLARE @salt CHAR(32) = 'a1b2c3d4e5f60718293a4b5c6d7e8f90';
DECLARE @hash CHAR(64) = '0000000000000000000000000000000000000000000000000000000000000000';
DECLARE @permission_level NVARCHAR(20) = N'Limited';
SET XACT_ABORT ON;
BEGIN TRANSACTION;
    INSERT INTO Users (username, full_name, email, password_salt, password_hash, role)
    VALUES (@username, @full_name, @email, @salt, @hash, 'Admin');
    DECLARE @new_id INT = SCOPE_IDENTITY();
    INSERT INTO Admin (user_id, permission_level) VALUES (@new_id, @permission_level);
COMMIT TRANSACTION;
GO

-- Q17 [Equipment] List equipment with filters and how many experiments use each item
DECLARE @search NVARCHAR(100) = NULL;
DECLARE @condition NVARCHAR(20) = NULL;
SELECT eq.equipment_id, eq.equipment_name, eq.equipment_type, eq.condition_status, eq.lab_location,
       COUNT(ee.experiment_id) AS used_in_experiments
FROM Equipment eq
LEFT JOIN ExperimentEquipment ee ON ee.equipment_id = eq.equipment_id
WHERE (@search IS NULL OR eq.equipment_name LIKE CONCAT('%', @search, '%'))
  AND (@condition IS NULL OR eq.condition_status = @condition)
GROUP BY eq.equipment_id, eq.equipment_name, eq.equipment_type, eq.condition_status, eq.lab_location
ORDER BY eq.equipment_type, eq.equipment_name;
GO

-- Q18 [Equipment] Add a new piece of equipment
DECLARE @equipment_name NVARCHAR(100) = N'Logic Analyzer';
DECLARE @equipment_type NVARCHAR(50) = N'Electronics';
DECLARE @condition_status NVARCHAR(20) = N'Excellent';
DECLARE @lab_location NVARCHAR(60) = N'Electronics Lab';
INSERT INTO Equipment (equipment_name, equipment_type, condition_status, lab_location)
VALUES (@equipment_name, @equipment_type, @condition_status, @lab_location);
GO

-- Q19 [Equipment] Edit equipment details or change its condition
DECLARE @equipment_id INT = 6;
DECLARE @equipment_name NVARCHAR(100) = N'Photogate Timer';
DECLARE @equipment_type NVARCHAR(50) = N'Timing';
DECLARE @condition_status NVARCHAR(20) = N'Good';
DECLARE @lab_location NVARCHAR(60) = N'Physics Lab A';
UPDATE Equipment
SET equipment_name = @equipment_name, equipment_type = @equipment_type,
    condition_status = @condition_status, lab_location = @lab_location
WHERE equipment_id = @equipment_id;
GO

-- Q20 [Equipment] Delete equipment that no experiment uses (otherwise retire it with Q19)
-- (Sample item 34 is not used by any experiment. Used items are protected; retire them with Q19.)
DECLARE @equipment_id INT = 34;
DELETE FROM Equipment
WHERE equipment_id = @equipment_id
  AND NOT EXISTS (SELECT 1 FROM ExperimentEquipment WHERE equipment_id = @equipment_id);
GO

-- Q21 [Admin dashboard] Equipment that needs repair or is retired
SELECT equipment_name, equipment_type, condition_status, lab_location
FROM Equipment
WHERE condition_status IN ('Needs Repair', 'Retired')
ORDER BY condition_status, equipment_name;
GO



-- PART C - INSTRUCTOR

-- Q22 [Instructor dashboard] My numbers: classes, students, reports waiting, work due this week
DECLARE @instructor_id INT = 3;
DECLARE @today DATE = '2026-11-22';
SELECT
    (SELECT COUNT(*) FROM Class WHERE instructor_id = @instructor_id) AS my_classes,
    (SELECT COUNT(DISTINCT e.student_id) FROM Enrollment e
       JOIN Class c ON c.class_id = e.class_id WHERE c.instructor_id = @instructor_id) AS my_students,
    (SELECT COUNT(*) FROM Submission s
       JOIN Assignment a ON a.assignment_id = s.assignment_id
       JOIN Class c ON c.class_id = a.class_id
      WHERE c.instructor_id = @instructor_id AND s.status = 'Submitted') AS waiting_for_grading,
    (SELECT COUNT(*) FROM Assignment a
       JOIN Class c ON c.class_id = a.class_id
      WHERE c.instructor_id = @instructor_id
        AND a.due_date >= @today AND a.due_date <= DATEADD(DAY, 7, @today)) AS due_this_week;
GO

-- Q23 [My classes] My classes with student and assignment counts
DECLARE @instructor_id INT = 3;
SELECT c.class_id, c.course_code, c.class_name, c.semester, c.academic_year,
       COUNT(DISTINCT e.student_id) AS students, COUNT(DISTINCT a.assignment_id) AS assignments
FROM Class c
LEFT JOIN Enrollment e ON e.class_id = c.class_id
LEFT JOIN Assignment a ON a.class_id = c.class_id
WHERE c.instructor_id = @instructor_id
GROUP BY c.class_id, c.course_code, c.class_name, c.semester, c.academic_year
ORDER BY c.course_code;
GO

-- Q24 [My classes] Create a new class
DECLARE @course_code NVARCHAR(20) = N'PHYS310';
DECLARE @class_name NVARCHAR(100) = N'Thermodynamics Laboratory';
DECLARE @semester NVARCHAR(20) = N'Fall';
DECLARE @academic_year NVARCHAR(9) = N'2026/2027';
DECLARE @instructor_id INT = 3;
INSERT INTO Class (course_code, class_name, semester, academic_year, instructor_id)
VALUES (@course_code, @class_name, @semester, @academic_year, @instructor_id);
GO

-- Q25 [Class roster] Students of one of my classes
DECLARE @class_id INT = 1;
DECLARE @instructor_id INT = 3;
SELECT u.user_id, u.full_name, s.student_number, s.major, s.study_level, e.enrolled_date
FROM Enrollment e
JOIN Student s ON s.user_id = e.student_id
JOIN Users u ON u.user_id = s.user_id
WHERE e.class_id = @class_id
  AND EXISTS (SELECT 1 FROM Class c WHERE c.class_id = @class_id AND c.instructor_id = @instructor_id)
ORDER BY u.full_name;
GO

-- Q26 [Class roster] Active students who are not yet in the class (search by name or number)
DECLARE @class_id INT = 1;
DECLARE @search NVARCHAR(100) = N'ah';
SELECT u.user_id, u.full_name, s.student_number, s.major
FROM Student s
JOIN Users u ON u.user_id = s.user_id
WHERE u.is_active = 1
  AND NOT EXISTS (SELECT 1 FROM Enrollment e WHERE e.student_id = s.user_id AND e.class_id = @class_id)
  AND (@search IS NULL OR u.full_name LIKE CONCAT('%', @search, '%') OR s.student_number LIKE CONCAT('%', @search, '%'))
ORDER BY u.full_name;
GO

-- Q27 [Class roster] Enroll a student in one of my classes
DECLARE @student_id INT = 7;
DECLARE @class_id INT = 1;
DECLARE @instructor_id INT = 3;
DECLARE @today DATE = '2026-11-22';
INSERT INTO Enrollment (student_id, class_id, enrolled_date)
SELECT @student_id, c.class_id, @today
FROM Class c
WHERE c.class_id = @class_id AND c.instructor_id = @instructor_id
  AND NOT EXISTS (SELECT 1 FROM Enrollment e WHERE e.student_id = @student_id AND e.class_id = @class_id);
GO

-- Q28 [Class roster] Remove a student from my class (only if he has no reports in it)
-- (Changes 0 rows when the student already has reports in the class. Run Q27 first to enroll student 7, then this removes him again.)
DECLARE @student_id INT = 7;
DECLARE @class_id INT = 1;
DECLARE @instructor_id INT = 3;
DELETE FROM Enrollment
WHERE student_id = @student_id AND class_id = @class_id
  AND EXISTS (SELECT 1 FROM Class c WHERE c.class_id = @class_id AND c.instructor_id = @instructor_id)
  AND NOT EXISTS (SELECT 1 FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id
                  WHERE s.student_id = @student_id AND a.class_id = @class_id);
GO

-- Q29 [Experiments] Experiment library with filters, equipment count and usage
DECLARE @field_id INT = NULL;
DECLARE @search NVARCHAR(100) = NULL;
SELECT x.experiment_id, x.title, f.field_name, x.difficulty_level, u.full_name AS created_by,
       COUNT(DISTINCT ee.equipment_id) AS equipment_items, COUNT(DISTINCT a.assignment_id) AS times_assigned
FROM Experiment x
JOIN Field f ON f.field_id = x.field_id
JOIN Users u ON u.user_id = x.created_by
LEFT JOIN ExperimentEquipment ee ON ee.experiment_id = x.experiment_id
LEFT JOIN Assignment a ON a.experiment_id = x.experiment_id
WHERE (@field_id IS NULL OR x.field_id = @field_id)
  AND (@search IS NULL OR x.title LIKE CONCAT('%', @search, '%'))
GROUP BY x.experiment_id, x.title, f.field_name, x.difficulty_level, u.full_name
ORDER BY f.field_name, x.title;
GO

-- Q30 [Experiments] Fields for the drop-down list
SELECT field_id, field_name FROM Field ORDER BY field_name;
GO

-- Q31 [Experiments] Equipment in service for the check-list (retired items are hidden)
SELECT equipment_id, equipment_name, equipment_type, lab_location
FROM Equipment
WHERE condition_status <> 'Retired'
ORDER BY equipment_type, equipment_name;
GO

-- Q32 [Experiments] Create a new experiment
DECLARE @title NVARCHAR(120) = N'Coupled Pendulums';
DECLARE @description NVARCHAR(500) = N'Measure the beat frequency of two coupled pendulums.';
DECLARE @procedure_text NVARCHAR(MAX) = N'1. Hang both pendulums. 2. Couple them with a spring. 3. Record five beat periods.';
DECLARE @difficulty_level NVARCHAR(20) = N'Advanced';
DECLARE @field_id INT = 1;
DECLARE @instructor_id INT = 3;
INSERT INTO Experiment (title, description, procedure_text, difficulty_level, field_id, created_by)
VALUES (@title, @description, @procedure_text, @difficulty_level, @field_id, @instructor_id);
GO

-- Q33 [Experiments] Add required equipment to one of my experiments
DECLARE @experiment_id INT = 1;
DECLARE @equipment_id INT = 6;
DECLARE @quantity_needed INT = 1;
DECLARE @instructor_id INT = 3;
INSERT INTO ExperimentEquipment (experiment_id, equipment_id, quantity_needed)
SELECT x.experiment_id, @equipment_id, @quantity_needed
FROM Experiment x
WHERE x.experiment_id = @experiment_id AND x.created_by = @instructor_id
  AND NOT EXISTS (SELECT 1 FROM ExperimentEquipment ee
                  WHERE ee.experiment_id = @experiment_id AND ee.equipment_id = @equipment_id);
GO

-- Q34 [Experiments / Record data] Equipment needed by an experiment
DECLARE @experiment_id INT = 1;
SELECT eq.equipment_name, eq.equipment_type, eq.lab_location, eq.condition_status, ee.quantity_needed
FROM ExperimentEquipment ee
JOIN Equipment eq ON eq.equipment_id = ee.equipment_id
WHERE ee.experiment_id = @experiment_id
ORDER BY eq.equipment_name;
GO

-- Q35 [Assign experiment] Assign an experiment to one of my classes with a due date
DECLARE @experiment_id INT = 6;
DECLARE @class_id INT = 1;
DECLARE @instructor_id INT = 3;
DECLARE @assigned_date DATE = '2026-11-22';
DECLARE @due_date DATE = '2026-12-06';
DECLARE @max_grade DECIMAL(5,2) = 100;
INSERT INTO Assignment (experiment_id, class_id, assigned_date, due_date, max_grade)
SELECT @experiment_id, c.class_id, @assigned_date, @due_date, @max_grade
FROM Class c
WHERE c.class_id = @class_id AND c.instructor_id = @instructor_id
  AND NOT EXISTS (SELECT 1 FROM Assignment a WHERE a.experiment_id = @experiment_id AND a.class_id = @class_id);
GO

-- Q36 [Assign experiment / Class report] Assignments of a class with progress counts
DECLARE @class_id INT = 1;
DECLARE @instructor_id INT = 3;
SELECT a.assignment_id, x.title, a.assigned_date, a.due_date, a.max_grade,
       (SELECT COUNT(*) FROM Enrollment e WHERE e.class_id = a.class_id)             AS enrolled,
       COUNT(s.submission_id)                                                         AS started,
       SUM(CASE WHEN s.status IN ('Submitted', 'Graded') THEN 1 ELSE 0 END)           AS submitted,
       SUM(CASE WHEN s.status = 'Graded' THEN 1 ELSE 0 END)                           AS graded
FROM Assignment a
JOIN Experiment x ON x.experiment_id = a.experiment_id
LEFT JOIN Submission s ON s.assignment_id = a.assignment_id
WHERE a.class_id = @class_id
  AND EXISTS (SELECT 1 FROM Class c WHERE c.class_id = @class_id AND c.instructor_id = @instructor_id)
GROUP BY a.assignment_id, a.class_id, x.title, a.assigned_date, a.due_date, a.max_grade
ORDER BY a.due_date;
GO

-- Q37 [Review reports] Reports waiting to be graded in my classes (oldest first)
DECLARE @instructor_id INT = 3;
DECLARE @class_id INT = NULL;
SELECT s.submission_id, u.full_name AS student, c.course_code, x.title, s.submitted_at, a.due_date,
       CASE WHEN CAST(s.submitted_at AS DATE) > a.due_date THEN 1 ELSE 0 END AS is_late
FROM Submission s
JOIN Assignment a ON a.assignment_id = s.assignment_id
JOIN Class c ON c.class_id = a.class_id
JOIN Experiment x ON x.experiment_id = a.experiment_id
JOIN Users u ON u.user_id = s.student_id
WHERE c.instructor_id = @instructor_id
  AND s.status = 'Submitted'
  AND (@class_id IS NULL OR c.class_id = @class_id)
ORDER BY s.submitted_at;
GO

-- Q38 [Grade report] One report with its student, experiment and limits (ownership checked)
DECLARE @submission_id INT = 38;
DECLARE @instructor_id INT = 3;
SELECT s.submission_id, u.full_name AS student, st.student_number, c.course_code, x.title,
       x.procedure_text, s.report_text, s.mean_value, s.error_value, s.status,
       s.submitted_at, a.due_date, a.max_grade, s.grade, s.feedback
FROM Submission s
JOIN Assignment a ON a.assignment_id = s.assignment_id
JOIN Class c ON c.class_id = a.class_id
JOIN Experiment x ON x.experiment_id = a.experiment_id
JOIN Users u ON u.user_id = s.student_id
JOIN Student st ON st.user_id = s.student_id
WHERE s.submission_id = @submission_id AND c.instructor_id = @instructor_id;
GO

-- Q39 [Grade report / Record data] The recorded trials of a report
DECLARE @submission_id INT = 38;
SELECT m.trial_number, m.variable_name, m.measured_value, m.unit, m.recorded_at
FROM Measurement m
WHERE m.submission_id = @submission_id
ORDER BY m.trial_number;
GO

-- Q40 [Grade report] Save a grade and feedback (grade must be between 0 and the maximum)
DECLARE @submission_id INT = 38;
DECLARE @instructor_id INT = 3;
DECLARE @grade DECIMAL(5,2) = 85.5;
DECLARE @feedback NVARCHAR(500) = N'Good measurements. Please discuss systematic errors in more detail.';
DECLARE @now DATETIME2(0) = '2026-11-22 14:30:00';
UPDATE Submission
SET status = 'Graded', grade = @grade, feedback = @feedback, graded_at = @now, graded_by = @instructor_id
WHERE submission_id = @submission_id
  AND status IN ('Submitted', 'Graded')
  AND EXISTS (SELECT 1 FROM Assignment a JOIN Class c ON c.class_id = a.class_id
              WHERE a.assignment_id = Submission.assignment_id
                AND c.instructor_id = @instructor_id
                AND @grade BETWEEN 0 AND a.max_grade);
GO

-- Q41 [Class report] Statistics per assignment of one class (detailed report)
DECLARE @class_id INT = 1;
DECLARE @instructor_id INT = 3;
SELECT x.title, a.due_date,
       COUNT(s.submission_id) AS reports_started,
       ROUND(100.0 * SUM(CASE WHEN s.status IN ('Submitted', 'Graded') THEN 1 ELSE 0 END)
             / NULLIF((SELECT COUNT(*) FROM Enrollment e WHERE e.class_id = a.class_id), 0), 1) AS completion_percent,
       ROUND(AVG(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END), 1) AS average_percent,
       ROUND(MIN(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END), 1) AS lowest_percent,
       ROUND(MAX(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END), 1) AS highest_percent,
       SUM(CASE WHEN CAST(s.submitted_at AS DATE) > a.due_date THEN 1 ELSE 0 END)           AS late_reports
FROM Assignment a
JOIN Experiment x ON x.experiment_id = a.experiment_id
LEFT JOIN Submission s ON s.assignment_id = a.assignment_id
WHERE a.class_id = @class_id
  AND EXISTS (SELECT 1 FROM Class c WHERE c.class_id = @class_id AND c.instructor_id = @instructor_id)
GROUP BY a.assignment_id, a.class_id, x.title, a.due_date
ORDER BY a.due_date;
GO

-- Q42 [Class report] Performance of each student in one class
DECLARE @class_id INT = 1;
DECLARE @instructor_id INT = 3;
SELECT u.full_name AS student, st.student_number,
       SUM(CASE WHEN s.status = 'Graded' THEN 1 ELSE 0 END) AS graded_reports,
       ROUND(AVG(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END), 1) AS average_percent,
       SUM(CASE WHEN CAST(s.submitted_at AS DATE) > a.due_date THEN 1 ELSE 0 END) AS late_reports
FROM Enrollment e
JOIN Users u ON u.user_id = e.student_id
JOIN Student st ON st.user_id = e.student_id
LEFT JOIN Assignment a ON a.class_id = e.class_id
LEFT JOIN Submission s ON s.assignment_id = a.assignment_id AND s.student_id = e.student_id
WHERE e.class_id = @class_id
  AND EXISTS (SELECT 1 FROM Class c WHERE c.class_id = @class_id AND c.instructor_id = @instructor_id)
GROUP BY e.student_id, u.full_name, st.student_number
ORDER BY average_percent DESC, u.full_name;
GO



-- PART D - STUDENT

-- Q43 [Student dashboard] My numbers: classes, open work, reports waiting for a grade, average grade
DECLARE @student_id INT = 9;
DECLARE @today DATE = '2026-11-22';
SELECT
    (SELECT COUNT(*) FROM Enrollment WHERE student_id = @student_id) AS my_classes,
    (SELECT COUNT(*) FROM Enrollment e
       JOIN Assignment a ON a.class_id = e.class_id
       LEFT JOIN Submission s ON s.assignment_id = a.assignment_id AND s.student_id = e.student_id
      WHERE e.student_id = @student_id AND a.due_date >= @today
        AND (s.submission_id IS NULL OR s.status = 'Draft')) AS open_assignments,
    (SELECT COUNT(*) FROM Submission WHERE student_id = @student_id AND status = 'Submitted') AS waiting_for_grade,
    (SELECT ROUND(AVG(s.grade * 100.0 / a.max_grade), 1)
       FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id
      WHERE s.student_id = @student_id AND s.status = 'Graded') AS average_percent;
GO

-- Q44 [My assignments] My classes with the instructor's name
DECLARE @student_id INT = 9;
SELECT c.class_id, c.course_code, c.class_name, u.full_name AS instructor, c.semester, c.academic_year
FROM Enrollment e
JOIN Class c ON c.class_id = e.class_id
JOIN Users u ON u.user_id = c.instructor_id
WHERE e.student_id = @student_id
ORDER BY c.course_code;
GO

-- Q45 [My assignments] All my assignments with my status (open work first)
DECLARE @student_id INT = 9;
DECLARE @status NVARCHAR(20) = NULL;
SELECT a.assignment_id, c.course_code, x.title, f.field_name, a.due_date, a.max_grade,
       COALESCE(s.status, 'Not started') AS my_status, s.submission_id
FROM Enrollment e
JOIN Assignment a ON a.class_id = e.class_id
JOIN Class c ON c.class_id = a.class_id
JOIN Experiment x ON x.experiment_id = a.experiment_id
JOIN Field f ON f.field_id = x.field_id
LEFT JOIN Submission s ON s.assignment_id = a.assignment_id AND s.student_id = e.student_id
WHERE e.student_id = @student_id
  AND (@status IS NULL OR COALESCE(s.status, 'Not started') = @status)
ORDER BY CASE WHEN COALESCE(s.status, 'Not started') IN ('Not started', 'Draft') THEN 0 ELSE 1 END, a.due_date;
GO

-- Q46 [Record data] Assignment details and procedure (only for classes I am enrolled in)
DECLARE @assignment_id INT = 5;
DECLARE @student_id INT = 9;
SELECT a.assignment_id, c.course_code, x.title, x.description, x.procedure_text, x.difficulty_level,
       a.assigned_date, a.due_date, a.max_grade
FROM Assignment a
JOIN Class c ON c.class_id = a.class_id
JOIN Experiment x ON x.experiment_id = a.experiment_id
JOIN Enrollment e ON e.class_id = a.class_id AND e.student_id = @student_id
WHERE a.assignment_id = @assignment_id;
GO

-- Q47 [Record data] Start working on an assignment (creates my draft report once)
DECLARE @assignment_id INT = 10;
DECLARE @student_id INT = 8;
INSERT INTO Submission (assignment_id, student_id, status)
SELECT a.assignment_id, @student_id, 'Draft'
FROM Assignment a
JOIN Enrollment e ON e.class_id = a.class_id AND e.student_id = @student_id
WHERE a.assignment_id = @assignment_id
  AND NOT EXISTS (SELECT 1 FROM Submission s WHERE s.assignment_id = @assignment_id AND s.student_id = @student_id);
GO

-- Q48 [Record data] My draft report and the trials I recorded so far
DECLARE @submission_id INT = 72;
DECLARE @student_id INT = 9;
SELECT s.submission_id, s.status, s.report_text, s.mean_value, s.error_value
FROM Submission s
WHERE s.submission_id = @submission_id AND s.student_id = @student_id;
GO

-- Q49 [Record data] Add one measurement (only to my own draft report)
DECLARE @submission_id INT = 72;
DECLARE @student_id INT = 9;
DECLARE @variable_name NVARCHAR(60) = N'Specific heat';
DECLARE @measured_value DECIMAL(18,6) = 379.5;
DECLARE @unit NVARCHAR(20) = N'J/(kg·K)';
DECLARE @trial_number INT = 4;
DECLARE @now DATETIME2(0) = '2026-11-22 15:00:00';
INSERT INTO Measurement (submission_id, variable_name, measured_value, unit, trial_number, recorded_at)
SELECT s.submission_id, @variable_name, @measured_value, @unit, @trial_number, @now
FROM Submission s
WHERE s.submission_id = @submission_id AND s.student_id = @student_id AND s.status = 'Draft';
GO

-- Q50 [Record data] Correct a measurement in my draft report
DECLARE @measurement_id INT = 348;
DECLARE @student_id INT = 9;
DECLARE @measured_value DECIMAL(18,6) = 381.5;
UPDATE Measurement
SET measured_value = @measured_value
WHERE measurement_id = @measurement_id
  AND EXISTS (SELECT 1 FROM Submission s
              WHERE s.submission_id = Measurement.submission_id AND s.student_id = @student_id AND s.status = 'Draft');
GO

-- Q51 [Record data] Delete a measurement from my draft report
DECLARE @measurement_id INT = 348;
DECLARE @student_id INT = 9;
DELETE FROM Measurement
WHERE measurement_id = @measurement_id
  AND EXISTS (SELECT 1 FROM Submission s
              WHERE s.submission_id = Measurement.submission_id AND s.student_id = @student_id AND s.status = 'Draft');
GO

-- Q52 [Record data] Live statistics of my trials: count, mean and standard error
DECLARE @submission_id INT = 72;
SELECT COUNT(*) AS trials,
       AVG(measured_value) AS mean_value,
       STDEV(measured_value) / SQRT(COUNT(*)) AS standard_error
FROM Measurement
WHERE submission_id = @submission_id;
GO

-- Q53 [Record data] Save my draft report text without submitting
DECLARE @submission_id INT = 72;
DECLARE @student_id INT = 9;
DECLARE @report_text NVARCHAR(MAX) = N'Draft: five trials recorded, analysis still to be written.';
UPDATE Submission
SET report_text = @report_text
WHERE submission_id = @submission_id AND student_id = @student_id AND status = 'Draft';
GO

-- Q54 [Record data] Submit my report (needs at least 3 trials; mean and error are computed from them)
DECLARE @submission_id INT = 72;
DECLARE @student_id INT = 9;
DECLARE @report_text NVARCHAR(MAX) = N'Measured the quantity over several trials. The mean agrees with theory within the standard error.';
DECLARE @now DATETIME2(0) = '2026-11-22 15:30:00';
UPDATE Submission
SET report_text = @report_text,
    mean_value  = (SELECT AVG(measured_value) FROM Measurement WHERE submission_id = @submission_id),
    error_value = (SELECT STDEV(measured_value) / SQRT(COUNT(*)) FROM Measurement WHERE submission_id = @submission_id),
    status = 'Submitted',
    submitted_at = @now
WHERE submission_id = @submission_id AND student_id = @student_id AND status = 'Draft'
  AND (SELECT COUNT(*) FROM Measurement WHERE submission_id = @submission_id) >= 3;
GO

-- Q55 [My grades] My graded reports with feedback
DECLARE @student_id INT = 9;
SELECT c.course_code, x.title, s.submitted_at, s.grade, a.max_grade,
       ROUND(s.grade * 100.0 / a.max_grade, 1) AS grade_percent, s.feedback, g.full_name AS graded_by, s.graded_at
FROM Submission s
JOIN Assignment a ON a.assignment_id = s.assignment_id
JOIN Class c ON c.class_id = a.class_id
JOIN Experiment x ON x.experiment_id = a.experiment_id
LEFT JOIN Users g ON g.user_id = s.graded_by
WHERE s.student_id = @student_id AND s.status = 'Graded'
ORDER BY s.graded_at DESC;
GO

-- Q56 [My progress] Progress per class: assignments, submitted, graded, average
DECLARE @student_id INT = 9;
SELECT c.course_code, c.class_name,
       COUNT(DISTINCT a.assignment_id) AS assignments,
       SUM(CASE WHEN s.status IN ('Submitted', 'Graded') THEN 1 ELSE 0 END) AS submitted,
       SUM(CASE WHEN s.status = 'Graded' THEN 1 ELSE 0 END) AS graded,
       ROUND(AVG(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END), 1) AS average_percent
FROM Enrollment e
JOIN Class c ON c.class_id = e.class_id
JOIN Assignment a ON a.class_id = c.class_id
LEFT JOIN Submission s ON s.assignment_id = a.assignment_id AND s.student_id = e.student_id
WHERE e.student_id = @student_id
GROUP BY c.class_id, c.course_code, c.class_name
ORDER BY c.course_code;
GO

-- Q57 [My progress] My grade for each graded experiment compared with the class average
DECLARE @student_id INT = 9;
SELECT x.title, a.due_date,
       ROUND(s.grade * 100.0 / a.max_grade, 1) AS my_percent,
       (SELECT ROUND(AVG(s2.grade) * 100.0 / a.max_grade, 1)
          FROM Submission s2 WHERE s2.assignment_id = a.assignment_id AND s2.status = 'Graded') AS class_average_percent
FROM Submission s
JOIN Assignment a ON a.assignment_id = s.assignment_id
JOIN Experiment x ON x.experiment_id = a.experiment_id
WHERE s.student_id = @student_id AND s.status = 'Graded'
ORDER BY a.due_date;
GO
