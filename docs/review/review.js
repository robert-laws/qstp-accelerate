// The document links and cover work even when scripts are disabled.
const $ = selector => document.querySelector(selector);
const slides = [
  ['Mizan AI finds where a website disagrees with itself, in Arabic and English. The Arabic word for balance forms a scale, tilted by two ticket prices, QAR 50 in English and QAR 40 in Arabic.', 'يكشف ميزان المعلومات المتضاربة داخل الموقع الواحد بالعربية والإنجليزية. تشكّل كلمة ميزان كفّتين مائلتين بين سعرين، ٥٠ ريالًا بالإنجليزية و٤٠ ريالًا بالعربية.'],
  ['The homepage said open. The library was closed. One holiday at Georgetown University in Qatar, the library calendar was right and the homepage was wrong.', 'ذكرت الصفحة الرئيسية أن المكتبة مفتوحة، لكنها كانت مغلقة. في إحدى العطل كان تقويم مكتبة جامعة جورجتاون في قطر صحيحًا وصفحتها الرئيسية خاطئة.'],
  ['A fictional university moves its admissions deadline from 1 to 15 March. Exact search finds only the scholarship date, which should stay. Mizan reports the three pages that need an edit.', 'جامعة افتراضية تؤجل موعد القبول من ١ إلى ١٥ مارس. لا يجد البحث الحرفي سوى موعد المنح الذي يجب أن يبقى كما هو. يحدد ميزان الصفحات الثلاث التي تحتاج إلى تعديل.'],
  ['The working web app. Mizan lists the facts on each page, flags possible conflicts and leaves the decision to an editor. It never edits the site. Museum data is fictional.', 'تطبيق الويب الحالي. يجمع ميزان المعلومات من الصفحات وينبّه إلى التضارب المحتمل، ثم يترك القرار للمحرّر ولا يعدّل الموقع. بيانات المتحف افتراضية.'],
  ['Qatar University test. One page lists two sets of payment hours for the same building, in both languages. Mizan found 17 entries and the optional AI flagged four. No error is confirmed.', 'اختبار صفحات جامعة قطر. تعرض صفحة واحدة جدولين مختلفين لساعات الدفع في المبنى نفسه وباللغتين. من بين ١٧ نتيجة نبّه الذكاء الاصطناعي الاختياري إلى أربع، ولم يتأكد أي خطأ.'],
  ['Lusail University test. Five public pages held 86 entries. Six flags came down to two questions for an editor, one repeated passage and one past deadline.', 'اختبار صفحات جامعة لوسيل. احتوت خمس صفحات عامة على ٨٦ نتيجة. تلخصت ستة تنبيهات في سؤالين للمحرّر، عن نص متكرر وموعد انقضى.'],
  ['What works today, and the four limits that set the plan. Grouped repeats, a Chrome extension, scheduled audits and publishing integrations are planned and unbuilt.', 'ما يعمل اليوم، وأربعة قيود تحدد الخطة المقبلة. تجميع النصوص المتكررة وإضافة متصفح كروم والتدقيق المجدول والربط بأنظمة النشر خطط لم تُنفَّذ بعد.'],
  ['Site search, translation review, Siteimprove Policy, FactRift and Markup AI each answer a different question. Mizan still has to prove that editors work faster and miss no more changes than today.', 'لكل من بحث الموقع ومراجعة الترجمة وأدوات Siteimprove Policy وFactRift وMarkup AI سؤال مختلف. ما زال على ميزان أن يثبت أن المحرّرين يعملون أسرع دون زيادة في التعديلات الفائتة.'],
  ['Universities in Qatar come first, about 27 institutions with more than 500 programs. The goal is five paying institutions. There are no customers today. Banks and public agencies could follow.', 'البداية من جامعات قطر، نحو ٢٧ مؤسسة وأكثر من ٥٠٠ برنامج. الهدف خمس مؤسسات مشتركة، ولا يوجد عملاء حاليًا. قد تليها البنوك والجهات الحكومية.'],
  ['Three sales steps, from a pilot review to a paid second review and an annual subscription. Five institutions at USD 5,000 to 15,000 would yield USD 25,000 to 75,000 a year. There is no revenue yet and the price is untested.', 'ثلاث خطوات للبيع، مراجعة تجريبية ثم مراجعة ثانية مدفوعة ثم اشتراك سنوي. قد تدرّ خمسة اشتراكات بين ٢٥ و٧٥ ألف دولار أمريكي سنويًا. لا توجد إيرادات بعد، ولم يُختبر السعر.'],
  ['Robert Laws, sole founder. 18 years at Georgetown University in Qatar, two library platform redesigns and a QSTP AI Week panel in 2024. Now leads web and application development at UNLV Libraries.', 'روبرت لوز، المؤسس الوحيد. ١٨ عامًا في جامعة جورجتاون في قطر، وإعادة تصميم منصتين للمكتبة، ومشاركة في جلسة ضمن أسبوع الذكاء الاصطناعي في واحة قطر للعلوم والتكنولوجيا عام ٢٠٢٤. يقود الآن تطوير الويب والتطبيقات في مكتبات جامعة نيفادا، لاس فيغاس.'],
  ['Proposed pilot. Two editors each complete one update by hand and one with Mizan, counting staff minutes, missed changes and false alarms. A paid review follows only if work is faster with no added misses. No partner has been agreed.', 'تجربة مقترحة. ينجز كل من محرّرَين تحديثًا يدويًا وآخر باستخدام ميزان، مع قياس وقت العمل والتعديلات الفائتة والإنذارات الخاطئة. تُقترح مراجعة مدفوعة فقط إذا كان العمل أسرع دون زيادة في التعديلات الفائتة. لم يُتفق مع أي شريك بعد.'],
  ['Robert Laws asks QSTP for three introductions in Doha, to a web director, an Arabic editor and a budget owner. The scale is level and both tickets read 50 Qatari riyals.', 'يطلب روبرت لوز من واحة قطر للعلوم والتكنولوجيا تعريفه بثلاثة أشخاص في الدوحة، مدير مواقع ومحرّر للعربية ومسؤول ميزانية. الميزان متوازن الآن، والسعر في البطاقتين ٥٠ ريالًا قطريًا.']
];
const viewer = $('#viewer');
const preview = $('#preview');
const dialog = $('dialog');
const link = $('#slide');
const language = $('#language');
const labels = Array.from(document.querySelectorAll('[data-ar]'), node => [node, node.textContent]);
const url = new URL(location.href);
let ar = url.searchParams.get('lang') === 'ar';
let index = 0;

