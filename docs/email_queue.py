"""Cola de asistencia persistente con reserva por trabajador y reintentos."""
import logging
import time
import uuid

import pg_store as store
from mailer import delivery_enabled, deliver_attendance_email


def claim_due():
    claim = uuid.uuid4()
    with store.transaction() as con:
        # Si un proceso murió, liberar únicamente reservas vencidas.
        con.execute("""UPDATE email_outbox e SET status=CASE WHEN a.voided THEN 'cancelled' ELSE 'pending' END,
            claim_id=NULL, claim_until=NULL FROM attendance a
            WHERE a.id=e.id AND a.school_id=%s AND e.status='sending' AND e.claim_until<=now()""", (store.SCHOOL_ID,))
        return con.execute("""WITH candidate AS (
                SELECT e.id, a.timestamp FROM email_outbox e JOIN attendance a ON a.id=e.id
                WHERE a.school_id=%s AND e.status='pending' AND e.next_attempt_at<=now() AND NOT a.voided
                ORDER BY e.next_attempt_at, e.created_at, e.id LIMIT 1 FOR UPDATE OF e SKIP LOCKED
            ) UPDATE email_outbox e SET status='sending', claim_id=%s, claim_until=now()+interval '5 minutes',
                attempts=attempts+1 FROM candidate c WHERE e.id=c.id
            RETURNING e.*, c.timestamp AS movement_at""", (store.SCHOOL_ID, claim)).fetchone()


def send_next():
    if not delivery_enabled():
        return False
    item = claim_due()
    if not item:
        return False
    with store.connection() as con:
        active = con.execute("""SELECT NOT a.voided AS active FROM attendance a JOIN email_outbox e ON e.id=a.id
            WHERE e.id=%s AND e.claim_id=%s AND e.status='sending'""", (item['id'], item['claim_id'])).fetchone()
    if not active:
        return True
    if active['active']:
        result = deliver_attendance_email(item['recipient'], item['student_name'], item['kind'],
                                          item['movement_at'].astimezone(store.LOCAL_TZ), item['id'])
        delay = max(result.retry_after, min(3600, 30 * 2 ** min(item['attempts'] - 1, 7)))
        status, error = result.status, result.error
    else:
        delay, status, error = 0, 'cancelled', None

    with store.transaction() as con:
        con.execute("""UPDATE email_outbox e SET status=CASE WHEN a.voided AND %s!='sent' THEN 'cancelled' ELSE %s END,
            next_attempt_at=now()+(%s * interval '1 second'), last_error=%s, claim_id=NULL, claim_until=NULL
            FROM attendance a WHERE a.id=e.id AND e.id=%s AND e.claim_id=%s AND e.status='sending'""",
            (status, status, delay, error, item['id'], item['claim_id']))
    return True


def email_worker():
    while True:
        try:
            time.sleep(1 if send_next() else 10)
        except Exception:
            logging.exception('Error en la cola de correo PostgreSQL')
            time.sleep(30)
