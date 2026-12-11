/* Purpose: Creates the ExperimentLogbook database, tables, keys and indexes.
   Run    : Open in SSMS and execute the whole file (F5).
*/
IF DB_ID(N'ExperimentLogbook') IS NULL
    CREATE DATABASE ExperimentLogbook;
GO

USE ExperimentLogbook;
GO

-- Drop in reverse dependency order so the script can be re-run
DROP TABLE IF EXISTS Measurement;
DROP TABLE IF EXISTS Submission;
DROP TABLE IF EXISTS Assignment;
DROP TABLE IF EXISTS ExperimentEquipment;
DROP TABLE IF EXISTS Equipment;
DROP TABLE IF EXISTS Experiment;
DROP TABLE IF EXISTS Field;
DROP TABLE IF EXISTS Enrollment;
DROP TABLE IF EXISTS Class;
DROP TABLE IF EXISTS Student;
DROP TABLE IF EXISTS Instructor;
DROP TABLE IF EXISTS Admin;
DROP TABLE IF EXISTS Users;
GO

CREATE TABLE Users (
    user_id INT IDENTITY(1,1) NOT NULL,
    username NVARCHAR(50) NOT NULL,
    full_name NVARCHAR(100) NOT NULL,
    email NVARCHAR(100) NOT NULL,
    password_salt CHAR(32) NOT NULL,
    password_hash CHAR(64) NOT NULL,
    role NVARCHAR(20) NOT NULL,
    created_at DATETIME2(0) NOT NULL DEFAULT (SYSDATETIME()),
    is_active BIT NOT NULL DEFAULT (1),
    CONSTRAINT PK_Users PRIMARY KEY (user_id),
    CONSTRAINT UQ_Users_username UNIQUE (username),
    CONSTRAINT UQ_Users_email UNIQUE (email),
    CONSTRAINT CK_Users_role CHECK (role IN ('Admin','Instructor','Student'))
);
GO

CREATE TABLE Admin (
    user_id INT NOT NULL,
    permission_level NVARCHAR(20) NOT NULL DEFAULT ('Full'),
    CONSTRAINT PK_Admin PRIMARY KEY (user_id),
    CONSTRAINT FK_Admin_Users FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    CONSTRAINT CK_Admin_level CHECK (permission_level IN ('Full','Limited'))
);
GO

CREATE TABLE Instructor (
    user_id INT NOT NULL,
    department NVARCHAR(80) NOT NULL,
    academic_title NVARCHAR(40) NOT NULL,
    CONSTRAINT PK_Instructor PRIMARY KEY (user_id),
    CONSTRAINT FK_Instructor_Users FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
);
GO

CREATE TABLE Student (
    user_id INT NOT NULL,
    student_number NVARCHAR(20) NOT NULL,
    major NVARCHAR(80) NOT NULL,
    study_level NVARCHAR(20) NOT NULL,
    CONSTRAINT PK_Student PRIMARY KEY (user_id),
    CONSTRAINT UQ_Student_number UNIQUE (student_number),
    CONSTRAINT FK_Student_Users FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    CONSTRAINT CK_Student_level CHECK (study_level IN ('Year 1','Year 2','Year 3','Year 4'))
);
GO

CREATE TABLE Class (
    class_id INT IDENTITY(1,1) NOT NULL,
    course_code NVARCHAR(20) NOT NULL,
    class_name NVARCHAR(100) NOT NULL,
    semester NVARCHAR(20) NOT NULL,
    academic_year NVARCHAR(9) NOT NULL,
    instructor_id INT NOT NULL,
    CONSTRAINT PK_Class PRIMARY KEY (class_id),
    CONSTRAINT FK_Class_Instructor FOREIGN KEY (instructor_id) REFERENCES Instructor(user_id),
    CONSTRAINT CK_Class_semester CHECK (semester IN ('Fall','Spring','Summer'))
);
GO

CREATE TABLE Enrollment (
    student_id INT NOT NULL,
    class_id INT NOT NULL,
    enrolled_date DATE NOT NULL DEFAULT (CAST(GETDATE() AS DATE)),
    CONSTRAINT PK_Enrollment PRIMARY KEY (student_id, class_id),
    CONSTRAINT FK_Enrollment_Student FOREIGN KEY (student_id) REFERENCES Student(user_id) ON DELETE CASCADE,
    CONSTRAINT FK_Enrollment_Class FOREIGN KEY (class_id) REFERENCES Class(class_id) ON DELETE CASCADE
);
GO

CREATE TABLE Field (
    field_id INT IDENTITY(1,1) NOT NULL,
    field_name NVARCHAR(60) NOT NULL,
    description NVARCHAR(300) NULL,
    CONSTRAINT PK_Field PRIMARY KEY (field_id),
    CONSTRAINT UQ_Field_name UNIQUE (field_name)
);
GO

CREATE TABLE Experiment (
    experiment_id INT IDENTITY(1,1) NOT NULL,
    title NVARCHAR(120) NOT NULL,
    description NVARCHAR(500) NOT NULL,
    procedure_text NVARCHAR(MAX) NOT NULL,
    difficulty_level NVARCHAR(20) NOT NULL,
    created_at DATETIME2(0) NOT NULL DEFAULT (SYSDATETIME()),
    field_id INT NOT NULL,
    created_by INT NOT NULL,
    CONSTRAINT PK_Experiment PRIMARY KEY (experiment_id),
    CONSTRAINT FK_Experiment_Field FOREIGN KEY (field_id) REFERENCES Field(field_id),
    CONSTRAINT FK_Experiment_Creator FOREIGN KEY (created_by) REFERENCES Instructor(user_id),
    CONSTRAINT CK_Experiment_level CHECK (difficulty_level IN ('Beginner','Intermediate','Advanced'))
);
GO

