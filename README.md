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
🚕 TAXI • YANGI ZAKAZ

Toshkentdan Rishtonga
2 kishi bor, hozirga mashina kerak.

╭─────────────────
│ 👤 Ali Valiyev
│ 📞 +998901234567
│ 📍 Toshkent → Rishton
╰─────────────────
```

Sarlavha va e’lon matni qalin (bold) ko‘rinishda yuboriladi. Username o‘rniga odamning Telegramdagi ko‘rinadigan ismi (niki) yoziladi; shu ismni bosganda username yoki ID orqali profil ochiladi. Alohida “Profilga o‘tish” va “Xabarga o‘tish” yozuvlari chiqmaydi. Telefon bo‘lmasa “Berkitilgan” yoziladi. Yo‘nalish lotin/kirill matndagi tanilgan manzillar va `-dan`, `-ga` yoki strelka orqali mahalliy aniqlanadi; aniqlanmasa guruh nomi ko‘rsatiladi. Yangi tarmoq so‘rovlari qo‘shilmagan. Anonim yuboruvchining shaxsiy profili bo‘lmasa havola chiqmaydi; ism olinmasa “Foydalanuvchi” yoziladi. E’lon matni avvalgidek 1800 UTF-16 birligidan oshsa qisqaradi, topilgan telefon alohida saqlanadi.

## Tezlik

- 511 ta ibora umumiy boshlanishlari birlashtirilgan regex orqali tekshiriladi. Katta/kichik harf, ortiqcha bo‘sh joy, yangi qator va turli apostroflar hisobga olinadi.
- Xabarda mavjud guruh/profil ma’lumoti yoki LRU kesh ishlatiladi. Kesh to‘lganda faqat eng eski yozuv chiqadi.
- Bir xil profil uchun parallel so‘rovlar birlashtiriladi. Yetishmagan metadata uchun kutish `METADATA_TIMEOUT = 0.35` soniya bilan chegaralangan. Shu vaqtda javob kelmasa ism/profil telefoni chiqmasligi mumkin; matndagi telefon va nik qatoridagi profil ID havolasi saqlanadi.
- Yuborish manzillari boshida `InputPeer` sifatida tayyorlanadi. Mos kelmagan xabarlar metadata so‘ramaydi. Mos e’lonlar va turli manzillarga yuborish parallel bajariladi.
- Har e’londa konsolga yozish o‘chirilgan; xatolar odatdagidek yoziladi. Telegramning kutish cheklovlari Telethon orqali bajariladi.

## Tekshirish

Telegramga ulanmasdan ishlaydi:

```powershell
python -m unittest discover -s tests -v
python benchmark_filter.py
```

Benchmark eski va yangi filtrni bir xil, takrorlanadigan 1000 ta namunaviy xabarda solishtiradi; besh urinishning medianasini chiqaradi. Bu mahalliy filtrlash o‘lchovi. Telegramga yetib borish vaqti internet, server va Telegram cheklovlariga ham bog‘liq.
