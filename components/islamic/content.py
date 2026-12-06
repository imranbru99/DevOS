#!/usr/bin/env python3
"""
DevOS Islamic - Quran and Hadith texts (authentic sources only).

Nothing is bundled in the ISO and nothing is generated: when the user turns
DevOS Islamic on, the texts are downloaded ONCE from the fawazahmed0 datasets
on jsDelivr, pinned to an exact git commit and checked against SHA-256 sums
recorded below, so every DevOS PC shows exactly the same, verified words.

The download is the Arabic and Bangla of Sahih al-Bukhari, Sahih Muslim, the
four Sunan (Abu Dawud, Tirmidhi, Nasa'i, Ibn Majah) and Nawawi's Forty, plus
the Quran in Arabic, Bangla and English. English hadith editions and Muwatta
Malik are left out so the pinned files stay under 100 MB. Word search reads
those stored files. It never asks the local AI for a verse or a hadith.

Sources (see /usr/share/doc/devos-islamic/SOURCES.txt):
  quran-api   https://github.com/fawazahmed0/quran-api   commit 47ca096b0976443ba2eab2e45cdf0fb4096a2610
  hadith-api  https://github.com/fawazahmed0/hadith-api  commit df57907be35291c91ad6a6691180e22ca9920784
Licence: both repositories are released under The Unlicense (public domain
dedication). The individual texts come from older sources (King Fahd Complex
Uthmani Hafs text via qurancomplex.gov.sa, translations via tanzil.net,
hadith translations as published by their translators); their original terms
ask for the text to be reproduced unchanged and credited, which is what we do:
we never edit a word, and every card shows its reference and translator.

Where the texts live:
  /var/lib/DevOS/islamic          system-wide (one copy for every account,
                                  written as root via pkexec on "enable")
  ~/.local/share/DevOS/islamic    per-user fallback when administrator
                                  approval is not available or was declined
Readers use whichever of those two already holds more of the books, so a
newer home-folder download is not hidden by an older system copy.

The local DevOS AI may only be used for the optional "Explain" reflection;
it never produces or "corrects" the ayah/hadith text itself.
"""

import datetime as _dt
import hashlib
import json
import os
import re
import tempfile
import threading
import urllib.error
import urllib.request

SYSTEM_DIR = "/var/lib/DevOS/islamic"
QURAN_COMMIT = "47ca096b0976443ba2eab2e45cdf0fb4096a2610"
HADITH_COMMIT = "df57907be35291c91ad6a6691180e22ca9920784"
QURAN_BASE = "https://cdn.jsdelivr.net/gh/fawazahmed0/quran-api@%s" % QURAN_COMMIT
HADITH_BASE = "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@%s" % HADITH_COMMIT

AYAH_COUNT = 6236
SURAH_COUNT = 114

