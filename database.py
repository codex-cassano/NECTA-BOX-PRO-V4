import hashlib
import secrets
import hmac
import os
import sqlite3
import hashlib
import secrets

from pathlib import Path
from datetime import datetime


# =====================================
# NECTA BOX PRO V4.0 DATABASE
# SUPER ADMIN SYSTEM
# =====================================

if os.name == "nt":
    DATA_FOLDER = (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        / "NECTA_BOX_DATA"
    )
else:
    DATA_FOLDER = Path.home() / ".NECTA_BOX_DATA"

DATABASE_FILE = DATA_FOLDER / "necta_box.db"


def get_connection():
    DATA_FOLDER.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row

    return connection


def create_student_notifications(
    connection,
    notification_type,
    item_id,
    title,
    message
):
    students = connection.execute("""
        SELECT student_id FROM students
    """).fetchall()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for student in students:
        connection.execute("""
            INSERT OR IGNORE INTO notifications (
                student_id,
                notification_type,
                item_id,
                title,
                message,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            str(student["student_id"]),
            notification_type,
            item_id,
            title,
            message,
            now
        ))


def get_unread_notification_count(student_id):
    with get_connection() as connection:
        row = connection.execute("""
            SELECT COUNT(*) AS total
            FROM notifications
            WHERE student_id = ?
            AND is_read = 0
        """, (str(student_id),)).fetchone()

        return row["total"]


def get_student_notifications(student_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM notifications
            WHERE student_id = ?
            ORDER BY id DESC
        """, (str(student_id),)).fetchall()

        return [dict(row) for row in rows]


def mark_notification_read(notification_id, student_id):
    with get_connection() as connection:
        connection.execute("""
            UPDATE notifications
            SET is_read = 1
            WHERE id = ?
            AND student_id = ?
        """, (notification_id, str(student_id)))


def mark_all_notifications_read(student_id):
    with get_connection() as connection:
        connection.execute("""
            UPDATE notifications
            SET is_read = 1
            WHERE student_id = ?
        """, (str(student_id),))


