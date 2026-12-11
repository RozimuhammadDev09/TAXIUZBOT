import re
import time
import asyncio
import logging
import os
from collections import Counter, OrderedDict
from contextlib import suppress
from html import escape
from random import randint
from rich_sender import RichMessageSender, build_rich_message
from telethon import TelegramClient, events
from telethon.extensions import html as telegram_html
from telethon.tl.types import (
    Channel, Chat, User, InputUser, InputUserFromMessage, InputPeerUser,
    InputPeerUserFromMessage, InputMessageEntityMentionName, MessageEntityTextUrl,
)

# =================== TELEGRAM API ===================
api_id = 27447845
api_hash = '51241d82feb01bf0d9629dc73d6db12a'

# sequential_updates=False -> Telethon bir nechta kelgan xabarni ketma-ket emas,
# balki bir vaqtda (parallel) qayta ishlaydi. Bu botni sezilarli tezlashtiradi,
# chunki guruhlar ko'p bo'lganda xabarlar navbatda kutib turmaydi.
# Import/test paytida sessiya ochilmaydi; ulanish faqat main() ichida.
client = None
logger = logging.getLogger(__name__)

# =================== SKIP CHAT ID ===================
# Ushbu guruh/kanallardagi xabarlar hech qachon tekshirilmaydi.
SKIP_CHAT_IDS = [
    -1006075094560
]

# =================== TARGET CHAT ID ===================
# Topilgan e'lonlar shu guruh(lar)ga yuboriladi.
TARGET_CHAT_IDS = [
    -1006075094560
]

# =================== KALIT SO'ZLAR (LOTIN + KIRILL) ===================
# Har bir kategoriya ostida avval qo'lda yozilgan so'zlar, keyin esa
# ularning lotin->kirill (o'zbekcha-kirill) avtomatik yozilishi keladi.

