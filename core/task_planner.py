
import sqlite3
from pathlib import Path
from contextlib import contextmanager


class TaskPlanner:

    def __init__(self, db_path: str = "database/ultron_tasks.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row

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
                CREATE TABLE IF NOT EXISTS plans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    goal TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS steps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_id INTEGER NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (plan_id) REFERENCES plans(id)
                )
            """)

    def create_plan(self, goal: str, steps: list):
        goal = goal.strip()

        if not goal:
            raise ValueError("Plan goal cannot be empty.")

        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO plans (goal) VALUES (?)",
                (goal,)
            )

            plan_id = cursor.lastrowid

            for step in steps:
                if isinstance(step, dict):
                    description = (
                        step.get("title")
                        or step.get("description")
                        or ""
                    )
                else:
                    description = str(step)

                description = description.strip()

                if description:
                    conn.execute(
                        """
                        INSERT INTO steps (plan_id, description)
                        VALUES (?, ?)
                        """,
                        (plan_id, description)
                    )

            return plan_id

    def list_plans(self):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM plans
                ORDER BY id DESC
            """).fetchall()

            return [dict(row) for row in rows]

    def get_plan(self, plan_id: int):
        with self._connect() as conn:
            plan = conn.execute(
                "SELECT * FROM plans WHERE id = ?",
                (plan_id,)
            ).fetchone()

            if plan is None:
                return None

            steps = conn.execute(
                """
                SELECT * FROM steps
                WHERE plan_id = ?
                ORDER BY id ASC
                """,
                (plan_id,)
            ).fetchall()

            result = dict(plan)
            result["steps"] = [dict(step) for step in steps]

            return result

    def update_step(self, step_id: int, status: str):
        allowed_statuses = {
            "pending",
            "in_progress",
            "completed",
            "cancelled"
        }

        if status not in allowed_statuses:
            raise ValueError(
                "Invalid status. Allowed: pending, in_progress, completed, cancelled"
            )

        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE steps
                SET status = ?
                WHERE id = ?
                """,
                (status, step_id)
            )

            return cursor.rowcount > 0

    def delete_plan(self, plan_id: int):
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM steps WHERE plan_id = ?",
                (plan_id,)
            )

            cursor = conn.execute(
                "DELETE FROM plans WHERE id = ?",
                (plan_id,)
            )

            return cursor.rowcount > 0
