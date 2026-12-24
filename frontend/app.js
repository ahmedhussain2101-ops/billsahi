/* BillSahi — front end.
   No framework, no CDN, no external fonts: it must work on a cheap phone on a
   weak connection, and inside a sandboxed preview. Everything it needs is served
   from the same origin as the API. */

'use strict';

/* ─────────────────────────── i18n ─────────────────────────── */
const STRINGS = {
  en: {
    'hero.title': 'Is your electricity bill legal?',
    'hero.ur': '',
    'hero.sub': "Upload a photo of your LESCO bill. BillSahi checks it against NEPRA's own rules, shows you the evidence, works out the rupees, and writes the complaint in Urdu and English.",
    'principle.ai': 'AI reads the bill', 'principle.rules': 'Rules make the decision',
    'trust.rules': 'named rules', 'trust.days': 'day legal billing month', 'trust.stored': 'bills stored',
    'upload.photo': 'Take a photo of your bill', 'upload.hint': 'Point the camera at the bill — processed in memory, never stored',
    'upload.choose': 'Choose a photo or PDF you already have',
    'upload.drop': '…or drop the file here',
    'upload.privacy': 'No sign-up. No CNIC. Your bill is never saved.',
    'duplicate.title': 'No PDF? Get your duplicate bill from LESCO',
    'duplicate.sub': 'Official PITC portal — enter your reference number, download the PDF, then bring it back here.',
    'history.title': 'Add earlier bills (optional)',
    'history.sub': 'Add up to four earlier bills. This strengthens the check for repeated estimated billing and compares this month with the same month last year. They are read in memory and never stored.',
    'history.choose': 'Choose earlier bills',
    'history.read': 'Read earlier bills and strengthen history',
    'history.none': 'No earlier bills selected yet.',
    'reference.title': 'Check the reference number',
    'reference.sub': 'A LESCO reference number has 14 digits and may end in U for urban or R for rural. This checks the format only; it does not guess a subdivision from disputed digit groups.',
    'reference.button': 'Check reference number',
    'reference.missing': 'Type or paste the reference number first, then check it.',
    'samples.title': 'No bill to hand? Try a real example',
    'samples.sub': 'Each one reproduces a pattern NEPRA itself has documented.',
    'manual.title': 'Or type six numbers from the bill',
    'manual.sub': 'Works with no photo and no internet reader — every rule still runs.',
    'manual.cta': 'Enter the fields',
    'what.title': 'What exactly does BillSahi check?',
    'step.upload': 'Upload', 'step.confirm': 'Confirm', 'step.verdict': 'Verdict', 'step.complaint': 'Complaint',
    'fields.title': 'Check what was read from your bill',
    'fields.advanced': 'More fields (optional — the more you give, the stronger the check)',
    'fields.run': 'Check this bill',
    'meter.title': 'Your own meter photo (optional, but powerful)',
    'meter.sub': 'If your meter shows less than the bill charges, that is the strongest evidence you can have.',
    'meter.cta': 'Add a photo of my meter',
    'verdict.checks': 'Every rule, and what it found',
    'verdict.complaint': 'Write my complaint', 'verdict.download': 'Download this report',
    'verdict.edit': 'Correct the details', 'verdict.another': 'Check another bill',
    'complaint.title': 'Your complaint is ready',
    'complaint.sub': 'It names the rule, sets out the evidence and states the amount. Nothing has been sent — that is always your choice.',
    'complaint.lesco': 'To LESCO', 'complaint.nepra': 'To NEPRA', 'complaint.both': 'Both',
    'complaint.include': 'Include my name, address and reference number (needed to file it)',
    'complaint.copy': 'Copy the complaint', 'complaint.download': 'Download as a text file',
    'complaint.share': 'Share on WhatsApp',
    'complaint.disclaimer': 'BillSahi shows a possible violation of a named rule. It does not allege fraud and it is not legal advice. Whether to send this complaint is entirely your decision.',
    'common.back': 'Back',
    'footer.built': 'Built for HackX 2026 · SPADES, LUMS · by The Mickey Mouse Clubhouse. Bills are processed in memory and never stored.',
  },
  ur: {
    'hero.title': 'کیا آپ کا بجلی کا بل قانونی ہے؟',
    'hero.ur': '',
    'hero.sub': 'اپنے لیسکو بل کی تصویر لگائیں۔ بل ساہی اسے نیپرا کے اپنے اصولوں پر جانچتا ہے، ثبوت دکھاتا ہے، روپوں میں حساب بتاتا ہے، اور شکایت اردو اور انگریزی میں تیار کر دیتا ہے۔',
    'principle.ai': 'اے آئی بل پڑھتا ہے', 'principle.rules': 'فیصلہ اصول کرتے ہیں',
    'trust.rules': 'نامزد اصول', 'trust.days': 'دن قانونی بلنگ مدت', 'trust.stored': 'بل محفوظ',
    'upload.photo': 'اپنے بل کی تصویر لیں', 'upload.hint': 'کیمرہ بل کی طرف کریں — میموری میں پروسیس، کبھی محفوظ نہیں ہوتا',
    'upload.choose': 'پہلے سے موجود تصویر یا پی ڈی ایف منتخب کریں',
    'upload.drop': '…یا فائل یہاں چھوڑ دیں',
    'upload.privacy': 'نہ رجسٹریشن، نہ شناختی کارڈ۔ آپ کا بل کبھی محفوظ نہیں کیا جاتا۔',
    'duplicate.title': 'پی ڈی ایف نہیں؟ لیسکو سے ڈپلیکیٹ بل حاصل کریں',
    'duplicate.sub': 'سرکاری PITC پورٹل — ریفرنس نمبر درج کریں، پی ڈی ایف ڈاؤن لوڈ کریں، پھر یہاں واپس لائیں۔',
    'history.title': 'پچھلے بل شامل کریں (اختیاری)',
    'history.sub': 'زیادہ سے زیادہ چار پچھلے بل شامل کریں۔ اس سے بار بار تخمینی بلنگ کی جانچ مضبوط ہوگی اور اس مہینے کا گزشتہ سال کے اسی مہینے سے موازنہ ہوگا۔ بل میموری میں پڑھے جاتے ہیں اور محفوظ نہیں کیے جاتے۔',
    'history.choose': 'پچھلے بل منتخب کریں',
    'history.read': 'پچھلے بل پڑھ کر تاریخ مضبوط کریں',
    'history.none': 'ابھی کوئی پچھلا بل منتخب نہیں کیا گیا۔',
    'reference.title': 'ریفرنس نمبر جانچیں',
    'reference.sub': 'لیسکو ریفرنس نمبر کے 14 ہندسے ہوتے ہیں اور آخر میں U (شہری) یا R (دیہی) آ سکتا ہے۔ یہ صرف شکل جانچتا ہے؛ متنازع ہندسوں گروپوں سے سب ڈویژن کا اندازہ نہیں لگاتا۔',
    'reference.button': 'ریفرنس نمبر جانچیں',
    'reference.missing': 'پہلے ریفرنس نمبر درج یا پیسٹ کریں، پھر جانچیں۔',
    'samples.title': 'بل پاس نہیں؟ ایک حقیقی مثال آزمائیں',
    'samples.sub': 'ہر مثال اسی طرح کی ہے جیسی نیپرا خود ریکارڈ کر چکا ہے۔',
    'manual.title': 'یا بل سے چھ عدد خود درج کریں',
    'manual.sub': 'بغیر تصویر کے بھی کام کرتا ہے — ہر اصول پھر بھی چلتا ہے۔',
    'manual.cta': 'خود درج کریں',
    'what.title': 'بل ساہی کیا کیا جانچتا ہے؟',
    'step.upload': 'اپ لوڈ', 'step.confirm': 'تصدیق', 'step.verdict': 'نتیجہ', 'step.complaint': 'شکایت',
    'fields.title': 'دیکھیں بل سے کیا پڑھا گیا',
    'fields.advanced': 'مزید معلومات (اختیاری — جتنا زیادہ، جانچ اتنی مضبوط)',
    'fields.run': 'یہ بل جانچیں',
    'meter.title': 'آپ کے اپنے میٹر کی تصویر (اختیاری مگر بہت مؤثر)',
    'meter.sub': 'اگر میٹر پر بل سے کم ریڈنگ ہے تو یہ سب سے مضبوط ثبوت ہے۔',
    'meter.cta': 'میرے میٹر کی تصویر شامل کریں',
    'verdict.checks': 'ہر اصول اور اس کا نتیجہ',
    'verdict.complaint': 'میری شکایت لکھیں', 'verdict.download': 'یہ رپورٹ محفوظ کریں',
    'verdict.edit': 'معلومات درست کریں', 'verdict.another': 'دوسرا بل جانچیں',
    'complaint.title': 'آپ کی شکایت تیار ہے',
    'complaint.sub': 'اس میں اصول، ثبوت اور رقم درج ہے۔ کچھ بھیجا نہیں گیا — فیصلہ ہمیشہ آپ کا ہے۔',
    'complaint.lesco': 'لیسکو کو', 'complaint.nepra': 'نیپرا کو', 'complaint.both': 'دونوں',
    'complaint.include': 'میرا نام، پتہ اور ریفرنس نمبر شامل کریں (درج کروانے کے لیے ضروری)',
    'complaint.copy': 'شکایت کاپی کریں', 'complaint.download': 'ٹیکسٹ فائل محفوظ کریں',
    'complaint.share': 'واٹس ایپ پر بھیجیں',
    'complaint.disclaimer': 'بل ساہی کسی نامزد اصول کی ممکنہ خلاف ورزی دکھاتا ہے۔ یہ فراڈ کا الزام نہیں اور قانونی مشورہ نہیں۔ شکایت بھیجنے یا نہ بھیجنے کا فیصلہ مکمل طور پر آپ کا ہے۔',
    'common.back': 'واپس',
    'footer.built': 'ہیکس ۲۰۲۶ · اسپاڈیز، لمز · دی مکی ماؤس کلب ہاؤس کی جانب سے۔ بل میموری میں پروسیس ہوتے ہیں، کبھی محفوظ نہیں ہوتے۔',
  }
};

