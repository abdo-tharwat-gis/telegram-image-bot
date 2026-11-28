"""Rule-based Egyptian-Arabic understanding for the image bot. No AI, no network.
parse(text, in_queue=False) -> (cmds, notes)   cmds: list of (command_line, description)"""
import re, shlex

def norm(s):
    s = re.sub(r"[\u064B-\u0652\u0640]", "", s)
    s = s.translate(str.maketrans("أإآٱىةؤئ", "اااايهوي")).lower()
    s = s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")).replace("٪", "%").replace("٫", ".")
    return s

def N(words): return [norm(w) for w in words.split()]

COLORS = {}
for ar, en in {"احمر حمرا احمره": "red", "ازرق زرقا ازرقه": "blue", "اخضر خضرا خضره": "green", "اصفر صفرا": "yellow",
               "ابيض بيضا": "white", "اسود سودا": "black", "برتقالي برتقاني": "orange", "بنفسجي موف": "purple",
               "وردي بينك": "pink", "رمادي": "gray", "ذهبي دهبي": "gold", "سماوي": "skyblue", "بني": "brown",
               "كحلي": "navy", "تركواز": "turquoise", "فضي": "silver", "red": "red", "blue": "blue", "green": "green",
               "yellow": "yellow", "white": "white", "black": "black", "orange": "orange", "purple": "purple",
               "pink": "pink", "gold": "gold", "gray": "gray"}.items():
    for w in ar.split(): COLORS[norm(w)] = en

POS = {}
for ar, en in {"فوق اعلي اعلاها اعلاه": "top", "تحت اسفل اسفلها": "bottom", "نص منتصف الوسط وسط نصها": "mid"}.items():
    for w in ar.split(): POS[norm(w)] = en

NUMW = {"عشره": 10, "عشرين": 20, "ثلاثين": 30, "اربعين": 40, "خمسين": 50, "ستين": 60, "سبعين": 70, "ثمانين": 80,
        "تسعين": 90, "ميه": 100, "مائه": 100, "خمسه": 5, "عشر": 10}
for k in list(NUMW): NUMW[norm(k)] = NUMW[k]

# --- phrases (longest first) -> special tokens
PHRASES = {
 "@gray": ["ابيض اسود", "اسود ابيض", "بيضا سودا", "سودا بيضا", "جراي", "جرايسكيل", "grayscale", "gray scale", "رمادي فقط"],
 "@invert": ["اعكس الالوان", "عكس الالوان", "قلب الالوان", "نيجاتيف", "negative", "invert"],
 "@round": ["دور الحواف", "دور الزوايا", "حواف مدوره", "زوايا مدوره", "حواف دايريه", "حواف ناعمه", "round", "دور حواف", "دور حوافها", "حواف", "الحواف", "حوافها", "دور الاطراف"],
 "@flipv": ["فوق تحت", "راسي", "flipv"],
 "@file": ["بدون ضغط", "بجوده اصليه", "بالجوده الاصليه", "بجوده كامله", "كملف", "ملف", "file", "document"],
 "@reset": ["من الاول", "ارجع للاصل", "الصوره الاصليه", "الاصل", "الاصليه", "reset", "ابدا من جديد"],
 "@undo": ["خطوه ورا", "ارجع", "رجع", "تراجع", "الغي", "الغاء", "undo", "غلط"],
 "@blank": ["صوره فاضيه", "صوره فارغه", "خلفيه فاضيه", "خلفيه فارغه", "صفحه فاضيه", "canvas", "كانفاس", "blank"],
 "@collage": ["كولاج", "collage", "جمع الصور", "اجمع الصور", "ضم الصور"],
 "@cdone": ["خلاص", "كفايه", "خلصت", "تمام كده", "ابعت الكولاج", "هات الكولاج"],
 "@help": ["ساعدني", "مساعده", "اوامر", "بتعمل ايه", "تعمل ايه", "help", "ازاي استخدمك"],
 "@jpg": ["jpg", "jpeg", "جيبيج"],
 "@poster": ["بوستر", "بنر", "كفر", "غلاف", "poster", "اعلان"],
}
PH = sorted(((N(p), tok) for tok, ps in PHRASES.items() for p in ps), key=lambda x: -len(x[0]))