def get_pending_toast_notifications(student_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM notifications
            WHERE student_id = ?
            AND toast_sent = 0
            ORDER BY id ASC
        """, (str(student_id),)).fetchall()

        return [dict(row) for row in rows]


def mark_notification_toast_sent(notification_id, student_id):
    with get_connection() as connection:
        connection.execute("""
            UPDATE notifications
            SET toast_sent = 1
            WHERE id = ?
            AND student_id = ?
        """, (notification_id, str(student_id)))

        connection.commit()


def delete_notification(notification_id, student_id):
    with get_connection() as connection:
        connection.execute("""
            DELETE FROM notifications
            WHERE id = ?
            AND student_id = ?
        """, (notification_id, str(student_id)))

        connection.commit()


def delete_read_notifications(student_id):
    with get_connection() as connection:
        connection.execute("""
            DELETE FROM notifications
            WHERE student_id = ?
            AND is_read = 1
        """, (str(student_id),))

        connection.commit()


def clear_student_notifications(student_id):
    with get_connection() as connection:
        connection.execute("""
            DELETE FROM notifications
            WHERE student_id = ?
        """, (str(student_id),))

        connection.commit()


def delete_notifications_for_item(connection, notification_type, item_id):
    connection.execute("""
        DELETE FROM notifications
        WHERE notification_type = ?
        AND item_id = ?
    """, (notification_type, item_id))



# =====================================
# PASSWORD SECURITY
# =====================================

def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200000
    ).hex()

    return salt, password_hash


# =====================================
# DATABASE INITIALIZATION
# =====================================

def initialize_database():

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS content (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                content_type TEXT NOT NULL,
                file_path TEXT NOT NULL,
                description TEXT DEFAULT '',
                is_favourite INTEGER DEFAULT 0,
                date_added TEXT NOT NULL,
                UNIQUE(content_type, file_path)
            )
        """)

                # ANNOUNCEMENTS TABLE
        connection.execute("""
            CREATE TABLE IF NOT EXISTS announcements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                author TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Draft',
                date_created TEXT NOT NULL,
                date_updated TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                setting_name TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS updates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                update_name TEXT NOT NULL,
                version TEXT DEFAULT '',
                description TEXT DEFAULT '',
                date_installed TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                notification_type TEXT NOT NULL,
                item_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL,
                is_read INTEGER DEFAULT 0,
                toast_sent INTEGER DEFAULT 0,

                UNIQUE (
                    student_id,
                    notification_type,
                    item_id
                )
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                date_created TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'admin',
                is_active INTEGER NOT NULL DEFAULT 1
            )
        """)

        # Upgrade existing admins table safely
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(admins)"
            ).fetchall()
        ]

        if "role" not in columns:
            connection.execute("""
                ALTER TABLE admins
                ADD COLUMN role TEXT NOT NULL DEFAULT 'admin'
            """)

            # Promote the oldest existing account
            first_admin = connection.execute("""
                SELECT id FROM admins
                ORDER BY id ASC LIMIT 1
            """).fetchone()

            if first_admin:
                connection.execute("""
                    UPDATE admins
                    SET role = 'super_admin'
                    WHERE id = ?
                """, (first_admin["id"],))

        if "is_active" not in columns:
            connection.execute("""
                ALTER TABLE admins
                ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1
            """)

                # ADD ADMIN NICKNAME COLUMN SAFELY
        admin_columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(admins)"
            ).fetchall()
        ]

        if "nickname" not in admin_columns:
            connection.execute("""
                ALTER TABLE admins
                ADD COLUMN nickname TEXT NOT NULL DEFAULT ''
            """)

        if "profile_picture" not in admin_columns:
            connection.execute("""
                ALTER TABLE admins
                ADD COLUMN profile_picture TEXT DEFAULT ''
            """)

        if "last_login" not in admin_columns:
            connection.execute("""
                ALTER TABLE admins
                ADD COLUMN last_login TEXT DEFAULT ''
            """)

        if "last_seen" not in admin_columns:
            connection.execute("""
                ALTER TABLE admins
                ADD COLUMN last_seen TEXT DEFAULT ''
            """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                class_name TEXT DEFAULT '',
                is_blocked INTEGER DEFAULT 0,
                date_created TEXT NOT NULL
            )
        """)

                # ADD STUDENT PASSWORD COLUMNS
        student_columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(students)"
            ).fetchall()
        ]

        if "password_salt" not in student_columns:
            connection.execute("""
                ALTER TABLE students
                ADD COLUMN password_salt TEXT
            """)

        if "password_hash" not in student_columns:
            connection.execute("""
                ALTER TABLE students
                ADD COLUMN password_hash TEXT
            """)

        if "profile_picture" not in student_columns:
            connection.execute("""
                ALTER TABLE students
                ADD COLUMN profile_picture TEXT DEFAULT ''
            """)

        if "last_login" not in student_columns:
            connection.execute("""
                ALTER TABLE students
                ADD COLUMN last_login TEXT DEFAULT ''
            """)

        if "last_seen" not in student_columns:
            connection.execute("""
                ALTER TABLE students
                ADD COLUMN last_seen TEXT DEFAULT ''
            """)


        # STUDENT FAVOURITES TABLE
        connection.execute("""
            CREATE TABLE IF NOT EXISTS student_favourites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                content_id INTEGER NOT NULL,
                date_added TEXT NOT NULL,

                UNIQUE(student_id, content_id),

                FOREIGN KEY(student_id)
                    REFERENCES students(student_id),

                FOREIGN KEY(content_id)
                    REFERENCES content(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_student_favourites_student
            ON student_favourites(student_id)
        """)


        # STUDENT MATERIAL PROGRESS TABLE
        connection.execute("""
            CREATE TABLE IF NOT EXISTS student_material_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                student_id TEXT NOT NULL,
                content_id INTEGER NOT NULL,

                opened_count INTEGER NOT NULL DEFAULT 0,
                first_opened TEXT DEFAULT '',
                last_opened TEXT DEFAULT '',

                is_read INTEGER NOT NULL DEFAULT 0,
                read_at TEXT DEFAULT '',

                is_completed INTEGER NOT NULL DEFAULT 0,
                completed_at TEXT DEFAULT '',

                UNIQUE(student_id, content_id),

                FOREIGN KEY(student_id)
                    REFERENCES students(student_id),

                FOREIGN KEY(content_id)
                    REFERENCES content(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_student_progress_student
            ON student_material_progress(student_id)
        """)



        connection.execute("""
            CREATE TABLE IF NOT EXISTS admin_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT DEFAULT '',
                action_date TEXT NOT NULL
            )
        """)

                # ADMIN LOGIN LOCKOUT TABLE
        connection.execute("""
            CREATE TABLE IF NOT EXISTS admin_login_security (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                failed_attempts INTEGER NOT NULL DEFAULT 0,
                lock_until REAL NOT NULL DEFAULT 0
            )
        """)

        connection.execute("""
            INSERT OR IGNORE INTO admin_login_security (
                id,
                failed_attempts,
                lock_until
            )
            VALUES (1, 0, 0)
        """)

        # =====================================
        # PRACTICE EXAM QUIZ SYSTEM
        # =====================================

        connection.execute("""
            CREATE TABLE IF NOT EXISTS quiz_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                form_level INTEGER NOT NULL,
                question TEXT NOT NULL,
                option_a TEXT NOT NULL,
                option_b TEXT NOT NULL,
                option_c TEXT NOT NULL,
                option_d TEXT NOT NULL,
                correct_option TEXT NOT NULL,
                explanation TEXT DEFAULT '',
                date_added TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_quiz_questions_lookup
            ON quiz_questions(subject, form_level)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS quiz_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                form_level INTEGER NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                percentage REAL NOT NULL,
                date_taken TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_quiz_results_student
            ON quiz_results(student_id)
        """)

        for cloud_table in ("content", "announcements"):
            table_columns = [
                column[1]
                for column in connection.execute(
                    f"PRAGMA table_info({cloud_table})"
                ).fetchall()
            ]
            if "cloud_id" not in table_columns:
                connection.execute(
                    f"ALTER TABLE {cloud_table} ADD COLUMN cloud_id TEXT DEFAULT ''"
                )

        connection.commit()


# =====================================
# ADMIN INFORMATION
# =====================================

def admin_exists():
    with get_connection() as connection:
        row = connection.execute("""
            SELECT COUNT(*) AS total
            FROM admins
            WHERE is_active = 1
        """).fetchone()

    return row["total"] > 0


def get_admin(username):
    with get_connection() as connection:
        row = connection.execute("""
            SELECT
                id,
                username,
                nickname,
                role,
                is_active,
                date_created,
                profile_picture,
                last_login,
                last_seen
            FROM admins
            WHERE username = ?
        """, (username.strip(),)).fetchone()

    return dict(row) if row else None


def get_admins():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                id,
                username,
                nickname,
                role,
                is_active,
                date_created,
                profile_picture,
                last_login,
                last_seen
            FROM admins
            ORDER BY id ASC
        """).fetchall()

    return [dict(row) for row in rows]


