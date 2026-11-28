"""Personal Telegram image-editing bot. Long polling, no AI, no paid services.
Env: BOT_TOKEN (required), OWNER_ID (Telegram numeric user id allowed to use it)."""
import io, os, re, shlex, logging
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, ContextTypes, filters
import editor, nlu

OWNER_ID = int(os.environ.get("OWNER_ID", "0"))  # 0 = nobody allowed until set; send /start to see your id
logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
HELP = """البوت بيعدّل الصور بالكود (من غير أي AI خارجي).

ابعت صورة، وبعدين ابعت أوامر (تقدر تكتب كذا أمر، كل أمر في سطر). أو ابعت الصورة وفي الكابشن الأوامر.

/resize 800x600  |  /width 800  |  /height 600  |  /scale 0.5
/crop 1:1  |  /crop x1 y1 x2 y2  |  /cover 1080x1350
/rotate 90  |  /flip  |  /flipv
/gray  /sepia  /invert  /sharpen  /blur 5
/bright 1.3  /contrast 1.3  /color 1.3  /dark 0.4
/border 20 white  |  /round 40  |  /circle  |  /fade 0.5  |  /bg white
/text "الكلام" bottom 80 white   (الأماكن: top / mid / bottom)
/poster "العنوان" "سطر تحت" #1b2a49 #6a3093   (خلفية متدرجة، أو على الصورة لو فيه صورة: /posterimg "العنوان" "سطر")
/blank 1080x1350 #111111   (صورة فاضية بلون)
/collage_start ثم ابعت الصور ثم /collage_done 2
/undo  /reset  /file (يبعت الأصلي بدون ضغط)  /jpg
مثال:
/cover 1080x1350
/dark 0.3
/text "خصم ٥٠٪" mid 140 yellow"""

def st(ctx):
    d = ctx.user_data
    d.setdefault("hist", []); d.setdefault("queue", None); d.setdefault("cur", None); return d

async def guard(update: Update):
    if not update.effective_user or update.effective_user.id != OWNER_ID:
        return False
    return True

async def send(update, d, as_file=False, fmt="PNG"):
    im = d["cur"]
    data = editor.save(im, fmt)
    bio = io.BytesIO(data); bio.name = "edit." + ("jpg" if fmt == "JPEG" else "png")
    if as_file: await update.message.reply_document(bio)
    else:
        if len(data) > 9_000_000: data = editor.save(im, "JPEG"); bio = io.BytesIO(data)
        await update.message.reply_photo(bio)

def push(d, im):
    if d["cur"] is not None: d["hist"] = (d["hist"] + [d["cur"]])[-15:]
    d["cur"] = im

async def run_lines(update, d, text):
    n = 0
    lines = []
    for ln in text.strip().splitlines():  # several /commands on one line are allowed
        lines += [p.strip() for p in re.split(r"\s+(?=/[A-Za-z_]+(?:\s|$))", ln.strip()) if p.strip()]
    d["sent_special"] = False
    for line in lines:
        line = line.strip()
        if not line.startswith("/"): continue
        parts = shlex.split(line.replace("“", '"').replace("”", '"'))
        op = parts[0][1:].split("@")[0].lower(); args = parts[1:]
        if op in ("start", "help"): await update.message.reply_text(HELP); continue
        if op in ("collage_start", "collage_done", "undo", "reset", "file", "jpg"):
            await special(update, d, op, args); d["sent_special"] = True; continue
        if op == "blank":
            w, h = (args[0].lower().split("x")); push(d, editor.Image.new("RGBA", (int(w), int(h)), editor.color(args[1] if len(args) > 1 else "white"))); n += 1; continue
        if op in ("poster", "posterimg"):
            im = d["cur"] if op == "posterimg" else None
            if op == "posterimg" and im is None: raise ValueError("ابعت صورة الأول")
            kw = {}
            if op == "poster" and len(args) > 3: kw = dict(bg1=args[2], bg2=args[3])
            push(d, editor.poster(args[0], args[1] if len(args) > 1 else "", im=im, **kw)); n += 1; continue
        if d["cur"] is None: raise ValueError("ابعت صورة الأول")
        push(d, editor.apply(d["cur"], op, args)); n += 1
    return 0 if d.get("sent_special") else n

