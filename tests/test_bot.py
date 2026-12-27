import asyncio
import random
import re
import unittest
from collections import Counter
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from telethon.extensions import html
from telethon import TelegramClient, errors, events, utils
from telethon.sessions import MemorySession
from telethon.tl.types import (
    Channel, User, Message, PeerChannel, PeerUser, UpdateNewChannelMessage,
    InputPeerChannel, InputUser, InputUserFromMessage, InputMessageEntityMentionName,
)

import botTaxi as bot


def make_event(**overrides):
    values = dict(
        chat_id=-1001234567890, sender_id=42, id=7,
        is_group=True, is_channel=True,
        raw_text='Toshkentdan Rishtonga 2 kishi bor',
        chat=Channel(id=1234567890, title='Taxi & yo‘lovchi', photo=None, date=None),
        sender=User(id=42, first_name='Ali', last_name='Valiyev', username='test_user'),
        message=SimpleNamespace(post_author=None),
        get_chat=AsyncMock(), get_sender=AsyncMock(),
    )
    values.update(overrides)
    return SimpleNamespace(**values)


class FilterTests(unittest.TestCase):
    def test_every_existing_keyword_still_matches(self):
        for keyword in bot.KEYWORDS:
            with self.subTest(keyword=keyword):
                self.assertTrue(bot.matches_keywords(keyword))
                self.assertTrue(bot.matches_keywords(keyword.upper()))

    def test_matches_original_on_random_corpus(self):
        old = re.compile('|'.join(re.escape(k) for k in bot.KEYWORDS), re.I)
        rng = random.Random(42)
        words = 'Salom bugun ertaga yo‘l tez Toshkent Rishton arzon yangi'.split()
        for _ in range(1500):
            text = ' '.join(rng.choices(words, k=rng.randint(1, 30)))
            if rng.random() < 0.5:
                text += ' ' + rng.choice(bot.KEYWORDS)
            self.assertEqual(bool(old.search(text)), bot.matches_keywords(text), text)

    def test_spaces_newlines_and_apostrophes(self):
        for text in ('2 kishi\nbor', 'ODAM    BOR', 'o‘zimizdan kim bor', 'одам\tбор',
                     '1 KİSHİ BOR', '1 kıshı bor', 'maſhina kerak'):
            self.assertTrue(bot.matches_keywords(text), text)
        for text in ('', 'Salom akalar', 'Bugun ob-havo yaxshi'):
            self.assertFalse(bot.matches_keywords(text))