def set_admin_profile_picture(username, picture_path):
    with get_connection() as connection:
        connection.execute("""
            UPDATE admins
            SET profile_picture = ?
            WHERE username = ?
        """, (picture_path or "", username.strip()))

        connection.commit()


def record_admin_login(username):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as connection:
        connection.execute("""
            UPDATE admins
            SET last_login = ?,
                last_seen = ?
            WHERE username = ?
        """, (now, now, username.strip()))

        connection.commit()


def touch_admin_session(username):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as connection:
        connection.execute("""
            UPDATE admins
            SET last_seen = ?
            WHERE username = ?
        """, (now, username.strip()))

        connection.commit()


def mark_admin_offline(username):
    with get_connection() as connection:
        connection.execute("""
            UPDATE admins
            SET last_seen = NULL
            WHERE username = ?
        """, (username.strip(),))

        connection.commit()


def is_super_admin(username):
    admin = get_admin(username)

    return bool(
        admin
        and admin["is_active"]
        and admin["role"] == "super_admin"
    )


# =====================================
# CREATE FIRST SUPER ADMIN
# =====================================

def create_admin(username, password):

    username = username.strip()

    if len(username) < 3:
        raise ValueError(
            "Username must have at least 3 characters."
        )

    if len(password) < 8:
        raise ValueError(
            "Password must have at least 8 characters."
        )

    salt, password_hash = hash_password(password)

    with get_connection() as connection:

        total = connection.execute("""
            SELECT COUNT(*) AS total FROM admins
        """).fetchone()["total"]

        if total > 0:
            raise PermissionError(
                "A Super Admin already exists. "
                "Only the Super Admin can create other admins."
            )

        connection.execute("""
            INSERT INTO admins (
                username,
                password_salt,
                password_hash,
                date_created,
                role,
                is_active
            )
            VALUES (?, ?, ?, ?, 'super_admin', 1)
        """, (
            username,
            salt,
            password_hash,
            datetime.now().isoformat(timespec="seconds")
        ))

        connection.commit()

    log_admin_action(
        username,
        "CREATE SUPER ADMIN",
        "Initial Super Admin account created"
    )


# =====================================
# ADMIN LOGIN
# =====================================

def verify_admin(username, password):

    with get_connection() as connection:
        row = connection.execute("""
            SELECT *
            FROM admins
            WHERE username = ?
            AND is_active = 1
        """, (username.strip(),)).fetchone()

    if row is None:
        return False

    _, entered_hash = hash_password(
        password,
        row["password_salt"]
    )

    return secrets.compare_digest(
        entered_hash,
        row["password_hash"]
    )


# =====================================
# SUPER ADMIN: CREATE ADMIN
# =====================================


# SUPER ADMIN: CREATE ADMIN
# =====================================

