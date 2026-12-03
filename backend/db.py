import os
import bcrypt
import pymysql
from pymysql.cursors import DictCursor
from config import Config


def _connect_params(include_db=True):
    params = {
        "user": Config.MYSQL_USER,
        "password": Config.MYSQL_PASSWORD,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
    }
    if Config.MYSQL_UNIX_SOCKET:
        params["unix_socket"] = Config.MYSQL_UNIX_SOCKET
    else:
        params["host"] = Config.MYSQL_HOST
        params["port"] = Config.MYSQL_PORT
    if include_db:
        params["database"] = Config.MYSQL_DB
    return params


def get_connection():
    """Return a PyMySQL connection to the configured database."""
    return pymysql.connect(**_connect_params(include_db=True))


def _ensure_column(cur, table_name, column_name, column_def):
    cur.execute(
        """
        SELECT COUNT(*) AS cnt
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
        """,
        (Config.MYSQL_DB, table_name, column_name),
    )
    if cur.fetchone()["cnt"] == 0:
        cur.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")


def init_database():
    """Create schema if needed, apply safe column upgrades, and ensure default users exist."""
    schema_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "database",
        "schema.sql",
    )
    with open(schema_path, "r", encoding="utf-8") as f:
        sql_text = f.read()

    try:
        conn = pymysql.connect(**_connect_params(include_db=False))
    except pymysql.err.OperationalError as exc:
        if exc.args and exc.args[0] == 1698:
            raise RuntimeError(
                "MySQL denied root@localhost (Ubuntu auth_socket). "
                "Run ./start.sh for automatic local MySQL setup, or set MYSQL_USER / MYSQL_PASSWORD "
                "for a MySQL user with password authentication."
            ) from exc
        raise
    try:
        with conn.cursor() as cur:
            statements = []
            buffer = []
            for line in sql_text.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("--"):
                    continue
                buffer.append(line)
                if stripped.endswith(";"):
                    statements.append("\n".join(buffer))
                    buffer = []
            for stmt in statements:
                cur.execute(stmt)
        conn.commit()
    finally:
        conn.close()

    # Ensure new columns exist if upgrading an older database instance
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            _ensure_column(cur, "ta_bills", "teacher_id", "INT NULL")
            _ensure_column(cur, "ta_bills", "employee_id", "VARCHAR(60) NOT NULL DEFAULT ''")
            _ensure_column(cur, "ta_bills", "department", "VARCHAR(150) NOT NULL DEFAULT ''")
            _ensure_column(
                cur,
                "ta_bills",
                "institution_name",
                "VARCHAR(255) NOT NULL DEFAULT 'Government Polytechnic College, Kodumbu, Palakkad, Kerala, India'",
            )
            _ensure_column(cur, "ta_bills", "approved_rate_per_km", "DECIMAL(10, 2) NOT NULL DEFAULT 0.00")
            _ensure_column(cur, "ta_bills", "other_allowances", "DECIMAL(12, 2) NOT NULL DEFAULT 0.00")
            _ensure_column(cur, "ta_bills", "deductions", "DECIMAL(12, 2) NOT NULL DEFAULT 0.00")
            _ensure_column(cur, "ta_bills", "final_payable_amount", "DECIMAL(12, 2) NOT NULL DEFAULT 0.00")
            _ensure_column(cur, "ta_bills", "bill_date", "DATE NULL")
        conn.commit()
    finally:
        conn.close()

    ensure_default_users()


def ensure_default_users():
    """Ensure default admin and open teacher portal user exist."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE role = 'admin' LIMIT 1")
            if not cur.fetchone():
                pw_hash = bcrypt.hashpw(b"Admin@123", bcrypt.gensalt()).decode("utf-8")
                cur.execute(
                    """
                    INSERT INTO users (username, email, password_hash, full_name, role, is_active)
                    VALUES (%s, %s, %s, %s, 'admin', 1)
                    """,
                    ("admin", "admin@sitttrkerala.ac.in", pw_hash, "Joint Director / Admin"),
                )

            cur.execute("SELECT id FROM users WHERE username = 'teacher_portal' LIMIT 1")
            if not cur.fetchone():
                pw_hash = bcrypt.hashpw(b"TeacherPortal#DisabledLogin", bcrypt.gensalt()).decode("utf-8")
                cur.execute(
                    """
                    INSERT INTO users (username, email, password_hash, full_name, role, is_active)
                    VALUES (%s, %s, %s, %s, 'teacher', 1)
                    """,
                    ("teacher_portal", "teacher@gptcpalakkad.ac.in", pw_hash, "Teacher / Faculty Portal"),
                )
        conn.commit()
    finally:
        conn.close()


def get_default_teacher_user():
    """Return the open teacher portal user record from MySQL."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, full_name, role, email FROM users WHERE username = 'teacher_portal' LIMIT 1"
            )
            row = cur.fetchone()
            if not row:
                cur.execute(
                    "SELECT id, username, full_name, role, email FROM users WHERE role = 'teacher' ORDER BY id ASC LIMIT 1"
                )
                row = cur.fetchone()
            return row
    finally:
        conn.close()
