# db.py
import sqlite3, bcrypt, os

DB_NAME = 'chat_users.db'


def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        username      TEXT PRIMARY KEY,
        password_hash TEXT NOT NULL,
        email         TEXT DEFAULT '',
        phone_number  TEXT DEFAULT '',
        warnings      INTEGER DEFAULT 0,
        created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # Safe migrations for existing databases
    for col, typ in [('email', 'TEXT DEFAULT ""'), ('phone_number', 'TEXT DEFAULT ""')]:
        try:
            c.execute(f"ALTER TABLE users ADD COLUMN {col} {typ}")
            print(f"[DB] Migrated: added {col} column")
        except Exception:
            pass  # already exists

    c.execute('''CREATE TABLE IF NOT EXISTS chat_logs (
        id      INTEGER PRIMARY KEY AUTOINCREMENT,
        sender  TEXT NOT NULL,
        message TEXT NOT NULL,
        blocked INTEGER DEFAULT 0,
        room    TEXT DEFAULT 'group',
        sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS dm_logs (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        sender    TEXT NOT NULL,
        recipient TEXT NOT NULL,
        message   TEXT NOT NULL,
        sent_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS warning_events (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        username    TEXT NOT NULL,
        confidence  REAL NOT NULL,
        message     TEXT NOT NULL,
        occurred_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    conn.commit()
    conn.close()
    print(f"[DB] Ready: {DB_NAME}")


# ── password ──────────────────────────────────────────────────────────────────
def hash_password(p):
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()

def check_password(p, h):
    return bcrypt.checkpw(p.encode(), h.encode())


# ── users ─────────────────────────────────────────────────────────────────────
def register_user(username, password, email='', phone_number=''):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO users (username, password_hash, email, phone_number, warnings) VALUES (?,?,?,?,0)",
            (username, hash_password(password), email, phone_number)
        )
        conn.commit()
        print(f"[DB] Registered: {username} | email: {email}")
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def email_exists(email):
    """Returns username if email already registered, else None."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("SELECT username FROM users WHERE email=?", (email,))
        row = c.fetchone()
        return row[0] if row else None
    finally:
        conn.close()

def login_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("SELECT password_hash, warnings FROM users WHERE username=?", (username,))
        row = c.fetchone()
        if row and check_password(password, row[0]):
            return True, int(row[1])
        return False, None
    finally:
        conn.close()

def update_warnings(username, n):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("UPDATE users SET warnings=? WHERE username=?", (n, username))
        conn.commit()
    finally:
        conn.close()

def get_all_users():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("SELECT username, password_hash, warnings, created_at FROM users ORDER BY created_at DESC")
        return c.fetchall()
    finally:
        conn.close()


# ── group chat ────────────────────────────────────────────────────────────────
def save_message(sender, message, blocked=False, room='group'):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO chat_logs (sender,message,blocked,room) VALUES (?,?,?,?)",
                  (sender, message, int(blocked), room))
        conn.commit()
    finally:
        conn.close()

def get_recent_messages(limit=50, room='group'):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("""SELECT sender,message,sent_at FROM chat_logs
                     WHERE blocked=0 AND room=? ORDER BY id DESC LIMIT ?""", (room, limit))
        rows = c.fetchall(); rows.reverse(); return rows
    finally:
        conn.close()

def get_chat_history(limit=200, search=None):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        q = "SELECT sender,message,blocked,room,sent_at FROM chat_logs WHERE 1=1"
        params = []
        if search:
            q += " AND (message LIKE ? OR sender LIKE ?)"; params += [f'%{search}%', f'%{search}%']
        q += " ORDER BY id DESC LIMIT ?"; params.append(limit)
        c.execute(q, params); return c.fetchall()
    finally:
        conn.close()


# ── DMs ───────────────────────────────────────────────────────────────────────
def save_dm(sender, recipient, message):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO dm_logs (sender,recipient,message) VALUES (?,?,?)",
                  (sender, recipient, message))
        conn.commit()
    finally:
        conn.close()

def get_dm_history(user1, user2, limit=50):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("""SELECT sender,message,sent_at FROM dm_logs
                     WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?)
                     ORDER BY id DESC LIMIT ?""",
                  (user1, user2, user2, user1, limit))
        rows = c.fetchall(); rows.reverse(); return rows
    finally:
        conn.close()


# ── warning analytics ─────────────────────────────────────────────────────────
def log_warning_event(username, confidence, message):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO warning_events (username,confidence,message) VALUES (?,?,?)",
                  (username, confidence, message))
        conn.commit()
    finally:
        conn.close()

def get_analytics_data():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("SELECT username, COUNT(*) FROM warning_events GROUP BY username ORDER BY COUNT(*) DESC")
        per_user = c.fetchall()
        c.execute("""SELECT strftime('%H', occurred_at), COUNT(*) FROM warning_events
                     WHERE occurred_at >= datetime('now','-1 day')
                     GROUP BY strftime('%H', occurred_at) ORDER BY 1""")
        per_hour = c.fetchall()
        c.execute("SELECT COUNT(*) FROM warning_events"); total_warns = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM chat_logs WHERE blocked=0"); total_msgs = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM chat_logs WHERE blocked=1"); total_blocked = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM users"); total_users = c.fetchone()[0]
        c.execute("SELECT username,confidence,message,occurred_at FROM warning_events ORDER BY id DESC LIMIT 20")
        recent = c.fetchall()
        return {'per_user': per_user, 'per_hour': per_hour,
                'total_warns': total_warns, 'total_msgs': total_msgs,
                'total_blocked': total_blocked, 'total_users': total_users, 'recent': recent}
    finally:
        conn.close()


if not os.path.exists(DB_NAME):
    print(f"[DB] Creating: {DB_NAME}")
init_db()
