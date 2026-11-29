"""A sourced dhikr and dua collection; hourly rotation is an optional app preference.

Translations are brief DevOS renderings, not quotations from a translation edition.
The collection is not an exhaustive count of dhikr in Islam.
"""
from datetime import timezone

_BASIC = (
    {"id": "tasbih", "ar": "سُبْحَانَ اللَّهِ", "transliteration": "SubhanAllah", "en": "Glory be to Allah.", "bn": "আল্লাহ পবিত্র ও মহিমান্বিত।", "source": "Sahih Muslim 2137a", "url": "https://sunnah.com/muslim:2137a"},
    {"id": "tahmid", "ar": "الْحَمْدُ لِلَّهِ", "transliteration": "Alhamdulillah", "en": "All praise belongs to Allah.", "bn": "সব প্রশংসা আল্লাহর।", "source": "Sahih Muslim 2137a", "url": "https://sunnah.com/muslim:2137a"},
    {"id": "takbir", "ar": "اللَّهُ أَكْبَرُ", "transliteration": "Allahu Akbar", "en": "Allah is the Greatest.", "bn": "আল্লাহ সর্বশ্রেষ্ঠ।", "source": "Sahih Muslim 2137a", "url": "https://sunnah.com/muslim:2137a"},
    {"id": "tahlil", "ar": "لَا إِلَهَ إِلَّا اللَّهُ", "transliteration": "La ilaha illallah", "en": "There is no god worthy of worship except Allah.", "bn": "আল্লাহ ছাড়া ইবাদতের যোগ্য কোনো উপাস্য নেই।", "source": "Sahih Muslim 2137a", "url": "https://sunnah.com/muslim:2137a"},
    {"id": "istighfar", "ar": "أَسْتَغْفِرُ اللَّهَ", "transliteration": "Astaghfirullah", "en": "I seek Allah's forgiveness.", "bn": "আমি আল্লাহর কাছে ক্ষমা চাই।", "source": "Sahih Muslim 591", "url": "https://sunnah.com/muslim:591"},
    {"id": "two-phrases", "ar": "سُبْحَانَ اللَّهِ وَبِحَمْدِهِ، سُبْحَانَ اللَّهِ الْعَظِيمِ", "transliteration": "SubhanAllahi wa bihamdihi, SubhanAllahil Azim", "en": "Glory and praise be to Allah; glory be to Allah, the Magnificent.", "bn": "আল্লাহর প্রশংসাসহ তাঁর পবিত্রতা ঘোষণা করি; মহান আল্লাহ পবিত্র।", "source": "Sahih al-Bukhari 6406", "url": "https://sunnah.com/bukhari:6406"},
    {"id": "hawqala", "ar": "لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ", "transliteration": "La hawla wa la quwwata illa billah", "en": "There is no power or strength except through Allah.", "bn": "আল্লাহর সাহায্য ছাড়া কোনো শক্তি বা সামর্থ্য নেই।", "source": "Sahih al-Bukhari 6384", "url": "https://sunnah.com/bukhari:6384"},
    {"id": "salawat", "ar": "اللَّهُمَّ صَلِّ عَلَى مُحَمَّدٍ", "transliteration": "Allahumma salli ala Muhammad", "en": "O Allah, send blessings upon Muhammad.", "bn": "হে আল্লাহ, মুহাম্মদের প্রতি রহমত বর্ষণ করুন।", "source": "Sahih al-Bukhari 3370 (opening words)", "url": "https://sunnah.com/bukhari:3370"},
)


CATEGORIES = {
    "general": "General dhikr & dua",
    "morning_evening": "Morning & evening",
    "after_prayer": "After prayer",
    "everyday": "Everyday duas",
}


def _entry(key, title, category, arabic, pronunciation, english, bangla, source, url, context):
    return {"id": key, "title": title, "category": category, "ar": arabic,
            "transliteration": pronunciation, "en": english, "bn": bangla,
            "source": source, "url": url, "context": context, "hourly": category == "general"}