def create_admin_account(
    actor_username,
    username,
    password,
    nickname
):

    actor_username = actor_username.strip()
    username = username.strip()
    nickname = nickname.strip()

    actor = get_admin(actor_username)

    if not actor or not actor["is_active"]:
        raise PermissionError(
            "Only active admins can create admin accounts."
        )

    if len(username) < 3:
        raise ValueError(
            "Username must have at least 3 characters."
        )

    if len(nickname) < 2 or len(nickname) > 40:
        raise ValueError(
            "Nickname must contain 2 to 40 characters."
        )

    if len(password) < 8:
        raise ValueError(
            "Password must have at least 8 characters."
        )

    salt, password_hash = hash_password(password)

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO admins (
                username,
                nickname,
                password_salt,
                password_hash,
                date_created,
                role,
                is_active
            )
            VALUES (?, ?, ?, ?, ?, 'admin', 1)
        """, (
            username,
            nickname,
            salt,
            password_hash,
            datetime.now().isoformat(timespec="seconds")
        ))

        connection.commit()

    log_admin_action(
        actor_username,
        "CREATE ADMIN",
        f"Created admin account: {username}"
    )



# =====================================
# SUPER ADMIN: CHANGE ADMIN ROLE
# =====================================

def set_admin_role(
    actor_username,
    target_username,
    new_role
):

    if not is_super_admin(actor_username):
        raise PermissionError(
            "Only Super Admin can change admin roles."
        )

    if new_role not in ("admin", "super_admin"):
        raise ValueError("Invalid admin role.")

    if actor_username == target_username:
        raise ValueError(
            "You cannot change your own role here."
        )

    with get_connection() as connection:

        target = connection.execute("""
            SELECT * FROM admins
            WHERE username = ?
        """, (target_username.strip(),)).fetchone()

        if target is None:
            raise ValueError("Admin account not found.")

        if (
            target["role"] == "super_admin"
            and new_role == "admin"
        ):
            total = connection.execute("""
                SELECT COUNT(*) AS total
                FROM admins
                WHERE role = 'super_admin'
                AND is_active = 1
            """).fetchone()["total"]

            if total <= 1:
                raise ValueError(
                    "Cannot remove the last Super Admin."
                )

        connection.execute("""
            UPDATE admins
            SET role = ?
            WHERE username = ?
        """, (new_role, target_username.strip()))

        connection.commit()

    log_admin_action(
        actor_username,
        "CHANGE ADMIN ROLE",
        f"{target_username}: changed to {new_role}"
    )


# =====================================
# SUPER ADMIN: REMOVE ADMIN
# =====================================

def delete_admin(actor_username, target_username):

    if not is_super_admin(actor_username):
        raise PermissionError(
            "Only Super Admin can remove admin accounts."
        )

    if actor_username == target_username:
        raise ValueError(
            "You cannot remove your own account."
        )

    with get_connection() as connection:

        target = connection.execute("""
            SELECT * FROM admins
            WHERE username = ?
        """, (target_username.strip(),)).fetchone()

        if target is None:
            raise ValueError("Admin account not found.")

        if target["role"] == "super_admin":
            total = connection.execute("""
                SELECT COUNT(*) AS total
                FROM admins
                WHERE role = 'super_admin'
                AND is_active = 1
            """).fetchone()["total"]

            if total <= 1:
                raise ValueError(
                    "Cannot remove the last Super Admin."
                )

        connection.execute("""
            DELETE FROM admins
            WHERE username = ?
        """, (target_username.strip(),))

        connection.commit()

    log_admin_action(
        actor_username,
        "REMOVE ADMIN",
        f"Removed account: {target_username}"
    )


# =====================================
# CHANGE ADMIN PASSWORD
# =====================================

def change_admin_password(
    username,
    old_password,
    new_password
):

    if not verify_admin(username, old_password):
        raise ValueError(
            "Current password is incorrect."
        )

    if len(new_password) < 8:
        raise ValueError(
            "New password must have at least 8 characters."
        )

    salt, password_hash = hash_password(new_password)

    with get_connection() as connection:
        connection.execute("""
            UPDATE admins
            SET password_salt = ?,
                password_hash = ?
            WHERE username = ?
        """, (
            salt,
            password_hash,
            username.strip()
        ))

        connection.commit()

    log_admin_action(
        username,
        "CHANGE PASSWORD",
        "Password changed"
    )


# =====================================
# STUDENT MANAGEMENT
# =====================================

def add_student(student_id, full_name, class_name=""):

    student_id = student_id.strip()
    full_name = full_name.strip()

    if not student_id or not full_name:
        raise ValueError(
            "Student ID and full name are required."
        )

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO students (
                student_id,
                full_name,
                class_name,
                date_created
            )
            VALUES (?, ?, ?, ?)
        """, (
            student_id,
            full_name,
            class_name.strip(),
            datetime.now().isoformat(timespec="seconds")
        ))

        connection.commit()


# =====================================
# STUDENT PASSWORD MANAGEMENT
# =====================================

def set_student_password(student_id, new_password):

    student_id = student_id.strip()

    if not student_id or not new_password:
        raise ValueError("Student ID and password are required.")

    if len(new_password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    salt = secrets.token_bytes(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        new_password.encode("utf-8"),
        salt,
        600000
    )

    with get_connection() as connection:

        student = connection.execute("""
            SELECT student_id
            FROM students
            WHERE student_id = ?
        """, (student_id,)).fetchone()

        if not student:
            raise ValueError("Student not found.")

        connection.execute("""
            UPDATE students
            SET password_salt = ?,
                password_hash = ?
            WHERE student_id = ?
        """, (
            salt.hex(),
            password_hash.hex(),
            student_id
        ))

        connection.commit()

    return True


# =====================================
# STUDENT LOGIN AUTHENTICATION
# =====================================

def verify_student_login(student_id, password):

    student_id = student_id.strip()

    if not student_id or not password:
        return None

    with get_connection() as connection:

        student = connection.execute("""
            SELECT
                student_id,
                full_name,
                class_name,
                is_blocked,
                profile_picture,
                password_salt,
                password_hash
            FROM students
            WHERE student_id = ?
        """, (student_id,)).fetchone()

    if not student:
        return None

    if student["is_blocked"]:
        return None

    if not student["password_salt"] or not student["password_hash"]:
        return None

    salt = bytes.fromhex(student["password_salt"])

    entered_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        600000
    )

    if not hmac.compare_digest(
        entered_hash.hex(),
        student["password_hash"]
    ):
        return None

    return {
        "student_id": student["student_id"],
        "full_name": student["full_name"],
        "class_name": student["class_name"],
        "profile_picture": student["profile_picture"] or ""
    }


