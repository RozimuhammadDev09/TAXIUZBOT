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
│
│ 📞 +998901234567
│
│ 📍 Toshkent → Rishton
╰─────────────────
```

Sarlavha va e’lon matni qalin (bold) ko‘rinishda yuboriladi. Username o‘rniga odamning Telegramdagi ko‘rinadigan ismi (niki) yoziladi; shu ismni bosganda username yoki ID orqali profil ochiladi. Username bo‘lmasa tayyor `InputUser` yoki manba xabariga asoslangan `InputUserFromMessage` mention ishlatiladi: ID keshda yo‘qligi uchun nik havolasi parserda o‘chib ketmaydi. Nik bilan telefon orasida bitta bo‘sh qator bor. Alohida profil/xabar havolasi va guruh nomi qatori chiqmaydi. Telefon profildan, mavjud keshdan yoki e’lon matnidan olinadi; hech qaysisida bo‘lmasa “Berkitilgan” yoziladi. [Telegram telefon maxfiyligi](https://core.telegram.org/type/privacykey) sabab botga berilmagan raqamni username/ID dan hisoblab chiqarib bo‘lmaydi. Yo‘nalish lotin/kirill matndagi tanilgan manzillar va `-dan`, `-ga` yoki strelka orqali mahalliy aniqlanadi; aniqlanmasa bu qator ham chiqmaydi. Yangi tarmoq so‘rovlari qo‘shilmagan. Anonim yuboruvchining shaxsiy profili bo‘lmasa havola chiqmaydi; ism olinmasa “Foydalanuvchi” yoziladi. E’lon matni avvalgidek 1800 UTF-16 birligidan oshsa qisqaradi, topilgan telefon alohida saqlanadi.

## Tezlik

Telefon raqami nusxa olish uchun `code` formatida emas, oddiy matnda chiqadi. Telefon va yo‘nalish orasida ham bitta bo‘sh qator bor. Matnda yo‘nalish aniqlanmasa yo‘nalish qatori chiqarilmaydi; “Yunsobod/Yunsobot” kabi yozilishlar “Yunusobod” sifatida taniladi.

- 558 ta takrorsiz ibora umumiy boshlanishlari birlashtirilgan regex orqali tekshiriladi. Katta/kichik harf, ortiqcha bo‘sh joy, yangi qator va turli apostroflar hisobga olinadi.
- Xabarda mavjud guruh/profil ma’lumoti yoki LRU kesh ishlatiladi. Kesh to‘lganda faqat eng eski yozuv chiqadi.
- Bir xil profil uchun parallel so‘rovlar birlashtiriladi. Yetishmagan metadata uchun kutish `METADATA_TIMEOUT = 0.35` soniya bilan chegaralangan. Shu vaqtda javob kelmasa ism/profil telefoni chiqmasligi mumkin; matndagi telefon va nik qatoridagi profil ID havolasi saqlanadi.
- Yuborish manzillari boshida `InputPeer` sifatida tayyorlanadi. Mos kelmagan xabarlar metadata so‘ramaydi. Mos e’lonlar va turli manzillarga yuborish parallel bajariladi.
- Har e’londa konsolga yozish o‘chirilgan; xatolar odatdagidek yoziladi. Telegramning kutish cheklovlari Telethon orqali bajariladi.

## Guruhlarni yangilash va server diagnostikasi

Guruh/kanallar ro‘yxati avvalgi 15 daqiqa o‘rniga har 60 soniyada qayta olinadi (`GROUP_REFRESH_INTERVAL`). Yangi qo‘shilgan guruh avtomatik keshga tushadi; handler guruhlar ro‘yxati bilan cheklanmaydi. Har tekshiruvdan so‘ng [Telethon catch_up](https://docs.telethon.dev/en/stable/modules/client.html#telethon.client.updates.UpdateMethods.catch_up) orqali o‘tkazib yuborilgan yangilanishlar qayta so‘raladi. Xabar tinglovchilari ulanishdan oldin qo‘shiladi; yuborish manzili tayyor bo‘lguncha mos xabarlar kutadi. Sessiya akkauntining o‘z xabarlari ham boshqa guruhlarda tekshiriladi, qabul qiluvchi guruh esa qayta yuborish halqasiga tushmasligi uchun chetlatiladi.

Server logida har yangilanishdan keyin `Oqim:` qatori chiqadi. Hisoblar ishga tushgandan beri jamlanadi:

- `update`: Telethon yetkazgan barcha yangilanishlar.
- `xabar`: yangi xabar hodisalari; `guruh_xabari`: guruh/kanaldagi xabarlar.
- `chetlatilgan`: SKIP yoki qabul qiluvchi guruhdagi xabarlar.
- `mos`: kalit so‘zga mos e’lonlar; `yuborilgan`: muvaffaqiyatli manzilga yuborishlar.
- `xato`: qayta ishlash/yuborish xatolari; xato tafsiloti alohida logga yoziladi.

Masalan, boshqa akkauntdan boshqa manba guruhga `Toshkentdan Rishtonga 2 kishi bor` yuborib, keyingi `Oqim:` qatorini tekshiring. `xabar` o‘zgarmasa update oqimi/sessiya tekshiriladi; `guruh_xabari` oshib, `mos` oshmasa matn/chetlatilgan guruhlar tekshiriladi; `mos` oshib, `yuborilgan` oshmasa yuborish xatosi yoki Telegramning kutish logini ko‘ring.

Telethon 1.40.0 dagi `Using async sessions support is an experimental feature` ogohlantirishi oddiy update preprocessing jarayonida ham chiqadi. Shu ogohlantirishni chiqaradigan haqiqiy Telethon preprocessing va dispatch yo‘li tarmoqsiz testda xabarni muvaffaqiyatli yuborish mockigacha yetkazadi; ogohlantirishning o‘zi to‘xtash sababi sifatida qabul qilinmaydi. Serverdagi aniq sabab yangi `Oqim:` va xatolik loglari bilan tekshiriladi.

## Tekshirish

Telegramga ulanmasdan ishlaydi:

```powershell
python -m unittest discover -s tests -v
python benchmark_filter.py
```

Benchmark eski va yangi filtrni bir xil, takrorlanadigan 1000 ta namunaviy xabarda solishtiradi; besh urinishning medianasini chiqaradi. Bu mahalliy filtrlash o‘lchovi. Telegramga yetib borish vaqti internet, server va Telegram cheklovlariga ham bog‘liq.