/* ─────────────────────────── state ─────────────────────────── */
const state = {
  lang: 'en', fields: {}, confidence: {}, source: null, sourceDetail: '',
  report: null, complaint: null, addressee: 'lesco', clang: 'ur', about: null,
  warnings: [], earlierFiles: [], historySummary: null,
};

/* ─────────────────────────── helpers ─────────────────────────── */
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));
function t(key) { return (STRINGS[state.lang] && STRINGS[state.lang][key]) || STRINGS.en[key] || key; }
function esc(s) {
  return String(s === null || s === undefined ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
function rs(v) {
  if (v === null || v === undefined || isNaN(v)) return '—';
  return 'Rs ' + Number(v).toLocaleString('en-PK', { maximumFractionDigits: 0 });
}
function rs2(v) {
  if (v === null || v === undefined || isNaN(v)) return '—';
  return 'Rs ' + Number(v).toLocaleString('en-PK', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/** Counts a rupee figure up from zero — small, cheap, and it makes the number land. */
function countUp(el, target) {
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    el.textContent = rs(target); return;
  }
  const dur = 850, start = performance.now();
  function tick(now) {
    const p = Math.min(1, (now - start) / dur);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = rs(Math.round(target * eased));
    if (p < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

function applyLang() {
  document.documentElement.lang = state.lang === 'ur' ? 'ur' : 'en';
  $$('[data-i18n]').forEach((el) => {
    const val = t(el.getAttribute('data-i18n'));
    if (val !== '') el.textContent = val;
  });
  $('#langToggle').textContent = state.lang === 'ur' ? 'English' : 'اردو';
  document.body.classList.toggle('ur', state.lang === 'ur');
}

function show(id) {
  $$('.screen').forEach((s) => s.classList.remove('is-active'));
  const el = document.getElementById('screen-' + id);
  if (el) { el.classList.add('is-active'); window.scrollTo({ top: 0, behavior: 'smooth' }); }
}
function busy(on, text) { $('#busy').hidden = !on; if (text) $('#busyText').textContent = text; }

let toastTimer;
function toast(msg) {
  const el = $('#toast');
  el.textContent = msg; el.classList.add('is-on');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('is-on'), 2800);
}

async function api(path, options) {
  const res = await fetch(path, options);
  if (!res.ok) {
    let detail = 'Request failed';
    try { const j = await res.json(); detail = j.detail || JSON.stringify(j); } catch (e) { /* ignore */ }
    throw new Error(detail);
  }
  return res.json();
}

/* ─────────────────────────── field definitions ─────────────────────────── */
const MAIN_FIELDS = [
  { name: 'billing_month', label: 'Billing month', ur: 'بلنگ کا مہینہ', type: 'text', placeholder: 'Dec-2026' },
  { name: 'units_billed', label: 'Units billed', ur: 'یونٹس', type: 'number', placeholder: '212' },
  { name: 'reading_date_previous', label: 'Previous reading date', ur: 'پچھلی ریڈنگ تاریخ', type: 'date' },
  { name: 'reading_date_current', label: 'Present reading date', ur: 'موجودہ ریڈنگ تاریخ', type: 'date' },
  { name: 'category_applied', label: 'Category on the bill', ur: 'کیٹیگری', type: 'select',
    options: [['unknown', 'Not sure / not shown'], ['lifeline', 'Lifeline'], ['protected', 'Protected'], ['unprotected', 'Un-protected']] },
  { name: 'total_payable', label: 'Total payable', ur: 'واجب الادا رقم', type: 'number', placeholder: '10989' },
];
const EXTRA_FIELDS = [
  { name: 'meter_reading_previous', label: 'Previous meter reading', ur: 'پچھلی ریڈنگ', type: 'number' },
  { name: 'meter_reading_current', label: 'Present meter reading', ur: 'موجودہ ریڈنگ', type: 'number' },
  { name: 'reference_number', label: 'Reference number', ur: 'ریفرنس نمبر', type: 'text' },
  { name: 'consumer_id', label: 'Consumer ID', ur: 'کنزیومر آئی ڈی', type: 'text' },
  { name: 'sub_division', label: 'Sub-division office on bill', ur: 'سب ڈویژن دفتر', type: 'text' },
  { name: 'connection_class', label: 'Connection type', ur: 'کنکشن کی قسم', type: 'select',
    options: [['', 'Not read'], ['urban', 'Urban (U)'], ['rural', 'Rural (R)']] },
  { name: 'consumer_name', label: 'Consumer name', ur: 'صارف کا نام', type: 'text' },
  { name: 'address', label: 'Address', ur: 'پتہ', type: 'text' },
  { name: 'meter_number', label: 'Meter number', ur: 'میٹر نمبر', type: 'text' },
  { name: 'sanctioned_load_kw', label: 'Sanctioned load (kW)', ur: 'منظور شدہ لوڈ', type: 'number' },
  { name: 'energy_charges', label: 'Energy charges', ur: 'انرجی چارجز', type: 'number' },
  { name: 'arrears', label: 'Arrears on the bill', ur: 'بقایا جات', type: 'number' },
  { name: 'previous_year_same_month_units', label: 'Same month last year (units)', ur: 'گزشتہ سال اسی مہینے', type: 'number' },
  { name: 'consecutive_estimated_bills', label: 'Estimated bills in a row', ur: 'مسلسل تخمینی بل', type: 'number' },
  { name: 'user_meter_reading', label: 'Your own meter reading', ur: 'آپ کے میٹر کی ریڈنگ', type: 'number' },
  { name: 'billing_type', label: 'Reading type', ur: 'ریڈنگ کی قسم', type: 'select',
    options: [['', 'Not sure'], ['actual', 'Actual reading'], ['estimated', 'Estimated / average'], ['defective_average', 'Defective meter average']] },
  { name: 'meter_snapshot_present', label: 'Meter snapshot on the bill?', ur: 'بل پر میٹر کی تصویر؟', type: 'select',
    options: [['', 'Not sure'], ['true', 'Yes'], ['false', 'No']] },
  { name: 'meter_snapshot_reading', label: 'Reading shown in the snapshot', ur: 'تصویر میں ریڈنگ', type: 'number' },
  { name: 'meter_snapshot_legible', label: 'Is the snapshot legible?', ur: 'کیا تصویر واضح ہے؟', type: 'select',
    options: [['', 'Not sure'], ['true', 'Yes'], ['false', 'No']] },
];
const BOOL_FIELDS = new Set(['meter_snapshot_present', 'meter_snapshot_legible']);

function renderField(f) {
  const wrap = document.createElement('div');
  wrap.className = 'field';
  const conf = state.confidence[f.name];
  if (conf !== undefined && conf < 0.75) wrap.classList.add('is-low');

  const id = 'f_' + f.name;
  const label = document.createElement('label');
  label.setAttribute('for', id);
  label.innerHTML = esc(f.label) + (f.ur ? ' <span class="ur">' + esc(f.ur) + '</span>' : '');
  wrap.appendChild(label);

  let input;
  const value = state.fields[f.name];
  if (f.type === 'select') {
    input = document.createElement('select');
    (f.options || []).forEach(([v, txt]) => {
      const o = document.createElement('option');
      o.value = v; o.textContent = txt; input.appendChild(o);
    });
    let current = value;
    if (BOOL_FIELDS.has(f.name)) current = value === true ? 'true' : value === false ? 'false' : '';
    if (current === undefined || current === null) current = f.name === 'category_applied' ? 'unknown' : '';
    input.value = String(current);
  } else {
    input = document.createElement('input');
    input.type = f.type;
    if (f.placeholder) input.placeholder = f.placeholder;
    if (value !== undefined && value !== null) input.value = String(value);
    if (f.type === 'number') { input.inputMode = 'decimal'; input.step = 'any'; }
  }
  input.id = id; input.name = f.name;
  input.addEventListener('change', () => {
    wrap.classList.remove('is-low');
    const c = wrap.querySelector('.conf');
    if (c) { c.className = 'conf conf-high'; c.textContent = 'confirmed by you'; }
  });
  wrap.appendChild(input);

  if (conf !== undefined) {
    const c = document.createElement('span');
    const level = conf >= 0.85 ? 'high' : conf >= 0.6 ? 'medium' : 'low';
    c.className = 'conf conf-' + level;
    c.textContent = level === 'high' ? 'read clearly' :
      level === 'medium' ? 'please check this value' : 'unclear — please correct it';
    wrap.appendChild(c);
  }
  return wrap;
}

function clearOptionalBillTools() {
  state.earlierFiles = [];
  state.historySummary = null;
  const chosen = $('#earlierChosen');
  if (chosen) chosen.textContent = t('history.none');
  const input = $('#earlierBills');
  if (input) input.value = '';
  ['historyResult', 'referenceResult'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) { el.hidden = true; el.textContent = ''; }
  });
}

function renderForms() {
  const main = $('#fieldsForm'); main.innerHTML = '';
  MAIN_FIELDS.forEach((f) => main.appendChild(renderField(f)));
  const adv = $('#advancedForm'); adv.innerHTML = '';
  EXTRA_FIELDS.forEach((f) => adv.appendChild(renderField(f)));

  const low = Object.entries(state.confidence).filter(([, v]) => v < 0.75).map(([k]) => k);
  const warn = $('#confirmWarning');
  const messages = (state.warnings || []).slice();
  if (low.length) {
    messages.push(`${low.length} field(s) were not read clearly (${low.join(', ')}). Please correct them below — no verdict is shown on a field BillSahi is unsure about.`);
  }
  if (messages.length) {
    warn.hidden = false; warn.className = 'notice notice-warn';
    warn.textContent = messages.join(' ');
  } else { warn.hidden = true; }

  const srcMap = {
    claude: 'Read by the AI reader. Every value below was transcribed from your bill — check them before continuing.',
    ocr_image: 'Read on this device by local OCR (no internet AI used). Photos are harder to read than documents, so please check each value.',
    pdf_text: 'Read directly from the text of your PDF bill.',
    manual: 'Nothing was read automatically. Type the values printed on your bill — every rule still runs.',
    sample: 'This is one of the built-in example bills.',
  };
  let note = srcMap[state.source] || '';
  if (state.sourceDetail) note += '  (' + state.sourceDetail + ')';
  $('#readerNote').textContent = note;
}

function collectFields() {
  const out = Object.assign({}, state.fields);
  MAIN_FIELDS.concat(EXTRA_FIELDS).forEach((f) => {
    const el = document.getElementById('f_' + f.name);
    if (!el) return;
    const v = el.value;
    if (v === '' || v === null) { delete out[f.name]; return; }
    if (f.type === 'number') { const n = parseFloat(String(v).replace(/,/g, '')); if (!isNaN(n)) out[f.name] = n; else delete out[f.name]; return; }
    if (BOOL_FIELDS.has(f.name)) { out[f.name] = v === 'true' ? true : v === 'false' ? false : null; return; }
    out[f.name] = v;
  });
  out.utility = 'LESCO';
  return out;
}

/* ─────────────────────────── upload & extract ─────────────────────────── */
const MAX_UPLOAD_BYTES = 4 * 1024 * 1024;   // Vercel's serverless limit is 4.5 MB per request
const MAX_EDGE = 1600;

/** Shrinks a phone photo before it is sent, so a 10 MB camera shot still uploads. */
async function shrinkImage(file) {
  if (!file.type || !file.type.startsWith('image/')) return { file, note: '' };
  if (file.size <= 900 * 1024) return { file, note: '' };
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, MAX_EDGE / Math.max(bitmap.width, bitmap.height));
    const w = Math.round(bitmap.width * scale), h = Math.round(bitmap.height * scale);
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    canvas.getContext('2d').drawImage(bitmap, 0, 0, w, h);
    const blob = await new Promise((res) => canvas.toBlob(res, 'image/jpeg', 0.85));
    if (!blob || blob.size >= file.size) return { file, note: '' };
    const smaller = new File([blob], (file.name || 'bill').replace(/\.\w+$/, '') + '.jpg', { type: 'image/jpeg' });
    return { file: smaller, note: 'Photo reduced from ' + (file.size / 1048576).toFixed(1) + ' MB to ' +
      (smaller.size / 1048576).toFixed(1) + ' MB before sending — nothing is lost that the reader needs.' };
  } catch (err) { return { file, note: '' }; }
}

/** Explains, in plain words and on screen, why an upload failed — with the file's own details,
 *  so the problem can be reported without guessing. */
function uploadError(message, file) {
  const box = $('#uploadError');
  if (!box) { toast(message); return; }
  const details = file
    ? ' [file: ' + (file.name || 'unnamed') + ', ' + (file.type || 'unknown type') + ', ' +
      (file.size / 1024).toFixed(0) + ' KB]'
    : '';
  box.hidden = false;
  box.innerHTML = '<strong>' + esc(message) + '</strong><span class="err-detail">' + esc(details) + '</span>' +
    '<br><span class="err-help">You can still continue — press “Enter the fields” below and type the six ' +
    'numbers from your bill. Every rule still runs.</span>';
  box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

async function handleFile(file) {
  if (!file) return;
  const errBox = $('#uploadError');
  if (errBox) errBox.hidden = true;
  busy(true, state.lang === 'ur' ? 'آپ کا بل پڑھا جا رہا ہے…' : 'Reading your bill…');
  try {
    const { file: toSend, note } = await shrinkImage(file);
    if (toSend.size > MAX_UPLOAD_BYTES) {
      throw new Error('That file is ' + (toSend.size / 1048576).toFixed(1) + ' MB, which is too large to send. ' +
        'Please photograph the bill again, or type the six key fields by hand — every rule still runs.');
    }
    const fd = new FormData();
    fd.append('file', toSend);
    const result = await api('/api/extract', { method: 'POST', body: fd });

    const readSomething = result.fields && Object.keys(result.fields).filter((k) => k !== 'utility').length > 0;
    state.fields = result.fields || {};
    state.confidence = (result.confidence && result.confidence.values) || {};
    state.source = result.source;
    state.sourceDetail = result.source_detail;
    state.warnings = result.warnings || [];
    clearOptionalBillTools();
    renderForms();

    if (!readSomething) {
      // stay on this screen and say so plainly, rather than pretending it worked
      busy(false);
      uploadError(
        (result.warnings && result.warnings[0]) ||
        'Nothing could be read from that file. The photo may be too dark or too far away, or this copy may not be a LESCO bill.',
        file);
      return;
    }
    show('fields');
    if (result.warnings && result.warnings.length) toast(result.warnings[0]);
    else if (note) toast(note);
  } catch (err) {
    busy(false);
    const msg = (err && err.message) || '';
    uploadError(
      /failed to fetch|networkerror|load failed/i.test(msg)
        ? 'The app could not reach its own server, so the file was never sent. This is usually a deployment problem, not a problem with your phone — open /api/health on this site to check.'
        : (msg.length && msg.length < 220 ? msg : 'Could not read that file.'),
      file);
    return;
  } finally { busy(false); }
}

/** Says on the home screen whether the server can be reached and what it can read.
 *  A silent failure here is the difference between "my phone is broken" and
 *  "the deployment is broken" — so it is shown, not hidden. */
async function checkBackend() {
  const el = $('#backendStatus');
  if (!el) return;
  try {
    const h = await api('/api/health');
    let text, cls;
    if (h.claude_enabled) {
      text = '🟢 Ready — AI reader active (' + (h.claude_model || 'Claude') + '). Photos and PDFs can both be read.';
      cls = 'ok';
    } else if (h.ocr_enabled) {
      text = '🟢 Ready — reading bills on this device. Photos and PDFs can both be read.';
      cls = 'ok';
    } else {
      text = '🟡 Ready, but automatic photo reading is switched off here. PDFs and typing the fields both work — every rule still runs.';
      cls = 'warn';
    }
    if (h.tariff_stale) {
      text += ' ⚠ ' + (h.tariff_stale_note || 'The tariff configuration in use has expired; rupee figures may be out of date.');
      cls = 'warn';
    }
    el.className = 'backend-status ' + cls;
    el.textContent = text + '  · engine ' + h.engine_version;
  } catch (err) {
    el.className = 'backend-status bad';
    el.textContent = '🔴 Cannot reach the server, so uploads will not work. Open /api/health on this site — if that page is missing, the backend did not deploy.';
  }
}

async function loadSamples() {
  try {
    const list = await api('/api/samples');
    const wrap = $('#sampleList');
    wrap.innerHTML = '';
    list.forEach((s) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      const clean = s.id === 'clean-protected';
      btn.className = 'sample ' + (clean ? 'sev-ok' : (s.id === 'lifeline-over-50' ? '' : 'sev-bad'));
      btn.innerHTML =
        '<strong>' + esc(state.lang === 'ur' ? s.title_ur : s.title) + '</strong>' +
        '<span class="story">' + esc(s.story) + '</span>' +
        '<span class="tag">' + esc(s.expected) + '</span>';
      btn.addEventListener('click', () => useSample(s));
      wrap.appendChild(btn);
    });
  } catch (err) {
    $('#sampleList').innerHTML = '<p class="muted">Examples unavailable — the server could not be reached. ' +
      'The upload buttons above will not work either until that is fixed.</p>';
  }
}

function useSample(s) {
  state.fields = Object.assign({}, s.fields);
  state.confidence = {}; state.source = 'sample'; state.sourceDetail = s.title;
  state.warnings = []; clearOptionalBillTools();
  renderForms(); show('fields');
  toast('Example loaded: ' + s.title);
}


function bi(en, ur) { return state.lang === 'ur' ? ur : en; }

async function checkReferenceNumber() {
  const box = $('#referenceResult');
  if (!box) return;
  const input = document.getElementById('f_reference_number');
  const value = (input && input.value.trim()) || state.fields.reference_number || '';
  box.hidden = false;
  if (!String(value).trim()) {
    box.className = 'notice notice-warn';
    box.textContent = t('reference.missing');
    return;
  }
  busy(true, bi('Checking the reference number…', 'ریفرنس نمبر جانچا جا رہا ہے…'));
  try {
    const r = await api('/api/reference', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reference_number: value }),
    });
    const parts = [];
    if (r.valid_format) {
      parts.push(bi('This has 14 digits — the correct length for a LESCO reference number.', 'اس میں 14 ہندسے ہیں — لیسکو ریفرنس نمبر کی درست لمبائی۔'));
    } else {
      parts.push(state.lang === 'ur' && r.format_note_ur ? r.format_note_ur : r.format_note);
    }
    if (r.printed_groups) parts.push(bi('Grouped as printed: ', 'چھپے ہوئے گروپ: ') + r.printed_groups);
    if (r.connection_class) {
      parts.push(state.lang === 'ur'
        ? (r.connection_class === 'rural' ? 'آخر میں R ہے — دیہی کنکشن۔' : 'آخر میں U ہے — شہری کنکشن۔')
        : r.connection_class_note);
    } else if (r.connection_class_note && r.valid_format) {
      parts.push(r.connection_class_note);
    }
    if (r.internal_breakdown && r.internal_breakdown.note) {
      parts.push(state.lang === 'ur' ? r.internal_breakdown.note_ur : r.internal_breakdown.note);
    }
    box.className = 'notice ' + (r.valid_format ? 'notice-ok' : 'notice-warn');
    box.innerHTML = parts.filter(Boolean).map(esc).join('<br>');
  } catch (err) {
    box.className = 'notice notice-warn';
    box.textContent = bi('The reference number could not be checked just now. Compare it digit-by-digit with the printed bill.',
                         'ریفرنس نمبر اس وقت جانچا نہیں جا سکا۔ اسے اصل بل سے ہندسہ بہ ہندسہ ملائیں۔');
  } finally { busy(false); }
}