SINGLE = {}
def reg(op, words):
    for w in words.split(): SINGLE[norm(w)] = op
reg("@resize", "كبر كبري صغر صغري ريسايز resize حجم مقاس")
reg("@crop", "قص اقص كروب كرب قطع crop")
reg("@rotate", "لف ادور دور rotate")
reg("@flip", "مرايه اعكس عكس فلب flip افقي اقلب قلب")
reg("@border", "اطار برواز حدود بوردر فريم border frame")
reg("@circle", "دايره دائره دايري دائري circle")
reg("@fade", "شفاف باهت شفافيه شفافه fade")
reg("@dark", "ظلل تعتيم عتمه dark")
reg("@darker", "اغمق غمق اظلم داكن")
reg("@bright", "افتح فتح نور انور اضوي سطوع bright اشرق")
reg("@contrast", "كونتراست تباين contrast")
reg("@color", "تشبع ساتورشن saturation")
reg("@blur", "بلر blur غبش ضبب تغبيش ضبابيه")
reg("@sharpen", "وضوح وضح اوضح حده sharpen شارب")
reg("@sepia", "سيبيا sepia قديم فينتج vintage كلاسيك")
reg("@text", "كتب اكتب كتابه text تيكست كلمه جمله عباره كلام")
STRONG_ONLY_NOT_IN_TEXT = {"@resize"}  # 'حجم' inside a text segment is an argument, not a resize
CONNECT = set(N("وبعدين بعدين بعدها ثم وكمان كمان وبعد بعد"))
FILLERS = set(N("عليها عليه علي الصوره صوره دي ده الصور في ف ب ل لل الي اللي لو سمحت يا صاحبي عايز عاوز ممكن اعمل اعملي خلي خليها حط حطلي ضيف ضيفلي زود زودلي هات الكلمه الجمله كلمه جمله عباره كلام نص بتاع بتاعها بالكلمه"))
SUFFIX = ("ها", "لي", "لو", "ني", "ي", "ه")
AR = {"red": "احمر", "blue": "ازرق", "green": "اخضر", "yellow": "اصفر", "white": "ابيض", "black": "اسود", "orange": "برتقالي",
      "purple": "بنفسجي", "pink": "وردي", "gray": "رمادي", "gold": "ذهبي", "skyblue": "سماوي", "brown": "بني", "navy": "كحلي",
      "turquoise": "تركواز", "silver": "فضي"}
def ar(c): return AR.get(c, c)

def posof(w):
    return POS.get(w) or (POS.get(w[2:]) if w.startswith("ال") else None)

def trig_of(w):
    if w.startswith("@") or w.startswith("qq"): return None
    cands = [w]
    if w.startswith("ال") and len(w) > 4: cands.append(w[2:])
    if w.startswith("و") and len(w) > 2: cands.append(w[1:])
    if w.startswith("ف") and len(w) > 3: cands.append(w[1:])
    more = []
    for c in cands:
        for s in SUFFIX:
            if c.endswith(s) and len(c) - len(s) >= 2: more.append(c[:-len(s)])
    for c in cands + more:
        if c in SINGLE: return SINGLE[c]
    return None

def first_num(ws, pct_ok=False):
    for w in ws:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)(%?)", w)
        if m: return float(m[1]), bool(m[2])
        if w in NUMW: return float(NUMW[w]), False
    return None, False

def find_color(ws, skip=0):
    out = []
    for w in ws:
        h = re.fullmatch(r"#?([0-9a-f]{6})", w)
        if w.startswith("#") and h: out.append(h[1]); continue
        w2 = w[1:] if w.startswith("ب") and w[1:] in COLORS else w
        if w2 in COLORS: out.append(COLORS[w2])
    return out

def fmt(x): return str(int(x)) if float(x).is_integer() else str(round(x, 2))

