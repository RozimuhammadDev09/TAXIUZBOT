import json
import traceback
import unittest
from collections import Counter
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from telethon.tl.types import User

import botTaxi as bot
from rich_sender import RichMessageSender, RichSendError


TOKEN = '123456:test_token_for_offline_tests'


def text_of(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ''.join(text_of(part) for part in value)
    return text_of(value.get('text', ''))


class RichLayoutTests(unittest.TestCase):
    def message(self, text='Toshkentdan Rishtonga 2 kishi bor', *, username='ali', phone='998901234567'):
        return bot.format_rich_announcement(text, {
            'id': 42, 'is_user': True, 'display_name': 'Ali <Valiyev> 🚕',
            'username': username, 'phone': phone,
        })

    def test_buttons_are_inside_blocks_and_forbidden_buttons_are_absent(self):
        message = self.message()
        self.assertEqual(set(message), {'blocks'})
        blocks = message['blocks']
        self.assertEqual(text_of(blocks[0]['text']), '✅ Yo‘lovchi xabari')
        self.assertEqual([block['type'] for block in blocks], ['paragraph'] * 4 + ['buttons'] * 4)
        buttons = [block['buttons'][0] for block in blocks if block['type'] == 'buttons']
        self.assertEqual(buttons[0]['text'], '👤 Mijoz: Ali <Valiyev> 🚕')
        self.assertEqual(buttons[1]['text'], '💬 Profilga o‘tish')
        self.assertEqual(buttons[2]['url'], 'https://t.me/habarchi_super_bot')
        for button in buttons:
            self.assertNotIn('Username', button['text'])
            self.assertNotIn('Xabarga', button['text'])
            self.assertNotIn('copy_text', button)
        self.assertNotIn('User ID', json.dumps(message))
        # center/left/right tor pill qiladi; maydonni tashlab ketish to'liq enli qatorni tanlaydi.
        self.assertTrue(all('align' not in block for block in blocks if block['type'] == 'buttons'))

    def test_phone_is_plain_paragraph_after_bold_body(self):
        blocks = self.message()['blocks']
        self.assertIn('Matn:\n\nToshkentdan Rishtonga 2 kishi bor', text_of(blocks[1]['text']))
        self.assertEqual(blocks[1]['text'][-1]['type'], 'bold')
        self.assertEqual(blocks[2], {'type': 'paragraph', 'text': '\u2800'})
        self.assertEqual(text_of(blocks[3]['text']), '📞 Telefon: +998901234567')
        self.assertNotIn('buttons', blocks[3])

    def test_both_profile_buttons_use_username_or_numeric_id(self):
        for username, url in (('ali', 'https://t.me/ali'), (None, 'tg://user?id=42')):
            blocks = self.message(username=username)['blocks']
            self.assertEqual(blocks[4]['buttons'][0]['url'], url)
            self.assertEqual(blocks[5]['buttons'][0]['url'], url)

    def test_confidence_is_last_and_does_not_require_callback_polling(self):
        with patch.object(bot, 'randint', return_value=47) as random_value:
            blocks = self.message('4 ta odam bor')['blocks']
        last = blocks[-1]['buttons'][0]
        self.assertEqual(last, {'text': '🎯 Ishonch: 47%', 'disabled': {}, 'style': 'success'})
        random_value.assert_called_once_with(30, 60)

    def test_literal_markup_unicode_and_long_text_remain_safe(self):
        text = '🚕 <b>odam bor</b> & 2 < 3'
        blocks = self.message(text)['blocks']
        self.assertEqual(blocks[1]['text'][-1]['text'], text)
        long_message = self.message('🚕' * 4096 + '\n91 151 34 16', phone=None)['blocks']
        body = long_message[1]['text'][-1]['text']
        self.assertLessEqual(len(body.encode('utf-16-le')) // 2, bot.MAX_BODY_UNITS)
        self.assertIn('…', body)
        self.assertIn('+998911513416', text_of(long_message[3]['text']))

    def test_unavailable_anonymous_profile_is_disabled_not_invented(self):
        blocks = bot.format_rich_announcement('odam bor', None, 'Admin')['blocks']
        self.assertEqual(blocks[4]['buttons'][0]['disabled'], {})
        self.assertEqual(blocks[5]['buttons'][0]['disabled'], {})
        self.assertNotIn('url', blocks[4]['buttons'][0])
        self.assertIn('Berkitilgan', text_of(blocks[3]['text']))


class RichHttpTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.requests = []
        self.responder = self.default_response
        self.http = httpx.AsyncClient(transport=httpx.MockTransport(self.respond))
        self.sender = RichMessageSender(TOKEN, http_client=self.http)

    async def asyncTearDown(self):
        await self.http.aclose()

    def respond(self, request):
        self.requests.append(request)
        return self.responder(request)

    def default_response(self, request):
        method = request.url.path.rsplit('/', 1)[-1]
        values = {
            'getMe': {'id': 123456, 'is_bot': True, 'username': 'offline_bot'},
            'getChat': {'id': -10099, 'type': 'supergroup'},
            'getChatMember': {'status': 'member'},
            'sendRichMessage': {'message_id': 73},
        }
        return httpx.Response(200, json={'ok': True, 'result': values[method]})

    async def test_one_post_sends_rich_message_without_inline_keyboard(self):
        message = bot.format_rich_announcement('odam bor', None)
        result = await self.sender.send(-10099, message)
        self.assertEqual(result, {'message_id': 73})
        self.assertEqual(len(self.requests), 1)
        request = self.requests[0]
        self.assertTrue(request.url.path.endswith('/sendRichMessage'))
        self.assertEqual(json.loads(request.content), {'chat_id': -10099, 'rich_message': message})
        self.assertNotIn('reply_markup', json.loads(request.content))

    async def test_startup_checks_bot_membership_and_channel_rights(self):
        account = await self.sender.check_access([-10099, -10099])
        self.assertEqual(account['username'], 'offline_bot')
        self.assertEqual([r.url.path.rsplit('/', 1)[-1] for r in self.requests], ['getMe', 'getChat', 'getChatMember'])

    async def test_missing_membership_and_channel_post_right_are_reported(self):
        for status in ('left', 'member'):
            def response(request):
                if request.url.path.endswith('/getChat'):
                    return httpx.Response(200, json={'ok': True, 'result': {'type': 'channel'}})
                if request.url.path.endswith('/getChatMember'):
                    return httpx.Response(200, json={'ok': True, 'result': {'status': status}})
                return self.default_response(request)
            self.responder = response
            with self.assertRaises(RichSendError):
                await self.sender.check_access([-10099])

    async def test_explicit_rate_limit_waits_then_retries_once(self):
        replies = [httpx.Response(429, json={'ok': False, 'error_code': 429, 'parameters': {'retry_after': 2}}),
                   httpx.Response(200, json={'ok': True, 'result': {'message_id': 73}})]
        self.responder = lambda request: replies.pop(0)
        with patch('rich_sender.asyncio.sleep', new=AsyncMock()) as sleep:
            await self.sender.send(-10099, {'blocks': []})
        sleep.assert_awaited_once_with(2)
        self.assertEqual(len(self.requests), 2)

    async def test_ambiguous_network_failure_is_not_retried_or_logged_with_token(self):
        def failure(request):
            raise httpx.ConnectError('URL contains ' + TOKEN, request=request)
        self.responder = failure
        try:
            await self.sender.send(-10099, {'blocks': []})
        except RichSendError as exc:
            self.assertNotIn(TOKEN, ''.join(traceback.format_exception(exc)))
        else:
            self.fail('Expected RichSendError')
        self.assertEqual(len(self.requests), 1)

    async def test_api_rejection_is_not_retried_and_redacts_token(self):
        self.responder = lambda request: httpx.Response(401, json={
            'ok': False, 'error_code': 401, 'description': 'Rejected ' + TOKEN,
        })
        with self.assertRaises(RichSendError) as result:
            await self.sender.send(-10099, {'blocks': []})
        self.assertNotIn(TOKEN, str(result.exception))
        self.assertIn('401', str(result.exception))
        self.assertEqual(len(self.requests), 1)

    async def test_non_json_failure_is_reported_without_response_body(self):
        self.responder = lambda request: httpx.Response(502, text='proxy failure ' + TOKEN)
        with self.assertRaises(RichSendError) as result:
            await self.sender.send(-10099, {'blocks': []})
        self.assertNotIn(TOKEN, str(result.exception))


class RichIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def event(self):
        return SimpleNamespace(
            chat_id=-1001234567890, sender_id=42, id=73, is_group=True, is_channel=True,
            raw_text='Toshkentdan Rishtonga 2 kishi bor 91 151 34 16',
            sender=User(id=42, first_name='Ali', username='ali'), chat=None,
            message=SimpleNamespace(post_author=None), get_chat=AsyncMock(), get_sender=AsyncMock(),
        )

    async def test_rich_branch_sends_to_all_targets_without_telethon_send_or_chat_fetch(self):
        rich = SimpleNamespace(send=AsyncMock())
        reader = SimpleNamespace(send_message=AsyncMock())
        event = self.event()
        with patch.object(bot, 'RICH_SENDER', rich), patch.object(bot, 'client', reader), \
                patch.object(bot, 'TARGET_ENTITIES', {11: 'peer1', 22: 'peer2'}), \
                patch.object(bot, 'SENDER_CACHE', bot.TTLCache(10)), \
                patch.object(bot, 'DELIVERY_READY', None), patch.object(bot, 'FLOW_COUNTS', Counter()):
            await bot.handler(event)
            self.assertEqual(bot.FLOW_COUNTS['sent'], 2)
        self.assertEqual(rich.send.await_count, 2)
        self.assertEqual([call.args[0] for call in rich.send.call_args_list], [11, 22])
        self.assertIs(rich.send.call_args_list[0].args[1], rich.send.call_args_list[1].args[1])
        reader.send_message.assert_not_awaited()
        event.get_chat.assert_not_awaited()
        event.get_sender.assert_not_awaited()

    async def test_one_rich_target_failure_does_not_block_other_target(self):
        rich = SimpleNamespace(send=AsyncMock(side_effect=[RichSendError('Forbidden'), {'message_id': 73}]))
        with patch.object(bot, 'RICH_SENDER', rich), patch.object(bot, 'TARGET_ENTITIES', {11: 11, 22: 22}), \
                patch.object(bot, 'SENDER_CACHE', bot.TTLCache(10)), patch.object(bot, 'DELIVERY_READY', None), \
                patch.object(bot, 'FLOW_COUNTS', Counter()):
            with self.assertLogs(bot.logger, level='ERROR'):
                await bot.handler(self.event())
            self.assertEqual(bot.FLOW_COUNTS['sent'], 1)
            self.assertEqual(bot.FLOW_COUNTS['errors'], 1)

    async def test_rich_startup_checks_access_and_closes_http_client(self):
        rich = SimpleNamespace(check_access=AsyncMock(return_value={'id': 123, 'username': 'offline_bot'}),
                               aclose=AsyncMock())
        reader = SimpleNamespace(start=AsyncMock(), disconnect=AsyncMock(), get_input_entity=AsyncMock(),
                                 add_event_handler=lambda *args: None, run_until_disconnected=AsyncMock(),
                                 catch_up=AsyncMock())
        with patch.object(bot, 'TelegramClient', return_value=reader), \
                patch.object(bot, 'create_rich_sender', return_value=rich), \
                patch.object(bot, 'TARGET_ENTITIES', {}), patch.object(bot, 'METADATA_REQUESTS', {}), \
                patch.object(bot, 'TARGET_CHAT_IDS', [-10099]), \
                patch.object(bot, 'warm_up_cache', new=AsyncMock(return_value=3)):
            await bot.main()
        rich.check_access.assert_awaited_once_with([-10099])
        rich.aclose.assert_awaited_once()
        reader.get_input_entity.assert_not_awaited()
        reader.disconnect.assert_awaited_once()
        self.assertIsNone(bot.RICH_SENDER)
