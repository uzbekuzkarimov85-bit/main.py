import asyncio
import sqlite3
import html  # HTML belgilari xavfsizligi uchun qo'shildi
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types, BaseMiddleware
from aiogram.filters import CommandStart
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# --- 1. SOZLAMALAR ---
BOT_TOKEN = "8988860672:AAG1VfUgtb67hglQk_ozVIiiRJMrmrUHxww"
ADMIN_ID = 5009480015  

CHANNELS = [
    "@ANTAARAB_org"  
]

REFERRAL_BONUS = 200  # Har bir taklif qilingan do'st uchun beriladigan bonus (so'mda)

# SMM XIZMATLAR MA'LUMOTLARI
SERVICES = {
    "tg": {
        "name": "🔹 Telegram xizmatlari",
        "items": {
            "tg_1": {"name": "Arzon obunachi (Mix) — 8,000 so'm", "price": 8},
            "tg_2": {"name": "Faol obunachi (O'zbek) — 18,000 so'm", "price": 18},
            "tg_3": {"name": "Ko'rishlar (Oxirgi 10 ta post) — 2,000 so'm", "price": 2}
        }
    },
    "yt": {  
        "name": "🔴 YouTube xizmatlari",
        "items": {
            "yt_1": {"name": "Obunachilar (Kafolatli) — 35,000 so'm", "price": 35},
            "yt_2": {"name": "Ko'rishlar (Tezkor) — 12,000 so'm", "price": 12},
            "yt_3": {"name": "Layklar (Arzon) — 6,000 so'm", "price": 6}
        }
    },
    "insta": {
        "name": "🔸 Instagram xizmatlari",
        "items": {
            "insta_1": {"name": "Obunachi (Tezkor + Kafolat) — 12,000 so'm", "price": 12},
            "insta_2": {"name": "Laynlar (Arzon) — 4,000 so'm", "price": 4},
            "insta_3": {"name": "Ko'rishlar (Reels) — 1,500 so'm", "price": 1.5}
        }
    }
}

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- FSM (STATE) HOLATLARI ---
class BirthdayState(StatesGroup):
    waiting_for_birthday = State()
    waiting_for_reklama = State()  # Admin reklama yuborishi uchun holat
    waiting_for_murojaat = State()  # Adminga murojaat yuborish holati
    waiting_for_deposit_amount = State()  # Pul miqdorini kiritish holati
    waiting_for_deposit_check = State()  # Chek rasmini yuborish holati
    waiting_for_order_link = State()  # SMM buyurtma uchun havola holati
    waiting_for_order_quantity = State()  # SMM buyurtma uchun miqdor holati
    waiting_for_admin_user_id = State()  # Qo'lda balans berish uchun user_id holati
    waiting_for_admin_balance_amount = State()  # Qo'lda balans berish uchun summa holati

# --- MA'LUMOTLAR BAZASI (SQLITE3) ---
conn = sqlite3.connect("bot_database.db")
cursor = conn.cursor()