# --- ODAM / KISHI / QIZ / AYOL BOR ---
KEYWORDS_BASE_ODAM_BOR = [
    '2 kishi bor', '3 kishi bor', '4 kishi bor',
    '1 kishi bor', '1 kishi bor edi', '1 kishi bor ekan', '1 kishi ekan', '1 ta qiz bola bor',
    '1 ta qiz bor', '1 киши бор', '1 та қиз бола бор', '1 та қиз бор',
    '1kishi ayol kishili mashina kerak', '1kishi bor', '1kishi ekan', '1odam bor', '1ta odam bor',
    '1ta qiz bola bor', '1ta qiz bor', '1киши аёл кишили машина керак', '1та одам бор',
    '2 kishi bor edi', '2 kishi bor ekan', '2 kishi ekan', '2 kishimiz', '2 киши бор',
    '2-kishi bor', '2-ta ayolkishi bor', '2-ta kishi bor', '2-ta odam bor', '2kishi bor',
    '2kishi ekan', '2kishimiz', '2ta ayol bor', '2ta odam bor', '2та аёл бор', '2та одам бор',
    '3 kishi bor edi', '3 kishi bor ekan', '3 kishi ekan', '3 kishimiz', '3 киши бор',
    '3-kishi bor', '3-ta ayolkishi bor', '3-ta kishi bor', '3-ta odam bor', '3kishi bor',
    '3kishi ekan', '3kishimiz', '3ta odam bor', '3та одам бор', '4 kishi bor edi',
    '4 kishi bor ekan', '4 kishimiz', '4 odam bor', '4 киши бор', '4 одам бор', '4-kishi bor',
    '4-ta ayolkishi bor', '4-ta kishi bor', '4-ta odam bor', '4kishi bor', '4kishi ekan',
    '4kishimiz', '4ta odam bor', '4та одам бор', 'amirsoydan 1kishi',
    'ayol kishi bor mashina sorashyabdi', 'ayollar bor mashina kerak', 'ayollar bor moshina kerak',
    'bagdodan 1kishi bor', 'bir qiz bir bola bor', 'bitta odam bor', "bog'doddan 2kishi",
    'Chirchiqdan 1 kishi', 'chirchiqdan 1kishi', 'ertagaga qoqonga 1kishi', "farg'onaga 1kishi",
    "farg'onaga 2kishi", "farg'onaga 3kishi", "farg'onaga 4kishi", 'fargonadan 1kishi',
    'fargonaga 2kishi', 'fargonaga odam bor', "g'azalkantdan 2 kishi", "g'azalkentdan 1kishi",
    'gazalkentdan 1kishi', 'gazalkentdan 2kishi', 'ikkita odam bor', 'kampilek odam bor',
    'katta yoshli ayol bor', 'kompilek odam bor', 'komplek odam bor', 'komplekt odam bor',
    "o'zimizdan 1kishi", 'odam bor', 'odam bor 1', 'odam bor 2', 'odam bor 3', 'odam bor 4',
    'odam bor edi', 'odam bor ekan', 'odam borakan', 'odam.bor', 'odambor', 'ozimizdan 1kishi',
    'ozimizdan 2 kishi', 'Qibraydan 1 kishi', 'qiz bola bor', 'qoqondan odam bor',
    'qoqonga 1kishi', 'qoqonga odam bor', 'rishtonga 1kishi', 'rishtonga 1kishi bor',
    'rishtonga 2kishi', 'rishtonga 3kishi', 'rishtonga 4kishi', 'rishtonga bir kishi',
    'rishtonga odam bor', 'tashkentdan rishtonga odam bor', "to'rtta odam bor", 'tortta odam bor',
    'toshkenda odam bor', "toshkendan bog'dodga odam bor", "toshkendan farg'onaga odam bor",
    'Toshkenga 1kishi', 'toshkenga 1kishi bor', 'toshkentdan 1 kishi bering degan',
    'toshkentdan 1 kishi bering deganga', 'toshkentdan 2 kishi bering degan',
    'toshkentdan 2 kishi bering deganga', 'toshkentdan 3 kishi bering degan',
    'toshkentdan 3 kishi bering deganga', 'toshkentdan 4 kishi bering degan',
    'toshkentdan 4 kishi bering deganga', 'toshkentdan bagdodga odam bor', 'toshkentdan bir kishi',
    'Toshkentdan Rishtonga 1odam bor', 'toshkentga 1kishi', 'toshkentga 1kishi bor',
    'Toshkentga 1ta odam bor', 'toshkentga 2kishi', 'toshkentga 3kishi', 'toshkentga 4kishi',
    'toshkentga odam bor', 'toshketga 1kishi', 'towga 1kishi', 'towga 2kishi', 'towga 3kishi',
    'towga 4kishi', 'uchkoprikda 1kishi', 'uchkoprikdan 1kishi', 'uchta odam bor',
    'yangiqorgondan 1kishi', 'Yangiyuldan 1 kishi', 'Zangiotadan 1 kishi', 'амирсойдан 1киши',
    'аёл киши бор машина сўрашяпти', 'аёллар бор машина керак', 'бағдодан 1киши бор',
    'бир қиз бир бола бор', 'битта одам бор', 'боғдоддан 2киши', 'газалкентдан 1киши',
    'газалкентдан 2киши', 'зангиотадан 1 киши', 'иккита одам бор', 'кампилек одам бор',
    'катта ёшли аёл бор', 'компилек одам бор', 'компилект odam бор', 'комплек одам бор',
    'комплект одам бор', 'одам бор', 'одам бор 1', 'одам бор 2', 'одам бор 3', 'одам бор 4',
    'одам бор эди', 'одам бор экан', 'озимиздан 1киши', 'озимиздан 2 киши', 'риштонга 1 киши',
    'риштонга одам бор', 'ташкентдан риштонга одам бор', 'тошкентга 1 киши', 'тошкентга одам бор',
    'тошкентдан бағдодга одам бор', 'тошкентдан боғдодга одам бор',
    'тошкентдан фарғонага одам бор', 'тўрта одам бор', 'тўртта одам бор', 'учкўприкда 1киши',
    'учкўприкдан 1киши', 'учта одам бор', 'фарғонага 1 киши', 'фарғонага 2киши',
    'фарғонага одам бор', 'фарғонадан 1киши', 'чирчиқдан 1 киши', 'чирчиқдан 1киши',
    'эртагага қўқонга 1киши', 'янгийўлдан 1 киши', 'янгиқўрғондан 1киши', 'ўзимиздан 1киши',
    'ғазалкентдан 1киши', 'ғазалкентдан 2 киши', 'қибрайдан 1 киши', 'қиз бола бор',
    'қўқонга 1киши', 'қўқонга одам бор', 'қўқондан одам бор', "Bitta odam Bor",
    "rishtonda bitaa odam", "Rishton dan Toshga 1ta odam bor", "pochta bor ekan", "pochta borekan",
    "pochta borakan", "bochta bor edi", "oldi mestaga odam bor", "bogdodga odam bor",
    "buvaydaga odam bor", "buvaydadan odam bor", "fargonaga 2 kishi", "toshkentdan pustoy mashina kerak",
    "toshdan 2 kishimiz", "rishtonga 3 ta odam bor", "ayollari bor mashina kerak",
    "ayol kishisi bor mashina bormi", "oldi bo'sh mashina kerak", "orqa salonga odam bor",
    "hozirga yurib turgan mashina kerak", "hozirga yuradigan moshina bormi",
    "andijonga kim oladi", "andijondan kim oladi", "andijonga kim yuryabdi", "andijondan kim yuryabdi",
    "qoqonga odam bor", "qoqonga 1 kishi bor", "qoqonga 2 kishi bor", "qoqonga 3 kishi bor",
    "andijondan qoqonga odam bor", "andijondan qoqonga 1 kishi bor", "andijondan qoqonga 2 kishi bor",
    "andijondan qoqonga 3 kishi bor", "andijondan qoqonga 4 kishi bor", "andijondan qoqonga 5 kishi bor",
    "andijondan pochta bor", "andijondan pochta bormi", "andijondan pochta kerak", "andijondan pochta ketadi",
    "andijondan qoqonga pochta bor", "andijondan qoqonga pochta bormi", "andijondan qoqonga pochta kerak",
    "andijondan qoqonga pochta ketadi", "andijondan qoqonga 1ta pochta bor", "andijondan qoqonga 2ta pochta bor",
    "andijondan 2kishi bor", "andijondan 3kishi bor", "andijondan 4kishi bor", "andijondan 5kishi bor",
    "qoqonga 2 kishi bor ekan", "qoqonga 3 kishi bor ekan", "qoqonga 4 kishi bor ekan", "qoqonga 5 kishi bor ekan",
    "qoqonga moshina kk", "qoqonga moshina kerak", "qoqonga moshina bormi", "qoqonga moshina bor", "qoqonga moshina topaman",
    "quqonga moshin kk", "quqonga moshina kerak", "quqonga moshina bormi", "quqonga moshina bor", "quqonga moshina topaman",
    "qoqonga 1 kishi bor ekan", "qoqonga 2 kishi bor ekan", "qoqonga 3 kishi bor ekan", "qoqonga 4 kishi bor ekan",
    "qoqonga 5 kishi bor ekan", "qoqonga 6 kishi bor ekan", "qoqonga 7 kishi bor ekan", "qoqonga 8 kishi bor ekan",
    "andijondan yaypanga odam bor", "andijondan yaypanga 1 kishi bor", "andijondan yaypanga 2 kishi bor", "andijondan yaypanga 3 kishi bor",
]

# --- MASHINA / MOSHINA KERAK ---
KEYWORDS_BASE_MASHINA_KERAK = [
    'bagajli mashina kerak', 'bosh mashina bormi', 'bosh mashina kerak', 'jentra kerak',
    'kobalt kerak', 'mashina izlayapman', 'mashina kera', 'mashina keraa', 'mashina kerak',
    'mashina kerak edi', 'mashina kere', 'mashina kerek', 'mashina topaman', 'moshina kerak',
    'pustoy mashina kerak', 'yengil mashina kerak', 'багажли машина керак', 'бош машина борми',
    'бош машина керак', 'джентра керак', 'енгил машина керак', 'машина бор', 'машина излаяпман',
    'машина керeк', 'машина керак', 'машина кере', 'мошина керак', 'пустой машина керак',
]

# --- POCHTA / DOSTAVKA ---
KEYWORDS_BASE_POCHTA_DOSTAVKA = [
    'dastafka', 'dastafka bor', 'dastavka bor', 'dostavka bor', 'pochta bor', 'pochta bormi',
    'pochta kerak', 'pochta ketadi', 'pochta olib ketadi', 'даставка бор', 'доставка бор',
    'почта бор', 'почта керак', 'почта кетади', 'почта олиб кет', 'почта олиб кетади', 'пошта бор',
    'риштонга почта бор', 'риштондан почта бор', 'тошкентга почта бор', 'тошкентдан почта бор',
]

