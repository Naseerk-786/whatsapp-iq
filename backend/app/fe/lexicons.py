from __future__ import annotations

import re

# Alert / panic / sensational emojis commonly abused in viral Indian WhatsApp forwards
ALERT_EMOJIS: set[str] = {
    "🚨", "⚠️", "⚠", "🔴", "👉", "👈", "🙏", "🇮🇳", "🔥", "😱", "❗", "❕",
    "❌", "‼️", "‼", "📣", "📢", "💀", "☠️", "☠", "💣", "🛑", "⛔", "💥",
    "🆘", "😭", "😨", "😰", "😡", "🤬", "⚡", "📌", "📍", "▶", "➡️", "➡",
    "💰", "🤑", "🎁", "🎉", "👇", "☝️", "☝",
}

# Benign greeting / blessing emojis (tracked separately for calibration)
BENIGN_GREETING_EMOJIS: set[str] = {
    "🌅", "🌄", "☀️", "☀", "🌻", "🌺", "🌹", "🌸", "💐", "✨", "🌟", "😊",
    "😄", "🥰", "❤️", "❤", "☕", "🪔", "🎊", "🎂", "🍰", "🌈", "🕊️", "🕊",
}

# Pillar 3: Urgency & Chain-Forward Coercion (English + Hinglish)
SHARE_NOW_PATTERNS: list[tuple[str, str]] = [
    (r"\bshare\s+(?:this\s+|it\s+)?(?:in|to|with)\s+(?:at\s+least\s+)?\d+\s*(?:\+)?\s*(?:groups?|friends?|people|contacts?|whatsapp)\b", "Numeric group-share chain command"),
    (r"\bforward\s+(?:this\s+|it\s+)?to\s+(?:all|everyone|everybody|maximum|max|your\s+friends|your\s+family)\b", "Blanket forward-to-all coercion"),
    (r"\bshare\s+(?:this\s+|it\s+)?(?:max(?:imum)?|widely|as\s+much\s+as\s+possible|to\s+everyone|with\s+everyone|with\s+all)\b", "Viral amplification demand"),
    (r"\b(?:sabko|sabhi\s+ko|har\s+group\s+me(?:in)?|sab\s+groups?\s+me(?:in)?)\s+(?:bhejo|bheje|forward|share)\b", "Hinglish chain-share instruction"),
    (r"\b(?:turant|jaldi|foran|fatafat|abhi\s+ke\s+abhi|zyada\s+se\s+zyada|jyada\s+se\s+jyada)\s+(?:share|forward|bhejo|bheje)\b", "Hinglish urgent share phrase"),
    (r"\b(?:don'?t|do\s+not)\s+(?:break\s+the\s+chain|keep\s+it\s+to\s+yourself|stop\s+here)\b", "Chain-continuation demand"),
    (r"\b(?:spread\s+the\s+word|make\s+(?:this|it)\s+viral|viral\s+karo|isse\s+viral\s+karo)\b", "Explicit viral-spread prompt"),
    (r"\b(?:share\s+before|forward\s+before|send\s+before)\b", "Pre-deletion share urgency"),
    (r"\bplease\s+(?:share|forward)\s+(?:this\s+)?(?:immediately|urgently|fast|asap)\b", "Urgent polite share nudge"),
]

TIME_PRESSURE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:tonight|today\s+night|aaj\s+raat)\s*(?:at\s*)?(?:\d{1,2}(?::\d{2})?\s*(?:am|pm|baje)?)?\b", "Tonight deadline panic cue"),
    (r"\b(?:from\s+tomorrow|starting\s+tomorrow|kal\s+se|tomorrow\s+morning|kal\s+subah)\b", "Tomorrow effective-date pressure"),
    (r"\b(?:before\s+it\s+(?:gets?\s+)?(?:deleted|removed|banned|blocked)|delete\s+hone\s+se\s+pehle|hatne\s+se\s+pehle)\b", "Censorship/deletion scarcity"),
    (r"\b(?:last\s+date\s+(?:is\s+)?today|only\s+\d+\s*(?:hours?|hrs?|minutes?|mins?|days?)\s+left|within\s+\d+\s*(?:hours?|hrs?|minutes?|mins?))\b", "Countdown urgency"),
    (r"\b(?:aakhiri\s+mauka|last\s+chance|urgent\s+alert|red\s+alert|high\s+alert|breaking\s+news|abhi\s+badi\s+khabar)\b", "Sensational alert framing"),
    (r"\b(?:effective\s+immediately|immediate\s+effect|turant\s+laagu|faisla\s+laagu)\b", "Immediate-effect enforcement claim"),
]

