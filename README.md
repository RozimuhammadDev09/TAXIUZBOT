# Taxi e’lonlarini saralash

Telethon sessiyasi a’zo bo‘lgan guruh va kanallardan kalit so‘zlarga mos e’lonlarni `TARGET_CHAT_IDS` manzillariga yuboradi. Shaxsiy chatlar, `SKIP_CHAT_IDS` va qabul qiluvchi guruhlar tekshirilmaydi.

## Ishga tushirish

```powershell
python -m pip install -r requirements.txt
python botTaxi.py
```

Birinchi ulanishda Telegram telefon raqami va kirish kodi so‘raladi. Sessiya fayli shu papkada saqlanadi. Guruh ID va API sozlamalari `botTaxi.py` ichida.

## RichMessage’ni yoqish

1. BotFather orqali yuboruvchi bot oching va uni `TARGET_CHAT_IDS` dagi barcha guruh/kanallarga qo‘shing. Guruhda xabar yozish, kanalda esa admin va xabar chiqarish huquqi kerak.
2. Server boshqaruv panelining Variables/Environment bo‘limiga `RICH_BOT_TOKEN` nomi bilan BotFather tokenini kiriting. Tokenni Git’ga yoki chatga yubormang. `.env.example` faqat namuna; `.env` fayli avtomatik o‘qilmaydi.
3. `botTaxi.py` bilan birga yangi `rich_sender.py` faylini ham serverga joylang va jarayonni qayta ishga tushiring.

Muvaffaqiyatli ulansa logda `RichMessage yuborish yoqildi: @...` chiqadi. Ishga tushishda token, guruh a’zoligi va yuborish huquqlari tekshiriladi. Token sozlanmagan bo‘lsa ishlayotgan bot to‘xtab qolmasligi uchun oddiy HTML yuboriladi va logda `RICH_BOT_TOKEN sozlanmagan` ogohlantirishi chiqadi. Token bor-u, noto‘g‘ri bo‘lsa yoki bot guruhga qo‘shilmagan bo‘lsa, boshlanishda aniq xato beriladi.

Guruhlarni o‘qish eski Telethon sessiyasida qoladi; yuborish [Bot API sendRichMessage](https://core.telegram.org/bots/api#sendrichmessage) orqali bajariladi. Tugmalar `reply_markup` sifatida tashqariga emas, xabarning `blocks` qismiga joylashtiriladi.

## E’lon ko‘rinishi

```text
✅ Yo‘lovchi xabari

📝 Matn:
Toshkentdan Rishtonga 2 kishi bor, hozirga mashina kerak.

📞 Telefon: +998901234567

👤 Mijoz: Ali Valiyev          [xabar ichidagi tugma]

💬 Profilga o‘tish            [xabar ichidagi tugma]

🤖 AVTO XABARCHI BOT          [xabar ichidagi tugma]

🎯 Ishonch: 82%               [oxirgi, bosilmaydigan ko‘rsatkich]
```

Matn bold ko‘rinishda. Telefon alohida oddiy matn: copy tugmasi yoki `code` formati emas. Mijoz niki va “Profilga o‘tish” bir xil profilga, “AVTO XABARCHI BOT” esa `https://t.me/habarchi_super_bot` manziliga ochiladi. Username faqat profil havolasini qurishda ishlatiladi, alohida username tugmasi yoki “Xabarga o‘tish” tugmasi yo‘q. User ID matnda chiqarilmaydi. Username bo‘lmasa `tg://user?id=...` ishlatiladi; bunday profilning ochilishi [Telegram maxfiylik qoidalariga](https://core.telegram.org/bots/api#richmessagebutton) bog‘liq. Anonim profil bo‘lmasa tugmalar o‘chiq ko‘rsatiladi. Tugmalar qatorida `align` berilmaydi: standart rejim bitta tugmani butun qatorga yoyadi; `center` esa tor tugma hosil qiladi. Ichki yozuv va ranglarni Telegram ilovasi chizadi. Matn bilan telefon orasida alohida bo‘sh satr bloki (`U+2800`) bor.

Telefon profil, mavjud kesh yoki e’lon matnidan olinadi; uchalasida ham bo‘lmasa “Berkitilgan” yoziladi. [Telegram telefon maxfiyligi](https://core.telegram.org/type/privacykey) sabab botga berilmagan raqamni username/ID dan hisoblab chiqarib bo‘lmaydi. Matn avvalgidek 1800 UTF-16 birligidan oshsa qisqaradi.

“Ishonch” foydalanuvchi so‘ragan tasodifiy ko‘rsatkich, haqiqiy ishonchlilik bahosi emas: matnda 3 yoki 4 odam/kishi bo‘lsa 30–60%, qolganida 70–100%. Lotin/kirill, `3ta`, `4 ta`, `3 kishi`, `uchta`, `to‘rtta` kabi yozilishlar taniladi. Hisoblash mahalliy regex va bitta tasodifiy son tanlashdan iborat; yangi tarmoq so‘rovi qo‘shilmagan.

## Tezlik

Telefon raqami nusxa olish uchun `code` formatida emas, oddiy matnda chiqadi. Bo‘limlar orasida bitta bo‘sh qator bor.

- 558 ta takrorsiz ibora umumiy boshlanishlari birlashtirilgan regex orqali tekshiriladi. Katta/kichik harf, ortiqcha bo‘sh joy, yangi qator va turli apostroflar hisobga olinadi.
- Xabarda mavjud guruh/profil ma’lumoti yoki LRU kesh ishlatiladi. Kesh to‘lganda faqat eng eski yozuv chiqadi.
- Bir xil profil uchun parallel so‘rovlar birlashtiriladi. Yetishmagan metadata uchun kutish `METADATA_TIMEOUT = 0.35` soniya bilan chegaralangan. Shu vaqtda javob kelmasa ism/profil telefoni chiqmasligi mumkin; matndagi telefon va nik qatoridagi profil ID havolasi saqlanadi.
- RichMessage’da mavjud yuboruvchi ma’lumoti/keshi ishlatiladi; e’londa kerak bo‘lmagan guruh metadatasi so‘ralmaydi. Bitta payload barcha manzillarga parallel yuboriladi. Uzoq yashaydigan `httpx.AsyncClient` HTTP ulanishlarini qayta ishlatadi. Har bir manzilga bitta `sendRichMessage` so‘rovi ketadi; rasm yoki qo‘shimcha xabar yuborilmaydi. Tugmalar ishlashi uchun callback polling kerak emas.
- Oddiy HTML rejimida yuborish manzillari oldindan `InputPeer` sifatida tayyorlanadi. Mos kelmagan xabarlar metadata so‘ramaydi.
- Telegram 429 qaytarsa aynan ko‘rsatgan `retry_after` muddati bajarilib, bir marta qayta uriniladi. Natijasi noaniq tarmoq uzilishida avtomatik qayta POST qilinmaydi, chunki dublikat chiqishi mumkin. Xatolar manzil va manba xabar ID’si bilan logga yoziladi; token yozilmaydi. Pullik broadcast yoqilmaydi.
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
