'use strict';
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const P=s=>esc(s).split(/\n+/).map(x=>`<p>${x}</p>`).join('');
const S={token:localStorage.getItem('token'),me:JSON.parse(localStorage.getItem('me')||'null')};
const EXN={daily:'اختبار يومي',weekly:'اختبار أسبوعي',monthly:'اختبار شهري',chapter:'اختبار فصل',comprehensive:'اختبار شامل للمادة'};
const GOV=['بغداد','نينوى','البصرة','ذي قار','الأنبار','أربيل','السليمانية','دهوك','كركوك','ديالى','صلاح الدين','بابل','كربلاء','النجف','واسط','ميسان','المثنى','القادسية','حلبجة'];
const MOT=['أحسنت! كل درس يقرّبك من هدفك.','استمر، الإصرار يصنع المتفوقين.','خطوة صغيرة اليوم تعني نتيجة كبيرة غداً.','عمل رائع، حافظ على سلسلتك!','المراجعة المنتظمة سرّ النجاح.'];
const mot=()=>MOT[Math.floor(Math.random()*MOT.length)];
const todayStr=()=>new Date(Date.now()+3*3600e3).toISOString().slice(0,10);
let cleanups=[];

/* ---------- أصوات مولّدة برمجياً (Web Audio) ---------- */
const Snd={vol:parseFloat(localStorage.getItem('vol')??'0.6'),on:localStorage.getItem('snd')!=='0',ctx:null,
 N:{open:[[523,.12],[659,.12],[784,.3]],read:[[440,.1],[587,.2]],right:[[660,.1],[880,.2]],wrong:[[220,.18,'sawtooth'],[185,.3,'sawtooth']],lesson:[[523,.1],[659,.1],[784,.1],[1046,.3]],exam:[[392,.15],[523,.15],[659,.15],[784,.35]],badge:[[784,.1],[988,.1],[1175,.1],[1568,.4]]},
 play(n){if(!this.on||this.vol<=0)return;try{this.ctx=this.ctx||new (window.AudioContext||window.webkitAudioContext)();const c=this.ctx;let t=c.currentTime+.02;
  for(const [f,d,type] of this.N[n]||[]){const o=c.createOscillator(),g=c.createGain();o.type=type||'sine';o.frequency.value=f;g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(this.vol*.4,t+.02);g.gain.exponentialRampToValueAtTime(.001,t+d);o.connect(g).connect(c.destination);o.start(t);o.stop(t+d+.05);t+=d}}catch{}}};
let opened=false;addEventListener('pointerdown',()=>{if(!opened){opened=true;Snd.play('open')}},{once:true});

/* ---------- أدوات ---------- */
function toast(m,bad){const t=$('#toast');t.textContent=m;t.className='show'+(bad?' bad':'');clearTimeout(toast.h);toast.h=setTimeout(()=>t.className='',2800)}
async function api(path,o={}){
 let r;try{r=await fetch('/api'+path,{method:o.method||'GET',headers:{'Content-Type':'application/json',...(S.token?{Authorization:'Bearer '+S.token}:{})},body:o.body?JSON.stringify(o.body):void 0})}catch{throw new Error('لا يوجد اتصال بالإنترنت')}
 let d={};try{d=await r.json()}catch{}
 if(r.status===401&&S.token&&!path.startsWith('/login')){logout();throw new Error(d.error||'انتهت الجلسة')}
 if(!r.ok)throw new Error(d.error||'حدث خطأ');return d}
function logout(){S.token=null;S.me=null;localStorage.removeItem('token');localStorage.removeItem('me');localStorage.removeItem('evq');if(window.caches)caches.delete('api-v1');location.hash='#/login'}
const view=h=>{$('#app').innerHTML=h;scrollTo(0,0)};
const pct=(a,b)=>b?Math.round(a*100/b):0;
const bar=p=>`<div class="bar" role="progressbar" aria-valuenow="${p}" aria-valuemin="0" aria-valuemax="100"><i style="width:${p}%"></i></div>`;
const fmtDate=ts=>new Date(ts*1000).toLocaleDateString('ar-IQ');

/* ---------- طابور الأحداث (مزامنة عند عودة الإنترنت) ---------- */
const qget=()=>JSON.parse(localStorage.getItem('evq')||'[]');
function track(ev){ev.cid=ev.cid||'c'+Date.now()+Math.random().toString(36).slice(2,7);const q=qget();q.push(ev);localStorage.setItem('evq',JSON.stringify(q));flushQ()}
async function flushQ(){const q=qget();if(!q.length||!S.token||!navigator.onLine)return;
 try{const r=await api('/event',{method:'POST',body:{events:q}});const d=new Set(r.synced);localStorage.setItem('evq',JSON.stringify(qget().filter(e=>!d.has(e.cid))))}catch{}}
const setOff=()=>{$('#offline').hidden=navigator.onLine};addEventListener('online',()=>{setOff();flushQ()});addEventListener('offline',setOff);

/* ---------- الإجراءات (تفويض الأحداث) ---------- */
const acts={};
document.addEventListener('click',e=>{const a=e.target.closest('[data-act]');if(a&&acts[a.dataset.act]){e.preventDefault();acts[a.dataset.act](a,e)}});
document.addEventListener('submit',e=>{const f=e.target.closest('form[data-submit]');if(f){e.preventDefault();acts[f.dataset.submit](f)}});
acts.theme=()=>{const d=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=d;localStorage.setItem('theme',d)};
acts.sound=()=>{Snd.on=!Snd.on;localStorage.setItem('snd',Snd.on?'1':'0');$('#soundBtn').textContent=Snd.on?'🔊':'🔇';if(Snd.on)Snd.play('right')};
document.documentElement.dataset.theme=localStorage.getItem('theme')||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');
$('#soundBtn').textContent=Snd.on?'🔊':'🔇';

