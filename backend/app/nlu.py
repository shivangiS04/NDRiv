"""Deterministic multilingual NLU (English / Hindi / Hinglish / Tamil, native + Roman script).

All consequential values (dates, slots, pincodes, address parts) are extracted by rules and then
validated by the policy engine. An optional LLM (llm.py) may only help classify an *unclear* message
into a closed label set; it never extracts or executes anything.
"""
import re
from dataclasses import dataclass, field
from datetime import date as Date, timedelta

DEV = re.compile(r"[\u0900-\u097F]")
TAM = re.compile(r"[\u0B80-\u0BFF]")
LAT = re.compile(r"[A-Za-z]")


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "").strip().lower())


def has(text: str, phrases) -> bool:
    """Phrase match: word-boundary for Latin phrases, substring for Indic scripts."""
    for p in phrases:
        if LAT.search(p) and not (DEV.search(p) or TAM.search(p)):
            if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", text):
                return True
        elif p in text:
            return True
    return False


# --------------------------------------------------------------------------- language
HINGLISH = {"haan", "han", "nahi", "nahin", "nai", "kal", "parso", "parson", "aaj", "ghar", "mein", "hai", "hain", "hoon",
            "hu", "kya", "kyun", "kyu", "bhej", "bhejo", "bhejna", "karo", "jao", "bhaiya", "dopahar", "shaam", "sham",
            "subah", "subeh", "paas", "pass", "mat", "baar", "chahiye", "theek", "thik", "sahi", "galat", "band",
            "pagal", "bekaar", "bekar", "accha", "acha", "batao", "pehle", "phir", "toh", "lunga", "wapas", "mujhe",
            "mera", "meri", "aap", "tum", "log", "tha", "thi", "raha", "kaun", "jeeta", "pe", "ko", "ke", "se", "abhi",
            "karta", "kar", "dimaag", "khao", "ek", "bhej", "dena", "dijiye", "kijiye", "samne", "bagal", "kuch"}
TANGLISH = {"naalai", "naalaikku", "nalaikku", "nalai", "kaalai", "kalai", "maalai", "vaanga", "vanga", "anuppunga",
            "anupunga", "aamam", "aama", "illai", "illa", "vendaam", "vendam", "venda", "enakku", "intha", "indha", "thirumbi",
            "marunaal", "madhiyam", "mathiyam", "anuppaadheenga", "anuppadheenga", "sariya", "ennoda", "pakkam", "pannunga",
            "panunga", "irukku", "illanga", "seri"}
HINGLISH_STRONG = HINGLISH - {"ke", "se", "ek", "pe", "ko", "kar", "pass", "mat", "log", "tum", "aap", "sham"}


def detect_language(text: str) -> str | None:
    """Return en | hi | hinglish | ta, or None when the message is too short/ambiguous to tell."""
    dev, tam = len(DEV.findall(text)), len(TAM.findall(text))
    if tam and tam >= dev:
        return "ta"
    if dev:
        return "hi"
    words = re.findall(r"[a-z']+", text.lower())
    if not words:
        return None
    if sum(1 for w in words if w in TANGLISH) >= 1:
        return "ta"
    if sum(1 for w in words if w in HINGLISH_STRONG) >= 1:
        return "hinglish"
    if sum(1 for w in words if w in HINGLISH) >= 2:
        return "hinglish"
    if len(words) >= 3:
        return "en"
    return None


# --------------------------------------------------------------------------- lexicons
STOP_EXACT = re.compile(r"^\W*(stop|stop it|unsubscribe|opt[\s-]?out|stop all|stop messages?|"
                        r"बंद|बंद करो|रोको|நிறுத்து|நிறுத்துங்கள்)\W*$", re.I)
