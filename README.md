# 🤖 QuizBot — Telegram Quiz Bot

Excel fayldan avtomatik test bot. Har kim o'z Excel faylini yuklasa, bot savol-javob testini ishga tushiradi.

---

## ✨ Imkoniyatlar

- 📁 **Excel yuklash** — standart formatdagi `.xlsx` faylni yuklang
- 📂 **Mavzu tanlash** — fayldan mavzular avtomatik ajratiladi
- 🔢 **Savol soni** — 5, 10, 15, 20, 30 yoki hammasi
- ⏱ **Vaqt chegarasi** — 15, 30, 45, 60, 90 sek yoki cheksiz
- 🔀 **Aralash javoblar** — har safar variantlar o'rni aralashadi
- 💡 **Tushuntirish** — har javobdan keyin tushuntirish ko'rsatiladi
- 📊 **Statistika** — shaxsiy natijalar tarixi
- 🏆 **Reyting** — barcha foydalanuvchilar orasida top ro'yxat
- 💾 **Progress** — SQLite da saqlanadi

---

## 📋 Excel Formati

**Ustunlar tartibi (9 ta):**

| # | Bo'lim | Savol | A | B | C | D | To'g'ri | Tushuntirish |
|---|--------|-------|---|---|---|---|---------|--------------|
| 1 | OOP | Encapsulation nima? | Meros olish | Ma'lumot yashirish | Polimorfizm | Abstraksiya | B | Ma'lumotlarni yashirish... |

**Qoidalar:**
- Birinchi qator sarlavha (o'tkazib yuboriladi)
- `To'g'ri` ustunida faqat `A`, `B`, `C`, yoki `D` bo'lishi kerak
- Bir faylda bir nechta varaq (sheet) bo'lishi mumkin
- `/sample` buyrug'i bilan namuna faylni yuklab oling

---

## 🚀 O'rnatish

### 1. BotFather dan token olish

1. Telegramda [@BotFather](https://t.me/BotFather) ni oching
2. `/newbot` yuboring
3. Bot nomini va username ni kiriting
4. Token ni nusxalab oling: `123456789:ABCdef...`

### 2. Local ishga tushirish

```bash
# Python 3.11+ kerak
git clone <repo>
cd quizbot

# Virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# O'rnatish
pip install -r requirements.txt

# Token o'rnatish
export BOT_TOKEN="sizning_tokeningiz"  # Windows: set BOT_TOKEN=...

# Ishga tushirish
python bot.py
```

### 3. Railway.app da bepul deploy (tavsiya etiladi)

1. [railway.app](https://railway.app) ga kiring (GitHub bilan)
2. **New Project** → **Deploy from GitHub repo**
3. Repo ni ulang
4. **Variables** bo'limiga: `BOT_TOKEN = sizning_tokeningiz`
5. Deploy tugmasini bosing — bot 24/7 ishlaydi!

### 4. Render.com da bepul deploy

1. [render.com](https://render.com) ga kiring
2. **New** → **Web Service**
3. GitHub repo ni ulang
4. **Build Command:** `pip install -r requirements.txt`
5. **Start Command:** `python bot.py`
6. **Environment Variables:** `BOT_TOKEN = ...`

### 5. Docker bilan

```bash
docker build -t quizbot .
docker run -e BOT_TOKEN="sizning_token" quizbot
```

---

## 📱 Buyruqlar

| Buyruq | Tavsif |
|--------|--------|
| `/start` | Bosh sahifa |
| `/sample` | Namuna Excel yuklash |
| `/mystats` | Shaxsiy statistika |
| `/top` | Reyting ro'yxati |

---

## 📁 Fayl tuzilmasi

```
quizbot/
├── bot.py           # Asosiy bot kodi
├── db.py            # SQLite ma'lumotlar bazasi
├── excel_parser.py  # Excel o'quvchi
├── requirements.txt # Kutubxonalar
├── Dockerfile       # Docker deploy
└── README.md        # Bu fayl
```

---

## 🔧 Sozlamalar

`bot.py` faylida o'zgartirishingiz mumkin:
- Savol sonlari: `counts = [5, 10, 15, 20, 30]` qatorini tahrirlang
- Vaqt chegaralari: `time_limit` tugmalarini tahrirlang
- Bot tili: barcha matnlar o'zbek tilida, o'zgartirish oson

---

## ❓ Muammo bo'lsa

- Excel fayl yuklanmasa: `/sample` bilan namunani ko'ring
- Bot javob bermasa: token to'g'riligini tekshiring
- Xato chiqsa: `quiz.db` faylini o'chirib qayta ishga tushiring
