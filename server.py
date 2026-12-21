#!/usr/bin/env python3
"""منصة السادس علمي – العراق: الخادم (Python 3.9+ بدون أي مكتبات خارجية)."""
import os, json, sqlite3, hashlib, hmac, base64, time, secrets, re, mimetypes, random, datetime
import urllib.request, urllib.error
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.abspath(__file__))
mimetypes.add_type('text/javascript', '.mjs')

def load_env():
    p = os.path.join(ROOT, '.env')
    if os.path.exists(p):
        for ln in open(p, encoding='utf-8'):
            ln = ln.strip()
            if ln and not ln.startswith('#') and '=' in ln:
                k, v = ln.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip())
load_env()

WEB = os.path.join(ROOT, 'web')
DATA = os.environ.get('DATA_DIR', os.path.join(ROOT, 'data'))
DB_PATH = os.path.join(DATA, 'platform.db')
PORT = int(os.environ.get('PORT', '8080'))
HOST = os.environ.get('HOST', '0.0.0.0')

def get_secret():
    s = os.environ.get('SECRET_KEY')
    if s: return s.encode()
    p = os.path.join(DATA, 'secret.key')
    if not os.path.exists(p):
        with open(p, 'w') as f: f.write(secrets.token_hex(32))
        os.chmod(p, 0o600)
    return open(p).read().strip().encode()