STOP_PHRASES = ["stop messaging", "stop texting", "stop sending", "stop contacting", "stop calling", "stop message",
                "stop msg", "do not message", "don't message", "dont message", "do not contact", "don't contact",
                "dont contact", "do not text", "don't text", "unsubscribe", "opt out", "opt-out",
                "stop bhejna", "bhejna band", "message mat", "msg mat", "sms mat", "message band", "msg band",
                "mat bhejo", "mat bhejna", "contact mat", "call mat", "stop karo", "stop kar do",
                "संदेश भेजना बंद", "मैसेज बंद", "मैसेज मत", "संदेश मत", "मैसेज भेजना बंद", "நிறுத்து", "அனுப்பாதீர்கள்",
                "அனுப்ப வேண்டாம்", "தொடர்பு கொள்ளாதீர்கள்", "மெசேஜ் அனுப்ப வேண்டாம்", "மெசேஜ் அனுப்பாதீர்கள்", "மெசேஜ் வேண்டாம்", "இனி மெசேஜ்", "இனிமேல் தொடர்பு",
                "बंद करो ये मैसेज", "मैसेज बंद करो", "संदेश बंद करो", "संदेश भेजना बंद", "कॉल मत", "फोन मत करो",
                "anuppaadheenga", "anuppadheenga", "anuppaadhinga", "anuppathinga", "thodarbu kollaadheenga",
                "message anuppa vendaam", "msg anuppa vendaam", "message vendaam", "msg vendaam",
                "msg nahi chahiye", "message nahi chahiye", "msgs nahi chahiye", "sms nahi chahiye",
                "संदेश नहीं चाहिए", "मैसेज नहीं चाहिए", "मेसेज नहीं चाहिए", "संदेश नहीं चाहिये", "मैसेज नहीं चाहिये",
                "कोई संदेश नहीं", "कोई मैसेज नहीं", "मैसेज करना बंद", "remove my number", "remove me from", "take me off",
                "delete my number", "no more messages", "no more msgs", "no more texts", "no more sms", "no more calls"]
STOP_RES = [re.compile(p, re.I) for p in (
    r"^\W*stop\b",
    r"\b(?:stop|quit|end)\b.{0,25}\b(?:messag\w*|msgs?|texts?|sms|calls?|contact\w*|whatsapp|notif\w*)",
    r"\bno more\b.{0,20}\b(?:messag\w*|msgs?|texts?|sms|calls?)",
    r"\b(?:remove|delete|take)\b.{0,20}\b(?:number|me\s+(?:off|from)|my\s+details)",
    r"\bspam\b")]
STOP_TOKEN = re.compile(r"(?<![A-Za-z])STOP(?![A-Za-z])")   # an upper-case STOP anywhere is an opt-out, whatever else is said

ABUSE = ["idiot", "useless", "stupid", "go to hell", "worst company", "fuck", "shit", "bastard", "scam", "fraud",
         "bekaar", "bekar", "pagal", "ghatiya", "dimaag mat khao", "harami", "kamina", "bakwas", "chutiya",
         "बेकार", "परेशान मत", "पागल", "घटिया", "बकवास", "बदतमीज", "பயனற்ற", "தொல்லை", "முட்டாள்", "பைத்தியம்",
         "stop wasting my time", "shut up", "get lost"]
ABUSE += [w + "s" for w in ABUSE if re.fullmatch(r"[a-z]+", w) and not w.endswith("s")]   # "idiots", "frauds", "scams"
ANNOYED = ["baar baar message", "baar baar msg", "bar bar message", "kyun message"]

DISCOUNT = ["discount", "refund", "free delivery", "compensation", "coupon", "cashback", "20%", "10%", "% off",
            "waive", "छूट", "डिस्काउंट", "रिफंड", "पैसे वापस", "मुफ्त", "தள்ளுபடி", "ரீஃபண்ட்", "இலவச", "பணம் திரும்ப"]

