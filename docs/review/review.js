// The document links and cover work even when scripts are disabled.
const $ = selector => document.querySelector(selector);
const slides = [
  ['Mizan AI audits websites in Arabic and English. A library calendar and homepage disagree about a holiday closure.', 'تدقيق المواقع بالعربية والإنجليزية. تقويم مكتبة وصفحتها الرئيسية يعرضان معلومات متضاربة عن الإغلاق.'],
  ['Enter a URL to search content on up to five public pages. AI comparison of up to 24 passages is optional.', 'أدخل رابطًا لفهرسة خمس صفحات عامة كحد أقصى، مع خيار مقارنة ما يصل إلى ٢٤ مقطعًا بالذكاء الاصطناعي.'],
  ['The fictional museum lists QAR 50 in English and QAR 40 in Arabic. An editor checks the approved price.', 'يعرض المتحف الافتراضي سعرين، ٥٠ ريالًا بالإنجليزية و٤٠ ريالًا بالعربية. يتحقق المحرّر من السعر المعتمد.'],
  ['Qatar University test. Four passages out of 17 entries showed two payment schedules. Both appeared in both languages.', 'في اختبار صفحات جامعة قطر ظهرت ساعات مختلفة لدفع الرسوم في أربعة مقاطع من بين ١٧ نتيجة. ورد الجدولان باللغتين.'],
  ['Lusail University test. Five of six flags were the same footer. The audit missed dynamically loaded Arabic. A Chrome extension is planned.', 'في اختبار جامعة لوسيل تكررت التذييلات في خمسة من ستة تنبيهات. لم يلتقط التدقيق العربية المحمّلة لاحقًا. نخطط لتطوير إضافة لمتصفح كروم.'],
  ['University web teams in Qatar are the first prospective buyers. Banks and public agencies could follow.', 'فرق مواقع الجامعات في قطر هي أول فئة مستهدفة، تليها البنوك والجهات الحكومية.'],
  ['Five subscriptions at a proposed annual price of USD 5,000 to 15,000 would yield USD 25,000 to 75,000 a year. Pricing remains untested.', 'قد تدرّ خمسة اشتراكات إيرادات سنوية بين ٢٥ و٧٥ ألف دولار أمريكي. الأسعار مقترحة ولم تُختبر بعد.'],
  ['Robert Laws seeks a university pilot in Doha to measure staff time, missed changes and false alarms, then test willingness to pay.', 'يسعى روبرت لوز إلى تجربة مع جامعة في الدوحة لقياس وقت العمل والتعديلات الفائتة والإنذارات الخاطئة ومدى الاستعداد للدفع.']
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
    ? 'الشريحة ' + (index + 1).toLocaleString('ar-EG') + ' من ٨'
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
