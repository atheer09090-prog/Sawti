import re
from app.services.spell_check import check_spelling

# قاموس الأخطاء الإملائية الشائعة
SPELLING_ERRORS = {
    # همزة الوصل والقطع
    "إنتهى": "انتهى", "إستقبل": "استقبل", "إستخدم": "استخدم",
    "إنتظر": "انتظر", "إستمر": "استمر", "إنطلق": "انطلق",
    "اسكن": "أسكن", "اسكنت": "أسكنت", "اسكنا": "أسكنا",
    "اعيش": "أعيش", "اعيشت": "أعيشت",
    "اذهب": "أذهب", "اكل": "أكل", "اكتب": "أكتب",
    "ارى": "أرى", "اريد": "أريد", "احب": "أحب",
    # التاء المربوطة والمفتوحة
    "مدرست": "مدرسة", "طالبت": "طالبة", "كتابت": "كتابة",
    # الألف المقصورة والممدودة
    "عال": "عالٍ", "مستوا": "مستوى", "مبنا": "مبنى",
    # الهمزة المتوسطة
    "يسال": "يسأل", "يقرا": "يقرأ", "يبدا": "يبدأ",
    # أخطاء شائعة
    "الكن": "لكن", "هاذا": "هذا", "هاذه": "هذه",
    "ذالك": "ذلك", "االن": "الآن",
    "ايضا": "أيضاً", "اكثر": "أكثر", "اقل": "أقل",
    "اول": "أول", "احيانا": "أحياناً", "ابدا": "أبداً",
    "اخيرا": "أخيراً", "كثيرا": "كثيراً", "جدا": "جداً",
    "قليلا": "قليلاً", "معا": "معاً", "سويا": "سوياً",
    # راءعة / رائعة
    "راءعة": "رائعة", "راءع": "رائع", "راءعت": "رائعة",
    # تمييز العدد: خمسة غرف → خمس غرف
    # (يُعالج بقاعدة منفصلة أدناه)
}

# أخطاء المطابقة العددية: المذكر مع المؤنث والعكس
GENDER_ERRORS = {
    # أعداد مع مؤنث (يجب حذف التاء)
    r'\bخمسةُ?\s+(غرف|طاولات|كراسي|نوافذ|أبواب|سيارات|شجرات|أشجار)\b': lambda m: m.group(0).replace("خمسة", "خمس"),
    r'\bأربعةُ?\s+(غرف|طاولات|كراسي|نوافذ|أبواب|سيارات)\b': lambda m: m.group(0).replace("أربعة", "أربع"),
    r'\bثلاثةُ?\s+(غرف|طاولات|كراسي|نوافذ|أبواب|سيارات)\b': lambda m: m.group(0).replace("ثلاثة", "ثلاث"),
    r'\bستةُ?\s+(غرف|طاولات|كراسي|نوافذ|أبواب|سيارات)\b': lambda m: m.group(0).replace("ستة", "ست"),
    r'\bسبعةُ?\s+(غرف|طاولات|كراسي|نوافذ|أبواب|سيارات)\b': lambda m: m.group(0).replace("سبعة", "سبع"),
    r'\bثمانيةُ?\s+(غرف|طاولات|كراسي|نوافذ|أبواب|سيارات)\b': lambda m: m.group(0).replace("ثمانية", "ثماني"),
    r'\bتسعةُ?\s+(غرف|طاولات|كراسي|نوافذ|أبواب|سيارات)\b': lambda m: m.group(0).replace("تسعة", "تسع"),
    r'\bعشرةُ?\s+(غرف|طاولات|كراسي|نوافذ|أبواب|سيارات)\b': lambda m: m.group(0).replace("عشرة", "عشر"),
}

# أدوات الربط العربية
CONNECTORS = [
    'و', 'ثم', 'أو', 'لكن', 'لذلك', 'إذن', 'حيث',
    'بينما', 'كما', 'أيضاً', 'أما', 'مع ذلك', 'بالإضافة',
    'من ناحية', 'في حين', 'رغم', 'على الرغم', 'بعد أن', 'قبل أن',
]