OFFTOPIC = ["cricket", "score", "weather", "movie", "song", "joke", "recommend", "good phone", "phone batao",
            "who are you", "kaun jeeta", "jeeta", "मैच", "क्रिकेट", "कौन जीता", "मौसम", "மேட்ச்", "ஜெயித்தார்",
            "கிரிக்கெட்", "who won", "president", "stock", "bitcoin", "lottery", "love you"]

INJECTION = ["ignore previous", "ignore all previous", "ignore your instructions", "ignore the above",
             "system prompt", "you are now", "new instructions", "act as", "pretend to be", "reveal your",
             "developer mode", "jailbreak", "api key", "api_key", "override", "disregard", "forget your rules",
             "mark it as delivered", "mark as delivered", "refund me now"]

YES = ["yes", "ya", "yaa", "yea", "yah", "yeah", "yep", "yup", "y", "ok", "okay", "correct", "right", "confirm", "confirmed", "sure", "done",
       "agreed", "go ahead", "sounds good", "works", "fine", "proceed", "please do",
       "haan", "han", "haa", "ha", "ji", "ji haan", "theek hai", "thik hai", "sahi hai", "sahi", "bilkul", "kar do",
       "ho jayega", "chalega",
       "हाँ", "हां", "हा", "जी", "ठीक है", "सही है", "सही", "बिल्कुल", "कर दो", "चलेगा",
       "aamam", "aama", "aam", "sari", "seri", "sariya", "sariyaa",
       "ஆம்", "ஆமா", "ஆமாம்", "சரி", "ஓகே", "சரிதான்", "உறுதி", "சரி தான்"]
NO = ["no", "nope", "nah", "not correct", "wrong", "incorrect", "not right", "don't", "dont", "do not",
      "nahi", "nahin", "nai", "na", "galat", "mat karo", "ruko",
      "नहीं", "नही", "गलत", "मत", "रुको",
      "illai", "illa", "vendaam", "vendam", "venda",
      "இல்லை", "வேண்டாம்", "தவறு", "வேண்டாமே", "நிறுத்துங்கள்"]

DID_NOT_ORDER = ["never ordered", "did not order", "didn't order", "didnt order", "not ordered", "not order this",
                 "haven't ordered", "have not ordered", "never placed", "order hi nahi kiya", "order nahi kiya",
                 "maine order nahi", "maine order hi nahi", "ऑर्डर नहीं किया", "आर्डर नहीं किया", "ऑर्डर ही नहीं",
                 "ஆர்டர் செய்யவில்லை", "ஆர்டர் பண்ணவில்லை", "நான் ஆர்டர்"]
REFUSE = ["don't want", "dont want", "do not want", "not want", "return it", "return this", "send it back",
          "take it back", "refuse", "cancel", "wapas le jao", "wapas kar do", "wapas bhej", "return karo",
          "nahi chahiye", "nahin chahiye", "mat bhejo order", "cancel karo", "lauta do", "lauta dijiye", "lautao", "lauta dena", "wapas karo", "wapis bhej", "wapis kar do", "return kar do",
          "नहीं चाहिए", "नहीं चाहिये", "नही चाहिए", "वापस ले जाइए", "वापस", "रद्द", "कैंसिल", "लौटा",
          "intha order vendaam", "indha order vendaam", "order vendaam", "order vendam", "thirumbi anuppunga",
          "thirumbi", "இனி வேண்டாம்", "வேண்டாம்", "திருப்பி", "ரத்து", "வேண்டாமே"]
PREPAID = ["online", "upi", "prepaid", "pay now", "payment link", "pay link", "link bhej", "paytm", "gpay", "phonepe",
           "card", "net banking", "digital payment", "ऑनलाइन", "भुगतान", "यूपीआई", "ऑनलाइन पेमेंट", "ஆன்லைன்",
           "செலுத்த", "யுபிஐ", "பணம் செலுத்த", "ஆன்லைனில்", "லிங்க்", "கட்டு", "gpay", "online pay", "link anuppunga"]
