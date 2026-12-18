"""Correo SMTP para notificaciones de ZENKAY; sin archivos adjuntos."""
import hashlib
import logging
import os
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime
from html import escape as html_escape
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, parseaddr

@dataclass(frozen=True)
class Delivery:
    status: str
    error: str | None = None
    retry_after: int = 0


def delivery_enabled():
    return (os.environ.get('ZENKAY_OFFLINE_PROFILE') not in ('java', 'flask')
            and os.environ.get('ZENKAY_SMTP_ENABLED', '1') == '1')


def sender_for(kind):
    prefix = f'SMTP_{kind.upper()}_'
    specific = any(os.environ.get(prefix + key) for key in ('USER', 'PASSWORD', 'FROM'))
    if specific:
        user = os.environ.get(prefix + 'USER', '').strip()
        password = os.environ.get(prefix + 'PASSWORD', '').strip()
        address = os.environ.get(prefix + 'FROM', '').strip() or user
    else:
        user = os.environ.get('GMAIL_USER', '').strip()
        password = os.environ.get('GMAIL_APP_PASSWORD', '').replace(' ', '')
        address = user
    return (user, password, address) if address and bool(user) == bool(password) else None


def email_tutor(to, student_name, kind):
    return deliver_attendance_email(to, student_name, kind, datetime.now()).status == 'sent'