# --- KETADI / KETMOQCHI ---
KEYWORDS_BASE_KETADI_BOSHQA = [
    'bagdodga ketishi kerak', 'ketadi', 'ketishi kerak', 'ketvotti', 'toshkentga ketaman',
    'бағдодга кетиши керак', 'кетади', 'кетвотти', 'кетиши керак', 'тошкентга кетаман',
]

# --- BOSHQA KALIT SO'ZLAR ---
KEYWORDS_BASE_BOSHQA = [
    '1 kiwi bor edi', '1 kiwi bor ekan', '1 ta kamlarga', '1ta kamla', '1ta kamlarga',
    '2 kiwi bor edi', '2 kiwi bor ekan', '2 kiwimiz', '2kiwimiz', '3 kiwi bor edi',
    '3 kiwi bor ekan', '3 kiwimiz', '3kiwimiz', '4 kiwi bor edi', '4 kiwi bor ekan', '4 kiwimiz',
    '4kiwimiz', 'bagajga yuk bor', "birinchi so'raganga", 'bitta kamlarga', 'boshi bormi',
    'fargonaga kim yuryabdi', 'kim yurapti akalar', 'kim yuryabdi', "o'zimizdan kim bor",
    'ozimizdan kim bor', 'poshta  bor', 'Rishotondan 1kiwi', 'rishotondan 1kiwi bor',
    'shopir kerak', 'srochni kim yuryabdi', 'srochni yuradigan taxi kerak',
    'toshkentdan 1 kiwi bering degan', 'toshkentdan 1 kiwi bering deganga',
    'toshkentdan 2 kiwi bering deganga', 'toshkentdan 3 kiwi bering deganga',
    'toshkentdan 4 kiwi bering deganga', 'yuk bor', 'yuradiganla bormi', 'yuradiganlar bormi',
    'yurayotganla bomi', 'yurayotganla bormi', 'yurayotganlar bomi', 'yurayotganlar bormi',
    'yurediganla bormi', 'yurediganlar bomi', 'yurediganlar bormi', 'доставкa бор',
    'доставкa керак', 'кетвотди', 'кетишади', 'кетяпт', 'ким юрапти акалар', 'ким юряпти',
    'кобальт керак', 'машina кераа', 'озимиздан ким бор', 'срочни юрадиган такси керак',
    'фарғонага ким юряпти', 'шопир керак', 'юрадиганла борми', 'юрадиганлар борми',
    'юраётганла боми', 'юраётганла борми', 'юраётганлар боми', 'юраётганлар борми',
    'юредигaнла борми', 'юредигaнлар боми', 'юредигaнлар борми', 'ўзимиздан ким бор',
]

KEYWORDS_BASE = (
    KEYWORDS_BASE_ODAM_BOR +
    KEYWORDS_BASE_MASHINA_KERAK +
    KEYWORDS_BASE_POCHTA_DOSTAVKA +
    KEYWORDS_BASE_KETADI_BOSHQA +
    KEYWORDS_BASE_BOSHQA
)
# Quyidagilar - yuqoridagi lotincha so'zlarning kirillcha (o'zbek-kirill)
# ko'rinishi, avtomatik harf-ma-harf o'giril(transliteratsiya qilin)gan va
# faqat mavjud bo'lmagan (hali ro'yxatda yo'q) so'zlargina qo'shilgan.

# --- ODAM / KISHI / QIZ / AYOL BOR — kirillcha ---
KEYWORDS_TRANSLIT_ODAM_BOR = [
    '1 киши бор еди', '1 киши бор екан', '1 киши екан', '1киши бор', '1киши екан', '1одам бор',
    '1та қиз бола бор', '1та қиз бор', '2 киши бор еди', '2 киши бор екан', '2 киши екан',
    '2 кишимиз', '2-киши бор', '2-та аёлкиши бор', '2-та киши бор', '2-та одам бор', '2киши бор',
    '2киши екан', '2кишимиз', '3 киши бор еди', '3 киши бор екан', '3 киши екан', '3 кишимиз',
    '3-киши бор', '3-та аёлкиши бор', '3-та киши бор', '3-та одам бор', '3киши бор', '3киши екан',
    '3кишимиз', '4 киши бор еди', '4 киши бор екан', '4 кишимиз', '4-киши бор', '4-та аёлкиши бор',
    '4-та киши бор', '4-та одам бор', '4киши бор', '4киши екан', '4кишимиз',
    'аёл киши бор машина сорашябди', 'аёллар бор мошина керак', 'багдодан 1киши бор',
    'ертагага қоқонга 1киши', 'одам бор еди', 'одам бор екан', 'одам боракан', 'одам.бор',
    'одамбор', 'риштонга 1киши', 'риштонга 1киши бор', 'риштонга 2киши', 'риштонга 3киши',
    'риштонга 4киши', 'риштонга бир киши', 'тоwга 1киши', 'тоwга 2киши', 'тоwга 3киши',
    'тоwга 4киши', 'тортта одам бор', 'тошкенга 1киши', 'тошкенга 1киши бор', 'тошкенда одам бор',
    'тошкендан боғдодга одам бор', 'тошкендан фарғонага одам бор', 'тошкентга 1киши',
    'тошкентга 1киши бор', 'тошкентга 1та одам бор', 'тошкентга 2киши', 'тошкентга 3киши',
    'тошкентга 4киши', 'тошкентдан 1 киши беринг деган', 'тошкентдан 1 киши беринг деганга',
    'тошкентдан 2 киши беринг деган', 'тошкентдан 2 киши беринг деганга',
    'тошкентдан 3 киши беринг деган', 'тошкентдан 3 киши беринг деганга',
    'тошкентдан 4 киши беринг деган', 'тошкентдан 4 киши беринг деганга',
    'тошкентдан багдодга одам бор', 'тошкентдан бир киши', 'тошкентдан риштонга 1одам бор',
    'тошкетга 1киши', 'учкоприкда 1киши', 'учкоприкдан 1киши', 'фаргонага 2киши',
    'фаргонага одам бор', 'фаргонадан 1киши', 'фарғонага 1киши', 'фарғонага 3киши',
    'фарғонага 4киши', 'янгиюлдан 1 киши', 'янгиқоргондан 1киши', 'ғазалкантдан 2 киши',
    'қоқонга 1киши', 'қоқонга одам бор', 'қоқондан одам бор', "rishtonga 2kishi bor ekan", 
    "kim oladi", "tom bagaj kerak",
]

