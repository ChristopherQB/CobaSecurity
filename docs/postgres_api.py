"""API de datos PostgreSQL. Firebase Admin solo verifica tokens Google/Firebase Auth.
Ejecutar en el equipo donde está PostgreSQL: python postgres_api.py
NO publicar este servidor ni el puerto PostgreSQL a Internet sin proxy TLS/controles adicionales.
"""
import logging
import threading
import os
from pathlib import Path
from datetime import date, datetime
import re

from flask import Flask, jsonify, request
from flask_cors import CORS
import firebase_admin
from firebase_admin import credentials, auth
from psycopg import Error as PgError
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name('.env'))
import pg_store as store
import local_auth

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
SERVICE_ACCOUNT = os.environ.get('FIREBASE_SERVICE_ACCOUNT', str(Path(__file__).with_name('serviceAccountKey.json')))
if not Path(SERVICE_ACCOUNT).is_absolute():
    SERVICE_ACCOUNT = str(Path(__file__).with_name(SERVICE_ACCOUNT))
if not local_auth.LOCAL_AUTH:
    if not Path(SERVICE_ACCOUNT).is_file():
        raise SystemExit('Falta Firebase serviceAccountKey.json para comprobar inicio de sesión Google')
    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(SERVICE_ACCOUNT))
app = Flask(__name__)
ORIGINS = [x.strip() for x in os.environ.get('KIOSK_ALLOWED_ORIGINS', 'http://localhost:9002,http://127.0.0.1:9002').split(',') if x.strip()]
CORS(app, resources={r'/api/*':{'origins': list(local_auth.LOCAL_ORIGINS) if local_auth.LOCAL_AUTH else ORIGINS}},
     supports_credentials=local_auth.LOCAL_AUTH)


def principal(required='staff'):
    try:
        if local_auth.LOCAL_AUTH:
            person = local_auth.local_identity()
            if not person:
                return None, ('Inicia sesión en el equipo del plantel',401)
            identity, profile = person
        else:
            header = request.headers.get('Authorization', '')
            if not header.startswith('Bearer '):
                return None, ('Inicia sesión con Google',401)
            identity = auth.verify_id_token(header[7:], check_revoked=True)
            profile = store.profile(identity['uid'])
    except Exception:
        logging.exception('Error de autenticación o PostgreSQL')
        return None, ('No se pudo verificar la sesión o base de datos',503)
    if required == 'login':
        return (identity,profile), None
    if profile.get('schoolId') != store.SCHOOL_ID or profile.get('active') is not True:
        return None, ('Cuenta sin acceso',403)
    if profile.get('role') not in ('admin','staff'):
        return None, ('Rol no autorizado',403)
    if required == 'admin' and profile.get('role') != 'admin':
        return None, ('Solo administrador',403)
    return (identity,profile), None


def denied(role='staff'):
    person, error = principal(role)
    if error:
        return None, (jsonify({'error':error[0]}),error[1])
    return person, None


@app.errorhandler(ValueError)
def value_error(error):
    return jsonify({'error':str(error)}),400


@app.errorhandler(PgError)
def db_error(error):
    logging.exception('Error PostgreSQL')
    return jsonify({'error':'Error de base de datos. Revisa el servidor PostgreSQL.'}),503


@app.route('/api/health')
def health():
    # Sin información sensible; diagnóstico de conexión a DB.
    with store.connection() as db:
        db.execute('SELECT 1')
    return jsonify({'success':True,'database':'postgresql'})


@app.route('/api/me')
def me():
    person, error = denied('login')
    if error:return error
    identity, profile = person
    allowed = profile.get('schoolId')==store.SCHOOL_ID and profile.get('active') is True
    return jsonify({'role':profile.get('role') if allowed else None,
                    'schoolId':store.SCHOOL_ID, 'uid':identity['uid'], 'allowed':allowed,
                    'email':identity.get('email')})


@app.post('/api/local-session')
def local_login():
    if not local_auth.LOCAL_AUTH or not local_auth.from_local_web():
        return jsonify({'error':'Acceso local no disponible en esta dirección'}),403
    if not local_auth.allow_attempt():
        return jsonify({'error':'Demasiados intentos. Espera un minuto.'}),429
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({'error':'Solicitud no válida'}),400
    username, password = body.get('username'), body.get('password')
    if not isinstance(username, str) or not isinstance(password, str) or len(username)>128 or len(password)>128:
        return jsonify({'error':'Solicitud no válida'}),400
    token = local_auth.login(username.strip().lower(), password)
    if not token:
        return jsonify({'error':'Usuario o contraseña incorrectos'}),401
    response = jsonify({'success':True})
    response.set_cookie(local_auth.COOKIE_NAME, token, max_age=local_auth.SESSION_SECONDS,
                        httponly=True, samesite='Strict', secure=bool(local_auth.LAN_ORIGIN) or request.is_secure)
    return response