async function readEarlierBills() {
  const box = $('#historyResult');
  if (!state.earlierFiles || !state.earlierFiles.length) {
    if (box) {
      box.hidden = false; box.className = 'notice notice-warn';
      box.textContent = t('history.none');
    }
    return;
  }
  state.fields = collectFields();
  busy(true, bi('Reading earlier bills…', 'پچھلے بل پڑھے جا رہے ہیں…'));
  const notes = [];
  const fileLines = [];
  let counted = 0;
  let privacy = '';
  try {
    // Sent one at a time so a bundle of PDFs cannot breach the serverless request-size limit.
    for (const original of state.earlierFiles.slice(0, 4)) {
      const prepared = await shrinkImage(original);
      const file = prepared.file;
      if (file.size > MAX_UPLOAD_BYTES) {
        fileLines.push((original.name || 'Bill') + ': ' + bi('skipped because it is still larger than 4 MB after preparation.', 'چھوڑ دیا گیا کیونکہ تیاری کے بعد بھی یہ 4 ایم بی سے بڑا ہے۔'));
        continue;
      }
      const fd = new FormData();
      fd.append('current', JSON.stringify(state.fields));
      fd.append('earlier', file, file.name || 'earlier-bill');
      try {
        const res = await api('/api/history', { method: 'POST', body: fd });
        state.fields = res.fields || state.fields;
        const h = res.history || {};
        counted += Number(h.bills_counted || 0);
        privacy = h.privacy || privacy;
        (h.notes || []).forEach((n) => { if (!notes.includes(n)) notes.push(n); });
        const reported = res.files || [];
        if (reported.length) {
          reported.forEach((f) => {
            fileLines.push((f.file || original.name || 'Bill') + ': ' +
              (f.read ? bi('read', 'پڑھا گیا') : bi('could not be read', 'پڑھا نہیں جا سکا')) +
              (f.billing_month ? ' — ' + f.billing_month : '') +
              (f.units !== null && f.units !== undefined ? ' — ' + f.units + ' ' + bi('units', 'یونٹس') : '') +
              (f.reason ? ' (' + f.reason + ')' : ''));
          });
        } else {
          fileLines.push((original.name || 'Bill') + ': ' + bi('sent', 'بھیجا گیا'));
        }
      } catch (err) {
        fileLines.push((original.name || 'Bill') + ': ' + bi('could not be read', 'پڑھا نہیں جا سکا') + ' (' + err.message + ')');
      }
    }
    state.historySummary = { bills_counted: counted, notes: notes, files: fileLines };
    renderForms();
    if (box) {
      const lines = [];
      lines.push(counted
        ? bi('Earlier bills strengthened the history (' + counted + ' counted).', 'پچھلے بلوں نے تاریخ مضبوط کی (' + counted + ' شمار ہوئے)۔')
        : bi('No earlier bill could be counted. The current bill can still be checked, but repeated-estimated-billing evidence will rely on what is printed on it.',
             'کوئی پچھلا بل شمار نہیں ہو سکا۔ موجودہ بل پھر بھی جانچا جا سکتا ہے، لیکن بار بار تخمینی بلنگ کا ثبوت خود اسی بل پر درج معلومات پر منحصر ہوگا۔'));
      notes.forEach((n) => lines.push(n));
      fileLines.forEach((n) => lines.push(n));
      lines.push(privacy || bi('Earlier bills were read in memory and were not stored.', 'پچھلے بل میموری میں پڑھے گئے اور محفوظ نہیں کیے گئے۔'));
      box.hidden = false;
      box.className = 'notice ' + (counted ? 'notice-ok' : 'notice-warn');
      box.innerHTML = lines.map(esc).join('<br>');
    }
    toast(counted ? bi('Earlier bills added to the history.', 'پچھلے بل تاریخ میں شامل کر دیے گئے۔')
                  : bi('Earlier bills could not be counted.', 'پچھلے بل شمار نہیں ہو سکے۔'));
  } finally { busy(false); }
}

