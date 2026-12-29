-- MySQL 8+ schema and sample catalogue. Safe to import repeatedly.
CREATE DATABASE IF NOT EXISTS pageharbor CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE pageharbor;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(80) NOT NULL,
    email VARCHAR(254) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS books (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(160) NOT NULL,
    author VARCHAR(100) NOT NULL,
    category VARCHAR(60) NOT NULL,
    summary VARCHAR(280) NOT NULL,
    cover_theme VARCHAR(20) NOT NULL DEFAULT 'teal',
    total_copies INT NOT NULL DEFAULT 1,
    available_copies INT NOT NULL DEFAULT 1,
    UNIQUE KEY unique_title_author (title,author),
    CONSTRAINT valid_stock CHECK (total_copies >= 0 AND available_copies >= 0 AND available_copies <= total_copies)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS loans (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    book_id INT NOT NULL,
    borrowed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    due_date DATE NOT NULL,
    returned_at TIMESTAMP NULL DEFAULT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (book_id) REFERENCES books(id),
    INDEX user_loans (user_id, returned_at),
    INDEX book_loans (book_id, returned_at)
) ENGINE=InnoDB;

-- Original demo titles, not actual publisher covers or text.
INSERT IGNORE INTO books (title,author,category,summary,cover_theme,total_copies,available_copies) VALUES
('The Quiet Algorithm','Mira Sen','Technology','An approachable journey through the everyday logic behind software and systems.','teal',4,4),
('Cloud Atlas for Builders','Dev Kapoor','Technology','Learn to think in services, networks and resilient infrastructure.','navy',3,3),
('The Lantern Garden','Anika Rao','Fiction','A young gardener discovers a community of stories hidden among a city rooftop garden.','rose',2,2),
('Notes from the Blue Line','Rohan Iyer','Fiction','A commuter collects little moments of wonder from an ordinary railway line.','blue',3,3),
('A Better Workday','Nisha Verma','Productivity','Simple habits for thoughtful planning, steady focus and meaningful progress.','amber',5,5),
('The Curious Kitchen','Leena Das','Lifestyle','A celebration of small experiments and discoveries in the everyday kitchen.','green',2,2),
('Beyond the Monsoon','Arjun Patel','Nature','An exploration of water, weather and the landscapes that shape our lives.','blue',3,3),
('Designing Small Spaces','Sara Menon','Lifestyle','Practical ideas for creating comfortable, flexible spaces without unnecessary clutter.','rose',2,2);
