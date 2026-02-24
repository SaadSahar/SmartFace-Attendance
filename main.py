# -*- coding: utf-8 -*-
"""
SmartFace Attendance System
نظام تسجيل الحضور الذكي بالتعرف على الوجه

Author: Saad Sahar
"""
import face_recognition
import cv2
import os
import glob
import numpy as np
import sqlite3
from datetime import datetime
import pandas as pd
import time

# استيراد الإعدادات
from config import (
    STUDENTS_DIR, DATABASE_PATH, EXCEL_EXPORT_PATH,
    RECOGNITION_THRESHOLD, FRAME_RESIZING,
    COOLDOWN_SECONDS, REGISTRATION_WINDOW_SECONDS,
    CAMERA_INDEX, IMAGE_SIZE, SUPPORTED_EXTENSIONS
)

print("=" * 60)
print("SmartFace Attendance System - نظام تسجيل الحضور الذكي")
print("=" * 60)

# إعداد قاعدة البيانات
conn = sqlite3.connect(DATABASE_PATH)
cursor = conn.cursor()

cursor.execute('''
    CREATE TABLE IF NOT EXISTS recognition_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE,
        timestamp REAL
    )
''')
conn.commit()

# مصفوفات لتخزين تشفيرات الوجوه والأسماء
images_know = []
label_know = []

# جلب جميع الملفات من المجلد
files = glob.glob(os.path.join(STUDENTS_DIR, "*.*"))

# تحميل وتشفير الصور
print(f"\n[1] تحميل صور الطلاب من: {STUDENTS_DIR}")
for file in files:
    ext = os.path.splitext(file)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        continue
    
    img_small = cv2.imread(file)
    if img_small is None:
        continue
    
    img_small = cv2.resize(img_small, IMAGE_SIZE)
    img_small = cv2.cvtColor(img_small, cv2.COLOR_BGR2RGB)
    img_encode = face_recognition.face_encodings(img_small)
    
    if len(img_encode) > 0:
        images_know.append(img_encode[0])
        label_know.append(os.path.splitext(os.path.basename(file))[0])

print(f"    ✓ تم تحميل {len(images_know)} صورة طالب")

if len(images_know) == 0:
    print("\n⚠️ تحذير: لا توجد صور طلاب في المجلد!")
    print(f"   أضف صور الطلاب في: {STUDENTS_DIR}")
    print("   (اسم الملف = اسم الطالب)")

# فتح الكاميرا
print(f"\n[2] تشغيل الكاميرا (الفهرس {CAMERA_INDEX})...")
cap = cv2.VideoCapture(CAMERA_INDEX)

if not cap.isOpened():
    print("❌ خطأ: لم يتم فتح الكاميرا!")
    conn.close()
    exit()

print(f"\n[3] بدء التسجيل ({REGISTRATION_WINDOW_SECONDS} ثانية)")
print("    اضغط ESC للخروج | D لعرض السجلات | W لمسح السجلات")
print("-" * 60)

# جملة UPSERT
UPSERT_SQL = """
INSERT INTO recognition_log (name, timestamp)
VALUES (?, ?)
ON CONFLICT(name) DO UPDATE SET
    timestamp = CASE
        WHEN excluded.timestamp - recognition_log.timestamp >= ?
        THEN excluded.timestamp
        ELSE recognition_log.timestamp
    END
"""

# وقت بداية الجلسة
session_start = time.time()

def draw_overlay(img, remaining, active=True):
    """رسم شريط الحالة العلوي"""
    h, w = img.shape[:2]
    bar_height = 60
    overlay = img.copy()
    color = (0, 180, 0) if active else (0, 0, 200)
    cv2.rectangle(overlay, (0, 0), (w, bar_height), color, -1)
    alpha = 0.35
    cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)

    if active:
        txt = f"Remaining: {int(remaining)}s"
        sub = "Attendance registration active"
    else:
        txt = "Time Complete"
        sub = "Press ESC to exit"
    
    cv2.putText(img, txt, (10, 25), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 2)
    cv2.putText(img, sub, (10, 50), cv2.FONT_HERSHEY_DUPLEX, 0.5, (255, 255, 255), 1)