# --- MASHINA / MOSHINA KERAK — kirillcha ---
KEYWORDS_TRANSLIT_MASHINA_KERAK = [
    'жентра керак', 'йенгил машина керак', 'кобалт керак', 'машина кера', 'машина кераа',
    'машина керак еди', 'машина керек', 'машина топаман',
]

# --- POCHTA / DOSTAVKA — kirillcha ---
KEYWORDS_TRANSLIT_POCHTA_DOSTAVKA = [
    'дастафка', 'дастафка бор', 'почта борми',
]

# --- KETADI / KETMOQCHI — kirillcha ---
KEYWORDS_TRANSLIT_KETADI_BOSHQA = [
    'багдодга кетиши керак',
]

# --- BOSHQA KALIT SO'ZLAR — kirillcha ---
KEYWORDS_TRANSLIT_BOSHQA = [
    '1 киwи бор еди', '1 киwи бор екан', '1 та камларга', '1та камла', '1та камларга',
    '2 киwи бор еди', '2 киwи бор екан', '2 киwимиз', '2киwимиз', '3 киwи бор еди',
    '3 киwи бор екан', '3 киwимиз', '3киwимиз', '4 киwи бор еди', '4 киwи бор екан', '4 киwимиз',
    '4киwимиз', 'багажга юк бор', 'биринчи сўраганга', 'битта камларга', 'боши борми',
    'ким юрябди', 'ришотондан 1киwи', 'ришотондан 1киwи бор', 'срочни ким юрябди',
    'срочни юрадиган тахи керак', 'тошкентдан 1 киwи беринг деган',
    'тошкентдан 1 киwи беринг деганга', 'тошкентдан 2 киwи беринг деганга',
    'тошкентдан 3 киwи беринг деганга', 'тошкентдан 4 киwи беринг деганга', 'фаргонага ким юрябди',
    'юк бор', 'юредиганла борми', 'юредиганлар боми', 'юредиганлар борми',
    "пучта бор",
]

KEYWORDS_TRANSLIT = (
    KEYWORDS_TRANSLIT_ODAM_BOR +
    KEYWORDS_TRANSLIT_MASHINA_KERAK +
    KEYWORDS_TRANSLIT_POCHTA_DOSTAVKA +
    KEYWORDS_TRANSLIT_KETADI_BOSHQA +
    KEYWORDS_TRANSLIT_BOSHQA
)

# Foydalanuvchi tasdiqlagan qo'shimcha iboralar (24 lotincha + 24 kirillcha).
KEYWORDS_ADDITIONAL_LATIN = [
    'chichiqdan 1 ayol bor uchkuprikka keladi',
    'chirchiqdan 1 ayol bor',
    'chirchiqdan bir ayol bor',
    'chirchiqdan 1ta ayol bor',
    'chirchiqdan uchkoprikka ayol bor',
    'chirchiqdan uchko‘prikka keladi',
    'ayollar bolsin',
    'ayollar bo‘lsin',
    'ayol kishi bolsin',
    'ayol kishisi bo‘lsin',
    'ayoli bor mashina kerak',
    'ayollar bor mashina bormi',
    '1kishi xozirga ekan',
    '1 kishi hozirga ekan',
    'bir kishi hozirga ekan',
    '1ta odam hozirga bor',
    'hozirga 1 kishi bor ekan',
    'hozirga bir odam bor',
    'maksuim gorkidan',
    'maksim gorkidan',
    'maksim gorkiydan',
    'maxim gorkiydan',
    'maksim gorkiydan odam bor',
    'maksim gorkiydan 1 kishi bor',
]

KEYWORDS_ADDITIONAL_CYRILLIC = [
    'чичиқдан 1 аёл бор учкуприкка келади',
    'чирчиқдан 1 аёл бор',
    'чирчиқдан бир аёл бор',
    'чирчиқдан 1та аёл бор',
    'чирчиқдан учкоприкка аёл бор',
    'чирчиқдан учкўприкка келади',
    'аёллар болсин',
    'аёллар бўлсин',
    'аёл киши болсин',
    'аёл кишиси бўлсин',
    'аёли бор машина керак',
    'аёллар бор машина борми',
    '1киши хозирга экан',
    '1 киши ҳозирга экан',
    'бир киши ҳозирга экан',
    '1та одам ҳозирга бор',
    'ҳозирга 1 киши бор экан',
    'ҳозирга бир одам бор',
    'максуим горкидан',
    'максим горкидан',
    'максим горкийдан',
    'максим горкийдан',
    'максим горкийдан одам бор',
    'максим горкийдан 1 киши бор',
]

# Lotincha va kirillcha ro'yxatlar birlashtiriladi, aniq takrorlar olib tashlanadi.
KEYWORDS = list(dict.fromkeys(
    KEYWORDS_BASE + KEYWORDS_TRANSLIT +
    KEYWORDS_ADDITIONAL_LATIN + KEYWORDS_ADDITIONAL_CYRILLIC
))

WHITESPACE_RE = re.compile(r'\s+')
APOSTROPHES = str.maketrans({
    **{char: "'" for char in '‘’ʻʼ`ʹ'},
    # Python re.IGNORECASE tan oladigan maxsus lotin harflari.
    'İ': 'i', 'ı': 'i', 'ſ': 's',
})


def normalize_filter_text(text):
    return WHITESPACE_RE.sub(' ', text.translate(APOSTROPHES).lower()).strip()


def compile_keyword_pattern(keywords):
    """Bir xil boshlanuvchi iboralarni bitta regex shoxiga birlashtiradi.

    Faqat mos kelishi tekshiriladi, shuning uchun qisqa ibora topilsa uning
    uzunroq variantlarini yana tekshirishga ehtiyoj yo'q.
    """
    root = {}
    for keyword in keywords:
        node = root
        for char in normalize_filter_text(keyword):
            node = node.setdefault(char, {})
        node[None] = True

    def render(node):
        if None in node:
            return ''
        branches = [re.escape(char) + render(child) for char, child in node.items()]
        if len(branches) == 1:
            return branches[0]
        return '(?:' + '|'.join(branches) + ')'

    # Matn bir marta kichik harfga o'tadi; har shoxda IGNORECASE ishlamaydi.
    return re.compile(render(root))


