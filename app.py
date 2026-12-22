import os, sqlite3, secrets, time
from functools import wraps
from flask import Flask, request, jsonify, g
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('RYDEX_SECRET_KEY', 'CHANGE_THIS_DEV_ONLY')
CORS(app, origins=os.environ.get('RYDEX_ALLOWED_ORIGINS', '*').split(','))
DB = os.environ.get('RYDEX_DB', 'rydex.db')


def db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    con = g.pop('db', None)
    if con: con.close()


def init_db():
    con = sqlite3.connect(DB)
    con.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, phone TEXT UNIQUE NOT NULL, address TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'customer', password_hash TEXT, approved INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, created_at INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS rides(id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, pickup TEXT NOT NULL, dropoff TEXT NOT NULL, distance_km REAL NOT NULL, estimate REAL NOT NULL, status TEXT NOT NULL DEFAULT 'requested', driver_id INTEGER, created_at INTEGER NOT NULL, FOREIGN KEY(customer_id) REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    INSERT OR IGNORE INTO settings(key,value) VALUES ('first_km','120'),('next_km','110'),('waiting_hour','200');
    ''')
    con.commit(); con.close()


def token_for(user):
    # Starter-only bearer token. Replace with short-lived signed tokens in production.
    return secrets.token_urlsafe(32)

TOKENS = {}
def current_user():
    auth = request.headers.get('Authorization','')
    token = auth.removeprefix('Bearer ').strip()
    return TOKENS.get(token)

def login_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapped(*a, **kw):
            u = current_user()
            if not u: return jsonify(error='Login අවශ්‍යයි'), 401
            if roles and u['role'] not in roles: return jsonify(error='අවසර නැත'), 403
            if u['role']=='driver' and not u['approved']: return jsonify(error='Admin අනුමැතිය අවශ්‍යයි'), 403
            if not u['active']: return jsonify(error='ගිණුම අක්‍රියයි'), 403
            g.user=u
            return fn(*a, **kw)
        return wrapped
    return deco

@app.get('/health')
def health(): return jsonify(ok=True, service='RYDEX API')

@app.post('/api/customer/register')
def customer_register():
    data=request.get_json(silent=True) or {}
    phone=(data.get('phone') or '').strip(); address=(data.get('address') or '').strip()
    if not phone or not address: return jsonify(error='දුරකථන අංකය සහ ලිපිනය ඇතුළත් කරන්න'), 400
    if len(phone)>24 or len(address)>300: return jsonify(error='තොරතුරු දිග වැඩියි'), 400
    try:
        cur=db().execute('INSERT INTO users(phone,address,role,approved,created_at) VALUES(?,?,\'customer\',1,?)',(phone,address,int(time.time())))
        db().commit()
    except sqlite3.IntegrityError:
        return jsonify(error='මෙම දුරකථන අංකය දැනටමත් ලියාපදිංචි කර ඇත. OTP login එක production එකේ සම්බන්ධ කළ යුතුයි.'),409
    return jsonify(message='ලියාපදිංචි ඉල්ලීම සුරැකිණි. දැනට මෙය demo registration එකකි; OTP සත්‍යාපනය තවම සම්බන්ධ කර නැත.', customer_id=cur.lastrowid),201

@app.post('/api/dev/login')
def dev_login():
    # Development-only login helper; disable/remove before deployment.
    data=request.get_json(silent=True) or {}; phone=(data.get('phone') or '').strip(); password=data.get('password') or ''
    row=db().execute('SELECT * FROM users WHERE phone=?',(phone,)).fetchone()
    if not row or not row['password_hash'] or not check_password_hash(row['password_hash'],password): return jsonify(error='Login තොරතුරු වැරදියි'),401
    user=dict(row); token=token_for(user); TOKENS[token]=user
    return jsonify(token=token, role=user['role'])

@app.post('/api/admin/seed')
def seed_admin():
    # One-time bootstrap only. Set env vars; remove this route after creating admin.
    if os.environ.get('RYDEX_ALLOW_ADMIN_SEED')!='1': return jsonify(error='Disabled'),403
    phone=os.environ.get('RYDEX_ADMIN_PHONE',''); password=os.environ.get('RYDEX_ADMIN_PASSWORD','')
    if not phone or len(password)<14: return jsonify(error='Admin phone and 14+ character password required'),400
    try:
        db().execute('INSERT INTO users(phone,address,role,password_hash,approved,active,created_at) VALUES(?,?,\'admin\',?,1,1,?)',(phone,'Admin',generate_password_hash(password),int(time.time())))
        db().commit()
    except sqlite3.IntegrityError: return jsonify(error='Admin already exists'),409
    return jsonify(message='Admin created; disable seed route setting now'),201

@app.post('/api/rides')
@login_required('customer')
def create_ride():
    data=request.get_json(silent=True) or {}; pickup=(data.get('pickup') or '').strip(); dropoff=(data.get('dropoff') or '').strip()
    try: km=float(data.get('distance_km'))
    except (TypeError,ValueError): return jsonify(error='දුර නිවැරදිව ඇතුළත් කරන්න'),400
    if not pickup or not dropoff or km<=0 or km>500: return jsonify(error='ගමන් ආරම්භය, ගමනාන්තය සහ වලංගු දුර ඇතුළත් කරන්න'),400
    s={r['key']:float(r['value']) for r in db().execute('SELECT * FROM settings')}
    fare=s['first_km']+max(0,km-1)*s['next_km']
    cur=db().execute('INSERT INTO rides(customer_id,pickup,dropoff,distance_km,estimate,created_at) VALUES(?,?,?,?,?,?)',(g.user['id'],pickup,dropoff,km,fare,int(time.time())))
    db().commit()
    return jsonify(ride_id=cur.lastrowid, estimated_fare=round(fare,2), currency='LKR', payment='Cash'),201

@app.get('/api/admin/rides')
@login_required('admin')
def admin_rides():
    rows=db().execute('SELECT rides.*,users.phone AS customer_phone FROM rides JOIN users ON users.id=rides.customer_id ORDER BY rides.id DESC LIMIT 200').fetchall()
    return jsonify(rides=[dict(r) for r in rows])

@app.get('/api/admin/drivers')
@login_required('admin')
def admin_drivers():
    rows=db().execute("SELECT id,phone,address,approved,active,created_at FROM users WHERE role='driver'").fetchall()
    return jsonify(drivers=[dict(r) for r in rows])

@app.post('/api/admin/drivers/<int:driver_id>/approve')
@login_required('admin')
def approve_driver(driver_id):
    cur=db().execute("UPDATE users SET approved=1,active=1 WHERE id=? AND role='driver'",(driver_id,)); db().commit()
    if cur.rowcount==0: return jsonify(error='Driver හමු නොවීය'),404
    return jsonify(message='Driver අනුමත කළා')

if __name__=='__main__':
    init_db()
    app.run(host='0.0.0.0',port=int(os.environ.get('PORT','5000')),debug=False)