async def special(update, d, op, args):
    if op == "collage_start": d["queue"] = []; await update.message.reply_text("تمام، ابعت الصور وبعدين /collage_done (ممكن تكتب عدد الأعمدة: /collage_done 3)"); return
    if op == "collage_done":
        q = d["queue"] or []
        if not q: await update.message.reply_text("مفيش صور في الطابور."); return
        push(d, editor.collage(q, int(args[0]) if args else None)); d["queue"] = None; await send(update, d); return
    if op == "undo":
        if d["hist"]: d["cur"] = d["hist"].pop(); await send(update, d)
        else: await update.message.reply_text("مفيش حاجة أرجع فيها.")
        return
    if op == "reset":
        if d["hist"]: d["cur"] = d["hist"][0]; d["hist"] = []; await send(update, d)
        return
    if d["cur"] is None: await update.message.reply_text("ابعت صورة الأول."); return
    await send(update, d, as_file=(op == "file"), fmt="JPEG" if op == "jpg" else "PNG")

UNDERSTAND_FAIL = """مافهمتش المطلوب بالظبط 😅
جرب تكتبه كده مثلا:
• خليها ابيض واسود وقصها مربع
• اكتب "خصم ٥٠٪" في النص بلون اصفر
• كبرها لـ ١٠٨٠ وحط اطار احمر
أو اكتب /help يطلعلك كل الاوامر."""

async def run_text(update, d, text):
    """Slash lines -> exact commands; otherwise plain Egyptian Arabic through the rule-based parser."""
    if text.strip().startswith("/"):
        return await run_lines(update, d, text)
    cmds, _ = nlu.parse(text, in_queue=d["queue"] is not None)
    if not cmds:
        await update.message.reply_text(UNDERSTAND_FAIL); return 0
    await update.message.reply_text("فهمت:\n" + "\n".join("• " + desc for _, desc in cmds))
    return await run_lines(update, d, "\n".join(c for c, _ in cmds))

async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if (update.message.text or "").startswith("/start") and update.effective_user:
        uid = update.effective_user.id
        await update.message.reply_text(f"your Telegram user id: {uid}" + ("" if uid == OWNER_ID else "\nset OWNER_ID to this number to allow yourself.")
            + ("\n\n" + HELP if uid == OWNER_ID else "")); return
    if not await guard(update): return
    d = st(ctx)
    try:
        n = await run_text(update, d, update.message.text or update.message.caption or "")
        if n: await send(update, d)
    except Exception as e:
        await update.message.reply_text(f"مشكلة: {e}\nاكتب /help")

async def on_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await guard(update): return
    d = st(ctx); m = update.message
    f = await (m.photo[-1] if m.photo else m.document).get_file()
    im = editor.load(bytes(await f.download_as_bytearray()))
    if d["queue"] is not None:
        d["queue"].append(im); await m.reply_text(f"اتضافت ({len(d['queue'])})"); return
    d["hist"] = []; d["cur"] = im
    try:
        if m.caption:
            n = await run_text(update, d, m.caption)
            if n: await send(update, d); return
        await m.reply_text(f"استلمت الصورة ({im.width}x{im.height}). ابعت الأوامر. /help")
    except Exception as e:
        await m.reply_text(f"مشكلة: {e}")

def main():
    app = ApplicationBuilder().token(os.environ["BOT_TOKEN"]).build()
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, on_photo))
    app.add_handler(MessageHandler(filters.TEXT, on_text))  # commands included, parsed ourselves
    url = os.environ.get("WEBHOOK_URL")  # e.g. on Render: set to https://<service>.onrender.com
    if url:
        app.run_webhook(listen="0.0.0.0", port=int(os.environ.get("PORT", "10000")), url_path=os.environ["BOT_TOKEN"], webhook_url=f"{url}/{os.environ['BOT_TOKEN']}")
    else:
        app.run_polling()

if __name__ == "__main__": main()