# =====================================
# STUDENT PROGRESS TRACKER
# =====================================

from datetime import datetime


def get_progress_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# RECORD MATERIAL OPENED
def record_material_opened(student_id, content_id):

    now = get_progress_timestamp()

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO student_material_progress (
                student_id,
                content_id,
                opened_count,
                first_opened,
                last_opened
            )
            VALUES (?, ?, 1, ?, ?)

            ON CONFLICT(student_id, content_id)
            DO UPDATE SET
                opened_count = opened_count + 1,
                last_opened = excluded.last_opened
        """, (student_id, content_id, now, now))

        connection.commit()


# MARK MATERIAL AS READ
def mark_material_as_read(student_id, content_id):

    now = get_progress_timestamp()

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO student_material_progress (
                student_id,
                content_id,
                is_read,
                read_at
            )
            VALUES (?, ?, 1, ?)

            ON CONFLICT(student_id, content_id)
            DO UPDATE SET
                is_read = 1,
                read_at = CASE
                    WHEN read_at = '' THEN excluded.read_at
                    ELSE read_at
                END
        """, (student_id, content_id, now))

        connection.commit()


# MARK MATERIAL AS COMPLETED
def mark_material_as_completed(student_id, content_id):

    now = get_progress_timestamp()

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO student_material_progress (
                student_id,
                content_id,
                is_read,
                read_at,
                is_completed,
                completed_at
            )
            VALUES (?, ?, 1, ?, 1, ?)

            ON CONFLICT(student_id, content_id)
            DO UPDATE SET
                is_read = 1,
                read_at = CASE
                    WHEN read_at = '' THEN excluded.read_at
                    ELSE read_at
                END,
                is_completed = 1,
                completed_at = CASE
                    WHEN completed_at = '' THEN excluded.completed_at
                    ELSE completed_at
                END
        """, (student_id, content_id, now, now))

        connection.commit()


# GET STUDENT PROGRESS SUMMARY
def get_student_progress_summary(student_id):

    with get_connection() as connection:

        result = connection.execute("""
            SELECT
                COUNT(*) AS materials_opened,

                COALESCE(SUM(p.is_read), 0)
                    AS materials_read,

                COALESCE(SUM(p.is_completed), 0)
                    AS materials_completed

            FROM student_material_progress p
            INNER JOIN content c
                ON c.id = p.content_id
            WHERE p.student_id = ?
        """, (student_id,)).fetchone()

        total = connection.execute("""
            SELECT COUNT(*) AS total_materials
            FROM content
        """).fetchone()

    return {
        "materials_opened": result["materials_opened"],
        "materials_read": result["materials_read"],
        "materials_completed": result["materials_completed"],
        "total_materials": total["total_materials"]
    }


# GET RECENTLY OPENED MATERIALS
def get_recent_student_materials(student_id, limit=20):

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT
                content.id,
                content.title,
                content.category,
                content.content_type,
                content.file_path,

                student_material_progress.opened_count,
                student_material_progress.last_opened,
                student_material_progress.is_read,
                student_material_progress.is_completed

            FROM student_material_progress

            INNER JOIN content
                ON content.id =
                   student_material_progress.content_id

            WHERE student_material_progress.student_id = ?

            ORDER BY
                student_material_progress.last_opened DESC

            LIMIT ?
        """, (student_id, limit)).fetchall()

    return [dict(row) for row in rows]





def get_students():

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT * FROM students
            ORDER BY full_name
        """).fetchall()

    return [dict(row) for row in rows]


def get_student(student_id):

    with get_connection() as connection:
        row = connection.execute("""
            SELECT
                student_id,
                full_name,
                class_name,
                is_blocked,
                date_created,
                profile_picture,
                last_login,
                last_seen
            FROM students
            WHERE student_id = ?
        """, (student_id.strip(),)).fetchone()

    return dict(row) if row else None


def set_student_profile_picture(student_id, picture_path):

    with get_connection() as connection:
        connection.execute("""
            UPDATE students
            SET profile_picture = ?
            WHERE student_id = ?
        """, (picture_path or "", student_id.strip()))

        connection.commit()


def record_student_login(student_id):

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as connection:
        connection.execute("""
            UPDATE students
            SET last_login = ?,
                last_seen = ?
            WHERE student_id = ?
        """, (now, now, student_id.strip()))

        connection.commit()


def touch_student_session(student_id):

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as connection:
        connection.execute("""
            UPDATE students
            SET last_seen = ?
            WHERE student_id = ?
        """, (now, student_id.strip()))

        connection.commit()


def mark_student_offline(student_id):

    with get_connection() as connection:
        connection.execute("""
            UPDATE students
            SET last_seen = NULL
            WHERE student_id = ?
        """, (student_id.strip(),))

        connection.commit()


def set_student_blocked(student_id, blocked):

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE students
            SET is_blocked = ?
            WHERE student_id = ?
        """, (
            1 if blocked else 0,
            student_id.strip()
        ))

        connection.commit()

    if cursor.rowcount == 0:
        raise ValueError("Student ID was not found.")