/* ─────────────────────────── audit ─────────────────────────── */
async function runAudit() {
  const fields = collectFields();
  state.fields = fields;
  busy(true, state.lang === 'ur' ? 'اصولوں پر جانچ ہو رہی ہے…' : 'Checking against NEPRA’s rules…');
  try {
    const report = await api('/api/audit', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fields, confidence: { values: state.confidence }, confirmed: Object.keys(fields) }),
    });
    state.report = report;
    renderVerdict();
    show('verdict');
  } catch (err) { toast('Could not run the check: ' + err.message); }
  finally { busy(false); }
}

const STATUS_ICON = { pass: '✓', fail: '!', warning: '!', needs_data: '?', not_applicable: '–' };

function renderVerdict() {
  const r = state.report;
  const card = $('#verdictCard');
  let cls, badge;
  if (r.verdict === 'violation_found') {
    cls = 'verdict-bad'; badge = state.lang === 'ur' ? 'خلاف ورزی پائی گئی' : 'Possible violation';
  } else if (r.verdict === 'needs_more_data') {
    cls = 'verdict-warn'; badge = state.lang === 'ur' ? 'مزید معلومات درکار' : 'More detail needed';
  } else {
    cls = 'verdict-ok'; badge = state.lang === 'ur' ? 'کوئی خلاف ورزی نہیں' : 'No violation found';
  }

  const chips = [];
  if (r.bill.reference_masked) chips.push('Ref ' + r.bill.reference_masked);
  if (r.bill.billing_month) chips.push(r.bill.billing_month);
  if (r.bill.units_billed !== null && r.bill.units_billed !== undefined) chips.push(r.bill.units_billed + ' units');
  if (r.bill.billing_days) chips.push(r.bill.billing_days + ' days between readings');
  if (r.bill.category_applied) chips.push(r.bill.category_applied);

  card.className = 'verdict-card ' + cls;
  card.innerHTML =
    '<span class="verdict-badge">' + esc(badge) + '</span>' +
    '<p class="verdict-headline">' + esc(state.lang === 'ur' ? r.headline_ur : r.headline) + '</p>' +
    (state.lang === 'ur' ? '' : '<p class="verdict-ur ur" dir="rtl" lang="ur">' + esc(r.headline_ur) + '</p>') +
    '<p class="verdict-meta">' + chips.map((c) => '<span>' + esc(c) + '</span>').join('') + '</p>' +
    (r.provisional ? '<p class="verdict-note">Some fields are still unconfirmed — correct them and run the check again before acting.</p>' : '');

  /* ── money panel ── */
  const o = r.overcharge;
  const panel = $('#overchargePanel');
  let html = '<div class="money">';
  if (o.total_pkr > 0) {
    html += '<div class="money-amount" id="moneyBig">Rs 0</div>';
    html += '<div class="money-label">' + (state.lang === 'ur'
      ? 'اندازاً زیادہ وصولی — اس ماہ کے لیے' : 'Estimated overcharge for this billing month') +
      ' <span class="flag flag-src">estimate · ' + esc(o.confidence) + ' confidence</span></div>';
  } else {
    html += '<div class="money-amount zero">Rs 0</div>';
    html += '<div class="money-label">' + (r.verdict === 'violation_found'
      ? (state.lang === 'ur' ? 'اصول کی خلاف ورزی موجود ہے، مگر رقم نکالی نہیں جا سکی'
                              : 'A rule appears to have been broken, but the amount cannot be worked out from what was legible')
      : (state.lang === 'ur' ? 'کوئی اضافی وصولی نہیں پائی گئی' : 'No excess charging found')) + '</div>';
  }

  /* visual comparison: what was charged, against what the rules allow */
  if (o.printed_total && o.corrected_total && o.total_pkr > 0) {
    const max = Math.max(o.printed_total, o.corrected_total);
    html += '<div class="compare">' +
      '<div class="compare-row"><div class="compare-top"><span>Charged this month</span><b>' + esc(rs2(o.printed_total)) + '</b></div>' +
        '<div class="bar bar-charged"><i data-w="' + (100 * o.printed_total / max) + '"></i></div></div>' +
      '<div class="compare-row"><div class="compare-top"><span>What the rules allow</span><b>' + esc(rs2(o.corrected_total)) + '</b></div>' +
        '<div class="bar bar-correct"><i data-w="' + (100 * o.corrected_total / max) + '"></i></div></div>' +
      '</div>';
  }

  if (o.steps && o.steps.length) {
    html += '<div class="money-steps">';
    o.steps.forEach((s) => {
      html += '<div class="money-row"><span>' + esc(s.label) +
        (s.note ? '<span class="note">' + esc(s.note) + '</span>' : '') +
        '</span><span class="amt">' + esc(rs2(s.amount)) + '</span></div>';
    });
    html += '<div class="money-row total"><span>Estimated overcharge</span><span class="amt">' + esc(rs2(o.total_pkr)) + '</span></div>';
    html += '</div>';
  }

  html += '<details class="working"><summary>' + (state.lang === 'ur' ? 'یہ رقم کیسے نکالی گئی؟' : 'How was this worked out?') + '</summary>';
  html += '<p class="muted" style="margin-top:10px">' + esc(o.basis) + '</p>';
  if (o.corrected_breakdown) {
    html += '<div class="money-steps"><strong>' + esc(o.corrected_breakdown.label) + ' — ' + esc(rs2(o.corrected_breakdown.total)) + '</strong>';
    html += '<div class="muted">' + esc(o.corrected_breakdown.units + ' units · ' + o.corrected_breakdown.category + ' rates') + '</div>';
    o.corrected_breakdown.lines.forEach((l) => {
      html += '<div class="money-row"><span>' + esc(l.label) + (l.note ? '<span class="note">' + esc(l.note) + '</span>' : '') +
        '</span><span class="amt">' + esc(rs2(l.amount)) + '</span></div>';
    });
    (o.corrected_breakdown.notes || []).forEach((n) => { html += '<p class="muted">· ' + esc(n) + '</p>'; });
    html += '</div>';
  }
  html += '<p class="disclaimer">' + esc(o.disclaimer) + '</p></details></div>';
  panel.innerHTML = html;

  /* animate the bars in, and count the rupees up */
  requestAnimationFrame(() => {
    panel.querySelectorAll('.bar i').forEach((b) => { b.style.width = b.getAttribute('data-w') + '%'; });
    const big = document.getElementById('moneyBig');
    if (big) countUp(big, o.total_pkr);
  });

  const list = $('#checkList');
  list.innerHTML = '';
  r.checks.forEach((c) => list.appendChild(renderCheck(c)));
  $('#toComplaint').disabled = false;
}