SECRET = get_secret()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, ident TEXT UNIQUE, pw TEXT, role TEXT DEFAULT 'student', governorate TEXT, code TEXT UNIQUE, created INTEGER);
CREATE TABLE IF NOT EXISTS subjects(id INTEGER PRIMARY KEY, name TEXT, icon TEXT, sort INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS chapters(id INTEGER PRIMARY KEY, subject_id INTEGER, title TEXT, sort INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY, chapter_id INTEGER, title TEXT, content TEXT, summary TEXT, sort INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS questions(id INTEGER PRIMARY KEY, subject_id INTEGER, chapter_id INTEGER, topic TEXT, kind TEXT DEFAULT 'practice', year INTEGER, round INTEGER, qtype TEXT DEFAULT 'mcq', difficulty INTEGER DEFAULT 2, text TEXT, options TEXT, answer TEXT, solution TEXT, source TEXT);
CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY, title TEXT, body TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, uid INTEGER, cid TEXT, type TEXT, ref INTEGER, points INTEGER DEFAULT 0, seconds INTEGER DEFAULT 0, day TEXT, ts INTEGER, UNIQUE(uid,cid));
CREATE TABLE IF NOT EXISTS lesson_progress(uid INTEGER, lesson_id INTEGER, done INTEGER DEFAULT 0, seconds INTEGER DEFAULT 0, PRIMARY KEY(uid,lesson_id));
CREATE TABLE IF NOT EXISTS answered(uid INTEGER, qid INTEGER, correct INTEGER, PRIMARY KEY(uid,qid));
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, uid INTEGER, subject_id INTEGER, etype TEXT, score INTEGER, total INTEGER, seconds INTEGER, detail TEXT, ts INTEGER);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, uid INTEGER, title TEXT, day TEXT, kind TEXT, ref INTEGER, done INTEGER DEFAULT 0, late INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS parent_links(id INTEGER PRIMARY KEY, parent_id INTEGER, student_id INTEGER, UNIQUE(parent_id,student_id));
CREATE TABLE IF NOT EXISTS resets(token TEXT PRIMARY KEY, uid INTEGER, exp INTEGER);
"""

def db_conn():
    c = sqlite3.connect(DB_PATH, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

def now(): return int(time.time())
def today(): return (datetime.datetime.utcnow() + datetime.timedelta(hours=3)).strftime('%Y-%m-%d')  # توقيت بغداد
def add_days(d, n): return (datetime.date.fromisoformat(d) + datetime.timedelta(days=n)).isoformat()

# ---------- الأمان ----------
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return base64.b64encode(salt).decode() + '$' + base64.b64encode(h).decode()

def check_pw(pw, stored):
    try:
        s, h = stored.split('$')
        calc = hash_pw(pw, base64.b64decode(s)).split('$')[1]
        return hmac.compare_digest(calc, h)
    except Exception:
        return False

def make_token(uid, days=30):
    body = base64.urlsafe_b64encode(json.dumps({'u': uid, 'e': now() + days * 86400}).encode()).decode()
    sig = hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()
    return body + '.' + sig

def read_token(t):
    try:
        body, sig = t.split('.')
        if not hmac.compare_digest(sig, hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()): return None
        d = json.loads(base64.urlsafe_b64decode(body))
        return d['u'] if d['e'] > now() else None
    except Exception:
        return None

RATE = {}
def rate_ok(key, limit, window):
    t = time.time()
    lst = [x for x in RATE.get(key, []) if t - x < window]
    if len(lst) >= limit:
        RATE[key] = lst; return False
    lst.append(t); RATE[key] = lst; return True

class ApiError(Exception):
    def __init__(self, msg, code=400): self.msg, self.code = msg, code

def need(cond, msg, code=400):
    if not cond: raise ApiError(msg, code)

def rows(db, sql, a=()): return [dict(r) for r in db.execute(sql, a).fetchall()]
def row(db, sql, a=()):
    r = db.execute(sql, a).fetchone(); return dict(r) if r else None

PHONE = re.compile(r'^07\d{9}$')
EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
def clean_ident(s):
    s = (s or '').strip().lower()
    need(PHONE.match(s) or EMAIL.match(s), 'أدخل بريداً إلكترونياً صحيحاً أو رقم هاتف عراقياً (07xxxxxxxxx)')
    return s

# ---------- النقاط والإحصاءات ----------
LEVELS = ['مبتدئ', 'مجتهد', 'متقدم', 'متميز', 'متفوق', 'نجم السادس', 'بطل التفوق']
def add_event(db, uid, cid, typ, ref=0, points=0, seconds=0):
    c = db.execute('INSERT OR IGNORE INTO events(uid,cid,type,ref,points,seconds,day,ts) VALUES(?,?,?,?,?,?,?,?)',
                   (uid, cid, typ, ref, points, seconds, today(), now()))
    return c.rowcount

def stats(db, uid):
    pts = db.execute('SELECT COALESCE(SUM(points),0) FROM events WHERE uid=?', (uid,)).fetchone()[0]
    level = min(pts // 100, len(LEVELS) - 1)
    days = {r[0] for r in db.execute('SELECT DISTINCT day FROM events WHERE uid=?', (uid,))}
    d = today()
    if d not in days: d = add_days(d, -1)
    streak = 0
    while d in days: streak += 1; d = add_days(d, -1)
    secs = db.execute("SELECT COALESCE(SUM(seconds),0) FROM events WHERE uid=? AND type='time'", (uid,)).fetchone()[0]
    subs = []
    for s in rows(db, 'SELECT * FROM subjects ORDER BY sort,id'):
        tot = db.execute('SELECT COUNT(*) FROM lessons l JOIN chapters c ON c.id=l.chapter_id WHERE c.subject_id=?', (s['id'],)).fetchone()[0]
        done = db.execute('SELECT COUNT(*) FROM lesson_progress p JOIN lessons l ON l.id=p.lesson_id JOIN chapters c ON c.id=l.chapter_id WHERE p.uid=? AND p.done=1 AND c.subject_id=?', (uid, s['id'])).fetchone()[0]
        a = db.execute('SELECT COUNT(*),COALESCE(SUM(correct),0) FROM answered a JOIN questions q ON q.id=a.qid WHERE a.uid=? AND q.subject_id=?', (uid, s['id'])).fetchone()
        ex = db.execute('SELECT AVG(score*100.0/total) FROM attempts WHERE uid=? AND subject_id=? AND total>0', (uid, s['id'])).fetchone()[0]
        subs.append({'id': s['id'], 'name': s['name'], 'icon': s['icon'], 'lessons_total': tot, 'lessons_done': done,
                     'answered': a[0], 'accuracy': round(a[1] * 100 / a[0]) if a[0] else None,
                     'exam_avg': round(ex) if ex is not None else None})
    weak = rows(db, '''SELECT c.id chapter_id, c.title, s.name subject, COUNT(*) n, SUM(a.correct) ok FROM answered a
        JOIN questions q ON q.id=a.qid JOIN chapters c ON c.id=q.chapter_id JOIN subjects s ON s.id=c.subject_id
        WHERE a.uid=? GROUP BY c.id HAVING n>=2 AND ok*1.0/n<0.6 ORDER BY ok*1.0/n''', (uid,))
    for w in weak: w['accuracy'] = round(w['ok'] * 100 / w['n'])
    attempts = rows(db, 'SELECT a.id,a.etype,a.score,a.total,a.seconds,a.ts,s.name subject FROM attempts a LEFT JOIN subjects s ON s.id=a.subject_id WHERE a.uid=? ORDER BY a.id DESC LIMIT 30', (uid,))
    td = db.execute('SELECT COUNT(*),COALESCE(SUM(done),0) FROM tasks WHERE uid=?', (uid,)).fetchone()
    overdue = db.execute('SELECT COUNT(*) FROM tasks WHERE uid=? AND done=0 AND day<?', (uid, today())).fetchone()[0]
    nl = db.execute('SELECT COUNT(*) FROM lesson_progress WHERE uid=? AND done=1', (uid,)).fetchone()[0]
    best = max([a['score'] * 100 // a['total'] for a in attempts if a['total']] or [0])
    badges = []
    if nl >= 1: badges.append('أول درس')
    if nl >= 10: badges.append('عشرة دروس')
    if attempts: badges.append('أول اختبار')
    if best >= 90: badges.append('درجة +90%')
    if streak >= 3: badges.append('٣ أيام متتالية')
    if streak >= 7: badges.append('أسبوع متواصل')
    if pts >= 100: badges.append('١٠٠ نقطة')
    if pts >= 500: badges.append('٥٠٠ نقطة')
    return {'points': pts, 'level': level + 1, 'level_name': LEVELS[level], 'next_level_at': (level + 1) * 100 if level < len(LEVELS) - 1 else None,
            'streak': streak, 'minutes': secs // 60, 'subjects': subs, 'weak': weak, 'attempts': attempts, 'badges': badges,
            'tasks_total': td[0], 'tasks_done': td[1], 'tasks_overdue': overdue,
            'unfinished': [s['name'] for s in subs if s['lessons_total'] and s['lessons_done'] < s['lessons_total']]}

# ---------- المعالجات ----------
def public_user(u): return {k: u[k] for k in ('id', 'name', 'ident', 'role', 'governorate', 'code')}

def h_register(c):
    b = c['body']
    name = (b.get('name') or '').strip(); role = b.get('role', 'student')
    need(2 <= len(name) <= 60, 'الاسم مطلوب (حرفان على الأقل)')
    need(role in ('student', 'parent'), 'نوع الحساب غير صحيح')
    ident = clean_ident(b.get('ident'))
    pw = b.get('password') or ''
    need(len(pw) >= 8, 'كلمة المرور يجب ألا تقل عن 8 أحرف')
    need(rate_ok('reg:' + c['ip'], 10, 3600), 'محاولات كثيرة، حاول لاحقاً', 429)
    need(not row(c['db'], 'SELECT 1 FROM users WHERE ident=?', (ident,)), 'هذا الحساب مسجل مسبقاً')
    code = secrets.token_hex(3).upper()
    cur = c['db'].execute('INSERT INTO users(name,ident,pw,role,governorate,code,created) VALUES(?,?,?,?,?,?,?)',
                          (name, ident, hash_pw(pw), role, (b.get('governorate') or '')[:30], code, now()))
    u = row(c['db'], 'SELECT * FROM users WHERE id=?', (cur.lastrowid,))
    return {'token': make_token(u['id']), 'user': public_user(u)}

def h_login(c):
    b = c['body']; ident = (b.get('ident') or '').strip().lower()
    need(rate_ok('login:' + ident, 8, 600) and rate_ok('loginip:' + c['ip'], 30, 600), 'محاولات كثيرة، انتظر 10 دقائق', 429)
    u = row(c['db'], 'SELECT * FROM users WHERE ident=?', (ident,))
    need(u and check_pw(b.get('password') or '', u['pw']), 'بيانات الدخول غير صحيحة', 401)
    return {'token': make_token(u['id']), 'user': public_user(u)}

def h_me(c): return {'user': public_user(c['user'])}

def h_profile(c):
    b = c['body']; name = (b.get('name') or c['user']['name']).strip()
    need(2 <= len(name) <= 60, 'الاسم غير صالح')
    c['db'].execute('UPDATE users SET name=?, governorate=? WHERE id=?', (name, (b.get('governorate') or '')[:30], c['user']['id']))
    if b.get('password'):
        need(len(b['password']) >= 8, 'كلمة المرور يجب ألا تقل عن 8 أحرف')
        need(check_pw(b.get('old_password') or '', c['user']['pw']), 'كلمة المرور الحالية غير صحيحة')
        c['db'].execute('UPDATE users SET pw=? WHERE id=?', (hash_pw(b['password']), c['user']['id']))
    return {'user': public_user(row(c['db'], 'SELECT * FROM users WHERE id=?', (c['user']['id'],)))}

def h_reset_request(c):
    ident = (c['body'].get('ident') or '').strip().lower()
    need(rate_ok('rr:' + c['ip'], 5, 3600), 'محاولات كثيرة', 429)
    u = row(c['db'], 'SELECT * FROM users WHERE ident=?', (ident,))
    if u:
        tok = secrets.token_hex(4).upper()
        c['db'].execute('INSERT INTO resets VALUES(?,?,?)', (tok, u['id'], now() + 3600))
        print(f'[RESET] رمز استعادة لـ {ident}: {tok}', flush=True)
    # لا نكشف وجود الحساب. لا يوجد SMS/بريد مُعدّ: يصل الرمز للمسؤول (لوحة الإدارة).
    return {'ok': True, 'message': 'إذا كان الحساب موجوداً فسيصل الرمز إلى المسؤول لتسليمه لك (خدمة SMS/البريد غير مفعّلة).'}

def h_reset_confirm(c):
    b = c['body']; need(len(b.get('password') or '') >= 8, 'كلمة المرور يجب ألا تقل عن 8 أحرف')
    need(rate_ok('rc:' + c['ip'], 10, 3600), 'محاولات كثيرة', 429)
    r = row(c['db'], 'SELECT * FROM resets WHERE token=? AND exp>?', ((b.get('token') or '').upper(), now()))
    need(r, 'الرمز غير صحيح أو منتهي')
    c['db'].execute('UPDATE users SET pw=? WHERE id=?', (hash_pw(b['password']), r['uid']))
    c['db'].execute('DELETE FROM resets WHERE token=?', (r['token'],))
    return {'ok': True}

def h_subjects(c):
    out = rows(c['db'], 'SELECT * FROM subjects ORDER BY sort,id')
    for s in out:
        s['lessons'] = c['db'].execute('SELECT COUNT(*) FROM lessons l JOIN chapters c ON c.id=l.chapter_id WHERE c.subject_id=?', (s['id'],)).fetchone()[0]
        s['questions'] = c['db'].execute('SELECT COUNT(*) FROM questions WHERE subject_id=?', (s['id'],)).fetchone()[0]
    return out

def h_subject(c, sid):
    db = c['db']; s = row(db, 'SELECT * FROM subjects WHERE id=?', (int(sid),)); need(s, 'المادة غير موجودة', 404)
    done = {r[0] for r in db.execute('SELECT lesson_id FROM lesson_progress WHERE uid=? AND done=1', (c['user']['id'],))}
    chs = rows(db, 'SELECT * FROM chapters WHERE subject_id=? ORDER BY sort,id', (s['id'],))
    for ch in chs:
        ch['lessons'] = rows(db, 'SELECT id,title FROM lessons WHERE chapter_id=? ORDER BY sort,id', (ch['id'],))
        for l in ch['lessons']: l['done'] = l['id'] in done
    return {'subject': s, 'chapters': chs}

def h_lesson(c, lid):
    db = c['db']; l = row(db, 'SELECT l.*,c.title chapter,c.subject_id FROM lessons l JOIN chapters c ON c.id=l.chapter_id WHERE l.id=?', (int(lid),))
    need(l, 'الدرس غير موجود', 404)
    p = row(db, 'SELECT done,seconds FROM lesson_progress WHERE uid=? AND lesson_id=?', (c['user']['id'], l['id']))
    l['done'] = bool(p and p['done']); l['questions'] = db.execute('SELECT COUNT(*) FROM questions WHERE chapter_id=?', (l['chapter_id'],)).fetchone()[0]
    return l

def qpublic(q):
    q = dict(q); q['options'] = json.loads(q['options'] or '[]'); q.pop('answer', None); q.pop('solution', None); return q

def h_questions(c):
    a = c['args']; db = c['db']; w, p = ['1=1'], []
    for k, col in (('subject', 'subject_id'), ('chapter', 'chapter_id'), ('kind', 'kind'), ('year', 'year'), ('round', 'round'), ('qtype', 'qtype'), ('difficulty', 'difficulty')):
        if a.get(k): w.append(f'{col}=?'); p.append(a[k])
    lim = min(int(a.get('limit', 50)), 200)
    rs = rows(db, f"SELECT * FROM questions WHERE {' AND '.join(w)} ORDER BY {'RANDOM()' if a.get('random') else 'id'} LIMIT {lim}", p)
    return [qpublic(q) for q in rs]

def grade_event(db, uid, q, ok):
    db.execute('INSERT OR REPLACE INTO answered VALUES(?,?,?)', (uid, q['id'], 1 if ok else 0))
    if ok: add_event(db, uid, f"q{q['id']}", 'answer', q['id'], 2)

def h_check(c):
    b = c['body']; q = row(c['db'], 'SELECT * FROM questions WHERE id=?', (int(b.get('qid', 0)),)); need(q, 'السؤال غير موجود', 404)
    ok = str(b.get('choice')) == str(q['answer']); grade_event(c['db'], c['user']['id'], q, ok)
    return {'correct': ok, 'answer': q['answer'], 'solution': q['solution']}

EX = {'daily': (5, 'اختبار يومي'), 'weekly': (10, 'اختبار أسبوعي'), 'monthly': (20, 'اختبار شهري'),
      'chapter': (20, 'اختبار فصل'), 'comprehensive': (30, 'اختبار شامل')}

def h_exam_start(c):
    b = c['body']; et = b.get('etype'); need(et in EX, 'نوع الاختبار غير صحيح')
    w, p = ['subject_id=?', "qtype IN ('mcq','tf')"], [int(b.get('subject_id', 0))]
    if et == 'chapter': need(b.get('chapter_id'), 'اختر الفصل'); w.append('chapter_id=?'); p.append(int(b['chapter_id']))
    rs = rows(c['db'], f"SELECT * FROM questions WHERE {' AND '.join(w)}", p)
    need(rs, 'لا توجد أسئلة تدريبية لهذا الاختيار بعد.')
    random.shuffle(rs); rs = rs[:EX[et][0]]
    mins = max(1, round(len(rs) * 1.5))
    return {'etype': et, 'title': EX[et][1], 'subject_id': p[0], 'minutes': mins, 'questions': [qpublic(q) for q in rs]}

def h_exam_submit(c):
    b = c['body']; db = c['db']; uid = c['user']['id']; qids = [int(x) for x in b.get('qids', [])][:100]
    need(qids and b.get('etype') in EX, 'بيانات الاختبار غير صحيحة')
    ans = b.get('answers') or {}; det = []; score = 0
    for qid in qids:
        q = row(db, 'SELECT q.*,c.title ch FROM questions q LEFT JOIN chapters c ON c.id=q.chapter_id WHERE q.id=?', (qid,))
        if not q: continue
        ch = ans.get(str(qid)); ok = ch is not None and str(ch) == str(q['answer'])
        score += ok; grade_event(db, uid, q, ok)
        det.append({'qid': qid, 'text': q['text'], 'options': json.loads(q['options'] or '[]'), 'chosen': ch, 'answer': q['answer'],
                    'ok': ok, 'solution': q['solution'], 'chapter': q['ch'], 'kind': q['kind'], 'source': q['source']})
    sid = int(b.get('subject_id', 0))
    cur = db.execute('INSERT INTO attempts(uid,subject_id,etype,score,total,seconds,detail,ts) VALUES(?,?,?,?,?,?,?,?)',
                     (uid, sid, b['etype'], score, len(det), int(b.get('seconds', 0)), json.dumps(det, ensure_ascii=False), now()))
    add_event(db, uid, f'E{cur.lastrowid}', 'exam', cur.lastrowid, 5)
    by = {}
    for d in det: x = by.setdefault(d['chapter'] or 'عام', [0, 0]); x[0] += d['ok']; x[1] += 1
    return {'attempt_id': cur.lastrowid, 'score': score, 'total': len(det), 'percent': round(score * 100 / len(det)) if det else 0,
            'pass': det and score * 100 / len(det) >= 50, 'detail': det,
            'analysis': [{'chapter': k, 'ok': v[0], 'n': v[1]} for k, v in by.items()]}

def h_attempt(c, aid):
    a = row(c['db'], 'SELECT * FROM attempts WHERE id=? AND uid=?', (int(aid), c['user']['id'])); need(a, 'غير موجود', 404)
    a['detail'] = json.loads(a['detail']); return a

def h_event(c):
    """يستقبل أحداث الدرس (مع cid لمنع التكرار عند المزامنة بعد انقطاع الإنترنت)."""
    db = c['db']; uid = c['user']['id']; out = []
    evs = c['body'].get('events', [c['body']])[:100]
    for e in evs:
        cid = str(e.get('cid') or secrets.token_hex(6))[:40]; lid = int(e.get('lesson_id', 0))
        need(row(db, 'SELECT 1 FROM lessons WHERE id=?', (lid,)), 'درس غير موجود', 404)
        if e.get('type') == 'time':
            s = max(0, min(int(e.get('seconds', 0)), 3600))
            if add_event(db, uid, cid, 'time', lid, 0, s):
                db.execute('INSERT OR IGNORE INTO lesson_progress(uid,lesson_id) VALUES(?,?)', (uid, lid))
                db.execute('UPDATE lesson_progress SET seconds=seconds+? WHERE uid=? AND lesson_id=?', (s, uid, lid))
        elif e.get('type') == 'lesson_done':
            db.execute('INSERT OR IGNORE INTO lesson_progress(uid,lesson_id) VALUES(?,?)', (uid, lid))
            db.execute('UPDATE lesson_progress SET done=1 WHERE uid=? AND lesson_id=?', (uid, lid))
            add_event(db, uid, f'L{lid}', 'lesson', lid, 10)
        out.append(cid)
    return {'ok': True, 'synced': out}

def h_stats(c): return stats(c['db'], c['user']['id'])

def h_home(c):
    db = c['db']; uid = c['user']['id']; t = today()
    return {'announcements': rows(db, 'SELECT * FROM announcements ORDER BY id DESC LIMIT 5'),
            'tasks': rows(db, 'SELECT * FROM tasks WHERE uid=? AND done=0 AND day<=? ORDER BY day LIMIT 10', (uid, t)),
            'stats': stats(db, uid), 'today': t}

# --- الخطة الدراسية ---
def h_plan_generate(c):
    b = c['body']; db = c['db']; uid = c['user']['id']; t = today()
    subs = [int(x) for x in b.get('subjects', [])]; need(subs, 'اختر مادة واحدة على الأقل')
    minutes = max(20, min(int(b.get('minutes', 60)), 600)); per_day = max(1, minutes // 30)
    days = 14
    if b.get('exam_date'):
        try: days = max(1, min(14, (datetime.date.fromisoformat(b['exam_date']) - datetime.date.fromisoformat(t)).days))
        except ValueError: raise ApiError('تاريخ غير صحيح')
    weak = {w['chapter_id'] for w in stats(db, uid)['weak']}
    todo = []
    for sid in subs:
        for l in rows(db, '''SELECT l.id,l.title,c.id cid,s.name sname FROM lessons l JOIN chapters c ON c.id=l.chapter_id JOIN subjects s ON s.id=c.subject_id
                             WHERE s.id=? AND l.id NOT IN (SELECT lesson_id FROM lesson_progress WHERE uid=? AND done=1) ORDER BY c.sort,l.sort,l.id''', (sid, uid)):
            todo.append(l)
    todo.sort(key=lambda l: l['cid'] not in weak)
    db.execute('DELETE FROM tasks WHERE uid=? AND done=0 AND day>=?', (uid, t))
    n = 0
    for d in range(days):
        day = add_days(t, d)
        for _ in range(per_day):
            if todo:
                l = todo.pop(0); db.execute('INSERT INTO tasks(uid,title,day,kind,ref) VALUES(?,?,?,?,?)', (uid, f"{l['sname']}: درس «{l['title']}»", day, 'lesson', l['id'])); n += 1
        sname = row(db, 'SELECT name FROM subjects WHERE id=?', (subs[d % len(subs)],))['name']
        db.execute('INSERT INTO tasks(uid,title,day,kind,ref) VALUES(?,?,?,?,?)', (uid, f'{sname}: حل 5 أسئلة تدريبية ثم راجع أخطاءك', day, 'practice', subs[d % len(subs)])); n += 1
    return {'created': n, 'days': days, 'unscheduled_lessons': len(todo)}

def h_tasks(c):
    a = c['args']; return rows(c['db'], 'SELECT * FROM tasks WHERE uid=? AND day>=? AND day<=? ORDER BY day,id', (c['user']['id'], a.get('from', add_days(today(), -30)), a.get('to', add_days(today(), 30))))

def h_task_toggle(c, tid):
    db = c['db']; t = row(db, 'SELECT * FROM tasks WHERE id=? AND uid=?', (int(tid), c['user']['id'])); need(t, 'غير موجود', 404)
    d = 0 if t['done'] else 1; db.execute('UPDATE tasks SET done=? WHERE id=?', (d, t['id']))
    if d: add_event(db, c['user']['id'], f"T{t['id']}", 'task', t['id'], 3)
    return {'done': d}

def h_task_add(c):
    t = (c['body'].get('title') or '').strip()[:120]; need(t, 'اكتب عنوان المهمة')
    c['db'].execute('INSERT INTO tasks(uid,title,day,kind) VALUES(?,?,?,?)', (c['user']['id'], t, c['body'].get('day') or today(), 'custom')); return {'ok': True}

def h_plan_catchup(c):
    db = c['db']; uid = c['user']['id']; t = today()
    late = rows(db, 'SELECT id FROM tasks WHERE uid=? AND done=0 AND day<? ORDER BY day,id', (uid, t))
    for i, r in enumerate(late):  # توزيع المهام المتأخرة بمعدل 3 يومياً بدءاً من اليوم
        db.execute('UPDATE tasks SET day=?, late=1 WHERE id=?', (add_days(t, i // 3), r['id']))
    return {'moved': len(late)}

# --- ولي الأمر ---
def h_parent_link(c):
    need(c['user']['role'] == 'parent', 'للأولياء فقط', 403)
    need(rate_ok('pl:' + str(c['user']['id']), 10, 3600), 'محاولات كثيرة', 429)
    s = row(c['db'], "SELECT id,name FROM users WHERE code=? AND role='student'", ((c['body'].get('code') or '').strip().upper(),)); need(s, 'رمز الربط غير صحيح')
    c['db'].execute('INSERT OR IGNORE INTO parent_links(parent_id,student_id) VALUES(?,?)', (c['user']['id'], s['id'])); return {'student': s['name']}

def h_parent_children(c):
    need(c['user']['role'] == 'parent', 'للأولياء فقط', 403)
    out = []
    for s in rows(c['db'], 'SELECT u.id,u.name FROM parent_links p JOIN users u ON u.id=p.student_id WHERE p.parent_id=?', (c['user']['id'],)):
        s['stats'] = stats(c['db'], s['id']); out.append(s)
    return out

def h_student_links(c):
    return rows(c['db'], 'SELECT p.id,u.name FROM parent_links p JOIN users u ON u.id=p.parent_id WHERE p.student_id=?', (c['user']['id'],))

def h_student_unlink(c, lid):
    c['db'].execute('DELETE FROM parent_links WHERE id=? AND student_id=?', (int(lid), c['user']['id'])); return {'ok': True}

# --- المدرس الذكي (عبر الخادم فقط؛ المفتاح لا يصل للمتصفح) ---
AI_SYSTEM = ('أنت مدرس ذكي لطلاب السادس العلمي في العراق. اشرح بالعربية الفصحى المبسطة (ويمكن استخدام مصطلحات المنهج العراقي). '
             'حل المسائل خطوة بخطوة مع ذكر القانون المستخدم، وتحقق من الناتج. إذا لم تكن متأكداً من معلومة فقل ذلك صراحة. '
             'لا تنسب أسئلة إلى وزارة التربية. كن مختصراً ومشجعاً.')
def h_ai(c):
    key = os.environ.get('ANTHROPIC_API_KEY')
    need(key, 'المدرس الذكي غير مفعّل: لم يضف مسؤول المنصة مفتاح الخدمة (ANTHROPIC_API_KEY) بعد.', 503)
    need(rate_ok('ai:' + str(c['user']['id']), 30, 3600), 'وصلت للحد المسموح هذه الساعة، حاول لاحقاً', 429)
    msgs = [{'role': 'assistant' if m.get('role') == 'assistant' else 'user', 'content': str(m.get('content', ''))[:4000]} for m in c['body'].get('messages', [])[-10:]]
    need(msgs and msgs[-1]['role'] == 'user', 'اكتب سؤالك')
    sysm = AI_SYSTEM + (f" المادة الحالية: {c['body']['subject']}." if c['body'].get('subject') else '')
    req = urllib.request.Request(os.environ.get('AI_URL', 'https://api.anthropic.com/v1/messages'),
        data=json.dumps({'model': os.environ.get('AI_MODEL', 'claude-sonnet-4-6'), 'max_tokens': 1200, 'system': sysm, 'messages': msgs}).encode(),
        headers={'content-type': 'application/json', 'x-api-key': key, 'anthropic-version': '2023-06-01'})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=60))
        return {'text': ''.join(x.get('text', '') for x in d.get('content', []))}
    except Exception as e:
        print('[AI ERROR]', e, flush=True); raise ApiError('تعذّر الاتصال بخدمة الذكاء الاصطناعي حالياً', 502)

# --- الإدارة ---
ADMIN_T = {'subjects': ['name', 'icon', 'sort'], 'chapters': ['subject_id', 'title', 'sort'],
           'lessons': ['chapter_id', 'title', 'content', 'summary', 'sort'],
           'questions': ['subject_id', 'chapter_id', 'topic', 'kind', 'year', 'round', 'qtype', 'difficulty', 'text', 'options', 'answer', 'solution', 'source'],
           'announcements': ['title', 'body']}

def h_admin_list(c, t):
    need(t in ADMIN_T, 'غير موجود', 404)
    rs = rows(c['db'], f'SELECT * FROM {t} ORDER BY id DESC LIMIT 500')
    if t == 'questions':
        for r in rs: r['options'] = json.loads(r['options'] or '[]')
    return rs

def save_row(db, t, b):
    need(t in ADMIN_T, 'غير موجود', 404); vals = {}
    for k in ADMIN_T[t]:
        if k in b: vals[k] = json.dumps(b[k], ensure_ascii=False) if k == 'options' else b[k]
    if t == 'questions':
        need(vals.get('kind', 'practice') == 'practice', 'Retachi تقبل الأسئلة التدريبية الأصلية فقط')
        vals['kind'] = 'practice'
        need((vals.get('text') or '').strip(), 'نص السؤال مطلوب')
        if 'options' in b: need(isinstance(b['options'], list), 'الخيارات يجب أن تكون قائمة')
    if t == 'announcements': vals['created'] = now()
    need(vals, 'لا توجد حقول')
    if b.get('id'):
        db.execute(f"UPDATE {t} SET {','.join(k + '=?' for k in vals)} WHERE id=?", [*vals.values(), int(b['id'])]); return int(b['id'])
    return db.execute(f"INSERT INTO {t}({','.join(vals)}) VALUES({','.join('?' * len(vals))})", list(vals.values())).lastrowid

def h_admin_save(c, t): return {'id': save_row(c['db'], t, c['body'])}

def h_admin_import(c):
    t = c['body'].get('table'); rs = c['body'].get('rows')
    need(t in ('questions', 'lessons', 'chapters', 'announcements'), 'جدول غير مسموح بالاستيراد')
    need(isinstance(rs, list) and 0 < len(rs) <= 2000, 'الملف يجب أن يحوي قائمة من 1 إلى 2000 عنصر')
    for i, r in enumerate(rs, 1):
        try:
            need(isinstance(r, dict), 'عنصر غير صحيح'); r = {k: v for k, v in r.items() if k != 'id'}
            if t == 'questions': r['answer'] = str(r.get('answer', ''))
            save_row(c['db'], t, r)
        except ApiError as e: raise ApiError(f'العنصر رقم {i}: {e.msg} (لم يُحفظ شيء)')
    return {'imported': len(rs)}

def h_admin_del(c, t, rid):
    need(t in ADMIN_T, 'غير موجود', 404)
    c['db'].execute(f'DELETE FROM {t} WHERE id=?', (int(rid),)); return {'ok': True}

def h_admin_users(c):
    return rows(c['db'], 'SELECT id,name,ident,role,governorate,created FROM users ORDER BY id DESC LIMIT 500')

def h_admin_user_set(c, uid):
    r = c['body'].get('role'); need(r in ('student', 'parent', 'admin'), 'دور غير صحيح')
    need(int(uid) != c['user']['id'], 'لا يمكنك تغيير دورك بنفسك'); c['db'].execute('UPDATE users SET role=? WHERE id=?', (r, int(uid))); return {'ok': True}

def h_admin_user_del(c, uid):
    uid = int(uid); need(uid != c['user']['id'], 'لا يمكنك حذف حسابك')
    for t, col in (('events', 'uid'), ('lesson_progress', 'uid'), ('answered', 'uid'), ('attempts', 'uid'), ('tasks', 'uid'), ('resets', 'uid'), ('parent_links', 'parent_id'), ('parent_links', 'student_id'), ('users', 'id')):
        c['db'].execute(f'DELETE FROM {t} WHERE {col}=?', (uid,))
    return {'ok': True}

def h_admin_resets(c):
    return rows(c['db'], 'SELECT r.token,u.ident,u.name,r.exp FROM resets r JOIN users u ON u.id=r.uid WHERE r.exp>? ORDER BY r.exp DESC', (now(),))

def h_admin_curriculum_coverage(c):
    """تقرير تغطية المنهج الفعلي مقارنة بقاعدة البيانات، دون اعتبار الفصول التجريبية تغطية معتمدة."""
    catalog_path = os.path.join(ROOT, 'curriculum', 'chapter_catalog.json')
    with open(catalog_path, encoding='utf-8') as f:
        catalog = json.load(f)
    db = c['db']
    subjects = []
    total_topics = total_lessons = total_questions = 0
    covered_topics = topics_with_25 = 0
    for subject, topics in catalog.get('subjects', {}).items():
        s = row(db, 'SELECT id FROM subjects WHERE name=?', (subject,))
        chapters = rows(db, 'SELECT id,title FROM chapters WHERE subject_id=? ORDER BY sort,id', (s['id'],)) if s else []
        by_title = {x['title'].strip(): x['id'] for x in chapters}
        items = []
        for topic in topics:
            cid = by_title.get(topic.strip())
            lessons = db.execute('SELECT COUNT(*) FROM lessons WHERE chapter_id=?', (cid,)).fetchone()[0] if cid else 0
            questions = db.execute('SELECT COUNT(*) FROM questions WHERE chapter_id=? AND kind=?', (cid, 'practice')).fetchone()[0] if cid else 0
            complete = bool(cid and lessons > 0 and questions >= 25)
            items.append({'title': topic, 'chapter_id': cid, 'lessons': lessons, 'practice_questions': questions,
                          'target_questions': 25, 'status': 'مكتمل' if complete else ('فصل موجود ويحتاج استكمالاً' if cid else 'غير مربوط بقاعدة البيانات')})
            total_topics += 1; total_lessons += lessons; total_questions += questions
            if cid: covered_topics += 1
            if complete: topics_with_25 += 1
        subjects.append({'subject': subject, 'topics': len(topics), 'linked_topics': sum(1 for x in items if x['chapter_id']),
                         'complete_topics': sum(1 for x in items if x['status'] == 'مكتمل'), 'items': items})
    return {'grade': catalog.get('grade'), 'total_topics': total_topics, 'linked_topics': covered_topics,
            'complete_topics': topics_with_25, 'total_lessons': total_lessons, 'practice_questions': total_questions,
            'question_target_per_topic': 25, 'subjects': subjects,
            'note': 'لا يُحتسب أي فصل تجريبي أو سؤال غير مربوط بعنوان فصل المنهج ضمن التغطية المكتملة.'}

def h_admin_stats(c):
    db = c['db']; g = lambda s, a=(): db.execute(s, a).fetchone()[0]
    return {'students': g("SELECT COUNT(*) FROM users WHERE role='student'"), 'parents': g("SELECT COUNT(*) FROM users WHERE role='parent'"),
            'active_7d': g('SELECT COUNT(DISTINCT uid) FROM events WHERE ts>?', (now() - 7 * 86400,)), 'attempts': g('SELECT COUNT(*) FROM attempts'),
            'avg_percent': round(g('SELECT COALESCE(AVG(score*100.0/total),0) FROM attempts WHERE total>0')), 'lessons': g('SELECT COUNT(*) FROM lessons'),
            'questions': g('SELECT COUNT(*) FROM questions'), 'ai_enabled': bool(os.environ.get('ANTHROPIC_API_KEY'))}

# ---------- التوجيه ----------
R = lambda m, p, f, role='user': (m, re.compile('^' + p + '$'), f, role)
ROUTES = [
    R('POST', '/api/register', h_register, None), R('POST', '/api/login', h_login, None),
    R('POST', '/api/reset/request', h_reset_request, None), R('POST', '/api/reset/confirm', h_reset_confirm, None),
    R('GET', '/api/me', h_me), R('POST', '/api/profile', h_profile),
    R('GET', '/api/subjects', h_subjects), R('GET', r'/api/subjects/(\d+)', h_subject), R('GET', r'/api/lessons/(\d+)', h_lesson),
    R('GET', '/api/questions', h_questions), R('POST', '/api/check', h_check),
    R('POST', '/api/exam/start', h_exam_start), R('POST', '/api/exam/submit', h_exam_submit), R('GET', r'/api/attempts/(\d+)', h_attempt),
    R('POST', '/api/event', h_event), R('GET', '/api/stats', h_stats), R('GET', '/api/home', h_home),
    R('POST', '/api/plan/generate', h_plan_generate), R('POST', '/api/plan/catchup', h_plan_catchup),
    R('GET', '/api/tasks', h_tasks), R('POST', '/api/tasks', h_task_add), R('POST', r'/api/tasks/(\d+)/toggle', h_task_toggle),
    R('POST', '/api/parent/link', h_parent_link), R('GET', '/api/parent/children', h_parent_children),
    R('GET', '/api/my-parents', h_student_links), R('DELETE', r'/api/my-parents/(\d+)', h_student_unlink),
    R('POST', '/api/ai', h_ai),
    R('GET', '/api/admin/stats', h_admin_stats, 'admin'), R('GET', '/api/admin/curriculum-coverage', h_admin_curriculum_coverage, 'admin'), R('GET', '/api/admin/users', h_admin_users, 'admin'),
    R('POST', r'/api/admin/users/(\d+)', h_admin_user_set, 'admin'), R('DELETE', r'/api/admin/users/(\d+)', h_admin_user_del, 'admin'),
    R('GET', '/api/admin/resets', h_admin_resets, 'admin'),
    R('POST', '/api/admin/import', h_admin_import, 'admin'),
    R('GET', r'/api/admin/(\w+)', h_admin_list, 'admin'), R('POST', r'/api/admin/(\w+)', h_admin_save, 'admin'),
    R('DELETE', r'/api/admin/(\w+)/(\d+)', h_admin_del, 'admin'),
]

class H(BaseHTTPRequestHandler):
    server_version = 'SixthSci'
    def log_message(self, fmt, *a):
        if os.environ.get('DEBUG'): super().log_message(fmt, *a)

    def send_json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(b))); self.send_header('Cache-Control', 'no-store'); self.sec(); self.end_headers(); self.wfile.write(b)

    def sec(self):
        self.send_header('X-Content-Type-Options', 'nosniff'); self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src 'self'; object-src 'self'; base-uri 'self'")

    def do_GET(self): self.handle_any('GET')
    def do_POST(self): self.handle_any('POST')
    def do_PUT(self): self.handle_any('PUT')
    def do_DELETE(self): self.handle_any('DELETE')

    def handle_any(self, method):
        u = urlparse(self.path); path = u.path
        if path.startswith('/api/'): return self.api(method, path, u)
        if method != 'GET': return self.send_json({'error': 'غير مسموح'}, 405)
        return self.static(path)

    def static(self, path):
        base, rel = WEB, 'index.html' if path in ('/', '') else path.lstrip('/')
        full = os.path.realpath(os.path.join(base, rel))
        if not full.startswith(os.path.realpath(base) + os.sep) or not os.path.isfile(full):
            full = os.path.join(WEB, 'index.html') if base == WEB and '.' not in os.path.basename(rel) else None
        if not full or not os.path.isfile(full): return self.send_json({'error': 'غير موجود'}, 404)
        data = open(full, 'rb').read(); ct = mimetypes.guess_type(full)[0] or 'application/octet-stream'
        total = len(data); code = 200; rng = self.headers.get('Range')
        m = re.match(r'bytes=(\d*)-(\d*)$', rng or '')
        if m and (m.group(1) or m.group(2)):
            a = int(m.group(1)) if m.group(1) else max(0, total - int(m.group(2))); b = int(m.group(2)) if m.group(1) and m.group(2) else total - 1
            if a >= total or a > b: self.send_response(416); self.send_header('Content-Range', f'bytes */{total}'); self.end_headers(); return
            b = min(b, total - 1); data = data[a:b + 1]; code = 206
        self.send_response(code)
        if code == 206: self.send_header('Content-Range', f'bytes {a}-{b}/{total}')
        self.send_header('Accept-Ranges', 'bytes'); self.send_header('Content-Type', ct + ('; charset=utf-8' if ct.startswith('text/') or ct.endswith('javascript') or ct.endswith('json') else ''))
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-cache' if full.endswith(('sw.js', 'index.html')) else 'public, max-age=3600')
        self.sec(); self.end_headers(); self.wfile.write(data)

    def api(self, method, path, u):
        db = db_conn()
        try:
            try:
                n = int(self.headers.get('Content-Length') or 0)
                need(n <= 110 * 1024 * 1024, 'الملف كبير جداً', 413)
                body = json.loads(self.rfile.read(n) or b'{}') if n else {}
                need(isinstance(body, dict), 'طلب غير صحيح')
            except ValueError: raise ApiError('JSON غير صالح')
            args = {k: v[0] for k, v in parse_qs(u.query).items()}
            for m, rx, fn, role in ROUTES:
                mt = rx.match(path)
                if m == method and mt:
                    user = None
                    if role:
                        uid = read_token((self.headers.get('Authorization') or '')[7:])
                        user = row(db, 'SELECT * FROM users WHERE id=?', (uid,)) if uid else None
                        need(user, 'يرجى تسجيل الدخول', 401)
                        need(role != 'admin' or user['role'] == 'admin', 'ليست لديك صلاحية', 403)
                    ctx = {'db': db, 'body': body, 'args': args, 'user': user, 'ip': self.client_address[0]}
                    res = fn(ctx, *mt.groups()); db.commit(); return self.send_json(res)
            raise ApiError('غير موجود', 404)
        except ApiError as e:
            db.rollback(); self.send_json({'error': e.msg}, e.code)
        except Exception as e:
            db.rollback(); print('[ERROR]', repr(e), flush=True); self.send_json({'error': 'حدث خطأ في الخادم'}, 500)
        finally:
            db.close()

def init_db():
    db = db_conn(); db.executescript(SCHEMA)
    if not db.execute('SELECT 1 FROM subjects').fetchone():
        import seed; seed.run(db)
    if not db.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
        email = os.environ.get('ADMIN_EMAIL', 'admin@example.com').lower(); pw = os.environ.get('ADMIN_PASSWORD')
        generated = not pw
        if generated: pw = secrets.token_urlsafe(10)
        db.execute('INSERT INTO users(name,ident,pw,role,code,created) VALUES(?,?,?,?,?,?)', ('مسؤول المنصة', email, hash_pw(pw), 'admin', 'ADMIN0', now()))
        print(f'[ADMIN] تم إنشاء حساب المسؤول: {email}' + (f' | كلمة المرور المولدة (غيّرها): {pw}' if generated else ''), flush=True)
    db.commit(); db.close()

if __name__ == '__main__':
    init_db()
    print(f'الخادم يعمل على http://{HOST}:{PORT}', flush=True)
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
