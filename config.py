# -*- coding: utf-8 -*-
"""
إعدادات نظام تسجيل الحضور بالتعرف على الوجه
Configuration for SmartFace Attendance System
"""
import os
from pathlib import Path

# المسار الأساسي للمشروع
BASE_DIR = Path(__file__).parent.absolute()

# ===================== إعدادات البيانات =====================
# مجلد صور الطلاب
STUDENTS_DIR = str(BASE_DIR / "data_student")

# قاعدة البيانات
DATABASE_PATH = str(BASE_DIR / "university.db")

# ملف تصدير Excel
EXCEL_EXPORT_PATH = str(BASE_DIR / "outputs" / "attendance_export.xlsx")

# ===================== إعدادات التعرف =====================
# عتبة التعرف (0.4-0.7، الأقل = أكثر دقة)
RECOGNITION_THRESHOLD = 0.6

# حجم تصغير الإطار للسرعة
FRAME_RESIZING = 0.25

# ===================== إعدادات التسجيل =====================
# مهلة عدم التكرار لنفس الشخص (ثواني)
COOLDOWN_SECONDS = 10

# مدة نافذة التسجيل الكلية (ثواني)
REGISTRATION_WINDOW_SECONDS = 20

# ===================== إعدادات الكاميرا =====================
# فهرس الكاميرا (0 افتراضياً، 1 للكاميرا الثانية)
CAMERA_INDEX = 0

# ===================== إعدادات الصور =====================
# حجم الصور للتشفير
IMAGE_SIZE = (200, 200)

# الامتدادات المدعومة
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# إنشاء المجلدات
os.makedirs(STUDENTS_DIR, exist_ok=True)
os.makedirs(str(BASE_DIR / "outputs"), exist_ok=True)
