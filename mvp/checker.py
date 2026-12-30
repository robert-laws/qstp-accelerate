"""Conservative bilingual date parsing and calendar comparison."""
import csv
import io
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date

_EN_MONTHS = "January February March April May June July August September October November December".split()
_AR_MONTHS = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()
_LEVANT_MONTHS = ("كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران",
                  "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول")
_DIGITS = ("0123456789", "٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹")


def normalize(text):
    t = unicodedata.normalize("NFKC", text).lower().translate(str.maketrans(
        "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹‐‑–—أإآٱ", "01234567890123456789----اااا"
    ))
    return " ".join(re.sub(r"[ـ\u064b-\u065f\u0670\u200e\u200f]", "", t).split())


MONTHS = {normalize(word): n for names in (_EN_MONTHS, _AR_MONTHS, _LEVANT_MONTHS)
          for n, word in enumerate(names, 1)}
ORDINALS = {name: n for n, name in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
    "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1
)}
for number, name in enumerate(_EN_MONTHS, 1):
    MONTHS[name[:3].lower()] = number
MONTHS["sept"] = 9
for n, word in enumerate(list(ORDINALS)[:9], 1):
    for sep in (" ", "-"):
        ORDINALS[f"twenty{sep}{word}"] = 20 + n
ORDINALS.update({"thirtieth": 30, "thirty-first": 31, "thirty first": 31})
for n, word in enumerate("الاول الثاني الثالث الرابع الخامس السادس السابع الثامن التاسع العاشر".split(), 1):
    ORDINALS[word] = n
    if n < 10:
        prefix = "الحادي" if n == 1 else word
        ORDINALS[prefix + " عشر"] = 10 + n
        ORDINALS[prefix + " والعشرون"] = 20 + n
ORDINALS.update({"العشرون": 20, "الثلاثون": 30, "الحادي والثلاثون": 31})
MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
DAY = r"\d{1,2}(?:st|nd|rd|th)?|" + "|".join(sorted(ORDINALS, key=len, reverse=True))
DATE_PATTERN = re.compile(
    rf"(?<![a-z0-9])(?:(\d{{4}})[./-](\d{{1,2}})[./-](\d{{1,2}})|"
    rf"(\d{{1,2}})[./-](\d{{1,2}})[./-](\d{{4}})|"
    rf"(?:({DAY}) (?:of |من )?(?:شهر )?({MONTH})\.?|({MONTH})\.? ({DAY}))"
    rf"[,،]? (?:عام |سنة )?(\d{{4}}))(?=م?\b)"
)
SEASONS = {"خريف": "fall", "ربيع": "spring", "صيف": "summer", "شتاء": "winter",
           "الخريفي": "fall", "الربيعي": "spring", "الصيفي": "summer", "الشتوي": "winter",
           "autumn": "fall", **{s: s for s in "fall spring summer winter".split()}}
SEASON = "|".join(sorted(SEASONS, key=len, reverse=True))
GAP = r"[ ,،:/-]+(?:(?:semester|term|intake|entry|of|لعام|عام|لسنة|للعام|فصل|الفصل|ال) )*"


@dataclass(frozen=True)
class Rule:
    term: str
    admission: str
    scholarship: str
    required: bool = True


@dataclass(frozen=True)
class Fact:
    event: str = "unknown"
    audience: str = "unknown"
    term: str = ""
    date: str = ""
    quote: str = ""
    kind: str = "uncertain"


def dates(text):
    """Preserve invalid or ambiguous candidates as blanks so they block a match."""
    values = []
    for match in DATE_PATTERN.finditer(text):
        year, month, day, a, b, y, d1, m1, m2, d2, named_year = match.groups()
        if named_year:
            token = d1 or d2
            day = ORDINALS.get(token, re.sub(r"\D", "", token))
            year, month = named_year, MONTHS[m1 or m2]
        elif y:
            if int(a) <= 12 and int(b) <= 12 and int(a) != int(b):
                values.append("")
                continue
            day, month = (b, a) if int(b) > 12 else (a, b)
            year = y
        try:
            values.append(date(int(year), int(month), int(day)).isoformat())
        except ValueError:
            values.append("")
    return values


