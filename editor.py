"""Pure-code image editing. No AI, no external services."""
import io, os, re
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps, ImageChops

FONTS = os.path.dirname(os.path.abspath(__file__))  # fonts sit next to the code
FONT_FILES = {"kufi": "NotoKufiArabic-Bold.ttf", "naskh": "NotoNaskhArabic-Bold.ttf", "sans": "DejaVuSans-Bold.ttf"}
COLORS = {"ابيض": "white", "اسود": "black", "احمر": "red", "ازرق": "blue", "اخضر": "green", "اصفر": "yellow",
          "برتقالي": "orange", "بنفسجي": "purple", "وردي": "pink", "رمادي": "gray", "ذهبي": "gold"}

def color(c):
    c = (c or "white").strip()
    c = COLORS.get(c, c)
    if re.fullmatch(r"[0-9a-fA-F]{6}", c): c = "#" + c
    return c

def font(size, name="kufi"):
    p = os.path.join(FONTS, FONT_FILES.get(name, FONT_FILES["kufi"]))
    if not os.path.exists(p): p = os.path.join(FONTS, FONT_FILES["sans"])  # fallback if a download failed
    return ImageFont.truetype(p, int(size), layout_engine=ImageFont.Layout.RAQM)

def load(b): return ImageOps.exif_transpose(Image.open(io.BytesIO(b))).convert("RGBA")
def save(im, fmt="PNG"):
    o = io.BytesIO()
    if fmt == "JPEG": im = im.convert("RGB")
    im.save(o, fmt, **({"quality": 92} if fmt == "JPEG" else {})); return o.getvalue()

def resize(im, w=None, h=None):
    if w and not h: h = round(im.height * w / im.width)
    if h and not w: w = round(im.width * h / im.height)
    return im.resize((int(w), int(h)), Image.LANCZOS)

def crop_ratio(im, rw, rh):
    t = rw / rh
    if im.width / im.height > t:
        nw = round(im.height * t); x = (im.width - nw) // 2; return im.crop((x, 0, x + nw, im.height))
    nh = round(im.width / t); y = (im.height - nh) // 2; return im.crop((0, y, im.width, y + nh))

def fit_cover(im, w, h): return resize(crop_ratio(im, w, h), w, h)

def circle(im):
    s = min(im.size); im = crop_ratio(im, 1, 1); im = resize(im, s, s)
    m = Image.new("L", (s, s), 0); ImageDraw.Draw(m).ellipse((0, 0, s - 1, s - 1), fill=255)
    im.putalpha(m); return im

def sepia(im):
    g = ImageOps.grayscale(im.convert("RGB")); return ImageOps.colorize(g, "#2b1a0a", "#f2dfb8", mid="#9a7b4f").convert("RGBA")

def tint_dark(im, amount=0.4):
    ov = Image.new("RGBA", im.size, (0, 0, 0, int(255 * amount))); return Image.alpha_composite(im, ov)

def border(im, px=20, c="white"):
    return ImageOps.expand(im.convert("RGB"), int(px), fill=color(c)).convert("RGBA")

def rounded(im, r=40):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, fill=255)
    im = im.copy(); im.putalpha(m); return im

def watermark_alpha(im, a):  # fade
    im = im.copy(); al = im.getchannel("A").point(lambda v: int(v * a)); im.putalpha(al); return im

POS = {"فوق": "top", "نص": "mid", "تحت": "bottom", "top": "top", "mid": "mid", "bottom": "bottom", "center": "mid"}

