# Taxi e’lonlarini saralash

Telethon sessiyasi a’zo bo‘lgan guruh va kanallardan kalit so‘zlarga mos e’lonlarni `TARGET_CHAT_IDS` manzillariga yuboradi. Shaxsiy chatlar, `SKIP_CHAT_IDS` va qabul qiluvchi guruhlar tekshirilmaydi.

## Ishga tushirish

```powershell
python -m pip install -r requirements.txt
python botTaxi.py
```

Birinchi ulanishda Telegram telefon raqami va kirish kodi so‘raladi. Sessiya fayli shu papkada saqlanadi. Guruh ID va API sozlamalari `botTaxi.py` ichida.

## E’lon ko‘rinishi

```text
🚖 ✨ YANGI E’LON TOPILDI
━━━━━━━━━━━━━━━━━━

📝 E’LON MATNI
Toshkent → Rishton
2 kishi bor, hozirga mashina kerak.

📍 Guruh: Toshkent – Rishton

👤 E’lon egasi: @username

📞 Telefon: +998901234567

━━━━━━━━━━━━━━━━━━

💬 Profilga o‘tish

📨 Xabarga o‘tish
```

“Profilga o‘tish” va “Xabarga o‘tish” alohida bosiladigan havolalar sifatida yuboriladi. Username alohida qatorda ko‘rsatiladi; username yoki telefon ma’lum bo‘lmasa “Berkitilgan” yoziladi. Username bo‘lmasa ham shaxsiy profil ID orqali ochiladi. Guruh nomidan anonim yozilgan xabarda shaxsiy profil havolasi mavjud bo‘lmasligi mumkin. E’lon matni 1800 UTF-16 birligidan oshsa qisqaradi; topilgan telefon alohida saqlanadi, to‘liq matn asl xabar havolasidan ochiladi. Oddiy eski guruhlarda Telegram xabarga havola bermaydi.

## Tezlik

- 511 ta ibora umumiy boshlanishlari birlashtirilgan regex orqali tekshiriladi. Katta/kichik harf, ortiqcha bo‘sh joy, yangi qator va turli apostroflar hisobga olinadi.
- Xabarda mavjud guruh/profil ma’lumoti yoki LRU kesh ishlatiladi. Kesh to‘lganda faqat eng eski yozuv chiqadi.
- Bir xil profil uchun parallel so‘rovlar birlashtiriladi. Yetishmagan metadata uchun kutish `METADATA_TIMEOUT = 0.35` soniya bilan chegaralangan. Shu vaqtda javob kelmasa username/profil telefoni chiqmasligi mumkin; matndagi telefon, profil ID havolasi va asl xabar havolasi saqlanadi.
- Yuborish manzillari boshida `InputPeer` sifatida tayyorlanadi. Mos kelmagan xabarlar metadata so‘ramaydi. Mos e’lonlar va turli manzillarga yuborish parallel bajariladi.
- Har e’londa konsolga yozish o‘chirilgan; xatolar odatdagidek yoziladi. Telegramning kutish cheklovlari Telethon orqali bajariladi.

## Tekshirish

Telegramga ulanmasdan ishlaydi:

```powershell
python -m unittest discover -s tests -v
python benchmark_filter.py
```

Benchmark eski va yangi filtrni bir xil, takrorlanadigan 1000 ta namunaviy xabarda solishtiradi; besh urinishning medianasini chiqaradi. Bu mahalliy filtrlash o‘lchovi. Telegramga yetib borish vaqti internet, server va Telegram cheklovlariga ham bog‘liq.