function renderCheck(c) {
  const el = document.createElement('article');
  el.className = 'check ' + c.status;
  const amount = c.overcharge_pkr > 0 ? '<span class="check-amount">' + esc(rs(c.overcharge_pkr)) + '</span>' : '';
  el.innerHTML =
    '<div class="check-head" role="button" tabindex="0">' +
      '<span class="check-icon" aria-hidden="true">' + (STATUS_ICON[c.status] || '•') + '</span>' +
      '<span class="check-main">' +
        '<p class="check-title">' + esc(state.lang === 'ur' ? c.title_ur : c.title) + '</p>' +
        '<p class="check-sum">' + esc(state.lang === 'ur' ? c.summary_ur : c.summary) + '</p>' +
        (state.lang === 'ur' ? '' : '<p class="check-ur ur" dir="rtl" lang="ur">' + esc(c.summary_ur) + '</p>') +
      '</span>' + amount +
      '<span class="check-chevron" aria-hidden="true">▾</span>' +
    '</div>' +
    '<div class="check-body">' +
      '<div class="rule-cite"><span class="clause">' + esc(c.rule.clause) + '</span>' +
        '<span class="muted" style="margin:0">' + esc(c.rule.source) + '</span>' + esc(c.rule.text) + '</div>' +
      (c.evidence && c.evidence.length ? '<ul class="ev-list">' + c.evidence.map((e) =>
        '<li>' + esc(e.label) + (e.value ? ': <strong>' + esc(e.value) + '</strong>' : '') +
        ' <span class="ev-src">' + esc(e.source) + '</span></li>').join('') + '</ul>' : '') +
      (c.overcharge_basis ? '<p class="muted"><strong>Amount:</strong> ' + esc(c.overcharge_basis) + '</p>' : '') +
      (c.remedy ? '<div class="remedy"><strong>' + (state.lang === 'ur' ? 'کیا مطالبہ کریں: ' : 'What to ask for: ') + '</strong>' +
        esc(state.lang === 'ur' ? c.remedy_ur : c.remedy) +
        (state.lang === 'ur' ? '' : (c.remedy_ur ? '<br><span class="ur" dir="rtl" lang="ur">' + esc(c.remedy_ur) + '</span>' : '')) + '</div>' : '') +
      '<p class="muted" style="margin-top:10px">Confidence in this check: ' + esc(c.confidence) + '</p>' +
    '</div>';
  const head = el.querySelector('.check-head');
  const toggle = () => el.classList.toggle('is-open');
  head.addEventListener('click', toggle);
  head.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
  if (c.status === 'fail') el.classList.add('is-open');
  return el;
}