PLAUSIBLE_DENIABILITY_PATTERNS: list[tuple[str, str]] = [
    (r"\bforward(?:ed)?\s+as\s+received\b", "Plausible deniability disclaimer"),
    (r"\breceived\s+as\s+(?:sent|received|forwarded)\b", "Unverified relay marker"),
    (r"\bcopied\s+as\s+received\b", "Unverified copy-forward cue"),
    (r"\bjaisa\s+aaya\s+(?:tha\s+)?waisa\s+(?:hi\s+)?bheja\b", "Hinglish relay disclaimer"),
    (r"\bforwarded\s+many\s+times\b", "WhatsApp high-virality tag"),
    (r"\bdon'?t\s+know\s+if\s+(?:this\s+is\s+)?true\s+(?:but|still)\b", "Hedging before sharing unverified claim"),
]

GUILT_COERCION_PATTERNS: list[tuple[str, str]] = [
    (r"\bif\s+you\s+(?:are\s+)?(?:a\s+)?true\s+indian\b", "Nationalist guilt-trip coercion"),
    (r"\b(?:sacche|sache|asli)\s+(?:bharatiya|hindustani|indian)\b", "Hinglish identity coercion"),
    (r"\b(?:don'?t|do\s+not)\s+ignore\b", "Anti-ignore guilt trigger"),
    (r"\bignore\s+mat\s+(?:karo|karna|kare)\b", "Hinglish anti-ignore pressure"),
    (r"\b(?:ek\s+share\s+toh?\s+banta\s+hai|save\s+a\s+life|apne\s+parivar\s+ko\s+bacha(?:o|ye|e))\b", "Emotional duty/safety guilt"),
    (r"\b(?:proud\s+moment\s+for\s+(?:all\s+)?indians?|garv\s+ki\s+baat\s+hai)\b", "Pride-bait viral trigger"),
    (r"\b(?:if\s+you\s+love\s+your\s+(?:family|parents|country)|agar\s+apne\s+desh\s+se\s+pyar)\b", "Emotional loyalty leverage"),
    (r"\b(?:only\s+\d+%\s+will\s+share|let'?s\s+see\s+who\s+(?:dares?|shares?))\b", "Social challenge coercion"),
]

IMPERATIVE_WORDS: set[str] = {
    "share", "forward", "send", "click", "call", "dial", "switch", "turn",
    "avoid", "stop", "boycott", "beware", "warn", "check", "verify", "hurry",
    "bhejo", "bheje", "karo", "kare", "dekho", "suno", "bachao", "bache",
    "mat", "rukna", "turant", "jaldi", "click", "register", "apply", "claim",
}

# Pillar 4: Indian Prestige Authorities & Vague Insider Sources
AUTHORITY_PATTERNS: list[tuple[str, str]] = [
    (r"\bunesco\b", "UNESCO prestige appeal"),
    (r"\bnasa\b", "NASA prestige appeal"),
    (r"\bwho\b|\bworld\s+health\s+organi[sz]ation\b", "WHO health authority claim"),
    (r"\baiims\b", "AIIMS medical authority claim"),
    (r"\brbi\b|\breserve\s+bank\s+of\s+india\b", "RBI banking authority claim"),
    (r"\bsupreme\s+court\b|\bhigh\s+court\b", "Judicial authority appeal"),
    (r"\bdrdo\b|\bisro\b", "ISRO/DRDO scientific authority appeal"),
    (r"\bicmr\b|\bniti\s+aayog\b", "ICMR/NITI Aayog policy claim"),
    (r"\bpmo\b|\bprime\s+minister\b|\bmodi\s+(?:govt|government|sarkar)\b", "PMO/Government authority claim"),
    (r"\bindian\s+army\b|\bministry\s+of\s+(?:home|health|finance|defence|education)\b|\bmha\b", "Ministry/Army authority claim"),
    (r"\bworld\s+bank\b|\bunited\s+nations\b|\bbbc\s+(?:news|breaking|just)\b", "Global media/body authority claim"),
    (r"\btrai\b|\bsebi\b|\buidai\b|\bnpci\b|\bupi\s+council\b|\bcbse\b", "Indian regulatory body claim"),
]