KEYWORDS_RE = compile_keyword_pattern(KEYWORDS)


def matches_keywords(text):
    return bool(text and KEYWORDS_RE.search(normalize_filter_text(text)))

# =================== TELEFON REGEX ===================
PHONE_RE = re.compile(
    r'(?<![\d+])(?:\+?998[ \t().-]*)?'
    r'\(?[1-9]\d\)?[ \t.-]*\d{3}[ \t.-]*\d{2}[ \t.-]*\d{2}(?!\d)'
)
DIGITS_RE = re.compile(r'\D')


def normalize_phone(raw):
    digits = DIGITS_RE.sub('', raw)
    if digits.startswith('998') and len(digits) == 12:
        return '+' + digits
    if len(digits) == 9:
        return '+998' + digits
    return None


def normalize_profile_phone(raw):
    """Telegram profilida raqam xalqaro formatda keladi; boshqa davlat ham saqlanadi."""
    if not raw:
        return None
    phone = normalize_phone(raw)
    if phone:
        return phone
    digits = DIGITS_RE.sub('', raw)
    if 7 <= len(digits) <= 15 and digits[0] != '0':
        return '+' + digits
    return None


def get_username(user):
    """Foydalanuvchi username'ini qaytaradi.

    Telegram endi bitta akkauntda bir nechta username bo'lishiga ruxsat beradi.
    Bunday hollarda eski `.username` maydoni bo'sh (None) bo'lib qolishi mumkin,
    lekin haqiqiy username `.usernames` ro'yxatida turadi. Aynan shu sabab
    ba'zida username bor bo'lsa ham bot uni "Berkitilgan" deb ko'rsatgan.
    """
    uname = getattr(user, 'username', None)
    if uname:
        return uname
    usernames = getattr(user, 'usernames', None)
    if usernames:
        for u in usernames:
            if getattr(u, 'active', False) and getattr(u, 'username', None):
                return u.username
    return None


def build_message_link(chat_id, chat_username, msg_id):
    """Xabarga to'g'ridan-to'g'ri o'tadigan havolani tuzadi.

    - Ochiq (username'li) guruh/kanal bo'lsa -> https://t.me/username/msg_id
    - Yopiq (username'siz) super-guruh/kanal bo'lsa -> https://t.me/c/ID/msg_id
      (bu havola faqat shu guruh a'zosi bo'lgan akkauntlarda ochiladi)
    - Oddiy (eski turdagi) guruhlarda xabarga to'g'ridan-to'g'ri havola bo'lmaydi.
    """
    if chat_username:
        return f"https://t.me/{chat_username}/{msg_id}"
    chat_id_str = str(chat_id)
    if chat_id_str.startswith('-100'):
        internal_id = chat_id_str[4:]
        return f"https://t.me/c/{internal_id}/{msg_id}"
    return None


# =================== KESH VA METADATA ===================
CACHE_TTL = 1800
MAX_SENDER_CACHE = 8000
MAX_CHAT_CACHE = 4000
METADATA_TIMEOUT = 0.35  # Kam uchraydigan tarmoq so'rovi e'lonni ushlab qolmasin.
MAX_BODY_UNITS = 1800
GROUP_REFRESH_INTERVAL = 60
GROUP_REFRESH_TIMEOUT = 120


class TTLCache:
    """Chegaralangan LRU kesh: joy tugaganda faqat eng eski yozuv o'chadi."""

    def __init__(self, maxsize, ttl=CACHE_TTL):
        self.maxsize = maxsize
        self.ttl = ttl
        self.data = OrderedDict()

    def get(self, key):
        entry = self.data.get(key)
        if entry is None:
            return None
        expires, value = entry
        if expires <= time.monotonic():
            del self.data[key]
            return None
        self.data.move_to_end(key)
        return value

    def put(self, key, value):
        self.data[key] = (time.monotonic() + self.ttl, value)
        self.data.move_to_end(key)
        while len(self.data) > self.maxsize:
            self.data.popitem(last=False)


CHAT_CACHE = TTLCache(MAX_CHAT_CACHE)
SENDER_CACHE = TTLCache(MAX_SENDER_CACHE)
METADATA_REQUESTS = {}
TARGET_ENTITIES = {}
SKIPPED_CHATS = frozenset(SKIP_CHAT_IDS) | frozenset(TARGET_CHAT_IDS)
MONITORED_CHAT_IDS = set()
FLOW_COUNTS = Counter()
DELIVERY_READY = None
RICH_SENDER = None


def create_rich_sender():
    token = os.getenv('RICH_BOT_TOKEN', '').strip()
    return RichMessageSender(token) if token else None


def chat_info_from_entity(chat):
    return {
        'title': getattr(chat, 'title', None) or 'Guruh',
        'username': get_username(chat),
    }


def sender_info_from_entity(sender, sender_id, cached=None):
    display_name = ' '.join(part for part in (
        getattr(sender, 'first_name', None), getattr(sender, 'last_name', None),
    ) if part).strip() or getattr(sender, 'title', None) or 'Foydalanuvchi'
    info = {
        'id': sender_id,
        'is_user': isinstance(sender, User),
        'username': get_username(sender),
        'phone': getattr(sender, 'phone', None),
        'display_name': display_name,
        'input_user': InputUser(sender_id, sender.access_hash)
        if isinstance(sender, User) and sender.access_hash is not None and not sender.min else None,
    }
    if cached:
        # Qisqa entity to'liq keshdagi mavjud aloqa ma'lumotini yo'qotmasin.
        if not normalize_profile_phone(info['phone']):
            info['phone'] = cached.get('phone')
        if getattr(sender, 'min', False) and not info['username']:
            info['username'] = cached.get('username')
        if display_name == 'Foydalanuvchi':
            info['display_name'] = cached.get('display_name') or display_name
        if info['input_user'] is None:
            info['input_user'] = cached.get('input_user')
    return info


async def resolve_metadata(event, kind, key):
    """Bir odam/guruh uchun parallel kelgan xabarlar bitta so'rovni kutadi."""
    request_key = (kind, key)
    task = METADATA_REQUESTS.get(request_key)
    if task is None:
        async def fetch():
            try:
                getter = event.get_chat if kind == 'chat' else event.get_sender
                return await asyncio.wait_for(getter(), timeout=METADATA_TIMEOUT)
            except Exception as exc:
                logger.debug('Metadata olinmadi: %s %s: %s', kind, key, exc)
                return None
            finally:
                METADATA_REQUESTS.pop(request_key, None)

        task = asyncio.create_task(fetch())
        METADATA_REQUESTS[request_key] = task
    return await asyncio.shield(task)