function showSlide(position) {
  index = (position + slides.length) % slides.length;
  const image = $('#slide img');
  image.alt = slides[index][Number(ar)];
  image.src = '../assets/review/slide-' + (index + 1) + '.jpg';
  link.href = 'pitch-deck.pdf#page=' + (index + 1);
  $('#counter').textContent = ar
    ? 'الشريحة ' + (index + 1).toLocaleString('ar-EG') + ' من ' + slides.length.toLocaleString('ar-EG')
    : 'Slide ' + (index + 1) + ' of ' + slides.length;
}

function labelButton(id, en, arabic) {
  const button = $(id);
  button.title = ar ? arabic : en;
  button.setAttribute('aria-label', button.title);
}

function labelSize() {
  const open = dialog.open;
  labelButton('#expand', open ? 'Close preview' : 'Expand slides', open ? 'إغلاق المعاينة' : 'تكبير الشرائح');
  $('#expand use').setAttribute('href', open ? '#close' : '#expand-icon');
  link.title = $('#expand').title;
}

function translate() {
  document.documentElement.lang = ar ? 'ar' : 'en';
  document.documentElement.dir = ar ? 'rtl' : 'ltr';
  document.title = ar ? 'ميزان | مراجعة العرض التعريفي' : 'Mizan AI | Pitch review for QSTP Accelerate 2027';
  for (const [node, en] of labels) node.textContent = ar ? node.dataset.ar : en;
  for (const home of document.querySelectorAll('.mizan-brand,.brand,.destinations a:first-child')) {
    home.href = ar ? '../?lang=ar' : '../';
  }
  $('#language span').textContent = ar ? 'English' : 'العربية';
  $('#language span').lang = ar ? 'en' : 'ar';
  $('.destinations').setAttribute('aria-label', ar ? 'التنقل الرئيسي' : 'Main');
  $('.mizan-brand').setAttribute('aria-label', ar ? 'ميزان، الصفحة الرئيسية' : 'Mizan AI home');
  viewer.setAttribute('aria-label', ar ? 'معاينة العرض التعريفي' : 'Pitch deck preview');
  dialog.setAttribute('aria-label', ar ? 'العرض التعريفي' : 'Pitch deck');
  labelButton('#prev', 'Previous slide', 'الشريحة السابقة');
  labelButton('#next', 'Next slide', 'الشريحة التالية');
  labelSize();
  showSlide(index);
}

language.addEventListener('click', () => {
  ar = !ar;
  translate();
  const here = new URL(location.href);
  if (ar) here.searchParams.set('lang', 'ar');
  else here.searchParams.delete('lang');
  history.replaceState(null, '', here);
});
$('#prev').addEventListener('click', () => showSlide(index - 1));
$('#next').addEventListener('click', () => showSlide(index + 1));
viewer.addEventListener('keydown', event => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  const delta = ar ? -1 : 1;
  const keys = {ArrowRight:index + delta, ArrowLeft:index - delta, Home:0, End:slides.length - 1};
  if (!Object.hasOwn(keys, event.key)) return;
  event.preventDefault();
  showSlide(keys[event.key]);
});

if (dialog.showModal) {
  let trigger;
  function toggle(event) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (dialog.open) return dialog.close();
    trigger = event.currentTarget;
    preview.style.minHeight = preview.offsetHeight + 'px';
    dialog.append(viewer);
    dialog.showModal();
    labelSize();
    $('#expand').focus();
  }
  link.setAttribute('aria-haspopup','dialog');
  link.addEventListener('click', toggle);
  $('#expand').addEventListener('click', toggle);
  dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
  dialog.addEventListener('close', () => {
    preview.append(viewer);
    preview.style.minHeight = '';
    labelSize();
    trigger.focus({preventScroll:true});
  });
} else {
  $('#expand').hidden = true;
}
translate();
language.hidden = false;
$('.controls').hidden = false;