VAGUE_INSIDER_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:my|a)\s+(?:friend|cousin|uncle|brother|relative|batchmate)(?:'s\s+\w+)?\s+(?:works?|is\s+working|is\s+a)\s+(?:in|at|with)\b", "Vague friend/relative insider claim"),
    (r"\b(?:mere|hamare)\s+(?:dost|mama|chacha|uncle|bhai|relative)\s+(?:ne\s+bataya|kaam\s+karte\s+hain)\b", "Hinglish insider attribution"),
    (r"\b(?:senior\s+doctor|famous\s+doctor|top\s+scientist|army\s+officer|bank\s+manager|ias\s+officer)\s+(?:confirmed|warned|revealed|ne\s+bataya|said)\b", "Unnamed expert attribution"),
    (r"\b(?:secret|leaked|internal|confidential)\s+(?:circular|order|memo|report|notice|message)\b", "Leaked/secret document framing"),
    (r"\b(?:mainstream\s+media\s+won'?t\s+show|media\s+will\s+never\s+tell|godimedia|hidden\s+truth|sach\s+chupa)\b", "Conspiracy media-suppression cue"),
]

OFFICIAL_DOMAIN_RE = re.compile(
    r"(?:https?://)?(?:[\w-]+\.)*(?:gov\.in|nic\.in|rbi\.org\.in|who\.int|un\.org|unesco\.org|"
    r"pib\.gov\.in|icmr\.gov\.in|isro\.gov\.in|imd\.gov\.in|aiims\.edu|uidai\.gov\.in|eci\.gov\.in|cbse\.gov\.in)\b",
    re.IGNORECASE,
)

# Pillar 5: Emotional Intensity, Fear, Miracle Cure, Financial Scam, Communal Outrage
FEAR_PANIC_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:cosmic\s+rays?|radiation|mobile\s+radiation|5g\s+radiation)\b", "Radiation/cosmic-ray panic trope"),
    (r"\b(?:poison(?:ous)?|zeher|zahrila|toxic\s+chemical|slow\s+poison|plastic\s+rice|plastic\s+eggs?)\b", "Poison/adulteration fear trigger"),
    (r"\b(?:banned?|ban\s+kar|illegal|arrest(?:ed)?|jail|strict\s+action|fine\s+of\s*(?:rs\.?|₹|\d))\b", "Legal/ban fear cue"),
    (r"\b(?:deadly|fatal|death|die|dies|died|maut|khatra|khatre\s+me|emergency|collapse|shutdown|lockdown|curfew)\b", "High-threat panic language"),
    (r"\b(?:account\s+(?:will\s+be\s+)?(?:blocked|suspended|frozen|deactivated)|sim\s+(?:will\s+be\s+)?blocked|band\s+ho\s+jayega|block\s+ho\s+jayega)\b", "Account/SIM blocking threat"),
    (r"\b(?:hack(?:ed|ers?)?|virus\s+attack|malware|gps\s+nano\s*chip|nano\s+chip|microchip|tracked\s+by\s+satellite)\b", "Tech-paranoia hoax trope"),
    (r"\b(?:shocking|horrifying|unbelievable|scary|dangerous|alert|warning|savdhan|khabardar|darr)\b", "Alarmist emotional intensity"),
]