# Bangla pronunciation of the 114 surah names, in Quran order. These are names,
# not ayah text. Taken from the "বাংলা উচ্চারণ" column of the Bengali Wikipedia
# page "কুরআনের সূরার তালিকা".
BANGLA_SURAH_NAMES = (
    'আল ফাতিহা', 'আল বাকারা', 'আল-ইমরান', 'আন নিসা',
    'আল মায়িদাহ', 'আল আনআম', 'আল আরাফ', 'আল আনফাল',
    'আত-তাওবাহ্\u200c', 'ইউনুস', 'হুদ', 'ইউসুফ',
    'আর-রাদ', 'ইব্রাহীম', 'আল হিজর', 'আন নাহল',
    'বনি ইসরাঈল', 'আল কাহফ', 'মারইয়াম', 'ত্বোয়া-হা',
    'আল আম্বিয়া', 'আল হাজ্জ্ব', "আল মু'মিনূন", 'আন নূর',
    'আল ফুরকান', 'আশ শুআরা', 'আন নম্\u200cল', 'আল কাসাস',
    'আল আনকাবুত', 'আর রুম', 'লোকমান', 'আস সিজদাহ',
    'আল আহ্\u200cযাব', 'সাবা', 'ফাতির', 'ইয়াসীন',
    'আস সাফ্\u200cফাত', 'ছোয়াদ', 'আয-জুমার', "আল মু'মিন",
    'হা-মীম সেজদাহ্\u200c', 'আশ্\u200c-শূরা', 'আয্\u200c-যুখরুফ', 'আদ-দোখান',
    'আল জাসিয়াহ', 'আল আহ্\u200cক্বাফ', 'মুহাম্মদ', 'আল ফাত্\u200cহ',
    'আল হুজুরাত', 'ক্বাফ', 'আয-যারিয়াত', 'আত্ব তূর',
    'আন-নাজম', 'আল ক্বামার', 'আর-রাহমান', 'আল-ওয়াকিয়াহ',
    'আল-হাদীদ', 'আল-মুজাদালাহ', 'আল-হাশর', 'আল-মুমতাহিনাহ',
    'আস-সাফ', 'আল-জুমুআ', 'আল-মুনাফিকুন', 'আত-তাগাবুন',
    'আত-তালাক', 'আত-তাহরীম', 'আল-মুলক', 'আল-কলম',
    'আল-হাক্কাহ', 'আল-মাআরিজ', 'নূহ', 'আল জ্বিন',
    'আল মুজাম্মিল', 'আল মুদ্দাস্সির', 'আল-ক্বিয়ামাহ', 'আদ-দাহর',
    'আল-মুরসালাত', 'আন নাবা', 'আন নাযিয়াত', 'আবাসা',
    'আত-তাকভীর', 'আল-ইনফিতার', 'আত মুত্বাফ্\u200cফিফীন', 'আল ইন\u200cশিকাক',
    'আল-বুরুজ', 'আত-তারিক্ব', "আল আ'লা", 'আল গাশিয়াহ্\u200c',
    'আল ফাজ্\u200cর', 'আল বালাদ', 'আশ-শাম্\u200cস', 'আল লাইল',
    'আদ-দুহা', 'আল ইনশিরাহ', 'ত্বীন', 'আলাক্ব',
    'ক্বদর', 'বাইয়্যিনাহ', 'যিলযাল', 'আল-আদিয়াত',
    'ক্বারিয়াহ', 'তাকাসুর', 'আছর', 'হুমাযাহ',
    'ফীল', 'কুরাইশ', 'মাউন', 'কাওসার',
    'কাফিরুন', 'নাসর', 'লাহাব', 'আল-ইখলাস',
    'আল-ফালাক', 'আন-নাস',
)


def bangla_surah_name(number):
    """The Bangla name of a surah, or an empty string when the number is not 1–114."""
    try:
        number = int(number)
    except (TypeError, ValueError):
        return ""
    if 1 <= number <= len(BANGLA_SURAH_NAMES):
        return BANGLA_SURAH_NAMES[number - 1]
    return ""



# edition -> (language, what we show as the translator/source, sha256)
QURAN_EDITIONS = {
    "ara-quranuthmanihaf": ("ar", "Uthmani script, Hafs - King Fahd Glorious Quran Printing Complex",
                            "13a4668ca04e60898ee3922affa62a8a1d1a76d60f6e6f8431718eaa8a0e776d"),
    "ben-muhiuddinkhan": ("bn", "Muhiuddin Khan (Bangla)",
                          "679ca84d667bb6f581dcaceac2fd74b945c92a38be1123f67e44b7b2afa68614"),
    "eng-ummmuhammad": ("en", "Saheeh International (Umm Muhammad)",
                        "2b151ae6829e1edff538189a5ec8b102e00eaae820bbc343df53a605ec5f463f"),
}
QURAN_INFO_SHA = "99c654caeea7c63bf9634703167ea0f806d90c55f98d23e2e82d3e3d1b74075c"
# Exact sizes of the pinned minified edition files (info.json is extra and tiny).
QURAN_EDITION_BYTES = {
    "ara-quranuthmanihaf": 1593555,
    "ben-muhiuddinkhan": 2337171,
    "eng-ummmuhammad": 1073728,
}

