import os
from pathlib import Path
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from unittest.mock import Mock, patch
from uuid import uuid4

DOCS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DOCS))

from fingerprint_reader import ZkFingerReader
from mailer import Delivery, deliver_attendance_email


class OperationUnitTests(unittest.TestCase):
    def test_offline_delivery_does_not_contact_smtp(self):
        with patch.dict(os.environ, {'ZENKAY_OFFLINE_PROFILE': 'java', 'ZENKAY_SMTP_ENABLED': '1'}):
            with patch('mailer.smtplib.SMTP') as smtp, patch('mailer.smtplib.SMTP_SSL') as smtp_ssl:
                result = deliver_attendance_email('tutor@example.test', 'Alumna ficticia', 'entrada',
                                                  datetime.now(timezone.utc))
                self.assertEqual(result, Delivery('pending', 'smtp_paused'))
                smtp.assert_not_called()
                smtp_ssl.assert_not_called()

    def test_uses_dedicated_senders_and_the_original_timestamp(self):
        values = {'SMTP_ENTRADA_USER': 'entrada@example.test', 'SMTP_ENTRADA_PASSWORD': 'password-entrada',
                  'SMTP_SALIDA_USER': 'salida@example.test', 'SMTP_SALIDA_PASSWORD': 'password-salida'}
        with (
            patch.dict(os.environ, values, clear=True),
            patch('mailer.ssl.create_default_context') as tls,
            patch('mailer.smtplib.SMTP') as smtp,
        ):
            timestamp = datetime(2026, 12, 15, 7, 15, tzinfo=timezone.utc)
            for kind in ('entrada', 'salida'):
                outcome = deliver_attendance_email('tutor@example.test', 'Alumno ficticio', kind, timestamp, kind)
                self.assertEqual(outcome.status, 'sent')
                smtp.return_value.starttls.assert_called_with(context=tls.return_value)
                smtp.return_value.login.assert_called_with(f'{kind}@example.test', f'password-{kind}')
                args, kwargs = smtp.return_value.send_message.call_args
                self.assertEqual(kwargs['from_addr'], f'{kind}@example.test')
                self.assertIn('15/12/2026 a las 07:15', args[0].get_payload(0).get_payload(decode=True).decode())

    def test_reader_reports_disconnection_and_reopens(self):
        sdk = Mock()
        sdk.GetDeviceCount.side_effect = [1, 0, 1]
        reader = ZkFingerReader(lambda: sdk, 0)
        self.assertTrue(reader.connect())
        self.assertFalse(reader.connected())
        sdk.CloseDevice.assert_called_once()
        self.assertTrue(reader.connect())
        self.assertEqual(sdk.OpenDevice.call_count, 2)


