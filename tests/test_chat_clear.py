import unittest

from database import init_db, get_db_connection, clear_chat_history


class ChatClearTests(unittest.TestCase):
    def test_clear_chat_history_removes_user_messages(self):
        init_db()
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM chat_history WHERE user_id = 999")
        cur.execute(
            "INSERT INTO chat_history (user_id, sender, message) VALUES (?, ?, ?)",
            (999, 'user', 'hello'),
        )
        cur.execute(
            "INSERT INTO chat_history (user_id, sender, message) VALUES (?, ?, ?)",
            (999, 'ai', 'hi'),
        )
        conn.commit()
        conn.close()

        clear_chat_history(999)

        conn = get_db_connection()
        cur = conn.cursor()
        remaining = cur.execute(
            "SELECT COUNT(*) FROM chat_history WHERE user_id = 999"
        ).fetchone()[0]
        conn.close()

        self.assertEqual(remaining, 0)


if __name__ == '__main__':
    unittest.main()