AR_HADITH_CREDIT = "Arabic original"
BN_HADITH_CREDIT = "Bangla translation (translator not named by the dataset)"
# Shown on the reader. The Bangla hadith dataset leaves the translator blank.
LIBRARY_NOTE = (
    "Arabic is the reference text. Bangla hadith wording is the fawazahmed0 dataset, "
    "which does not name that translator. Quran Bangla is Muhiuddin Khan (Tanzil). "
    "The Arabic Quran is the King Fahd Uthmani Hafs text. DevOS AI does not write or correct these words."
)
# Daily card stays on the two Sahih collections. Search still covers every book below.
DAILY_HADITH_COLLECTIONS = ("bukhari", "muslim")

# collection -> display name, editions (language -> (edition, translator, sha256)), entry count.
# Hadith is Arabic + Bangla only. Ibn Majah's Bangla file is published as .json, not .min.json.
HADITH_COLLECTIONS = {
    "bukhari": {
        "name": "Sahih al-Bukhari",
        "count": 7589,
        "editions": {
            "ar": ("ara-bukhari", AR_HADITH_CREDIT,
                   "f887d8724f75fb6e1d5d29342a173af5346ad9b933173c85e6e3cb570063ea33"),
            "bn": ("ben-bukhari", BN_HADITH_CREDIT,
                   "2886f6ec0af0833a7529ff63c608e035e61045b81788c08d2d23755f2df553ef"),
        },
    },
    "muslim": {
        "name": "Sahih Muslim",
        "count": 7563,
        "editions": {
            "ar": ("ara-muslim", AR_HADITH_CREDIT,
                   "2cb296f3455ff8a3da9f6a0ca3de75da675788b2fb446ad316df297838e48217"),
            "bn": ("ben-muslim", BN_HADITH_CREDIT,
                   "f24bf6d942fd96290abe37458214cb30f98b3f5f25109e388d3b04e5028d6ad0"),
        },
    },
    "abudawud": {
        "name": "Sunan Abu Dawud",
        "count": 5274,
        "editions": {
            "ar": ("ara-abudawud", AR_HADITH_CREDIT,
                   "30dd3792ea65abe7fd0be8d568809d4eac04e38cbbd588b9c6055218fe43675f"),
            "bn": ("ben-abudawud", BN_HADITH_CREDIT,
                   "4dedfec0135b153cbc2a029b3419ea3f4f52a4c73266e161e660c0fc983ee31d"),
        },
    },
    "tirmidhi": {
        "name": "Jami at-Tirmidhi",
        "count": 3998,
        "editions": {
            "ar": ("ara-tirmidhi", AR_HADITH_CREDIT,
                   "22b7ffbbca9beb5d4f108cc0389a3cd16917876b3ceb32993c46e1554afd871b"),
            "bn": ("ben-tirmidhi", BN_HADITH_CREDIT,
                   "4a02895ef4db491c6cc27396007f0bb7779198d27895afa0992ba2931e2f0f19"),
        },
    },
    "nasai": {
        "name": "Sunan an-Nasa'i",
        "count": 5765,
        "editions": {
            "ar": ("ara-nasai", AR_HADITH_CREDIT,
                   "18294d8da9ec9a735719f26709858ac30657c1122f6a39d179f128bfc59ecb80"),
            "bn": ("ben-nasai", BN_HADITH_CREDIT,
                   "97adbefc3f3f9a1286fdc1cb954927da75112858e36bc6b3752a3a39bba222e3"),
        },
    },
    "ibnmajah": {
        "name": "Sunan Ibn Majah",
        "count": 4343,
        "editions": {
            "ar": ("ara-ibnmajah", AR_HADITH_CREDIT,
                   "495fcccdea5f2d157794d2b1bd1eaa0e0a5ff5aeb6be2d7817de8f25e3b3349c"),
            "bn": ("ben-ibnmajah.json", BN_HADITH_CREDIT,
                   "8263d8d1c65aa5710d0f45198a07e3c62d6e1fe1ca54e4ac54d3685e5b6bc8c9"),
        },
    },
    "nawawi": {
        "name": "Forty Hadith of an-Nawawi",
        "count": 42,
        "editions": {
            "ar": ("ara-nawawi", AR_HADITH_CREDIT,
                   "862c35fbc6af4bc8c1e50e776d37b67a7f6720ee540b30d2747987ec22047b6b"),
            "bn": ("ben-nawawi", BN_HADITH_CREDIT,
                   "f0b3847f1a29e3c9d11a3f292021963140cf56604357709b3a9cf09e1a914db6"),
        },
    },
}
HADITH_EDITION_BYTES = {
    "ara-bukhari": 9409647, "ben-bukhari": 14712741,
    "ara-muslim": 8329204, "ben-muslim": 10971438,
    "ara-abudawud": 6623115, "ben-abudawud": 7633503,
    "ara-tirmidhi": 6583667, "ben-tirmidhi": 8199627,
    "ara-nasai": 6447219, "ben-nasai": 7340594,
    "ara-ibnmajah": 4971752, "ben-ibnmajah.json": 5737950,
    "ara-nawawi": 47261, "ben-nawawi": 68588,
}
# Harakat, small marks and tatweel. Search folds these so a typed word still matches.
_ARABIC_MARKS = re.compile(r"[\u0610-\u061A\u0640\u064B-\u065F\u0670\u06D6-\u06ED]")
_ALEF = str.maketrans({"\u0622": "\u0627", "\u0623": "\u0627", "\u0625": "\u0627", "\u0671": "\u0627",
                       "\u0629": "\u0647", "\u0649": "\u064a"})