# الموضوع هنا جزء من التقييم، لا مجرد صورة جانبية. المفردات مرتبة في مفاهيم
# متمايزة حتى لا يحصل طالب على درجة عالية بمجرد تكرار كلمة واحدة.
TOPIC_CONCEPTS: dict[str, list[set[str]]] = {
    "home": [
        {"منزل", "المنزل", "بيت", "البيت"},
        {"غرفة", "غرف", "المطبخ", "صالة", "الحمام"},
        {"حديقة", "الحديقة", "نوافذ", "نافذة", "باب", "أبواب"},
        {"حي", "الحي", "موقع", "الموقع"},
        {"أثاث", "نظيف", "واسع", "كبيرة", "صغير"},
    ],
    "neighborhood": [
        {"نخلة", "النخلة", "نخيل"},
        {"تمر", "التمر", "ثمار"},
        {"جذع", "سعف", "أوراق"},
        {"ظل", "مزرعة", "حديقة"},
        {"طويلة", "فائدة", "فوائد"},
    ],
    "mosque": [
        {"مسجد", "المسجد"},
        {"مئذنة", "محراب", "قبة", "منبر"},
        {"صلاة", "المصلين", "وضوء"},
        {"نظيف", "هادئ", "روحانية"},
        {"حي", "موقع", "ساحة"},
    ],
}

_TOPIC_NORMALIZE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
_TOPIC_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670]")


def _normalize_topic_word(word: str) -> str:
    return _TOPIC_DIACRITICS.sub("", word).translate(_TOPIC_NORMALIZE)


def _evaluate_topic_relevance(text: str, lesson_id: str) -> dict:
    concepts = TOPIC_CONCEPTS.get(lesson_id, [])
    if not concepts:
        return {"score": 50, "hits": [], "feedback": "لم يُحدَّد موضوعٌ خاص لهذا النشاط."}
    words = {_normalize_topic_word(word) for word in re.findall(r"[\u0621-\u064A\u064B-\u065F\u0670]+", text)}
    hits = []
    for concept in concepts:
        normalized = {_normalize_topic_word(word) for word in concept}
        if words & normalized:
            hits.append(next(iter(concept)))
    count = len(hits)
    if count == 0:
        return {"score": 0, "hits": [], "feedback": "النص لا يصف موضوع النشاط. اكتب عن العناصر الظاهرة والمطلوبة في وصف الموضوع."}
    if count == 1:
        return {"score": 30, "hits": hits, "feedback": "ذكرتَ فكرة واحدة من الموضوع؛ أضف تفاصيل أخرى مرتبطة به."}
    if count == 2:
        return {"score": 55, "hits": hits, "feedback": "النص مرتبط بالموضوع جزئياً؛ أضف تفاصيل أكثر من عناصره المطلوبة."}
    if count == 3:
        return {"score": 75, "hits": hits, "feedback": "نصك مرتبط بالموضوع بشكل جيد، ويمكنك إضافة تفاصيل أكثر."}
    return {"score": 95, "hits": hits, "feedback": "نصك مرتبط بموضوع النشاط ويغطي عناصره المطلوبة."}


def evaluate_writing(text: str, min_words: int = 20, lesson_id: str = "") -> dict:
    if not text or len(text.strip()) < 10:
        return {
            "spelling_score": 0, "structure_score": 0, "overall_score": 0,
            "errors": [], "feedback": "النص قصير جداً. يرجى الكتابة أكثر.",
        }

    words = text.split()
    word_count = len(words)

    spelling_result  = _check_spelling(text, words)
    structure_result = _check_structure(text, words, word_count, min_words)
    topic_result     = _evaluate_topic_relevance(text, lesson_id)
    gender_errors    = _check_gender_agreement(text)

    # دمج أخطاء المطابقة مع أخطاء الإملاء
    all_errors = spelling_result["corrections"] + gender_errors
    error_count = len(all_errors)

    # إعادة حساب الدرجة مع الأخطاء النحوية
    total_words = max(word_count, 1)
    combined_error_rate = error_count / total_words
    adjusted_spelling = max(0, int((1 - combined_error_rate * 3) * 100))
    adjusted_spelling = min(100, adjusted_spelling)

    # لا يمكن أن يكون النص ممتازاً إذا كان خارج موضوع النشاط، حتى لو كان
    # سليماً إملائياً ومنسقاً. المحتوى له الوزن الأعلى في نشاط الوصف.
    overall = round((adjusted_spelling * 0.30) + (structure_result["score"] * 0.25) + (topic_result["score"] * 0.45))
    # النص الخارجي عن الموضوع لا يُقدّم كتقييم ناجح مهما كان طويلاً أو منظماً.
    if topic_result["score"] == 0:
        overall = min(overall, 40)

    return {
        "spelling_score": adjusted_spelling,
        "structure_score": structure_result["score"],
        "content_score": topic_result["score"],
        "overall_score": overall,
        "word_count": word_count,
        "spelling_errors": [e["wrong"] for e in all_errors],
        "spelling_corrections": all_errors,
        "errors": all_errors,
        "connectors_found": structure_result["connectors"],
        "sentences_count": structure_result["sentences"],
        "topic_hits": topic_result["hits"],
        "topic_feedback": topic_result["feedback"],
        "strengths": _get_strengths({"score": adjusted_spelling, "error_count": error_count}, structure_result, topic_result),
        "improvements": _get_improvements({"error_count": error_count}, structure_result, word_count, min_words, topic_result),
        "feedback": _generate_writing_feedback(overall, topic_result),
    }


