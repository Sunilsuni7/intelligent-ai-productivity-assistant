import sqlite3
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import DATABASE_URL

# Project root directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Database file (legacy/default SQLite path preserved for existing modules & tests)
DB_PATH = BASE_DIR / "productivity.db"


def _create_sqlalchemy_engine(db_url: str = DATABASE_URL):
    if db_url.startswith("sqlite"):
        return create_engine(
            db_url,
            connect_args={"check_same_thread": False},
            future=True,
        )
    return create_engine(db_url, pool_pre_ping=True, future=True)


engine = _create_sqlalchemy_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency yielding a SQLAlchemy ORM session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_orm_db():
    """Create all ORM-managed tables if they do not exist."""
    from app.models.orm import Base
    Base.metadata.create_all(bind=engine)


def get_connection():
    """Create and return a SQLite database connection (preserved for legacy callers)."""
    connection = sqlite3.connect(DB_PATH, timeout=15.0)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():
    """Create all required database tables."""

    connection = get_connection()
    cursor = connection.cursor()

    # Tasks table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT DEFAULT 'default',
            title TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'pending',
            priority TEXT DEFAULT 'medium',
            due_date TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        )
    """)

    # Reminders table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT DEFAULT 'default',
            title TEXT NOT NULL,
            reminder_date TEXT NOT NULL,
            reminder_time TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Chat history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_message TEXT NOT NULL,
            assistant_response TEXT NOT NULL,
            session_id TEXT DEFAULT 'default',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Documents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL UNIQUE,
            file_type TEXT NOT NULL,
            file_hash TEXT NOT NULL,
            file_size INTEGER,
            indexed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'INDEXED'
        )
    """)

    # Document Chunks table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS document_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL,
            chunk_index INTEGER NOT NULL,
            text TEXT NOT NULL,
            page_number INTEGER,
            section TEXT,
            FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
        )
    """)

    # Memories table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT DEFAULT 'default',
            content TEXT NOT NULL,
            category TEXT,
            source TEXT DEFAULT 'explicit',
            importance TEXT DEFAULT 'medium',
            confidence REAL DEFAULT 1.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_used_at TIMESTAMP,
            active INTEGER DEFAULT 1
        )
    """)

    # Phase 15: Planning Tables
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT DEFAULT 'default',
            title TEXT NOT NULL,
            description TEXT,
            target_date TEXT,
            priority TEXT DEFAULT 'medium',
            status TEXT DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS project_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT DEFAULT 'default',
            goal_id INTEGER,
            title TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (goal_id) REFERENCES goals(id) ON DELETE SET NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS milestones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT DEFAULT 'default',
            plan_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            order_index INTEGER DEFAULT 0,
            target_date TEXT,
            status TEXT DEFAULT 'pending',
            FOREIGN KEY (plan_id) REFERENCES project_plans(id) ON DELETE CASCADE
        )
    """)

    # We create plan_tasks to manage complex tasks linked to milestones, but it integrates smoothly with general tasks if needed
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS plan_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT DEFAULT 'default',
            milestone_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            priority TEXT DEFAULT 'medium',
            estimated_minutes INTEGER DEFAULT 60,
            due_date TEXT,
            status TEXT DEFAULT 'pending',
            order_index INTEGER DEFAULT 0,
            completed_at TIMESTAMP,
            FOREIGN KEY (milestone_id) REFERENCES milestones(id) ON DELETE CASCADE
        )
    """)

    # Audit Logs
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME,
            session_id TEXT,
            action TEXT,
            tool_name TEXT,
            risk_level TEXT,
            result TEXT,
            reason TEXT,
            arguments TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS task_dependencies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            depends_on_task_id INTEGER NOT NULL,
            dependency_type TEXT DEFAULT 'blocks',
            FOREIGN KEY (task_id) REFERENCES plan_tasks(id) ON DELETE CASCADE,
            FOREIGN KEY (depends_on_task_id) REFERENCES plan_tasks(id) ON DELETE CASCADE
        )
    """)

    connection.commit()

    # Non-destructive schema additions for existing SQLite databases
    for alter_sql in [
        "ALTER TABLE tasks ADD COLUMN category TEXT DEFAULT 'General'",
        "ALTER TABLE documents ADD COLUMN session_id TEXT DEFAULT 'default'",
        "ALTER TABLE documents ADD COLUMN summary TEXT",
        "ALTER TABLE users ADD COLUMN updated_at TIMESTAMP",
        "ALTER TABLE chat_history ADD COLUMN user_id INTEGER",
        "ALTER TABLE tasks ADD COLUMN user_id INTEGER",
        "ALTER TABLE reminders ADD COLUMN user_id INTEGER",
        "ALTER TABLE documents ADD COLUMN user_id INTEGER",
        "ALTER TABLE memories ADD COLUMN user_id INTEGER",
        "ALTER TABLE tool_activity ADD COLUMN user_id INTEGER",
        "ALTER TABLE audit_logs ADD COLUMN user_id INTEGER",
        "ALTER TABLE tasks ADD COLUMN due_time TEXT",
        "ALTER TABLE reminders ADD COLUMN recurrence TEXT DEFAULT 'none'",
        "ALTER TABLE reminders ADD COLUMN recurrence_interval_days INTEGER",
        "ALTER TABLE documents ADD COLUMN stored_filename TEXT",
        "ALTER TABLE documents ADD COLUMN key_points TEXT",
        "ALTER TABLE notifications ADD COLUMN desktop_delivered INTEGER DEFAULT 0",
    ]:
        try:
            cursor.execute(alter_sql)
        except sqlite3.OperationalError:
            pass

    connection.commit()
    connection.close()
    init_orm_db()

if __name__ == "__main__":
    create_tables()
    print("Database and tables created successfully!")