MIRACLE_CURE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:100%\s*(?:cure|guaranteed|proven|safe|effective)|guaranteed\s+cure|pakka\s+ilaaj|rambaan\s+ilaaj)\b", "Absolute miracle-cure claim"),
    (r"\b(?:cures?\s+(?:cancer|diabetes|aids|asthma|covid|corona|kidney|heart\s+blockage)|cancer\s+(?:ka\s+)?ilaaj)\b", "Unverified serious-disease cure"),
    (r"\b(?:hot\s+water|warm\s+water|lemon|nimbu|baking\s+soda|haldi|turmeric|garlic|lahsun|ginger|adrak|neem|cow\s+urine|gaumutra)\b.{0,50}\b(?:cure|kill|prevent|treat|cancer|virus|corona|covid|diabetes|blockage|ilaaj|theek)\b", "Home-remedy miracle-cure pairing"),
    (r"\b(?:boil|drink|eat|mix|apply)\b.{0,45}\b(?:every\s+morning|empty\s+stomach|khali\s+pet|subah)\b.{0,45}\b(?:cure|kill|reverse|destroy|clean|detox|disease|diabetes|cancer|bp|theek)\b", "Folk regimen medical claim"),
    (r"\b(?:doctors?\s+(?:don'?t|hate|hide)|pharma\s+mafia|no\s+need\s+(?:for|of)\s+(?:medicine|doctor|insulin|chemo))\b", "Anti-medicine conspiracy framing"),
]

FINANCIAL_BAIT_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:free\s+(?:recharge|data|laptop|mobile|smartphone|scooter|money|gift|voucher|netflix)|muft\s+(?:recharge|laptop|paisa|rashan))\b", "Freebie viral bait"),
    (r"\b(?:rs\.?|₹|inr)\s*\d[\d,]*(?:\s*(?:lakh|crore|thousand|k))?\s*(?:free|subsidy|bonus|cashback|grant|yojana|prize|lottery|won|reward|credited)\b", "Cash-grant/prize bait"),
    (r"\b(?:pm\s+(?:free|yojana|scheme|grant|scholarship|awaz|awas|kisan|mudra)|modi\s+yojana|pradhan\s+mantri)\b.{0,60}\b(?:click|apply|link|register|free|₹|rs\.?|\d{3,6})\b", "Government-scheme bait pattern"),
    (r"\b(?:kyc\s+(?:update|expir|pending|block)|pan\s+(?:card\s+)?(?:link|block|deactivat)|aadhaar\s+(?:block|cancel|suspend)|electricity\s+(?:bill|power\s+cut|disconnect))\b", "Indian KYC/utility scam trigger"),
    (r"\b(?:won\s+(?:a\s+)?lottery|kbc\s+winner|lucky\s+winner|claim\s+(?:your\s+)?(?:prize|reward|bonus)|share\s+otp|enter\s+upi\s+pin)\b", "Lottery/OTP/UPI phishing cue"),
    (r"\b(?:double\s+your\s+money|guaranteed\s+returns?|daily\s+income\s+₹?\d|work\s+from\s+home\s+earn\s+₹?\d)\b", "Investment/task scam lure"),
]

OUTRAGE_COMMUNAL_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:boycott|ban\s+all|anti[- ]national|deshdrohi|traitors?)\b", "Polarizing boycott/loyalty rhetoric"),
    (r"\b(?:wake\s+up\s+(?:india|hindus?|muslims?|people|youth)|jaago\s+(?:bharat|india|hindu|desh))\b", "Outrage mobilization call"),
    (r"\b(?:in\s+danger|khatre\s+mein?\s+hai|population\s+jihad|conspiracy\s+against|saazish)\b", "Threat/conspiracy framing"),
    (r"\b(?:shame\s+on|disgusting|exposed|big\s+expose|bhanda\s+phoda|khulasa)\b", "Outrage/exposé rhetoric"),
]

