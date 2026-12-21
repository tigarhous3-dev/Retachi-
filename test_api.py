"""اختبار تكاملي حقيقي: يشغّل الخادم على قاعدة مؤقتة ويختبر الوظائف عبر HTTP."""
import os, sys, json, subprocess, tempfile, time, urllib.request, urllib.error, base64, threading, http.server, socket
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(); sock=socket.socket(); sock.bind(('127.0.0.1',0)); PORT=sock.getsockname()[1]; sock.close()
env = dict(os.environ, DATA_DIR=tmp, PORT=str(PORT), HOST='127.0.0.1', ADMIN_EMAIL='boss@test.com', ADMIN_PASSWORD='AdminPass123', ANTHROPIC_API_KEY='', AI_URL='')
env.pop('ANTHROPIC_API_KEY')
srv = subprocess.Popen([sys.executable, os.path.join(ROOT, 'server.py')], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
B = f'http://127.0.0.1:{PORT}'; ok_n = fail_n = 0
for _ in range(50):
    try:
        urllib.request.urlopen(B + '/', timeout=0.2).close(); break
    except Exception: time.sleep(0.1)
else:
    raise RuntimeError('الخادم لم يبدأ: ' + str(srv.poll()))
def call(m, p, body=None, tok=None):
    h = {'Content-Type': 'application/json'}; 
    if tok: h['Authorization'] = 'Bearer ' + tok
    r = urllib.request.Request(B + p, method=m, headers=h, data=json.dumps(body).encode() if body is not None else None)
    try:
        x = urllib.request.urlopen(r); return x.status, json.loads(x.read() or b'{}')
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
def T(name, cond, extra=''):
    global ok_n, fail_n
    if cond: ok_n += 1; print('PASS', name)
    else: fail_n += 1; print('FAIL', name, extra)
try:
    c, r = urllib.request.urlopen(B + '/').status, None; T('الصفحة الرئيسية تُخدَم', c == 200)
    for f in ('/app.js', '/style.css', '/sw.js', '/manifest.json', '/icons/icon-192.png', '/icons/icon.svg'):
        T('ملف ساكن ' + f, urllib.request.urlopen(B + f).status == 200)
    T('منع الوصول لقاعدة البيانات', call('GET', '/../data/platform.db')[0] in (404,) )
    s, _ = call('GET', '/api/subjects'); T('API يتطلب تسجيل دخول', s == 401)
    s, r = call('POST', '/api/register', {'name': 'طالب', 'ident': '07701234567', 'password': 'short'}); T('رفض كلمة مرور قصيرة', s == 400)
    s, r = call('POST', '/api/register', {'name': 'طالب', 'ident': 'bad', 'password': 'password123'}); T('رفض معرّف غير صالح', s == 400)
    s, r = call('POST', '/api/register', {'name': 'علي', 'ident': '07701234567', 'password': 'password123', 'governorate': 'بغداد'}); T('تسجيل طالب', s == 200 and r.get('token'))
    tok = r['token']; code = r['user']['code']
    s, r2 = call('POST', '/api/register', {'name': 'علي', 'ident': '07701234567', 'password': 'password123'}); T('منع تكرار الحساب', s == 400)
    s, r = call('POST', '/api/login', {'ident': '07701234567', 'password': 'wrongwrong'}); T('رفض كلمة مرور خاطئة', s == 401)
    s, r = call('POST', '/api/login', {'ident': '07701234567', 'password': 'password123'}); T('تسجيل دخول', s == 200)
    s, subs = call('GET', '/api/subjects', tok=tok); T('7 مواد', s == 200 and len(subs) == 7)
    counts=[]
    for subx in subs:
        ssx, qx = call('GET', f"/api/questions?subject={subx['id']}&limit=100", tok=tok); counts.append(len(qx) if ssx == 200 else 0)
    T('25 سؤالاً تدريبياً لكل فصل تجريبي', counts == [25]*7, counts)
    s, sd = call('GET', '/api/subjects/1', tok=tok); T('صفحة مادة', s == 200 and sd['chapters'] and 'books' not in sd)
    lid = sd['chapters'][0]['lessons'][0]['id']
    s, l = call('GET', f'/api/lessons/{lid}', tok=tok); T('قراءة درس', s == 200 and l['content'])
    s, ev = call('POST', '/api/event', {'events': [{'type': 'time', 'lesson_id': lid, 'seconds': 120, 'cid': 'x1'}, {'type': 'lesson_done', 'lesson_id': lid, 'cid': 'x2'}]}, tok); T('تسجيل نشاط', s == 200)
    call('POST', '/api/event', {'events': [{'type': 'lesson_done', 'lesson_id': lid, 'cid': 'x2'}, {'type': 'time', 'lesson_id': lid, 'seconds': 120, 'cid': 'x1'}]}, tok)
    s, st = call('GET', '/api/stats', tok=tok); T('النقاط لا تتكرر + الوقت لا يتكرر', st['points'] == 10 and st['minutes'] == 2, st)
    T('سلسلة الأيام', st['streak'] == 1)
    s, qs = call('GET', '/api/questions?subject=1', tok=tok); T('جلب أسئلة دون الإجابة', s == 200 and qs and 'answer' not in qs[0])
    s, ck = call('POST', '/api/check', {'qid': qs[0]['id'], 'choice': '1'}, tok); T('تصحيح سؤال صحيح', ck['correct'] is True and ck['solution'])
    s, ck = call('POST', '/api/check', {'qid': qs[1]['id'], 'choice': '1'}, tok); T('تصحيح سؤال خاطئ', ck['correct'] is False)
    s, ex = call('POST', '/api/exam/start', {'subject_id': 1, 'etype': 'daily'}, tok); T('بدء اختبار', s == 200 and ex['questions'] and ex['minutes'] >= 1)
    s, subjects = call('GET', '/api/subjects', tok=tok); T('سبع مواد دراسية', s == 200 and len(subjects) == 7)
    s, allq = call('GET', '/api/questions?subject=1&limit=100', tok=tok); T('بنك الأسئلة تدريبي فقط', s == 200 and all(q.get('kind') == 'practice' for q in allq))
    # نجيب أول سؤال صحيحاً: نجرب جميع الخيارات عبر الإدارة لاحقاً
    s, adm = call('POST', '/api/login', {'ident': 'boss@test.com', 'password': 'AdminPass123'}); T('دخول المسؤول', s == 200 and adm['user']['role'] == 'admin'); at = adm['token']
    s, _ = call('GET', '/api/admin/stats', tok=tok); T('الطالب لا يدخل الإدارة', s == 403)
    s, cov = call('GET', '/api/admin/curriculum-coverage', tok=at); T('تقرير تغطية المنهج يميز الفصول الفعلية عن التجريبية', s == 200 and cov['total_topics'] >= 40 and cov['complete_topics'] == 0 and len(cov['subjects']) == 7, cov)
    s, _ = call('GET', '/api/admin/curriculum-coverage', tok=tok); T('تقرير التغطية محمي بصلاحية الإدارة', s == 403)
    s, a = call('GET', '/api/admin/questions', tok=at); answers = {q['id']: q['answer'] for q in a}
    s, sub = call('POST', '/api/exam/submit', {'etype': 'daily', 'subject_id': 1, 'qids': [q['id'] for q in ex['questions']], 'answers': {str(q['id']): answers[q['id']] for q in ex['questions']}, 'seconds': 30}, tok)
    T('تصحيح اختبار كامل 100%', s == 200 and sub['percent'] == 100 and sub['pass'], sub)
    s, hist = call('GET', f"/api/attempts/{sub['attempt_id']}", tok=tok); T('حفظ سجل الاختبار', s == 200 and hist['total'] == len(ex['questions']))
    s, r = call('POST', '/api/admin/lessons', {'chapter_id': 1, 'title': 'درس جديد', 'content': 'نص', 'summary': 'ملخص'}, at); T('إضافة درس دون برمجة', s == 200)
    # خطة
    s, p = call('POST', '/api/plan/generate', {'subjects': [1, 2], 'minutes': 60}, tok); T('توليد خطة', s == 200 and p['created'] > 0, p)
    s, tasks = call('GET', '/api/tasks', tok=tok); T('جلب المهام', len(tasks) == p['created'])
    s, tg = call('POST', f"/api/tasks/{tasks[0]['id']}/toggle", {}, tok); T('تأشير مهمة', tg['done'] == 1)
    s, cu = call('POST', '/api/plan/catchup', {}, tok); T('خطة تعويضية', s == 200)
    s, imp = call('POST', '/api/admin/import', {'table': 'questions', 'rows': [{'subject_id': 2, 'chapter_id': 2, 'text': 'س1', 'options': ['أ', 'ب'], 'answer': 1}, {'subject_id': 2, 'chapter_id': 2, 'text': 'س2', 'options': ['أ', 'ب'], 'answer': '2'}]}, at); T('استيراد جماعي', s == 200 and imp['imported'] == 2)
    s, _ = call('POST', '/api/admin/import', {'table': 'users', 'rows': [{'name': 'x'}]}, at); T('منع استيراد جداول حساسة', s == 400)
    # ولي أمر
    s, pr = call('POST', '/api/register', {'name': 'أبو علي', 'ident': 'parent@test.com', 'password': 'password123', 'role': 'parent'}); pt = pr['token']
    s, _ = call('POST', '/api/parent/link', {'code': 'ZZZZZZ'}, pt); T('رمز ربط خاطئ', s == 400)
    s, _ = call('POST', '/api/parent/link', {'code': code}, pt); T('ربط ولي الأمر', s == 200)
    s, ch = call('GET', '/api/parent/children', tok=pt); T('ولي الأمر يرى تقدم الابن', s == 200 and ch[0]['stats']['points'] >= 10)
    s, _ = call('GET', '/api/parent/children', tok=tok); T('الطالب لا يستعمل واجهة الولي', s == 403)
    s, _ = call('GET', '/api/stats', tok=pt); T('إحصاءات الولي الخاصة به فقط', s == 200)
    s, lk = call('GET', '/api/my-parents', tok=tok); call('DELETE', f"/api/my-parents/{lk[0]['id']}", tok=tok); s, ch = call('GET', '/api/parent/children', tok=pt); T('الطالب يلغي الربط', ch == [])
    # استعادة كلمة المرور
    call('POST', '/api/reset/request', {'ident': '07701234567'}); s, rs = call('GET', '/api/admin/resets', tok=at); T('رمز الاستعادة يصل للمسؤول', len(rs) == 1)
    s, _ = call('POST', '/api/reset/confirm', {'token': rs[0]['token'], 'password': 'newpassword99'}); s, r = call('POST', '/api/login', {'ident': '07701234567', 'password': 'newpassword99'}); T('استعادة كلمة المرور', s == 200)
    # الذكاء الاصطناعي بدون مفتاح
    s, r = call('POST', '/api/ai', {'messages': [{'role': 'user', 'content': 'مرحبا'}]}, tok); T('المدرس الذكي يعلن أنه غير مفعّل بصدق دون مفتاح', s == 503 and 'غير مفعّل' in r['error'])
    # توكن مزوّر
    s, _ = call('GET', '/api/stats', tok=('A' if tok[0] != 'A' else 'B') + tok[1:]); T('رفض توكن مزوّر', s == 401)
    # حقن
    s, r = call('POST', '/api/register', {'name': '<script>alert(1)</script>', 'ident': 'x@y.com', 'password': 'password123'}); T('الاسم يُخزَّن نصاً (الواجهة تهرّب HTML)', s == 200)
    s, r = call('POST', '/api/login', {'ident': "' OR 1=1 --", 'password': 'x'}); T('مقاوم لحقن SQL', s == 401)
    s, _ = call('DELETE', '/api/admin/users/9999', tok=at); T('حذف مستخدم غير موجود لا يكسر الخادم', s == 200)
finally:
    srv.terminate(); print(f'\n{ok_n} نجح، {fail_n} فشل')
    out = srv.stdout.read()
    if 'ERROR' in out: print('--- أخطاء الخادم ---\n' + out)
    sys.exit(1 if fail_n else 0)