# =====================================
# ADMIN ACTIVITY LOGS
# =====================================




def log_admin_action(username, action, details=""):

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO admin_logs (
                username,
                action,
                details,
                action_date
            )
            VALUES (?, ?, ?, ?)
        """, (
            username,
            action,
            details,
            datetime.now().isoformat(timespec="seconds")
        ))

        connection.commit()


def get_admin_logs():

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT * FROM admin_logs
            ORDER BY id DESC
        """).fetchall()

    return [dict(row) for row in rows]

def delete_admin_log(log_id):

    with get_connection() as connection:
        connection.execute(
            "DELETE FROM admin_logs WHERE id = ?",
            (log_id,)
        )


def clear_admin_logs():

    with get_connection() as connection:
        connection.execute("DELETE FROM admin_logs")



# =====================================
# LEARNING MATERIALS
# =====================================

def get_content(content_type=None):

    query = "SELECT * FROM content"
    values = []

    if content_type:
        query += " WHERE content_type = ?"
        values.append(content_type)

    query += " ORDER BY date_added DESC"

    with get_connection() as connection:
        rows = connection.execute(
            query, values
        ).fetchall()

    return [dict(row) for row in rows]



def add_content(
    title,
    category,
    content_type,
    file_path,
    description=""
):

    allowed_types = ("exam", "note", "video")

    if content_type not in allowed_types:
        raise ValueError("Invalid content type.")

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"File not found: {path}"
        )

    with get_connection() as connection:

        existing = connection.execute("""
            SELECT id
            FROM content
            WHERE content_type = ?
            AND file_path = ?
        """, (
            content_type,
            str(path.resolve())
        )).fetchone()

        if existing:
            content_id = existing["id"]

            connection.execute("""
                UPDATE content
                SET title = ?,
                    category = ?,
                    description = ?
                WHERE id = ?
            """, (
                title.strip(),
                category.strip(),
                description.strip(),
                content_id
            ))

        else:
            cursor = connection.execute("""
                INSERT INTO content (
                    title,
                    category,
                    content_type,
                    file_path,
                    description,
                    date_added
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                title.strip(),
                category.strip(),
                content_type,
                str(path.resolve()),
                description.strip(),
                datetime.now().isoformat(timespec="seconds")
            ))

            content_id = cursor.lastrowid

            create_student_notifications(
                connection,
                "material",
                content_id,
                "New Learning Material",
                f"{title.strip()} has been added."
            )

        connection.commit()

        return content_id




def toggle_favourite(student_id, content_id):

    with get_connection() as connection:

        existing = connection.execute("""
            SELECT id
            FROM student_favourites
            WHERE student_id = ?
            AND content_id = ?
        """, (
            student_id,
            content_id
        )).fetchone()

        if existing:
            connection.execute("""
                DELETE FROM student_favourites
                WHERE student_id = ?
                AND content_id = ?
            """, (
                student_id,
                content_id
            ))

            connection.commit()
            return False

        connection.execute("""
            INSERT INTO student_favourites (
                student_id,
                content_id,
                date_added
            )
            VALUES (?, ?, ?)
        """, (
            student_id,
            content_id,
            datetime.now().isoformat(timespec="seconds")
        ))

        connection.commit()
        return True




def get_favourites(student_id):

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT
                content.*,
                student_favourites.date_added AS favourite_date
            FROM student_favourites

            INNER JOIN content
                ON student_favourites.content_id = content.id

            WHERE student_favourites.student_id = ?

            ORDER BY student_favourites.date_added DESC
        """, (student_id,)).fetchall()

    return [dict(row) for row in rows]


def get_all_student_favourites():

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT
                student_favourites.id AS favourite_id,
                students.student_id,
                students.full_name,
                students.class_name,
                content.id AS content_id,
                content.title,
                content.category,
                content.content_type,
                content.file_path,
                student_favourites.date_added AS favourite_date

            FROM student_favourites

            INNER JOIN students
                ON student_favourites.student_id = students.student_id

            INNER JOIN content
                ON student_favourites.content_id = content.id

            ORDER BY student_favourites.date_added DESC
        """).fetchall()

    return [dict(row) for row in rows]




# =====================================
# SETTINGS
# =====================================

def save_setting(name, value):

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO settings (
                setting_name,
                setting_value
            )
            VALUES (?, ?)
            ON CONFLICT(setting_name)
            DO UPDATE SET
                setting_value = excluded.setting_value
        """, (str(name), str(value)))

        connection.commit()


def get_setting(name, default=None):

    with get_connection() as connection:
        row = connection.execute("""
            SELECT setting_value
            FROM settings
            WHERE setting_name = ?
        """, (str(name),)).fetchone()

    return default if row is None else row["setting_value"]