async def get_chat_info(event):
    chat = getattr(event, 'chat', None)
    cached = CHAT_CACHE.get(event.chat_id)
    if chat is not None and not getattr(chat, 'min', False):
        info = chat_info_from_entity(chat)
        CHAT_CACHE.put(event.chat_id, info)
        return info
    if cached:
        return cached
    resolved = await resolve_metadata(event, 'chat', event.chat_id)
    if resolved is not None:
        info = chat_info_from_entity(resolved)
        CHAT_CACHE.put(event.chat_id, info)
        return info
    return chat_info_from_entity(chat)


async def get_sender_info(event):
    sender_id = event.sender_id
    if sender_id is None:
        return None
    sender = getattr(event, 'sender', None)
    cached = SENDER_CACHE.get(sender_id)
    if sender is not None and not getattr(sender, 'min', False):
        info = sender_info_from_entity(sender, sender_id, cached)
        SENDER_CACHE.put(sender_id, info)
        return info
    if cached:
        if sender is not None:
            info = sender_info_from_entity(sender, sender_id, cached)
            SENDER_CACHE.put(sender_id, info)
            return info
        return cached
    resolved = await resolve_metadata(event, 'sender', sender_id)
    if resolved is not None:
        info = sender_info_from_entity(resolved, sender_id)
        SENDER_CACHE.put(sender_id, info)
        return info
    if sender is not None:
        return sender_info_from_entity(sender, sender_id)
    # Username/telefon olinmasa ham, shaxsiy profil havolasi saqlanadi.
    return {
        'id': sender_id, 'is_user': sender_id > 0,
        'username': None, 'phone': None,
    }


def shorten(text, max_units):
    """Emoji va boshqa UTF-16 juftliklarini buzmasdan qisqartiradi."""
    encoded = text.encode('utf-16-le')
    if len(encoded) <= max_units * 2:
        return text
    return encoded[:(max_units - 1) * 2].decode('utf-16-le', errors='ignore').rstrip() + '…'


# Yo'nalish faqat matndan, tarmoq so'rovisiz aniqlanadi.
ROUTE_PLACES = {
    'Toshkent': ('toshkent', 'tashkent', 'toshken', 'toshket', 'tosh', 'tow', 'тошкент', 'ташкент', 'тош'),
    'Yunusobod': ('yunusobod', 'yunsobod', 'yunusobot', 'yunsobot', 'yunusabad',
                  'юнусобод', 'юнсобод', 'юнусобот', 'юнсобот', 'юнусабад'),
    'Rishton': ('rishton', 'rishoton', 'риштон', 'риштан'),
    'Qo‘qon': ("qo'qon", 'qoqon', 'qoqan', 'қўқон', 'қоқон', 'коканд'),
    'Farg‘ona': ("farg'ona", 'fargona', 'фарғона', 'фаргона', 'фергана'),
    'Bog‘dod': ("bog'dod", "bag'dod", 'bogdod', 'bagdod', 'боғдод', 'бағдод', 'багдод'),
    'Buvayda': ('buvayda', 'бувайда'),
    'Uchko‘prik': ("uchko'prik", 'uchkoprik', 'учкўприк', 'учкуприк'),
    'Andijon': ('andijon', 'андижон', 'андижан'),
    'Namangan': ('namangan', 'наманган'),
    'Marg‘ilon': ("marg'ilon", 'margilon', 'марғилон', 'маргилон'),
    'Chirchiq': ('chirchiq', 'чирчиқ', 'чирчик'),
    'Gazalkent': ("g'azalkent", 'gazalkent', 'ғазалкент', 'газалкент'),
    'Qibray': ('qibray', 'қибрай', 'кибрай'),
    'Yangiyo‘l': ("yangiyo'l", 'yangiyol', 'yangiyul', 'янгийўл', 'янгиюл'),
    'Zangiota': ('zangiota', 'зангиота'),
    'Amirsoy': ('amirsoy', 'амирсой'),
    'Yangiqo‘rg‘on': ("yangiqo'rg'on", 'yangiqorgon', 'янгиқўрғон', 'янгикургон'),
    'Samarqand': ('samarqand', 'samarkand', 'самарқанд', 'самарканд'),
    'Buxoro': ('buxoro', 'бухоро', 'бухара'),
    'Jizzax': ('jizzax', 'жиззах'),
    'Guliston': ('guliston', 'гулистон'),
    'Qarshi': ('qarshi', 'қарши', 'карши'),
    'Termiz': ('termiz', 'термиз'),
    'Navoiy': ('navoiy', 'навоий'),
    'Nukus': ('nukus', 'нукус'),
    'Urganch': ('urganch', 'урганч'),
    'Xiva': ('xiva', 'хива'),
}
ROUTE_ALIASES = {alias: name for name, aliases in ROUTE_PLACES.items() for alias in aliases}
ROUTE_PLACE_RE = re.compile(
    r'(?<!\w)(?P<place>' + '|'.join(re.escape(alias) for alias in sorted(ROUTE_ALIASES, key=len, reverse=True))
    + r')(?:\s*(?P<suffix>dan|ga|ka|дан|тан|га|ка))?(?!\w)'
)
ROUTE_SEPARATOR_RE = re.compile(r'[\s→➡➜➔↔\-–—>»/,|:]*')


def extract_route(text):
    normalized = normalize_filter_text(text)
    matches = list(ROUTE_PLACE_RE.finditer(normalized))
    source = destination = None
    for match in matches:
        name = ROUTE_ALIASES[match['place']]
        if match['suffix'] in ('dan', 'дан', 'тан') and source is None:
            source = name
        elif match['suffix'] in ('ga', 'ka', 'га', 'ка') and destination is None:
            destination = name
    if source and destination and source != destination:
        return f'{source} → {destination}'
    for first, second in zip(matches, matches[1:]):
        # Ketma-ket yozilgan ikki manzil: Toshkent → Rishton / Toshkent Rishton.
        if first['suffix'] or second['suffix']:
            continue
        start, end = ROUTE_ALIASES[first['place']], ROUTE_ALIASES[second['place']]
        if start != end and ROUTE_SEPARATOR_RE.fullmatch(normalized[first.end():second.start()]):
            return f'{start} → {end}'
    if destination and not source:
        return f'→ {destination}'
    if source and not destination:
        return f'{source} → …'
    return None