# Foydalanuvchilar jadvali
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    birthday TEXT,
    referred_by INTEGER DEFAULT 0,
    balance INTEGER DEFAULT 0
)
""")

# Buyurtmalar jadvali
cursor.execute("""
CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    service_name TEXT,
    link TEXT,
    quantity INTEGER,
    price INTEGER,
    status TEXT DEFAULT 'Kutilmoqda'
)
""")
conn.commit()

# --- 2. MAJBURIY OBUNA MIDDLEWARE ---
class MandatorySubscribeMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user_id = event.from_user.id

        # Adminni tekshirishdan o'tkazib yuborish
        if user_id == ADMIN_ID:
            return await handler(event, data)

        not_joined_channels = []
        for channel in CHANNELS:
            try:
                member = await bot.get_chat_member(chat_id=channel, user_id=user_id)
                if member.status in ["left", "kicked"]:
                    not_joined_channels.append(channel)
            except TelegramBadRequest:
                # Agar kanal topilmasa yoki bot u kanalda admin bo'lmasa o'tkazib yuboradi
                continue

        if not_joined_channels:
            buttons = []
            for idx, channel in enumerate(not_joined_channels, start=1):
                url = f"https://t.me/{channel.replace('@', '')}" if str(channel).startswith('@') else "https://t.me"
                buttons.append([InlineKeyboardButton(text=f"🔗 {idx}-kanalga obuna bo'lish", url=url)])
            
            buttons.append([InlineKeyboardButton(text="✅ Obunani tekshirish", callback_data="check_subscription")])
            keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
            
            text = (
                "❌ <b>Botdan foydalanish uchun homiy kanallarga obuna bo'lishingiz shart!</b>\n\n"
                "Iltimos, pastdagi kanallarga a'zo bo'lib, keyin '✅ Obunani tekshirish' tugmasini bosing."
            )

            if isinstance(event, types.Message):
                await event.answer(text, reply_markup=keyboard, parse_mode="HTML")
            elif isinstance(event, types.CallbackQuery):
                if event.data == "check_subscription":
                    await event.answer("⚠️ Siz hali hamma kanallarga a'zo bo'lmadingiz!", show_alert=True)
                else:
                    await event.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
                    await event.answer()
            return  # Davom ettirmaydi, to'xtatadi
            
        return await handler(event, data)

# --- 3. TUGMALAR (REPLY & INLINE KEYBOARDS) ---

# Asosiy menyu (Reply Keyboard)
def pastki_menu(user_id: int):
    builder = ReplyKeyboardBuilder()
    builder.button(text="🛒 SMM Buyurtma berish")
    builder.button(text="💰 Balans to'ldirish")
    builder.button(text="🔥 Foydali bo'lim")
    builder.button(text="🔗 Savdo Guruh")
    builder.button(text="⭐️ Stars sotib olish")
    builder.button(text="⚡️Premium olish")
    builder.button(text="👤 Profil")
    builder.button(text="👨‍💻 Admin bilan bog'lanish")
    
    # Agar foydalanuvchi admin bo'lsa, qo'shimcha tugma chiqadi
    if user_id == ADMIN_ID:
        builder.button(text="🎯 Admin Panel")
        
    builder.adjust(2)  # Tugmalarni 2 qatordan chiroyli joylash
    return builder.as_markup(resize_keyboard=True, input_field_placeholder="Kerakli bo'limni tanlang...")

# Foydali bo'lim (Inline Keyboard)
def foydali_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🇯🇵 Yaponcha so'zlar", callback_data="japanese_words_main")
    builder.button(text="🔴 Instagramdagi # Hashtaglar", callback_data="instagram_hashtags")
    builder.button(text="🎂 Tug'ilgan kunim", callback_data="check_birthday_inline")
    builder.button(text="🔗 Pul ishlash (Referal)", callback_data="referral_system")
    builder.button(text="⬅️ Orqaga", callback_data="to_main")
    builder.adjust(1)
    return builder.as_markup()

# Admin Panel interfeysi (Inline Keyboard)
def boosh_admin_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Statistika", callback_data="admin_stat")
    builder.button(text="📣 Reklama yuborish", callback_data="admin_send_reklama")
    builder.button(text="💸 Balans verish", callback_data="admin_give_balance")
    builder.button(text="📦 Buyurtmalar", callback_data="admin_orders_page:0")  # Faqat shu tugmaning callbacki yangi tizimga ulandi
    builder.button(text="⬅️ Orqaga", callback_data="to_main")
    builder.adjust(2)
    return builder.as_markup()

# --- 4. ASOSIY BUYRUQLAR VA MATN HANDLERLARI ---

# Obuna tekshirish callbacki
@dp.callback_query(F.data == "check_subscription")
async def check_subscription_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    await callback.message.answer("🎉 Tabriklaymiz! Obuna tasdiqlandi. Botdan to'liq foydalanishingiz mumkin.\n\nAsosiy menyuga o'tish uchun /start buyrug'ini qayta bosing.")
    await callback.answer()

# /start buyrug'i
@dp.message(CommandStart())
async def start_command(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username
    
    # Referal tizimini tekshirish (/start 123456 ko'rinishida bo'lsa)
    args = message.text.split()
    referrer_id = 0
    if len(args) > 1 and args[1].isdigit():
        referrer_id = int(args[1])
        
    # Foydalanuvchini bazada bor yoki yo'qligini tekshirish
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    user_exists = cursor.fetchone()
    
    if not user_exists:
        # Yangi foydalanuvchini qo'shish
        cursor.execute("INSERT INTO users (user_id, username, referred_by, balance) VALUES (?, ?, ?, ?)", (user_id, username or "Mavjud emas", referrer_id, 0))
        conn.commit()
        
        # Agar taklif qiluvchi bo'lsa, unga bonus berish
        if referrer_id != 0 and referrer_id != user_id:
            cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (REFERRAL_BONUS, referrer_id))
            conn.commit()
            try:
                await bot.send_message(
                    chat_id=referrer_id, 
                    text=f"🔔 <b>Yangi taklif!</b> Do'stingiz sizning havolangiz orqali botga kirdi. Balansingizga +{REFERRAL_BONUS} so'm bonus qo'shildi!"
                )
            except:
                pass

    # Xavfsiz xabar chiqarish (HTML injection oldini olish uchun)
    safe_username = html.escape(username or 'Foydalanuvchi')
    await message.answer(f"👋 Salom @{safe_username}! Botimizga xush kelibsiz.\n\nKerakli bo'limni pastki menyudan tanlang:", reply_markup=pastki_menu(user_id))

# Profil bo'limi
@dp.message(F.text == "👤 Profil")
async def show_profile_reply(message: types.Message):
    user = message.from_user
    cursor.execute("SELECT balance, referred_by FROM users WHERE user_id = ?", (user.id,))
    res = cursor.fetchone()
    balance = res[0] if res else 0
    
    # Referallar sonini hisoblash
    cursor.execute("SELECT COUNT(*) FROM users WHERE referred_by = ?", (user.id,))
    invites = cursor.fetchone()[0]
    
    safe_name = html.escape(user.full_name)
    safe_username = html.escape(user.username or 'Mavjud emas')

    text = (
        "<b>⚙️ Sizning Shaxsiy Profilingiz:</b>\n\n"
        f"👤 Ism: {safe_name}\n"
        f"🆔 Telegram ID: <code>{user.id}</code>\n"
        f"🌐 Username: @{safe_username}\n"
        f"💰 Bonus Balans: {balance} so'm\n"
        f"👥 Taklif qilinganlar: {invites} ta odam\n\n"
        "<i>💡 Ushbu ID raqamingiz buyurtma berish yoki muammolarni hal qilishda kerak bo'lishi mumkin.</i>"
    )
    await message.answer(text, parse_mode="HTML")

# Foydali bo'limni ochish
@dp.message(F.text == "🔥 Foydali bo'lim")
async def useful_tools_reply(message: types.Message):
    await message.answer("👋 Foydali bo'limga xush kelibsiz!\n\nPastdagi tugmalardan birini tanlang:", reply_markup=foydali_menu())

# Savdo Guruhi tugmasi
@dp.message(F.text == "🔗 Savdo Guruh")
async def trade_group_reply(message: types.Message):
    builder = InlineKeyboardBuilder()
    builder.button(text="👥 Guruhga o'tish", url="https://t.me") # Guruh havolasini shu yerga qo'ying
    await message.answer("💬 <b>Bizning rasmiy Savdo Guruhimiz:</b>\n\nGuruhga qo'shilish va boshqalar bilan muloqot qilish uchun pastdagi havoladan foydalaning.", reply_markup=builder.as_markup(), parse_mode="HTML")

# Stars sotib olish bo'limi
@dp.message(F.text == "⭐️ Stars sotib olish")
async def buy_stars_reply(message: types.Message):
    builder = InlineKeyboardBuilder()
    builder.button(text="👨‍💻 Admin bilan bog'lanish", url="https://t.me/anuarab?text=Assalomu%20Alaykum%20Stars%20Sotib%20Olmoqchidim") # Admin user havolasi
    await message.answer("⭐ <b>Telegram Stars sotib olish bo'limi:</b>\n\n🔹 50 ta Stars — 10.000 so'm\n🔹 100 stars — 20.000 so'm\n\nTo'lovni amalga oshirish va starsni olish uchun adminga murojaat qiling:", reply_markup=builder.as_markup())

# Premium olish bo'limi
@dp.message(F.text == "⚡️Premium olish")
async def buy_premium_reply(message: types.Message):
    builder = InlineKeyboardBuilder()
    builder.button(text="👨‍💻 Admin bilan bog'lanish", url="https://t.me/anuarab?text=Assalomu%20Alaykum%20Premium%20Sotib%20Olmoqchidim") # Admin user havolasi
    await message.answer("⚡ <b>Telegram Premium xizmatlari narxi:</b>\n\n🔹 1 oylik premium (Akauntga kirib olimadi!) — 39.000 so'm\n🔹 1 yillik premium (Akauntga kirib olimadi!) — 279.000 so'm\n\n3 oylik premium (Akauntga kirilmaydi!) — 160.000 so'm\n6 oylik premium (Akauntga kirilmaydi!) — 215.000 so'm\n1 yillik premium (Akauntga kirilmaydi\n\nSotib olish lubricants yozishingiz mumkin:", reply_markup=builder.as_markup())

# Adminga murojaat qilish boshlanishi
@dp.message(F.text == "👨‍💻 Admin bilan bog'lanish")
async def contact_admin_reply(message: types.Message, state: FSMContext):
    await state.set_state(BirthdayState.waiting_for_murojaat)
    await message.answer("📝 <b>Murojaat bo'limi:</b>\n\nAdminga yubormoqchi bo'lgan taklif, shikoyat yoki xabaringizni yozib yuboring. Xabaringiz to'g'ridan-to'g'ri yetkaziladi.\n\n<i>(Bekor qilish uchun /cancel deb yozing)</i>")

# Admin panelni faqat admin uchun ochish
@dp.message(F.text == "🎯 Admin Panel")
async def open_admin_panel_reply(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("🛠 Admin Panelga xush kelibsiz! Kerakli amalni tanlang:", reply_markup=boosh_admin_keyboard())

# --- 5. SMM BUYURTMA TIZIMI (DYNAMICS & FLOW) ---

# Toifalar ro'yxatini ko'rsatish
@dp.message(F.text == "🛒 SMM Buyurtma berish")
async def smm_categories(message: types.Message):
    builder = InlineKeyboardBuilder()
    for cat_id, cat_data in SERVICES.items():
        builder.button(text=cat_data["name"], callback_data=f"cat_{cat_id}")
    builder.button(text="⬅️ Orqaga", callback_data="to_main")
    builder.adjust(2)
    await message.answer("📁 <b>Kerakli ijtimoiy tarmoq toifasini tanlang:</b>", reply_markup=builder.as_markup(), parse_mode="HTML")

# Toifaga tegishli xizmatlarni ko'rsatish
@dp.callback_query(F.data.startswith("cat_"))
async def smm_services(callback: types.CallbackQuery):
    await callback.message.delete()
    cat_id = callback.data.split("_")[1]
    
    builder = InlineKeyboardBuilder()
    for item_id, item_data in SERVICES[cat_id]["items"].items():
        builder.button(text=item_data["name"], callback_data=f"serv_{cat_id}_{item_id}")
    builder.button(text="⬅️ Orqaga", callback_data="to_smm_main")
    builder.adjust(1)
    await callback.message.answer("✨ <b>Kerakli xizmat turini tanlang:</b>", reply_markup=builder.as_markup(), parse_mode="HTML")

# SMM Asosiy menyusiga qaytish callbacki
@dp.callback_query(F.data == "to_smm_main")
async def back_to_smm_main(callback: types.CallbackQuery):
    await callback.message.delete()
    builder = InlineKeyboardBuilder()
    for cat_id, cat_data in SERVICES.items():
        builder.button(text=cat_data["name"], callback_data=f"cat_{cat_id}")
    builder.button(text="⬅️ Orqaga", callback_data="to_main")
    builder.adjust(1)
    await callback.message.answer("📁 <b>Kerakli ijtimoiy tarmoq toifasini tanlang:</b>", reply_markup=builder.as_markup(), parse_mode="HTML")

# Xizmat tanlanganda link so'rash
@dp.callback_query(F.data.startswith("serv_"))
async def smm_order_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.delete()
    # Kodingizning asl split holati saqlandi (asl kodingizga tegilmadi)
    _, cat_id, item_id = callback.data.split("_")
    
    service = SERVICES[cat_id]["items"][item_id]
    await state.update_data(chosen_service=service)
    
    await state.set_state(BirthdayState.waiting_for_order_link)
    await callback.message.answer("🔗 <b>Buyurtma havolasini (Link) yuboring:</b>\n\nMasalan: profil, kanal yoki post silkasi.")

# Havola olingandan keyin miqdor so'rash
@dp.message(BirthdayState.waiting_for_order_link)
async def smm_order_link(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Buyurtma berish bekor qilindi.")
        return
    await state.update_data(order_link=message.text.strip())
    await state.set_state(BirthdayState.waiting_for_order_quantity)
    await message.answer("🔢 <b>Qancha miqdorda buyurtma qilmoqchisiz?</b>\n\nℹ️ Miqdorni faqat raqamda kiriting (Masalan: 500)")

# Miqdor olingandan keyin tekshirib bazaga yozish va adminga yuborish
@dp.message(BirthdayState.waiting_for_order_quantity)
async def smm_order_quantity(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Buyurtma berish bekor qilindi.")
        return
        
    if not message.text.isdigit():
        await message.answer("⚠️ Iltimos, miqdorni faqat raqamlarda kiriting:")
        return
        
    quantity = int(message.text)
    data = await state.get_data()
    service = data["chosen_service"]
    link = data["order_link"]
    
    # Narxni hisoblash
    total_price = int(quantity * service["price"])
    user_id = message.from_user.id
    
    # Foydalanuvchi balansini tekshirish
    cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
    balance = cursor.fetchone()[0]
    
    if balance < total_price:
        await message.answer(f"❌ <b>Balansingizda mablag' yetarli emas!</b>\n\n💰 Buyurtma narxi: {total_price} so'm\n📉 Sizning balansingiz: {balance} so'm.\n\nIltimos, balansingizni to'ldirib qayta urining.")
        await state.clear()
        return

    # Balansdan ayirish va buyurtmani saqlash
    new_balance = balance - total_price
    cursor.execute("UPDATE users SET balance = ? WHERE user_id = ?", (new_balance, user_id))
    cursor.execute("INSERT INTO orders (user_id, service_name, link, quantity, price) VALUES (?, ?, ?, ?, ?)",
                   (user_id, service["name"], link, quantity, total_price))
    conn.commit()
    
    order_id = cursor.lastrowid
    await state.clear()
    
    await message.answer(f"✅ <b>Buyurtmangiz muvaffaqiyatli qabul qilindi!</b>\n\n🆔 Buyurtma ID: #{order_id}\n📌 Xizmat: {service['name']}\n🔢 Miqdor: {quantity} ta\n💰 Umumiy narxi: {total_price} so'm\n\nTez orada xizmat ko'rsatiladi!")
    
    # Adminga tasdiqlash tugmalari bilan xabar yuborish
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Tasdiqlash", callback_data=f"order_approve:{order_id}:{user_id}")
    builder.button(text="❌ Rad etish", callback_data=f"order_reject:{order_id}:{user_id}")
    builder.adjust(2)

    safe_link = html.escape(link)
    safe_service_name = html.escape(service['name'])
    
    admin_text = (
        f"🔔 <b>YANGI SMM BUYURTMA TUSHDI!</b>\n\n"
        f"🆔 Buyurtma ID: #{order_id}\n"
        f"👤 Foydalanuvchi ID: <code>{user_id}</code>\n"
        f"📌 Xizmat turi: {safe_service_name}\n"
        f"🔗 Havola (Link): {safe_link}\n"
        f"🔢 Miqdor: {quantity} ta\n"
        f"💰 Narxi: {total_price} so'm"
    )
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=admin_text, reply_markup=builder.as_markup(), parse_mode="HTML")
    except Exception as e:
        print(f"Admin xabarnomasida xato: {e}")

# Admin buyurtmanie tasdiqlaganda
@dp.callback_query(F.data.startswith("order_approve:"))
async def approve_smm_order(callback: types.CallbackQuery):
    _, order_id, user_id = callback.data.split(":")
    cursor.execute("UPDATE orders SET status = 'Bajarildi' WHERE order_id = ?", (order_id,))
    conn.commit()
    
    await callback.message.edit_text(text=callback.message.text + "\n\n🟢 <b>Buyurtma admin tomonidan tasdiqlandi va bajarildi!</b>", parse_mode="HTML")
    try:
        await bot.send_message(chat_id=int(user_id), text=f"🎉 <b>Ajoyib yangilik!</b> Sizning #{order_id} raqamli buyurtmangiz muvaffaqiyatli bajarildi!")
    except:
        pass

# Admin buyurtmani rad etganda (Mablag' qaytariladi)
@dp.callback_query(F.data.startswith("order_reject:"))
async def reject_smm_order(callback: types.CallbackQuery):
    _, order_id, user_id = callback.data.split(":")
    
    cursor.execute("SELECT price FROM orders WHERE order_id = ?", (order_id,))
    order_price = cursor.fetchone()[0]
    
    # Pulni foydalanuvchiga qaytarish
    cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (order_price, int(user_id)))
    cursor.execute("UPDATE orders SET status = 'Rad etildi' WHERE order_id = ?", (order_id,))
    conn.commit()
    
    await callback.message.edit_text(text=callback.message.text + "\n\n🔴 <b>Buyurtma rad etildi va mablag' qaytarildi!</b>", parse_mode="HTML")
    try:
        await bot.send_message(chat_id=int(user_id), text=f"❌ Sizning #{order_id} raqamli buyurtmangiz admin tomonidan rad etildi. To'langan mablag' balansingizga to'liq qaytarildi.")
    except:
        pass

# 📦 ADMIN PANEL: CHEKSIZ SAHIFALI BUYURTMALAR RO'YXATI (PAGINATION)
@dp.callback_query(F.data.startswith("admin_orders_page:"))
async def admin_view_orders_page(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    
    page = int(callback.data.split(":")[1])
    limit = 5  # Bitta sahifada ko'rinadigan buyurtmalar soni
    offset = page * limit
    
    # Umumiy buyurtmalar sonini olish
    cursor.execute("SELECT COUNT(*) FROM orders")
    total_orders = cursor.fetchone()[0]
    
    # Sahifaga mos ma'lumotlarni bazadan olish
    cursor.execute("SELECT order_id, user_id, service_name, quantity, status FROM orders ORDER BY order_id DESC LIMIT ? OFFSET ?", (limit, offset))
    all_orders = cursor.fetchall()
    
    builder = InlineKeyboardBuilder()
    
    nav_buttons = []
    # Agar 0-sahifadan uzoqda bo'lsa "Oldingi" tugmasi chiqadi
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"admin_orders_page:{page-1}"))
    # Agar keyingi sahifada yana buyurtmalar bo'lsa "Keyingi" chiqadi (Cheksiz davom etadi)
    if offset + limit < total_orders:
        nav_buttons.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"admin_orders_page:{page+1}"))
        
    if nav_buttons:
        builder.row(*nav_buttons)
        
    builder.row(InlineKeyboardButton(text="⬅️ Admin Panelga qaytish", callback_data="admin_panel_back"))
    
    if not all_orders:
        await callback.message.edit_text("📦 Botda hozircha hech qanday SMM buyurtma mavjud emas.", reply_markup=builder.as_markup())
        return
        
    text = f"<b>📦 Barcha SMM Buyurtmalar Ro'yxati:</b>\n"
    text += f"ℹ️ Jami buyurtmalar: {total_orders} ta | Sahifa: {page+1}\n──────────────────\n\n"
    
    for order in all_orders:
        o_id, u_id, s_name, qty, status = order
        status_emoji = "⏳" if status == "Kutilmoqda" else ("🟢" if status == "Bajarildi" else "🔴")
        
        safe_s_name = html.escape(s_name)
        text += f"{status_emoji} <b>Order #{o_id}</b>\n👤 User ID: {u_id}\n📌 {safe_s_name}\n🔢 Miqdor: {qty} ta\n⚙️ Holati: <b>{status}</b>\n──────────────────\n"
        
    await callback.message.edit_text(text=text, reply_markup=builder.as_markup(), parse_mode="HTML")

# Admin panel bosh menyusiga qaytish callbacki
@dp.callback_query(F.data == "admin_panel_back")
async def back_to_admin_home(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    await callback.message.edit_text("🛠 Admin Panelga xush kelibsiz! Kerakli amalni tanlang:", reply_markup=boosh_admin_keyboard())

# --- 6. ODDIY/MANUAL BALANS TO'LDIRISH TIZIMI ---

# Foydalanuvchida karta ko'rsatish va miqdor so'rash
@dp.message(F.text == "💰 Balans to'ldirish")
async def deposit_start(message: types.Message, state: FSMContext):
    text = (
        "<b>💳 Balansni to'ldirish (Manual tizim):</b>\n\n"
        "1️⃣ Quyidagi karta raqamiga pul o'tkazing:\n"
        "📌 Karta raqam: <code>7777723456789012</code>\n"
        "👤 Karta egasi: Eshmatov Toshmat\n\n"
        "2️⃣ To'lovni amalga oshirgach, o'tkazgan miqdoringizni faqat raqamda yozib yuboring.\n"
        "ℹ️ Masalan: 15000\n\n"
        "<i>(Bekor qilish uchun /cancel deb yozing)</i>"
    )
    await state.set_state(BirthdayState.waiting_for_deposit_amount)
    await message.answer(text, parse_mode="HTML")

# Miqdor olingandan keyin chek rasmini so'rash
@dp.message(BirthdayState.waiting_for_deposit_amount)
async def deposit_amount(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ To'lov bekor qilindi.")
        return
    if not message.text.isdigit():
        await message.answer("⚠️ Iltimos, miqdoringizni faqat raqamlarda kiriting (Masalan: 20000):")
        return
    await state.update_data(dep_amount=int(message.text))
    await state.set_state(BirthdayState.waiting_for_deposit_check)
    await message.answer("📸 Endi to'lov chekini rasm holatida yuklang (Rasm yuborish majburiy):")

# Chek rasmini olib adminga tasdiqlash uchun jo'natish
@dp.message(BirthdayState.waiting_for_deposit_check, F.photo)
async def deposit_check(message: types.Message, state: FSMContext):
    data = await state.get_data()
    amount = data["dep_amount"]
    user_id = message.from_user.id
    username = message.from_user.username or "Mavjud emas"
    
    photo_id = message.photo[-1].file_id
    await state.clear()
    
    await message.answer("✅ <b>Chek adminga muvaffaqiyatli yuborildi!</b>\nTez orada tekshirilib, balansingiz yangilanadi.")
    
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Tasdiqlash", callback_data=f"pay_accept_{user_id}_{amount}")
    builder.button(text="❌ Rad etish", callback_data=f"pay_reject_{user_id}")
    builder.adjust(2)
    
    safe_username = html.escape(username)
    await bot.send_photo(
        chat_id=ADMIN_ID,
        photo=photo_id,
        caption=f"💰 <b>Balans to'ldirish so'rovi!</b>\n\n👤 Kimdan: @{safe_username}\n🆔 Foydalanuvchi ID: <code>{user_id}</code>\n💵 Miqdor: {amount} so'm",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

# Admin to'lovni tasdiqlaganda balansga pul qo'shish
@dp.callback_query(F.data.startswith("pay_accept_"))
async def pay_accept(callback: types.CallbackQuery):
    _, _, target_id, amount = callback.data.split("_")
    target_id = int(target_id)
    amount = int(amount)
    
    cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, target_id))
    conn.commit()
    
    await callback.message.edit_caption(caption=callback.message.caption + "\n\n🟢 <b>To'lov admin tomonidan tasdiqlandi va balans qo'shildi!</b>")
    try:
        await bot.send_message(chat_id=target_id, text=f"🎉 <b>To'lovingiz tasdiqlandi!</b>\nSizning hisobingizga +{amount} so'm muvaffaqiyatli qo'shildi. Botdan foydalanishingiz mumkin!")
    except:
        pass

# Admin to'lovni rad etganda
@dp.callback_query(F.data.startswith("pay_reject_"))
async def pay_reject(callback: types.CallbackQuery):
    target_id = int(callback.data.split("_")[2])
    await callback.message.edit_caption(caption=callback.message.caption + "\n\n🔴 <b>To'lov admin tomonidan rad etildi!</b>")
    try:
        await bot.send_message(chat_id=target_id, text="❌ Siz yuborgan to'lov cheki admin tomonidan rad etildi. Muammo bo'lsa adminga murojaat qiling.")
    except:
        pass

# --- 7. ADMIN: QO'LDA (ID ORQALI) BALANS BERISH TIZIMI ---
@dp.callback_query(F.data == "admin_give_balance")
async def admin_give_balance_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    await state.set_state(BirthdayState.waiting_for_admin_user_id)
    await callback.message.edit_text("👤 Balans bermoqchi bo'lgan foydalanuvchining <b>Telegram ID</b> raqamini kiriting:")

@dp.message(BirthdayState.waiting_for_admin_user_id)
async def admin_get_user_id(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        return
    if not message.text.isdigit():
        await message.answer("ID faqat raqamlardan iborat bo'ladi. Qayta kiriting:")
        return
    await state.update_data(target_uid=int(message.text))
    await state.set_state(BirthdayState.waiting_for_admin_balance_amount)
    await message.answer("💵 Ushbu foydalanuvchiga qancha mablag' (so'mda) qo'shmoqchisiz?")

@dp.message(BirthdayState.waiting_for_admin_balance_amount)
async def admin_get_balance_amount(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        return
    if not message.text.isdigit():
        await message.answer("Mablag' miqdorini faqat raqamda kiriting:")
        return
        
    data = await state.get_data()
    t_id = data["target_uid"]
    amount = int(message.text)
    await state.clear()
    
    # Bazada bunday user bormi tekshirish
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (t_id,))
    if not cursor.fetchone():
        await message.answer("❌ Xato: Bu ID dagi foydalanuvchi bot bazasida umuman mavjud emas!")
        return
        
    cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, t_id))
    conn.commit()
    
    await message.answer(f"✅ Muvaffaqiyatli bajarildi! ID: <code>{t_id}</code> bo'lgan foydalanuvchiga {amount} so'm qo'shildi.", parse_mode="HTML")
    try:
        await bot.send_message(chat_id=t_id, text=f"💰 <b>Balansingiz yangilandi!</b> Admin tomonidan hisobingizga {amount} so'm qo'shildi.")
    except:
        pass

# --- 8. INLINE KEYBOARD CALLBACK DIALOG LOGIKALARI ---

# Referal pul ishlash bo'limi callbacki
@dp.callback_query(F.data == "referral_system")
async def referral_system_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    user_id = callback.from_user.id
    
    cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
    balance = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM users WHERE referred_by = ?", (user_id,))
    invites = cursor.fetchone()[0]
    
    bot_info = await bot.get_me()
    referral_link = f"https://t.me/{bot_info.username}?start={user_id}"
    
    text = (
        "<b>🔗 Do'stlarni taklif qilib pul ishlang!</b>\n\n"
        f"Har bir siz taklif qilgan faol do'stingiz uchun sizga {REFERRAL_BONUS} so'm bonus beriladi.\n\n"
        f"👥 Hozirgacha taklif qilingan do'stlar: {invites} ta\n"
        f"💰 Umumiy ishlagan bonus balansingiz: {balance} so'm\n\n"
        f"👇 <b>Sizning shaxsiy taklif havolangiz:</b>\n<code>{referral_link}</code>\n\nHavolani nusxalab do'stlaringizga tarqating!"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="⁉️ Tizim qanday ishlaydi?", callback_data="referral_info")
    builder.button(text="⬅️ Orqaga", callback_data="to_foydali")
    await callback.message.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")

# Referal ma'lumot callbacki
@dp.callback_query(F.data == "referral_info")
async def referral_info_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Orqaga", callback_data="referral_system")
    text = (
        "<b>ℹ️ Referal tizimi haqida ma'lumot:</b>\n\n"
        "Siz o'z referal havolangizni do'stingizga yuborasiz. Do'stingiz havola ustiga bosib botga kiradi va start tugmasini bosadi. "
        "Tizim buni avtomatik aniqlab sizning balansingizga ko'rsatilgan miqdorda bonus qo'shadi. Aldamchi (Nakrutka) akkauntlar hisobga olinmaydi."
    )
    await callback.message.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")

# Yapon tili bo'limi bosh callbacki
@dp.callback_query(F.data == "japanese_words_main")
async def japanese_words_main_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    builder = InlineKeyboardBuilder()
    builder.button(text="📚 1-Dars so'zlari", callback_data="jp_lesson_1")
    builder.button(text="📚 2-Dars so'zlari", callback_data="jp_lesson_2")
    builder.button(text="📚 3-Dars so'zlari", callback_data="jp_lesson_3")
    builder.button(text="⬅️ Orqaga", callback_data="to_foydali")
    builder.adjust(1)
    await callback.message.answer("🇯🇵 <b>Yapon tili o'rganish bo'limi:</b>\n\nKerakli darslikni tanlang va so'zlarni yodlang:", reply_markup=builder.as_markup(), parse_mode="HTML")

# 1-Dars lug'ati callbacki
@dp.callback_query(F.data == "jp_lesson_1")
async def jp_lesson_one_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    builder = InlineKeyboardBuilder()
    builder.button(text="⏪ Orqaga", callback_data="japanese_words_main")
    
    words_text = (
        "<b>📚 1-Dars Lug'ati:</b>\n\n"
        "1. 私 (watashi) - Men\n"
        "2. あなた (anata) - Siz\n"
        "3. 先生 (sensei) - O'qituvchi\n"
        "4. 学生 (gakusei) - Talaba\n"
        "5. 会社員 (kaishain) - Firma xodimi\n"
        "6. 銀行員 (ginkoin) - Bank xodimi\n"
        "7. 医者 (isha) - Shifokor\n"
        "8. 研究者 (kenkyusha) - Tadqiqotchi\n"
        "9. 大学 (daigaku) - Universitet\n"
        "10. 病院 (byoin) - Kasalxona"
    )
    await callback.message.answer(words_text, reply_markup=builder.as_markup(), parse_mode="HTML")

    # 2-Dars lug'ati 
@dp.callback_query(F.data == "jp_lesson_2")
async def jp_lesson_two_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    builder = InlineKeyboardBuilder()
    builder.button(text="⏪ Orqaga", callback_data="japanese_words_main")

    words_text = (
        "<b>📚 2-Dars Lug'ati:</b>\n\n"
        "1. ありがとう (arigatou) - Rahmat\n"
        "2. すみません (sumimasen) - Kechirasiz\n"
        "3. お願いします (onegaishimasu) - Iltimos\n"
        "4. いただきます (itadakimasu) - Hursand qilingan\n"
        "5. ごちそうさまでした (gochisousamashita) - Ajoyib ovqatlangan"
    )
    await callback.message.answer(words_text, reply_markup=builder.as_markup(), parse_mode="HTML")

    # 3-Dars lug'ati
@dp.callback_query(F.data == "jp_lesson_3")
async def jp_lesson_three_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    builder = InlineKeyboardBuilder()
    builder.button(text="⏪ Orqaga", callback_data="japanese_words_main")

    words_text = (
        "<b>📚 3-Dars Lug'ati:</b>\n\n"
        "1. こんにちは (Konnichiwa) - Salom\n"
        "2. おはよう (Ohayou) - Xayrli kun\n"
        "3. おやすみ (Oyasumi) - Xayrli tun\n"
        "4. ありがとう (Arigatou) - Rahmat\n"
        "5. すみません (Sumimasen) - Kechirasiz"
    )
    await callback.message.answer(words_text, reply_markup=builder.as_markup(), parse_mode="HTML")


# Instagram Hashtaglar bo'limi callbacki (YAPONCHA HASHTAGLAR)
@dp.callback_query(F.data == "instagram_hashtags")
async def instagram_hashtags_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    builder = InlineKeyboardBuilder()
    builder.button(text="🟣 Insta-2", callback_data="insta_hashtags")
    builder.button(text="⬅️ Orqaga", callback_data="to_foydali")
    
    hashtags = """#📈🇯🇵 #japon #🇯🇵🚄⚡
