"""Hourly dhikr scheduling, restart safety and Arabic audio routing."""
import datetime as dt
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('devos_dhikr_notifier_test', ROOT / 'components/islamic/notifier.py')
n = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n)


class DhikrTests(unittest.TestCase):
    def test_saved_cycle_survives_restart_and_daily_updates(self):
        import json
        with tempfile.TemporaryDirectory() as home, patch.object(n, 'dhikr_state_path', return_value=str(Path(home)/'state.json')):
            path = Path(n.dhikr_state_path())
            path.write_text(json.dumps([]))  # migrate old delivered-slot history
            items = n.dhikr.HOURLY_DHIKR
            for item in items:
                self.assertEqual(n.next_dhikr()['id'], item['id'])
                self.assertTrue(n.save_fired(set(), last_dhikr=item['id']))
                self.assertTrue(n.save_fired(set()))  # prayer/daily event must not reset cursor
            self.assertEqual(n.next_dhikr()['id'], items[0]['id'])
            event = n.Event(self.now(), 'dhikr', items[0]['id'])
            n.save_fired({event.key}, last_dhikr=items[0]['id'])
            self.assertIn(event.key, n.load_fired())
            self.assertEqual(n.next_dhikr()['id'], items[1]['id'])
            path.write_text(json.dumps([event.key]))
            old_index = next(i for i, item in enumerate(items) if item['id'] == n.dhikr.for_time(event.when)['id'])
            self.assertEqual(n.next_dhikr()['id'], items[(old_index + 1) % len(items)]['id'])

    def settings(self, **extra):
        return {**n.DEFAULTS, 'manual': {'name': 'Test', 'lat': 0, 'lon': 0, 'tz': 'UTC', 'offset': 0},
                'daily_text': False, 'notify_at_prayer': False, 'remind_before_min': 0, **extra}

    def times(self, day, settings):
        return {key: dt.datetime.combine(day, dt.time(hour), tzinfo=dt.timezone.utc)
                for key, hour in zip(n.pt.SALAH, [6, 12, 15, 18, 20])}

    def now(self, hour=10, minute=0):
        return dt.datetime(2026, 11, 29, hour, minute, tzinfo=dt.timezone.utc)

    def test_hourly_rotation_and_translations_are_sourced(self):
        items = [n.dhikr.for_time(self.now() + dt.timedelta(hours=i)) for i in range(len(n.dhikr.HOURLY_DHIKR))]
        self.assertEqual(len({item['id'] for item in items}), len(n.dhikr.HOURLY_DHIKR))
        for item in items:
            self.assertTrue(all(item[key] for key in ('ar', 'en', 'bn', 'source', 'url', 'transliteration')))
            body = n.dhikr.notification(item, 'bn')
            self.assertIn(item['ar'], body)
            self.assertIn(item['bn'], body)

    def test_expanded_library_integrity_and_context_exclusion(self):
        from collections import Counter
        self.assertEqual(len(n.dhikr.DHIKR), 40)
        self.assertEqual(len({item['id'] for item in n.dhikr.DHIKR}), 40)
        self.assertEqual(Counter(item['category'] for item in n.dhikr.DHIKR),
                         {'general': 24, 'morning_evening': 4, 'after_prayer': 4, 'everyday': 8})
        for item in n.dhikr.DHIKR:
            self.assertTrue(all(item[key] for key in ('title', 'ar', 'transliteration', 'en', 'bn', 'context', 'source', 'url')))
            self.assertTrue(item['url'].startswith(('https://sunnah.com/', 'https://quran.com/')))
        for hour in range(72):
            self.assertEqual(n.dhikr.for_time(self.now() + dt.timedelta(hours=hour))['category'], 'general')

    def test_quiet_checkbox_allows_night_and_preserves_saved_times(self):
        night = self.now(hour=23)
        enabled = self.settings(dhikr_quiet_enabled=True)
        disabled = self.settings(dhikr_quiet_enabled=False)
        self.assertFalse(any(e.kind == 'dhikr' and e.when == night for e in n.build_events(night, enabled, self.times)))
        self.assertTrue(any(e.kind == 'dhikr' and e.when == night for e in n.build_events(night, disabled, self.times)))
        with tempfile.TemporaryDirectory() as home:
            path = str(Path(home) / 'settings.json')
            n.save_settings(disabled, path)
            saved = n.load_settings(path)
            self.assertFalse(saved['dhikr_quiet_enabled'])
            self.assertEqual(saved['dhikr_quiet_start'], '22:00')
            import json
            Path(path).write_text(json.dumps({'dhikr_quiet_start': '00:00', 'dhikr_quiet_end': '00:00'}))
            self.assertFalse(n.load_settings(path)['dhikr_quiet_enabled'])

    def test_search_and_category_filters(self):
        self.assertEqual(len(n.dhikr.search(category='after_prayer')), 4)
        self.assertEqual(n.dhikr.search('knowledge')[0]['id'], 'increase-knowledge')
        self.assertEqual(n.dhikr.search('رَبِّ زِدْنِي')[0]['id'], 'increase-knowledge')
        self.assertEqual(n.dhikr.search('জ্ঞান')[0]['id'], 'increase-knowledge')
        self.assertEqual(n.dhikr.search('does-not-exist'), ())
        self.assertEqual(n.dhikr.search('mosque', 'morning_evening'), ())

    def test_library_expansion_keeps_previously_delivered_hour_consumed(self):
        import json
        with tempfile.TemporaryDirectory() as home, patch.object(n, 'dhikr_state_path', return_value=str(Path(home)/'state.json')):
            Path(n.dhikr_state_path()).write_text(json.dumps(['dhikr:old-library-phrase:' + self.now().isoformat()]))
            due = n.build_events(self.now(), self.settings(), self.times)
            self.assertEqual(n.due_events(due, self.now(), n.load_dhikr_fired()), [])
            first = n.Event(self.now(), 'dhikr', 'tasbih')
            second = n.Event(self.now(), 'dhikr', 'increase-knowledge')
            self.assertEqual(first.key, second.key)

    def test_hourly_schedule_respects_quiet_hours_and_disable(self):
        events = n.build_events(self.now(), self.settings(), self.times)
        hourly = [event for event in events if event.kind == 'dhikr']
        self.assertTrue(hourly)
        self.assertTrue(all(7 <= event.when.hour < 22 and event.when.minute == 0 for event in hourly))
        self.assertFalse(any(event.kind == 'dhikr' for event in n.build_events(self.now(), self.settings(hourly_dhikr=False), self.times)))
        self.assertFalse(n.dhikr.quiet_at(self.now(), '10:00', '10:00'))
        self.assertTrue(n.dhikr.quiet_at(self.now(), '09:00', '11:00'))

    def test_prayer_and_daily_readings_take_priority(self):
        events = n.build_events(self.now(5), self.settings(notify_at_prayer=True, daily_text=True, daily_time='09:00'), self.times)
        occupied = [event.when for event in events if event.kind != 'dhikr']
        self.assertTrue(occupied)
        self.assertTrue(all(abs((event.when - other).total_seconds()) > 300
                            for event in events if event.kind == 'dhikr' for other in occupied))

    def test_no_missed_hour_replay_and_no_early_fire(self):
        events = n.build_events(self.now(10, 8), self.settings(), self.times)
        self.assertFalse(n.due_events(events, self.now(10, 8), set()))
        events = n.build_events(self.now(), self.settings(), self.times)
        due = n.due_events(events, self.now(), set())
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0].kind, 'dhikr')
        with patch.object(n.time, 'monotonic', return_value=20):
            self.assertEqual(n.due_events(events, self.now(), set(), session_start=0), [])
        self.assertEqual(n.due_events(events, self.now(), {due[0].key}), [])

    def test_restart_state_prevents_duplicate_hour(self):
        with tempfile.TemporaryDirectory() as home, patch.object(n, 'dhikr_state_path', return_value=str(Path(home)/'state.json')):
            events = n.build_events(self.now(), self.settings(), self.times)
            due = n.due_events(events, self.now(), set())
            n.save_dhikr_fired({due[0].key})
            self.assertEqual(n.due_events(events, self.now(), n.load_dhikr_fired()), [])
            self.assertEqual(n.load_dhikr_fired(), {due[0].key})

    def test_daily_readings_and_prayer_survive_restart_without_replay(self):
        now = self.now(10, 2)
        settings = self.settings(daily_text=True, daily_time='09:00')
        events = n.build_events(now, settings, self.times)
        daily = [e for e in n.due_events(events, now, set()) if e.kind in ('ayah', 'hadith')]
        self.assertEqual({e.kind for e in daily}, {'ayah', 'hadith'})
        with tempfile.TemporaryDirectory() as home, patch.object(n, 'dhikr_state_path', return_value=str(Path(home)/'state.json')):
            prayer = n.Event(now, 'prayer', 'dhuhr')
            n.save_fired({e.key for e in daily} | {prayer.key})
            self.assertFalse(n.due_events(daily+[prayer], now, n.load_fired()))
            self.assertEqual(Path(n.dhikr_state_path()).stat().st_mode & 0o777, 0o600)
            # Hourly dhikr still advances independently after daily catch-up.
            later = self.now(11)
            due = n.due_events(n.build_events(later, settings, self.times), later, n.load_fired())
            self.assertEqual([e.kind for e in due], ['dhikr'])

    def test_editing_daily_clock_does_not_replay_but_tomorrow_still_fires(self):
        first = n.Event(self.now(9), 'ayah')
        edited = n.Event(self.now(10), 'ayah')
        tomorrow = n.Event(self.now(10)+dt.timedelta(days=1), 'ayah')
        self.assertEqual(first.key, edited.key)
        self.assertNotEqual(first.key, tomorrow.key)
        fired = n.prune_fired({first.key}, self.now(10))
        self.assertFalse(n.due_events([edited], self.now(10), fired))
        self.assertEqual(n.due_events([tomorrow], tomorrow.when, fired), [tomorrow])
        self.assertFalse(n.prune_fired(fired, self.now(10)+dt.timedelta(days=4)))

    def test_old_daily_keys_migrate_and_bad_records_are_ignored(self):
        import json
        old = 'ayah::'+self.now(9).isoformat()
        values = [old, 'dhikr:old-name:'+self.now().isoformat(), 'ayah:day:bad',
                  'prayer:x:2026-11-29T10:00:00', None, 'unknown:x:bad']
        with tempfile.TemporaryDirectory() as home, patch.object(n, 'dhikr_state_path', return_value=str(Path(home)/'state.json')):
            Path(n.dhikr_state_path()).write_text(json.dumps(values))
            self.assertEqual(n.load_fired(), {n.Event(self.now(9), 'ayah').key,
                                             n.Event(self.now(), 'dhikr', 'new-name').key})

    def test_duplicate_notifier_is_refused_and_lock_releases_after_exit(self):
        import os
        with tempfile.TemporaryDirectory() as home, patch.object(n, 'dhikr_state_path', return_value=str(Path(home)/'state.json')):
            first = n.acquire_notifier_lock()
            try:
                self.assertIsNotNone(first)
                self.assertIsNone(n.acquire_notifier_lock())
                with patch.object(n, '_run_loop') as run:
                    n.run()
                    run.assert_not_called()
            finally:
                os.close(first)
            with patch.object(n, '_run_loop', side_effect=RuntimeError('simulated exit')):
                with self.assertRaises(RuntimeError):
                    n.run()
            again = n.acquire_notifier_lock()
            self.assertIsNotNone(again)
            os.close(again)

    def test_delivery_matches_visible_text_and_arabic_voice(self):
        event = next(event for event in n.build_events(self.now(), self.settings(), self.times) if event.kind == 'dhikr')
        item = next(item for item in n.dhikr.DHIKR if item['id'] == event.prayer)
        with patch.object(n, 'notify') as notify:
            n.deliver_dhikr(event, self.settings())
            self.assertIn(item['ar'], notify.call_args.args[1])
            self.assertEqual(notify.call_args.kwargs['speak'], item['ar'])
            self.assertEqual(notify.call_args.kwargs['language'], 'ar')
            n.deliver_dhikr(event, self.settings(dhikr_speak=False))
            self.assertEqual(notify.call_args.kwargs['speak'], '')

    def test_arabic_voice_is_never_mapped_to_english(self):
        self.assertEqual(n._edge_voice('ar', 'male'), 'ar-SA-HamedNeural')
        self.assertEqual(n._edge_voice('ar', 'female'), 'ar-SA-ZariyahNeural')
        with patch.object(n, '_pkill_players'), patch.object(n, '_speak_edge_tts', return_value='ok') as speak:
            n.speak_text('الحمد لله', 'ar')
            self.assertEqual(speak.call_args.args[1], 'ar')

    def test_arabic_audio_is_cached_and_reused(self):
        with tempfile.TemporaryDirectory() as home, patch.object(n, '_TTS_CACHE', home), \
             patch.object(n, 'ensure_clear_voice', return_value=True) as setup, \
             patch.object(n, '_cancelled', return_value=False), \
             patch.object(n, '_play_audio_file', return_value=True) as play:
            def synth(py, text, voice, output, gen):
                Path(output).write_bytes(b'generated audio ' * 8)
                return True
            with patch.object(n, '_synth_edge_chunk', side_effect=synth) as generate:
                self.assertEqual(n._speak_edge_tts('الحمد لله', 'ar', gender='male'), 'ok')
                self.assertEqual(n._speak_edge_tts('الحمد لله', 'ar', gender='male'), 'ok')
                self.assertEqual(generate.call_count, 1)
                self.assertEqual(setup.call_count, 1)
                self.assertEqual(play.call_count, 2)

    def test_invalid_quiet_hours_are_normalized(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home)/'settings.json'
            path.write_text('{"dhikr_quiet_start":"bad","dhikr_quiet_end":"99:99"}')
            settings = n.load_settings(str(path))
            self.assertEqual((settings['dhikr_quiet_start'], settings['dhikr_quiet_end']), ('22:00','07:00'))


if __name__ == '__main__':
    unittest.main()