# Benign Indian WhatsApp Greeting / Everyday Guard Lexicon (protective calibration signal)
BENIGN_GREETING_PATTERNS: list[str] = [
    r"\bgood\s+morning\b",
    r"\bgood\s+afternoon\b",
    r"\bgood\s+evening\b",
    r"\bgood\s+night\b",
    r"\b(?:suprabhat|shubh\s+prabhat|shubh\s+ratri|shubh\s+din)\b",
    r"\b(?:happy\s+(?:diwali|deepavali|holi|eid|birthday|anniversary|new\s+year|independence\s+day|republic\s+day|ganesh\s+chaturthi|navratri|dussehra|christmas|pongal|onam|raksha\s+bandhan|lohri|sunday|weekend|monday|friday))\b",
    r"\b(?:eid\s+mubarak|ramzan\s+mubarak|diwali\s+ki\s+shubhkamnaye|holi\s+mubarak|janamdin\s+mubarak)\b",
    r"\b(?:have\s+a\s+(?:great|blessed|wonderful|nice|beautiful|lovely|happy)\s+day)\b",
    r"\b(?:jai\s+shri\s+(?:ram|krishna)|radhe\s+radhe|om\s+namah\s+shivaya|assalamualaikum|waheguru|god\s+bless\s+you)\b",
    r"\b(?:warm\s+wishes|heartiest\s+congratulations|congrats|best\s+wishes|sending\s+love|stay\s+blessed|take\s+care|miss\s+you)\b",
    r"\b(?:assignment|lecture|class\s+rescheduled|exam\s+timetable|meeting\s+link|notes\s+attached|see\s+you\s+tomorrow|lunch\s+time|reaching\s+in\s+\d+)\b",
]

# Common Romanized Hinglish stopwords/tokens for code-mix ratio calculation
HINGLISH_MARKERS: set[str] = {
    "hai", "hain", "nahi", "nhi", "mat", "karo", "kare", "karna", "karni", "karne",
    "bhejo", "bheje", "bhejna", "aaj", "raat", "kal", "subah", "abhi", "sabko",
    "sabhi", "apne", "apna", "apni", "bilkul", "zaroor", "jarur", "zrur", "dosto",
    "doston", "bhai", "bhaio", "desh", "sarkar", "turant", "jaldi", "foran", "warna",
    "kyuki", "kyunki", "lekin", "bahut", "bohot", "dekho", "suno", "batao", "bataya",
    "khabar", "sach", "jhoot", "paisa", "paise", "muft", "bada", "badi", "khatra",
    "khatre", "parivar", "bachao", "bachaye", "zyada", "jyada", "wala", "wali",
    "mein", "liye", "wala", "hoga", "hogi", "honge", "gaya", "gayi", "raha", "rahi",
    "yaar", "acha", "accha", "theek", "namaste", "suprabhat", "shubh", "mubarak",
    "chai", "khana", "ghar", "milte", "baad", "pehle", "jaao", "aao", "kya", "kaise",
    "kaun", "kahan", "kitna", "sab", "yeh", "woh", "iske", "unke", "aap", "tum", "hum",
}

# Exact ordered list of the 28 engineered features
FEATURE_NAMES: list[str] = [
    # Pillar 1: Typography & Shouting (6)
    "all_caps_word_ratio",
    "all_caps_char_ratio",
    "whatsapp_bold_span_count",
    "unicode_spoofed_font_count",
    "exclamation_burst_count",
    "line_break_burstiness",
    # Pillar 2: Emoji & Visual Spam (4)
    "emoji_density",
    "alert_emoji_count",
    "max_consecutive_emoji_run",
    "emoji_bullet_line_ratio",
    # Pillar 3: Urgency & Chain-Forward Coercion (5)
    "share_now_phrase_hits",
    "time_pressure_hits",
    "plausible_deniability_cue",
    "guilt_coercion_hits",
    "imperative_verb_density",
    # Pillar 4: Unverifiable Authority Spoofing (4)
    "indian_authority_hits",
    "vague_insider_source_hits",
    "has_verified_official_domain",
    "unverified_authority_gap",
    # Pillar 5: Emotional & Scam Intensity (5)
    "fear_panic_score",
    "miracle_cure_score",
    "financial_bait_score",
    "outrage_communal_intensity",
    "sentiment_extremity",
    # Pillar 6: Source, Script & Benign Forensics (4)
    "forwarded_many_times_flag",
    "suspicious_url_score",
    "hinglish_codemix_ratio",
    "benign_greeting_signal",
]