def terms(text):
    # Strip complete dates first so a date immediately before a season cannot
    # provide the missing entry year.
    t = DATE_PATTERN.sub(" ", text)
    found = re.findall(rf"(?<![a-z])({SEASON}){GAP}(\d{{4}})م?\b", t)
    found += [(s, y) for y, s in re.findall(rf"\b(\d{{4}})م?{GAP}(?:ال)?({SEASON})\b", t)]
    return {f"{SEASONS[s]} {y}" for s, y in found}


def calendar_term(value):
    """Canonicalize only a single season and year entered in the rule editor."""
    t = normalize(value)
    match = re.fullmatch(rf"(?:ال)?({SEASON}){GAP}(\d{{4}})م?", t)
    return f"{SEASONS[match[1]]} {match[2]}" if match else ""


FIRST = re.compile(
    r"\b(?:first[- ]year|1st[- ]year|freshm[ae]n|first[- ]time (?:in college|undergraduates?))\b"
    r"|(?:سن[ةه]|عام|صف|مستوى|فرق[ةه]) (?:ال)?اول[ىي]?(?!\w)"
)
OTHER = re.compile(
    r"\b(?:transfers?|graduate|postgraduate|returning|second[- ]year|doctoral|masters?)\b"
    r"|دراسات عليا|تحويل|محولين|السنة الثانية|ماجستير|دكتوراه"
)
FUNDING = re.compile(r"\b(?:scholarships?|bursar(?:y|ies)|financial aid|fellowships?)\b|منح|مساعدات مالية|بعثات")
ADMISSION = re.compile(r"\badmissions?\b|القبول")
APPLY = re.compile(r"\b(?:apply|applying|applications?|applicants?)\b|طلبات|طلب |تقديم|تقدم")
CLOSING = re.compile(
    r"\b(?:by|due|closes?|closing|deadline|no later than|until|last (?:day|date)|cut[- ]?off|"
    r"ends?|on or before|through)\b|اخر (?:يوم|موعد|تاريخ)|ينتهي|تنتهي|الموعد النهائي|"
    r"اقصاه|حتي|حتى|يغلق|تغلق|في موعد لا يتجاوز|اخر اجل"
)
STEPS = re.compile(
    r"\b(?:upload|submit|complete|provide|attach|checklist|fill|send|include)\b|ارفق|ارفاق|اكمل|تحميل|ارفع|استكمال|تعبئة"
)
UNCERTAIN = re.compile(
    r"\b(?:may change|might|possibly|tentative(?:ly)?|provisional|expected|around|approximately|"
    r"tbd|to be (?:announced|confirmed)|no deadline|not yet|no longer|not due|not final)\b"
    r"|تقريب|مبدئي|متوقع|لم يحدد|\bقبل (?!او)|(?<!on or )\bbefore\b"
)
OTHER_EVENT = re.compile(
    r"\b(?:housing|visa|deposit|tuition|orientation|registration|enrol[l]?ment fee)\b|السكن|التاشيرة|رسوم التسجيل"
)


def parse(text):
    """Standalone rules fallback, independent of either language model."""
    t = normalize(text)
    scopes = terms(t)
    term = next(iter(scopes)) if len(scopes) == 1 else ""
    audience = "first-year" if FIRST.search(t) and not OTHER.search(t) else "unknown"
    event = "unknown"
    if FUNDING.search(t) and not ADMISSION.search(t):
        event = "scholarship"
    elif not FUNDING.search(t) and (APPLY.search(t) or ADMISSION.search(t)):
        event = "admission"
    found = set(dates(t))
    kind, observed = "uncertain", ""
    if not UNCERTAIN.search(t) and not OTHER_EVENT.search(t):
        if len(found) == 1 and "" not in found and CLOSING.search(t):
            kind, observed = "deadline", found.pop()
        elif not found and STEPS.search(t) and APPLY.search(t):
            kind = "instructions"
    return Fact(event, audience, term, observed, text, kind)