# =====================================
# STARTUP
# =====================================

if __name__ == "__main__":

    initialize_database()

    print("NECTA BOX PRO database upgraded successfully!")
    print("Database location:", DATABASE_FILE)
    print("Admin account exists:", admin_exists())

    print("\nADMIN ACCOUNTS:")

    for admin in get_admins():
        print(
            admin["username"],
            "|",
            admin["role"],
            "| Active:",
            admin["is_active"]
        )

    print("\nDatabase is ready.")

    # =====================================
# ANNOUNCEMENTS MANAGEMENT
# =====================================

from datetime import datetime


def create_announcement(title, message, author, status="Draft"):

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as connection:

        cursor = connection.execute("""
            INSERT INTO announcements
            (
                title,
                message,
                author,
                status,
                date_created,
                date_updated
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            title,
            message,
            author,
            status,
            now,
            now
        ))

        announcement_id = cursor.lastrowid

        if status == "Published":
            create_student_notifications(
                connection,
                "announcement",
                announcement_id,
                title,
                message
            )

        connection.commit()

        return announcement_id


def get_announcements(published_only=False):
    with get_connection() as connection:
        if published_only:
            rows = connection.execute("""
                SELECT * FROM announcements
                WHERE status = 'Published'
                ORDER BY id DESC
            """).fetchall()
        else:
            rows = connection.execute("""
                SELECT * FROM announcements
                ORDER BY id DESC
            """).fetchall()

        return [dict(row) for row in rows]


def update_announcement(
    announcement_id,
    title,
    message,
    status
):

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as connection:

        previous = connection.execute("""
            SELECT status
            FROM announcements
            WHERE id = ?
        """, (announcement_id,)).fetchone()

        connection.execute("""
            UPDATE announcements
            SET title = ?,
                message = ?,
                status = ?,
                date_updated = ?
            WHERE id = ?
        """, (
            title,
            message,
            status,
            now,
            announcement_id
        ))

        if (
            previous
            and previous["status"] != "Published"
            and status == "Published"
        ):
            create_student_notifications(
                connection,
                "announcement",
                announcement_id,
                title,
                message
            )

        connection.commit()



def delete_announcement(announcement_id):
    with get_connection() as connection:
        connection.execute("""
            DELETE FROM announcements
            WHERE id = ?
        """, (announcement_id,))

        connection.commit()

        
# =====================================
# ADMIN LOGIN SECURITY
# =====================================

def get_admin_login_security():

    with get_connection() as connection:
        row = connection.execute("""
            SELECT failed_attempts, lock_until
            FROM admin_login_security
            WHERE id = 1
        """).fetchone()

    return dict(row)


def record_admin_failed_attempt():

    import time

    with get_connection() as connection:

        row = connection.execute("""
            SELECT failed_attempts, lock_until
            FROM admin_login_security
            WHERE id = 1
        """).fetchone()

        now = time.time()

        if row["lock_until"] > now:
            return {
                "locked": True,
                "remaining": int(row["lock_until"] - now) + 1
            }

        attempts = row["failed_attempts"] + 1

        if attempts >= 3:

            lock_until = now + 120

            connection.execute("""
                UPDATE admin_login_security
                SET failed_attempts = 0,
                    lock_until = ?
                WHERE id = 1
            """, (lock_until,))

            connection.commit()

            return {
                "locked": True,
                "remaining": 120
            }

        connection.execute("""
            UPDATE admin_login_security
            SET failed_attempts = ?
            WHERE id = 1
        """, (attempts,))

        connection.commit()

        return {
            "locked": False,
            "remaining_attempts": 3 - attempts
        }


def reset_admin_login_security():

    with get_connection() as connection:
        connection.execute("""
            UPDATE admin_login_security
            SET failed_attempts = 0,
                lock_until = 0
            WHERE id = 1
        """)

        connection.commit()


def get_all_students_progress():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                s.student_id,
                s.full_name,
                s.class_name,
                s.profile_picture,
                s.date_created,
                s.is_blocked,
                s.last_login,
                s.last_seen,
                COUNT(p.content_id) AS materials_opened,
                COALESCE(SUM(p.is_read), 0) AS materials_read,
                COALESCE(SUM(p.is_completed), 0) AS materials_completed,
                (SELECT COUNT(*) FROM content) AS total_materials
            FROM students s
            LEFT JOIN student_material_progress p
                ON s.student_id = p.student_id
                AND EXISTS (SELECT 1 FROM content c WHERE c.id = p.content_id)
            GROUP BY
                s.student_id,
                s.full_name,
                s.class_name,
                s.profile_picture,
                s.date_created,
                s.is_blocked,
                s.last_login,
                s.last_seen
            ORDER BY s.full_name COLLATE NOCASE
        """).fetchall()

    return [dict(row) for row in rows]


# =====================================
# PRACTICE EXAM QUIZ SYSTEM
# =====================================

QUIZ_SUBJECTS = [
    "Mathematics",
    "English",
    "Kiswahili",
    "Physics",
    "Chemistry",
    "Biology",
    "Geography",
    "History",
    "Book Keeping",
    "Computer Science",
    "Commerce",
    "Business",
    "Islamic Morals",
    "Civics"
]