AI_URL = "http://127.0.0.1:11434/v1/chat/completions"
AI_MODEL = "devos-ai"
AI_TIMEOUT_S = 60
AI_LABEL = "AI reflection — may contain mistakes; not a religious ruling"
AI_UNAVAILABLE_MSG = "DevOS AI is not running right now — try again in a minute."
# The guard is deliberately blunt: a small local model will happily "quote"
# verses it half-remembers, and a wrong verse or hadith is far worse than no
# reflection at all.
AI_SYSTEM_PROMPT = (
    "You are DevOS AI writing a short, gentle personal reflection about a Quran ayah or a hadith "
    "that the user is reading. The exact text and its reference are given to you; they come from "
    "a verified source. Rules you must follow:\n"
    "1. Do NOT quote, recite, paraphrase as a quote, or invent any Quran verse or hadith - not even "
    "the one given. Never write Arabic scripture text. Never cite verse numbers, hadith numbers or "
    "collections other than the reference you were given.\n"
    "2. Do NOT issue fatwas or religious rulings, and do not say what is halal, haram, obligatory "
    "or forbidden. For rulings, tell the user to ask a qualified scholar.\n"
    "3. Write 3 to 5 short, plain sentences about the general meaning and how it can inspire good "
    "character today. Be humble; if unsure, say so.\n"
    "4. Reply in the language requested."
)

_LANG_NAMES = {"en": "English", "bn": "Bangla (Bengali)"}


# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------

def user_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "DevOS", "islamic")


def is_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


def library_score(path):
    """How many of the saved books are in this folder. -1 if it is not a library."""
    if not path or not os.path.isfile(os.path.join(path, "manifest.json")):
        return -1
    score = 1 if os.path.isfile(os.path.join(path, "quran.json")) else 0
    for key in HADITH_COLLECTIONS:
        if os.path.isfile(os.path.join(path, "%s.json" % key)):
            score += 1
    return score


