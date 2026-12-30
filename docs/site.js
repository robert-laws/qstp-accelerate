// The landing-page walkthrough uses the same fictional excerpts as the Streamlit demo.
// It makes no API requests and has no effect on the user's review session.
const byId = id => document.getElementById(id);
const all = selector => Array.from(document.querySelectorAll(selector));
// Navigate the whole tab when this document is the Streamlit homepage.
all('a[href^="./?view="]').forEach(link => {
  if (location.hostname === 'mizan-ai-demo.streamlit.app') {
    link.href = location.origin + '/' + link.search;
  }
  link.target = '_top';
});
const menu = document.querySelector('.nav__toggle');
const linkPanel = byId('links');
function openMenu(open) {
  menu.setAttribute('aria-expanded', String(open));
  linkPanel.classList.toggle('open', open);
  if(open) linkPanel.querySelector('a').focus({preventScroll:true});
}
menu.addEventListener('click', () => openMenu(menu.getAttribute('aria-expanded') !== 'true'));
document.addEventListener('click', e => { if (!menu.contains(e.target)) openMenu(false) });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && linkPanel.classList.contains('open')) {openMenu(false); menu.focus()}
});
document.addEventListener('focusin', e => {
  if (!e.target.closest('header')) openMenu(false);
});
const copy = all('[data-ar]').map(node => [node, node.innerHTML]);
let arabic = new URLSearchParams(location.search).get('lang') === 'ar';
const say = (en,ar) => arabic ? ar : en;
const states=[['Match','متطابق'],['Review','للمراجعة'],['Past date','تاريخ سابق'],['Repeated','مكرر']];
const facts=[
  {title:['Entry fees','رسوم الدخول'],state:1,source:['Plan your visit · EN / AR','خطّط لزيارتك · اللغتان'],
   passages:['Entry fee: QAR 50','رسوم الدخول: ٤٠ ريال قطري'],
   action:['Check the current ticket price with the museum. If both pages describe the same ticket, update the incorrect fee.','تحقّق من السعر الحالي لدى المتحف. إذا كان السعران للتذكرة نفسها، فصحّح الرسم غير المعتمد.']},
  {title:['Opening hours','ساعات العمل'],state:0,source:['Plan your visit · EN / AR','خطّط لزيارتك · اللغتان'],
   passages:['Opening hours: 09:00–18:00','ساعات العمل: ٠٩:٠٠–١٨:٠٠'],
   action:['Both pages show the same hours using different numerals. Keep these pages together for the next schedule change.','تتطابق الساعات رغم اختلاف شكل الأرقام. راجع الصفحتين معًا عند تغيير الجدول.']},
  {title:['Booking deadline','موعد الحجز'],state:2,source:['Group bookings · EN','الحجوزات الجماعية · الإنجليزية'],
   passages:['Booking deadline: 12 January 2024'],
   action:['Check whether this is an archived notice. If bookings are open, publish the current deadline.','تحقّق مما إذا كان الإعلان مؤرشفًا. إذا كان الحجز متاحًا، فانشر الموعد الحالي.']},
  {title:['Contact details','بيانات الاتصال'],state:0,source:['Plan your visit · Contact us','خطّط لزيارتك · تواصل معنا'],
   passages:['Email: visit@museum.example'],
   action:['The same email appears on both pages. If the address changes, the inventory tells you where to update it.','تظهر معلومات الاتصال نفسها في الصفحتين. عند تغيير العنوان يحدّد الفهرس المواضع التي تحتاج إلى تعديل.']},
  {title:['Access instructions','تعليمات الوصول'],state:3,source:['Plan your visit · Group bookings','خطّط لزيارتك · الحجوزات الجماعية'],
   passages:['Visitors who need step-free access can use the east entrance and request assistance at the welcome desk.'],
   action:['Two pages repeat this passage. Check whether a shared template keeps both copies up to date.','يتكرر النص في صفحتين. تحقّق مما إذا كان قالب مشترك يضمن تحديث النسختين.']}
];
const cases=[
  [['Entry fee','رسوم الدخول'],['Visit guide','دليل الزيارة'],['Arabic page','صفحة عربية'],['Ticket desk','شباك التذاكر'],['Compare the two published prices with the price at the ticket desk before editing either page.','قارن السعرين المنشورين بسعر شباك التذاكر قبل تعديل أي صفحة.']],
  [['Opening hours','ساعات العمل'],['Home','الرئيسية'],['Branches','الفروع'],['FAQ','أسئلة شائعة'],['Check which branches a holiday closure affects. Update the relevant pages before visitors plan a trip.','حدّد الفروع المشمولة بالإغلاق في العطلة وحدّث الصفحات المعنيّة قبل أن يخطط الزوار لرحلتهم.']],
  [['Application deadline','موعد تقديم الطلبات'],['Apply','التقديم'],['Checklist','المتطلبات'],['Scholarships','المنح'],['An admissions extension may leave scholarship dates unchanged. Check each deadline against its own calendar in Deadline tools.','قد يبقى موعد المنح ثابتًا عند تمديد موعد القبول. راجع كل موعد في تقويمه باستخدام أدوات المواعيد.']]
];
let active=0,sector=0;
function renderFinding(index){
  active=index;
  const item=facts[index], preview=index===1?1:0;
  byId('preview').classList.toggle('after',!!preview);
  all('[data-fact]').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===preview)));
  for (const [i,lang] of ['en','ar'].entries()){
    const [label,value]=facts[preview].passages[i].split(': ');
    byId('fact-'+lang).textContent=label;
    byId('value-'+lang).textContent=value;
  }
  all('.snippet .status').forEach(el=>el.textContent=say(...states[facts[preview].state]));
  document.querySelector('.result-count').textContent=preview?say('Same opening hours','ساعات متطابقة'):say('Two different fees','سعران مختلفان');
  all('#page-list button').forEach((button,i)=>{
    const f=facts[i];
    button.setAttribute('aria-pressed',String(i===index));
    button.innerHTML='<svg aria-hidden="true"><use href="#file"/></svg><span>'+say(...f.title)+'</span><span class="status state-'+f.state+'">'+say(...states[f.state])+'</span>';
  });
  byId('finding').innerHTML='<div><small>'+say('Published text','النص المنشور')+'</small>'+
    item.passages.map((text,i)=>'<blockquote lang="'+(i?'ar':'en')+'" dir="'+(i?'rtl':'ltr')+'">'+text+'</blockquote>').join('')+
    '</div><div class="reference"><svg aria-hidden="true"><use href="#file"/></svg>'+say(...item.source)+'</div><div class="instruction"><small>'+say('Editor’s next step','الخطوة التالية للمحرّر')+'</small><p>'+say(...item.action)+'</p></div>';
}
facts.forEach((_,i)=>{
  const b=document.createElement('button');
  b.setAttribute('aria-controls','finding');
  b.addEventListener('click',()=>renderFinding(i));
  byId('page-list').append(b);
});
function renderCase(index){
  sector=index;
  const c=cases[index];
  all('[data-sector]').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));
  byId('source').textContent=say(...c[0]);
  byId('destinations').innerHTML=c.slice(1,4).map(label=>'<span><svg aria-hidden="true"><use href="#file"/></svg>'+say(...label)+'</span>').join('');
  byId('outcome').textContent=say(...c[4]);
}
function language(){
  document.documentElement.lang=say('en','ar');
  document.documentElement.dir=say('ltr','rtl');
  document.title=say('Mizan AI | Website content audits','ميزان | تدقيق محتوى المواقع');
  for(const [node,original] of copy) node.innerHTML=say(original,node.dataset.ar);
  const toggle=byId('language').querySelector('span');
  toggle.textContent=say('العربية','English');
  toggle.lang=say('ar','en');
  menu.setAttribute('aria-label',say('Menu','القائمة'));
  linkPanel.setAttribute('aria-label',say('Main','التنقل الرئيسي'));
  byId('page-list').setAttribute('aria-label',say('Information categories','فئات المعلومات'));
  document.querySelector('.switch').setAttribute('aria-label',say('Compare facts','مقارنة المعلومات'));
  document.querySelector('.use-options').setAttribute('aria-label',say('Use cases','حالات الاستخدام'));
  renderFinding(active);renderCase(sector);
}
byId('language').addEventListener('click',()=>{
  arabic=!arabic;
  language();
  const url=new URL(location.href);
  if(arabic)url.searchParams.set('lang','ar');else url.searchParams.delete('lang');
  if(location.protocol!=='file:')history.replaceState(null,'',url);
});
all('[data-fact]').forEach(b=>b.addEventListener('click',()=>renderFinding(Number(b.dataset.fact))));
all('[data-sector]').forEach(b=>b.addEventListener('click',()=>renderCase(Number(b.dataset.sector))));
language();
if('IntersectionObserver' in window && !matchMedia('(prefers-reduced-motion: reduce)').matches){
  const glass = document.querySelector('.glass');
  const observer = new IntersectionObserver(entries=>{
    if(!entries.some(e=>e.isIntersecting))return;
    observer.disconnect();
    import('./assets/effects/fx.js').then(fx=>fx.mountAll(document,{bg:'#e6faf7',surface:'#92e1cf',ink:'#124656',accent:'#11a6a2',muted:'#a3ceed'})).catch(()=>{ /* CSS ground remains available offline. */ });
  },{rootMargin:'300px'});
  observer.observe(glass);
}