def _normalize_quiz_option(value):
    value = str(value or "").strip().upper()[:1]
    return value if value in ("A", "B", "C", "D") else ""


def add_quiz_question(
    subject,
    form_level,
    question,
    option_a,
    option_b,
    option_c,
    option_d,
    correct_option,
    explanation=""
):

    subject = str(subject or "").strip()
    question = str(question or "").strip()
    options = [
        str(option_a or "").strip(),
        str(option_b or "").strip(),
        str(option_c or "").strip(),
        str(option_d or "").strip()
    ]

    if not subject:
        raise ValueError("Subject is required.")

    try:
        form_level = int(form_level)
    except (TypeError, ValueError):
        raise ValueError("Form level must be 1, 2, 3 or 4.")

    if form_level not in (1, 2, 3, 4):
        raise ValueError("Form level must be 1, 2, 3 or 4.")

    if len(question) < 4:
        raise ValueError("Question text is too short.")

    if any(not option for option in options):
        raise ValueError("All four options (A, B, C, D) are required.")

    correct_option = _normalize_quiz_option(correct_option)
    if not correct_option:
        raise ValueError("Correct answer must be A, B, C or D.")

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO quiz_questions (
                subject,
                form_level,
                question,
                option_a,
                option_b,
                option_c,
                option_d,
                correct_option,
                explanation,
                date_added
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            subject,
            form_level,
            question,
            options[0],
            options[1],
            options[2],
            options[3],
            correct_option,
            str(explanation or "").strip(),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        question_id = cursor.lastrowid
        create_student_notifications(
            connection,
            "quiz",
            question_id,
            "New Practice Exam Question",
            f"New {subject} • Form {form_level} question added to Practice Exams."
        )

        connection.commit()

        return question_id


def get_quiz_questions(subject=None, form_level=None):

    query = "SELECT * FROM quiz_questions"
    conditions = []
    params = []

    if subject is not None:
        conditions.append("LOWER(subject) = LOWER(?)")
        params.append(str(subject).strip())

    if form_level is not None:
        conditions.append("form_level = ?")
        params.append(int(form_level))

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY id ASC"

    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def delete_quiz_question(question_id):
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM quiz_questions WHERE id = ?",
            (question_id,)
        )
        connection.commit()


def delete_quiz_questions(question_ids):

    ids = [int(qid) for qid in question_ids]

    if not ids:
        return

    with get_connection() as connection:
        connection.executemany(
            "DELETE FROM quiz_questions WHERE id = ?",
            [(qid,) for qid in ids]
        )
        connection.commit()


def get_quiz_subject_summary():
    """Return question counts grouped by subject and form."""

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                subject,
                form_level,
                COUNT(*) AS total_questions
            FROM quiz_questions
            GROUP BY subject, form_level
        """).fetchall()

    return [dict(row) for row in rows]


def save_quiz_result(
    student_id,
    subject,
    form_level,
    score,
    total
):

    student_id = str(student_id or "").strip()

    if not student_id:
        raise ValueError("Student ID is required.")

    total = int(total)
    score = int(score)
    percentage = round((score / total) * 100, 1) if total else 0.0

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO quiz_results (
                student_id,
                subject,
                form_level,
                score,
                total,
                percentage,
                date_taken
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            student_id,
            str(subject or "").strip(),
            int(form_level),
            score,
            total,
            percentage,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        connection.commit()

        return cursor.lastrowid


def get_student_quiz_results(student_id, limit=50):

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                r.*,
                COALESCE(s.full_name, r.student_id) AS full_name,
                COALESCE(s.class_name, '') AS class_name
            FROM quiz_results r
            LEFT JOIN students s
                ON s.student_id = r.student_id
            WHERE r.student_id = ?
            ORDER BY r.id DESC
            LIMIT ?
        """, (str(student_id), int(limit))).fetchall()

    return [dict(row) for row in rows]


def get_all_quiz_results(limit=300):

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                r.*,
                COALESCE(s.full_name, r.student_id) AS full_name,
                COALESCE(s.class_name, '') AS class_name
            FROM quiz_results r
            LEFT JOIN students s
                ON s.student_id = r.student_id
            ORDER BY r.id DESC
            LIMIT ?
        """, (int(limit),)).fetchall()

    return [dict(row) for row in rows]


def get_student_quiz_stats(student_id):

    with get_connection() as connection:
        row = connection.execute("""
            SELECT
                COUNT(*) AS attempts,
                COALESCE(SUM(score), 0) AS total_score,
                COALESCE(SUM(total), 0) AS total_questions,
                COALESCE(ROUND(AVG(percentage), 1), 0) AS average_percentage,
                COALESCE(MAX(percentage), 0) AS best_percentage
            FROM quiz_results
            WHERE student_id = ?
        """, (str(student_id),)).fetchone()

    return dict(row) if row else {
        "attempts": 0,
        "total_score": 0,
        "total_questions": 0,
        "average_percentage": 0,
        "best_percentage": 0
    }
