
import sqlite3
import uuid
import re
from pathlib import Path
from contextlib import contextmanager
from collections import Counter


class MemoryStore:
    def __init__(self, db_path: str = "database/ultron_memory.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_session
                ON messages(session_id, id)
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    session_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL DEFAULT 'New conversation',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    title_locked INTEGER NOT NULL DEFAULT 0
                )
            """)

            # Migrate existing databases safely.
            columns = {
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(conversations)"
                ).fetchall()
            }

            if "title_locked" not in columns:
                conn.execute("""
                    ALTER TABLE conversations
                    ADD COLUMN title_locked INTEGER NOT NULL DEFAULT 0
                """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS approved_apps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    executable_path TEXT NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            old_sessions = conn.execute("""
                SELECT session_id
                FROM messages
                GROUP BY session_id
            """).fetchall()

            for item in old_sessions:
                session_id = item["session_id"]

                first_user = conn.execute("""
                    SELECT content FROM messages
                    WHERE session_id = ? AND role = 'user'
                    ORDER BY id ASC LIMIT 1
                """, (session_id,)).fetchone()

                title = (
                    self._build_context_title([first_user["content"]])
                    if first_user and first_user["content"]
                    else "Previous conversation"
                )

                conn.execute("""
                    INSERT OR IGNORE INTO conversations(session_id, title)
                    VALUES (?, ?)
                """, (session_id, title))

            conn.execute("""
                INSERT OR IGNORE INTO conversations(session_id, title)
                VALUES ('default', 'Previous conversation')
            """)

    # -------------------------------------------------
    # CONTEXTUAL TITLE GENERATION
    # -------------------------------------------------

    @staticmethod
    def _build_context_title(user_messages):
        stop_words = {
            "the", "and", "that", "this", "what", "when", "where",
            "which", "with", "from", "have", "your", "about", "tell",
            "please", "could", "would", "should", "does", "will",
            "into", "then", "there", "their", "them", "they", "just",
            "like", "know", "remember", "can", "you", "for", "are",
            "was", "were", "has", "had", "how", "why", "who", "its",
            "not", "but", "all", "any", "our", "out", "get", "make",
            "want", "need", "use", "using", "help", "give", "create",
            "ultron", "please"
        }

        combined = " ".join(
            str(message)[:1000] for message in user_messages
        )

        words = re.findall(r"[A-Za-z0-9+#.-]{2,}", combined.lower())

        useful = [
            word for word in words
            if word not in stop_words and len(word) > 2
        ]

        if not useful:
            return "New conversation"

        counts = Counter(useful)

        ranked = sorted(
            counts,
            key=lambda word: (counts[word], len(word)),
            reverse=True
        )

        selected = set(ranked[:6])
        ordered = []

        for word in useful:
            if word in selected and word not in ordered:
                ordered.append(word)

        title = " ".join(word.capitalize() for word in ordered[:6])
        return title[:75] or "New conversation"

    # -------------------------------------------------
    # PERSONAL MEMORY
    # -------------------------------------------------

    def add_memory(self, content: str, category: str = "general"):
        content = content.strip()
        category = category.strip() or "general"

        if not content:
            raise ValueError("Memory content cannot be empty.")

        with self._connect() as conn:
            cursor = conn.execute("""
                INSERT INTO memories(content, category)
                VALUES (?, ?)
            """, (content, category))
            return cursor.lastrowid

    def list_memories(self, limit: int = 100):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM memories
                ORDER BY id DESC LIMIT ?
            """, (max(1, min(limit, 500)),)).fetchall()
            return [dict(row) for row in rows]

    def search_memories(self, query: str, limit: int = 8):
        query = query.strip()
        if not query:
            return []

        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM memories
                WHERE content LIKE ? OR category LIKE ?
                ORDER BY id DESC LIMIT ?
            """, (
                f"%{query}%",
                f"%{query}%",
                max(1, min(limit, 100))
            )).fetchall()
            return [dict(row) for row in rows]

    def delete_memory(self, memory_id: int):
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM memories WHERE id = ?", (memory_id,)
            )
            return cursor.rowcount > 0

    # -------------------------------------------------
    # CONVERSATIONS
    # -------------------------------------------------

    def create_conversation(self, title: str = "New conversation"):
        session_id = uuid.uuid4().hex
        title = title.strip()[:100] or "New conversation"

        with self._connect() as conn:
            conn.execute("""
                INSERT INTO conversations(session_id, title)
                VALUES (?, ?)
            """, (session_id, title))

        return {
            "session_id": session_id,
            "title": title
        }

    def list_conversations(self, limit: int = 100):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT c.session_id, c.title, c.created_at, c.updated_at,
                       COUNT(m.id) AS message_count
                FROM conversations c
                LEFT JOIN messages m ON m.session_id = c.session_id
                GROUP BY c.session_id
                ORDER BY c.updated_at DESC
                LIMIT ?
            """, (max(1, min(limit, 500)),)).fetchall()
            return [dict(row) for row in rows]

    def get_conversation(self, session_id: str):
        with self._connect() as conn:
            row = conn.execute("""
                SELECT * FROM conversations WHERE session_id = ?
            """, (session_id,)).fetchone()
            return dict(row) if row else None

    def rename_conversation(self, session_id: str, title: str):
        title = title.strip()[:100]

        if not title:
            raise ValueError("Conversation title cannot be empty.")

        with self._connect() as conn:
            cursor = conn.execute("""
                UPDATE conversations
                SET title = ?,
                    title_locked = 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE session_id = ?
            """, (title, session_id))
            return cursor.rowcount > 0

    def delete_conversation(self, session_id: str):
        if session_id == "default":
            raise ValueError(
                "The original default conversation cannot be deleted. "
                "You can clear its messages instead."
            )

        with self._connect() as conn:
            conn.execute(
                "DELETE FROM messages WHERE session_id = ?", (session_id,)
            )
            cursor = conn.execute(
                "DELETE FROM conversations WHERE session_id = ?", (session_id,)
            )
            return cursor.rowcount > 0

    # -------------------------------------------------
    # CONVERSATION MESSAGES
    # -------------------------------------------------

    def add_message(self, session_id: str, role: str, content: str):
        if role not in ("user", "assistant", "system"):
            raise ValueError("Invalid message role.")

        content = str(content).strip()

        if not content:
            return None

        with self._connect() as conn:
            conn.execute("""
                INSERT OR IGNORE INTO conversations(session_id, title)
                VALUES (?, 'New conversation')
            """, (session_id,))

            conn.execute("""
                INSERT INTO messages(session_id, role, content)
                VALUES (?, ?, ?)
            """, (session_id, role, content))

            if role == "user":
                conversation = conn.execute("""
                    SELECT title, title_locked
                    FROM conversations
                    WHERE session_id = ?
                """, (session_id,)).fetchone()

                if conversation and not conversation["title_locked"]:
                    recent_messages = conn.execute("""
                        SELECT content
                        FROM messages
                        WHERE session_id = ? AND role = 'user'
                        ORDER BY id DESC LIMIT 8
                    """, (session_id,)).fetchall()

                    messages = [
                        row["content"]
                        for row in reversed(recent_messages)
                    ]

                    title = self._build_context_title(messages)

                    conn.execute("""
                        UPDATE conversations
                        SET title = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE session_id = ?
                    """, (title, session_id))
            else:
                conn.execute("""
                    UPDATE conversations
                    SET updated_at = CURRENT_TIMESTAMP
                    WHERE session_id = ?
                """, (session_id,))

    def get_history(self, session_id: str, limit: int = 12):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT role, content, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY id DESC LIMIT ?
            """, (session_id, max(1, min(limit, 500)))).fetchall()

            return [dict(row) for row in reversed(rows)]

    def clear_history(self, session_id: str):
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM messages WHERE session_id = ?", (session_id,)
            )
            conn.execute("""
                UPDATE conversations
                SET title = 'New conversation',
                    title_locked = 0,
                    updated_at = CURRENT_TIMESTAMP
                WHERE session_id = ?
            """, (session_id,))
            return cursor.rowcount

    def search_old_messages(
        self, query: str, exclude_session: str = None, limit: int = 5
    ):
        words = re.findall(r"[A-Za-z0-9_'-]{3,}", query.lower())

        stop_words = {
            "the", "and", "that", "this", "what", "when", "where",
            "which", "with", "from", "have", "your", "about", "tell",
            "please", "could", "would", "should", "does", "will",
            "into", "then", "there", "their", "them", "they", "just",
            "like", "know", "remember", "ultron"
        }

        words = list(dict.fromkeys(
            word for word in words if word not in stop_words
        ))[:8]

        if not words:
            return []

        conditions = " OR ".join(["m.content LIKE ?" for _ in words])
        params = [f"%{word}%" for word in words]

        sql = f"""
            SELECT m.session_id, m.role, m.content, m.created_at, c.title
            FROM messages m
            LEFT JOIN conversations c ON c.session_id = m.session_id
            WHERE ({conditions})
        """

        if exclude_session:
            sql += " AND m.session_id != ?"
            params.append(exclude_session)

        sql += " ORDER BY m.id DESC LIMIT ?"
        params.append(max(1, min(limit, 10)))

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(row) for row in rows]

    # -------------------------------------------------
    # APPROVED APPLICATIONS
    # -------------------------------------------------

    def list_approved_apps(self):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM approved_apps ORDER BY name COLLATE NOCASE
            """).fetchall()
            return [dict(row) for row in rows]

    def add_approved_app(self, name: str, executable_path: str):
        name = name.strip()[:80]
        executable_path = str(Path(executable_path).expanduser().resolve())

        if not name:
            raise ValueError("Application name is required.")

        with self._connect() as conn:
            cursor = conn.execute("""
                INSERT INTO approved_apps(name, executable_path)
                VALUES (?, ?)
            """, (name, executable_path))
            return cursor.lastrowid

    def get_approved_app(self, app_id: int):
        with self._connect() as conn:
            row = conn.execute("""
                SELECT * FROM approved_apps WHERE id = ?
            """, (app_id,)).fetchone()
            return dict(row) if row else None

    def remove_approved_app(self, app_id: int):
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM approved_apps WHERE id = ?", (app_id,)
            )
            return cursor.rowcount > 0