def parse(text, in_queue=False):
    quotes = []
    def q(m): quotes.append(m.group(1) or m.group(2) or m.group(3) or m.group(4)); return f" qq{len(quotes)-1} "
    t = re.sub(r'"([^"]+)"|“([^”]+)”|«([^»]+)»|\'([^\']+)\'', q, text)
    orig = t.split()
    toks = [norm(w).strip(".,،!؟?؛:") if not norm(w).startswith("#") else norm(w) for w in orig]
    # phrase pass
    ots, ntoks, i = [], [], 0
    while i < len(toks):
        hit = None
        for ph, tok in PH:
            L = len(ph)
            seg = [(x[1:] if (len(x) > 2 and x[0] in "ولب" and x[1:] == ph[k]) else x) for k, x in enumerate(toks[i:i + L])]
            if seg == ph: hit = (L, tok); break
        if hit and not (hit[1] == "@cdone" and not in_queue):
            ntoks.append(hit[1]); ots.append(hit[1]); i += hit[0]
        elif hit and hit[1] == "@cdone":
            ntoks.append("_"); ots.append(""); i += hit[0]
        else:
            ntoks.append(toks[i]); ots.append(orig[i]); i += 1
    toks, orig = ntoks, ots
    # find triggers
    ev = []  # (idx, op)
    prev_op = None
    open_text, saw_conj = False, False
    for i, w in enumerate(toks):
        if w.startswith("qq"): open_text = False
        elif open_text and (w in CONNECT or w == "و" or (w.startswith("و") and len(w) > 1)): saw_conj = True
        op = w if w in {k for k in PHRASES} else None
        if op is None and w == "نص" and i + 1 < len(toks) and toks[i + 1].startswith("qq"): op = "@text"
        if op is None: op = trig_of(w)
        if op is None: continue
        if open_text and not saw_conj and prev_op in ("@text", "@poster") and op not in ("@text",) and not w.startswith("@"): continue
        if op in STRONG_ONLY_NOT_IN_TEXT and prev_op in ("@text", "@poster", "@crop", "@blank", "@border") and w.lstrip("وال") in ("حجم", "مقاس"): continue
        if op == "@text" and prev_op in ("@text", "@poster"):
            if prev_op == "@text" and all(toks[j] in FILLERS or toks[j] in ("@text",) for j in range(ev[-1][0] + 1, i)): continue
            if prev_op == "@poster": continue
        if op == "@circle" and prev_op == "@crop": ev.append((i, op)); prev_op = op; continue
        ev.append((i, op)); prev_op = op
        open_text = op in ("@text", "@poster") and not (i + 1 < len(toks) and toks[i + 1].startswith("qq")); saw_conj = False
    cmds, notes = [], []
    if not ev:
        # loose cases
        if "رمادي" in toks: return [("/gray", "خليتها رمادي (ابيض واسود)")], []
        return [], notes
    for k, (i, op) in enumerate(ev):
        j = ev[k + 1][0] if k + 1 < len(ev) else len(toks)
        # stop at connectors for arg scan
        seg = toks[i + 1:j]; oseg = orig[i + 1:j]
        for c, w in enumerate(seg):
            if w in CONNECT and op not in ("@text", "@poster"): seg = seg[:c]; oseg = oseg[:c]; break
        if op == "@resize":
            pj = ev[k - 1][0] + 1 if k else 0
            seg = toks[pj:i] + seg; oseg = orig[pj:i] + oseg
        r = build(op, seg, oseg, quotes, toks, i, in_queue)
        if r and not (cmds and cmds[-1][0] == r[0] and op in ("@flip", "@gray", "@sepia", "@invert", "@sharpen")): cmds.append(r)
    return cmds, notes