もし日本を音速（マッハ1・約1,330km/h）で走る列車があったら…？
東京から大阪まで、まばたきする間に到着するかもしれません 👀💨
この映像は、もし列車が音速レベルで日本を走ったらどんなスピード感になるのかをシミュレーションしたものです。
現在の新幹線は約320km/hですが、未来の鉄道は“空を飛ぶような速さ”になるかもしれません。🚀🌍
あなたはこんな列車に乗ってみたいですか？ 🤔🇯🇵⚡
もし列車がマッハ1（約1,330km/h）の速度で走ったら、日本を横断する旅はどんな感じになるでしょうか？🚄💨
このシミュレーションは、音速レベルの超高速鉄道で日本を移動した場合のスピード感を表しています。
現在、日本の新幹線は最高約320km/hですが、もし音速列車が実現すれば、数時間かかる距離もあっという間に到着するかもしれません。
未来の鉄道は、まさに「地上を飛ぶ」乗り物になるでしょう。🌍🚀📈🇯🇵
この速度に達すると、もはや普通の列車で移動している感覚ではなく、まるで音速で空を飛んでいるようです 🚀🌏
このシミュレーションは、マッハ1（約時速1,330km）で日本を超音速鉄道が走った場合、どのような体験になるのかを視覚的に表したものです。
現在、日本の最速列車は約時速320kmで運行されていますが、もし将来このような超音速鉄道が実現すれば、日本をわずかな時間で横断できるようになるかもしれません。
未来の交通は、私たちの想像をはるかに超えるスピードで進化しています。✨📈🇯🇵
この速度に達すると、もはや陸上を移動しているのではなく、音速で移動していることになります 🚀🌍
このシミュレーションは、マッハ1（時速約1,330km）で日本を超音速鉄道で移動した場合、どのように見えるかを視覚化したものです。
現在、日本で最も速い列車は約320km/hで走っていますが、もし音速レベルの列車が実現すれば、都市間の移動時間は劇的に短縮されるでしょう。
未来の鉄道は、まるで空を飛ぶようなスピードになるかもしれません。✨Yangisi
📈🇯🇵
この速度に達すると、もはや陸上を移動しているのではなく、音速で移動していることになります🚀🌍\n\nMatnni bosib, nusxalab olishingiz mumkin."""
    await callback.message.answer(hashtags, reply_markup=builder.as_markup())

# Insta-2 Hashtaglar callbacki (YAPONCHA HASHTAGLAR)
@dp.callback_query(F.data == "insta_hashtags")
async def send_insta_hashtags(callback: types.CallbackQuery):
    await callback.message.delete()
    builder = InlineKeyboardBuilder()
    builder.button(text="⏪ Orqaga", callback_data="instagram_hashtags")
    
    hashtags2 = """#🇩🇰 𝙰𝚝 𝚝𝚑𝚒𝚜 𝚜𝚙𝚎𝚎𝚍, 𝚢𝚘𝚞’𝚛𝚎 𝚗𝚘𝚝 𝚎𝚟𝚎𝚗 𝚘𝚗 𝚐𝚛𝚘𝚞𝚗𝚍 🚄⚡
