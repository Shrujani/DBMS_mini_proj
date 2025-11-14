CREATE DATABASE LibraryDB;
USE LibraryDB;
CREATE TABLE user (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    contact VARCHAR(15) NOT NULL,
    membership_status VARCHAR(20) DEFAULT 'Active'
        CHECK (membership_status IN ('Active', 'Inactive', 'Banned'))
);
CREATE TABLE librarian (
    lib_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    role VARCHAR(50) NOT NULL,
    username VARCHAR(50) UNIQUE NOT NULL,
    password VARCHAR(100) NOT NULL
);
CREATE TABLE book (
    book_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    author VARCHAR(100) NOT NULL,
    category VARCHAR(50),
    availability BOOLEAN DEFAULT TRUE,
    shelf_no VARCHAR(20),
    isbn VARCHAR(20) UNIQUE
);
CREATE TABLE transaction (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    book_id INT,
    lib_id INT,
    date_issued DATE NOT NULL,
    due_date DATE NOT NULL,
    return_date DATE,
    CONSTRAINT chk_due_date CHECK (due_date >= date_issued),
    FOREIGN KEY (user_id) REFERENCES user(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (book_id) REFERENCES book(book_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (lib_id) REFERENCES librarian(lib_id)
        ON DELETE SET NULL ON UPDATE CASCADE
);
CREATE TABLE feedback (
    feedback_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    ratings INT CHECK (ratings BETWEEN 1 AND 5),
    comments VARCHAR(255),
    suggestions VARCHAR(255),
    FOREIGN KEY (user_id) REFERENCES user(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE TABLE e_resource (
    resource_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    type VARCHAR(50),
    license_status VARCHAR(20) DEFAULT 'Valid'
        CHECK (license_status IN ('Valid', 'Expired')),
    access_count INT DEFAULT 0 CHECK (access_count >= 0)
);
-- USER
INSERT INTO user (name, email, contact, membership_status) VALUES
('Aarav Mehta', 'aarav.mehta@example.com', '9876543210', 'Active'),
('Priya Sharma', 'priya.sharma@example.com', '9898989898', 'Active'),
('Rohan Verma', 'rohan.verma@example.com', '9123456789', 'Inactive'),
('Sneha Iyer', 'sneha.iyer@example.com', '9784512365', 'Active'),
('Karan Singh', 'karan.singh@example.com', '9956234789', 'Banned');

-- LIBRARIAN
INSERT INTO librarian (name, role, username, password) VALUES
('Anita Rao', 'Head Librarian', 'anita_rao', 'lib123'),
('Vikas Menon', 'Assistant Librarian', 'vikas_m', 'pass456'),
('Neha Kapoor', 'Catalog Manager', 'neha_k', 'admin789'),
('Rahul Das', 'System Admin', 'rahul_d', 'sys321'),
('Meena Pillai', 'Resource Manager', 'meena_p', 'lib789');

-- BOOK
INSERT INTO book (title, author, category, availability, shelf_no, isbn) VALUES
('The Alchemist', 'Paulo Coelho', 'Fiction', TRUE, 'A1', '9780061122415'),
('Python Programming', 'John Zelle', 'Education', TRUE, 'B2', '9781590282755'),
('Atomic Habits', 'James Clear', 'Self-Help', FALSE, 'C3', '9780735211292'),
('Data Structures', 'Narasimha Karumanchi', 'Education', TRUE, 'D4', '9788192107554'),
('Rich Dad Poor Dad', 'Robert Kiyosaki', 'Finance', TRUE, 'E5', '9781612680194');

-- TRANSACTION
INSERT INTO transaction (user_id, book_id, lib_id, date_issued, due_date, return_date) VALUES
(1, 1, 1, '2025-10-01', '2025-10-15', '2025-10-10'),
(2, 2, 2, '2025-10-03', '2025-10-18', NULL),
(3, 3, 1, '2025-09-20', '2025-10-05', '2025-10-02'),
(4, 4, 3, '2025-10-10', '2025-10-25', NULL),
(5, 5, 2, '2025-10-15', '2025-10-30', NULL);

-- FEEDBACK
INSERT INTO feedback (user_id, ratings, comments, suggestions) VALUES
(1, 5, 'Excellent collection!', 'Add more e-books on AI'),
(2, 4, 'Good experience', 'Need more self-help books'),
(3, 3, 'Average service', 'Faster issue process needed'),
(4, 5, 'Helpful staff', 'Add book reservation feature'),
(5, 2, 'Unsatisfied', 'Improve digital resource access');

-- E-RESOURCE
INSERT INTO e_resource (title, type, license_status, access_count) VALUES
('AI in Healthcare', 'PDF', 'Valid', 45),
('Quantum Computing', 'Video', 'Valid', 30),
('Blockchain Basics', 'E-Book', 'Expired', 50),
('Machine Learning Guide', 'PDF', 'Valid', 70),
('Cloud Computing', 'E-Book', 'Valid', 25);
ALTER TABLE book
DROP COLUMN availability,
ADD COLUMN quantity INT DEFAULT 1 CHECK (quantity >= 0);
DELIMITER $$

CREATE TRIGGER trg_after_issue
AFTER INSERT ON transaction
FOR EACH ROW
BEGIN
    UPDATE book
    SET quantity = quantity - 1
    WHERE book_id = NEW.book_id AND quantity > 0;
END$$

DELIMITER ;
DELIMITER $$

CREATE TRIGGER trg_after_return
AFTER UPDATE ON transaction
FOR EACH ROW
BEGIN
    IF NEW.return_date IS NOT NULL THEN
        UPDATE book
        SET quantity = quantity + 1
        WHERE book_id = NEW.book_id;
    END IF;
END$$

DELIMITER ;
DELIMITER $$

CREATE PROCEDURE IssueBook(
    IN p_user_id INT,
    IN p_book_id INT,
    IN p_lib_id INT,
    IN p_date_issued DATE,
    IN p_due_date DATE
)
BEGIN
    DECLARE stock INT;

    SELECT quantity INTO stock
    FROM book WHERE book_id = p_book_id;

    IF stock > 0 THEN
        INSERT INTO transaction (user_id, book_id, lib_id, date_issued, due_date)
        VALUES (p_user_id, p_book_id, p_lib_id, p_date_issued, p_due_date);
    ELSE
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'No copies available for this book';
    END IF;
END$$

DELIMITER ;
DELIMITER $$

CREATE PROCEDURE ReturnBook(
    IN p_transaction_id INT,
    IN p_return_date DATE
)
BEGIN
    UPDATE transaction
    SET return_date = p_return_date
    WHERE transaction_id = p_transaction_id;
END$$

DELIMITER ;
DELIMITER $$

CREATE FUNCTION CalculateFine(
    p_transaction_id INT
)
RETURNS DECIMAL(10,2)
DETERMINISTIC
BEGIN
    DECLARE fine DECIMAL(10,2) DEFAULT 0.00;
    DECLARE due DATE;
    DECLARE returned DATE;
    DECLARE late_days INT;

    SELECT due_date, return_date
    INTO due, returned
    FROM transaction
    WHERE transaction_id = p_transaction_id;

    IF returned IS NOT NULL AND returned > due THEN
        SET late_days = DATEDIFF(returned, due);
        SET fine = late_days * 10;
    END IF;

    RETURN fine;
END$$

DELIMITER ;
SELECT book_id, title, quantity FROM book WHERE book_id = 2;
CALL IssueBook(1, 2, 1, '2025-11-04', '2025-11-18');
SELECT book_id, title, quantity FROM book WHERE book_id = 2;
SELECT * FROM transaction ORDER BY transaction_id DESC;
CALL ReturnBook(6, '2025-11-10');  -- assuming new transaction_id = 6
SELECT book_id, title, quantity FROM book WHERE book_id = 2;
SELECT CalculateFine(101) AS FineAmount;
USE LibraryDB;
SELECT* FROM book;

SELECT* FROM user;
SELECT* FROM book;
SELECT* FROM transaction;