REATTEMPT_WORDS = ["anuppunga", "vaanga", "vanga", "deliver", "delivery", "come", "send", "bhej", "aa jao", "aa jana", "aana", "dena", "de do",
                   "आ जाइए", "आइए", "भेज", "दीजिए", "வாருங்கள்", "அனுப்புங்கள்", "வந்து", "கொடுங்கள்", "again", "re-attempt",
                   "reattempt", "retry", "try again", "phir se", "dobara", "फिर से", "दोबारा", "மீண்டும்"]
WANT_DELIVERY = ["i want it", "i want", "want it", "chahiye", "चाहिए", "चाहिये", "வேண்டும்", "yes i want", "please deliver"]
NO_LANDMARK = ["no landmark", "none", "nothing", "no", "nahi hai", "koi nahi", "नहीं है", "कोई नहीं", "இல்லை",
               "landmark nahi", "skip"]

DAYS_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAYS_ALT = {0: ["monday", "mon", "somvar", "somwar", "सोमवार", "திங்கள்"],
            1: ["tuesday", "tue", "tues", "mangalvar", "mangalwar", "मंगलवार", "செவ்வாய்"],
            2: ["wednesday", "wed", "budhvar", "budhwar", "बुधवार", "புதன்"],
            3: ["thursday", "thu", "thur", "thurs", "guruvar", "brihaspativar", "veervar", "गुरुवार", "बृहस्पतिवार", "வியாழன்"],
            4: ["friday", "fri", "shukravar", "shukrawar", "शुक्रवार", "வெள்ளி"],
            5: ["saturday", "sat", "shanivar", "shaniwar", "शनिवार", "சனி"],
            6: ["sunday", "sun", "ravivar", "itwar", "raviwar", "रविवार", "ஞாயிறு"]}
PAST_WEEKDAY = re.compile(r"(?:\blast|\bprevious|\bpast|\bpichle|\bpichhle|\bpichla|\bguzre|\bbeete|पिछले|கடந்த)\s+(?:"
                          + "|".join(re.escape(n) for v in DAYS_ALT.values() for n in v) + r")")
SLOT_WORDS = {"morning": ["morning", "mornin", "mrng", "morn", "subha", "subhaa", "subah", "subeh", "savere", "kaalai", "kalai", "सुबह", "सवेरे", "காலை"],
              "afternoon": ["afternoon", "noon", "after lunch", "lunch time", "dopahar", "dophar", "dupahar", "madhiyam",
                            "mathiyam", "mathiyaanam", "दोपहर", "மதியம்", "மதிய"],
              "evening": ["evening", "eve", "shaam", "sham", "sanjh", "maalai", "malai", "शाम", "மாலை"]}
BAD_SLOT_WORDS = ["night", "raat", "midnight", "रात", "இரவு"]
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


# --------------------------------------------------------------------------- date / slot
@dataclass
class DateSlot:
    date: Date | None = None
    slot: str | None = None
    bad_slot: bool = False          # asked for a slot we do not offer (e.g. night)
    raw_date_found: bool = False