FEATURE_DISPLAY_NAMES: dict[str, str] = {
    "all_caps_word_ratio": "ALL-CAPS word ratio",
    "all_caps_char_ratio": "ALL-CAPS character ratio",
    "whatsapp_bold_span_count": "WhatsApp *bold* spans",
    "unicode_spoofed_font_count": "Unicode spoofed-bold chars",
    "exclamation_burst_count": "Punctuation bursts (!!! / ?!?)",
    "line_break_burstiness": "Line-break burstiness",
    "emoji_density": "Emoji-to-word density",
    "alert_emoji_count": "Alert/panic emoji count",
    "max_consecutive_emoji_run": "Max repeated emoji streak",
    "emoji_bullet_line_ratio": "Emoji-led bullet lines",
    "share_now_phrase_hits": "Share-now chain phrases",
    "time_pressure_hits": "Time-pressure / scarcity cues",
    "plausible_deniability_cue": "Forward-as-received disclaimer",
    "guilt_coercion_hits": "Guilt / identity coercion",
    "imperative_verb_density": "Imperative command density",
    "indian_authority_hits": "Authority references (UNESCO/RBI/AIIMS)",
    "vague_insider_source_hits": "Vague insider/secret source",
    "has_verified_official_domain": "Verified official domain (.gov.in)",
    "unverified_authority_gap": "Authority cited w/o official source",
    "fear_panic_score": "Fear & panic lexicon score",
    "miracle_cure_score": "Miracle health-cure score",
    "financial_bait_score": "Financial/KYC/freebie scam score",
    "outrage_communal_intensity": "Polarizing outrage intensity",
    "sentiment_extremity": "Emotional extremity index",
    "forwarded_many_times_flag": "Forwarded-many-times flag",
    "suspicious_url_score": "Suspicious URL risk score",
    "hinglish_codemix_ratio": "Hinglish code-mix ratio",
    "benign_greeting_signal": "Benign greeting / everyday cue",
    "tfidf_lexical_prob": "Char/word TF-IDF lexical risk",
}

COMPILED_SHARE_NOW = [(re.compile(p, re.IGNORECASE), r) for p, r in SHARE_NOW_PATTERNS]
COMPILED_TIME_PRESSURE = [(re.compile(p, re.IGNORECASE), r) for p, r in TIME_PRESSURE_PATTERNS]
COMPILED_DENIABILITY = [(re.compile(p, re.IGNORECASE), r) for p, r in PLAUSIBLE_DENIABILITY_PATTERNS]
COMPILED_GUILT = [(re.compile(p, re.IGNORECASE), r) for p, r in GUILT_COERCION_PATTERNS]
COMPILED_AUTHORITY = [(re.compile(p, re.IGNORECASE), r) for p, r in AUTHORITY_PATTERNS]
COMPILED_INSIDER = [(re.compile(p, re.IGNORECASE), r) for p, r in VAGUE_INSIDER_PATTERNS]
COMPILED_FEAR = [(re.compile(p, re.IGNORECASE), r) for p, r in FEAR_PANIC_PATTERNS]
COMPILED_CURE = [(re.compile(p, re.IGNORECASE), r) for p, r in MIRACLE_CURE_PATTERNS]
COMPILED_SCAM = [(re.compile(p, re.IGNORECASE), r) for p, r in FINANCIAL_BAIT_PATTERNS]
COMPILED_OUTRAGE = [(re.compile(p, re.IGNORECASE), r) for p, r in OUTRAGE_COMMUNAL_PATTERNS]
COMPILED_BENIGN = [re.compile(p, re.IGNORECASE) for p in BENIGN_GREETING_PATTERNS]
