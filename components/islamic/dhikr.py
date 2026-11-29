"""A small sourced dhikr collection; hourly rotation is an optional app preference.

Translations are brief DevOS renderings, not quotations from a translation edition.
These eight entries are a starter collection, not a total count of dhikr in Islam.
"""
from datetime import timedelta, timezone

DHIKR = (
    {"id": "tasbih", "ar": "سُبْحَانَ اللَّهِ", "transliteration": "SubhanAllah", "en": "Glory be to Allah.", "bn": "আল্লাহ পবিত্র ও মহিমান্বিত।", "source": "Sahih Muslim 2137a", "url": "https://sunnah.com/muslim:2137a"},
    {"id": "tahmid", "ar": "الْحَمْدُ لِلَّهِ", "transliteration": "Alhamdulillah", "en": "All praise belongs to Allah.", "bn": "সব প্রশংসা আল্লাহর।", "source": "Sahih Muslim 2137a", "url": "https://sunnah.com/muslim:2137a"},
    {"id": "takbir", "ar": "اللَّهُ أَكْبَرُ", "transliteration": "Allahu Akbar", "en": "Allah is the Greatest.", "bn": "আল্লাহ সর্বশ্রেষ্ঠ।", "source": "Sahih Muslim 2137a", "url": "https://sunnah.com/muslim:2137a"},
    {"id": "tahlil", "ar": "لَا إِلَهَ إِلَّا اللَّهُ", "transliteration": "La ilaha illallah", "en": "There is no god worthy of worship except Allah.", "bn": "আল্লাহ ছাড়া ইবাদতের যোগ্য কোনো উপাস্য নেই।", "source": "Sahih Muslim 2137a", "url": "https://sunnah.com/muslim:2137a"},
    {"id": "istighfar", "ar": "أَسْتَغْفِرُ اللَّهَ", "transliteration": "Astaghfirullah", "en": "I seek Allah's forgiveness.", "bn": "আমি আল্লাহর কাছে ক্ষমা চাই।", "source": "Sahih Muslim 591", "url": "https://sunnah.com/muslim:591"},
    {"id": "two-phrases", "ar": "سُبْحَانَ اللَّهِ وَبِحَمْدِهِ، سُبْحَانَ اللَّهِ الْعَظِيمِ", "transliteration": "SubhanAllahi wa bihamdihi, SubhanAllahil Azim", "en": "Glory and praise be to Allah; glory be to Allah, the Magnificent.", "bn": "আল্লাহর প্রশংসাসহ তাঁর পবিত্রতা ঘোষণা করি; মহান আল্লাহ পবিত্র।", "source": "Sahih al-Bukhari 6406", "url": "https://sunnah.com/bukhari:6406"},
    {"id": "hawqala", "ar": "لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ", "transliteration": "La hawla wa la quwwata illa billah", "en": "There is no power or strength except through Allah.", "bn": "আল্লাহর সাহায্য ছাড়া কোনো শক্তি বা সামর্থ্য নেই।", "source": "Sahih al-Bukhari 6384", "url": "https://sunnah.com/bukhari:6384"},
    {"id": "salawat", "ar": "اللَّهُمَّ صَلِّ عَلَى مُحَمَّدٍ", "transliteration": "Allahumma salli ala Muhammad", "en": "O Allah, send blessings upon Muhammad.", "bn": "হে আল্লাহ, মুহাম্মদের প্রতি রহমত বর্ষণ করুন।", "source": "Sahih al-Bukhari 3370 (opening words)", "url": "https://sunnah.com/bukhari:3370"},
)


def for_time(when):
    # UTC hour advances across DST's repeated local hour; no random repeats.
    utc = when.astimezone(timezone.utc)
    index = (utc.date().toordinal() * 24 + utc.hour) % len(DHIKR)
    return DHIKR[index]


def quiet_at(when, start="22:00", end="07:00"):
    def minute(text):
        h, m = map(int, text.split(":"))
        return h * 60 + m
    a, b = minute(start), minute(end)
    current = when.hour * 60 + when.minute
    if a == b:
        return False  # equal endpoints disable the quiet window
    return a <= current < b if a < b else current >= a or current < b


def notification(item, language="bn"):
    meaning = item.get(language) or item["en"]
    return "\n".join((item["ar"], item["transliteration"], meaning, item["source"]))
