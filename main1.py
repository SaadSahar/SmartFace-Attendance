import face_recognition
import cv2
import os
import glob
import numpy as np
import sqlite3
from datetime import datetime
import pandas as pd
import time

# المسار إلى المجلد الذي يحتوي على الصور
path = "D:\\project\\data_student"

# إعداد قاعدة البيانات
conn = sqlite3.connect('university.db')
cursor = conn.cursor()

# جدول مع قيد فريد على الاسم (UNIQUE) كي لا تتكرر الأسماء كسجلات متعددة
cursor.execute('''
    CREATE TABLE IF NOT EXISTS recognition_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE,
        timestamp REAL
    )
''')

# مصفوفات لتخزين تشفيرات الوجوه والأسماء
images_know = []
label_know = []

# جلب جميع الملفات من المجلد
files = glob.glob(os.path.join(path, "*.*"))

# تحميل وتشفير الصور
for file in files:
    img_small = cv2.imread(file)
    if img_small is None:
        continue
    img_small = cv2.resize(img_small, (200, 200))
    img_small = cv2.cvtColor(img_small, cv2.COLOR_BGR2RGB)
    img_encode = face_recognition.face_encodings(img_small)
    if len(img_encode) > 0:
        images_know.append(img_encode[0])
        label_know.append(os.path.splitext(os.path.basename(file))[0])

print(f"Images collected: {len(images_know)}")

cap = cv2.VideoCapture(1)

# دالة لعرض محتويات قاعدة البيانات
def display_database():
    cursor.execute("""
        SELECT id, name,
               datetime(timestamp, 'unixepoch', 'localtime') AS ts_fmt
        FROM recognition_log
        ORDER BY id DESC
    """)
    records = cursor.fetchall()

    db_display = np.zeros((500, 800, 3), dtype=np.uint8) + 255
    y = 30
    cv2.putText(db_display, "ID  |  Name           |  Timestamp", (10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
    y += 30

    for row in records:
        record_text = f"{row[0]:<3} | {row[1]:<15} | {row[2]}"
        cv2.putText(db_display, record_text, (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
        y += 25
        if y > 470:
            break0

0ى    cv2.imshow("Database Records", db_display)

# مهلة عدم التكرار لنفس الشخص (ثواني) — تستخدم فقط داخل نافذة التسجيل
COOLDOWN_SECONDS = 10

# مدة نافذة التسجيل الكلية (ثواني) — بعد انتهائها يتوقف التسجيل كلياً
REGISTRATION_WINDOW_SECONDS = 20

# جملة UPSERT: إدخال أول مرة، وبعدها تحديث timestamp فقط إن مرّت ≥ COOLDOWN_SECONDS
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

# وقت بداية الجلسة لحساب العدّاد
session_start = time.time()

def draw_overlay(img, remaining, active=True):
    h, w = img.shape[:2]
    bar_height = 60
    overlay = img.copy()
    color = (0, 180, 0) if active else (0, 0, 200)  # أخضر أثناء التسجيل، أحمر بعد الانتهاء
    cv2.rectangle(overlay, (0, 0), (w, bar_height), color, -1)
    alpha = 0.35
    cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)

    if active:
        txt = f"Remaining recording time: {int(remaining)} seconde"
        sub = "سيتم تسجيل الحضور تلقائياً ضمن الوقت المحدد"
    else:
        txt = "the time done"

    cv2.putText(img, txt, (10, 25), cv2.FONT_HERSHEY_DUPLEX, 0.7, (255, 255, 255), 2)

# مسار تصدير ملف الإكسل
export_path = "D:\\project\\rr.xlsx"

# حلقة الفيديو
while True:
    ret, img = cap.read()
    if not ret:
        break

    # حساب الزمن المتبقي في نافذة التسجيل
    elapsed = time.time() - session_start
    remaining = max(0, REGISTRATION_WINDOW_SECONDS - elapsed)
    registration_active = elapsed < REGISTRATION_WINDOW_SECONDS

    # تصغير الإطار للمعالجة
    small_frame = cv2.resize(img, (0, 0), fx=0.25, fy=0.25)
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

        if matches[best_match_index] and face_distances[best_match_index] < 0.6:
            name_face_predect = label_know[best_match_index]

            # إرجاع الإحداثيات لحجم الإطار الأصلي
            top, right, bottom, left = top*4, right*4, bottom*4, left*4

            # رسم الإطار والاسم
            cv2.rectangle(img, (left, top), (right, bottom), (0, 255, 0), 2)
            cv2.putText(img, name_face_predect, (left, top - 10),
                        cv2.FONT_HERSHEY_DUPLEX, 1, (255, 0, 0), 2)

            # يتم التسجيل فقط أثناء نافذة التسجيل
            if registration_active:
                now_epoch = time.time()
                before = conn.total_changes
                cursor.execute(UPSERT_SQL, (name_face_predect, now_epoch, COOLDOWN_SECONDS))
                conn.commit()
                after = conn.total_changes

                if after > before:
                    print(f"{name_face_predect}  {datetime.fromtimestamp(now_epoch).strftime('%Y-%m-%d %H:%M:%S')}")
            # إنتهت النافذة: لا نسجل شيئاً إطلاقاً

    # تراكب العدّاد/التنبيه
    draw_overlay(img, remaining, active=registration_active)

    cv2.imshow("Face Recognition", img)

    key = cv2.waitKey(1) & 0xFF
    if key == 27:  # ESC
        # تصدير إلى Excel عند الخروج
        try:
            os.makedirs(os.path.dirname(export_path), exist_ok=True)
            data = pd.read_sql_query("""
                SELECT name AS student_name,
                       datetime(timestamp, 'unixepoch', 'localtime') AS entry_time
                FROM recognition_log
                ORDER BY student_name
            """, conn)
            data.to_excel(export_path, index=False)
            print(f"تم تصدير قاعدة البيانات إلى {export_path}")
        except Exception as e:
            print(f"تعذّر التصدير إلى Excel: {e}")
        break
    elif key == ord('d'):
        display_database()
    elif key == ord('w'):
        cursor.execute("DROP TABLE IF EXISTS recognition_log")
        conn.commit()
        # print("تم تفريغ جدول recognition_log بنجاح.")
        break

cap.release()
cv2.destroyAllWindows()
conn.close()
