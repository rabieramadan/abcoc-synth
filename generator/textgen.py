"""Generate title-like Arabic strings, author names and publishers. No ABCOC titles are used."""
import random
NOUNS = """العقل النفس الحياة السعادة النجاح الذاكرة القيادة الإدارة التاريخ الحضارة الإسلام الفقه الحديث السيرة القرآن اللغة الأدب الشعر الرواية الفلسفة المنطق الأخلاق التربية الطفل الأسرة المرأة المجتمع الاقتصاد السياسة الدولة القانون الطب الصحة الغذاء البيئة الماء الصحراء البحر الفلك الكون الرياضيات الفيزياء الكيمياء الحاسوب البرمجة الذكاء التقنية الجغرافيا عمان الخليج الأندلس بغداد دمشق القاهرة مكة المدينة الحرب السلام الحرية الثقافة التراث الفن الخط العمارة الموسيقى الإعلام الصحافة الترجمة النقد البلاغة النحو الصرف العقيدة التصوف الدعوة الزكاة الصلاة الصيام الحج الوقت الإبداع التفكير الحوار الصبر الأمل الحب الصداقة القوة الثروة المال التسويق المشاريع الجودة التخطيط البحث المعرفة العلم الجامعة المدرسة المعلم القراءة الكتابة الكلمة الإنسان الشباب""".split()
ADJ = """الحديث المعاصر الإسلامي العربي الشامل الميسر الجديد الكبير الصغير الأول المفقود الخفي العظيم الذهبي الذكي الناجح الفعال القديم الوسيط التطبيقي العملي""".split()
LEAD = """أسرار مبادئ أصول تاريخ قصة دليل فن علم مقدمة في مدخل إلى رحلة كتاب موسوعة معجم شرح دراسات في قضايا مختصر تأملات في خطوات نحو أضواء على نظرات في مفاتيح رسائل في حكايات ديوان أعلام""".replace('مقدمة في','مقدمة_في').replace('مدخل إلى','مدخل_إلى').replace('دراسات في','دراسات_في').replace('تأملات في','تأملات_في').replace('خطوات نحو','خطوات_نحو').replace('أضواء على','أضواء_على').replace('نظرات في','نظرات_في').replace('رسائل في','رسائل_في').split()
CONJ = ['و', 'بين', 'في', 'من', 'إلى', 'عن']
NUMS = ['٣', '٥', '٧', '١٠', '٢٠', '٢٧', '٥٠', '١٠٠', '101', '12', '7', '30']
COUNT_N = ['خطوة', 'قاعدة', 'سرا', 'طريقة', 'درسا', 'فكرة', 'نصيحة', 'حكاية']
FIRST = """محمد أحمد علي حسن خالد سعيد عبدالله سالم ناصر يوسف إبراهيم عمر فاطمة مريم عائشة زينب نورة سلمى هدى ليلى أسماء خديجة سعاد منى رقية حمد سيف مازن طارق هشام وليد جمال رشيد""".split()
LAST = """الحارثي البلوشي الكندي الهاشمي العامري الزدجالي السيابي الرواحي الشامسي المعمري النعيمي البوسعيدي السالمي القاسمي العبري الخروصي الشكيلي التميمي المصري الحلبي البغدادي الدمشقي المغربي التونسي الجزائري الشريف النجار الخطيب الصباغ العطار الحداد""".split()
PUB_X = """الفكر المعرفة الكتاب الثقافة الشروق النهضة الأمل الضياء الرواد الحكمة الفجر البيان القلم المنار النور الوعي الأفق الجيل الهدى الأجيال""".split()
CITY = ['مسقط', 'بيروت', 'القاهرة', 'عمّان', 'الرياض', 'دمشق', 'الكويت', 'نزوى', 'الدوحة', 'تونس']
LATIN = ['THE ART OF THINKING', 'HISTORY OF ARABIA', 'A GUIDE TO SUCCESS', 'MODERN ISLAMIC THOUGHT', 'LANGUAGE AND MIND', 'SECRETS OF MEMORY', 'Introduction to Arabic', 'Second Edition', 'Selected Essays']
SERIES = ['سلسلة المعرفة', 'سلسلة عالم الأفكار', 'الطبعة الأولى', 'الطبعة الثانية', 'الجزء الأول', 'الجزء الثاني', 'سلسلة كتب الشباب', 'رواية', 'دراسة', 'شعر']
DIAC = {'ا': '', 'ب': 'َ', 'ت': 'ِ', 'ر': 'ُ', 'م': 'ْ', 'ن': 'ّ'}

def _lead(r): return r.choice(LEAD).replace('_', ' ')
def title(r: random.Random, target_words=None):
    pats = [lambda: f"{_lead(r)} {r.choice(NOUNS)}",
            lambda: f"{r.choice(NOUNS)} {r.choice(ADJ)}",
            lambda: f"{_lead(r)} {r.choice(NOUNS)} {r.choice(ADJ)}",
            lambda: f"{r.choice(NOUNS)} {r.choice(CONJ)} {r.choice(NOUNS)}",
            lambda: f"{r.choice(NUMS)} {r.choice(COUNT_N)} {'ل' + r.choice(NOUNS)}",
            lambda: f"{_lead(r)} {r.choice(NOUNS)} و{r.choice(NOUNS)}",
            lambda: f"{r.choice(NOUNS)}",
            lambda: f"{_lead(r)} {r.choice(NOUNS)} {r.choice(CONJ)} {r.choice(NOUNS)} {r.choice(ADJ)}"]
    best = None
    for _ in range(30):
        t = r.choice(pats)()
        if target_words is None or len(t.split()) == target_words: return t
        if best is None or abs(len(t.split()) - target_words) < abs(len(best.split()) - target_words): best = t
    while target_words and len(best.split()) < target_words: best += ' ' + r.choice(NOUNS + ADJ)
    return best
def subtitle(r): return f"{_lead(r)} {r.choice(NOUNS)} {r.choice(CONJ)} {r.choice(NOUNS)}"
def author(r):
    pre = r.choice(['', '', '', 'د. ', 'أ. د. ', 'تأليف: ', 'بقلم '])
    return pre + f"{r.choice(FIRST)} {r.choice(FIRST) if r.random() < .4 else ''} {r.choice(LAST)}".replace('  ', ' ')
def publisher(r):
    p = f"دار {r.choice(PUB_X)}" + (' للنشر والتوزيع' if r.random() < .5 else '')
    return p + (f" - {r.choice(CITY)}" if r.random() < .3 else '')
def series(r): return r.choice(SERIES)
def latin(r): return r.choice(LATIN)
def add_diacritics(s, r, rate=0.25):
    return ''.join(c + (DIAC.get(c, '') if r.random() < rate else '') for c in s)
