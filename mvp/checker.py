"""Conservative bilingual date parsing and calendar comparison."""
import csv
import io
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date

MONTHS = {
    word: n for language in (
        "january february march april may june july august september october november december",
        "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر",
    ) for n, word in enumerate(language.split(), 1)
}
ORDINALS = {name: n for n, name in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
    "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1
)}
for number, name in enumerate(list(MONTHS)[:12], 1):
    MONTHS[name[:3]] = number
MONTHS.update({"sept": 9, "ابريل": 4, "اغسطس": 8, "اذار": 3, "نيسان": 4,
               "ايار": 5, "حزيران": 6, "تموز": 7, "اب": 8, "ايلول": 9,
               "تشرين الاول": 10, "تشرين الثاني": 11, "كانون الاول": 12, "كانون الثاني": 1})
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


def normalize(text):
    t = unicodedata.normalize("NFKC", text).lower().translate(str.maketrans(
        "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹‐‑–—أإآٱ", "01234567890123456789----اااا"
    ))
    return " ".join(re.sub(r"[ـ\u064b-\u065f\u0670\u200e\u200f]", "", t).split())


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


def suggestion(row):
    """Offer a sentence only for a verified admissions correction."""
    if row["status"] not in ("Missing", "Outdated") or row["event"] != "admission":
        return ""
    d = date.fromisoformat(row["approved"])
    text = row["quote"]
    arabic = re.search(r"[ء-ي]", text)
    english = re.search("[a-zA-Z]", text)
    if arabic and not english:
        month = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()[d.month - 1]
        when = f"{d.day} {month} {d.year}".translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        return f"آخر موعد لتقديم طلبات القبول هو {when}."
    if english and not arabic:
        return f"Submit your application by {d.day} {d:%B %Y}."
    return ""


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