@app.delete('/api/local-session')
def local_logout():
    if not local_auth.LOCAL_AUTH or not local_auth.from_local_web():
        return jsonify({'error':'Acceso local no disponible en esta dirección'}),403
    local_auth.logout()
    response = jsonify({'success':True})
    response.delete_cookie(local_auth.COOKIE_NAME, httponly=True, samesite='Strict',
                           secure=bool(local_auth.LAN_ORIGIN) or request.is_secure)
    return response


@app.route('/api/students',methods=['GET','POST'])
def students():
    _, error = denied('admin' if request.method=='POST' else 'staff')
    if error:return error
    if request.method=='GET':
        since = request.args.get('since')
        return jsonify({'students':store.all_students(since)})
    return jsonify({'student':store.save_student(request.get_json(silent=True) or {})}),201


@app.route('/api/students/<student_id>',methods=['PATCH','DELETE'])
def student_one(student_id):
    _, error = denied('admin')
    if error:return error
    if request.method=='PATCH':
        return jsonify({'student':store.save_student(request.get_json(silent=True) or {},student_id)})
    # Baja lógica: no elimina el historial de asistencia.
    store.deactivate_student(student_id)
    return jsonify({'success':True, 'message':'Alumno desactivado; detén/sincroniza el sensor'})


@app.route('/api/students/import',methods=['POST'])
def student_import():
    _,error=denied('admin')
    if error:return error
    records=(request.get_json(silent=True) or {}).get('students')
    if not isinstance(records,list) or len(records)>1000:
        raise ValueError('Envía hasta 1000 alumnos en un lote')
    for student in records:
        if not isinstance(student,dict) or not student.get('nombre'):
            raise ValueError('Fila sin nombre')
    # Conservar duplicados antiguos por ID; rechazar matrícula repetida en nuevas importaciones.
    seen={s['matricula'].casefold() for s in store.all_students() if s['matricula']}
    added=0; skipped=0
    for student in records:
        matricula=str(student.get('matricula','')).strip().casefold()
        if matricula and matricula in seen:
            skipped+=1;continue
        store.save_student(student)
        added+=1
        if matricula:seen.add(matricula)
    return jsonify({'added':added,'skipped':skipped})


@app.route('/api/communities',methods=['GET','POST'])
def communities():
    _,error=denied('admin' if request.method=='POST' else 'staff')
    if error:return error
    if request.method=='GET':return jsonify({'communities':store.list_communities()})
    name=str((request.get_json(silent=True) or {}).get('name','')).strip().upper()
    if not name or len(name)>100:raise ValueError('Nombre de comunidad inválido')
    store.add_community(name)
    return jsonify({'success':True})


@app.route('/api/communities/<path:name>',methods=['DELETE'])
def community_del(name):
    _,error=denied('admin')
    if error:return error
    store.remove_community(name)
    return jsonify({'success':True})


@app.route('/api/attendance',methods=['GET','POST'])
def attendance():
    _,error=denied()
    if error:return error
    if request.method=='GET':
        date=request.args.get('date');month=request.args.get('month');sid=request.args.get('studentId')
        if not (date or month or sid):raise ValueError('Solicita un día, mes o alumno')
        if date:datetime.strptime(date,'%Y-%m-%d')
        if month:datetime.strptime(month,'%Y-%m')
        return jsonify({'attendance':store.events(date_str=date,month=month,student_id=sid,changed_since=request.args.get('since'))})
    data=request.get_json(silent=True) or {}
    kind=str(data.get('type',''))
    if kind not in ('entrada','salida','permiso','justificacion'):
        raise ValueError('Tipo inválido')
    at=datetime.fromisoformat(data['timestamp'].replace('Z','+00:00')) if data.get('timestamp') else None
    try:
        item=store.register_event(str(data.get('studentId','')),kind,is_manual=True,at=at,reason=data.get('reason'))
        return jsonify({'attendance':item}),201
    except store.AttendanceExists as exc:
        return jsonify({'error':str(exc)}),409