def data_dir():
    """The folder that already holds verified content, or None.

    DEVOS_ISLAMIC_DATA wins when it has a manifest. Otherwise the system
    folder and the home folder are compared, and the one with more books is
    used. A tie keeps the system folder.
    """
    override = os.environ.get("DEVOS_ISLAMIC_DATA")
    if override and os.path.isfile(os.path.join(override, "manifest.json")):
        return override
    best = None
    best_score = -1
    for path in (SYSTEM_DIR, user_dir()):
        score = library_score(path)
        if score > best_score:
            best, best_score = path, score
    return best if best_score >= 0 else None


def have_content():
    return data_dir() is not None


def missing_books(folder=None):
    """Hadith books that are not in the saved library yet."""
    folder = folder or data_dir()
    if not folder:
        return list(HADITH_COLLECTIONS)
    return [key for key in HADITH_COLLECTIONS
            if not os.path.isfile(os.path.join(folder, "%s.json" % key))]


# ---------------------------------------------------------------------------
# Download + verify
# ---------------------------------------------------------------------------

class ContentError(Exception):
    pass


def _download(url, sha256, log=print):
    log("Downloading %s" % url.rsplit("/", 1)[-1])
    req = urllib.request.Request(url, headers={"User-Agent": "DevOS-Islamic/1"})
    digest = hashlib.sha256()
    chunks = []
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
                chunks.append(chunk)
    except (urllib.error.URLError, OSError) as exc:
        raise ContentError("Could not download %s (%s). Check the internet connection." % (url, exc))
    if digest.hexdigest() != sha256:
        raise ContentError("%s did not match its recorded checksum - not using it." % url)
    try:
        return json.loads(b"".join(chunks).decode("utf-8"))
    except ValueError as exc:
        raise ContentError("%s is not valid JSON (%s)" % (url, exc))


def build_quran(info, editions):
    """Merge downloaded editions into our compact file; raises ContentError if anything is off."""
    chapters = info.get("chapters", [])
    if len(chapters) != SURAH_COUNT:
        raise ContentError("Quran info has %d surahs, expected %d" % (len(chapters), SURAH_COUNT))
    texts = {}
    for name, data in editions.items():
        verses = data.get("quran", [])
        if len(verses) != AYAH_COUNT:
            raise ContentError("%s has %d ayahs, expected %d" % (name, len(verses), AYAH_COUNT))
        texts[QURAN_EDITIONS[name][0]] = verses
    ayahs = []
    for i in range(AYAH_COUNT):
        row = {lang: texts[lang][i] for lang in texts}
        ref = (row["ar"]["chapter"], row["ar"]["verse"])
        for lang, v in row.items():
            if (v["chapter"], v["verse"]) != ref or not v["text"].strip():
                raise ContentError("Quran editions disagree at %d:%d (%s)" % (ref[0], ref[1], lang))
        ayahs.append([ref[0], ref[1], row["ar"]["text"], row["bn"]["text"], row["en"]["text"]])
    return {
        "kind": "quran",
        "source": QURAN_BASE,
        "translators": {QURAN_EDITIONS[n][0]: QURAN_EDITIONS[n][1] for n in editions},
        "surahs": [{"number": c["chapter"], "name": c["name"], "english": c["englishname"],
                    "arabic": c.get("arabicname", ""), "verses": len(c.get("verses", []))}
                   for c in chapters],
        "ayahs": ayahs,
    }


def _edition_file(edition):
    """Pinned hadith names are minified, except Ibn Majah Bangla which is .json."""
    return edition if edition.endswith(".json") else edition + ".min.json"


def planned_download_bytes():
    """Bytes of the pinned Quran and Hadith edition files. Stays under 100 MiB."""
    total = sum(QURAN_EDITION_BYTES.values())
    for spec in HADITH_COLLECTIONS.values():
        for edition, _who, _sha in spec["editions"].values():
            total += HADITH_EDITION_BYTES[edition]
    return total