def display_database():
    """عرض محتويات قاعدة البيانات"""
    cursor.execute("""
        SELECT id, name,
               datetime(timestamp, 'unixepoch', 'localtime') AS ts_fmt
        FROM recognition_log
        ORDER BY id DESC
    """)
    records = cursor.fetchall()

    db_display = np.zeros((500, 800, 3), dtype=np.uint8) + 255
    y = 30
    cv2.putText(db_display, "ID  |  Student Name        |  Time", (10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
    y += 30

    for row in records:
        record_text = f"{row[0]:<3} | {row[1]:<20} | {row[2]}"
        cv2.putText(db_display, record_text, (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
        y += 25
        if y > 470:
            break

    cv2.imshow("Database Records", db_display)

# حلقة الفيديو
while True:
    ret, img = cap.read()
    if not ret:
        break

    # حساب الزمن المتبقي
    elapsed = time.time() - session_start
    remaining = max(0, REGISTRATION_WINDOW_SECONDS - elapsed)
    registration_active = elapsed < REGISTRATION_WINDOW_SECONDS

    # تصغير الإطار للمعالجة
    small_frame = cv2.resize(img, (0, 0), fx=FRAME_RESIZING, fy=FRAME_RESIZING)
    rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

    # كشف الوجوه وتشفيرها
    face_locations = face_recognition.face_locations(rgb_small_frame)
    face_encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)

    for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
        if not images_know:
            continue

        matches = face_recognition.compare_faces(images_know, face_encoding)
        face_distances = face_recognition.face_distance(images_know, face_encoding)
        best_match_index = np.argmin(face_distances)

        if matches[best_match_index] and face_distances[best_match_index] < RECOGNITION_THRESHOLD:
            name_face_predect = label_know[best_match_index]

            # إرجاع الإحداثيات لحجم الإطار الأصلي
            scale = int(1 / FRAME_RESIZING)
            top, right, bottom, left = top*scale, right*scale, bottom*scale, left*scale

            # رسم الإطار والاسم
            cv2.rectangle(img, (left, top), (right, bottom), (0, 255, 0), 2)
            cv2.putText(img, name_face_predect, (left, top - 10),
                        cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 0, 0), 2)

            # التسجيل أثناء نافذة التسجيل
            if registration_active:
                now_epoch = time.time()
                before = conn.total_changes
                cursor.execute(UPSERT_SQL, (name_face_predect, now_epoch, COOLDOWN_SECONDS))
                conn.commit()
                after = conn.total_changes

                if after > before:
                    ts = datetime.fromtimestamp(now_epoch).strftime('%Y-%m-%d %H:%M:%S')
                    print(f"✓ {name_face_predect} @ {ts}")

    # تراكب العدّاد
    draw_overlay(img, remaining, active=registration_active)

    cv2.imshow("SmartFace Attendance", img)

    key = cv2.waitKey(1) & 0xFF
    if key == 27:  # ESC
        # تصدير إلى Excel
        try:
            data = pd.read_sql_query("""
                SELECT name AS student_name,
                       datetime(timestamp, 'unixepoch', 'localtime') AS entry_time
                FROM recognition_log
                ORDER BY student_name
            """, conn)
            data.to_excel(EXCEL_EXPORT_PATH, index=False)
            print(f"\n✓ تم التصدير إلى: {EXCEL_EXPORT_PATH}")
        except Exception as e:
            print(f"خطأ في التصدير: {e}")
        break
    elif key == ord('d'):
        display_database()
    elif key == ord('w'):
        cursor.execute("DROP TABLE IF EXISTS recognition_log")
        conn.commit()
        print("✓ تم مسح السجلات")

cap.release()
cv2.destroyAllWindows()
conn.close()

print("\n" + "=" * 60)
print("تم إغلاق النظام.")
print("=" * 60)