def compare(text, fact, rule, confirmed=False):
    """Check source evidence independently from the fallback wording rules."""
    def manual(action):
        return "Manual review", "", action

    if not fact or not fact.quote.strip() or fact.quote not in text:
        return manual("Extraction or quote verification failed. Check the source.")
    t = normalize(text)
    quote = normalize(fact.quote)
    if fact.kind == "uncertain" or UNCERTAIN.search(t):
        return manual("Clarify the deadline or instructions.")
    if fact.audience != "first-year" or not FIRST.search(t) or OTHER.search(t):
        return manual("Confirm whether this page applies to first-year applicants before changing the deadline.")
    if fact.term != rule.term or terms(t) != {rule.term}:
        return manual("Verify the entry season and year against the calendar.")
    if (fact.event not in ("admission", "scholarship")
            or bool(FUNDING.search(t)) != (fact.event == "scholarship")
            or OTHER_EVENT.search(quote)
            or re.search(r"admissions? and scholarships?|scholarships? and admissions?|القبول والمنح", t)):
        return manual("Verify which application this passage describes.")

    # Context may be in the heading. The date itself must be in the quote.
    found = set(dates(t))
    if fact.kind == "instructions" and not fact.date and fact.event == "admission":
        # “Apply by uploading” and “through the portal” describe a method.
        # A partial date or unresolved deadline is different from a missing one.
        if (found or re.search(r"\b(?:deadline|due|closes?|closing|until|last day)\b|موعد|يغلق|ينتهي|حتى", t)
                or re.search(rf"\b({MONTH})\b|\d[./-]\d", t.replace("may apply", "apply"))
                or not (APPLY.search(t) or ADMISSION.search(t))):
            return manual("Check whether a deadline is stated or still pending.")
        if rule.required:
            return "Missing", rule.admission, f"Add the deadline of {pretty(rule.admission)}."
        return "Optional", rule.admission, "Date optional on instructions."
    if (fact.kind != "deadline" or not fact.date or found != {fact.date}
            or set(dates(quote)) != found):
        return manual("Verify the exact date, year and date order in the source.")
    if re.search(r"\b(?:opens?|opening|begins?|starts?)\b|يبدا|تفتح|يفتح", t) and not CLOSING.search(t):
        return manual("Check whether this is an opening date.")
    if fact.event == "scholarship":
        if fact.date != rule.scholarship:
            return "Manual review", rule.scholarship, "Verify against the scholarship calendar."
        if confirmed:
            return "Confirmed", rule.scholarship, "Keep the separate scholarship date."
        return "Exception", rule.scholarship, "Confirm the separate scholarship deadline."
    if fact.date == rule.admission:
        return "Correct", rule.admission, "No change needed."
    return "Outdated", rule.admission, f"Change to {pretty(rule.admission)}."


def pretty(value):
    if not value:
        return "—"
    d = date.fromisoformat(value)
    return f"{d.day} {d:%b %Y}"


def manual_claim(text, fact):
    """Keep corroborated fields for display only. Never use these to authorize an edit."""
    if not fact or not fact.quote.strip() or fact.quote not in text:
        return Fact()

    source = parse(text)
    t = normalize(text)
    event = fact.event if source.event == fact.event and not OTHER_EVENT.search(t) else "unknown"
    term = fact.term if fact.term == source.term else ""
    audience = "unknown"
    if fact.audience == source.audience == "first-year":
        audience = "first-year"
    elif fact.audience == "other" and OTHER.search(t) and not FIRST.search(t):
        audience = "other"

    # The date must be unique, exact in the quote, and clearly a closing date.
    observed = ""
    if (fact.date and fact.kind == "deadline" and fact.date == source.date
            and set(dates(normalize(fact.quote))) == {fact.date}):
        observed = fact.date
    kind = "deadline" if observed else "uncertain"
    if fact.kind == source.kind == "instructions" and not fact.date:
        kind = "instructions"
    return Fact(event, audience, term, observed, fact.quote, kind)


def manual_details(row):
    """Return the unresolved fields and, only for uncertain scope, a candidate date."""
    if not row["quote"]:
        return "Source evidence", ""
    issues = []
    if row["event"] == "unknown":
        issues.append("Application type")
    if row["term"] != row["rule_term"]:
        issues.append("Entry term")
    if row["audience"] != "first-year":
        issues.append("Applicant category")
    if not row["date"] and row["kind"] != "instructions":
        issues.append("Deadline")
    if row["approved"] and row["event"] == "scholarship":
        issues.append("Scholarship date")
    potential = ""
    if (issues == ["Applicant category"] and row["audience"] == "unknown"
            and row["date"] and not OTHER.search(normalize(row["text"]))):
        potential = row[row["event"]]
    return " · ".join(issues) or "Deadline or instructions", potential


def deadline_type(row):
    event = row["event"]
    if event == "unknown":
        name = "Unverified application type"
    elif row["audience"] == "first-year":
        name = f"First-year {event}"
    elif event == "admission" and re.search(r"\bundergraduates?\b|بكالوريوس", normalize(row["text"])):
        name = "Undergraduate admission"
    else:
        name = event.capitalize()
    return f'{name} · {row["term"].title()}' if row["term"] else name