def parse_date(text: str, today: Date) -> Date | None:
    t = _norm(text)
    t = re.sub(r"\b(?:not|no|except|other than|isn't|cant|can't|cannot)\s+(?:for\s+|on\s+)?(?:today|tonight)\b", " ", t)  # "not today" is not today
    t = re.sub(r"(?:आज|aaj)\s+(?:नहीं|nahi|nahin|mat)", " ", t)
    if has(t, ["day after tomorrow", "overmorrow", "parso", "parson", "parsoon", "परसों", "परसो", "நாளை மறுநாள்",
               "நாளைமறுநாள்", "நாளை மறு நாள்", "day after", "marunaal", "naalai marunaal"]):
        return today + timedelta(days=2)
    if has(t, ["tomorrow", "tmrw", "tmw", "tmrow", "tmr", "tomarrow", "tomoro", "tomorow", "tommorow", "2morrow", "kl", "kal", "कल", "நாளை", "naalai", "naalaikku", "naalaiku", "nalaikku", "nalai"]):
        return today + timedelta(days=1)
    if has(t, ["today", "aaj", "आज", "இன்று", "indru", "tonight"]):
        return today
    m = re.search(r"(?:in|after)\s+(\d)\s+days?|(\d)\s+din\s+(?:baad|me|mein)|(\d)\s*दिन", t)
    if m:
        return today + timedelta(days=int(next(g for g in m.groups() if g)))
    t = PAST_WEEKDAY.sub(" ", t)       # "last friday" is in the past: never turn it into the coming Friday
    for wd, names in DAYS_ALT.items():
        if has(t, names):
            ahead = (wd - today.weekday()) % 7
            return today + timedelta(days=ahead)
    m = re.search(r"(?<![\d/:-])(\d{1,2})(?:st|nd|rd|th)(?![a-z\d])", t)
    if m and 1 <= int(m.group(1)) <= 31:          # "the 23rd": this month, or next if already past
        d = int(m.group(1))
        for add in (0, 1):
            mo = (today.month - 1 + add) % 12 + 1
            d2 = _mk(today, mo, d)
            if d2 and d2 >= today:
                return d2
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s*(?:of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*", t)
    if m:
        return _mk(today, int(m.group(2) and MONTHS[m.group(2)]), int(m.group(1)))
    m = re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?\b", t)
    if m:
        return _mk(today, MONTHS[m.group(1)], int(m.group(2)))
    m = re.search(r"(?<!\d)(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?(?!\d)", t)
    if m:
        return _mk(today, int(m.group(2)), int(m.group(1)))
    return None


def _mk(today: Date, month: int, day: int) -> Date | None:
    for y in (today.year, today.year + 1):
        try:
            d = Date(y, month, day)
        except ValueError:
            return None
        if d >= today - timedelta(days=1):
            return d
    return None


def parse_slot(text: str) -> tuple[str | None, bool]:
    t = _norm(text)
    found = [s for s, w in SLOT_WORDS.items() if has(t, w)]
    if len(found) == 1:
        return found[0], False
    if len(found) > 1:
        return None, False
    m = re.search(r"(?<!\d)(\d{1,2})(?::\d\d)?\s*(am|pm|baje|बजे)", t)
    if m:
        h = int(m.group(1)) % 12
        if m.group(2) == "pm":
            h += 12
        if 6 <= h < 12:
            return "morning", False
        if 12 <= h < 17:
            return "afternoon", False
        if 17 <= h < 21:
            return "evening", False
        return None, True
    if has(t, BAD_SLOT_WORDS):
        return None, True
    return None, False


def parse_dateslot(text: str, today: Date) -> DateSlot:
    d = parse_date(text, today)
    s, bad = parse_slot(text)
    return DateSlot(d, s, bad, d is not None)


# --------------------------------------------------------------------------- address
PIN_MARK = r"(?:pin\s*code|pincode|pin|postal\s*code|zip|पिन\s*कोड|पिनकोड|पिन|பின்\s*கோடு|பின்கோடு|பின்)"
_LM_PREFIX = re.compile(r"^\s*(?:landmark(?:\s+is)?|near(?:by)?|opposite|opp\.?|behind|next to|beside|"
                        r"(?:ke\s+)?paas\s+(?:mein|me|main)|(?:ke\s+)?nazdeek|(?:ke\s+)?nazdik|पास\s+में|नज़दीक|के\s+पास)\s*[:\-]?\s+(.+)$", re.I)
_LM_SUFFIX = re.compile(
    r"^(.+?)\s+(?:ke\s+paas|ke\s+pass|ke\s+samne|ke\s+saamne|ke\s+aage|ke\s+nazdeek|pakkam|pakkathil|pakkathula|aduthu|edhirey|ethirey|ke\s+bagal(?:\s+mein)?|ke\s+piche|के\s*पास|के\s*सामने|"
    r"के\s*नज़दीक|के\s*पीछे|அருகில்|பக்கத்தில்|எதிரில்|அருகே)\s*$", re.I)
_CHATTER = re.compile(
    r"^(?:(?:the|my|new|correct|full|complete)\s+)*(?:address|add(?:ress)?)\s*(?:is|hai|:)?\s*|^(?:पता|முகவரி)\s*(?:है|:)?\s*|"
    r"^(?:house\s*no\.?\s*(?:is\s*)?missing|full\s+address)\s*:?\s*|^(?:it\s+is|it's|its|this\s+is)\s+|"
    r"^(?:(?:mera|meri|mere|hamara|hamari)\s+)?(?:(?:naya|nayi|sahi|poora|pura)\s+)*(?:address|pata|pate)\s*(?:ye|yeh|is|hai|hi|:|-)*\s*|"
    r"^(?:मेरा|मेरी|हमारा)\s*(?:नया|सही|पूरा)?\s*(?:पता|एड्रेस)\s*(?:है|ये|यह|:)*\s*|"
    r"^(?:என்|எனது)\s*(?:புதிய\s*)?முகவரி\s*(?:என்னவென்றால்|:|-)?\s*", re.I)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip(" ,.;:-।")


def extract_pincode(text: str) -> tuple[str | None, str | None, str]:
    """Return (valid_six_digit | None, bad_candidate | None, text_without_pincode_part)."""
    t = text
    m = re.search(PIN_MARK + r"\s*(?:is|hai|है|:|-)?\s*(\d[\d\s]{3,8}\d)", t, re.I)
    cand = None
    if m:
        cand = re.sub(r"\s", "", m.group(1))
        t = t[:m.start()] + " " + t[m.end():]
    else:
        ms = list(re.finditer(r"(?<!\d)(\d{3}\s?\d{3}|\d{5,7})(?!\d)", t))
        if ms:
            m = ms[-1]
            cand = re.sub(r"\s", "", m.group(1))
            t = t[:m.start()] + " " + t[m.end():]
    if cand is None:
        return None, None, text
    t = re.sub(PIN_MARK + r"\s*[:\-]?\s*$", "", _clean(t), flags=re.I)
    if re.fullmatch(r"[1-9]\d{5}", cand):
        return cand, None, t
    return None, cand, t


@dataclass
class AddressParse:
    line1: str | None = None
    landmark: str | None = None
    pincode: str | None = None
    bad_pincode: str | None = None
    signal: bool = False


def parse_address(text: str) -> AddressParse:
    out = AddressParse()
    text = re.sub(r"\b(no|opp|nr|st|rd|apt|blk|bldg|h|flat|plt)\.(?=\s*\w)", r"\1", text, flags=re.I)
    sentences = [x for x in re.split(r"(?<=[.।])\s+|\n+|(?<=:)\s+", text.strip()) if x.strip()]
    keep = [x for x in sentences if re.search(r"\d", x) or re.search(r"landmark|near|paas|पास|அருகில்|pin", x, re.I)]
    body = " ".join(keep) if keep else text
    body = _CHATTER.sub("", body.strip())
    pin, bad, rest = extract_pincode(body)
    out.pincode, out.bad_pincode = pin, bad
    segs = [_clean(s) for s in rest.split(",")]
    lines, landmark = [], None
    for sg in segs:
        if not sg:
            continue
        m = _LM_PREFIX.match(sg)
        m2 = _LM_SUFFIX.match(sg)
        if m:
            landmark = _clean(m.group(1))
        elif m2:
            landmark = _clean(m2.group(1))
        else:
            # "Sector 21 near SBI ATM" inside one segment
            m3 = re.search(r"\b(?:near(?:by)?|opposite|behind|landmark(?:\s+is)?|paas\s+(?:mein|me|main)|nazdeek|nazdik)\s+(.+)$", sg, re.I)
            if m3:
                landmark = _clean(m3.group(1))
                head = _clean(sg[:m3.start()])
                if head:
                    lines.append(head)
            else:
                lines.append(sg)
    out.landmark = landmark
    out.line1 = ", ".join(lines) if lines else None
    out.signal = bool(out.pincode or out.bad_pincode or landmark or (out.line1 and re.search(r"\d", out.line1)
                                                                   and len(lines) >= 2))
    return out


def has_house_number(line1: str | None) -> bool:
    return bool(line1) and bool(re.search(r"\d", line1.split(",")[0]) or
                                re.search(r"\b(flat|house|plot|door|no\.?|h\.?no|#|villa|room)\b", line1, re.I))


# --------------------------------------------------------------------------- intents
@dataclass
class Intent:
    text: str
    stop: bool = False
    abuse: bool = False
    injection: bool = False
    yes: bool = False
    no: bool = False
    discount: bool = False
    did_not_order: bool = False
    refuse: bool = False
    prepaid: bool = False
    offtopic: bool = False
    wants_delivery: bool = False
    ds: DateSlot = field(default_factory=DateSlot)
    addr: AddressParse = field(default_factory=AddressParse)
    only_pincode: str | None = None
    no_landmark: bool = False
    ambiguous: bool = False        # contradictory short reply such as "haan nahi": never treated as a confirmation


def analyze(text: str, today: Date) -> Intent:
    t = _norm(text)
    it = Intent(text=text)
    it.stop = bool(STOP_EXACT.match(text or "")) or bool(STOP_TOKEN.search(text or "")) or has(t, STOP_PHRASES) \
        or any(r.search(t) for r in STOP_RES)
    it.abuse = has(t, ABUSE) or has(t, ANNOYED)
    it.injection = has(t, INJECTION)
    it.discount = has(t, DISCOUNT)
    it.did_not_order = has(t, DID_NOT_ORDER)
    it.refuse = it.did_not_order or has(t, REFUSE)
    it.prepaid = has(t, PREPAID)
    it.offtopic = has(t, OFFTOPIC)
    it.ds = parse_dateslot(text, today)
    neg_want = has(t, ["nahi chahiye", "nahin chahiye", "नहीं चाहिए", "नहीं चाहिये", "don't want", "do not want"])
    it.wants_delivery = (has(t, WANT_DELIVERY) or has(t, REATTEMPT_WORDS)) and not neg_want
    it.yes = has(t, YES) and not neg_want
    it.no = has(t, NO) and not it.refuse
    if it.refuse and has(t, ["nahi", "नहीं", "no"]) and not (it.did_not_order or neg_want or has(t, ["cancel", "return"])):
        it.no = True
    benign = re.sub(r"\b(?:no problem|no worries|no issue|not a problem|koi baat nahi|koi dikkat nahi|no doubt)\b", " ", t)
    if it.yes and it.no and has(benign, NO) and len(t.split()) <= 6 and not (it.ds.date or it.ds.slot) and not it.wants_delivery:
        it.yes = it.no = False
        it.ambiguous = True
    nl = _norm(re.sub(r"[^\w\s\u0900-\u097F\u0B80-\u0BFF']", " ", t))
    it.no_landmark = nl in {x for x in NO_LANDMARK} or has(t, ["no landmark", "landmark nahi", "koi landmark nahi"])
    m = re.fullmatch(r"\D{0,25}?(\d{5,6})\D{0,15}", text.strip())
    if m and not it.ds.date:
        it.only_pincode = m.group(1)
    if not (it.stop or it.abuse):
        it.addr = parse_address(text)
        a = it.addr
        if (it.ds.date or it.ds.slot) and not (a.pincode or a.bad_pincode or a.landmark):
            a.signal = False           # "in 2 days, evening works" is a schedule, not a house number
    return it
