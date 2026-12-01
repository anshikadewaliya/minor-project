import sqlite3
from config import Config

def get_db_connection():
    conn = sqlite3.connect(Config.DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                 username TEXT UNIQUE NOT NULL,
                 email TEXT UNIQUE NOT NULL,
                 password TEXT NOT NULL,
                 is_admin BOOLEAN DEFAULT FALSE)''')
    
    # Chat history table
    c.execute('''CREATE TABLE IF NOT EXISTS chat_history
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                 user_id INTEGER NOT NULL,
                 sender TEXT NOT NULL,
                 message TEXT NOT NULL,
                 timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                 FOREIGN KEY (user_id) REFERENCES users (id))''')
    
    # FAQ table for predefined questions and answers
    c.execute('''CREATE TABLE IF NOT EXISTS faqs
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                 question TEXT NOT NULL,
                 answer TEXT NOT NULL)''')
    
    # Check if admin user exists, if not create one
    c.execute("SELECT * FROM users WHERE username=?", ('admin',))
    admin = c.fetchone()
    if not admin:
        c.execute("INSERT INTO users (username, email, password, is_admin) VALUES (?, ?, ?, ?)",
                 ('admin', 'admin@lnct.ac.in', 'admin123', True))

    # Add LNCT Bhopal sample FAQs
    c.execute("SELECT COUNT(*) FROM faqs")
    if c.fetchone()[0] == 0:
        sample_faqs = [
            ("What is the full name of LNCT?", "LNCT stands for Lakshmi Narain College of Technology, Bhopal."),
            ("Where is LNCT located?", "LNCT Bhopal is located at LNCT Campus, Kalchuri Nagar, P.O. Kolua, Raisen Road, Bhopal, Madhya Pradesh - 462022."),
            ("Which university is LNCT affiliated with?", "LNCT Bhopal is affiliated with Rajiv Gandhi Proudyogiki Vishwavidyalaya (RGPV), Bhopal."),
            ("Which branches are available at LNCT?", "LNCT offers engineering programs including Computer Science and Engineering, Information Technology, Electronics and Communication Engineering, Electrical and Electronics Engineering, Electrical Engineering, Mechanical Engineering, Electronics and Instrumentation Engineering, Chemical Engineering, and Civil Engineering."),
            ("Does LNCT have CSE?", "Yes. Computer Science and Engineering (CSE) is one of the engineering programs at LNCT Bhopal."),
            ("Does LNCT have Information Technology?", "Yes. Information Technology (IT) is one of the engineering programs at LNCT Bhopal."),
            ("Does LNCT have ECE?", "Yes. Electronics and Communication Engineering is one of the engineering programs listed by LNCT."),
            ("Does LNCT provide hostel facilities?", "Yes. LNCT provides hostel facilities. For current hostel availability, fees, and rules, students should contact the college administration."),
            ("Does LNCT have a placement cell?", "Yes. LNCT has a Training and Placement Cell."),
            ("How can I contact the LNCT placement cell?", "The LNCT Training and Placement Cell can be contacted at 9826062730 or 0755-6185341. The placement email is jobs@lnct.ac.in."),
            ("What is the LNCT admission helpline?", "The LNCT admission helpline is 7440777111."),
            ("What is the LNCT address?", "LNCT Campus, Kalchuri Nagar, P.O. Kolua, Raisen Road, Bhopal, Madhya Pradesh - 462022."),
            ("What facilities are available at LNCT?", "LNCT provides facilities including classrooms, laboratories, library and digital library, Wi-Fi, hostel, mess, canteen, transportation, sports facilities, auditorium, and healthcare facilities."),
            ("What is the official website of LNCT?", "The official LNCT website is https://lnct.ac.in/")
        ]
        c.executemany("INSERT INTO faqs (question, answer) VALUES (?, ?)", sample_faqs)
    
    conn.commit()
    conn.close()

def add_user(username, email, password):
    try:
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("INSERT INTO users (username, email, password) VALUES (?, ?, ?)", 
                 (username, email, password))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False

def get_user(username):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=?", (username,))
    user = c.fetchone()
    conn.close()
    return user

def add_chat_message(user_id, sender, message):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO chat_history (user_id, sender, message) VALUES (?, ?, ?)", 
             (user_id, sender, message))
    conn.commit()
    conn.close()

def get_chat_history(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT sender, message, timestamp FROM chat_history WHERE user_id=? ORDER BY timestamp", (user_id,))
    history = c.fetchall()
    conn.close()
    return history


def clear_chat_history(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM chat_history WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()


def get_users():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT id, username, email, is_admin FROM users ORDER BY id")
    users = c.fetchall()
    conn.close()
    return users


def delete_user(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM users WHERE id=? AND is_admin=0", (user_id,))
    conn.commit()
    conn.close()


def get_chat_stats():
    conn = get_db_connection()
    c = conn.cursor()
    stats = {
        'total_users': c.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        'total_students': c.execute("SELECT COUNT(*) FROM users WHERE is_admin = 0").fetchone()[0],
        'total_admins': c.execute("SELECT COUNT(*) FROM users WHERE is_admin = 1").fetchone()[0],
        'total_messages': c.execute("SELECT COUNT(*) FROM chat_history").fetchone()[0],
        'user_messages': c.execute("SELECT COUNT(*) FROM chat_history WHERE sender = 'user'").fetchone()[0],
        'ai_messages': c.execute("SELECT COUNT(*) FROM chat_history WHERE sender = 'ai'").fetchone()[0],
        'total_faqs': c.execute("SELECT COUNT(*) FROM faqs").fetchone()[0],
    }
    conn.close()
    return stats


def add_faq(question, answer):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO faqs (question, answer) VALUES (?, ?)", 
             (question, answer))
    conn.commit()
    conn.close()

def get_faqs():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM faqs ORDER BY id")
    faqs = c.fetchall()
    conn.close()
    return faqs

def get_faq(faq_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM faqs WHERE id=?", (faq_id,))
    faq = c.fetchone()
    conn.close()
    return faq

def update_faq(faq_id, question, answer):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE faqs SET question=?, answer=? WHERE id=?", 
             (question, answer, faq_id))
    conn.commit()
    conn.close()

def delete_faq(faq_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM faqs WHERE id=?", (faq_id,))
    conn.commit()
    conn.close()