/* ─────────────────────────── complaint ─────────────────────────── */
async function buildComplaint() {
  busy(true, state.lang === 'ur' ? 'شکایت تیار کی جا رہی ہے…' : 'Writing your complaint…');
  try {
    const res = await api('/api/complaint', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        fields: state.fields,
        include_personal_details: $('#includeDetails').checked,
        addressee: state.addressee,
        complainant_name: state.fields.consumer_name || null,
        complainant_address: state.fields.address || null,
      }),
    });
    state.complaint = res.complaint;
    renderComplaint();
  } catch (err) { toast('Could not build the complaint: ' + err.message); }
  finally { busy(false); }
}

function renderComplaint() {
  if (!state.complaint) return;
  const docs = state.complaint.complaints.filter((d) => d.lang === state.clang);
  const doc = docs[0] || state.complaint.complaints[0];
  const pre = $('#complaintText');
  pre.textContent = doc ? doc.body : '';
  pre.setAttribute('dir', state.clang === 'ur' ? 'rtl' : 'ltr');
  pre.classList.toggle('ur', state.clang === 'ur');
  const note = $('#privacyNote');
  note.className = 'notice notice-info';
  note.textContent = state.complaint.privacy_note;
}

function complaintText() { const pre = $('#complaintText'); return pre ? pre.textContent : ''; }

