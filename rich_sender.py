"""RichMessage yuborish: filtrdan mustaqil, qayta ishlatiladigan HTTP ulanishi."""
import asyncio
import logging
import string

import httpx


BOT_URL = 'https://t.me/habarchi_super_bot'


def build_rich_message(body, phone, display_name, profile_url, confidence):
    def row(text, url=None, *, style=None):
        button = {'text': text}
        if url:
            button['url'] = url
        else:
            button['disabled'] = {}
        if style:
            button['style'] = style
        # align berilmasa tugma butun qatorni egallaydi; center esa tor pill qiladi.
        return {'type': 'buttons', 'buttons': [button]}

    return {'blocks': [
        {'type': 'paragraph', 'text': {'type': 'bold', 'text': '✅ Yo‘lovchi xabari'}},
        {'type': 'paragraph', 'text': [
            {'type': 'bold', 'text': '📝 Matn:'}, '\n\n', {'type': 'bold', 'text': body},
        ]},
        # Oddiy bo'sh matn serverda qisqarishi mumkin; bu belgi bitta bo'sh satrni saqlaydi.
        {'type': 'paragraph', 'text': '\u2800'},
        # Raqam oddiy matn: tugma ham, copy/code formati ham emas.
        {'type': 'paragraph', 'text': [
            {'type': 'bold', 'text': '📞 Telefon:'}, ' ' + (phone or 'Berkitilgan'),
        ]},
        row('👤 Mijoz: ' + display_name, profile_url),
        row('💬 Profilga o‘tish' if profile_url else '💬 Profil mavjud emas', profile_url),
        row('🤖 AVTO XABARCHI BOT', BOT_URL),
        row(f'🎯 Ishonch: {confidence}%', style='success'),
    ]}


class RichSendError(RuntimeError):
    """Token yoki so'rov URL'ini logga chiqarmaydigan yuborish xatosi."""


class RichMessageSender:
    def __init__(self, token, *, http_client=None):
        token = token.strip()
        bot_id, separator, secret = token.partition(':')
        allowed = string.ascii_letters + string.digits + '_-'
        if (not separator or not bot_id.isascii() or not bot_id.isdigit()
                or not secret or any(char not in allowed for char in secret)):
            raise ValueError('RICH_BOT_TOKEN formati noto‘g‘ri; BotFather tokenini tekshiring')
        self._token = token
        self._base_url = f'https://api.telegram.org/bot{token}/'
        self._owns_client = http_client is None
        self._http = http_client or httpx.AsyncClient(
            timeout=httpx.Timeout(15, connect=5, pool=5),
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
        )
        # httpx INFO so'rov URL'ini yozadi; Bot API URL'ida token bo'ladi.
        logging.getLogger('httpx').setLevel(logging.WARNING)
        logging.getLogger('httpcore').setLevel(logging.WARNING)

    async def _request(self, method, payload):
        for attempt in range(2):
            try:
                response = await self._http.post(self._base_url + method, json=payload)
            except httpx.RequestError as exc:
                # Noaniq tarmoq xatosida qayta POST qilinmaydi: dublikat bo'lishi mumkin.
                raise RichSendError(f'Telegram bilan aloqa xatosi: {type(exc).__name__}') from None
            try:
                result = response.json()
            except ValueError:
                raise RichSendError(f'Telegram HTTP {response.status_code}: JSON javob kelmadi') from None
            if not isinstance(result, dict):
                raise RichSendError('Telegram javobi kutilgan formatda emas')
            if response.is_success and result.get('ok') is True:
                return result.get('result')
            code = result.get('error_code', response.status_code)
            parameters = result.get('parameters') or {}
            retry_after = parameters.get('retry_after') if isinstance(parameters, dict) else None
            if code == 429 and attempt == 0 and isinstance(retry_after, int) and retry_after > 0:
                # Faqat Telegram aniq rad etgan 429 so'rov qayta yuboriladi.
                await asyncio.sleep(retry_after)
                continue
            description = str(result.get('description', 'So‘rov bajarilmadi')).replace(self._token, '[redacted]')
            raise RichSendError(f'Telegram {code}: {description}')

    async def check_access(self, target_ids):
        account = await self._request('getMe', {})
        if not isinstance(account, dict) or not account.get('is_bot') or not account.get('id'):
            raise RichSendError('RICH_BOT_TOKEN uchun bot akkaunti tasdiqlanmadi')
        for target_id in dict.fromkeys(target_ids):
            chat = await self._request('getChat', {'chat_id': target_id})
            if not isinstance(chat, dict):
                raise RichSendError(f'Manzil ma’lumoti olinmadi: {target_id}')
            if chat.get('type') == 'private':
                continue
            member = await self._request('getChatMember', {'chat_id': target_id, 'user_id': account['id']})
            if not isinstance(member, dict):
                raise RichSendError(f'Bot a’zoligi aniqlanmadi: {target_id}')
            status = member.get('status')
            if status not in ('creator', 'administrator', 'member', 'restricted'):
                raise RichSendError(f'Yuboruvchi bot guruhga qo‘shilmagan: {target_id}')
            if status == 'restricted' and not (member.get('is_member') and member.get('can_send_messages')):
                raise RichSendError(f'Botga xabar yuborish ruxsati berilmagan: {target_id}')
            if chat.get('type') == 'channel':
                if status != 'creator' and not (status == 'administrator' and member.get('can_post_messages')):
                    raise RichSendError(f'Botga kanalda xabar chiqarish huquqi kerak: {target_id}')
            elif status == 'member' and (chat.get('permissions') or {}).get('can_send_messages') is False:
                raise RichSendError(f'Guruhda bot uchun xabar yuborish yopiq: {target_id}')
        return account

    async def send(self, target_id, rich_message):
        return await self._request('sendRichMessage', {'chat_id': target_id, 'rich_message': rich_message})

    async def aclose(self):
        if self._owns_client:
            await self._http.aclose()