LARGE_PASSENGER_COUNT_RE = re.compile(
    r'(?<!\w)(?:[34]\s*(?:-?\s*(?:ta|та)\s*)?'
    r'|(?:uch(?:ta)?|to[\x27‘’ʻʼ`]?rt(?:ta)?|уч(?:та)?|т[ўу]рт(?:та)?)\s+)'
    r'(?:odam|kishi(?:miz)?|kiwi|одам|киши(?:миз)?)(?!\w)',
    re.IGNORECASE,
)


def choose_confidence(text):
    """So'ralgan tasodifiy ko'rsatkich; haqiqiy ishonchlilik o'lchovi emas."""
    return randint(30, 60) if LARGE_PASSENGER_COUNT_RE.search(text) else randint(70, 100)


def announcement_fields(text, sender_info, post_author=None):
    # Asl mazmun va ajratilgan xatboshilar saqlanadi; ortiqcha bo'sh joylar qisqaradi.
    body = '\n'.join(line.strip() for line in text.splitlines()).strip()
    body = re.sub(r'\n{3,}', '\n\n', body)

    phone = normalize_profile_phone(sender_info.get('phone')) if sender_info else None
    if not phone:
        for match in PHONE_RE.finditer(text):
            phone = normalize_phone(match.group())
            if phone:
                break
    profile_url = None
    username = sender_info.get('username') if sender_info else None
    if sender_info:
        owner_display = shorten(sender_info.get('display_name') or 'Foydalanuvchi', 100)
        if username:
            profile_url = f'https://t.me/{username}'
        elif sender_info.get('is_user') and sender_info.get('id'):
            profile_url = f"tg://user?id={sender_info['id']}"
    else:
        owner_display = shorten(post_author, 64) if post_author else 'Anonim (guruh nomidan)'

    return shorten(body, MAX_BODY_UNITS), phone, owner_display, profile_url


def format_rich_announcement(text, sender_info, post_author=None):
    body, phone, owner_display, profile_url = announcement_fields(text, sender_info, post_author)
    return build_rich_message(body, phone, owner_display, profile_url, choose_confidence(text))


def format_announcement(text, chat_id, msg_id, chat_info, sender_info, post_author=None):
    """Token sozlanmagan holatdagi oddiy HTML ko'rinishi; RichMessage deb ko'rsatilmaydi."""
    body, phone, owner_display, profile_url = announcement_fields(text, sender_info, post_author)
    owner_display = escape(owner_display)

    if profile_url:
        owner_display = f'<a href="{escape(profile_url, quote=True)}">{owner_display}</a>'
    lines = [
        '✅ <b>Yo‘lovchi xabari</b>',
        '',
        '📝 <b>Matn:</b>',
        '',
        '<b>' + escape(body) + '</b>',
        '',
        '📞 <b>Telefon:</b> ' + (escape(phone) if phone else 'Berkitilgan'),
        '',
        f'👤 <b>Mijoz:</b> {owner_display}',
    ]
    if profile_url:
        lines.extend(['', f'💬 <a href="{escape(profile_url, quote=True)}">Profilga o‘tish</a>'])
    lines.extend([
        '', '<a href="https://t.me/habarchi_super_bot">AVTO XABARCHI BOT</a>',
        '', f'🎯 <b>Ishonch:</b> {choose_confidence(text)}%',
    ])
    return '\n'.join(lines)


# =================== HANDLER ===================
def prepare_profile_mention(message_text, sender_info, event):
    """Username yo'q bo'lsa, nik havolasi uchun tayyor InputUser ishlatiladi.

    Oddiy HTML parser ID'ni keshdan topolmasa havolani o'chirishi mumkin.
    Manba xabari/profilidagi ma'lumotdan foydalanish qo'shimcha RPC talab qilmaydi.
    """
    if not sender_info or not sender_info.get('is_user') or sender_info.get('username'):
        return message_text, {'parse_mode': 'html'}
    input_user = sender_info.get('input_user')
    if input_user is None:
        input_sender = getattr(event, 'input_sender', None)
        if isinstance(input_sender, InputPeerUser):
            input_user = InputUser(input_sender.user_id, input_sender.access_hash)
        elif isinstance(input_sender, InputPeerUserFromMessage):
            input_user = InputUserFromMessage(input_sender.peer, input_sender.msg_id, input_sender.user_id)
    if input_user is None:
        input_chat = getattr(event, 'input_chat', None)
        if input_chat is not None:
            input_user = InputUserFromMessage(input_chat, event.id, sender_info['id'])
    if input_user is None:
        # Sessiyadagi odatiy ID yechimi qoladi; taxminiy access_hash ishlatilmaydi.
        return message_text, {'parse_mode': 'html'}
    plain, entities = telegram_html.parse(message_text)
    profile_url = f"tg://user?id={sender_info['id']}"
    for index, entity in enumerate(entities):
        if isinstance(entity, MessageEntityTextUrl) and entity.url == profile_url:
            entities[index] = InputMessageEntityMentionName(entity.offset, entity.length, input_user)
    return plain, {'parse_mode': None, 'formatting_entities': entities}


async def observe_update(update):
    FLOW_COUNTS['updates'] += 1


