"""
QuizBot — Excel dan quiz test boti
Standart format: # | Bo'lim | Savol | A | B | C | D | To'g'ri(A/B/C/D) | Tushuntirish
"""

import os, json, random, asyncio, logging
from datetime import datetime
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)
from db import Database
from excel_parser import parse_excel

logging.basicConfig(
    format="%(asctime)s — %(name)s — %(levelname)s — %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ── Conversation states ──────────────────────────────────────────────────────
(
    ST_IDLE, ST_UPLOAD, ST_SELECT_TOPIC, ST_SELECT_COUNT,
    ST_SELECT_TIME, ST_QUIZ
) = range(6)

db: Database = None


# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def build_menu(rows: list[list[tuple]]) -> InlineKeyboardMarkup:
    """rows = [ [(text, callback_data), ...], ... ]"""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(t, callback_data=d) for t, d in row]
        for row in rows
    ])


def pct_bar(pct: int, width: int = 10) -> str:
    filled = round(pct / 100 * width)
    return "█" * filled + "░" * (width - filled)


def medal(pct: int) -> str:
    if pct >= 90: return "🏆"
    if pct >= 75: return "🥇"
    if pct >= 55: return "🥈"
    if pct >= 40: return "🥉"
    return "📚"


# ══════════════════════════════════════════════════════════════════════════════
#  /start
# ══════════════════════════════════════════════════════════════════════════════

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await db.upsert_user(user.id, user.first_name, user.username)

    text = (
        f"👋 Salom, <b>{user.first_name}</b>!\n\n"
        "🤖 <b>QuizBot</b> — Excel fayldan avtomatik test yasaydigan bot.\n\n"
        "📋 <b>Standart format:</b>\n"
        "<code># | Bo'lim | Savol | A | B | C | D | To'g'ri | Tushuntirish</code>\n\n"
        "📁 Excel yuklab bering yoki tayyor to'plamdan foydalaning."
    )
    kb = build_menu([
        [("📁 Excel yuklash", "upload"), ("📚 Mening to'plamlarim", "my_packs")],
        [("🏆 Reyting", "leaderboard"), ("📊 Statistikam", "my_stats")],
        [("ℹ️ Yordam", "help")],
    ])
    await update.message.reply_text(text, reply_markup=kb, parse_mode="HTML")
    return ST_IDLE


# ══════════════════════════════════════════════════════════════════════════════
#  UPLOAD FLOW
# ══════════════════════════════════════════════════════════════════════════════

