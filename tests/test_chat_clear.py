import unittest
from io import BytesIO
import secrets
from unittest.mock import patch

from database import init_db, get_db_connection, clear_chat_history
from app import app


class ChatClearTests(unittest.TestCase):
    def test_guest_can_open_dashboard_and_chat_without_signing_in(self):
        client = app.test_client()

        home_response = client.get('/')
        dashboard_response = client.get('/dashboard')
        chat_response = client.get('/chat')
        admin_response = client.get('/admin')

        self.assertEqual(home_response.status_code, 200)
        self.assertIn(b'Continue as Guest', home_response.data)
        self.assertIn(b'Login', home_response.data)
        self.assertIn(b'Register', home_response.data)
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertIn(b'Using the helpdesk as Guest', dashboard_response.data)
        self.assertEqual(chat_response.status_code, 200)
        self.assertIn(b'No messages yet', chat_response.data)
        self.assertEqual(admin_response.status_code, 302)
        self.assertEqual(admin_response.headers['Location'], '/login')

    def test_student_can_register_and_log_in(self):
        client = app.test_client()
        username = 'test_student_' + secrets.token_hex(4)
        email = username + '@example.test'

        registration = client.post('/register', data={
            'username': username,
            'email': email,
            'password': 'test-password'
        })
        login = client.post('/login', data={
            'username': username,
            'password': 'test-password'
        }, follow_redirects=True)

        self.assertEqual(registration.status_code, 302)
        self.assertEqual(registration.headers['Location'], '/login')
        self.assertEqual(login.status_code, 200)
        self.assertIn(('Using the helpdesk as ' + username).encode(), login.data)

        with client.session_transaction() as user_session:
            user_id = user_session['user_id']

        conn = get_db_connection()
        conn.execute('DELETE FROM chat_history WHERE user_id = ?', (user_id,))
        conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        conn.close()

    def test_guest_chat_endpoint_does_not_require_login(self):
        client = app.test_client()

        response = client.post('/send_message', json={'message': ''})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()['code'], 'empty_query')

    def test_delete_chat_history_only_deletes_the_current_users_chats(self):
        user_id = -secrets.randbelow(10**8) - 1
        other_user_id = user_id - 1
        conn = get_db_connection()
        conn.execute('DELETE FROM chat_history WHERE user_id IN (?, ?)', (user_id, other_user_id))
        conn.executemany(
            'INSERT INTO chat_history (user_id, sender, message) VALUES (?, ?, ?)',
            [
                (user_id, 'user', 'my question'),
                (other_user_id, 'user', 'another user question')
            ]
        )
        conn.commit()
        conn.close()

        client = app.test_client()
        with client.session_transaction() as user_session:
            user_session['user_id'] = user_id
            user_session['username'] = 'Guest'
            user_session['is_admin'] = False

        response = client.post('/clear_chat_history')

        conn = get_db_connection()
        my_count = conn.execute(
            'SELECT COUNT(*) FROM chat_history WHERE user_id = ?', (user_id,)
        ).fetchone()[0]
        other_count = conn.execute(
            'SELECT COUNT(*) FROM chat_history WHERE user_id = ?', (other_user_id,)
        ).fetchone()[0]
        conn.execute('DELETE FROM chat_history WHERE user_id = ?', (other_user_id,))
        conn.commit()
        conn.close()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(my_count, 0)
        self.assertEqual(other_count, 1)

    @patch('app.get_campus_media', return_value=None)
    @patch('app.get_ai_response', return_value='This is a test response.')
    def test_guest_chat_history_is_kept_for_the_browser_session(self, _response, _media):
        client = app.test_client()

        response = client.post('/send_message', json={'message': 'Test question'})
        history = client.get('/chat')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['response'], 'This is a test response.')
        self.assertIn(b'Test question', history.data)
        self.assertIn(b'This is a test response.', history.data)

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

    def test_empty_chat_query_returns_guidance(self):
        client = app.test_client()
        with client.session_transaction() as user_session:
            user_session['user_id'] = 999
            user_session['username'] = 'test'

        response = client.post('/send_message', json={'message': '   '})

        self.assertEqual(response.status_code, 400)
        data = response.get_json()
        self.assertEqual(data['code'], 'empty_query')
        self.assertIn('enter a question', data['message'].lower())

    def test_malformed_chat_request_returns_guidance(self):
        client = app.test_client()
        with client.session_transaction() as user_session:
            user_session['user_id'] = 999
            user_session['username'] = 'test'

        response = client.post(
            '/send_message',
            data='not-json',
            content_type='text/plain'
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()['code'], 'invalid_request')

    def test_unsupported_document_format_returns_notification(self):
        client = app.test_client()
        with client.session_transaction() as user_session:
            user_session['user_id'] = 999
            user_session['username'] = 'test'

        response = client.post(
            '/upload_document',
            data={'document': (BytesIO(b'not text'), 'document.pdf')},
            content_type='multipart/form-data'
        )

        self.assertEqual(response.status_code, 415)
        data = response.get_json()
        self.assertEqual(data['code'], 'unsupported_document')
        self.assertIn('unsupported document format', data['message'].lower())


if __name__ == '__main__':
    unittest.main()