def deliver_attendance_email(to, student_name, kind, occurred_at, event_id=None):
    """Envía la hora del movimiento original y clasifica errores para la cola."""
    if not delivery_enabled():
        return Delivery('pending', 'smtp_paused')
    sender = sender_for(kind)
    if not sender:
        return Delivery('pending', 'smtp_configuration', 3600)
    if not to or '\n' in to or '\r' in to or '@' not in to or parseaddr(to)[1] != to:
        return Delivery('failed', 'invalid_recipient')
    user, password, address = sender

    try:
        now = occurred_at
        kind_label = 'Salida' if kind == 'salida' else 'Entrada'
        kind_lower = kind_label.lower()
        display_name = html_escape(str(student_name), quote=True)
        safe_kind = html_escape(kind_label, quote=True)
        safe_when = html_escape(now.strftime('%d/%m/%Y a las %H:%M'), quote=True)
        from_name = os.environ.get('MAIL_FROM_NAME', 'COBACAM Plantel 10 Chicbul').strip()

        # Texto y HTML alternativos; sin adjuntos ni imágenes incrustadas.
        msg = MIMEMultipart('alternative')
        msg['From'] = formataddr((from_name, address))
        msg['To'] = to
        msg['Subject'] = f'COBACAM | {kind_label} registrada'
        if event_id:
            digest = hashlib.sha256(event_id.encode()).hexdigest()
            msg['Message-ID'] = f'<{digest}@{address.rsplit("@", 1)[-1]}>'

        texto = (
            f'COBACAM - Plantel 10 Chicbul\n'
            f'Sistema de Entradas y Salidas\n\n'
            f'Se registró correctamente la {kind_lower} del alumno.\n'
            f'Alumno: {student_name}\n'
            f'Movimiento: {kind_label}\n'
            f'Fecha y hora: {now:%d/%m/%Y a las %H:%M}\n'
            f'Plantel: 10 Chicbul, Carmen, Campeche\n\n'
            f'Este mensaje se generó automáticamente. No responda a este correo.\n'
        )
        msg.attach(MIMEText(texto, 'plain', 'utf-8'))

        html = f"""<!doctype html>
<html lang='es'>
<head><meta charset='utf-8'></head>
<body style='margin:0;padding:24px 12px;background:#f4f5f7;font-family:Arial,Helvetica,sans-serif;color:#24212a'>
  <div style='max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #e8e3e7;border-radius:16px;overflow:hidden'>
    <div style='padding:26px 30px;background:#760d2d;color:#ffffff'>
      <div style='font-size:22px;font-weight:bold'>COBACAM · Plantel 10 Chicbul</div>
      <div style='font-size:13px;margin-top:6px;color:#f8dfe6'>Sistema de Entradas y Salidas</div>
    </div>
    <div style='padding:30px'>
      <div style='font-size:12px;letter-spacing:2px;color:#a20e3c;font-weight:bold'>NOTIFICACIÓN DE ASISTENCIA</div>
      <h1 style='font-size:26px;margin:10px 0 18px;color:#290c1a'>{safe_kind} registrada</h1>
      <div style='padding:16px;background:#e6f7ed;color:#126b3a;border-radius:10px;font-weight:bold'>
        &#10003; Se registró correctamente la {kind_lower} del alumno.
      </div>
      <table role='presentation' width='100%' cellpadding='12' cellspacing='0' style='font-size:14px;border-collapse:collapse;margin-top:20px'>
        <tr style='background:#f5f5f7'><td>Alumno</td><td><strong>{display_name}</strong></td></tr>
        <tr><td>Movimiento</td><td><strong>{safe_kind}</strong></td></tr>
        <tr style='background:#f5f5f7'><td>Fecha y hora</td><td>{safe_when}</td></tr>
        <tr><td>Plantel</td><td>10 Chicbul · Carmen, Campeche</td></tr>
      </table>
      <p style='font-size:13px;line-height:1.6;color:#62606b;margin-top:24px'>
        Estimado tutor(a): este mensaje confirma un registro realizado en el plantel.
        Si tiene dudas, comuníquese con la escuela.
      </p>
    </div>
    <div style='background:#51081f;color:#ffffff;padding:18px 30px;font-size:12px;line-height:1.8'>
      <strong>COBACAM · Plantel 10 Chicbul</strong><br>
      Clave: 04ECB0010U · Turno matutino<br>
      Teléfono: (982) 82 4-03-20 · plantel10@cobacam.edu.mx
    </div>
  </div>
</body>
</html>"""
        msg.attach(MIMEText(html, 'html', 'utf-8'))

        host = os.environ.get('SMTP_HOST', 'smtp.gmail.com').strip()
        tls_mode = os.environ.get('SMTP_TLS', 'starttls').strip().lower()
        if tls_mode not in ('starttls', 'ssl'):
            return Delivery('pending', 'smtp_configuration', 3600)
        port = int(os.environ.get('SMTP_PORT', '465' if tls_mode == 'ssl' else '587'))
        context = ssl.create_default_context()
        connection = (smtplib.SMTP_SSL(host, port, timeout=15, context=context) if tls_mode == 'ssl'
                      else smtplib.SMTP(host, port, timeout=15))
        try:
            connection.ehlo()
            if tls_mode == 'starttls':
                connection.starttls(context=context)
                connection.ehlo()
            if user:
                connection.login(user, password)
            connection.send_message(msg, from_addr=address, to_addrs=[to])
        finally:
            try:
                connection.close()
            except OSError:
                logging.debug('La conexión SMTP se cerró por el servidor')
        return Delivery('sent')
    except smtplib.SMTPAuthenticationError:
        return Delivery('pending', 'smtp_authentication', 3600)
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPResponseException) as error:
        if isinstance(error, smtplib.SMTPRecipientsRefused):
            code, details = next(iter(error.recipients.values()))
        else:
            code, details = error.smtp_code, error.smtp_error
        details = details.lower()
        if b'5.4.5' in details or b'4.7.28' in details or (b'daily' in details and b'limit' in details):
            return Delivery('pending', f'smtp_limit_{code}', 3600)
        if 400 <= code < 500:
            return Delivery('pending', f'smtp_temporary_{code}')
        if isinstance(error, smtplib.SMTPRecipientsRefused) or b'5.1.1' in details:
            return Delivery('failed', f'smtp_recipient_{code}')
        return Delivery('pending', f'smtp_response_{code}', 3600)
    except (OSError, smtplib.SMTPException):
        return Delivery('pending', 'smtp_connection')
    except (ValueError, TypeError):
        logging.warning('Configuración SMTP o mensaje no válido')
        return Delivery('pending', 'smtp_configuration', 3600)