def report(pages, facts, rule, confirmed, mode, calendar):
    rows = []
    for page, fact in zip(pages, facts, strict=True):
        status, approved, action = compare(page["text"], fact, rule, page["id"] in confirmed)
        if status == "Manual review" and not approved:
            fact = manual_claim(page["text"], fact)
        row = {**page, **asdict(fact), "approved": approved, "status": status,
               "action": action, "mode": mode, "calendar": calendar,
               "rule_term": rule.term, "admission": rule.admission,
               "scholarship": rule.scholarship, "required": rule.required}
        if status == "Manual review":
            _, possible = manual_details(row)
            if possible:
                row["action"] = ("Confirm whether this page applies to first-year applicants "
                                 f"before changing the deadline. The first-year {fact.event} "
                                 f"deadline is {pretty(possible)}.")
        rows.append(row)
    return rows


ACTION_STATUSES = {"Missing", "Outdated", "Exception", "Manual review"}


def filter_rows(rows, status="", query="", *, action_only=False):
    needle = normalize(query)
    return [row for row in rows
            if (not status or row["status"] == status)
            and (not action_only or row["status"] in ACTION_STATUSES)
            and (not needle or needle in normalize(row["title"] + " " + row["text"]))]


@dataclass(frozen=True)
class Edit:
    """An editor can accept this single change without losing surrounding text."""
    prefix: str
    original: str
    replacement: str
    suffix: str

    @property
    def corrected(self):
        return self.prefix + self.replacement + self.suffix


def _digits(number, sample, width=1):
    systems = [digits for digits in _DIGITS if any(c in digits for c in sample)]
    if len(systems) != 1:
        return None
    return str(number).zfill(width).translate(str.maketrans(_DIGITS[0], systems[0]))


def _case(word, sample):
    if sample.isupper():
        return word.upper()
    if sample.islower():
        return word.lower()
    if sample.istitle():
        return word.title()
    if sample == sample.capitalize():
        return word.capitalize()
    return None


def _date_part(part, sample, target, *, numeric=False):
    """Render one changed component using the original convention."""
    if sample.isdecimal():
        padded = numeric or sample[0] in "0٠۰" or part == "year"
        return _digits(target, sample, len(sample) if padded else 1)
    if part == "month":
        if re.search("[ء-ي]", sample):
            names = _LEVANT_MONTHS if normalize(sample) in map(normalize, _LEVANT_MONTHS) else _AR_MONTHS
            return names[target - 1]
        name = _EN_MONTHS[target - 1]
        if sample.lower() == "sept" or len(sample) == 3 and sample.lower() != "may":
            name = name[:3]
        return _case(name, sample)
    ordinal = re.fullmatch(r"(\d+)(st|nd|rd|th)", sample, re.I)
    if ordinal:
        ending = "th" if 11 <= target <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(target % 10, "th")
        digits = _date_part("day", ordinal[1], target)
        suffix = _case(ending, ordinal[2])
        return digits + suffix if digits and suffix else None
    arabic = bool(re.search("[ء-ي]", sample))
    for word, n in ORDINALS.items():
        if n != target or bool(re.search("[ء-ي]", word)) != arabic:
            continue
        if arabic:
            return "الأول" if word == "الاول" else word
        word = word.replace("-", " ") if " " in sample else word.replace(" ", "-")
        return _case(word, sample)
    return None


def _source_offsets(text):
    """Map normalized character positions back to the untouched quoted passage."""
    chars, offsets = [], []
    for index, char in enumerate(text):
        if char.isspace():
            if chars and chars[-1] != " ":
                chars.append(" ")
                offsets.append(index)
        else:
            for normalized in normalize(char):
                chars.append(normalized)
                offsets.append(index)
    if "".join(chars).rstrip() != normalize(text):
        return None
    offsets.append(len(text))
    return offsets