async def handler(event):
    FLOW_COUNTS['messages'] += 1
    if not (event.is_group or event.is_channel):
        return
    FLOW_COUNTS['group_messages'] += 1
    if event.chat_id in SKIPPED_CHATS:
        FLOW_COUNTS['skipped'] += 1
        return
    text = event.raw_text
    if not matches_keywords(text):
        return
    FLOW_COUNTS['matched'] += 1
    try:
        # Start paytida kelgan mos xabarlar manzil tayyor bo'lguncha saqlanadi.
        if DELIVERY_READY is not None:
            await DELIVERY_READY.wait()
        if not TARGET_ENTITIES:
            raise RuntimeError('Yuborish manzillari tayyor emas')
        post_author = getattr(event.message, 'post_author', None)
        if RICH_SENDER is not None:
            # Bu dizaynda guruh ma'lumoti kerak emas: metadata so'rovi ham qilinmaydi.
            sender_info = await get_sender_info(event)
            rich_message = format_rich_announcement(text, sender_info, post_author)
            results = await asyncio.gather(*(
                RICH_SENDER.send(target_id, rich_message) for target_id in TARGET_ENTITIES
            ), return_exceptions=True)
        else:
            chat_info, sender_info = await asyncio.gather(get_chat_info(event), get_sender_info(event))
            message_text = format_announcement(text, event.chat_id, event.id, chat_info, sender_info, post_author)
            message_text, formatting = prepare_profile_mention(message_text, sender_info, event)
            # InputPeer oldindan topilgan: har e'londa manzilni SQLite'dan izlamaydi.
            results = await asyncio.gather(*(
                client.send_message(entity, message_text, **formatting, link_preview=False)
                for entity in TARGET_ENTITIES.values()
            ), return_exceptions=True)
        for target_id, result in zip(TARGET_ENTITIES, results):
            if isinstance(result, Exception):
                FLOW_COUNTS['errors'] += 1
                logger.error('E’lon yuborilmadi: manzil=%s, xabar=%s/%s: %s',
                             target_id, event.chat_id, event.id, result)
            else:
                FLOW_COUNTS['sent'] += 1
        # Har e'londa konsolga yozish katta oqimda ortiqcha I/O qiladi.
        logger.debug('E’lon qayta ishlandi: %s/%s', event.chat_id, event.id)
    except Exception:
        FLOW_COUNTS['errors'] += 1
        logger.exception('E’lonni qayta ishlashda xatolik: %s/%s', event.chat_id, event.id)


# =================== START ===================
async def warm_up_cache():
    discovered = set()
    async for dialog in client.iter_dialogs(ignore_migrated=True):
        entity = dialog.entity
        if isinstance(entity, (Channel, Chat)):
            CHAT_CACHE.put(dialog.id, chat_info_from_entity(entity))
            if dialog.id not in SKIPPED_CHATS:
                discovered.add(dialog.id)
    added = discovered - MONITORED_CHAT_IDS
    MONITORED_CHAT_IDS.clear()
    MONITORED_CHAT_IDS.update(discovered)
    if added:
        logger.info('Nazoratga %s ta guruh/kanal qo‘shildi', len(added))
    return len(discovered)


async def request_update_sync():
    try:
        # Telethon'ning rasmiy catch_up metodi update farqlarini so'raydi.
        await client.catch_up()
    except Exception:
        logger.exception('Telegram yangilanishlarini qayta so‘rashda xatolik')


def log_flow_status():
    logger.info(
        'Oqim: update=%s, xabar=%s, guruh_xabari=%s, chetlatilgan=%s, '
        'mos=%s, yuborilgan=%s, xato=%s; nazorat=%s ta guruh/kanal',
        FLOW_COUNTS['updates'], FLOW_COUNTS['messages'], FLOW_COUNTS['group_messages'],
        FLOW_COUNTS['skipped'], FLOW_COUNTS['matched'], FLOW_COUNTS['sent'],
        FLOW_COUNTS['errors'], len(MONITORED_CHAT_IDS),
    )


async def cache_refresher():
    while True:
        await asyncio.sleep(GROUP_REFRESH_INTERVAL)
        try:
            count = await asyncio.wait_for(warm_up_cache(), timeout=GROUP_REFRESH_TIMEOUT)
            logger.info('Guruhlar yangilandi: %s ta; navbatdagi tekshiruv %s soniyada',
                        count, GROUP_REFRESH_INTERVAL)
        except Exception:
            logger.exception('Kesh yangilashda xatolik')
        await request_update_sync()
        log_flow_status()


async def main():
    global client, DELIVERY_READY, RICH_SENDER
    client = TelegramClient(
        'taxi_session', api_id, api_hash,
        sequential_updates=False, receive_updates=True, auto_reconnect=True,
    )
    DELIVERY_READY = asyncio.Event()
    TARGET_ENTITIES.clear()
    FLOW_COUNTS.clear()
    # Tinglovchilar ulanishdan avval qo'shiladi: start paytidagi xabar ham yo'qolmaydi.
    client.add_event_handler(observe_update, events.Raw())
    client.add_event_handler(handler, events.NewMessage())
    refresher = None
    try:
        RICH_SENDER = create_rich_sender()
        if RICH_SENDER is not None:
            account = await RICH_SENDER.check_access(TARGET_CHAT_IDS)
            logger.info('RichMessage yuborish yoqildi: @%s', account.get('username', account['id']))
        else:
            logger.warning('RICH_BOT_TOKEN sozlanmagan: oddiy HTML yuboriladi. RichMessage uchun serverga token qo‘ying.')
        await client.start()
        count = None
        for target_id in dict.fromkeys(TARGET_CHAT_IDS):
            if RICH_SENDER is not None:
                TARGET_ENTITIES[target_id] = target_id
                continue
            try:
                TARGET_ENTITIES[target_id] = await client.get_input_entity(target_id)
            except ValueError:
                # Yangi sessiyada ID/access_hash hali saqlanmagan bo'lishi mumkin.
                count = await asyncio.wait_for(warm_up_cache(), timeout=GROUP_REFRESH_TIMEOUT)
                TARGET_ENTITIES[target_id] = await client.get_input_entity(target_id)
        DELIVERY_READY.set()
        # Keshni to'ldirish davomida ham kelgan e'lonlar qayta ishlanadi.
        try:
            if count is None:
                count = await asyncio.wait_for(warm_up_cache(), timeout=GROUP_REFRESH_TIMEOUT)
            logger.info('Taxi bot ishga tushdi: %s ta guruh/kanal; yangilash har %s soniyada',
                        count, GROUP_REFRESH_INTERVAL)
        except Exception:
            logger.exception('Boshlang‘ich kesh to‘lmadi; bot ishlashda davom etadi')
        await request_update_sync()
        refresher = asyncio.create_task(cache_refresher(), name='group_refresher')
        await client.run_until_disconnected()
    finally:
        tasks = list(METADATA_REQUESTS.values())
        if refresher is not None:
            tasks.append(refresher)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        try:
            if RICH_SENDER is not None:
                await RICH_SENDER.aclose()
        finally:
            await client.disconnect()
            DELIVERY_READY = None
            RICH_SENDER = None


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    with suppress(KeyboardInterrupt):
        asyncio.run(main())