def download_step_count():
    """How many 'Downloading …' lines fetch_content prints (info + every edition)."""
    steps = 1 + len(QURAN_EDITIONS)
    for spec in HADITH_COLLECTIONS.values():
        steps += len(spec["editions"])
    return steps


def build_hadith(key, editions):
    """Keep whole-number hadiths that have both Arabic and Bangla text."""
    spec = HADITH_COLLECTIONS[key]
    if "ar" not in editions or "bn" not in editions:
        raise ContentError("%s needs Arabic and Bangla editions" % spec["name"])
    lists = {}
    for lang, data in editions.items():
        items = data.get("hadiths", [])
        if len(items) != spec["count"]:
            raise ContentError("%s %s has %d entries, expected %d" % (spec["name"], lang, len(items), spec["count"]))
        lists[lang] = items
    meta = editions.get("bn") or editions["ar"]
    sections = (meta.get("metadata") or {}).get("sections") or {}
    langs = [lang for lang in ("ar", "bn", "en") if lang in lists]
    keep = []
    for group in zip(*(lists[lang] for lang in langs)):
        by = dict(zip(langs, group))
        num = by["ar"].get("hadithnumber")
        if any(by[lang].get("hadithnumber") != num for lang in langs):
            raise ContentError("%s editions are out of step at %s" % (spec["name"], num))
        try:
            as_float = float(num)
            as_int = int(as_float)
        except (TypeError, ValueError):
            continue
        if as_float != as_int:
            continue  # sub-numbered variants (e.g. 402.2) - skip to keep references unambiguous
        ar = (by["ar"].get("text") or "").strip()
        bn = (by["bn"].get("text") or "").strip()
        if not ar or not bn:
            continue
        en = (by["en"].get("text") or "").strip() if "en" in by else ""
        book = (by["ar"].get("reference") or {}).get("book")
        section = sections.get(str(book), "") if book is not None else ""
        keep.append([as_int, ar, bn, en, book, section or ""])
    if len(keep) < spec["count"] * 0.9:
        raise ContentError("%s: only %d complete hadiths found" % (spec["name"], len(keep)))
    return {
        "kind": "hadith",
        "collection": key,
        "name": spec["name"],
        "source": HADITH_BASE,
        "translators": {lang: spec["editions"][lang][1] for lang in spec["editions"]},
        "hadiths": keep,
    }


def _write_json(path, data):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def fetch_content(target=None, log=print):
    """Download, verify and store everything. Returns the folder used."""
    target = target or (SYSTEM_DIR if is_root() else user_dir())
    os.makedirs(target, mode=0o755, exist_ok=True)
    info = _download(QURAN_BASE + "/info.json", QURAN_INFO_SHA, log)
    editions = {name: _download("%s/editions/%s.min.json" % (QURAN_BASE, name), sha, log)
                for name, (_lang, _who, sha) in QURAN_EDITIONS.items()}
    quran = build_quran(info, editions)
    del info, editions
    hadith = {}
    for key, spec in HADITH_COLLECTIONS.items():
        eds = {lang: _download("%s/editions/%s" % (HADITH_BASE, _edition_file(ed)), sha, log)
               for lang, (ed, _who, sha) in spec["editions"].items()}
        hadith[key] = build_hadith(key, eds)
    _write_json(os.path.join(target, "quran.json"), quran)
    for key, data in hadith.items():
        _write_json(os.path.join(target, "%s.json" % key), data)
    manifest = {
        "quran_commit": QURAN_COMMIT, "hadith_commit": HADITH_COMMIT,
        "ayahs": len(quran["ayahs"]),
        "hadiths": {k: len(v["hadiths"]) for k, v in hadith.items()},
        "fetched": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "licence": "The Unlicense (fawazahmed0/quran-api, fawazahmed0/hadith-api); see SOURCES.txt",
    }
    _write_json(os.path.join(target, "manifest.json"), manifest)  # written last = "complete"
    log("Saved %d ayahs and %s hadiths in %s" % (manifest["ayahs"], manifest["hadiths"], target))
    return target