_EXTRA = (
    _entry("short-praise", "Glory and praise", "general",
        "سُبْحَانَ اللَّهِ وَبِحَمْدِهِ", "SubhanAllahi wa bihamdihi",
        "Glory and praise be to Allah.", "আল্লাহর প্রশংসাসহ তাঁর পবিত্রতা ঘোষণা করি।",
        "Sahih al-Bukhari 6405", "https://sunnah.com/bukhari:6405", "General remembrance; see the source for its reported repetition."),
    _entry("forgiveness-repentance", "Forgiveness and repentance", "general",
        "أَسْتَغْفِرُ اللَّهَ وَأَتُوبُ إِلَيْهِ", "Astaghfirullaha wa atubu ilayh",
        "I seek Allah's forgiveness and turn to Him in repentance.", "আমি আল্লাহর ক্ষমা চাই এবং তাঁর কাছে তওবা করি।",
        "Sahih al-Bukhari 6307 (words of remembrance)", "https://sunnah.com/bukhari:6307", "General remembrance and repentance."),
    _entry("guide-and-steady", "Guidance and right conduct", "general",
        "اللَّهُمَّ اهْدِنِي وَسَدِّدْنِي", "Allahummahdini wa saddidni",
        "O Allah, guide me and keep me on the right course.", "হে আল্লাহ, আমাকে সঠিক পথ দেখান এবং সঠিক পথে স্থির রাখুন।",
        "Sahih Muslim 2725a", "https://sunnah.com/muslim:2725a", "General supplication for guidance and right conduct."),
    _entry("lord-forgive-mercy", "Forgiveness and mercy", "general",
        "رَبِّ اغْفِرْ وَارْحَمْ وَأَنْتَ خَيْرُ الرَّاحِمِينَ", "Rabbighfir warham wa anta khayrur-rahimin",
        "My Lord, forgive and have mercy; You are the best of those who show mercy.", "হে আমার রব, ক্ষমা করুন ও দয়া করুন; আপনিই শ্রেষ্ঠ দয়ালু।",
        "Quran 23:118 (supplication)", "https://quran.com/23/118", "Quranic supplication."),
    _entry("sufficient-for-us", "Trust in Allah", "general",
        "حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ", "Hasbunallahu wa ni'mal-wakil",
        "Allah is sufficient for us, and He is the best Trustee.", "আল্লাহই আমাদের জন্য যথেষ্ট এবং তিনিই শ্রেষ্ঠ কর্মবিধায়ক।",
        "Quran 3:173 (closing words)", "https://quran.com/3/173", "Quranic remembrance expressing trust in Allah."),
    _entry("sufficient-for-me", "Reliance upon Allah", "general",
        "حَسْبِيَ اللَّهُ لَا إِلَهَ إِلَّا هُوَ عَلَيْهِ تَوَكَّلْتُ وَهُوَ رَبُّ الْعَرْشِ الْعَظِيمِ",
        "Hasbiyallahu la ilaha illa huwa alayhi tawakkaltu wa huwa rabbul-arshil-azim",
        "Allah is sufficient for me. None deserves worship except Him. I rely on Him, the Lord of the mighty Throne.",
        "আল্লাহই আমার জন্য যথেষ্ট। তিনি ছাড়া কেউ ইবাদতের যোগ্য নন। তাঁর ওপর ভরসা করি; তিনি মহান আরশের রব।",
        "Quran 9:129 (words of reliance)", "https://quran.com/9/129", "Quranic remembrance; no specific repetition count is assigned here."),
    _entry("need-your-good", "Asking for Allah's goodness", "general",
        "رَبِّ إِنِّي لِمَا أَنْزَلْتَ إِلَيَّ مِنْ خَيْرٍ فَقِيرٌ", "Rabbi inni lima anzalta ilayya min khayrin faqir",
        "My Lord, I am in need of whatever good You send me.", "হে আমার রব, আপনি আমার জন্য যে কল্যাণই পাঠান, আমি তার মুখাপেক্ষী।",
        "Quran 28:24 (supplication)", "https://quran.com/28/24", "The Quranic supplication of Musa when in need."),
    _entry("glory-lord-worlds", "Glory to the Lord of the worlds", "general",
        "سُبْحَانَ اللَّهِ رَبِّ الْعَالَمِينَ", "SubhanAllahi rabbil-alamin",
        "Glory be to Allah, Lord of all worlds.", "সকল জগতের রব আল্লাহ পবিত্র ও মহিমান্বিত।",
        "Sahih Muslim 2696 (phrase within the remembrance)", "https://sunnah.com/muslim:2696", "A short phrase from the longer remembrance taught in this narration."),
    _entry("full-tahlil", "Praise and oneness of Allah", "general",
        "لَا إِلَهَ إِلَّا اللَّهُ وَحْدَهُ لَا شَرِيكَ لَهُ، لَهُ الْمُلْكُ وَلَهُ الْحَمْدُ، وَهُوَ عَلَى كُلِّ شَيْءٍ قَدِيرٌ",
        "La ilaha illallahu wahdahu la sharika lah, lahul-mulku wa lahul-hamd, wa huwa ala kulli shay'in qadir",
        "Allah alone deserves worship, without partner. Dominion and praise belong to Him, and He has power over everything.",
        "একমাত্র আল্লাহ ইবাদতের যোগ্য; তাঁর কোনো শরিক নেই। রাজত্ব ও প্রশংসা তাঁরই; তিনি সবকিছুর ওপর ক্ষমতাবান।",
        "Sahih al-Bukhari 6403", "https://sunnah.com/bukhari:6403", "General remembrance; see the source for its reported practice."),
    _entry("four-phrases", "Four phrases of remembrance", "general",
        "سُبْحَانَ اللَّهِ، وَالْحَمْدُ لِلَّهِ، وَلَا إِلَهَ إِلَّا اللَّهُ، وَاللَّهُ أَكْبَرُ",
        "SubhanAllah, walhamdulillah, wa la ilaha illallah, wallahu akbar",
        "Glory be to Allah; praise belongs to Him; none deserves worship except Him; Allah is greatest.",
        "আল্লাহ পবিত্র; সব প্রশংসা তাঁর; তিনি ছাড়া কেউ ইবাদতের যোগ্য নন; আল্লাহ সর্বশ্রেষ্ঠ।",
        "Sahih Muslim 2695", "https://sunnah.com/muslim:2695", "General remembrance."),
    _entry("pardon-mercy-guidance", "Forgiveness, mercy and guidance", "general",
        "اللَّهُمَّ اغْفِرْ لِي وَارْحَمْنِي وَاهْدِنِي وَارْزُقْنِي",
        "Allahummaghfir li warhamni wahdini warzuqni",
        "O Allah, forgive me, show me mercy, guide me, and provide for me.",
        "হে আল্লাহ, আমাকে ক্ষমা করুন, দয়া করুন, সঠিক পথ দেখান এবং রিজিক দিন।",
        "Sahih Muslim 2697a", "https://sunnah.com/muslim:2697a", "General supplication."),
    _entry("guidance-contentment", "Guidance, piety and contentment", "general",
        "اللَّهُمَّ إِنِّي أَسْأَلُكَ الْهُدَى وَالتُّقَى وَالْعَفَافَ وَالْغِنَى",
        "Allahumma inni as'alukal-huda wat-tuqa wal-afafa wal-ghina",
        "O Allah, I ask You for guidance, reverence, chastity and sufficiency.",
        "হে আল্লাহ, আপনার কাছে হিদায়াত, তাকওয়া, পবিত্রতা ও অমুখাপেক্ষিতা চাই।",
        "Sahih Muslim 2721a", "https://sunnah.com/muslim:2721a", "General supplication."),
    _entry("good-both-worlds", "Good in this life and the next", "general",
        "رَبَّنَا آتِنَا فِي الدُّنْيَا حَسَنَةً وَفِي الْآخِرَةِ حَسَنَةً وَقِنَا عَذَابَ النَّارِ",
        "Rabbana atina fid-dunya hasanatan wa fil-akhirati hasanatan wa qina adhaban-nar",
        "Our Lord, grant us good in this life and the next, and protect us from the Fire.",
        "হে আমাদের রব, দুনিয়া ও আখিরাতে কল্যাণ দিন এবং আগুনের শাস্তি থেকে রক্ষা করুন।",
        "Quran 2:201 (supplication)", "https://quran.com/2/201", "Quranic supplication."),
    _entry("steadfast-hearts", "Steadfast hearts", "general",
        "رَبَّنَا لَا تُزِغْ قُلُوبَنَا بَعْدَ إِذْ هَدَيْتَنَا وَهَبْ لَنَا مِنْ لَدُنْكَ رَحْمَةً إِنَّكَ أَنْتَ الْوَهَّابُ",
        "Rabbana la tuzigh qulubana ba'da idh hadaytana wa hab lana min ladunka rahmatan innaka antal-wahhab",
        "Our Lord, keep our hearts firm after guiding us. Grant us Your mercy; You are the generous Giver.",
        "হে আমাদের রব, হিদায়াতের পর আমাদের অন্তর বিচ্যুত করবেন না। আপনার রহমত দিন; আপনিই মহান দাতা।",
        "Quran 3:8", "https://quran.com/3/8", "Quranic supplication."),
    _entry("increase-knowledge", "Increase in knowledge", "general",
        "رَبِّ زِدْنِي عِلْمًا", "Rabbi zidni ilma",
        "My Lord, increase my knowledge.", "হে আমার রব, আমার জ্ঞান বাড়িয়ে দিন।",
        "Quran 20:114 (closing supplication)", "https://quran.com/20/114", "Quranic supplication for knowledge."),
    _entry("yunus-supplication", "Supplication of Yunus", "general",
        "لَا إِلَهَ إِلَّا أَنْتَ سُبْحَانَكَ إِنِّي كُنْتُ مِنَ الظَّالِمِينَ",
        "La ilaha illa anta subhanaka inni kuntu minaz-zalimin",
        "None deserves worship except You. Glory be to You; I have done wrong.",
        "আপনি ছাড়া কেউ ইবাদতের যোগ্য নন। আপনি পবিত্র; আমি অন্যায় করেছি।",
        "Quran 21:87 (supplication)", "https://quran.com/21/87", "The supplication of Yunus in distress."),
    _entry("sayyid-istighfar", "Sayyid al-istighfar", "morning_evening",
        "اللَّهُمَّ أَنْتَ رَبِّي لَا إِلَهَ إِلَّا أَنْتَ، خَلَقْتَنِي وَأَنَا عَبْدُكَ، وَأَنَا عَلَى عَهْدِكَ وَوَعْدِكَ مَا اسْتَطَعْتُ، أَعُوذُ بِكَ مِنْ شَرِّ مَا صَنَعْتُ، أَبُوءُ لَكَ بِنِعْمَتِكَ عَلَيَّ، وَأَبُوءُ لَكَ بِذَنْبِي، فَاغْفِرْ لِي فَإِنَّهُ لَا يَغْفِرُ الذُّنُوبَ إِلَّا أَنْتَ",
        "Allahumma anta rabbi la ilaha illa anta, khalaqtani wa ana abduka, wa ana ala ahdika wa wa'dika mastata'tu, a'udhu bika min sharri ma sana'tu, abu'u laka bini'matika alayya, wa abu'u laka bidhanbi, faghfir li fa innahu la yaghfirudh-dhunuba illa anta",
        "O Allah, You are my Lord, my Creator, and the only One worthy of worship. I am Your servant and keep my covenant as best I can. Protect me from my wrongdoing. I acknowledge Your blessings and my sins; forgive me, for only You forgive sins.",
        "হে আল্লাহ, আপনি আমার রব ও স্রষ্টা; শুধু আপনিই ইবাদতের যোগ্য। আমি আপনার বান্দা এবং সাধ্যমতো অঙ্গীকার পালন করি। আমার মন্দ কাজ থেকে আশ্রয় দিন। আপনার নিয়ামত ও নিজের গুনাহ স্বীকার করি। ক্ষমা করুন; আপনি ছাড়া কেউ গুনাহ ক্ষমা করতে পারেন না।",
        "Sahih al-Bukhari 6306", "https://sunnah.com/bukhari:6306", "For daytime and nighttime remembrance; read the source for its conditions."),
    _entry("morning-life", "Entering the morning", "morning_evening",
        "اللَّهُمَّ بِكَ أَصْبَحْنَا وَبِكَ أَمْسَيْنَا وَبِكَ نَحْيَا وَبِكَ نَمُوتُ وَإِلَيْكَ الْمَصِيرُ",
        "Allahumma bika asbahna wa bika amsayna wa bika nahya wa bika namutu wa ilaykal-masir",
        "O Allah, through You we enter morning and evening, live and die; to You is our return.",
        "হে আল্লাহ, আপনার সাহায্যে সকাল-সন্ধ্যা হয়, আমরা বাঁচি ও মরি; আপনার কাছেই ফিরে যাব।",
        "Jami at-Tirmidhi 3391", "https://sunnah.com/tirmidhi:3391", "Morning wording in this narration; other authentic narrations have wording variations."),
    _entry("evening-life", "Entering the evening", "morning_evening",
        "اللَّهُمَّ بِكَ أَمْسَيْنَا وَبِكَ أَصْبَحْنَا وَبِكَ نَحْيَا وَبِكَ نَمُوتُ وَإِلَيْكَ النُّشُورُ",
        "Allahumma bika amsayna wa bika asbahna wa bika nahya wa bika namutu wa ilaykan-nushur",
        "O Allah, through You we enter evening and morning, live and die; to You is our resurrection.",
        "হে আল্লাহ, আপনার সাহায্যে সন্ধ্যা-সকাল হয়, আমরা বাঁচি ও মরি; আপনার কাছেই পুনরুত্থান।",
        "Jami at-Tirmidhi 3391", "https://sunnah.com/tirmidhi:3391", "Evening wording in this narration; other authentic narrations have wording variations."),
    _entry("morning-abundant-praise", "Abundant morning praise", "morning_evening",
        "سُبْحَانَ اللَّهِ وَبِحَمْدِهِ عَدَدَ خَلْقِهِ وَرِضَا نَفْسِهِ وَزِنَةَ عَرْشِهِ وَمِدَادَ كَلِمَاتِهِ",
        "SubhanAllahi wa bihamdihi adada khalqihi wa rida nafsihi wa zinata arshihi wa midada kalimatihi",
        "Glory and praise be to Allah, in the number of His creation, to His pleasure, the weight of His Throne and the extent of His words.",
        "আল্লাহর সৃষ্টির সংখ্যা, তাঁর সন্তুষ্টি, আরশের ওজন ও তাঁর বাণীর ব্যাপ্তি অনুযায়ী তাঁর পবিত্রতা ও প্রশংসা ঘোষণা করি।",
        "Sahih Muslim 2726a", "https://sunnah.com/muslim:2726a", "Morning remembrance; see the source for the reported repetition."),
    _entry("after-prayer-peace", "Peace after prayer", "after_prayer",
        "اللَّهُمَّ أَنْتَ السَّلَامُ وَمِنْكَ السَّلَامُ تَبَارَكْتَ يَا ذَا الْجَلَالِ وَالْإِكْرَامِ",
        "Allahumma antas-salamu wa minkas-salam, tabarakta ya dhal-jalali wal-ikram",
        "O Allah, You are Peace and peace comes from You. Blessed are You, Lord of majesty and honour.",
        "হে আল্লাহ, আপনি শান্তির উৎস; আপনার কাছ থেকেই শান্তি আসে। আপনি বরকতময়, মহিমা ও সম্মানের অধিকারী।",
        "Sahih Muslim 591", "https://sunnah.com/muslim:591", "After completing the prayer."),
    _entry("after-prayer-gifts", "Allah's gifts after prayer", "after_prayer",
        "لَا إِلَهَ إِلَّا اللَّهُ وَحْدَهُ لَا شَرِيكَ لَهُ، لَهُ الْمُلْكُ وَلَهُ الْحَمْدُ وَهُوَ عَلَى كُلِّ شَيْءٍ قَدِيرٌ، اللَّهُمَّ لَا مَانِعَ لِمَا أَعْطَيْتَ وَلَا مُعْطِيَ لِمَا مَنَعْتَ وَلَا يَنْفَعُ ذَا الْجَدِّ مِنْكَ الْجَدُّ",
        "La ilaha illallahu wahdahu la sharika lah, lahul-mulku wa lahul-hamd wa huwa ala kulli shay'in qadir. Allahumma la mani'a lima a'tayta wa la mu'tiya lima mana'ta wa la yanfa'u dhal-jaddi minkal-jadd",
        "Allah alone deserves worship and has all dominion, praise and power. O Allah, none can withhold Your gifts or give what You withhold; worldly standing cannot avail anyone before You.",
        "শুধু আল্লাহ ইবাদতের যোগ্য; রাজত্ব, প্রশংসা ও ক্ষমতা তাঁর। হে আল্লাহ, আপনার দান কেউ আটকাতে পারে না; আপনি আটকালে কেউ দিতে পারে না। দুনিয়ার প্রতিপত্তি আপনার সামনে কাউকে রক্ষা করতে পারে না।",
        "Sahih al-Bukhari 844", "https://sunnah.com/bukhari:844", "After the prescribed prayer."),
    _entry("after-prayer-devotion", "Sincere devotion after prayer", "after_prayer",
        "لَا إِلَهَ إِلَّا اللَّهُ وَحْدَهُ لَا شَرِيكَ لَهُ، لَهُ الْمُلْكُ وَلَهُ الْحَمْدُ وَهُوَ عَلَى كُلِّ شَيْءٍ قَدِيرٌ، لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ، لَا إِلَهَ إِلَّا اللَّهُ وَلَا نَعْبُدُ إِلَّا إِيَّاهُ، لَهُ النِّعْمَةُ وَلَهُ الْفَضْلُ وَلَهُ الثَّنَاءُ الْحَسَنُ، لَا إِلَهَ إِلَّا اللَّهُ مُخْلِصِينَ لَهُ الدِّينَ وَلَوْ كَرِهَ الْكَافِرُونَ",
        "La ilaha illallahu wahdahu la sharika lah, lahul-mulku wa lahul-hamd wa huwa ala kulli shay'in qadir. La hawla wa la quwwata illa billah. La ilaha illallahu wa la na'budu illa iyyah. Lahun-ni'matu wa lahul-fadlu wa lahuth-thana'ul-hasan. La ilaha illallahu mukhlisina lahud-dina wa law karihal-kafirun",
        "Allah alone deserves worship; dominion, praise and power belong to Him. All strength is through Him. We worship only Him, sincerely, and acknowledge His blessings, favour and praise, even if disbelievers dislike it.",
        "শুধু আল্লাহ ইবাদতের যোগ্য; রাজত্ব, প্রশংসা ও ক্ষমতা তাঁর। সব শক্তি তাঁর সাহায্যে। আমরা একমাত্র তাঁর ইবাদত করি, তাঁর নিয়ামত ও অনুগ্রহ স্বীকার করি এবং অবিশ্বাসীরা অপছন্দ করলেও দ্বীনকে তাঁর জন্য একনিষ্ঠ রাখি।",
        "Sahih Muslim 594a", "https://sunnah.com/muslim:594a", "Remembrance after the prayer."),
    _entry("help-in-worship", "Help in remembrance and worship", "after_prayer",
        "اللَّهُمَّ أَعِنِّي عَلَى ذِكْرِكَ وَشُكْرِكَ وَحُسْنِ عِبَادَتِكَ",
        "Allahumma a'inni ala dhikrika wa shukrika wa husni ibadatik",
        "O Allah, help me remember You, thank You and worship You well.",
        "হে আল্লাহ, আপনার জিকির, কৃতজ্ঞতা ও সুন্দরভাবে ইবাদত করতে আমাকে সাহায্য করুন।",
        "Sunan Abi Dawud 1522", "https://sunnah.com/abudawud:1522", "A prayer-related supplication; consult the source for its placement."),
    _entry("before-meal", "Before eating", "everyday", "بِسْمِ اللَّهِ", "Bismillah",
        "In Allah's name.", "আল্লাহর নামে।", "Sahih al-Bukhari 5376", "https://sunnah.com/bukhari:5376", "Before beginning a meal."),
    _entry("after-meal", "After eating", "everyday",
        "الْحَمْدُ لِلَّهِ كَثِيرًا طَيِّبًا مُبَارَكًا فِيهِ، غَيْرَ مَكْفِيٍّ وَلَا مُوَدَّعٍ وَلَا مُسْتَغْنًى عَنْهُ، رَبَّنَا",
        "Alhamdulillahi kathiran tayyiban mubarakan fih, ghayra makfiyyin wa la muwadda'in wa la mustaghnan anhu, rabbana",
        "Abundant, pure and blessed praise belongs to Allah, our Lord, whose provision cannot be repaid, abandoned or dispensed with.",
        "আমাদের রব আল্লাহর জন্য অফুরন্ত, পবিত্র ও বরকতময় প্রশংসা; তাঁর দানের প্রতিদান দেওয়া যায় না, তাঁকে ছেড়ে থাকা বা তাঁর অমুখাপেক্ষী হওয়া যায় না।",
        "Sahih al-Bukhari 5458", "https://sunnah.com/bukhari:5458", "After finishing a meal."),
    _entry("before-sleep", "Before sleep", "everyday", "بِاسْمِكَ اللَّهُمَّ أَمُوتُ وَأَحْيَا", "Bismika Allahumma amutu wa ahya",
        "In Your name, O Allah, I die and live.", "হে আল্লাহ, আপনার নামেই আমি মরি ও বাঁচি।",
        "Sahih al-Bukhari 6324", "https://sunnah.com/bukhari:6324", "When going to sleep."),
    _entry("on-waking", "On waking", "everyday",
        "الْحَمْدُ لِلَّهِ الَّذِي أَحْيَانَا بَعْدَ مَا أَمَاتَنَا وَإِلَيْهِ النُّشُورُ",
        "Alhamdulillahil-ladhi ahyana ba'da ma amatana wa ilayhin-nushur",
        "Praise be to Allah, who gave us life after sleep; to Him is resurrection.",
        "ঘুমের পর যিনি আমাদের জীবন ফিরিয়ে দিয়েছেন, সেই আল্লাহর প্রশংসা; তাঁর কাছেই পুনরুত্থান।",
        "Sahih al-Bukhari 6312", "https://sunnah.com/bukhari:6312", "On waking from sleep."),
    _entry("enter-mosque", "Entering a mosque", "everyday",
        "اللَّهُمَّ افْتَحْ لِي أَبْوَابَ رَحْمَتِكَ", "Allahummaftah li abwaba rahmatik",
        "O Allah, open the doors of Your mercy for me.", "হে আল্লাহ, আমার জন্য আপনার রহমতের দরজাগুলো খুলে দিন।",
        "Sahih Muslim 713a", "https://sunnah.com/muslim:713a", "When entering a mosque."),
    _entry("leave-mosque", "Leaving a mosque", "everyday",
        "اللَّهُمَّ إِنِّي أَسْأَلُكَ مِنْ فَضْلِكَ", "Allahumma inni as'aluka min fadlik",
        "O Allah, I ask for Your favour.", "হে আল্লাহ, আপনার অনুগ্রহ চাই।",
        "Sahih Muslim 713a", "https://sunnah.com/muslim:713a", "When leaving a mosque."),
    _entry("before-toilet", "Before entering the toilet", "everyday",
        "اللَّهُمَّ إِنِّي أَعُوذُ بِكَ مِنَ الْخُبُثِ وَالْخَبَائِثِ", "Allahumma inni a'udhu bika minal-khubuthi wal-khaba'ith",
        "O Allah, I seek Your protection from male and female evil beings.", "হে আল্লাহ, পুরুষ ও নারী শয়তান থেকে আপনার আশ্রয় চাই।",
        "Sahih al-Bukhari 142", "https://sunnah.com/bukhari:142", "Before entering the toilet."),
    _entry("rain", "When rain falls", "everyday", "اللَّهُمَّ صَيِّبًا نَافِعًا", "Allahumma sayyiban nafi'a",
        "O Allah, make it beneficial rain.", "হে আল্লাহ, উপকারী বৃষ্টি দিন।",
        "Sahih al-Bukhari 1032", "https://sunnah.com/bukhari:1032", "On seeing rain."),
)

for _item in _BASIC:
    _item.update(title=_item["transliteration"], category="general", hourly=True, context="General remembrance.")
DHIKR = _BASIC + _EXTRA
HOURLY_DHIKR = tuple(item for item in DHIKR if item["hourly"])


def search(query="", category="all"):
    words = query.casefold().split()
    return tuple(item for item in DHIKR
                 if (category == "all" or item["category"] == category)
                 and all(word in " ".join(str(value) for value in item.values()).casefold() for word in words))


def for_time(when):
    # UTC hour advances across DST's repeated local hour; no random repeats.
    utc = when.astimezone(timezone.utc)
    index = (utc.date().toordinal() * 24 + utc.hour) % len(HOURLY_DHIKR)
    return HOURLY_DHIKR[index]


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