@unittest.skipUnless(os.environ.get('ZENKAY_TEST_DATABASE_URL'), 'Requiere PostgreSQL exclusivo para pruebas')
class LocalOperationIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        from psycopg import sql
        from psycopg.conninfo import make_conninfo
        from werkzeug.security import generate_password_hash

        cls.base_dsn = os.environ['ZENKAY_TEST_DATABASE_URL']
        cls.schema = 'local_ops_' + uuid4().hex
        cls.school = 'escuela-ficticia'
        with psycopg.connect(cls.base_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(cls.schema)))
        cls.addClassCleanup(cls.drop_schema)
        cls.dsn = make_conninfo(cls.base_dsn, options=f'-c search_path={cls.schema}')
        env = patch.dict(os.environ, {'DATABASE_URL': cls.dsn, 'SCHOOL_ID': cls.school, 'ZENKAY_LOCAL_AUTH': '1'})
        env.start()
        cls.addClassCleanup(env.stop)
        with psycopg.connect(cls.dsn, autocommit=True) as connection:
            connection.execute((DOCS / 'schema_postgres.sql').read_text(encoding='utf8'))
            connection.execute((DOCS / 'ACTUALIZAR_OPERACION_LOCAL.sql').read_text(encoding='utf8'))
            connection.execute("INSERT INTO users(uid,school_id,role) VALUES ('staff-fixture',%s,'staff')", (cls.school,))
            connection.execute("INSERT INTO local_accounts VALUES ('staff-fixture','operador',%s)",
                               (generate_password_hash('clave-ficticia-1234', method='scrypt:32768:8:3'),))
            connection.execute("INSERT INTO students(id,school_id,nombre,correo_tutor) VALUES ('uno',%s,'Alumno ficticio','tutor@example.test')", (cls.school,))

        from postgres_api import app
        cls.app = app

    @classmethod
    def drop_schema(cls):
        import psycopg
        from psycopg import sql
        with psycopg.connect(cls.base_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(cls.schema)))

    def test_offline_mode_uses_loopback_and_does_not_claim_mail(self):
        import pg_store as store
        from email_queue import send_next

        with patch.dict(os.environ, {'ZENKAY_OFFLINE_PROFILE': 'java'}):
            with store.connection() as db:
                self.assertEqual(db.execute('SELECT 1 AS ok').fetchone()['ok'], 1)
            for dsn in ('postgresql://tester@example.test/zenkay',
                        'host=127.0.0.1 hostaddr=192.0.2.1 dbname=zenkay user=tester'):
                with patch.dict(os.environ, {'DATABASE_URL': dsn}), patch('pg_store.psycopg.connect') as connect:
                    with self.assertRaises(ValueError):
                        store.connection()
                    connect.assert_not_called()
            with patch('email_queue.claim_due') as claim:
                self.assertFalse(send_next())
                claim.assert_not_called()

    def test_student_import_rejects_partial_batches_and_serializes_retries(self):
        import pg_store as store
        from werkzeug.security import generate_password_hash

        origin = {'Origin': 'http://127.0.0.1:9002'}
        credentials = {'username': 'admin-import', 'password': 'clave-ficticia-import'}
        with store.transaction() as db:
            db.execute("INSERT INTO users(uid,school_id,role) VALUES ('admin-import',%s,'admin')", (self.school,))
            db.execute("INSERT INTO local_accounts VALUES ('admin-import','admin-import',%s)",
                       (generate_password_hash(credentials['password'], method='scrypt:32768:8:3'),))

        student = {'nombre': 'Alumna ficticia', 'matricula': 'IMPORT-01'}
        with self.app.test_client() as web:
            self.assertEqual(web.post('/api/local-session', json=credentials, headers=origin).status_code, 200)
            for path in ('/api/students/import', '/api/attendance', '/api/attendance/batch'):
                self.assertEqual(web.post(path, json=['objeto requerido'], headers=origin).status_code, 400)
            response = web.post('/api/attendance', json={
                'studentId': 'uno', 'type': 'entrada', 'timestamp': 123,
            }, headers=origin)
            self.assertEqual(response.status_code, 400)
            response = web.post('/api/students/import', json={
                'students': [student, {'nombre': '  ', 'matricula': 'IMPORT-INVALID'}],
            }, headers=origin)
            self.assertEqual(response.status_code, 400)
        self.assertFalse(any(row['matricula'] == 'IMPORT-01' for row in store.all_students()))

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(store.import_students, ([student], [{**student, 'matricula': ' import-01 '}])))
        self.assertCountEqual(results, [{'added': 1, 'skipped': 0}, {'added': 0, 'skipped': 1}])

    def test_local_login_attendance_and_mail_retry(self):
        import pg_store as store
        from email_queue import send_next

        origin = {'Origin': 'http://127.0.0.1:9002'}
        credentials = {'username': 'operador', 'password': 'clave-ficticia-1234'}
        with self.app.test_client() as web:
            self.assertEqual(web.get('/api/me').status_code, 401)
            self.assertEqual(web.post('/api/local-session', json=credentials).status_code, 403)
            login = web.post('/api/local-session', json=credentials, headers=origin)
            self.assertEqual(login.status_code, 200)
            self.assertIn('HttpOnly', login.headers['Set-Cookie'])
            self.assertEqual(web.get('/api/me').json['role'], 'staff')
            self.assertEqual(web.post('/api/attendance', json={'studentId': 'uno', 'type': 'entrada'}).status_code, 401)
            result = web.post('/api/attendance', json={'studentId': 'uno', 'type': 'entrada'}, headers=origin)
            self.assertEqual(result.status_code, 201)
            movement = result.json['attendance']['id']
            self.assertEqual(web.delete('/api/local-session', headers=origin).status_code, 200)
            self.assertEqual(web.get('/api/me').status_code, 401)

        with patch('email_queue.deliver_attendance_email', return_value=Delivery('pending', 'smtp_connection')):
            self.assertTrue(send_next())
        with store.transaction() as connection:
            row = connection.execute('SELECT status,last_error,attempts FROM email_outbox WHERE id=%s', (movement,)).fetchone()
            self.assertEqual(row, {'status': 'pending', 'last_error': 'smtp_connection', 'attempts': 1})
            connection.execute('UPDATE email_outbox SET next_attempt_at=now() WHERE id=%s', (movement,))
        with patch('email_queue.deliver_attendance_email', return_value=Delivery('sent')) as delivery:
            self.assertTrue(send_next())
            delivery.assert_called_once()
        with store.connection() as connection:
            row = connection.execute('SELECT status,attempts FROM email_outbox WHERE id=%s', (movement,)).fetchone()
            self.assertEqual(row, {'status': 'sent', 'attempts': 2})

    def test_three_lan_accounts_share_history_and_logout_independently(self):
        import local_auth
        import pg_store as store
        from werkzeug.security import generate_password_hash

        origin = 'https://zenkay.home.arpa'
        headers = {'Origin': origin}
        password = 'clave-ficticia-1234'
        with store.transaction() as connection:
            password_hash = generate_password_hash(password, method='scrypt:32768:8:3')
            for uid in ('mesa-a', 'mesa-b', 'mesa-c'):
                connection.execute("INSERT INTO users (uid,school_id,role) VALUES (%s,%s,'staff')", (uid, self.school))
                connection.execute('INSERT INTO local_accounts VALUES (%s,%s,%s)', (uid, uid, password_hash))

        def capture(client):
            result = client.post('/api/attendance', headers=headers, json={'studentId': 'uno', 'type': 'salida'})
            self.assertEqual(result.status_code, 201)
            return result.json['attendance']

        with patch.object(local_auth, 'LAN_ORIGIN', origin), patch.object(local_auth, 'LOCAL_ORIGINS', {origin}):
            clients = [self.app.test_client() for _ in range(3)]
            for index, client in enumerate(clients):
                account = 'mesa-' + 'abc'[index]
                login = client.post('/api/local-session', headers=headers, json={'username': account, 'password': password})
                self.assertEqual(login.status_code, 200)
                self.assertIn('Secure', login.headers['Set-Cookie'])
                self.assertEqual(client.get('/api/me').json['uid'], account)
            with ThreadPoolExecutor(max_workers=2) as pool:
                first, second = list(pool.map(capture, clients[:2]))
            today = datetime.fromisoformat(first['timestamp']).astimezone(store.LOCAL_TZ).date().isoformat()
            history = clients[2].get('/api/attendance', query_string={'date': today}).json['attendance']
            self.assertEqual({first['id'], second['id']}.intersection(row['id'] for row in history),
                             {first['id'], second['id']})
            self.assertEqual(clients[0].delete('/api/local-session', headers=headers).status_code, 200)
            self.assertEqual(clients[0].get('/api/me').status_code, 401)
            for client in clients[1:]:
                self.assertEqual(client.get('/api/me').status_code, 200)

    def test_calendar_permissions_valid_dates_and_school_date(self):
        import pg_store as store
        from werkzeug.security import generate_password_hash

        origin = {'Origin': 'http://127.0.0.1:9002'}
        password = 'admin-ficticio-123456'
        with store.transaction() as connection:
            connection.execute("INSERT INTO users(uid,school_id,role) VALUES ('calendar-admin',%s,'admin')", (self.school,))
            connection.execute("INSERT INTO local_accounts VALUES ('calendar-admin','calendario',%s)",
                               (generate_password_hash(password, method='scrypt:32768:8:3'),))
        month = '/api/school-calendar?month=2026-12'
        staff, admin = self.app.test_client(), self.app.test_client()
        self.assertEqual(staff.post('/api/local-session', headers=origin,
                         json={'username':'operador','password':'clave-ficticia-1234'}).status_code,200)
        self.assertEqual(staff.get(month).status_code,200)
        self.assertIsNone(staff.get(month).json['days'])
        self.assertEqual(staff.put(month, headers=origin, json={'days':[]}).status_code,403)
        self.assertEqual(admin.post('/api/local-session', headers=origin,
                         json={'username':'calendario','password':password}).status_code,200)
        for invalid in ('2026-12-32','2026-11-30'):
            self.assertEqual(admin.put(month, headers=origin, json={'days':[invalid]}).status_code,400)
        response = admin.put(month, headers=origin, json={'days':['2026-12-16','2026-12-15','2026-12-15']})
        self.assertEqual(response.status_code,200)
        self.assertEqual(staff.get(month).json['days'],['2026-12-15','2026-12-16'])
        self.assertEqual(admin.put('/api/settings', headers=origin, json={'entryTime':'07:30','lateGraceMinutes':5}).status_code,200)
        self.assertEqual(staff.get(month).json['lateGraceMinutes'],5)
        movement = staff.post('/api/attendance', headers=origin,
            json={'studentId':'uno','type':'entrada','timestamp':'2026-12-16T06:03:00Z'}).json['attendance']
        self.assertEqual(movement['localDate'],'2026-12-16')
        items = staff.get('/api/attendance?date=2026-12-16').json['attendance']
        self.assertIn(movement['id'], [item['id'] for item in items if item['localDate']=='2026-12-16'])
        self.assertEqual(admin.put(month, headers=origin, json={'days':[]}).json['days'],[])
        with store.transaction() as connection:
            connection.execute("UPDATE email_outbox SET status='cancelled' WHERE id=%s", (movement['id'],))


if __name__ == '__main__':
    unittest.main()