/* ─────────────────────────── about / footer ─────────────────────────── */
async function loadAbout() {
  try {
    const about = await api('/api/about');
    state.about = about;
    const tc = about.tariff, caps = about.readers;
    $('#aboutPanel').innerHTML =
      '<h3>' + (state.lang === 'ur' ? 'یہ کیسے کام کرتا ہے' : 'How this works, and what it rests on') + '</h3>' +
      '<div class="about-grid">' +
        '<div class="about-item"><b>Tariff configuration</b>' + esc(tc.label) + '<br><span class="muted">' + esc(tc.effective_from) + ' → ' + esc(tc.effective_to) + ' · verified ' + esc(tc.verified_on) + '</span></div>' +
        '<div class="about-item"><b>Rulebook</b>' + esc(tc.billing_period.legal_max_days) + '-day billing month · CSM clauses 4.3.1, 6.1.1, 6.1.3, 6.4.1</div>' +
        '<div class="about-item"><b>Reader in use</b>' + esc(caps.mode) + '</div>' +
        '<div class="about-item"><b>Privacy</b>Bills are read in memory and never stored. Name, address and reference number are masked in every report.</div>' +
      '</div>' +
      '<details style="margin-top:12px"><summary style="cursor:pointer;font-weight:700">The rules BillSahi applies</summary>' +
      '<ul class="rule-list">' + about.checks.map((c) => '<li><b>' + esc(c.rule) + '</b></li>').join('') + '</ul>' +
      '<p class="muted" style="margin-top:12px">Sources:</p><ul class="rule-list">' +
      about.sources.map((s) => '<li style="font-size:13px">' + esc(s) + '</li>').join('') + '</ul></details>' +
      '<p class="disclaimer">' + esc(about.limits.join('  ')) + '</p>';
    const health = await api('/api/health');
    $('#healthNote').textContent = `Engine ${health.engine_version} · tariff config ${health.tariff_config} · ${health.mode}` + (health.tariff_stale ? ' · ' + (health.tariff_stale_note || 'Tariff configuration expired') : '');
  } catch (err) { /* footer is decorative; stay silent */ }
}

