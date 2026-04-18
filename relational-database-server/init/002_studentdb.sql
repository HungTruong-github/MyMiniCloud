-- Tao database studentdb
CREATE DATABASE IF NOT EXISTS studentdb;
USE studentdb;

-- Tao bang students
CREATE TABLE IF NOT EXISTS students (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  student_id VARCHAR(10)  NOT NULL,
  fullname   VARCHAR(100) NOT NULL,
  dob        DATE         NOT NULL,
  major      VARCHAR(50)  NOT NULL
);

-- Xoa du lieu cu (neu rebuild) va insert lai
TRUNCATE TABLE students;

INSERT INTO students (student_id, fullname, dob, major) VALUES
  ('SV001', 'Nguyen Van A', '2002-03-15', 'Computer Science'),
  ('SV002', 'Tran Thi B',   '2001-11-02', 'Data Science'),
  ('SV003', 'Le Van C',     '2002-07-20', 'Cybersecurity'),
  ('SV004', 'Pham Thi D',   '2003-01-08', 'Software Engineering'),
  ('SV005', 'Hoang Van E',  '2002-09-25', 'Information Systems');

-- Cac lenh CRUD minh hoa (mo rong)
-- SELECT: SELECT * FROM students WHERE major = 'Computer Science';
-- UPDATE: UPDATE students SET major = 'AI & ML' WHERE student_id = 'SV001';
-- DELETE: DELETE FROM students WHERE student_id = 'SV005';