def build(op, seg, oseg, quotes, alltoks, idx, in_queue):
    n, pct = first_num(seg)
    cols = find_color(seg)
    pos = next((posof(w) for w in seg if posof(w)), None)
    L = lambda cmd, d: (cmd if isinstance(cmd, str) else shlex.join(cmd), d)
    if op == "@help": return L("/help", "هبعتلك الشرح")
    if op == "@undo": return L("/undo", "رجعت خطوة")
    if op == "@reset": return L("/reset", "رجعت الصورة الأصلية")
    if op == "@file": return L("/file", "هبعتها كملف بجودة كاملة")
    if op == "@jpg": return L("/jpg", "هبعتها JPG")
    if op == "@gray": return L("/gray", "ابيض واسود")
    if op == "@sepia": return L("/sepia", "لون قديم (سيبيا)")
    if op == "@invert": return L("/invert", "عكست الألوان")
    if op == "@flip": return L("/flip", "قلبتها زي المراية")
    if op == "@flipv": return L("/flipv", "قلبتها فوق تحت")
    if op == "@circle": return L("/circle", "قصيتها دايرة")
    if op == "@sharpen": return L("/sharpen", "وضّحتها")
    if op == "@collage":
        return L("/collage_start", "بدأت كولاج، ابعت الصور وبعدين قولي خلاص")
    if op == "@cdone":
        return L(["/collage_done"] + ([fmt(n)] if n else []), "جمعت الصور في كولاج")
    if op == "@blur": return L(["/blur", fmt(n if n else 5)], f"عملت بلر {fmt(n if n else 5)}")
    if op == "@round": return L(["/round", fmt(n if n else 40)], "حواف مدوّرة")
    if op == "@contrast": return L(["/contrast", fmt((1 + n / 100) if (n and pct) else (n if n and n <= 5 else 1.4))], "زوّدت الكونتراست")
    if op == "@color": return L(["/color", fmt((1 + n / 100) if (n and pct) else (n if n and n <= 5 else 1.4))], "زوّدت تشبع الألوان")
    if op == "@dark": return L(["/dark", fmt((n / 100) if (n and pct) else (n if n and n <= 1 else 0.4))], "غمّقتها بطبقة تعتيم")
    def lvl(sign):
        if n and pct: return 1 + sign * n / 100
        if n and n <= 5: return n
        return 1.3 if sign > 0 else 0.7
    if op == "@bright": return L(["/bright", fmt(lvl(1))], "فتحت الإضاءة")
    if op == "@darker": return L(["/bright", fmt(lvl(-1))], "قللت الإضاءة")
    if op == "@fade": return L(["/fade", fmt(n / 100 if (n and pct) else 0.5)], "عملتها شفافة/باهتة")
    if op == "@border":
        px = n if n else 20
        return L(["/border", fmt(px), cols[0] if cols else "white"], f"إطار {fmt(px)} بكسل لونه {ar(cols[0] if cols else 'white')}")
    if op == "@rotate":
        a = 90
        if "شمال" in seg or "يسار" in seg or "عكس" in seg: a = 270
        if n: a = n
        if any(w in seg for w in ("مقلوبه", "مقلوب", "راسا")): a = 180
        return L(["/rotate", fmt(a)], f"لفّيتها {fmt(a)} درجة")
    if op == "@crop":
        m = re.search(r"(\d+)[:/](\d+)", " ".join(seg))
        s = set(seg)
        d = re.search(r"(\d+)\s*[x*×]\s*(\d+)", " ".join(seg))
        if d: return L(["/cover", f"{d[1]}x{d[2]}"], f"قصيتها مقاس {d[1]}x{d[2]}")
        if m: r = f"{m[1]}:{m[2]}"
        elif s & set(N("ستوري ريلز طولي تيك توك")): r = "9:16"
        elif s & set(N("يوتيوب لاندسكيب عرضي")): r = "16:9"
        elif s & set(N("مربع انستجرام مربعه")): r = "1:1"
        else: r = "1:1"
        return L(["/crop", r], f"قصيتها نسبة {r}")
    if op == "@resize":
        s = " ".join(seg)
        d = re.search(r"(\d+)\s*(?:x|\*|×|في|ف)\s*(\d+)", s)
        if d: return L(["/resize", f"{d[1]}x{d[2]}"], f"غيرت المقاس لـ {d[1]}x{d[2]}")
        ss = set(seg)
        if ss & set(N("نص النص نصف")) : return L(["/scale", "0.5"], "صغّرتها للنص")
        if ss & set(N("ضعف الضعف")): return L(["/scale", "2"], "كبّرتها للضعف")
        if ss & set(N("ربع")): return L(["/scale", "0.25"], "صغّرتها للربع")
        if n and pct: return L(["/scale", fmt(n / 100)], f"غيرت الحجم لـ {fmt(n)}٪")
        if n and ss & set(N("طول بطول ارتفاع بارتفاع")) and not ss & set(N("عرض بعرض")): return L(["/height", fmt(n)], f"الارتفاع {fmt(n)}")
        if n: return L(["/width", fmt(n)], f"العرض {fmt(n)} (والارتفاع بالنسبة)")
        small = any(trig_of(w) == "@resize" for w in [alltoks[idx]]) and alltoks[idx].startswith(("صغر", "وصغر"))
        return L(["/scale", "0.5" if small else "1.5"], "صغّرتها للنص" if small else "كبّرتها 1.5 مرة")
    if op == "@blank":
        s = " ".join(seg); d = re.search(r"(\d+)\s*(?:x|\*|×|في|ف)\s*(\d+)", s)
        size = f"{d[1]}x{d[2]}" if d else "1080x1080"
        c = cols[0] if cols else "white"
        return L(["/blank", size, c], f"عملت صورة فاضية {size} لونها {ar(c)}")
    if op == "@poster":
        qs = [quotes[int(w[2:])] for w in seg if re.fullmatch(r"qq\d+", w)]
        on_img = any(w in ("الصوره", "دي", "ده") for w in seg) and any(w in ("علي", "ب", "بالصوره", "للصوره") for w in seg) or "بالصوره" in seg
        if not qs:  # unquoted: words after عنوان/عنوانه
            words = [o for w, o in zip(seg, oseg) if w not in FILLERS and w not in COLORS and not re.fullmatch(r"#?[0-9a-f]{6}", w) and w not in ("عنوان", "عنوانه", "عنوانها", "اسمه", "بعنوان")]
            if words: qs = [" ".join(words)]
        if not qs: return None
        title, sub = qs[0], (qs[1] if len(qs) > 1 else "")
        if on_img: return L(["/posterimg", title, sub], f"عملت بوستر على الصورة بعنوان: {title}")
        cmd = ["/poster", title, sub] + (cols[:2] if len(cols) >= 2 else [])
        return L(cmd, f"عملت بوستر بعنوان: {title}")
    if op == "@text":
        content, i0 = None, 0
        qq = [w for w in seg if re.fullmatch(r"qq\d+", w)]
        if qq: content = quotes[int(qq[0][2:])]
        else:
            words, started = [], False
            for w, o in zip(seg, oseg):
                if not started and (w in FILLERS or posof(w) or w in COLORS or w.startswith("ب") and w[1:] in COLORS or w in ("بلون", "لون", "حجم", "خط", "بخط")): continue
                if w in ("بلون", "لون", "حجم", "خط", "بخط", "بحجم") or posof(w) or w in CONNECT: break
                if w.startswith("ب") and w[1:] in COLORS and started: break
                started = True; words.append(o)
            while words and norm(words[-1]) in ("في", "ف", "علي", "ب", "ل", "و"): words.pop()
            content = " ".join(words) if words else None
        if not content: return None
        size = None
        for k, w in enumerate(seg):
            if w in ("حجم", "بحجم", "خط", "بخط") and k + 1 < len(seg):
                nn, _ = first_num([seg[k + 1]])
                if nn: size = fmt(nn)
        if size is None:
            if any(w in ("كبير", "كبيره", "ضخم", "كبيرا") for w in seg): size = "x1.5"
            elif any(w in ("صغير", "صغيره") for w in seg): size = "x0.5"
        # colour: ignore colour words that are part of the text itself
        tc = [c for w, c in ((w, COLORS.get(w[1:] if w.startswith("ب") and w[1:] in COLORS else w)) for w in seg) if c]
        if not qq and content:
            tc = [COLORS[w[1:] if w.startswith("ب") and w[1:] in COLORS else w] for w in seg
                  if (w[1:] if w.startswith("ب") else w) in COLORS and w not in [norm(x) for x in content.split()]]
        c = tc[0] if tc else "white"
        p = pos or "bottom"
        cmd = ["/text", content, p] + ([size] if size else ["x1"]) + [c]
        return L(cmd, f"كتبت «{content}» {dict(top='فوق', mid='في النص', bottom='تحت')[p]} بلون {ar(c)}")
    return None