async function loadRuleList() {
  try {
    const about = state.about || await api('/api/about');
    $('#ruleList').innerHTML = about.checks.map((c) => '<li><b>' + esc(c.rule) + '</b></li>').join('') +
      about.limits.map((l) => '<li class="muted">' + esc(l) + '</li>').join('');
  } catch (err) { /* ignore */ }
}

/* ─────────────────────────── wire up ─────────────────────────── */
function init() {
  applyLang();
  loadSamples();
  loadAbout().then(loadRuleList);

  $('#langToggle').addEventListener('click', () => {
    state.lang = state.lang === 'en' ? 'ur' : 'en';
    applyLang(); loadSamples();
    if (state.report) renderVerdict();
  });

  $('#billCamera').addEventListener('change', (e) => { handleFile(e.target.files[0]); e.target.value = ''; });
  $('#billFile').addEventListener('change', (e) => { handleFile(e.target.files[0]); e.target.value = ''; });
  checkBackend();
  const dz = $('#dropZone');
  dz.addEventListener('click', () => $('#billFile').click());
  dz.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') $('#billFile').click(); });
  ['dragenter', 'dragover'].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add('is-over'); }));
  ['dragleave', 'drop'].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove('is-over'); }));
  dz.addEventListener('drop', (e) => { if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]); });

  $('#manualStart').addEventListener('click', () => {
    state.fields = { utility: 'LESCO', category_applied: 'unknown' };
    state.confidence = {}; state.source = 'manual'; state.sourceDetail = '';
    state.warnings = []; clearOptionalBillTools();
    renderForms(); show('fields');
  });

  $$('[data-back]').forEach((b) => b.addEventListener('click', () => show(b.getAttribute('data-back'))));
  $('#runAudit').addEventListener('click', runAudit);

  $('#meterFile').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    busy(true, 'Reading your meter…');
    try {
      const fd = new FormData(); fd.append('file', file);
      const res = await api('/api/extract/meter', { method: 'POST', body: fd });
      const box = $('#meterResult');
      box.hidden = false;
      if (res.ok && res.meter_reading) {
        state.fields.user_meter_reading = res.meter_reading;
        state.fields.user_meter_reading_date = new Date().toISOString().slice(0, 10);
        const input = document.getElementById('f_user_meter_reading');
        if (input) input.value = res.meter_reading;
        box.className = 'notice notice-ok';
        box.textContent = 'Read ' + res.meter_reading + ' from your photo. Check it against the meter — a wrong number here would weaken your complaint.';
      } else {
        box.className = 'notice notice-warn';
        box.textContent = (res.note || 'Could not read the meter from that photo.') + ' Type the number you can see into “Your own meter reading” below.';
      }
    } catch (err) {
      const box = $('#meterResult');
      box.hidden = false; box.className = 'notice notice-warn';
      box.textContent = 'Could not read that photo. Type the number shown on your meter instead.';
    } finally { busy(false); }
  });

  $('#earlierBills').addEventListener('change', (e) => {
    state.earlierFiles = Array.from(e.target.files || []).slice(0, 4);
    const chosen = $('#earlierChosen');
    if (chosen) {
      chosen.textContent = state.earlierFiles.length
        ? state.earlierFiles.map((f) => f.name || 'bill').join(', ')
        : t('history.none');
    }
    e.target.value = '';
  });
  $('#readHistory').addEventListener('click', readEarlierBills);
  $('#checkReference').addEventListener('click', checkReferenceNumber);

  $('#toComplaint').addEventListener('click', async () => { show('complaint'); await buildComplaint(); });
  $('#downloadReport').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify(state.report, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'billsahi-report-' + (state.report ? state.report.report_id : 'report') + '.json';
    a.click(); toast('Report downloaded');
  });

  $$('[data-addressee]').forEach((b) => b.addEventListener('click', async () => {
    $$('[data-addressee]').forEach((x) => x.classList.remove('is-active'));
    b.classList.add('is-active');
    state.addressee = b.getAttribute('data-addressee');
    await buildComplaint();
  }));
  $$('[data-clang]').forEach((b) => b.addEventListener('click', () => {
    $$('[data-clang]').forEach((x) => x.classList.remove('is-active'));
    b.classList.add('is-active');
    state.clang = b.getAttribute('data-clang');
    renderComplaint();
  }));
  $('#includeDetails').addEventListener('change', buildComplaint);

  $('#copyComplaint').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(complaintText()); toast('Copied'); }
    catch (e) {
      const ta = document.createElement('textarea');
      ta.value = complaintText(); document.body.appendChild(ta); ta.select();
      document.execCommand('copy'); document.body.removeChild(ta); toast('Copied');
    }
  });
  $('#downloadComplaint').addEventListener('click', () => {
    const blob = new Blob([complaintText()], { type: 'text/plain;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'billsahi-complaint-' + state.clang + '.txt';
    a.click();
  });
  $('#shareComplaint').addEventListener('click', () => {
    const text = encodeURIComponent(complaintText().slice(0, 3500));
    window.open('https://wa.me/?text=' + text, '_blank', 'noopener');
  });
}

document.addEventListener('DOMContentLoaded', init);