def _replace_deadline(text, quote, observed, approved):
    # Never replace a repeated string throughout the page. The evidence must
    # identify one occurrence, and the displayed date must parse back exactly.
    normalized = normalize(quote)
    if text.count(quote) != 1 or dates(normalized) != [observed] or not observed:
        return None
    match = DATE_PATTERN.search(normalized)
    offsets = _source_offsets(quote)
    if not offsets or not match:
        return None
    if match[1]:  # Year first
        groups = (1, 2, 3)
    elif match[4]:  # Locale-free numbers are safe only with unambiguous order.
        if int(match[4]) <= 12 and int(match[5]) <= 12:
            return None
        groups = (6, 5, 4) if int(match[4]) > 12 else (6, 4, 5)
    else:
        groups = (11, 8, 7) if match[7] else (11, 9, 10)

    base = text.index(quote)
    start = base + offsets[match.start()]
    end = base + offsets[match.end()]
    # A single parsed date can still be part of a range or tied to a weekday.
    before = normalize(text[max(0, start - 45):start])
    after = normalize(text[end:end + 22])
    weekday = (r"\b(?:mon|tue|wed|thu|fri|sat|sun)(?:[a-z]*day)?\b|"
               r"الاحد|الاثنين|الثلاثاء|الاربعاء|الخميس|الجمعة|السبت")
    if (re.search(weekday, before + " " + after)
            or re.search(r"\d{1,2} *(?:-|to|or|الى|او)$", before)
            or re.search(r"(?:\b(?:opens?|published|updated|starts?)\b|يبدا|يفتح|تحديث)[^.?!؟]*$", before)):
        return None

    changes = []
    old = date.fromisoformat(observed)
    for part, group in zip(("year", "month", "day"), groups):
        value = getattr(approved, part)
        if value == getattr(old, part):
            continue
        left, right = (base + offsets[pos] for pos in match.span(group))
        sample = text[left:right]
        if normalize(sample) != match[group]:
            return None
        replacement = _date_part(part, sample, value, numeric=group <= 6)
        if not replacement:
            return None
        changes.append((left, right, replacement))
    if not changes:
        return None
    changes.sort()
    left, right = changes[0][0], changes[-1][1]
    result = text[left:right]
    for a, b, replacement in reversed(changes):
        result = result[:a-left] + replacement + result[b-left:]
    edit = Edit(text[:left], text[left:right], result, text[right:])
    revised_quote = edit.corrected[base:base + len(quote) + len(result) - (right - left)]
    if dates(normalize(revised_quote)) != [approved.isoformat()]:
        return None
    return edit


def proposed_edit(row):
    """Only offer copy-ready text for a verified, applicable admission rule."""
    if row["status"] not in ("Outdated", "Missing") or row["event"] != "admission":
        return None
    text, quote = row["text"], row["quote"]
    if not quote.strip() or quote not in text or not row["approved"]:
        return None
    approved = date.fromisoformat(row["approved"])
    if row["status"] == "Outdated":
        return _replace_deadline(text, quote, row["date"], approved)

    if row["date"] or dates(normalize(text)):
        return None
    arabic = re.search("[ء-ي]", text)
    english = re.search("[a-zA-Z]", text)
    if arabic and not english:
        sample = text if re.search(r"\d", text) else _DIGITS[1]
        day = _digits(approved.day, sample)
        year = _digits(approved.year, sample)
        if not day or not year:
            return None
        sentence = f"آخر موعد لتقديم طلبات القبول هو {day} {_AR_MONTHS[approved.month - 1]} {year}."
    elif english and not arabic:
        sentence = f"The application deadline is {_EN_MONTHS[approved.month - 1]} {approved.day}, {approved.year}."
    else:
        return None
    separator = "" if text[-1].isspace() else (" " if text.endswith((".", "!", "?", "؟")) else "\n")
    return Edit(text, "", separator + sentence, "")


def suggestion(row):
    edit = proposed_edit(row)
    return edit.corrected if edit else ""


def creator_rows(rows):
    """Project the current audit rows into the nine-column editorial handoff."""
    labels = {"Confirmed": "Exception confirmed", "Exception": "Confirm exception",
              "Missing": "Deadline missing", "Optional": "Date optional"}
    return [{
        "Page title": r["title"],
        "Review status": labels.get(r["status"], r["status"]),
        "Action for editor": r["action"],
        "Deadline type": deadline_type(r),
        "Date on page": r["date"],
        "Approved date": r["approved"],
        "Page URL": r["url"],
        "Reviewed excerpt": r["text"],
        "Approved calendar": r["calendar"],
    } for r in rows]


def csv_bytes(rows):
    # Keep spreadsheet software from executing formulas pasted into a field.
    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=rows[0].keys())
    writer.writeheader()
    for row in rows:
        writer.writerow({k: safe(v) for k, v in row.items()})
    return out.getvalue().encode("utf-8-sig")