/* ---------- الراوتر ---------- */
const routes=[[/^#\/?$/,home],[/^#\/login$/,loginPage],[/^#\/register$/,registerPage],[/^#\/reset$/,resetPage],[/^#\/subjects$/,subjects],[/^#\/subject\/(\d+)$/,subject],[/^#\/lesson\/(\d+)$/,lesson],
 [/^#\/practice\/(\d+)$/,practice],[/^#\/exams$/,exams],[/^#\/exam-run$/,examRun],[/^#\/attempt\/(\d+)$/,attemptPage],[/^#\/tutor$/,tutor],[/^#\/curriculum$/,curriculum],[/^#\/resources$/,resources],[/^#\/filters$/,filtersPage],[/^#\/flashcards$/,flashcards],
 [/^#\/plan$/,plan],[/^#\/progress$/,progress],[/^#\/profile$/,profile],[/^#\/parent$/,parent],[/^#\/more$/,more],[/^#\/admin$/,admin]];
async function route(){
 cleanups.forEach(f=>{try{f()}catch{}});cleanups=[];
 const h=location.hash||'#/';
 if(!S.token&&!/^#\/(login|register|reset)$/.test(h)){location.hash='#/login';return}
 $('#bottom').hidden=!S.token;
 $$('#bottom a').forEach(a=>a.classList.toggle('on',(h.startsWith('#/'+a.dataset.n)||(a.dataset.n==='home'&&h==='#/')||(a.dataset.n==='more'&&/plan|progress|profile|admin|parent/.test(h)))));
 for(const [rx,fn] of routes){const m=h.match(rx);if(m){try{await fn(...m.slice(1))}catch(e){view(`<div class="card"><h2>تعذّر التحميل</h2><p>${esc(e.message)}</p><a class="btn sec" href="#/">الرئيسية</a></div>`)}return}}
 view('<div class="card"><h2>الصفحة غير موجودة</h2><a class="btn" href="#/">الرئيسية</a></div>')}
addEventListener('hashchange',route);
if('serviceWorker'in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});

/* ---------- الدخول والتسجيل ---------- */
function authLayout(t,body){view(`<div class="hero center"><h1>Retachi – منصة السادس العلمي العراقي</h1><p class="muted">منصة مجانية لجميع الطلاب</p></div><div class="card"><h2>${t}</h2>${body}</div>`)}
function loginPage(){authLayout('تسجيل الدخول',`<form data-submit="login"><label for="i">البريد الإلكتروني أو رقم الهاتف</label><input id="i" name="ident" autocomplete="username" required><label for="p">كلمة المرور</label><input id="p" name="password" type="password" autocomplete="current-password" required><p><button class="btn">دخول</button></p></form><p class="small"><a href="#/register">إنشاء حساب جديد</a> · <a href="#/reset">نسيت كلمة المرور؟</a></p>`)}
function registerPage(){authLayout('إنشاء حساب',`<form data-submit="register"><label for="n">الاسم</label><input id="n" name="name" required><label for="i">البريد الإلكتروني أو رقم الهاتف (07xxxxxxxxx)</label><input id="i" name="ident" autocomplete="username" required><label for="p">كلمة المرور (8 أحرف فأكثر)</label><input id="p" name="password" type="password" minlength="8" autocomplete="new-password" required><label for="r">نوع الحساب</label><select id="r" name="role"><option value="student">طالب – السادس العلمي</option><option value="parent">ولي أمر</option></select><label for="g">المحافظة (اختياري)</label><select id="g" name="governorate"><option value="">—</option>${GOV.map(g=>`<option>${g}</option>`).join('')}</select><p class="small muted">لا يوجد رمز تحقق SMS حالياً (الخدمة غير مفعّلة).</p><p><button class="btn">إنشاء الحساب</button></p></form><p class="small"><a href="#/login">لدي حساب</a></p>`)}
function resetPage(){authLayout('استعادة كلمة المرور',`<form data-submit="resetReq"><label for="i">البريد أو الهاتف المسجَّل</label><input id="i" name="ident" required><p><button class="btn">طلب رمز</button></p></form><p class="small muted">لا تتوفر خدمة SMS/بريد، لذا يصل الرمز إلى مسؤول المنصة ليسلّمه لك.</p><hr><form data-submit="resetOk"><label for="t">الرمز</label><input id="t" name="token" required><label for="np">كلمة المرور الجديدة</label><input id="np" name="password" type="password" minlength="8" required><p><button class="btn sec">تغيير كلمة المرور</button></p></form>`)}
const fd=f=>Object.fromEntries(new FormData(f));
async function doAuth(path,f){try{const r=await api(path,{method:'POST',body:fd(f)});S.token=r.token;S.me=r.user;localStorage.setItem('token',r.token);localStorage.setItem('me',JSON.stringify(r.user));location.hash=r.user.role==='parent'?'#/parent':'#/';flushQ()}catch(e){toast(e.message,1)}}
acts.login=f=>doAuth('/login',f);acts.register=f=>doAuth('/register',f);
acts.resetReq=async f=>{try{toast((await api('/reset/request',{method:'POST',body:fd(f)})).message)}catch(e){toast(e.message,1)}};
acts.resetOk=async f=>{try{await api('/reset/confirm',{method:'POST',body:fd(f)});toast('تم تغيير كلمة المرور');location.hash='#/login'}catch(e){toast(e.message,1)}};

/* ---------- الرئيسية ---------- */
function checkBadges(s){const k='badges_'+S.me.id,old=JSON.parse(localStorage.getItem(k)||'null');if(old){const n=s.badges.filter(x=>!old.includes(x));if(n.length){Snd.play('badge');toast('🏅 شارة جديدة: '+n.join('، '))}}localStorage.setItem(k,JSON.stringify(s.badges))}
async function home(){
 if(S.me.role==='parent'){location.hash='#/parent';return}
 const d=await api('/home'),s=d.stats;checkBadges(s);
 view(`<div class="hero"><h1>مرحباً ${esc(S.me.name)}</h1><p>${mot()}</p><div class="row sp small"><span>المستوى ${s.level}: <b>${esc(s.level_name)}</b></span><span>⭐ ${s.points} نقطة</span><span>🔥 ${s.streak} يوم</span></div>${bar(s.next_level_at?pct(s.points%100,100):100)}</div>
 ${d.announcements.map(a=>`<div class="card"><b>📢 ${esc(a.title)}</b><p>${esc(a.body)}</p></div>`).join('')}
 <div class="card"><h2>مهام اليوم والمتأخرة</h2>${d.tasks.length?d.tasks.map(t=>taskRow(t,d.today)).join(''):'<p class="muted">لا مهام معلّقة. <a href="#/plan">أنشئ خطتك الدراسية</a></p>'}</div>
 ${s.weak.length?`<div class="card"><h2>تحتاج مراجعة</h2>${s.weak.map(w=>`<p>${esc(w.subject)} – ${esc(w.title)} (نسبتك ${w.accuracy}%)</p>`).join('')}</div>`:''}
 <div class="grid"><a class="tile" href="#/subjects"><b>📚</b>المواد</a><a class="tile" href="#/exams"><b>📝</b>اختبار</a><a class="tile" href="#/progress"><b>📈</b>تقدمي</a><a class="tile" href="#/curriculum"><b>🗂️</b>خريطة المنهج</a><a class="tile" href="#/resources"><b>📚</b>مكتبة المراجعات</a><a class="tile" href="#/filters"><b>🎯</b>قسم المرشحات</a><a class="tile" href="#/flashcards"><b>🃏</b>بطاقات المراجعة</a></div>`)}
const taskRow=(t,today)=>`<label class="inline" style="padding:6px 0"><input type="checkbox" data-act="toggleTask" data-id="${t.id}" ${t.done?'checked':''}><span class="${t.done?'done':''}">${esc(t.title)} ${t.day<today&&!t.done?'<span class="badge" style="background:var(--badbg);color:var(--bad)">متأخرة</span>':''}</span></label>`;
acts.toggleTask=async a=>{try{const r=await api(`/tasks/${a.dataset.id}/toggle`,{method:'POST',body:{}});if(r.done){Snd.play('lesson');toast(mot())}a.nextElementSibling.classList.toggle('done',!!r.done)}catch(e){toast(e.message,1);a.checked=!a.checked}};

/* ---------- خريطة المنهج الرسمية ---------- */
async function curriculum(){
 const r=await fetch('/data/chapter_catalog.json');if(!r.ok)throw new Error('تعذر تحميل فهرس المنهج');const c=await r.json();
 const entries=Object.entries(c.subjects||{}),total=entries.reduce((n,[,v])=>n+v.length,0);
 let ss=[];try{ss=await api('/subjects')}catch{}
 const live=new Map(ss.map(x=>[x.name,x]));
 view(`<div class="hero"><span class="badge m">مرجع المنهج</span><h1>خريطة منهج السادس العلمي</h1><p class="muted">فهرس الوحدات والفصول المدرجة في المشروع. وجود الموضوع هنا لا يعني أن درسه أو ملخصه أو أسئلته قد اكتملت.</p><div class="grid"><div class="tile"><b>${entries.length}</b>مواد</div><div class="tile"><b>${total}</b>موضوعاً / وحدة مفهرسة</div><div class="tile"><b>25</b>سؤالاً أصلياً مستهدفاً لكل فصل</div></div></div>
 <div class="card"><h2>حالة التغطية الحالية</h2><p><span class="badge">الفهرس: متاح</span> <span class="badge">المحتوى: جزئي</span> <span class="badge">بنك الأسئلة: غير مكتمل</span></p><p class="small muted">الموجود حالياً في قاعدة التدريب: ${ss.reduce((n,x)=>n+(x.questions||0),0)} سؤالاً ضمن الفصول التمثيلية السبعة. الهدف 25 سؤالاً أصلياً لكل فصل فعلي، بأربعة خيارات وإجابة وشرح. لا توجد أسئلة وزارية أو منسوخة من الكتب.</p><label for="curriculumSearch">ابحث عن مادة أو فصل</label><input id="curriculumSearch" type="search" placeholder="مثال: المتسعات، الوراثة، التفاضل…" autocomplete="off"></div>
 <div id="curriculumList">${entries.map(([name,chapters])=>{const x=live.get(name);return `<section class="card curriculum-subject" data-curriculum-subject="${esc(name.toLowerCase())}"><h2>${esc(name)}</h2><p class="small muted">${chapters.length} موضوعاً / وحدة مفهرسة · ${x?`${x.questions||0} سؤال تدريبي متاح في قاعدة هذه المادة`:'لا توجد بيانات تدريبية مرتبطة بعد'}</p><ol>${chapters.map(t=>`<li data-curriculum-topic="${esc(t.toLowerCase())}">${esc(t)}</li>`).join('')}</ol></section>`}).join('')}</div>
 <div class="row"><a class="btn" href="#/subjects">المواد التفاعلية</a><a class="btn sec" href="#/tutor">المدرس الذكي</a></div>`);
 const input=$('#curriculumSearch');input.addEventListener('input',()=>{const q=input.value.trim().toLocaleLowerCase('ar');$$('[data-curriculum-subject]').forEach(card=>{let visible=0;card.querySelectorAll('li').forEach(li=>{const ok=!q||li.textContent.toLocaleLowerCase('ar').includes(q)||card.dataset.curriculumSubject.includes(q);li.hidden=!ok;if(ok)visible++});card.hidden=!!q&&!visible})});
}

/* ---------- مكتبة المراجعات والمصادر المساندة ---------- */
async function resources(){
 const r=await fetch('/data/supplemental_resources.json');if(!r.ok)throw new Error('تعذر تحميل مكتبة المراجعات');const d=await r.json();
 const subjects=[...new Set(d.resources.map(x=>x.subject))];
 view(`<div class="hero"><span class="badge m">مصادر مساندة</span><h1>${esc(d.title)}</h1><p class="muted">${d.resources.length} مصادر وصلت حديثاً. تعرض هذه الصفحة بيانات المصادر ومحاورها المستخرجة، ولا تعني أن جميع صفحاتها حُوّلت إلى دروس أو أسئلة.</p><div class="grid"><div class="tile"><b>${d.resources.length}</b>مصادر مسجلة</div><div class="tile"><b>${subjects.length}</b>مواد مرتبطة</div><div class="tile"><b>25</b>سؤالاً أصلياً مستهدفاً لكل فصل</div></div></div>
 <div class="card"><label for="resourceSearch">ابحث في المصادر ومحاورها</label><input id="resourceSearch" type="search" placeholder="مثال: المتسعات، الاستفهام، الثرموداينمك…"><label for="resourceSubject">تصفية حسب المادة</label><select id="resourceSubject"><option value="all">جميع المواد</option>${subjects.map(x=>`<option>${esc(x)}</option>`).join('')}</select><p class="small muted">${esc(d.policy)}</p></div>
 <div id="resourceList">${d.resources.map(x=>`<article class="card resource-card" data-subject="${esc(x.subject)}" data-search="${esc([x.title,x.author,x.subject,x.type,...x.highlights].join(' ').toLocaleLowerCase('ar'))}"><div class="row sp"><span class="badge">${esc(x.subject)}</span><span class="small muted">${x.pages} صفحة · ${x.year}</span></div><h2>${esc(x.title)}</h2><p class="small muted">إعداد: ${esc(x.author)} · ${esc(x.type)}</p><p>${esc(x.status)}</p><h3>المحاور المستخرجة</h3><ul>${x.highlights.map(h=>`<li>${esc(h)}</li>`).join('')}</ul><p class="small muted">موضع التحقق: ${esc(x.source_pages)}</p></article>`).join('')}</div>
 <div class="card"><h2>ضوابط إدخال المحتوى</h2><ul><li>المصادر المساندة لا تستبدل الكتاب المنهجي.</li><li>تُراجع المعلومات مع الفصل المناظر قبل اعتمادها.</li><li>بنك الأسئلة يبقى تدريبياً أصلياً: أربعة خيارات وإجابة صحيحة وشرح، دون نسخ أسئلة وزارية أو أسئلة الملازم.</li></ul></div>`);
 const q=$('#resourceSearch'),f=$('#resourceSubject');const apply=()=>{$$('.resource-card').forEach(c=>{const ok=(f.value==='all'||c.dataset.subject===f.value)&&(!q.value.trim()||c.dataset.search.includes(q.value.trim().toLocaleLowerCase('ar')));c.hidden=!ok})};q.addEventListener('input',apply);f.addEventListener('change',apply);
}

/* ---------- قسم المرشحات والمراجعة النهائية ---------- */
async function filtersPage(){
 const r=await fetch('/data/supplemental_resources.json');if(!r.ok)throw new Error('تعذر تحميل فهرس المرشحات');
 const d=await r.json();const items=d.resources.filter(x=>/مرشحات|مراجعة مركزة|مهمات|تعليلات/i.test(x.type+' '+x.title));
 const subjects=[...new Set(items.map(x=>x.subject))];
 view(`<div class="hero"><span class="badge m">Retachi · المراجعة النهائية</span><h1>قسم المرشحات</h1><p>مصادر المرشحات والمراجعات التي زوّدتنا بها، مرتبة حسب المادة. افتح كل مصدر وراجع محاوره مع الكتاب المنهجي.</p><div class="grid"><div class="tile"><b>${items.length}</b>مصادر مراجعة مفهرسة</div><div class="tile"><b>${subjects.length}</b>مواد</div><div class="tile"><b>AI</b>مساعد شرح ومراجعة</div></div></div>
 <div class="card"><label for="filterSubject">المادة</label><select id="filterSubject"><option value="all">جميع المواد</option>${subjects.map(x=>`<option>${esc(x)}</option>`).join('')}</select><label for="filterSearch">ابحث عن مرشح أو موضوع</label><input id="filterSearch" type="search" placeholder="مثال: الأدب، النصوص، كلاميات الفيزياء…"><p class="small muted">تنبيه: المرشحات توقعات ومراجعات تعليمية وليست ضماناً لورود السؤال في الامتحان.</p></div>
 <div id="filterList">${items.map(x=>`<article class="card filter-item" data-subject="${esc(x.subject)}" data-search="${esc([x.title,x.author,x.subject,x.type,...x.highlights].join(' ').toLocaleLowerCase('ar'))}"><div class="row sp"><span class="badge">${esc(x.subject)}</span><span class="small muted">${x.year||''}</span></div><h2>${esc(x.title)}</h2><p class="small muted">${esc(x.author)} · ${esc(x.type)}</p><p>${esc(x.status)}</p><h3>محاور المصدر المسجلة</h3><ul>${x.highlights.map(h=>`<li>${esc(h)}</li>`).join('')}</ul><p class="small muted">${esc(x.source_pages||'موضع الصفحات غير مفهرس بالكامل')}</p><a class="btn sec" href="#/resources">تفاصيل المصدر في المكتبة</a></article>`).join('')}</div>
 <div class="card"><h2>الأسئلة الوزارية</h2><p>بنك الأسئلة الوزارية المؤرشفة غير مفعّل حالياً؛ لم أضع أسئلة منسوبة للوزارة دون ملف وزاري موثق وسنة ودور وصفحة مصدر. يمكن استخدام المساعد الذكي لصناعة أسئلة تدريبية مشابهة مع تمييزها عن الوزاري.</p><a class="btn" href="#/tutor">اسأل المساعد التعليمي الذكي</a></div>`);
 const q=$('#filterSearch'),f=$('#filterSubject');const apply=()=>{$$('.filter-item').forEach(c=>c.hidden=!((f.value==='all'||c.dataset.subject===f.value)&&(!q.value.trim()||c.dataset.search.includes(q.value.trim().toLocaleLowerCase('ar')))))};q.addEventListener('input',apply);f.addEventListener('change',apply);
}

/* ---------- المواد والدروس ---------- */
async function subjects(){const ss=await api('/subjects');view(`<h1>المواد الدراسية</h1><div class="grid">${ss.map(s=>`<a class="tile" href="#/subject/${s.id}"><b>${esc(s.icon)}</b>${esc(s.name)}<div class="small muted">${s.lessons} درس · ${s.questions} سؤال</div></a>`).join('')}</div>`)}
async function subject(id){const d=await api('/subjects/'+id);
 view(`<h1>${esc(d.subject.icon)} ${esc(d.subject.name)}</h1><div class="row"><a class="btn" href="#/practice/${id}">أسئلة تدريبية</a><a class="btn sec" href="#/exams">اختبار</a></div><br>
 ${d.chapters.map(c=>`<div class="card list"><h2>${esc(c.title)}</h2>${c.lessons.map(l=>`<a class="item" href="#/lesson/${l.id}"><span>${esc(l.title)}</span><span>${l.done?'✅':'○'}</span></a>`).join('')||'<p class="muted">لا دروس بعد</p>'}</div>`).join('')||'<div class="card muted">لا فصول بعد. يضيفها المسؤول من لوحة الإدارة.</div>'}
 `)}
async function lesson(id){const l=await api('/lessons/'+id);let acc=0;
 const flush=()=>{if(acc>0){track({type:'time',lesson_id:+id,seconds:acc});acc=0}};
 const tk=setInterval(()=>{if(document.visibilityState==='visible'){acc++;if(acc>=60)flush()}},1000);cleanups.push(()=>{clearInterval(tk);flush()});Snd.play('read');
 view(`<a href="#/subject/${l.subject_id}">← ${esc(l.chapter)}</a><h1>${esc(l.title)}</h1><div class="card lesson">${P(l.content)}</div><div class="card"><h3>ملخص</h3>${P(l.summary||'—')}</div>
 <div class="row"><button class="btn" data-act="lessonDone" data-id="${id}" ${l.done?'disabled':''}>${l.done?'✅ أكملت هذا الدرس':'أكملت الدرس'}</button><a class="btn sec" href="#/practice/${l.subject_id}">تدرّب</a><a class="btn sec" href="#/tutor">اسأل المدرس</a></div>`)}
acts.lessonDone=a=>{track({type:'lesson_done',lesson_id:+a.dataset.id});Snd.play('lesson');toast('أحسنت! +10 نقاط. '+mot());a.disabled=true;a.textContent='✅ أكملت هذا الدرس'};

/* ---------- الأسئلة التدريبية ---------- */
const qBadge=q=>'<span class="badge">سؤال تدريبي أصلي</span>';
async function practice(sid){const d=await api('/subjects/'+sid);
 view(`<h1>أسئلة ${esc(d.subject.name)}</h1><div class="card"><div class="row"><select id="fk" aria-label="النوع"><option value="">كل الأنواع</option><option value="practice">تدريبي</option></select><select id="fc" aria-label="الفصل"><option value="">كل الفصول</option>${d.chapters.map(c=>`<option value="${c.id}">${esc(c.title)}</option>`).join('')}</select><select id="fd" aria-label="الصعوبة"><option value="">كل المستويات</option><option value="1">سهل</option><option value="2">متوسط</option><option value="3">صعب</option></select></div></div><div id="ql"></div>`);
 const load=async()=>{const p=new URLSearchParams({subject:sid,limit:100});[['kind','fk'],['chapter','fc'],['difficulty','fd']].forEach(([k,i])=>$('#'+i).value&&p.set(k,$('#'+i).value));
  const qs=await api('/questions?'+p);$('#ql').innerHTML=qs.map(q=>`<div class="card" data-q="${q.id}">${qBadge(q)} <span class="badge">${esc(q.topic||'')}</span><p><b>${esc(q.text)}</b></p>${q.options.map((o,i)=>`<button class="opt" data-act="answer" data-q="${q.id}" data-i="${i+1}">${esc(o)}</button>`).join('')}<div class="res"></div></div>`).join('')||'<div class="card muted">لا أسئلة بهذا الاختيار.</div>'};
 ['fk','fc','fd'].forEach(i=>$('#'+i).onchange=load);await load()}
acts.answer=async a=>{const card=a.closest('.card');if(card.dataset.done)return;try{const r=await api('/check',{method:'POST',body:{qid:+a.dataset.q,choice:a.dataset.i}});card.dataset.done=1;
 $$('.opt',card).forEach(b=>{if(b.dataset.i==r.answer)b.classList.add('right')});if(!r.correct)a.classList.add('wrong');Snd.play(r.correct?'right':'wrong');
 $('.res',card).innerHTML=`<p><b>${r.correct?'إجابة صحيحة ✓':'إجابة خاطئة ✗'}</b></p><div class="sol">${P(r.solution||'لا يوجد حل مفصّل بعد.')}</div>`}catch(e){toast(e.message,1)}};

/* ---------- الاختبارات ---------- */
let EX=null;
async function exams(){const ss=await api('/subjects');const d=await api('/subjects/'+ss[0].id);
 view(`<h1>الاختبارات</h1><div class="card"><label for="es">المادة</label><select id="es">${ss.map(s=>`<option value="${s.id}">${esc(s.name)} (${s.questions} سؤال تدريبي)</option>`).join('')}</select>
 <label for="et">نوع الاختبار</label><select id="et">${Object.entries(EXN).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select><div id="chw" hidden><label for="ec">الفصل</label><select id="ec"></select></div>
 <p class="small muted">الأسئلة تُرتَّب عشوائياً في كل مرة. جميع الأسئلة في Retachi تدريبية أصلية.</p><p><button class="btn" data-act="startExam">ابدأ</button></p></div>
 <div class="card"><h2>سجل اختباراتي</h2><div id="hist"></div></div>`);
 const fill=async()=>{const dd=await api('/subjects/'+$('#es').value);$('#ec').innerHTML=dd.chapters.map(c=>`<option value="${c.id}">${esc(c.title)}</option>`).join('')};
 $('#es').onchange=fill;$('#et').onchange=()=>$('#chw').hidden=$('#et').value!=='chapter';await fill();
 const st=await api('/stats');$('#hist').innerHTML=st.attempts.map(a=>`<a class="item" style="display:flex;justify-content:space-between;padding:6px 0" href="#/attempt/${a.id}"><span>${esc(a.subject||'')} – ${EXN[a.etype]}</span><span>${a.score}/${a.total}</span></a>`).join('')||'<p class="muted">لم تجرِ اختباراً بعد.</p>'}
acts.startExam=async()=>{try{const b={subject_id:+$('#es').value,etype:$('#et').value};if(b.etype==='chapter')b.chapter_id=+$('#ec').value;EX=await api('/exam/start',{method:'POST',body:b});EX.answers={};EX.left=EX.minutes*60;EX.t0=Date.now();location.hash='#/exam-run'}catch(e){toast(e.message,1)}};
function examRun(){if(!EX){location.hash='#/exams';return}
 view(`<h1>${EX.title}</h1><div class="timer" id="tm"></div>${EX.questions.map((q,n)=>`<div class="card">${qBadge(q)}<p><b>${n+1}. ${esc(q.text)}</b></p>${q.options.map((o,i)=>`<button class="opt" data-act="pick" data-q="${q.id}" data-i="${i+1}">${esc(o)}</button>`).join('')}</div>`).join('')}<button class="btn" data-act="submitExam">إنهاء وتصحيح</button>`);
 Snd.play('read');const draw=()=>{const m=Math.floor(EX.left/60),s=EX.left%60;$('#tm').textContent=`⏱ ${m}:${String(s).padStart(2,'0')}`};draw();
 const tk=setInterval(()=>{EX.left--;if(EX.left<=0){clearInterval(tk);acts.submitExam()}else draw()},1000);cleanups.push(()=>clearInterval(tk))}
acts.pick=a=>{$$(`[data-q="${a.dataset.q}"]`).forEach(b=>b.classList.remove('sel'));a.classList.add('sel');EX.answers[a.dataset.q]=a.dataset.i};
acts.submitExam=async()=>{if(!EX||EX.busy)return;EX.busy=1;try{const r=await api('/exam/submit',{method:'POST',body:{etype:EX.etype,subject_id:EX.subject_id,qids:EX.questions.map(q=>q.id),answers:EX.answers,seconds:Math.round((Date.now()-EX.t0)/1000)}});
 const cfg=EX;EX=null;Snd.play('exam');showResult(r,cfg)}catch(e){EX.busy=0;toast(e.message,1)}};
function reviewHTML(det){return det.map((d,n)=>`<div class="card"><p><b>${n+1}. ${esc(d.text)}</b> </p>${d.options.map((o,i)=>`<div class="opt ${String(i+1)===String(d.answer)?'right':String(i+1)===String(d.chosen)?'wrong':''}">${esc(o)}</div>`).join('')}<p>${d.ok?'✓ صحيحة':d.chosen==null?'✗ لم تُجب':'✗ خاطئة'}</p><div class="sol">${P(d.solution||'لا يوجد حل مفصّل.')}</div></div>`).join('')}
function showResult(r,cfg){view(`<div class="hero center"><h1>${r.score} / ${r.total}</h1><p><b>${r.percent}%</b> — ${r.pass?'ناجح 🎉':'تحتاج مزيداً من المراجعة'}</p></div>
 <div class="card"><h2>تحليل نقاط القوة والضعف</h2>${r.analysis.map(a=>`<p>${esc(a.chapter)}: ${a.ok}/${a.n} ${bar(pct(a.ok,a.n))}</p>`).join('')}</div>
 <div class="row">${cfg?`<button class="btn" data-act="retake">إعادة الاختبار</button>`:''}<a class="btn sec" href="#/exams">الاختبارات</a></div><br>${reviewHTML(r.detail)}`);if(cfg)acts.retake=async()=>{try{EX=await api('/exam/start',{method:'POST',body:{subject_id:cfg.subject_id,etype:cfg.etype,chapter_id:cfg.chapter_id}});EX.answers={};EX.left=EX.minutes*60;EX.t0=Date.now();location.hash='#/exam-run';route()}catch(e){toast(e.message,1)}}}
async function attemptPage(id){const a=await api('/attempts/'+id);showResult({score:a.score,total:a.total,percent:pct(a.score,a.total),pass:pct(a.score,a.total)>=50,analysis:Object.entries(a.detail.reduce((m,d)=>{const k=d.chapter||'عام';(m[k]=m[k]||[0,0]);m[k][0]+=d.ok;m[k][1]++;return m},{})).map(([chapter,v])=>({chapter,ok:v[0],n:v[1]})),detail:a.detail},null)}

/* ---------- المدرس الذكي ---------- */
let CHAT=JSON.parse(sessionStorage.getItem('chat')||'[]');
async function tutor(){const ss=await api('/subjects');
 view(`<div class="hero"><span class="badge m">RETACHI AI</span><h1>المساعد التعليمي الذكي</h1><p>اشرح، حلّل، ودرّب نفسك على مواد السادس العلمي. يتطلب الرد الفعلي تفعيل مفتاح خدمة الذكاء الاصطناعي لدى مسؤول المنصة.</p></div><div class="card"><label for="ts">المادة</label><select id="ts"><option value="">عامة</option>${ss.map(s=>`<option>${esc(s.name)}</option>`).join('')}</select><div class="row" style="margin-top:8px">${['اشرح لي الدرس بطريقة مبسطة','حل المسألة خطوة بخطوة:','أنشئ لي 5 أسئلة تدريبية في:','اختبرني في:'].map(t=>`<button class="btn sm sec" data-act="qp" data-t="${esc(t)}">${esc(t)}</button>`).join('')}</div></div>
 <div class="chat" id="chat"></div><form data-submit="ask"><textarea name="q" id="aq" placeholder="اكتب سؤالك…" required maxlength="3000"></textarea><p><button class="btn" id="ab">إرسال</button> <button type="button" class="btn sec" data-act="clearChat">مسح المحادثة</button></p></form>`);drawChat()}
const drawChat=()=>{const c=$('#chat');if(c)c.innerHTML=CHAT.map(m=>`<div class="msg ${m.role==='user'?'u':'a'}">${P(m.content)}</div>`).join('')||'<p class="muted">اسأل عن أي درس أو مسألة.</p>'};
acts.qp=a=>{$('#aq').value=a.dataset.t+' ';$('#aq').focus()};acts.clearChat=()=>{CHAT=[];sessionStorage.removeItem('chat');drawChat()};
acts.ask=async f=>{const q=fd(f).q.trim();if(!q)return;CHAT.push({role:'user',content:q});$('#aq').value='';drawChat();$('#ab').disabled=true;
 try{const r=await api('/ai',{method:'POST',body:{messages:CHAT,subject:$('#ts').value}});CHAT.push({role:'assistant',content:r.text})}catch(e){CHAT.push({role:'assistant',content:'⚠️ '+e.message})}
 sessionStorage.setItem('chat',JSON.stringify(CHAT.slice(-20)));drawChat();$('#ab').disabled=false};

/* ---------- بطاقات المراجعة الذكية: تُبنى حصراً من ملخصات الدروس المحفوظة ---------- */
let FC={cards:[],index:0,shown:false,filter:'all',known:new Set()};
async function flashcards(){
 const ss=await api('/subjects'); let cards=[];
 for(const sub of ss){
  const detail=await api('/subjects/'+sub.id);
  for(const ch of detail.chapters||[]) for(const lesson of ch.lessons||[]){
   try{const l=await api('/lessons/'+lesson.id);const answer=(l.summary||'').trim();
    if(answer && answer!=='—' && answer.length>12) cards.push({id:l.id,subject:sub.name,chapter:l.chapter,title:l.title,answer});
   }catch{}
  }
 }
 FC={cards,index:0,shown:false,filter:'all',known:new Set()};
 renderFlashcards();
}
function filteredFC(){return FC.cards.filter(c=>FC.filter==='all'||c.subject===FC.filter)}
function renderFlashcards(){
 const list=filteredFC(),card=list[FC.index];
 view(`<div class="hero"><span class="badge m">مراجعة من محتوى الدروس</span><h1>بطاقات المراجعة</h1><p class="muted">تُنشأ البطاقات من ملخصات الدروس الموجودة فعلياً في حساب المنصة؛ لا نضيف معلومات غير موثقة.</p><label for="fcSubject">اختر المادة</label><select id="fcSubject"><option value="all">جميع المواد</option>${[...new Set(FC.cards.map(c=>c.subject))].map(x=>`<option value="${esc(x)}" ${FC.filter===x?'selected':''}>${esc(x)}</option>`).join('')}</select></div>
 ${card?`<div class="card flashcard"><div class="row sp small muted"><span>${esc(card.subject)} · ${esc(card.chapter)}</span><span>${FC.index+1} / ${list.length}</span></div><div class="bar"><i style="width:${pct(FC.index+1,list.length)}%"></i></div><h2 class="flash-question">${esc(card.title)}</h2>${FC.shown?`<div class="flash-answer"><b>الملخص:</b>${P(card.answer)}</div>`:'<p class="muted center">حاول تذكر الفكرة أولاً، ثم اكشف الإجابة.</p>'}<div class="row"><button class="btn" data-act="fcReveal">${FC.shown?'إخفاء الإجابة':'كشف الإجابة'}</button><button class="btn sec" data-act="fcKnown">أتقنتها ✓</button></div><div class="row sp" style="margin-top:14px"><button class="btn sec" data-act="fcPrev" ${FC.index===0?'disabled':''}>السابق</button><button class="btn" data-act="fcNext">${FC.index===list.length-1?'إنهاء الجولة':'التالي'}</button></div></div><p class="small muted center">أتقنت ${FC.known.size} بطاقة من هذه الجولة.</p>`:'<div class="card"><h2>لا توجد بطاقات جاهزة بعد</h2><p>أضف دروساً وملخصات من لوحة الإدارة لتظهر هنا تلقائياً. لن تُعرض بطاقات فارغة أو محتويات مختلقة.</p><a class="btn sec" href="#/subjects">العودة إلى المواد</a></div>'}`);
 const sel=$('#fcSubject');if(sel)sel.addEventListener('change',()=>{FC.filter=sel.value;FC.index=0;FC.shown=false;renderFlashcards()});
}
acts.fcReveal=()=>{FC.shown=!FC.shown;renderFlashcards()};
acts.fcKnown=()=>{const c=filteredFC()[FC.index];if(c)FC.known.add(c.id);Snd.play('right');toast('تم تسجيل إتقان البطاقة');renderFlashcards()};
acts.fcPrev=()=>{FC.index=Math.max(0,FC.index-1);FC.shown=false;renderFlashcards()};
acts.fcNext=()=>{const n=filteredFC().length;if(FC.index<n-1){FC.index++;FC.shown=false;renderFlashcards()}else{toast(`انتهت الجولة: أتقنت ${FC.known.size} من ${n} بطاقة`);FC.index=0;FC.shown=false;renderFlashcards()}};

/* ---------- الخطة ---------- */
async function plan(){const ss=await api('/subjects');const t=todayStr();const all=await api('/tasks');
 const done=all.filter(x=>x.done).length,late=all.filter(x=>!x.done&&x.day<t).length;const days={};all.filter(x=>x.day>=t).forEach(x=>(days[x.day]=days[x.day]||[]).push(x));
 view(`<h1>خطتي الدراسية</h1><div class="card"><b>نسبة الإنجاز: ${pct(done,all.length)}%</b> (${done}/${all.length})${bar(pct(done,all.length))}${late?`<p>لديك ${late} مهمة متأخرة <button class="btn sm" data-act="catchup">خطة تعويضية</button></p>`:''}</div>
 <div class="card"><h2>إنشاء / تحديث الخطة</h2><form data-submit="genPlan"><label>المواد</label>${ss.map(s=>`<label class="inline"><input type="checkbox" name="s" value="${s.id}" checked>${esc(s.name)}</label>`).join('')}<label for="mn">الوقت المتاح يومياً (بالدقائق)</label><input id="mn" name="minutes" type="number" min="20" max="600" value="90"><label for="ed">موعد الامتحان (اختياري)</label><input id="ed" name="exam_date" type="date" min="${t}"><p class="small muted">تُبنى الخطة من الدروس التي لم تكملها، وتُقدَّم الفصول الضعيفة أولاً، ويُستبدل بها المهام القادمة غير المنجزة.</p><button class="btn">أنشئ الخطة</button></form></div>
 ${Object.keys(days).sort().slice(0,7).map(d=>`<div class="card"><h3>${d===t?'اليوم':new Date(d+'T00:00').toLocaleDateString('ar-IQ',{weekday:'long',day:'numeric',month:'long'})}</h3>${days[d].map(x=>taskRow(x,t)).join('')}</div>`).join('')||'<div class="card muted">لا مهام قادمة.</div>'}
 <div class="card"><form data-submit="addTask"><div class="row"><input name="title" class="grow" placeholder="مهمة خاصة بك" required maxlength="100"><button class="btn sm">إضافة لليوم</button></div></form></div>`)}
acts.genPlan=async f=>{const x=new FormData(f);try{const r=await api('/plan/generate',{method:'POST',body:{subjects:x.getAll('s').map(Number),minutes:+x.get('minutes'),exam_date:x.get('exam_date')||null}});toast(`أُنشئت ${r.created} مهمة لـ ${r.days} يوماً`);route()}catch(e){toast(e.message,1)}};
acts.catchup=async()=>{try{const r=await api('/plan/catchup',{method:'POST',body:{}});toast(`أُعيد جدولة ${r.moved} مهمة`);route()}catch(e){toast(e.message,1)}};
acts.addTask=async f=>{try{await api('/tasks',{method:'POST',body:fd(f)});route()}catch(e){toast(e.message,1)}};

/* ---------- المراقب الدراسي ---------- */
function advice(s){const a=[];if(!s.streak)a.push('ابدأ اليوم بدرس واحد لتبدأ سلسلة أيامك المتتالية.');
 s.weak.slice(0,3).forEach(w=>a.push(`راجع «${w.title}» في ${w.subject}: نسبة صحتك ${w.accuracy}%.`));
 s.subjects.filter(x=>x.accuracy!==null&&x.accuracy<60&&x.answered>=3).forEach(x=>a.push(`ارفع مستواك في ${x.name} بحل أسئلة تدريبية يومياً.`));
 if(s.unfinished.length)a.push('دروس غير مكتملة في: '+s.unfinished.join('، ')+'.');
 if(s.tasks_overdue)a.push(`لديك ${s.tasks_overdue} مهمة متأخرة؛ استعمل «الخطة التعويضية».`);
 if(!s.attempts.length)a.push('لم تجرِ أي اختبار بعد؛ جرّب اختباراً يومياً قصيراً.');
 return a.length?a:['أداؤك جيد، حافظ على الانتظام.']}
function statsHTML(s){return `<div class="grid"><div class="tile"><b>${s.points}</b>نقطة</div><div class="tile"><b>${s.level}</b>${esc(s.level_name)}</div><div class="tile"><b>${s.streak}</b>يوم متتالٍ</div><div class="tile"><b>${s.minutes}</b>دقيقة داخل الدروس</div></div><br>
 <div class="card"><h2>المواد</h2>${s.subjects.map(x=>`<p>${esc(x.name)}: ${x.lessons_done}/${x.lessons_total} درس${x.accuracy!==null?` · صحة الإجابات ${x.accuracy}%`:''}${x.exam_avg!==null?` · معدل الاختبارات ${x.exam_avg}%`:''}${bar(pct(x.lessons_done,x.lessons_total))}</p>`).join('')}</div>
 <div class="card"><h2>الخطة</h2><p>المنجز ${s.tasks_done}/${s.tasks_total} ${bar(pct(s.tasks_done,s.tasks_total))}${s.tasks_overdue?`<span class="badge" style="background:var(--badbg);color:var(--bad)">${s.tasks_overdue} متأخرة</span>`:''}</p></div>
 <div class="card"><h2>نصائح</h2>${advice(s).map(x=>`<p>• ${esc(x)}</p>`).join('')}<p class="small muted">التقارير تعتمد على نشاطك المسجَّل داخل المنصة فقط.</p></div>
 <div class="card"><h2>آخر الاختبارات</h2>${s.attempts.slice(0,8).map(a=>`<p>${fmtDate(a.ts)} – ${esc(a.subject||'')} (${EXN[a.etype]||a.etype}): ${a.score}/${a.total}</p>`).join('')||'<p class="muted">لا اختبارات</p>'}</div>`}
async function progress(){const s=await api('/stats');checkBadges(s);const lk=await api('/my-parents');
 view(`<h1>تقدمي</h1><div class="card"><b>الشارات:</b> ${s.badges.map(b=>`<span class="badge g">🏅 ${b}</span>`).join(' ')||'<span class="muted">لم تحصل على شارات بعد</span>'}</div>${statsHTML(s)}
 <div class="card"><h2>ربط ولي الأمر</h2><p>رمز الربط الخاص بك: <b>${esc(S.me.code)}</b> (أعطه لوليّ أمرك ليتابع تقدمك).</p>${lk.map(l=>`<p>${esc(l.name)} <button class="btn sm danger" data-act="unlink" data-id="${l.id}">إلغاء الربط</button></p>`).join('')||'<p class="muted small">لا أولياء مرتبطون.</p>'}</div>`)}
acts.unlink=async a=>{try{await api('/my-parents/'+a.dataset.id,{method:'DELETE'});route()}catch(e){toast(e.message,1)}};

/* ---------- ولي الأمر ---------- */
async function parent(){const ch=await api('/parent/children');
 view(`<h1>متابعة الأبناء</h1><div class="card"><form data-submit="plink"><label for="pc">رمز ربط الطالب</label><div class="row"><input id="pc" name="code" class="grow" required maxlength="6"><button class="btn sm">ربط</button></div></form></div>${ch.map(c=>`<h2>${esc(c.name)}</h2>${statsHTML(c.stats)}`).join('')||'<div class="card muted">لم تربط أي طالب بعد.</div>'}`)}
acts.plink=async f=>{try{const r=await api('/parent/link',{method:'POST',body:fd(f)});toast('تم ربط '+r.student);route()}catch(e){toast(e.message,1)}};

/* ---------- المزيد والملف الشخصي ---------- */
function more(){view(`<h1>المزيد</h1><div class="grid"><a class="tile" href="#/curriculum"><b>🗂️</b>خريطة المنهج</a><a class="tile" href="#/resources"><b>📚</b>مكتبة المراجعات</a><a class="tile" href="#/filters"><b>🎯</b>قسم المرشحات</a><a class="tile" href="#/flashcards"><b>🃏</b>بطاقات المراجعة</a>${S.me.role==='parent'?'<a class="tile" href="#/parent"><b>👪</b>الأبناء</a>':'<a class="tile" href="#/plan"><b>🗓</b>خطتي</a><a class="tile" href="#/progress"><b>📈</b>تقدمي</a>'}<a class="tile" href="#/profile"><b>👤</b>حسابي</a>${S.me.role==='admin'?'<a class="tile" href="#/admin"><b>⚙️</b>الإدارة</a>':''}</div>`)}
function profile(){const u=S.me;
 view(`<h1>حسابي</h1><div class="card"><form data-submit="saveProfile"><label for="pn">الاسم</label><input id="pn" name="name" value="${esc(u.name)}" required><label for="pg">المحافظة</label><select id="pg" name="governorate"><option value="">—</option>${GOV.map(g=>`<option ${g===u.governorate?'selected':''}>${g}</option>`).join('')}</select><p class="muted small">الحساب: ${esc(u.ident)} · الصف: السادس العلمي</p><label for="op">كلمة المرور الحالية (لتغييرها فقط)</label><input id="op" name="old_password" type="password"><label for="np">كلمة مرور جديدة</label><input id="np" name="password" type="password" minlength="8"><p><button class="btn">حفظ</button></p></form></div>
 <div class="card"><h2>الأصوات</h2><label class="inline"><input type="checkbox" id="son" ${Snd.on?'checked':''}> تشغيل الأصوات</label><label for="vol">مستوى الصوت</label><input id="vol" type="range" min="0" max="1" step=".1" value="${Snd.vol}" style="min-height:0"><button class="btn sm sec" data-act="testSnd">تجربة الأصوات</button></div>
 <button class="btn danger" data-act="logout">تسجيل الخروج</button>`);
 $('#son').onchange=e=>{Snd.on=e.target.checked;localStorage.setItem('snd',Snd.on?'1':'0');$('#soundBtn').textContent=Snd.on?'🔊':'🔇'};$('#vol').oninput=e=>{Snd.vol=+e.target.value;localStorage.setItem('vol',Snd.vol)}}
acts.testSnd=()=>{let t=0;Object.keys(Snd.N).forEach(n=>setTimeout(()=>Snd.play(n),t+=900))};
acts.logout=()=>logout();
acts.saveProfile=async f=>{try{const r=await api('/profile',{method:'POST',body:fd(f)});S.me=r.user;localStorage.setItem('me',JSON.stringify(r.user));toast('تم الحفظ')}catch(e){toast(e.message,1)}};

/* ---------- لوحة الإدارة ---------- */
const AT={
 subjects:{l:'المواد',c:[['name','الاسم','text'],['icon','الرمز','text'],['sort','الترتيب','number']],t:r=>r.name},
 chapters:{l:'الفصول',c:[['subject_id','المادة','subject'],['title','العنوان','text'],['sort','الترتيب','number']],t:r=>r.title},
 lessons:{l:'الدروس',c:[['chapter_id','الفصل','chapter'],['title','العنوان','text'],['content','الشرح','area'],['summary','الملخص','area'],['sort','الترتيب','number']],t:r=>r.title},
 questions:{l:'الأسئلة',c:[['subject_id','المادة','subject'],['chapter_id','الفصل','chapter'],['topic','الموضوع','text'],['kind','النوع','sel:practice=تدريبي'],['qtype','الشكل','sel:mcq=اختيار متعدد,tf=صح/خطأ'],['difficulty','الصعوبة','sel:1=سهل,2=متوسط,3=صعب'],['text','نص السؤال','area'],['options','الخيارات (كل خيار في سطر)','lines'],['answer','رقم الخيار الصحيح','number'],['solution','الحل المفصل','area'],['source','ملاحظة السؤال','text']],t:r=>r.text},
 
 announcements:{l:'الإعلانات',c:[['title','العنوان','text'],['body','النص','area']],t:r=>r.title}};
let AD={tab:'stats',lk:null,edit:null};
async function admin(){
 const tabs=[['stats','الإحصاءات'],...Object.entries(AT).map(([k,v])=>[k,v.l]),['import','استيراد'],['users','المستخدمون'],['resets','رموز الاستعادة']];
 let body='';
 if(AD.tab==='stats'){const s=await api('/admin/stats');body=`<div class="grid">${[['طلاب',s.students],['أولياء',s.parents],['نشطون (7 أيام)',s.active_7d],['اختبارات',s.attempts],['متوسط النتائج %',s.avg_percent],['دروس',s.lessons],['أسئلة تدريبية',s.questions]].map(([k,v])=>`<div class="tile"><b>${v}</b>${k}</div>`).join('')}</div><p class="card">المدرس الذكي: ${s.ai_enabled?'مفعّل (مفتاح موجود، تحقق من عمله بتجربة فعلية)':'<b>غير مفعّل</b> – أضف ANTHROPIC_API_KEY في ملف .env'}</p>`}
 else if(AD.tab==='users'){const us=await api('/admin/users');body=`<div class="tbl"><table><tr><th>الاسم</th><th>الحساب</th><th>الدور</th><th></th></tr>${us.map(u=>`<tr><td>${esc(u.name)}</td><td>${esc(u.ident)}</td><td><select data-act="setRole" data-id="${u.id}" aria-label="الدور">${['student','parent','admin'].map(r=>`<option ${r===u.role?'selected':''}>${r}</option>`).join('')}</select></td><td><button class="btn sm danger" data-act="delUser" data-id="${u.id}">حذف</button></td></tr>`).join('')}</table></div>`}
 else if(AD.tab==='import'){body=`<div class="card"><h3>استيراد جماعي من ملف JSON</h3><p class="small muted">قائمة عناصر بنفس أسماء حقول الجدول. تُحفظ كلها أو لا يُحفظ شيء. جميع الأسئلة يجب أن تكون تدريبية أصلية.</p><form data-submit="doImport"><label>الجدول</label><select name="table"><option value="questions">الأسئلة</option><option value="lessons">الدروس</option><option value="chapters">الفصول</option><option value="announcements">الإعلانات</option></select><label>ملف JSON</label><input type="file" name="file" accept=".json,application/json" required><p><button class="btn">استيراد</button></p></form><pre class="small" style="white-space:pre-wrap;direction:ltr">[{"subject_id":1,"chapter_id":1,"kind":"practice","text":"...","options":["a","b","c","d"],"answer":"2","solution":"..."}]</pre></div>`}
 else if(AD.tab==='resets'){const rs=await api('/admin/resets');body=rs.map(r=>`<p>${esc(r.name)} (${esc(r.ident)}): <b>${esc(r.token)}</b></p>`).join('')||'<p class="muted">لا طلبات حالية. سلّم الرمز للطالب بنفسك.</p>'}
 else{const T=AT[AD.tab],rows=await api('/admin/'+AD.tab);AD.lk=AD.lk||{subject:await api('/admin/subjects'),chapter:await api('/admin/chapters')};
  body=`<div class="card" id="af">${adminForm(T)}</div><div class="card list">${rows.map(r=>`<div class="item"><span>${esc(String(T.t(r)).slice(0,70))}</span><span><button class="btn sm sec" data-act="editRow" data-id="${r.id}">تعديل</button> <button class="btn sm danger" data-act="delRow" data-id="${r.id}">حذف</button></span></div>`).join('')||'<p class="muted">لا عناصر</p>'}</div>`;AD.rows=rows}
 view(`<h1>لوحة الإدارة</h1><div class="tabs">${tabs.map(([k,l])=>`<button class="btn sm ${AD.tab===k?'':'sec'}" data-act="atab" data-k="${k}">${l}</button>`).join('')}</div>${body}`)}
function adminForm(T){const r=AD.edit||{};const sel=(opts,v)=>opts.map(([k,l])=>`<option value="${esc(k)}" ${String(v)===String(k)?'selected':''}>${esc(l)}</option>`).join('');
 return `<h3>${AD.edit?'تعديل':'إضافة'} (${T.l})</h3><form data-submit="saveRow">${T.c.map(([k,l,t])=>{const v=r[k]??'';let f;
  if(t==='area')f=`<textarea name="${k}">${esc(v)}</textarea>`;else if(t==='lines')f=`<textarea name="${k}">${esc((r[k]||[]).join('\n'))}</textarea>`;
  else if(t==='subject')f=`<select name="${k}">${sel(AD.lk.subject.map(x=>[x.id,x.name]),v)}</select>`;else if(t==='chapter')f=`<select name="${k}"><option value="">—</option>${sel(AD.lk.chapter.map(x=>[x.id,(AD.lk.subject.find(s=>s.id===x.subject_id)||{}).name+' – '+x.title]),v)}</select>`;
  else if(t.startsWith('sel:'))f=`<select name="${k}">${sel(t.slice(4).split(',').map(o=>o.split('=')),v||t.slice(4).split(',')[0].split('=')[0])}</select>`;
  else if(t==='bool')return `<label class="inline"><input type="checkbox" name="${k}" ${v?'checked':''}>${l}</label>`;else if(t==='file')f=`<input type="file" name="${k}" accept="application/pdf">`;
  else f=`<input name="${k}" type="${t}" value="${esc(v)}">`;return `<label>${l}</label>${f}`}).join('')}<p class="row"><button class="btn">حفظ</button>${AD.edit?'<button type="button" class="btn sec" data-act="cancelEdit">إلغاء</button>':''}</p></form>`}
acts.atab=a=>{AD.tab=a.dataset.k;AD.edit=null;AD.lk=null;route()};acts.cancelEdit=()=>{AD.edit=null;route()};
acts.editRow=a=>{AD.edit=AD.rows.find(r=>r.id==a.dataset.id);route().then(()=>scrollTo(0,0))};
acts.delRow=async a=>{if(!confirm('حذف هذا العنصر؟'))return;try{await api(`/admin/${AD.tab}/${a.dataset.id}`,{method:'DELETE'});AD.lk=null;route()}catch(e){toast(e.message,1)}};
acts.saveRow=async f=>{const T=AT[AD.tab],x=new FormData(f),b={};if(AD.edit)b.id=AD.edit.id;let file=null;
 for(const [k,,t] of T.c){if(t==='file'){continue}let v=x.get(k);if(t==='bool')v=x.get(k)?1:0;else if(t==='lines')v=String(v||'').split('\n').map(s=>s.trim()).filter(Boolean);else if(t==='number'||t==='subject'||t==='chapter')v=v===''||v==null?null:+v;else if(t.startsWith('sel:')&&/^\d+$/.test(v))v=+v;b[k]=v}
 if(AD.tab==='questions')b.answer=b.answer==null?'':String(b.answer);
 try{const r=await api('/admin/'+AD.tab,{method:'POST',body:b});

  toast('تم الحفظ');AD.edit=null;AD.lk=null;route()}catch(e){toast(e.message,1)}};
acts.doImport=async f=>{const x=new FormData(f);try{const rows=JSON.parse(await x.get('file').text());const r=await api('/admin/import',{method:'POST',body:{table:x.get('table'),rows}});toast('تم استيراد '+r.imported+' عنصراً')}catch(e){toast(e.message,1)}};
document.addEventListener('change',async e=>{const a=e.target.closest('[data-act=setRole]');if(a){try{await api('/admin/users/'+a.dataset.id,{method:'POST',body:{role:a.value}});toast('تم')}catch(x){toast(x.message,1);route()}}});
acts.delUser=async a=>{if(!confirm('حذف الحساب وكل بياناته نهائياً؟'))return;try{await api('/admin/users/'+a.dataset.id,{method:'DELETE'});route()}catch(e){toast(e.message,1)}};

setOff();route();flushQ();