# ---------------------------------------------------------------------------
# Reading + "of the day"
# ---------------------------------------------------------------------------

_cache = {}
_cache_lock = threading.Lock()


def _load(name, folder=None):
    folder = folder or data_dir()
    if not folder:
        return None
    path = os.path.join(folder, name)
    key = (path, os.path.getmtime(path) if os.path.exists(path) else 0)
    with _cache_lock:
        if key not in _cache:
            if not os.path.exists(path):
                return None
            with open(path, encoding="utf-8") as fh:
                _cache.clear()  # keep only one big file in memory at a time
                _cache[key] = json.load(fh)
        return _cache[key]


def day_index(date, salt, n):
    """Stable pick for a date: same on every PC, every Python version, every run."""
    digest = hashlib.sha256(("%s:%s" % (salt, date.isoformat())).encode()).hexdigest()
    return int(digest[:12], 16) % n


def _ayah_item(quran, row, snippet="", match_lang=""):
    surah_no, ayah_no, ar, bn, en = row
    surah = quran["surahs"][surah_no - 1]
    return {
        "kind": "ayah", "surah": surah_no, "ayah": ayah_no,
        "reference": "Surah %s (%s) %d:%d" % (surah["name"], surah["english"], surah_no, ayah_no),
        "ar": ar, "bn": bn, "en": en,
        "translators": quran["translators"],
        "snippet": snippet, "match_lang": match_lang,
    }


def _hadith_item(data, row, snippet="", match_lang=""):
    num, ar, bn, en, _book, book_name = row
    ref = "%s %d" % (data["name"], num)
    if book_name:
        ref += " · Book: %s" % str(book_name).strip()
    return {
        "kind": "hadith", "collection": data["collection"], "number": num,
        "reference": ref, "ar": ar, "bn": bn, "en": en,
        "translators": data["translators"],
        "snippet": snippet, "match_lang": match_lang,
    }


def ayah_of_the_day(date, folder=None):
    quran = _load("quran.json", folder)
    if not quran:
        return None
    return _ayah_item(quran, quran["ayahs"][day_index(date, "ayah", len(quran["ayahs"]))])


def hadith_of_the_day(date, folder=None):
    keys = [key for key in DAILY_HADITH_COLLECTIONS if key in HADITH_COLLECTIONS]
    if not keys:
        return None
    key = keys[day_index(date, "collection", len(keys))]
    data = _load("%s.json" % key, folder)
    if not data or not data.get("hadiths"):
        return None
    return _hadith_item(data, data["hadiths"][day_index(date, "hadith", len(data["hadiths"]))])


def surahs(folder=None):
    quran = _load("quran.json", folder)
    if not quran:
        return []
    return list(quran["surahs"])


def read_surah(number, folder=None):
    quran = _load("quran.json", folder)
    if not quran:
        return []
    try:
        number = int(number)
    except (TypeError, ValueError):
        return []
    return [_ayah_item(quran, row) for row in quran["ayahs"] if row[0] == number]


def sections(collection, folder=None):
    data = _load("%s.json" % collection, folder)
    if not data:
        return []
    found = []
    seen = set()
    for row in data["hadiths"]:
        book = row[4]
        if book in seen:
            continue
        seen.add(book)
        name = str(row[5] or "").strip() or "Hadith"
        found.append({"book": book, "name": name})
    return found


def read_section(collection, book, folder=None):
    data = _load("%s.json" % collection, folder)
    if not data:
        return []
    return [_hadith_item(data, row) for row in data["hadiths"] if row[4] == book]


def fold_text(text):
    """Compare Arabic with or without vowels, and ignore extra spaces."""
    folded = _ARABIC_MARKS.sub("", text or "")
    return " ".join(folded.translate(_ALEF).split()).casefold()