CREATE TABLE Equipment (
    equipment_id INT IDENTITY(1,1) NOT NULL,
    equipment_name NVARCHAR(100) NOT NULL,
    equipment_type NVARCHAR(50) NOT NULL,
    condition_status NVARCHAR(20) NOT NULL DEFAULT ('Good'),
    lab_location NVARCHAR(60) NOT NULL,
    CONSTRAINT PK_Equipment PRIMARY KEY (equipment_id),
    CONSTRAINT CK_Equipment_condition CHECK (condition_status IN ('Excellent','Good','Needs Repair','Retired'))
);
GO

CREATE TABLE ExperimentEquipment (
    experiment_id INT NOT NULL,
    equipment_id INT NOT NULL,
    quantity_needed INT NOT NULL DEFAULT (1),
    CONSTRAINT PK_ExperimentEquipment PRIMARY KEY (experiment_id, equipment_id),
    CONSTRAINT FK_ExpEquip_Experiment FOREIGN KEY (experiment_id) REFERENCES Experiment(experiment_id) ON DELETE CASCADE,
    CONSTRAINT FK_ExpEquip_Equipment FOREIGN KEY (equipment_id) REFERENCES Equipment(equipment_id),
    CONSTRAINT CK_ExpEquip_qty CHECK (quantity_needed > 0)
);
GO

CREATE TABLE Assignment (
    assignment_id INT IDENTITY(1,1) NOT NULL,
    experiment_id INT NOT NULL,
    class_id INT NOT NULL,
    assigned_date DATE NOT NULL,
    due_date DATE NOT NULL,
    max_grade DECIMAL(5,2) NOT NULL DEFAULT (100),
    CONSTRAINT PK_Assignment PRIMARY KEY (assignment_id),
    CONSTRAINT UQ_Assignment_exp_class UNIQUE (experiment_id, class_id),
    CONSTRAINT FK_Assignment_Experiment FOREIGN KEY (experiment_id) REFERENCES Experiment(experiment_id),
    CONSTRAINT FK_Assignment_Class FOREIGN KEY (class_id) REFERENCES Class(class_id),
    CONSTRAINT CK_Assignment_dates CHECK (due_date >= assigned_date),
    CONSTRAINT CK_Assignment_max CHECK (max_grade > 0)
);
GO

CREATE TABLE Submission (
    submission_id INT IDENTITY(1,1) NOT NULL,
    assignment_id INT NOT NULL,
    student_id INT NOT NULL,
    status NVARCHAR(20) NOT NULL DEFAULT ('Draft'),
    report_text NVARCHAR(MAX) NULL,
    mean_value DECIMAL(18,6) NULL,
    error_value DECIMAL(18,6) NULL,
    submitted_at DATETIME2(0) NULL,
    grade DECIMAL(5,2) NULL,
    feedback NVARCHAR(500) NULL,
    graded_at DATETIME2(0) NULL,
    graded_by INT NULL,
    CONSTRAINT PK_Submission PRIMARY KEY (submission_id),
    CONSTRAINT UQ_Submission_assign_student UNIQUE (assignment_id, student_id),
    CONSTRAINT FK_Submission_Assignment FOREIGN KEY (assignment_id) REFERENCES Assignment(assignment_id),
    CONSTRAINT FK_Submission_Student FOREIGN KEY (student_id) REFERENCES Student(user_id),
    CONSTRAINT FK_Submission_Grader FOREIGN KEY (graded_by) REFERENCES Instructor(user_id),
    CONSTRAINT CK_Submission_status CHECK (status IN ('Draft','Submitted','Graded')),
    CONSTRAINT CK_Submission_grade CHECK (grade IS NULL OR grade >= 0),
    CONSTRAINT CK_Submission_graded CHECK (status <> 'Graded' OR (grade IS NOT NULL AND graded_by IS NOT NULL)),
    CONSTRAINT CK_Submission_submitted CHECK (status = 'Draft' OR submitted_at IS NOT NULL)
);
GO

CREATE TABLE Measurement (
    measurement_id INT IDENTITY(1,1) NOT NULL,
    submission_id INT NOT NULL,
    variable_name NVARCHAR(60) NOT NULL,
    measured_value DECIMAL(18,6) NOT NULL,
    unit NVARCHAR(20) NOT NULL,
    trial_number INT NOT NULL,
    recorded_at DATETIME2(0) NOT NULL DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_Measurement PRIMARY KEY (measurement_id),
    CONSTRAINT UQ_Measurement_trial UNIQUE (submission_id, variable_name, trial_number),
    CONSTRAINT FK_Measurement_Submission FOREIGN KEY (submission_id) REFERENCES Submission(submission_id) ON DELETE CASCADE,
    CONSTRAINT CK_Measurement_trial CHECK (trial_number >= 1)
);
GO

CREATE INDEX IX_Class_instructor ON Class(instructor_id);
CREATE INDEX IX_Enrollment_class ON Enrollment(class_id);
CREATE INDEX IX_Experiment_field ON Experiment(field_id);
CREATE INDEX IX_Assignment_class ON Assignment(class_id);
CREATE INDEX IX_Submission_student ON Submission(student_id);
CREATE INDEX IX_Submission_status ON Submission(status);
CREATE INDEX IX_Measurement_submission ON Measurement(submission_id);
GO

PRINT 'ExperimentLogbook schema created.';
GO