async def cb_upload(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await q.message.reply_text(
        "📎 <b>Excel faylni yuboring</b>\n\n"
        "Format: <code>.xlsx</code>\n"
        "Ustunlar: <code># | Bo'lim | Savol | A | B | C | D | To'g'ri | Tushuntirish</code>\n\n"
        "❓ Namuna faylni /sample buyrug'i orqali yuklab oling.",
        parse_mode="HTML"
    )
    return ST_UPLOAD


async def handle_document(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    doc = update.message.document
    if not doc.file_name.endswith((".xlsx", ".xls")):
        await update.message.reply_text("❌ Faqat <b>.xlsx</b> fayl qabul qilinadi.", parse_mode="HTML")
        return ST_UPLOAD

    msg = await update.message.reply_text("⏳ Fayl o'qilmoqda...")
    file = await doc.get_file()
    path = f"/tmp/{update.effective_user.id}_{doc.file_name}"
    await file.download_to_drive(path)

    try:
        pack_name = doc.file_name.replace(".xlsx", "").replace(".xls", "")
        questions = parse_excel(path)
        if not questions:
            await msg.edit_text("❌ Savollar topilmadi. Formatni tekshiring.")
            return ST_UPLOAD

        pack_id = await db.save_pack(
            user_id=update.effective_user.id,
            name=pack_name,
            questions=questions
        )
        topics = sorted(set(q["topic"] for q in questions))

        await msg.edit_text(
            f"✅ <b>{pack_name}</b> yuklandi!\n\n"
            f"📊 Jami: <b>{len(questions)}</b> ta savol\n"
            f"📂 Mavzular: <b>{len(topics)}</b> ta\n\n"
            f"Hozir test boshlaysizmi?",
            parse_mode="HTML",
            reply_markup=build_menu([
                [("▶️ Test boshlash", f"start_pack:{pack_id}"), ("📋 Mavzular", f"topics:{pack_id}")],
                [("🏠 Bosh sahifa", "home")],
            ])
        )
    except Exception as e:
        logger.error(f"Parse error: {e}")
        await msg.edit_text(f"❌ Xato: {e}\n\nFormatni tekshiring.")
    finally:
        try: os.remove(path)
        except: pass

    return ST_IDLE


# ══════════════════════════════════════════════════════════════════════════════
#  PACK LIST
# ══════════════════════════════════════════════════════════════════════════════

async def cb_my_packs(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = update.effective_user.id
    packs = await db.get_user_packs(uid)

    if not packs:
        await q.message.edit_text(
            "📭 Sizda hali to'plam yo'q.\n\nExcel yuklang!",
            reply_markup=build_menu([[("📁 Yuklash", "upload"), ("🏠 Bosh", "home")]])
        )
        return ST_IDLE

    rows = []
    for p in packs:
        rows.append([(f"📚 {p['name']} ({p['q_count']} savol)", f"start_pack:{p['id']}")])
    rows.append([("🏠 Bosh sahifa", "home")])

    await q.message.edit_text(
        "📚 <b>Sizning to'plamlaringiz:</b>",
        reply_markup=build_menu(rows),
        parse_mode="HTML"
    )
    return ST_IDLE


# ══════════════════════════════════════════════════════════════════════════════
#  TOPIC SELECT
# ══════════════════════════════════════════════════════════════════════════════

async def cb_topics(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    pack_id = int(q.data.split(":")[1])
    pack = await db.get_pack(pack_id)
    questions = json.loads(pack["questions_json"])
    topics = sorted(set(qq["topic"] for qq in questions))
    ctx.user_data["pack_id"] = pack_id

    rows = [[("🔀 Barcha mavzular", f"topic:{pack_id}:ALL")]]
    for t in topics:
        cnt = sum(1 for qq in questions if qq["topic"] == t)
        rows.append([(f"📂 {t}  ({cnt})", f"topic:{pack_id}:{t}")])
    rows.append([("🔙 Orqaga", f"start_pack:{pack_id}")])

    await q.message.edit_text(
        f"📂 <b>Mavzu tanlang:</b>\n<i>{pack['name']}</i>",
        reply_markup=build_menu(rows),
        parse_mode="HTML"
    )
    return ST_SELECT_TOPIC


async def cb_start_pack(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    pack_id = int(q.data.split(":")[1])
    pack = await db.get_pack(pack_id)
    questions = json.loads(pack["questions_json"])
    topics = sorted(set(qq["topic"] for qq in questions))
    ctx.user_data["pack_id"] = pack_id

    rows = [[("🔀 Barcha mavzular", f"topic:{pack_id}:ALL")]]
    for t in topics:
        cnt = sum(1 for qq in questions if qq["topic"] == t)
        rows.append([(f"📂 {t}  ({cnt})", f"topic:{pack_id}:{t}")])
    rows.append([("🏠 Bosh sahifa", "home")])

    await q.message.edit_text(
        f"📚 <b>{pack['name']}</b>\n\n"
        f"📊 Jami: {len(questions)} ta savol | {len(topics)} ta mavzu\n\n"
        f"Mavzu tanlang:",
        reply_markup=build_menu(rows),
        parse_mode="HTML"
    )
    return ST_SELECT_TOPIC


async def cb_topic(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    _, pack_id_str, *topic_parts = q.data.split(":")
    pack_id = int(pack_id_str)
    topic = ":".join(topic_parts)
    ctx.user_data["pack_id"] = pack_id
    ctx.user_data["topic"] = topic

    pack = await db.get_pack(pack_id)
    questions = json.loads(pack["questions_json"])
    if topic == "ALL":
        filtered = questions
    else:
        filtered = [qq for qq in questions if qq["topic"] == topic]

    max_q = min(len(filtered), 50)
    ctx.user_data["available_count"] = len(filtered)

    # Count options
    counts = []
    for n in [5, 10, 15, 20, 30]:
        if n <= max_q:
            counts.append(n)
    if max_q not in counts:
        counts.append(max_q)
    counts.sort()

    rows = []
    row = []
    for n in counts:
        row.append((f"{n} ta", f"count:{n}"))
        if len(row) == 3:
            rows.append(row); row = []
    if row: rows.append(row)
    rows.append([("🔙 Orqaga", f"topics:{pack_id}")])

    topic_label = "Barcha mavzular" if topic == "ALL" else topic
    await q.message.edit_text(
        f"🎯 <b>{topic_label}</b>\n"
        f"Mavjud: {len(filtered)} ta savol\n\n"
        f"📝 <b>Nechta savol ishlaysiz?</b>",
        reply_markup=build_menu(rows),
        parse_mode="HTML"
    )
    return ST_SELECT_COUNT


async def cb_count(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    count = int(q.data.split(":")[1])
    ctx.user_data["q_count"] = count

    rows = [
        [("⚡ Cheksiz", "time:0"), ("⏱ 15 sek", "time:15"), ("⏱ 30 sek", "time:30")],
        [("⏱ 45 sek", "time:45"), ("⏱ 60 sek", "time:60"), ("⏱ 90 sek", "time:90")],
        [("🔙 Orqaga", f"topic:{ctx.user_data['pack_id']}:{ctx.user_data['topic']}")],
    ]
    await q.message.edit_text(
        f"✅ {count} ta savol tanlandi\n\n"
        f"⏱ <b>Har savol uchun vaqt chegarasi:</b>",
        reply_markup=build_menu(rows),
        parse_mode="HTML"
    )
    return ST_SELECT_TIME


# ══════════════════════════════════════════════════════════════════════════════
#  QUIZ ENGINE
# ══════════════════════════════════════════════════════════════════════════════

async def cb_time(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    time_limit = int(q.data.split(":")[1])
    ctx.user_data["time_limit"] = time_limit

    pack_id = ctx.user_data["pack_id"]
    topic = ctx.user_data["topic"]
    count = ctx.user_data["q_count"]

    pack = await db.get_pack(pack_id)
    questions = json.loads(pack["questions_json"])
    if topic == "ALL":
        pool = questions
    else:
        pool = [qq for qq in questions if qq["topic"] == topic]

    selected = random.sample(pool, min(count, len(pool)))
    # Shuffle options
    for sq in selected:
        opts = list(zip(sq["opts"], range(4)))
        random.shuffle(opts)
        correct_letter = sq["ans"]  # 0-3
        old_correct_text = sq["opts"][correct_letter]
        sq["opts"] = [o[0] for o in opts]
        sq["ans"] = sq["opts"].index(old_correct_text)

    ctx.user_data.update({
        "questions": selected,
        "q_idx": 0,
        "correct": 0,
        "wrong": 0,
        "skipped": 0,
        "pack_name": pack["name"],
        "start_time": datetime.now().isoformat(),
        "timer_job": None,
    })

    time_str = f"{time_limit} sek" if time_limit else "cheksiz"
    topic_label = "Barcha mavzular" if topic == "ALL" else topic

    await q.message.edit_text(
        f"🚀 <b>Test boshlanmoqda!</b>\n\n"
        f"📚 {pack['name']}\n"
        f"📂 {topic_label}\n"
        f"📝 {count} ta savol\n"
        f"⏱ Vaqt: {time_str}\n\n"
        f"Tayyormisiz?",
        reply_markup=build_menu([[("▶️ Boshlash!", "quiz_next")]]),
        parse_mode="HTML"
    )
    return ST_QUIZ


async def send_question(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Savol yuborish"""
    ud = ctx.user_data
    idx = ud["q_idx"]
    qs = ud["questions"]
    q_data = qs[idx]
    total = len(qs)
    time_limit = ud["time_limit"]

    # Cancel previous timer
    if ud.get("timer_job"):
        try: ud["timer_job"].schedule_removal()
        except: pass
        ud["timer_job"] = None

    opts_text = ""
    letters = ["A", "B", "C", "D"]
    kb_rows = []
    row = []
    for i, opt in enumerate(q_data["opts"]):
        opts_text += f"\n{letters[i]}) {opt}"
        row.append((f"{letters[i]}", f"ans:{i}"))
        if len(row) == 2:
            kb_rows.append(row); row = []
    if row: kb_rows.append(row)
    kb_rows.append([("⏭ O'tkazib yuborish", "ans:skip")])

    progress = f"[{idx+1}/{total}]"
    correct_so_far = ud["correct"]
    pct_now = round(correct_so_far / idx * 100) if idx > 0 else 0
    bar = pct_bar(pct_now) if idx > 0 else ""

    time_str = f"⏱ {time_limit} sek" if time_limit else "⏱ Cheksiz"

    text = (
        f"📝 <b>{progress}</b>  ✅{ud['correct']} ❌{ud['wrong']}  {time_str}\n"
        f"{'━'*28}\n\n"
        f"<b>{q_data['q']}</b>\n"
        f"{opts_text}"
    )

    if update.callback_query:
        msg = await update.callback_query.message.reply_text(
            text, reply_markup=build_menu(kb_rows), parse_mode="HTML"
        )
        ud["last_msg_id"] = msg.message_id
    else:
        msg = await update.message.reply_text(
            text, reply_markup=build_menu(kb_rows), parse_mode="HTML"
        )
        ud["last_msg_id"] = msg.message_id

    # Timer
    if time_limit:
        job = ctx.application.job_queue.run_once(
            timeout_callback,
            when=time_limit,
            chat_id=update.effective_chat.id,
            user_id=update.effective_user.id,
            data={"msg_id": msg.message_id, "q_idx": idx},
            name=f"timer_{update.effective_user.id}"
        )
        ud["timer_job"] = job


async def timeout_callback(ctx: ContextTypes.DEFAULT_TYPE):
    """Vaqt tugadi"""
    chat_id = ctx.job.chat_id
    user_id = ctx.job.user_id
    data = ctx.job.data

    # Get user data from application
    ud = ctx.application.user_data.get(user_id, {})
    if not ud or ud.get("q_idx") != data.get("q_idx"):
        return

    ud["skipped"] = ud.get("skipped", 0) + 1
    ud["wrong"] += 1
    ud["q_idx"] += 1

    q_data = ud["questions"][data["q_idx"]]
    correct_letter = ["A", "B", "C", "D"][q_data["ans"]]

    try:
        await ctx.bot.edit_message_reply_markup(
            chat_id=chat_id, message_id=data["msg_id"], reply_markup=None
        )
    except: pass

    exp_text = f"\n\n💡 <i>{q_data['exp']}</i>" if q_data.get("exp") else ""
    await ctx.bot.send_message(
        chat_id=chat_id,
        text=f"⏰ <b>Vaqt tugadi!</b>\n\nTo'g'ri javob: <b>{correct_letter}) {q_data['opts'][q_data['ans']]}</b>{exp_text}",
        parse_mode="HTML",
        reply_markup=build_menu([[("➡️ Keyingi", "quiz_next")]])
    )


async def cb_answer(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    ud = ctx.user_data

    # Cancel timer
    if ud.get("timer_job"):
        try: ud["timer_job"].schedule_removal()
        except: pass
        ud["timer_job"] = None

    idx = ud["q_idx"]
    q_data = ud["questions"][idx]
    ans_str = q.data.split(":")[1]
    letters = ["A", "B", "C", "D"]

    # Remove keyboard
    try:
        await q.message.edit_reply_markup(reply_markup=None)
    except: pass

    if ans_str == "skip":
        ud["skipped"] += 1
        ud["wrong"] += 1
        correct_letter = letters[q_data["ans"]]
        exp_text = f"\n\n💡 <i>{q_data['exp']}</i>" if q_data.get("exp") else ""
        result_text = (
            f"⏭ <b>O'tkazib yuborildi</b>\n\n"
            f"To'g'ri javob: <b>{correct_letter}) {q_data['opts'][q_data['ans']]}</b>"
            f"{exp_text}"
        )
    else:
        user_ans = int(ans_str)
        correct_ans = q_data["ans"]
        correct_letter = letters[correct_ans]
        user_letter = letters[user_ans]
        exp_text = f"\n\n💡 <i>{q_data['exp']}</i>" if q_data.get("exp") else ""

        if user_ans == correct_ans:
            ud["correct"] += 1
            result_text = (
                f"✅ <b>To'g'ri!</b>\n\n"
                f"<b>{correct_letter}) {q_data['opts'][correct_ans]}</b>"
                f"{exp_text}"
            )
        else:
            ud["wrong"] += 1
            result_text = (
                f"❌ <b>Noto'g'ri!</b>\n\n"
                f"Siz: {user_letter}) {q_data['opts'][user_ans]}\n"
                f"To'g'ri: <b>{correct_letter}) {q_data['opts'][correct_ans]}</b>"
                f"{exp_text}"
            )

    ud["q_idx"] += 1
    is_last = ud["q_idx"] >= len(ud["questions"])

    kb = build_menu([[("🏁 Natija" if is_last else "➡️ Keyingi", "quiz_next")]])
    await q.message.reply_text(result_text, reply_markup=kb, parse_mode="HTML")
    return ST_QUIZ


async def cb_quiz_next(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    ud = ctx.user_data

    if ud["q_idx"] >= len(ud["questions"]):
        return await show_result(update, ctx)

    await send_question(update, ctx)
    return ST_QUIZ


async def show_result(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ud = ctx.user_data
    total = len(ud["questions"])
    correct = ud["correct"]
    wrong = ud["wrong"]
    skipped = ud["skipped"]
    pct = round(correct / total * 100) if total else 0

    bar = pct_bar(pct, 12)
    icon = medal(pct)

    if pct >= 90: verdict = "A'lo natija! 🎉"
    elif pct >= 75: verdict = "Yaxshi natija! 👍"
    elif pct >= 55: verdict = "O'rtacha. Yana mashq qiling!"
    elif pct >= 40: verdict = "Zaif. Ko'proq takrorlash kerak."
    else: verdict = "Qiyin bo'ldi. Asoslarni qaytaring!"

    text = (
        f"{icon} <b>Test yakunlandi!</b>\n\n"
        f"📊 Natija: <b>{pct}%</b>\n"
        f"{bar}\n\n"
        f"✅ To'g'ri:   <b>{correct}</b>\n"
        f"❌ Noto'g'ri: <b>{wrong}</b>\n"
        f"⏭ O'tkazildi: <b>{skipped}</b>\n"
        f"📝 Jami:      <b>{total}</b>\n\n"
        f"<i>{verdict}</i>"
    )

    # Save to DB
    uid = update.effective_user.id
    await db.save_result(
        user_id=uid,
        pack_id=ud["pack_id"],
        topic=ud["topic"],
        total=total,
        correct=correct,
        pct=pct
    )

    pack_id = ud["pack_id"]
    topic = ud["topic"]
    kb = build_menu([
        [("🔄 Qayta urinish", f"topic:{pack_id}:{topic}"), ("📂 Mavzu", f"topics:{pack_id}")],
        [("🏆 Reyting", "leaderboard"), ("🏠 Bosh sahifa", "home")],
    ])

    await update.callback_query.message.reply_text(text, reply_markup=kb, parse_mode="HTML")
    return ST_IDLE


# ══════════════════════════════════════════════════════════════════════════════
#  STATS & LEADERBOARD
# ══════════════════════════════════════════════════════════════════════════════

async def cb_my_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = update.effective_user.id
    stats = await db.get_user_stats(uid)

    if not stats["total_sessions"]:
        text = "📊 Hali test ishlamadingiz."
    else:
        avg = stats["avg_pct"]
        bar = pct_bar(int(avg), 12)
        text = (
            f"📊 <b>Sizning statistikangiz</b>\n\n"
            f"🎯 O'rtacha: <b>{avg:.1f}%</b>\n"
            f"{bar}\n\n"
            f"📝 Jami testlar: <b>{stats['total_sessions']}</b>\n"
            f"✅ Jami to'g'ri: <b>{stats['total_correct']}</b>\n"
            f"❓ Jami savol:  <b>{stats['total_questions']}</b>\n\n"
            f"🏆 Eng yaxshi: <b>{stats['best_pct']}%</b>\n"
            f"📉 Eng past:   <b>{stats['worst_pct']}%</b>"
        )

    await q.message.edit_text(
        text,
        reply_markup=build_menu([[("🏠 Bosh sahifa", "home")]]),
        parse_mode="HTML"
    )


async def cb_leaderboard(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    rows = await db.get_leaderboard()

    if not rows:
        text = "🏆 Reyting bo'sh."
    else:
        lines = ["🏆 <b>Eng yaxshi natijalar</b>\n"]
        icons = ["🥇", "🥈", "🥉"] + ["🔹"] * 20
        for i, r in enumerate(rows[:10]):
            lines.append(
                f"{icons[i]} {r['name']} — <b>{r['avg_pct']:.0f}%</b>  "
                f"<i>({r['sessions']} test)</i>"
            )
        text = "\n".join(lines)

    await q.message.edit_text(
        text,
        reply_markup=build_menu([[("🏠 Bosh sahifa", "home")]]),
        parse_mode="HTML"
    )


# ══════════════════════════════════════════════════════════════════════════════
#  HOME / HELP
# ══════════════════════════════════════════════════════════════════════════════

async def cb_home(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    user = update.effective_user
    kb = build_menu([
        [("📁 Excel yuklash", "upload"), ("📚 Mening to'plamlarim", "my_packs")],
        [("🏆 Reyting", "leaderboard"), ("📊 Statistikam", "my_stats")],
        [("ℹ️ Yordam", "help")],
    ])
    await q.message.edit_text(
        f"🏠 <b>Bosh sahifa</b>\n\nNimani xohlaysiz, {user.first_name}?",
        reply_markup=kb,
        parse_mode="HTML"
    )
    return ST_IDLE


async def cb_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    text = (
        "ℹ️ <b>Yordam</b>\n\n"
        "<b>Excel formati:</b>\n"
        "Ustunlar tartibida:\n"
        "<code>1. #  (raqam)</code>\n"
        "<code>2. Bo'lim (mavzu nomi)</code>\n"
        "<code>3. Savol matni</code>\n"
        "<code>4. A javob</code>\n"
        "<code>5. B javob</code>\n"
        "<code>6. C javob</code>\n"
        "<code>7. D javob</code>\n"
        "<code>8. To'g'ri (A/B/C/D)</code>\n"
        "<code>9. Tushuntirish</code>\n\n"
        "📌 Birinchi qator — sarlavha (o'tkazib yuboriladi)\n"
        "📌 Bir nechta varaq bo'lishi mumkin\n"
        "📌 /sample — namuna fayl\n\n"
        "<b>Buyruqlar:</b>\n"
        "/start — bosh sahifa\n"
        "/sample — namuna Excel\n"
        "/mystats — statistika\n"
        "/top — reyting"
    )
    await q.message.edit_text(
        text,
        reply_markup=build_menu([[("🏠 Bosh sahifa", "home")]]),
        parse_mode="HTML"
    )


async def cmd_sample(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Namuna Excel yuborish"""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from io import BytesIO

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Savollar"

    headers = ["#", "Bo'lim", "Savol", "A", "B", "C", "D", "To'g'ri", "Tushuntirish"]
    header_fill = PatternFill("solid", start_color="4472C4")
    header_font = Font(bold=True, color="FFFFFF")
    for col, h in enumerate(headers, 1):
        c = ws.cell(1, col, h)
        c.font = header_font; c.fill = header_fill
        c.alignment = Alignment(horizontal="center")

    sample_rows = [
        [1, "Python asoslari", "Python qaysi yilda yaratilgan?", "1989", "1991", "1995", "2000", "B", "Guido van Rossum 1991 yilda Python 1.0 ni chiqargan."],
        [2, "Python asoslari", "list() va tuple() farqi?", "Hech qanday farq yo'q", "list o'zgaruvchan, tuple o'zgarmas", "tuple tezroq faqat", "list kattaroq", "B", "list mutable — o'zgartirish mumkin. tuple immutable — o'zgartirish mumkin emas."],
        [3, "Python asoslari", "print() funksiyasi nima qaytaradi?", "str", "None", "int", "bool", "B", "print() None qaytaradi, lekin konsolga chiqaradi."],
        [4, "OOP", "Encapsulation nima?", "Meros olish", "Ma'lumotlarni yashirish", "Polimorfizm", "Abstraksiya", "B", "Encapsulation — ma'lumotlarni private qilib, faqat metodlar orqali boshqarish."],
        [5, "OOP", "__init__ nima?", "Klass o'chirilganda chaqiriladi", "Ob'ekt yaratilganda chaqiriladi", "Static metod", "Class metodi", "B", "__init__ — Python konstruktori. ob'ekt yaratilganda avtomatik chaqiriladi."],
    ]
    for row in sample_rows:
        ws.append(row)

    widths = [4, 20, 40, 22, 22, 22, 22, 8, 45]
    for col, w in enumerate(widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = w

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    await update.message.reply_document(
        document=buf,
        filename="quiz_namuna.xlsx",
        caption=(
            "📎 <b>Namuna Excel fayli</b>\n\n"
            "Shu formatda to'ldiring va yuboring.\n"
            "Bir faylda bir nechta varaq (sheet) bo'lishi mumkin."
        ),
        parse_mode="HTML"
    )


async def cmd_mystats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    stats = await db.get_user_stats(uid)
    if not stats["total_sessions"]:
        await update.message.reply_text("📊 Hali test ishlamadingiz. /start dan boshlang.")
        return
    avg = stats["avg_pct"]
    text = (
        f"📊 <b>Statistikangiz</b>\n\n"
        f"O'rtacha: {avg:.1f}% {pct_bar(int(avg))}\n"
        f"Testlar: {stats['total_sessions']}\n"
        f"To'g'ri: {stats['total_correct']} / {stats['total_questions']}\n"
        f"Eng yaxshi: {stats['best_pct']}%"
    )
    await update.message.reply_text(text, parse_mode="HTML")


async def cmd_top(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    rows = await db.get_leaderboard()
    if not rows:
        await update.message.reply_text("🏆 Reyting bo'sh.")
        return
    lines = ["🏆 <b>Top o'yinchilar</b>\n"]
    icons = ["🥇","🥈","🥉"] + ["🔹"]*10
    for i, r in enumerate(rows[:10]):
        lines.append(f"{icons[i]} {r['name']} — {r['avg_pct']:.0f}% ({r['sessions']} test)")
    await update.message.reply_text("\n".join(lines), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

async def post_init(app: Application):
    global db
    db = Database("quiz.db")
    await db.init()
    await app.bot.set_my_commands([
        BotCommand("start", "Bosh sahifa"),
        BotCommand("sample", "Namuna Excel yuklash"),
        BotCommand("mystats", "Statistikam"),
        BotCommand("top", "Reyting"),
    ])
    logger.info("Bot tayyor!")


def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise ValueError("BOT_TOKEN environment variable yo'q!")

    app = (
        Application.builder()
        .token(token)
        .post_init(post_init)
        .build()
    )

    # Handlers
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("sample", cmd_sample))
    app.add_handler(CommandHandler("mystats", cmd_mystats))
    app.add_handler(CommandHandler("top", cmd_top))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    # Callbacks
    app.add_handler(CallbackQueryHandler(cb_upload, pattern="^upload$"))
    app.add_handler(CallbackQueryHandler(cb_my_packs, pattern="^my_packs$"))
    app.add_handler(CallbackQueryHandler(cb_start_pack, pattern="^start_pack:"))
    app.add_handler(CallbackQueryHandler(cb_topics, pattern="^topics:"))
    app.add_handler(CallbackQueryHandler(cb_topic, pattern="^topic:"))
    app.add_handler(CallbackQueryHandler(cb_count, pattern="^count:"))
    app.add_handler(CallbackQueryHandler(cb_time, pattern="^time:"))
    app.add_handler(CallbackQueryHandler(cb_answer, pattern="^ans:"))
    app.add_handler(CallbackQueryHandler(cb_quiz_next, pattern="^quiz_next$"))
    app.add_handler(CallbackQueryHandler(cb_my_stats, pattern="^my_stats$"))
    app.add_handler(CallbackQueryHandler(cb_leaderboard, pattern="^leaderboard$"))
    app.add_handler(CallbackQueryHandler(cb_home, pattern="^home$"))
    app.add_handler(CallbackQueryHandler(cb_help, pattern="^help$"))

    logger.info("Bot ishga tushmoqda...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