def snippet(text, needle, radius=6):
    """A short window of the original words around the match."""
    words = (text or "").split()
    if not words:
        return ""
    folded = [fold_text(word) for word in words]
    joined = " ".join(folded)
    at = joined.find(needle)
    if at < 0:
        piece = " ".join(words[:12])
    else:
        index = joined[:at].count(" ")
        start = max(0, index - radius)
        end = min(len(words), index + radius + 1)
        piece = " ".join(words[start:end])
        if start:
            piece = "… " + piece
        if end < len(words):
            piece += " …"
    if len(piece) > 180:
        piece = piece[:180].rsplit(" ", 1)[0] + "…"
    return piece


def _matching_field(item_texts, needle):
    for lang, text in item_texts:
        if text and needle in fold_text(text):
            return lang, text
    return None


def _search_quran(needle, limit, folder):
    quran = _load("quran.json", folder)
    if not quran:
        return []
    hits = []
    for row in quran["ayahs"]:
        matched = _matching_field((("bn", row[3]), ("ar", row[2]), ("en", row[4])), needle)
        if not matched:
            continue
        lang, text = matched
        hits.append(_ayah_item(quran, row, snippet(text, needle), lang))
        if len(hits) >= limit:
            break
    return hits


def _search_hadith(key, needle, limit, folder):
    data = _load("%s.json" % key, folder)
    if not data:
        return []
    hits = []
    for row in data["hadiths"]:
        matched = _matching_field((("bn", row[2]), ("ar", row[1]), ("en", row[3])), needle)
        if not matched:
            continue
        lang, text = matched
        hits.append(_hadith_item(data, row, snippet(text, needle), lang))
        if len(hits) >= limit:
            break
    return hits


def search_library(query, scope="quran", limit=36, folder=None):
    """Find a word in the stored Quran and Hadith. Empty until two letters are typed."""
    needle = fold_text(query)
    if len(needle) < 2:
        return []
    limit = max(1, int(limit))
    if scope == "quran":
        return _search_quran(needle, limit, folder)
    if scope in HADITH_COLLECTIONS:
        return _search_hadith(scope, needle, limit, folder)
    if scope != "all":
        return []
    per = max(3, limit // (1 + len(HADITH_COLLECTIONS)))
    hits = _search_quran(needle, per, folder)
    for key in HADITH_COLLECTIONS:
        hits.extend(_search_hadith(key, needle, per, folder))
    return hits[:limit]


def short_text(item, lang="en", limit=180):
    """One-line version for a desktop notification (always with its reference)."""
    text = " ".join((item.get(lang) or item.get("en") or "").split())
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return "%s\n— %s" % (text, item["reference"])


# ---------------------------------------------------------------------------
# Optional AI reflection
# ---------------------------------------------------------------------------

def ai_messages(item, lang="en"):
    what = "Quran ayah" if item["kind"] == "ayah" else "hadith"
    if item.get("en"):
        meaning = "English meaning (%s): %s" % (item["translators"].get("en", ""), item["en"])
    else:
        meaning = "Bangla meaning (%s): %s" % (item["translators"].get("bn", ""), item.get("bn") or "")
    user = ("Reference: %s (%s).\n%s\n\nWrite a short reflection in %s. "
            "Remember: do not quote any text, only reflect." % (
                item["reference"], what, meaning, _LANG_NAMES.get(lang, "English")))
    return [{"role": "system", "content": AI_SYSTEM_PROMPT}, {"role": "user", "content": user}]


def ai_reflection(item, lang="en", url=AI_URL, timeout=AI_TIMEOUT_S):
    """The reflection text (to be shown under AI_LABEL), or AI_UNAVAILABLE_MSG."""
    body = json.dumps({"model": AI_MODEL, "messages": ai_messages(item, lang),
                       "temperature": 0.4, "max_tokens": 300}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            reply = json.loads(resp.read().decode("utf-8"))
        return reply["choices"][0]["message"]["content"].strip() or AI_UNAVAILABLE_MSG
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError):
        return AI_UNAVAILABLE_MSG
