"""
اتصال بقاعدة بيانات Postgres دائمة (مثل Supabase) لتخزين بيانات لا يجوز
أن تُفقَد — بعكس التخزين القديم كملفات JSON على قرص خادم Render، والذي
كان يُصفَّر بالكامل مع كل عملية نشر (deploy) جديدة لأن القرص المحلي هناك
غير دائم (ephemeral)، وهذا كان السبب الحقيقي في اختفاء بيانات الطلاب بعد
كل تحديث للكود.

إن لم يكن متغيّر البيئة DATABASE_URL مضبوطًا بعد، تعمل is_configured()
بإرجاع False حتى تستمر الأجزاء التي تعتمد على هذا الملف بالعمل بطريقتها
الاحتياطية القديمة (ملف JSON) دون أن ينهار السيرفر، مع تسجيل تحذير واضح
في اللوقز يوضّح أن البيانات غير دائمة حتى تُضبَط القاعدة فعليًا.
"""
import os
import logging
import psycopg2

logger = logging.getLogger("sawti.db")

DATABASE_URL = os.getenv("DATABASE_URL", "")
_ready_tables: set[str] = set()


def is_configured() -> bool:
    return bool(DATABASE_URL)


def get_conn():
    """اتصال جديد بقاعدة البيانات. المتصل مسؤول عن إغلاقه (conn.close())."""
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL غير مضبوط")
    # sslmode=require مطلوب لمعظم مزوّدي Postgres السحابيين (مثل Supabase).
    # إن حدّد الرابط sslmode صراحةً (مثلًا sslmode=disable لقاعدة محلية في
    # الاختبارات) نحترم ما فيه ولا نفرض require.
    if "sslmode=" in DATABASE_URL:
        return psycopg2.connect(DATABASE_URL, connect_timeout=10)
    return psycopg2.connect(DATABASE_URL, sslmode="require", connect_timeout=10)


def ping() -> bool:
    """يسجّل نبضة خدمة واحدة ويؤكد أن قاعدة البيانات متاحة.

    تستخدمها مراقبة UptimeRobot المجانية عبر ``/api/health``. القراءة وحدها
    لم تكن كافية دائمًا لسياسة نشاط المشاريع المجانية في Supabase، لذلك
    نحدّث صفًا واحدًا ثابتًا بدل إنشاء سجلات متراكمة.
    """
    if not DATABASE_URL:
        return False
    try:
        ensure_table(
            "service_heartbeat",
            """
            CREATE TABLE IF NOT EXISTS service_heartbeat (
                id SMALLINT PRIMARY KEY CHECK (id = 1),
                checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """,
        )
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO service_heartbeat (id, checked_at)
                    VALUES (1, NOW())
                    ON CONFLICT (id) DO UPDATE SET checked_at = EXCLUDED.checked_at
                    """
                )
            conn.commit()
            return True
        finally:
            conn.close()
    except Exception:
        logger.warning("Database health check failed", exc_info=True)
        return False


def ensure_table(name: str, create_sql: str):
    """
    ينشئ الجدول إن لم يكن موجودًا، مرة واحدة فقط لكل عملية تشغيل للسيرفر
    (وليس عند كل طلب) لتفادي إبطاء الطلبات بلا داعٍ.
    """
    if name in _ready_tables or not DATABASE_URL:
        return
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(create_sql)
        conn.commit()
        _ready_tables.add(name)
        logger.info("Database: table '%s' ready", name)
    except Exception:
        logger.exception("Database: failed to ensure table '%s'", name)
        raise
    finally:
        conn.close()