class FormatTests(unittest.TestCase):
    def format(self, text, **kwargs):
        return bot.format_announcement(
            text, -1001234567890, 7,
            {'title': 'Taxi <guruh> & yo‘l', 'username': None},
            kwargs.get('sender', {
                'id': 42, 'is_user': True, 'username': None,
                'phone': None, 'display_name': 'Ali <Valiyev> 🚕',
            }),
            kwargs.get('author'),
        )

    def test_html_is_escaped_and_links_survive_parsing(self):
        formatted = self.format('<b>odam bor</b> & 2 < 3\n\n+998 (90) 123-45-67')
        plain, entities = html.parse(formatted)
        self.assertIn('<b>odam bor</b> & 2 < 3', plain)
        self.assertNotIn('Taxi <guruh> & yo‘l', plain)
        self.assertIn('+998901234567', plain)
        self.assertIn('tg://user?id=42', formatted)
        self.assertIn('Ali <Valiyev> 🚕', plain)
        self.assertNotIn('https://t.me/c/', formatted)
        self.assertNotIn('Профилга ўтиш', plain)
        self.assertIn('Мижоз личкаси', plain)
        self.assertNotIn('Асл хабарга ўтиш', plain)
        self.assertTrue(entities)

    def test_long_emoji_text_fits_and_phone_is_retained(self):
        formatted = self.format('🚕' * 4096 + '\n33 123 45 67')
        plain, _ = html.parse(formatted)
        self.assertLess(len(plain.encode('utf-16-le')) // 2, 4096)
        self.assertIn('…', plain)
        self.assertIn('+998331234567', plain)

    def test_phones_and_invalid_long_numbers(self):
        for raw in ('+998 90 123 45 67', '998901234567', '90-123-45-67', '331234567',
                    '+998 (90) 123-45-67', '90.123.45.67'):
            self.assertIsNotNone(bot.normalize_phone(raw))
            self.assertIsNotNone(bot.PHONE_RE.search(raw))
        for raw in ('9989012345678', '1234567890123456', '+1998901234567'):
            self.assertIsNone(bot.normalize_phone(raw))
            self.assertIsNone(bot.PHONE_RE.search(raw))
        self.assertIn('+998901234567', self.format('+998901234567\n2 kishi bor'))

    def test_phone_next_to_passenger_count_is_not_hidden(self):
        for text in ('+998901234567 2 kishi bor', '90 123 45 67 2 kishi bor',
                     'odam bor +998(90)123-45-67', 'odam bor 90.123.45.67'):
            plain, _ = html.parse(self.format(text))
            self.assertIn('+998901234567', plain, text)
            self.assertNotIn('Беркитилган', plain, text)

    def test_available_profile_phone_is_not_hidden(self):
        for phone, expected in (('998901234567', '+998901234567'),
                                ('77011234567', '+77011234567')):
            plain, _ = html.parse(self.format('odam bor', sender={
                'id': 42, 'is_user': True, 'username': None,
                'phone': phone, 'display_name': 'Ali',
            }))
            self.assertIn(expected, plain)
            self.assertNotIn('Беркитилган', plain)

    def test_contact_rows_have_blank_lines(self):
        plain, _ = html.parse(self.format('odam bor'))
        self.assertIn('👤 Мижоз: Ali <Valiyev> 🚕\n\n📞 Телефон:', plain)
        self.assertNotIn('Username:', plain)

    def test_phone_is_plain_text_without_copy_code_formatting(self):
        formatted = self.format('odam bor 91 151 34 16')
        plain, entities = html.parse(formatted)
        self.assertIn('📞 Телефон: +998911513416', plain)
        self.assertNotIn('<code>', formatted)
        self.assertFalse(any(type(entity).__name__ == 'MessageEntityCode' for entity in entities))

    def test_phone_and_customer_message_have_blank_line_in_new_layout(self):
        plain, _ = html.parse(self.format('Yangiqorgondan Yunsobotga 1ta odam bor 91 151 34 16'))
        self.assertIn('📞 Телефон: +998911513416\n\n📝 Матн:', plain)
        self.assertNotIn('╭', plain)

    def test_private_basic_group_has_no_fake_message_link(self):
        self.assertIsNone(bot.build_message_link(-123, None, 7))
        self.assertEqual(bot.build_message_link(-100123, 'taxi', 7), 'https://t.me/taxi/7')

    def test_original_contact_rows_and_anonymous_author_are_preserved(self):
        plain, _ = html.parse(self.format('odam bor', sender=None, author='Ali <admin>'))
        self.assertIn('📞 Телефон: Беркитилган', plain)
        self.assertIn('Ali <admin>', plain)
        self.assertNotIn('Мижоз личкаси', plain)

    def test_nickname_private_chat_username_and_bot_links(self):
        formatted = self.format('odam bor', sender={
            'id': 42, 'is_user': True, 'username': 'test_user', 'phone': None,
            'display_name': 'Ali Valiyev',
        })
        plain, entities = html.parse(formatted)
        self.assertIn('👤 Мижоз: Ali Valiyev', plain)
        self.assertNotIn('Username:', plain)
        self.assertNotIn('@test_user', plain)
        self.assertNotIn('Профилга ўтиш', plain)
        self.assertIn('https://t.me/test_user', formatted)
        linked_labels = [
            plain.encode('utf-16-le')[entity.offset * 2:(entity.offset + entity.length) * 2].decode('utf-16-le')
            for entity in entities if getattr(entity, 'url', None)
        ]
        self.assertEqual(linked_labels, ['Ali Valiyev', 'Мижоз личкаси', 'АВТО ХАБАРЧИ БОТ'])
        urls = [entity.url for entity in entities if getattr(entity, 'url', None)]
        self.assertEqual(urls[:2], ['https://t.me/test_user'] * 2)
        self.assertEqual(urls[-1], 'https://t.me/habarchi_super_bot')
        self.assertNotIn('User ID', plain)

    def test_new_layout_labels_are_bold_and_message_is_preserved(self):
        text = '  Toshkentdan Rishtonga\n\n\n2 kishi bor. <tezroq>  🚕\nМатн: хабар  '
        plain, entities = html.parse(self.format(text))
        bold_labels = [
            plain.encode('utf-16-le')[entity.offset * 2:(entity.offset + entity.length) * 2].decode('utf-16-le')
            for entity in entities if type(entity).__name__ == 'MessageEntityBold'
        ]
        self.assertIn('Янги заказ', bold_labels)
        self.assertIn('Матн:', bold_labels)
        self.assertIn(f'Матн:\n\n{text}\n\n👤 Мижоз личкаси', plain)
        self.assertNotIn('User ID', plain)
        quote_labels = [
            plain.encode('utf-16-le')[entity.offset * 2:(entity.offset + entity.length) * 2].decode('utf-16-le')
            for entity in entities if type(entity).__name__ == 'MessageEntityBlockquote'
        ]
        self.assertEqual(quote_labels, [])
        self.assertIn(text, bold_labels)
        self.assertNotIn('Мижоз хабари:', plain)

    def test_nickname_without_username_links_by_id(self):
        formatted = self.format('odam bor')
        plain, _ = html.parse(formatted)
        self.assertIn('tg://user?id=42', formatted)
        self.assertIn('Ali <Valiyev> 🚕', plain)

    def test_profile_links_exclude_original_message_link(self):
        for username, phone in (
            (None, None), ('test_user', None),
            (None, '998901234567'), ('test_user', '998901234567'),
        ):
            with self.subTest(username=username, phone=phone):
                formatted = self.format('odam bor', sender={
                    'id': 42, 'is_user': True, 'username': username,
                    'phone': phone, 'display_name': 'Ali',
                })
                plain, entities = html.parse(formatted)
                self.assertNotIn('Асл хабарга ўтиш', plain)
                self.assertIn('Мижоз личкаси', plain)
                profile_url = f'https://t.me/{username}' if username else 'tg://user?id=42'
                urls = [e.url for e in entities if getattr(e, 'url', None)]
                self.assertEqual(urls.count(profile_url), 2)

    def test_phone_in_message_suppresses_original_message_fallback(self):
        for text in ('odam bor +998901234567', '91 151 34 16 2 kishi bor'):
            formatted = self.format(text, sender=None)
            self.assertNotIn('Мижоз личкаси', formatted)
            self.assertNotIn('Асл хабарга ўтиш', formatted)

    def test_original_message_fallback_uses_public_source_username(self):
        formatted = bot.format_announcement(
            'odam bor', -1001234567890, 73,
            {'title': 'Taxi', 'username': 'source_taxi'},
            None, post_author='Ali',
        )
        plain, entities = html.parse(formatted)
        encoded = plain.encode('utf-16-le')
        links = {
            encoded[e.offset * 2:(e.offset + e.length) * 2].decode('utf-16-le'): e.url
            for e in entities if getattr(e, 'url', None)
        }
        self.assertEqual(links['Асл хабарга ўтиш'], 'https://t.me/source_taxi/73')
        self.assertNotIn('Мижоз личкаси', links)
        self.assertNotIn('Ali', links)

    def test_sender_entity_supplies_telegram_display_name(self):
        info = bot.sender_info_from_entity(make_event().sender, 42)
        self.assertEqual(info['display_name'], 'Ali Valiyev')
        channel = make_event().chat
        self.assertEqual(bot.sender_info_from_entity(channel, -100123)['display_name'], channel.title)

    def test_group_row_is_removed_without_affecting_route(self):
        plain, _ = html.parse(self.format('odam bor'))
        self.assertNotIn('Гуруҳ:', plain)
        self.assertNotIn('Taxi <guruh>', plain)
        self.assertNotIn('📍', plain)
        with_route, _ = html.parse(self.format('Toshkentdan Rishtonga odam bor'))
        self.assertIn('Матн:\n\nToshkentdan Rishtonga odam bor', with_route)

    def test_only_active_secondary_username(self):
        user = SimpleNamespace(username=None, usernames=[
            SimpleNamespace(username='old_name', active=False),
            SimpleNamespace(username='current_name', active=True),
        ])
        self.assertEqual(bot.get_username(user), 'current_name')


class ConfidenceTests(unittest.TestCase):
    def test_three_and_four_passengers_use_30_to_60_in_both_scripts(self):
        for text in (
            '4 ta odam bor', '3ta odam bor', '3 odam bor', '4kishi bor',
            '3 kishimiz', '4-та одам бор', '3 киши бор',
            'uchta odam bor', 'to‘rtta kishi bor', 'учта одам бор', 'тўртта киши бор',
        ):
            with self.subTest(text=text):
                for endpoint in (0, 1):
                    with patch.object(bot, 'randint', side_effect=lambda low, high: (low, high)[endpoint]):
                        self.assertEqual(bot.choose_confidence(text), (30, 60)[endpoint])

    def test_other_text_uses_70_to_100_without_matching_phone_digits(self):
        for text in ('odam bor', '1 kishi bor', '2 ta odam bor', '34 ta odam bor',
                     'telefon +998934123456', '3 ta mashina bor'):
            with self.subTest(text=text):
                with patch.object(bot, 'randint', return_value=82) as random_value:
                    self.assertEqual(bot.choose_confidence(text), 82)
                    random_value.assert_called_once_with(70, 100)

    def test_visible_percentage_uses_the_requested_range(self):
        with patch.object(bot, 'randint', return_value=47) as random_value:
            formatted = bot.format_announcement(
                'Toshkentga 4 ta odam bor', -1001, 7,
                {'title': 'Guruh', 'username': None},
                {'id': 42, 'is_user': True, 'username': None, 'display_name': 'Ali', 'phone': None},
            )
        plain, entities = html.parse(formatted)
        self.assertIn('Ишонч: 47%', plain)
        self.assertNotIn('User ID', plain)
        self.assertEqual(sum(getattr(entity, 'url', None) == 'tg://user?id=42' for entity in entities), 2)
        random_value.assert_called_once_with(30, 60)


class RouteTests(unittest.TestCase):
    def test_routes_follow_suffixes_in_both_scripts(self):
        for text, expected in (
            ('Toshkentdan Rishtonga 2 kishi bor', 'Toshkent → Rishton'),
            ('Rishtonga Toshkentdan odam bor', 'Toshkent → Rishton'),
            ('ТОШКЕНТДАН РИШТОНГА одам бор', 'Toshkent → Rishton'),
            ('Farg‘onadan Qo‘qonga pochta bor', 'Farg‘ona → Qo‘qon'),
            ('Toshkent dan Rishton ga 2 kishi bor', 'Toshkent → Rishton'),
            ('Yangiqorgondan Yunsobotga 1ta odam bor', 'Yangiqo‘rg‘on → Yunusobod'),
            ('Yunusoboddan Rishtonga odam bor', 'Yunusobod → Rishton'),
            ('Янгиқўрғондан Юнусободга одам бор', 'Yangiqo‘rg‘on → Yunusobod'),
        ):
            self.assertEqual(bot.extract_route(text), expected, text)

    def test_explicit_route_separators(self):
        for text in ('Toshkent → Rishton', 'Toshkent - Rishton', 'Toshkent\nRishton'):
            self.assertEqual(bot.extract_route(text), 'Toshkent → Rishton')

    def test_unknown_or_unrelated_locations_do_not_invent_route(self):
        for text in ('odam bor', 'Toshkentlik haydovchilar Rishtonlik odamlar',
                     'Toshkent yaxshi shahar Rishton ham yaxshi'):
            self.assertIsNone(bot.extract_route(text), text)
        self.assertEqual(bot.extract_route('Rishtonga odam bor'), '→ Rishton')


class CacheTests(unittest.TestCase):
    def test_lru_evicts_one_entry_and_preserves_recent_entries(self):
        cache = bot.TTLCache(2)
        cache.put(1, 'one')
        cache.put(2, 'two')
        self.assertEqual(cache.get(1), 'one')
        cache.put(3, 'three')
        self.assertIsNone(cache.get(2))
        self.assertEqual(cache.get(1), 'one')

    def test_expiration_uses_monotonic_time(self):
        with patch.object(bot.time, 'monotonic', return_value=10):
            cache = bot.TTLCache(2, ttl=5)
            cache.put(1, 'one')
        with patch.object(bot.time, 'monotonic', return_value=16):
            self.assertIsNone(cache.get(1))


class HandlerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = SimpleNamespace(send_message=AsyncMock(), get_input_entity=AsyncMock())
        self.patches = [
            patch.object(bot, 'client', self.client),
            patch.object(bot, 'CHAT_CACHE', bot.TTLCache(10)),
            patch.object(bot, 'SENDER_CACHE', bot.TTLCache(10)),
            patch.object(bot, 'METADATA_REQUESTS', {}),
            patch.object(bot, 'TARGET_ENTITIES', {-10099: 'input_peer'}),
            patch.object(bot, 'DELIVERY_READY', None),
            patch.object(bot, 'FLOW_COUNTS', Counter()),
        ]
        for item in self.patches:
            item.start()

    async def asyncTearDown(self):
        for item in reversed(self.patches):
            item.stop()

    async def test_fast_path_never_fetches_metadata(self):
        event = make_event()
        await bot.handler(event)
        event.get_chat.assert_not_awaited()
        event.get_sender.assert_not_awaited()
        self.client.send_message.assert_awaited_once()
        self.assertEqual(self.client.send_message.call_args.args[0], 'input_peer')
        self.assertIn('Ali Valiyev</a>', self.client.send_message.call_args.args[1])
        self.assertNotIn('@test_user', self.client.send_message.call_args.args[1])

    async def test_unmatched_private_skipped_and_target_chats_do_no_io(self):
        for values in (
            {'raw_text': 'Salom'}, {'is_group': False, 'is_channel': False},
            {'chat_id': bot.TARGET_CHAT_IDS[0]},
        ):
            event = make_event(**values)
            await bot.handler(event)
            event.get_sender.assert_not_awaited()
        self.client.send_message.assert_not_awaited()

    async def test_cache_avoids_network_for_missing_entities(self):
        await bot.handler(make_event())
        event = make_event(chat=None, sender=None)
        await bot.handler(event)
        event.get_chat.assert_not_awaited()
        event.get_sender.assert_not_awaited()

    async def test_sparse_sender_does_not_erase_known_phone(self):
        sender = User(id=42, first_name='Ali', phone='998901234567', username='ali')
        await bot.get_sender_info(make_event(sender=sender))
        sparse = User(id=42, first_name='Ali', username='ali')
        event = make_event(sender=sparse)
        info = await bot.get_sender_info(event)
        self.assertEqual(info['phone'], '998901234567')
        event.get_sender.assert_not_awaited()
        plain, _ = html.parse(bot.format_announcement(
            'odam bor', event.chat_id, event.id, {'title': 'Guruh', 'username': None}, info,
        ))
        self.assertNotIn('Беркитилган', plain)
        self.assertIn('+998901234567', plain)

    async def test_min_sender_merges_new_phone_and_retains_known_username(self):
        await bot.get_sender_info(make_event(sender=User(id=42, first_name='Ali', username='ali')))
        event = make_event(sender=User(id=42, first_name='Ali', phone='998901234567', min=True))
        info = await bot.get_sender_info(event)
        self.assertEqual(info['username'], 'ali')
        self.assertEqual(info['phone'], '998901234567')
        event.get_sender.assert_not_awaited()

    async def test_username_missing_uses_known_user_without_resolving_id_again(self):
        event = make_event(sender=User(id=42, access_hash=123456, first_name='Ali', phone='998901234567'))
        await bot.handler(event)
        call = self.client.send_message.call_args
        self.assertIsNone(call.kwargs['parse_mode'])
        mentions = [e for e in call.kwargs['formatting_entities'] if isinstance(e, InputMessageEntityMentionName)]
        self.assertEqual(len(mentions), 2)
        self.assertIsInstance(mentions[0].user_id, InputUser)
        self.assertEqual(mentions[0].user_id.user_id, 42)
        self.assertEqual(mentions[0].user_id.access_hash, 123456)
        self.assertIn('+998901234567', call.args[1])
        event.get_sender.assert_not_awaited()

    async def test_id_only_profile_uses_source_message_when_no_access_hash(self):
        event = make_event(
            sender=User(id=42, first_name='Ali'),
            input_chat=InputPeerChannel(1234567890, 123456),
        )
        await bot.handler(event)
        entities = self.client.send_message.call_args.kwargs['formatting_entities']
        mentions = [e for e in entities if isinstance(e, InputMessageEntityMentionName)]
        self.assertEqual(len(mentions), 2)
        for mention in mentions:
            self.assertIsInstance(mention.user_id, InputUserFromMessage)
            self.assertEqual(mention.user_id.user_id, 42)
            self.assertEqual(mention.user_id.msg_id, event.id)
            self.assertEqual(mention.user_id.peer, event.input_chat)
        event.get_sender.assert_not_awaited()

    async def test_metadata_timeout_still_delivers_with_profile(self):
        async def slow():
            await asyncio.sleep(1)
        event = make_event(chat=None, sender=None, input_chat=InputPeerChannel(1234567890, 123456),
                           get_chat=AsyncMock(side_effect=slow), get_sender=AsyncMock(side_effect=slow))
        with patch.object(bot, 'METADATA_TIMEOUT', 0.01):
            await bot.handler(event)
        self.client.send_message.assert_awaited_once()
        call = self.client.send_message.call_args
        self.assertIn('Фойдаланувчи', call.args[1])
        mentions = [e for e in call.kwargs['formatting_entities'] if isinstance(e, InputMessageEntityMentionName)]
        self.assertEqual(len(mentions), 2)
        self.assertTrue(all(e.user_id.user_id == 42 for e in mentions))
        self.assertFalse(bot.METADATA_REQUESTS)

    async def test_min_sender_resolves_missing_chat_for_both_mentions(self):
        source = InputPeerChannel(1234567890, 123456)
        event = make_event(
            sender=User(id=42, first_name='Ali', min=True, access_hash=456),
            get_sender=AsyncMock(return_value=None),
            get_input_chat=AsyncMock(return_value=source),
        )
        await bot.handler(event)
        event.get_input_chat.assert_awaited_once()
        call = self.client.send_message.call_args
        plain = call.args[1].encode('utf-16-le')
        mentions = [e for e in call.kwargs['formatting_entities'] if isinstance(e, InputMessageEntityMentionName)]
        labels = [plain[2 * e.offset:2 * (e.offset + e.length)].decode('utf-16-le') for e in mentions]
        self.assertEqual(labels, ['Ali', 'Мижоз личкаси'])
        self.assertNotIn('Асл хабарга ўтиш', call.args[1])
        self.assertTrue(all(e.user_id == InputUserFromMessage(source, event.id, 42) for e in mentions))

    async def test_missing_chat_uses_session_profile_or_original_message(self):
        event = make_event(sender=User(id=42, first_name='Ali'))
        self.client.get_input_entity.side_effect = [utils.get_input_peer(InputUser(42, 123)), ValueError()]
        await bot.handler(event)
        await bot.handler(event)
        first, second = self.client.send_message.await_args_list
        mentions = [e for e in first.kwargs['formatting_entities'] if isinstance(e, InputMessageEntityMentionName)]
        self.assertEqual([e.user_id for e in mentions], [InputUser(42, 123)] * 2)
        self.assertNotIn('Асл хабарга ўтиш', first.args[1])
        self.assertIn('Асл хабарга ўтиш', second.args[1])
        self.assertIn('https://t.me/c/1234567890/7', second.args[1])
        self.assertNotIn('tg://user?', second.args[1])
        self.assertNotIn('Мижоз личкаси', second.args[1])

    async def test_rejected_mention_retries_only_failed_target_with_profile_phone(self):
        event = make_event(sender=User(id=42, first_name='Ali', access_hash=123, phone='998901234567'))

        async def reject_mention(entity, text, **kwargs):
            if entity == 'one' and 'formatting_entities' in kwargs:
                raise errors.EntityMentionUserInvalidError(None)

        self.client.send_message.side_effect = reject_mention
        with patch.object(bot, 'TARGET_ENTITIES', {1: 'one', 2: 'two'}):
            await bot.handler(event)
        calls = self.client.send_message.await_args_list
        self.assertEqual(len(calls), 3)
        first, retry = [call for call in calls if call.args[0] == 'one']
        self.assertIn('formatting_entities', first.kwargs)
        plain, entities = html.parse(retry.args[1])
        self.assertEqual(plain, first.args[1])
        self.assertEqual(sum(getattr(e, 'url', None) == 'https://t.me/+998901234567' for e in entities), 2)
        self.assertEqual(bot.FLOW_COUNTS['sent'], 2)
        self.assertEqual(bot.FLOW_COUNTS['errors'], 0)

    async def test_concurrent_metadata_requests_are_coalesced(self):
        async def fetch():
            await asyncio.sleep(0.01)
            return User(id=42, username='test_user')
        event = make_event(sender=None, get_sender=AsyncMock(side_effect=fetch))
        results = await asyncio.gather(*(bot.get_sender_info(event) for _ in range(20)))
        event.get_sender.assert_awaited_once()
        self.assertTrue(all(result['username'] == 'test_user' for result in results))

    async def test_one_failed_target_does_not_block_another(self):
        self.client.send_message.side_effect = [RuntimeError('Forbidden'), None]
        with patch.object(bot, 'TARGET_ENTITIES', {1: 'one', 2: 'two'}):
            with self.assertLogs(bot.logger, level='ERROR'):
                await bot.handler(make_event())
        self.assertEqual(self.client.send_message.await_count, 2)
        self.assertEqual(bot.FLOW_COUNTS['sent'], 1)
        self.assertEqual(bot.FLOW_COUNTS['errors'], 1)

    async def test_startup_message_waits_until_targets_are_ready(self):
        ready = asyncio.Event()
        with patch.object(bot, 'DELIVERY_READY', ready):
            task = asyncio.create_task(bot.handler(make_event()))
            await asyncio.sleep(0)
            self.client.send_message.assert_not_awaited()
            ready.set()
            await task
        self.client.send_message.assert_awaited_once()

    async def test_real_telethon_dispatch_handles_incoming_and_own_group_messages(self):
        # Haqiqiy EventBuilder/dispatch, tarmoqqa ulanmaydi va sessiya faylini ochmaydi.
        real = TelegramClient(MemorySession(), 12345, '0' * 32)
        real._mb_entity_cache.set_self_user(100, False, 0)
        real.send_message = AsyncMock()
        real.add_event_handler(bot.observe_update, events.Raw())
        real.add_event_handler(bot.handler, events.NewMessage())
        channel = make_event().chat
        channel.megagroup = True
        sender = make_event().sender
        with patch.object(bot, 'client', real):
            for outgoing in (False, True):
                message = Message(
                    id=7, peer_id=PeerChannel(channel.id),
                    date=datetime.now(timezone.utc), message='Toshkentdan Rishtonga 2 kishi bor',
                    from_id=PeerUser(sender.id), out=outgoing,
                )
                update = UpdateNewChannelMessage(message, pts=1, pts_count=1)
                # Serverdagi aynan shu warning oddiy preprocessing vaqtida chiqadi.
                with self.assertWarnsRegex(UserWarning, 'Using async sessions support'):
                    prepared = await utils.maybe_async(real._preprocess_updates([update], [sender], [channel]))
                self.assertEqual(prepared, [update])
                await real._dispatch_update(update)
        self.assertEqual(real.send_message.await_count, 2)
        self.assertEqual(bot.FLOW_COUNTS['updates'], 2)
        self.assertEqual(bot.FLOW_COUNTS['messages'], 2)
        self.assertEqual(bot.FLOW_COUNTS['matched'], 2)
        self.assertEqual(bot.FLOW_COUNTS['sent'], 2)


class RefreshTests(unittest.IsolatedAsyncioTestCase):
    async def test_new_group_is_discovered_on_the_next_refresh(self):
        first = make_event().chat
        second = Channel(id=111222333, title='Yangi guruh', photo=None, date=None, megagroup=True)
        scans = [[SimpleNamespace(id=-1001234567890, entity=first)], [
            SimpleNamespace(id=-1001234567890, entity=first),
            SimpleNamespace(id=-100111222333, entity=second),
        ]]

        async def dialogs(**kwargs):
            self.assertTrue(kwargs['ignore_migrated'])
            for dialog in scans.pop(0):
                yield dialog

        with patch.object(bot, 'client', SimpleNamespace(iter_dialogs=dialogs)), \
                patch.object(bot, 'CHAT_CACHE', bot.TTLCache(10)), \
                patch.object(bot, 'MONITORED_CHAT_IDS', set()):
            self.assertEqual(await bot.warm_up_cache(), 1)
            self.assertEqual(await bot.warm_up_cache(), 2)
            self.assertIn(-100111222333, bot.MONITORED_CHAT_IDS)
            self.assertEqual(bot.CHAT_CACHE.get(-100111222333)['title'], 'Yangi guruh')

    async def test_refresh_repeats_every_60_seconds_and_requests_updates(self):
        warm = AsyncMock(side_effect=[1, 2])
        sync = AsyncMock()
        sleep = AsyncMock(side_effect=[None, None, asyncio.CancelledError()])
        with patch.object(bot.asyncio, 'sleep', sleep), \
                patch.object(bot, 'warm_up_cache', warm), \
                patch.object(bot, 'request_update_sync', sync), \
                patch.object(bot, 'log_flow_status') as status:
            with self.assertRaises(asyncio.CancelledError):
                await bot.cache_refresher()
        self.assertEqual(warm.await_count, 2)
        self.assertEqual(sync.await_count, 2)
        self.assertEqual(status.call_count, 2)
        self.assertTrue(all(call.args == (60,) for call in sleep.call_args_list))

    async def test_failed_refresh_still_syncs_updates_and_reports_flow(self):
        with patch.object(bot.asyncio, 'sleep', AsyncMock(side_effect=[None, asyncio.CancelledError()])), \
                patch.object(bot, 'warm_up_cache', AsyncMock(side_effect=RuntimeError('Network error'))), \
                patch.object(bot, 'request_update_sync', AsyncMock()) as sync, \
                patch.object(bot, 'log_flow_status') as status:
            with self.assertLogs(bot.logger, level='ERROR'), self.assertRaises(asyncio.CancelledError):
                await bot.cache_refresher()
        sync.assert_awaited_once()
        status.assert_called_once()


class StartupTests(unittest.IsolatedAsyncioTestCase):
    async def check_startup(self, *, needs_dialogs=False, cache_failure=False):
        fake = SimpleNamespace(
            start=AsyncMock(), disconnect=AsyncMock(),
            get_input_entity=AsyncMock(return_value='ready_peer'),
            add_event_handler=Mock(), run_until_disconnected=AsyncMock(),
            catch_up=AsyncMock(),
        )
        if needs_dialogs:
            fake.get_input_entity.side_effect = [ValueError('Missing entity'), 'ready_peer']

        async def started():
            self.assertEqual(fake.add_event_handler.call_count, 2)

        fake.start.side_effect = started
        warm = AsyncMock(return_value=3)
        if cache_failure:
            warm.side_effect = RuntimeError('Dialog scan failed')
        with patch.object(bot, 'client', None), \
                patch.object(bot, 'TelegramClient', return_value=fake), \
                patch.object(bot, 'TARGET_ENTITIES', {}), \
                patch.object(bot, 'METADATA_REQUESTS', {}), \
                patch.object(bot, 'warm_up_cache', warm):
            await bot.main()
            self.assertEqual(bot.TARGET_ENTITIES[bot.TARGET_CHAT_IDS[0]], 'ready_peer')
        warm.assert_awaited_once()
        self.assertEqual(fake.add_event_handler.call_count, 2)
        listener = fake.add_event_handler.call_args_list[1].args[1]
        self.assertIsNone(listener.incoming)
        self.assertIsNone(listener.outgoing)
        fake.catch_up.assert_awaited_once()
        fake.run_until_disconnected.assert_awaited_once()
        fake.disconnect.assert_awaited_once()
        self.assertEqual(fake.get_input_entity.await_count, 2 if needs_dialogs else 1)

    async def test_cached_target_starts_and_disconnects_cleanly(self):
        await self.check_startup()

    async def test_new_session_resolves_target_after_loading_dialogs(self):
        await self.check_startup(needs_dialogs=True)

    async def test_dialog_scan_failure_does_not_stop_ready_bot(self):
        with self.assertLogs(bot.logger, level='ERROR'):
            await self.check_startup(cache_failure=True)


if __name__ == '__main__':
    unittest.main()