𝙰𝚝 𝚜𝚞𝚌𝚑 𝚒𝚗𝚌𝚛𝚎𝚍𝚒𝚋𝚕𝚎 𝚜𝚙𝚎𝚎𝚍,
𝚢𝚘𝚞’𝚛𝚎 𝚗𝚘𝚝 𝚍𝚛𝚒𝚟𝚒𝚗𝚐 —
𝚢𝚘𝚞’𝚛𝚎 𝚖𝚘𝚟𝚒𝚗𝚐 𝚊𝚝 𝚝𝚑𝚎 𝚜𝚙𝚎𝚎𝚍 𝚘𝚏 𝚜𝚘𝚞𝚗𝚍 🌍🚀
𝚃𝚑𝚒𝚜 𝚜𝚒𝚖𝚞𝚕𝚊𝚝𝚒𝚘𝚗 𝚜𝚑𝚘𝚠𝚜
𝚠𝚑𝚊𝚝 𝚒𝚝 𝚏𝚎𝚎𝚕𝚜 𝚕𝚒𝚔𝚎
𝚝𝚘 𝚝𝚛𝚊𝚟𝚎𝚕 𝚊𝚝 𝙼𝚊𝚌𝚑 1 🚀
𝙰𝚙𝚙𝚛𝚘𝚡 1,330 𝚔𝚖/𝚑 —
𝚙𝚞𝚛𝚎 𝚜𝚙𝚎𝚎𝚍 ⚡✨
#🇩🇰 𝙳𝚎𝚗𝚖𝚊𝚛𝚔 𝚒𝚜 𝚛𝚎𝚍𝚎𝚏𝚒𝚗𝚒𝚗𝚐 𝚠𝚒𝚗𝚍 𝚎𝚗𝚎𝚛𝚐𝚢 🌊⚡
𝙱𝚢 𝚞𝚜𝚒𝚗𝚐 𝚏𝚕𝚘𝚊𝚝𝚒𝚗𝚐 𝚝𝚞𝚛𝚋𝚒𝚗𝚎𝚜,
𝚝𝚑𝚎𝚢 𝚌𝚊𝚗 𝚌𝚊𝚙𝚝𝚞𝚛𝚎 𝚜𝚝𝚛𝚘𝚗𝚐𝚎𝚛 𝚘𝚏𝚏𝚜𝚑𝚘𝚛𝚎 𝚠𝚒𝚗𝚍𝚜 🌬️
𝙷𝚞𝚐𝚎 𝚙𝚕𝚊𝚝𝚏𝚘𝚛𝚖𝚜 𝚏𝚕𝚘𝚊𝚝 𝚘𝚗 𝚝𝚑𝚎 𝚜𝚎𝚊,
𝚙𝚛𝚘𝚍𝚞𝚌𝚒𝚗𝚐 𝚌𝚕𝚎𝚊𝚗 𝚎𝚗𝚎𝚛𝚐𝚢 ⚡
𝙼𝚘𝚛𝚎 𝚙𝚘𝚠𝚎𝚛, 𝚕𝚎𝚜𝚜 𝚒𝚖𝚙𝚊𝚌𝚝 —
𝚊 𝚜𝚖𝚊𝚛𝚝 𝚜𝚝𝚎𝚙 𝚝𝚘𝚠𝚊𝚛𝚍 𝚊 𝚐𝚛𝚎𝚎𝚗 𝚏𝚞𝚝𝚞𝚛𝚎 🌍✨
#Denmark #WindEnergy #GreenFuture
3w"""
    await callback.message.answer(hashtags2, reply_markup=builder.as_markup())

# Tug'ilgan kunni tekshirish yoki kiritish callbacki
@dp.callback_query(F.data == "check_birthday_inline")
async def check_birthday_callback(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    cursor.execute("SELECT birthday FROM users WHERE user_id = ?", (user_id,))
    res = cursor.fetchone()
    b_date_str = res[0] if res else None
    await callback.message.delete()
    
    if not b_date_str:
        await state.set_state(BirthdayState.waiting_for_birthday)
        await callback.message.answer("🎂 <b>Tug'ilgan kuningiz kiritilmagan!</b>\n\nIltimos, tug'ilgan kuningizni namunadagidek kiriting (KUN-OY-YIL, Masalan: 25-12-2005):")
    else:
        today = datetime.now()
        b_date = datetime.strptime(b_date_str, "%d-%m-%Y")
        
        # Keyingi tug'ilgan kun sanasini hisoblash
        next_birthday = datetime(today.year, b_date.month, b_date.day)
        if next_birthday < today:
            next_birthday = datetime(today.year + 1, b_date.month, b_date.day)
            
        days_left = (next_birthday - today).days + 1
        
        builder = InlineKeyboardBuilder()
        builder.button(text="⬅️ Orqaga", callback_data="to_foydali")
        await callback.message.answer(f"📅 Siz kiritgan tug'ilgan kun sanasi: <b>{b_date_str}</b>\n🎁 Tug'ilgan kuningizga yana <b>{days_left}</b> kun qoldi!", reply_markup=builder.as_markup(), parse_mode="HTML")

# Kiritilgan tug'ilgan kunni tekshirib saqlash
@dp.message(BirthdayState.waiting_for_birthday)
async def process_birthday(message: types.Message, state: FSMContext):
    try:
        # Formatni tekshirish
        datetime.strptime(message.text.strip(), "%d-%m-%Y")
        cursor.execute("UPDATE users SET birthday = ? WHERE user_id = ?", (message.text.strip(), message.from_user.id))
        conn.commit()
        await state.clear()
        
        builder = InlineKeyboardBuilder()
        builder.button(text="🎂 Tug'ilgan kunni ko'rish", callback_data="check_birthday_inline")
        await message.answer("✅ <b>Tug'ilgan kuningiz muvaffaqiyatli saqlandi!</b>", reply_markup=builder.as_markup(), parse_mode="HTML")
    except ValueError:
        await message.answer("❌ Noto'g'ri format kiritildi! Iltimos namunaga e'tibor bering: 15-08-2000")

# Foydali bo'limga qaytish callbacki
@dp.callback_query(F.data == "to_foydali")
async def back_to_foydali(callback: types.CallbackQuery):
    await callback.message.delete()
    await callback.message.answer("👋 Foydali bo'limga xush kelibsiz!\n\nPastdagi tugmalardan birini tanlang:", reply_markup=foydali_menu())

# Admin: Statistika ko'rish callbacki
@dp.callback_query(F.data == "admin_stat")
async def show_statistics(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    cursor.execute("SELECT COUNT(*) FROM users")
    count = cursor.fetchone()[0]
    
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Orqaga", callback_data="to_main")
    await callback.message.edit_text(text=f"📊 <b>Botning jonli statistikasi:</b>\n\n👥 Jami bot a'zolari: {count} ta foydalanuvchi", reply_markup=builder.as_markup(), parse_mode="HTML")

# Asosiy menyuga qaytarish callbacki
@dp.callback_query(F.data == "to_main")
async def back_to_main_callback(callback: types.CallbackQuery):
    await callback.message.delete()
    await callback.message.answer("Siz hozir asosiy menyudasiz.", reply_markup=pastki_menu(callback.from_user.id))

# --- 9. ADMIN PANEL: GLOBAL REKLAMA YUBORISH ---
@dp.callback_query(F.data == "admin_send_reklama")
async def start_reklama(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    await state.set_state(BirthdayState.waiting_for_reklama)
    await callback.message.edit_text("📣 <b>Reklama yuborish bo'limi:</b>\n\nFoydalanuvchilarga yubormoqchi bo'lgan reklama xabaringizni yuboring (Matn, Rasm, Video yoki tugmali xabar bo'lishi mumkin).\n\n<i>(Bekor qilish uchun /cancel deb yozing)</i>", parse_mode="HTML")

@dp.message(BirthdayState.waiting_for_reklama)
async def send_reklama_to_all(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Reklama tarqatish bekor qilindi.")
        return

    await state.clear()
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    
    await message.answer("⏳ Reklama foydalanuvchilarga yuborilmoqda, iltimos biroz kuting...")
    
    success = 0
    for user in users:
        try:
            await message.send_copy(chat_id=user[0])
            success += 1
            await asyncio.sleep(0.05)  # Telegram spam blokiga tushmaslik uchun kichik kechikish
        except:
            pass
            
    await message.answer(f"✅ <b>Reklama tarqatish yakunlandi!</b>\n\n🎯 Jami {success} ta foydalanuvchiga muvaffaqiyatli yetkazildi.")

# --- 10. ADMINGA DIRECT MUROJAAT YUBORISH ---
@dp.message(BirthdayState.waiting_for_murojaat)
async def forward_murojaat_to_admin(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Murojaat yuborish bekor qilindi.")
        return

    await state.clear() 
    user = message.from_user

    safe_name = html.escape(user.full_name)
    safe_username = html.escape(user.username or 'Mavjud emas')
    safe_text = html.escape(message.text)

    admin_text = (
        "<b>📩 Yangi murojaat keldi!</b>\n\n"
        f"👤 Kimdan: {safe_name}\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"🌐 Username: @{safe_username}\n\n"
        f"📝 Xabar matni:\n{safe_text}"
    )

    try:
        await bot.send_message(chat_id=ADMIN_ID, text=admin_text, parse_mode="HTML")
        await message.answer("✅ Rahmat! Sizning murojaatingiz adminga muvaffaqiyatli yuborildi. Tez orada javob olasiz.")
    except Exception as e:
        await message.answer(f"⚠️ Xatolik: Murojaatni yuborishda muammo yuz berdi. Keyinroq qayta urinib ko'ring.")
        print(f"Murojaat yuborishda xato: {e}")

# --- 11. BOTNI ISHGA TUSHIRISH PROCESSI ---
async def main():
    # Middlewarelarni ro'yxatdan o'tkazish
    dp.message.outer_middleware(MandatorySubscribeMiddleware())
    dp.callback_query.outer_middleware(MandatorySubscribeMiddleware())
    
    print("Bot muvaffaqiyatli ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())