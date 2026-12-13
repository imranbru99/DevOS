"""Word search and the hadith library stay on the verified, stored texts."""
import datetime as _dt
import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _load_content():
    path = ROOT / "components" / "islamic" / "content.py"
    spec = importlib.util.spec_from_file_location("devos_islamic_content_search", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


content = _load_content()


def _hadith(number, text, book=1):
    return {"hadithnumber": number, "text": text, "reference": {"book": book, "hadith": int(float(number))}}


class LibraryBudgetTests(unittest.TestCase):
    def test_pinned_files_stay_under_100_mib(self):
        self.assertLess(content.planned_download_bytes(), 100 * 1024 * 1024)
        self.assertEqual(content.download_step_count(), 1 + 3 + 14)

    def test_hadith_is_arabic_and_bangla_only(self):
        self.assertNotIn("malik", content.HADITH_COLLECTIONS)
        for key, spec in content.HADITH_COLLECTIONS.items():
            self.assertEqual(set(spec["editions"]), {"ar", "bn"}, key)
            for edition, _who, sha in spec["editions"].values():
                self.assertIn(edition, content.HADITH_EDITION_BYTES)
                self.assertEqual(len(sha), 64)
        self.assertTrue(content.HADITH_COLLECTIONS["ibnmajah"]["editions"]["bn"][0].endswith(".json"))
        self.assertEqual(content._edition_file("ben-ibnmajah.json"), "ben-ibnmajah.json")
        self.assertEqual(content._edition_file("ara-bukhari"), "ara-bukhari.min.json")

    def test_bangla_surah_names_cover_every_surah(self):
        self.assertEqual(len(content.BANGLA_SURAH_NAMES), 114)
        self.assertEqual(content.bangla_surah_name(1), "আল ফাতিহা")
        self.assertEqual(content.bangla_surah_name(38), "ছোয়াদ")
        self.assertEqual(content.bangla_surah_name(114), "আন-নাস")
        self.assertEqual(content.bangla_surah_name(0), "")
        self.assertEqual(content.bangla_surah_name("nope"), "")

    def test_daily_card_stays_on_the_two_sahih_books(self):
        self.assertEqual(content.DAILY_HADITH_COLLECTIONS, ("bukhari", "muslim"))


class BuildHadithTests(unittest.TestCase):
    def setUp(self):
        self._saved = dict(content.HADITH_COLLECTIONS)
        content.HADITH_COLLECTIONS["sample"] = {
            "name": "Sample",
            "count": 4,
            "editions": {
                "ar": ("ara-sample", content.AR_HADITH_CREDIT, "0" * 64),
                "bn": ("ben-sample", content.BN_HADITH_CREDIT, "1" * 64),
            },
        }

    def tearDown(self):
        content.HADITH_COLLECTIONS.clear()
        content.HADITH_COLLECTIONS.update(self._saved)

    def _editions(self, arabic, bangla):
        return {
            "ar": {"metadata": {"sections": {"0": "The Book of the Sunnah", "1": "Faith"}}, "hadiths": arabic},
            "bn": {"metadata": {"sections": {"0": "The Book of the Sunnah", "1": "Faith"}}, "hadiths": bangla},
        }

    def test_keeps_arabic_and_bangla_and_skips_subnumbers(self):
        content.HADITH_COLLECTIONS["sample"]["count"] = 10
        arabic, bangla = [], []
        for number in range(1, 10):
            book = 0 if number == 1 else 1
            arabic.append(_hadith(number, "حَدِيثٌ", book=book))
            bangla.append(_hadith(number, "হাদিস %d" % number, book=book))
        arabic.append(_hadith(9.2, "فَرْعٌ", book=1))
        bangla.append(_hadith(9.2, "শাখা", book=1))
        built = content.build_hadith("sample", self._editions(arabic, bangla))
        self.assertEqual([row[0] for row in built["hadiths"]], list(range(1, 10)))
        self.assertEqual(built["hadiths"][0][2], "হাদিস 1")
        self.assertEqual(built["hadiths"][0][3], "")
        self.assertEqual(built["hadiths"][0][5], "The Book of the Sunnah")
        self.assertEqual(built["translators"]["bn"], content.BN_HADITH_CREDIT)
        self.assertNotIn("en", built["translators"])

    def test_skips_a_hadith_with_empty_arabic(self):
        content.HADITH_COLLECTIONS["sample"]["count"] = 10
        arabic, bangla = [], []
        for number in range(1, 11):
            arabic.append(_hadith(number, "" if number == 2 else "حَدِيثٌ"))
            bangla.append(_hadith(number, "হাদিস"))
        built = content.build_hadith("sample", self._editions(arabic, bangla))
        self.assertNotIn(2, [row[0] for row in built["hadiths"]])
        self.assertEqual(len(built["hadiths"]), 9)


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.id().replace(".", "_"))
        # Keep the fixture next to the test process's temp via TemporaryDirectory in the method.
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)
        quran = {
            "kind": "quran",
            "translators": {"ar": "Arabic", "bn": "Muhiuddin Khan", "en": "Saheeh International"},
            "surahs": [
                {"number": 1, "name": "Al-Faatiha", "english": "The Opening", "arabic": "الفاتحة", "verses": 2},
                {"number": 2, "name": "Al-Baqara", "english": "The Cow", "arabic": "البقرة", "verses": 1},
            ],
            "ayahs": [
                [1, 1, "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ", "পরম করুণাময় আল্লাহর নামে", "In the name of Allah"],
                [1, 2, "الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ", "সকল প্রশংসা আল্লাহর", "All praise is for Allah"],
                [2, 255, "اللَّهُ لَا إِلَٰهَ إِلَّا هُوَ", "আল্লাহ ছাড়া কোনো ইলাহ নেই", "Allah — there is no god except Him"],
            ],
        }
        bukhari = {
            "kind": "hadith", "collection": "bukhari", "name": "Sahih al-Bukhari",
            "translators": {"ar": content.AR_HADITH_CREDIT, "bn": content.BN_HADITH_CREDIT},
            "hadiths": [
                [1, "إِنَّمَا الْأَعْمَالُ بِالنِّيَّاتِ", "কর্ম নিয়তের উপর নির্ভরশীল", "", 1, "Revelation"],
            ],
        }
        abudawud = {
            "kind": "hadith", "collection": "abudawud", "name": "Sunan Abu Dawud",
            "translators": {"ar": content.AR_HADITH_CREDIT, "bn": content.BN_HADITH_CREDIT},
            "hadiths": [
                [1, "نَصٌّ", "পবিত্রতা ঈমানের অর্ধেক", "", 1, "Purification"],
            ],
        }
        for name, data in (("quran.json", quran), ("bukhari.json", bukhari), ("abudawud.json", abudawud)):
            (self.folder / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (self.folder / "manifest.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        content._cache.clear()
        self._tmp.cleanup()

    def test_arabic_search_ignores_vowels(self):
        hits = content.search_library("الرحمن", "quran", folder=self.folder)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["reference"], "Surah Al-Faatiha (The Opening) 1:1")
        self.assertEqual(hits[0]["match_lang"], "ar")
        self.assertIn("الرَّحْمَٰنِ", hits[0]["ar"])

    def test_bangla_word_search_and_scope(self):
        hits = content.search_library("নিয়ত", "all", folder=self.folder)
        self.assertEqual([hit["collection"] for hit in hits], ["bukhari"])
        self.assertIn("নিয়ত", hits[0]["snippet"])
        self.assertEqual(content.search_library("নিয়ত", "quran", folder=self.folder), [])
        self.assertEqual(content.search_library("পবিত্রতা", "abudawud", folder=self.folder)[0]["number"], 1)
        self.assertEqual(content.search_library("পবিত্রতা", "bukhari", folder=self.folder), [])

    def test_short_query_is_not_a_search(self):
        self.assertEqual(content.search_library("আ", "all", folder=self.folder), [])
        self.assertEqual(content.search_library("  ", "quran", folder=self.folder), [])

    def test_read_surah_and_section(self):
        ayahs = content.read_surah(1, self.folder)
        self.assertEqual([item["ayah"] for item in ayahs], [1, 2])
        self.assertEqual(content.surahs(self.folder)[0]["arabic"], "الفاتحة")
        sections = content.sections("bukhari", self.folder)
        self.assertEqual(sections, [{"book": 1, "name": "Revelation"}])
        page = content.read_section("bukhari", 1, self.folder)
        self.assertEqual(page[0]["bn"], "কর্ম নিয়তের উপর নির্ভরশীল")
        self.assertEqual(page[0]["en"], "")

    def test_data_dir_prefers_the_folder_with_more_books(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            system = os.path.join(tmp, "system")
            home = os.path.join(tmp, "home")
            os.makedirs(system)
            os.makedirs(home)
            for folder, names in (
                (system, ("manifest.json", "quran.json", "bukhari.json")),
                (home, ("manifest.json", "quran.json", "bukhari.json", "muslim.json", "abudawud.json")),
            ):
                for name in names:
                    open(os.path.join(folder, name), "w").close()
            old_system = content.SYSTEM_DIR
            old_user = content.user_dir
            old_env = os.environ.pop("DEVOS_ISLAMIC_DATA", None)
            content.SYSTEM_DIR = system
            content.user_dir = lambda: home
            try:
                self.assertEqual(content.data_dir(), home)
                for name in ("muslim.json", "abudawud.json"):
                    open(os.path.join(system, name), "w").close()
                self.assertEqual(content.data_dir(), system)
            finally:
                content.SYSTEM_DIR = old_system
                content.user_dir = old_user
                if old_env is not None:
                    os.environ["DEVOS_ISLAMIC_DATA"] = old_env

    def test_missing_books_lists_only_what_is_not_saved(self):
        missing = content.missing_books(self.folder)
        self.assertIn("tirmidhi", missing)
        self.assertNotIn("bukhari", missing)
        self.assertNotIn("abudawud", missing)

    def test_daily_hadith_does_not_use_the_other_books(self):
        seen = set()
        start = _dt.date(2026, 1, 1)
        for offset in range(40):
            item = content.hadith_of_the_day(start + _dt.timedelta(days=offset), self.folder)
            if item is not None:
                seen.add(item["collection"])
        # Abu Dawud is on disk, but the daily card only draws Bukhari or Muslim.
        # This fixture has no muslim.json, so those days come back empty.
        self.assertEqual(seen, {"bukhari"})