def _check_spelling(text: str, words: list) -> dict:
    # use_ai=False عمداً: الأخطاء الإملائية أصبحت مسؤولية المحرك المحلي
    # (قاموس عربي حقيقي ٤٤ ألف كلمة + BK-Tree)، وليست Gemini بعد الآن.
    # الأخطاء النحوية/السياقية تبقى مسؤولية app/services/context_eval.py.
    result = check_spelling(text, use_ai=False)
    found_errors = result["errors"]
    errors = [e["wrong"] for e in found_errors]
    # نُبقي موضع الخطأ الدقيق في النص ليتمكن العميل من تمييز الكلمة نفسها،
    # لا مجرد البحث عن أول كلمة مماثلة.
    corrections = [{key: e[key] for key in ("wrong", "correct", "explanation", "start", "end", "source") if key in e}
                   for e in found_errors]
    total_words = max(len(words), 1)
    error_rate = len(errors) / total_words
    score = max(0, int((1 - error_rate * 3) * 100))
    return {"score": min(100, score), "errors": errors, "corrections": corrections, "error_count": len(errors)}


def _check_gender_agreement(text: str) -> list:
    errors = []
    for pattern, fix in GENDER_ERRORS.items():
        for m in re.finditer(pattern, text):
            wrong   = m.group(0)
            correct = fix(m)
            if wrong != correct:
                errors.append({"wrong": wrong, "correct": correct,
                                "explanation": "خطأ في المطابقة العددية",
                                "start": m.start(), "end": m.end(), "source": "grammar"})
    return errors


def _check_structure(text: str, words: list, word_count: int, min_words: int) -> dict:
    score = 40
    if word_count >= min_words * 2:   score += 25
    elif word_count >= min_words:      score += 15
    elif word_count >= min_words // 2: score += 5
    found_connectors = [c for c in CONNECTORS if c in text]
    score += min(20, len(found_connectors) * 5)
    punctuation_count = len(re.findall(r'[.،؟!]', text))
    if punctuation_count >= 3:   score += 10
    elif punctuation_count >= 1: score += 5
    sentences = max(1, len(re.split(r'[.!؟]', text)))
    if sentences >= 3: score += 5
    return {"score": min(100, score), "connectors": found_connectors,
            "sentences": sentences, "punctuation_count": punctuation_count}


def _get_strengths(spelling: dict, structure: dict, topic: dict) -> list:
    strengths = []
    if spelling["score"] >= 80:
        if spelling.get("error_count", 0) == 0:
            strengths.append("إملاء ممتاز بلا أي أخطاء")
        else:
            strengths.append("إملاء جيد مع أخطاء قليلة")
    if len(structure["connectors"]) >= 3:
        strengths.append("استخدام جيد لأدوات الربط")
    if structure["sentences"] >= 4:
        strengths.append("تنوع في بناء الجمل")
    if topic["score"] >= 75:
        strengths.append("التزمت بموضوع النشاط وعناصره")
    return strengths if strengths else ["استمر في الكتابة والتدريب!"]


def _get_improvements(spelling: dict, structure: dict, word_count: int, min_words: int, topic: dict) -> list:
    improvements = []
    ec = spelling["error_count"]
    if ec == 1:
        improvements.append("صحّح الخطأ الإملائي")
    elif ec > 1:
        improvements.append("صحّح الأخطاء الإملائية")
    if len(structure["connectors"]) < 2:
        improvements.append("أضف أدوات ربط مثل (لأن، لذلك، بينما، مع ذلك)")
    if word_count < min_words:
        improvements.append(f"أضف {min_words - word_count} كلمة على الأقل")
    if topic["score"] < 75:
        improvements.append(topic["feedback"])
    return improvements


def _generate_writing_feedback(overall: int, topic: dict) -> str:
    if topic["score"] == 0:
        return "لم يُحتسب النص ممتازاً لأنه لا يرتبط بموضوع النشاط. " + topic["feedback"]
    if overall >= 85:   return "ممتاز! كتابتك واضحة وصحيحة إملائياً."
    elif overall >= 70: return "جيد جداً! انتبه لبعض الأخطاء الإملائية البسيطة."
    elif overall >= 55: return "جيد! ركّز على الإملاء الصحيح وأدوات الربط."
    else:               return "استمر في التدريب! راجع قواعد الإملاء وحاول الكتابة بجمل أطول."