def add_text(im, text, pos="bottom", size=None, c="white", stroke="black", name="kufi", align="center"):
    """Text with outline. Arabic shaping + RTL handled by raqm."""
    im = im.copy(); d = ImageDraw.Draw(im)
    size = size or max(24, im.width // 10)
    pos = POS.get(pos, pos)
    import re as _re
    has_lat = bool(_re.search(r"[A-Za-z]", text))
    if name == "kufi" and (has_lat or not _re.search(r"[\u0600-\u06FF]", text)): name = "sans"  # Kufi has no Latin glyphs
    f = font(size, name)
    maxw = int(im.width * 0.9)
    # wrap by words
    lines = []
    for para in text.split("\\n") if "\\n" in text else text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= maxw or not cur: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
    lh = int(size * 1.35); total = lh * len(lines)
    y0 = {"top": int(im.height * 0.05), "mid": (im.height - total) // 2, "bottom": im.height - total - int(im.height * 0.05)}.get(pos, 0)
    sw = max(2, size // 14)
    for i, ln in enumerate(lines):
        w = d.textlength(ln, font=f)
        x = (im.width - w) / 2
        d.text((x, y0 + i * lh), ln, font=f, fill=color(c), stroke_width=sw, stroke_fill=color(stroke))
    return im

def collage(ims, cols=None, size=1080, gap=10, bg="white"):
    n = len(ims); cols = cols or (1 if n == 1 else 2 if n <= 4 else 3)
    rows = -(-n // cols); cell = (size - gap * (cols + 1)) // cols
    out = Image.new("RGBA", (size, rows * cell + gap * (rows + 1)), color(bg))
    for i, im in enumerate(ims):
        r, c_ = divmod(i, cols)
        t = fit_cover(im, cell, cell); out.paste(t, (gap + c_ * (cell + gap), gap + r * (cell + gap)), t)
    return out

def gradient(w, h, c1, c2, vertical=True):
    a = Image.new("RGB", (1, 2), color(c1)); a.putpixel((0, 1), ImageColor_get(c2))
    g = a.resize((1, h) if vertical else (w, 1), Image.BILINEAR)
    # build proper gradient
    base = Image.new("RGB", (w, h)); p1, p2 = ImageColor_get(c1), ImageColor_get(c2)
    line = Image.new("RGB", (1, h) if vertical else (w, 1))
    n = h if vertical else w
    for i in range(n):
        t = i / max(1, n - 1); px = tuple(round(p1[k] + (p2[k] - p1[k]) * t) for k in range(3))
        line.putpixel((0, i) if vertical else (i, 0), px)
    return line.resize((w, h)).convert("RGBA")

def ImageColor_get(c):
    from PIL import ImageColor; return ImageColor.getrgb(color(c))

def poster(title, subtitle="", bg1="#1b2a49", bg2="#6a3093", size=(1080, 1350), c="white", name="kufi", im=None):
    w, h = size
    base = gradient(w, h, bg1, bg2) if im is None else tint_dark(fit_cover(im, w, h), 0.45)
    base = add_text(base, title, "mid", size=w // 8, c=c, stroke="black" if im else bg1, name=name)
    if subtitle: base = add_text(base, subtitle, "bottom", size=w // 18, c=c, stroke="black" if im else bg1, name=name)
    return base

def apply(im, op, args):
    """Run one op. args: list of strings. Returns new image."""
    f = lambda i, d=None: float(args[i]) if len(args) > i else d
    if op == "resize":
        m = re.fullmatch(r"(\d+)[xX*](\d+)", args[0]) if args else None
        if m: return resize(im, int(m[1]), int(m[2]))
        return resize(im, w=int(f(0)))
    if op == "width": return resize(im, w=int(f(0)))
    if op == "height": return resize(im, h=int(f(0)))
    if op == "scale": return resize(im, int(im.width * f(0, 1)), int(im.height * f(0, 1)))
    if op == "crop":
        m = re.fullmatch(r"(\d+):(\d+)", args[0]) if args else None
        if m: return crop_ratio(im, int(m[1]), int(m[2]))
        if len(args) == 4: return im.crop(tuple(int(float(a)) for a in args))
        raise ValueError("crop 1:1  او  crop x1 y1 x2 y2")
    if op == "cover":
        m = re.fullmatch(r"(\d+)[xX*](\d+)", args[0]); return fit_cover(im, int(m[1]), int(m[2]))
    if op == "rotate": return im.rotate(-f(0, 90), expand=True)
    if op == "flip": return ImageOps.mirror(im)
    if op == "flipv": return ImageOps.flip(im)
    if op == "gray": return ImageOps.grayscale(im.convert("RGB")).convert("RGBA")
    if op == "sepia": return sepia(im)
    if op == "invert": return ImageOps.invert(im.convert("RGB")).convert("RGBA")
    if op == "blur": return im.filter(ImageFilter.GaussianBlur(f(0, 5)))
    if op == "sharpen": return im.filter(ImageFilter.UnsharpMask(2, 150, 3))
    if op == "bright": return ImageEnhance.Brightness(im).enhance(f(0, 1.3))
    if op == "contrast": return ImageEnhance.Contrast(im).enhance(f(0, 1.3))
    if op == "color": return ImageEnhance.Color(im).enhance(f(0, 1.3))
    if op == "dark": return tint_dark(im, f(0, 0.4))
    if op == "border": return border(im, f(0, 20), args[1] if len(args) > 1 else "white")
    if op == "round": return rounded(im, int(f(0, 40)))
    if op == "circle": return circle(im)
    if op == "fade": return watermark_alpha(im, f(0, 0.5))
    if op == "bg":  # put transparent image on solid colour
        b = Image.new("RGBA", im.size, color(args[0] if args else "white")); return Image.alpha_composite(b, im)
    if op == "text":
        sz = None
        if len(args) > 2:
            sz = int(im.width / 10 * float(args[2][1:])) if args[2].startswith("x") else int(float(args[2]))
        return add_text(im, args[0], *(args[1:2] or ["bottom"]), size=sz, c=args[3] if len(args) > 3 else "white")
    raise ValueError("امر مش معروف: " + op)