@app.route('/api/school-calendar', methods=['GET','PUT'])
def school_calendar():
    _,error=denied('admin' if request.method=='PUT' else 'staff')
    if error:return error
    today = datetime.now(store.LOCAL_TZ).date().isoformat()
    month = request.args.get('month', today[:7])
    if not re.fullmatch(r'\d{4}-\d{2}', month):
        raise ValueError('El mes debe tener el formato AAAA-MM.')
    date.fromisoformat(month + '-01')
    key = 'calendar:' + month
    if request.method == 'PUT':
        body = request.get_json(silent=True)
        days = body.get('days') if isinstance(body, dict) else None
        if not isinstance(days, list) or len(days) > 31:
            raise ValueError('Envía hasta 31 fechas lectivas del mes seleccionado.')
        for day in days:
            if not isinstance(day, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day) or day[:7] != month:
                raise ValueError('Todas las fechas deben corresponder al mes seleccionado.')
            date.fromisoformat(day)
        store.set_settings({'days': sorted(set(days))}, key)
    calendar = store.get_setting(key)
    settings = store.get_settings()
    return jsonify({'month':month, 'days':calendar['days'] if calendar else None, 'today':today,
                    'timezone':store.LOCAL_TZ.key, 'entryTime':settings.get('entryTime') or '07:00',
                    'lateGraceMinutes':settings.get('lateGraceMinutes',15)})



@app.route('/api/attendance/batch',methods=['POST'])
def attendance_batch():
    # Registrar múltiples entradas o salidas en una sola transacción.
    _,error=denied()
    if error:return error
    data=request.get_json(silent=True) or {}
    records=store.register_events_batch(data.get('studentIds'),str(data.get('type','')))
    return jsonify({'success':True,'count':len(records)}),201



@app.route('/api/attendance/void-batch',methods=['POST'])
def attendance_void_batch():
    person,error=denied('admin')
    if error:return error
    data=request.get_json(silent=True) or {}
    count=store.void_events_batch(data.get('eventIds'),str(data.get('type','')),
                                  data.get('reason'),person[0]['uid'])
    return jsonify({'success':True,'count':count})


@app.route('/api/attendance/<event_id>/void',methods=['POST'])
def attendance_void(event_id):
    person,error=denied('admin')
    if error:return error
    data=request.get_json(silent=True) or {}
    store.void_event(event_id,str(data.get('reason') or 'Corrección administrativa'),person[0]['uid'])
    return jsonify({'success':True})


@app.route('/api/settings',methods=['GET','PUT'])
def settings():
    _,error=denied('admin')
    if error:return error
    if request.method=='GET':return jsonify({'settings':store.get_settings()})
    data=request.get_json(silent=True)
    if not isinstance(data, dict):raise ValueError('Configuración inválida.')
    allowed={key:data[key] for key in ('schoolName','entryTime','exitTime','mailFromName','lateGraceMinutes') if key in data}
    for key in ('entryTime','exitTime'):
        if key in allowed and (not isinstance(allowed[key], str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', allowed[key])):
            raise ValueError('Selecciona un horario válido.')
    if 'lateGraceMinutes' in allowed and (type(allowed['lateGraceMinutes']) is not int or not 0 <= allowed['lateGraceMinutes'] <= 120):
        raise ValueError('La tolerancia debe ser de 0 a 120 minutos.')
    store.set_settings(allowed)
    return jsonify({'success':True})


@app.route('/api/users',methods=['POST'])
def users():
    _,error=denied('admin')
    if error:return error
    if local_auth.LOCAL_AUTH:
        return jsonify({'error':'Crea o actualiza las cuentas desde la herramienta de usuarios locales.'}),409
    data=request.get_json(silent=True) or {}
    uid=str(data.get('uid','')).strip(); role=str(data.get('role','')).strip()
    if not uid or len(uid)>256:raise ValueError('UID inválido')
    # Verificar que la cuenta realmente existe en Firebase Authentication.
    auth.get_user(uid)
    store.grant_user(uid,role)
    return jsonify({'success':True})


if __name__=='__main__':
    from email_queue import email_worker
    with store.connection() as db:
        db.execute('SELECT 1')
    threading.Thread(target=email_worker,name='postgres-mail-worker',daemon=True).start()
    app.run(host='127.0.0.1' if local_auth.LOCAL_AUTH else os.environ.get('DATA_API_HOST','127.0.0.1'),
            port=int(os.environ.get('DATA_API_PORT','5050')),
            debug=False,use_reloader=False)
