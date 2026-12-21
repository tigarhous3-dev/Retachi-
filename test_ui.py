"""اختبار واجهة الهاتف عبر Chromium/Playwright دون كتب أو أسئلة وزارية."""
import os, sys, subprocess, tempfile, time, socket, urllib.request
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp=tempfile.mkdtemp(prefix='retachi-ui-')
sock=socket.socket(); sock.bind(('127.0.0.1',0)); PORT=sock.getsockname()[1]; sock.close()
env=dict(os.environ,DATA_DIR=tmp,PORT=str(PORT),HOST='127.0.0.1',ADMIN_EMAIL='boss@test.com',ADMIN_PASSWORD='AdminPass123')
env.pop('ANTHROPIC_API_KEY',None)
srv=subprocess.Popen([sys.executable,os.path.join(ROOT,'server.py')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
B=f'http://127.0.0.1:{PORT}'; results=[]; errors=[]
for _ in range(60):
    try: urllib.request.urlopen(B,timeout=.2).close(); break
    except Exception: time.sleep(.1)
else: raise RuntimeError('الخادم لم يبدأ')
def T(name,ok): results.append(bool(ok)); print(('PASS' if ok else 'FAIL'),name)
try:
  with sync_playwright() as p:
    br=p.chromium.launch(); ctx=br.new_context(viewport={'width':390,'height':820},locale='ar-IQ'); pg=ctx.new_page()
    pg.on('pageerror',lambda e:errors.append(str(e)))
    pg.goto(B); pg.wait_for_selector('text=تسجيل الدخول'); T('صفحة الدخول واتجاه RTL',pg.evaluate('document.documentElement.dir')=='rtl')
    pg.click('text=إنشاء حساب جديد'); pg.fill('[name=name]','سارة'); pg.fill('[name=ident]','sara@test.com'); pg.fill('[name=password]','password123'); pg.click('form button.btn'); pg.wait_for_selector('text=مرحباً سارة'); T('إنشاء حساب طالب',True)
    pg.click('#bottom a[href="#/subjects"]'); pg.wait_for_selector('text=المواد الدراسية'); T('عرض المواد السبع',pg.locator('.tile').count()==7)
    pg.click('.tile >> nth=0'); pg.wait_for_selector('text=أسئلة تدريبية'); pg.click('text=أسئلة تدريبية'); pg.wait_for_selector('.opt'); T('عرض بنك الأسئلة التدريبية',pg.locator('[data-q]').count()==25)
    pg.click('.opt >> nth=0'); pg.wait_for_selector('.sol'); T('الإجابة والشرح',True)
    pg.click('#bottom a[href="#/exams"]'); pg.wait_for_selector('#et'); T('أنواع الاختبار لا تتضمن الوزاري', 'وزاري' not in pg.locator('#et').inner_text())
    pg.select_option('#et','daily'); pg.click('text=ابدأ'); pg.wait_for_selector('#tm'); pg.click('.opt >> nth=0'); pg.click('text=إنهاء وتصحيح'); pg.wait_for_selector('text=تحليل نقاط القوة والضعف'); T('اختبار وتصحيح وعرض النتيجة',True)
    pg.evaluate('localStorage.clear()'); pg.goto(B+'/#/login'); pg.reload(); pg.fill('[name=ident]','boss@test.com'); pg.fill('[name=password]','AdminPass123'); pg.click('form button.btn'); pg.wait_for_selector('text=مرحباً مسؤول'); pg.goto(B+'/#/admin'); pg.wait_for_selector('text=لوحة الإدارة'); T('فتح لوحة الإدارة',True)
    pg.click('button:has-text("الأسئلة")'); pg.wait_for_selector('text=إضافة (الأسئلة)'); T('إدارة بنك الأسئلة',True)
    T('لا توجد تبويبات كتب أو وزاري', 'الكتب' not in pg.locator('.tabs').inner_text() and 'وزاري' not in pg.locator('.tabs').inner_text())
    T('لا أخطاء JavaScript أثناء الاختبار',len(errors)==0)
    br.close()
finally:
    srv.terminate(); srv.wait(timeout=5)
print(f'{sum(results)}/{len(results)} اختبارات واجهة ناجحة')
sys.exit(0 if all(results) and not errors else 1)
