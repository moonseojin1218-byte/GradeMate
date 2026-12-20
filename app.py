
import streamlit as st
import sqlite3
import hashlib
import secrets
import hmac
from datetime import datetime
from PIL import Image
import pytesseract

st.set_page_config(
    page_title="GradeMate",
    page_icon="📚",
    layout="wide"
)

# =========================
# 데이터베이스
# =========================

conn = sqlite3.connect(
    "grademate.db",
    check_same_thread=False
)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    salt TEXT NOT NULL,
    password_hash TEXT NOT NULL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    subject TEXT NOT NULL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL,
    page INTEGER NOT NULL,
    question INTEGER NOT NULL,
    answer TEXT NOT NULL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student TEXT,
    book_name TEXT,
    score REAL,
    correct_count INTEGER,
    total_count INTEGER,
    wrong_answers TEXT,
    created_at TEXT
)
""")

conn.commit()

# =========================
# 비밀번호 보안
# =========================

def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        200000
    ).hex()

# =========================
# 로그인 상태
# =========================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user_email" not in st.session_state:
    st.session_state.user_email = ""

# =========================
# 로그인 / 회원가입
# =========================

if not st.session_state.logged_in:

    st.title("📚 GradeMate")
    st.caption("AI Academy Grading Platform")

    login_tab, signup_tab = st.tabs(
        ["로그인", "회원가입"]
    )

    with login_tab:
        st.subheader("로그인")

        with st.form("login_form"):
            email = st.text_input("이메일")
            password = st.text_input(
                "비밀번호",
                type="password"
            )
            login_button = st.form_submit_button(
                "로그인",
                use_container_width=True
            )

        if login_button:
            user = cursor.execute("""
                SELECT id, salt, password_hash
                FROM users
                WHERE email = ?
            """, (email.strip().lower(),)).fetchone()

            if user:
                user_id, salt, saved_hash = user
                entered_hash = hash_password(password, salt)

                if hmac.compare_digest(
                    entered_hash,
                    saved_hash
                ):
                    st.session_state.logged_in = True
                    st.session_state.user_email = email.strip().lower()
                    st.session_state.user_id = user_id
                    st.rerun()
                else:
                    st.error("이메일 또는 비밀번호가 올바르지 않습니다.")
            else:
                st.error("이메일 또는 비밀번호가 올바르지 않습니다.")

    with signup_tab:
        st.subheader("회원가입")

        with st.form("signup_form"):
            new_email = st.text_input("이메일 주소")
            new_password = st.text_input(
                "비밀번호",
                type="password"
            )
            confirm_password = st.text_input(
                "비밀번호 확인",
                type="password"
            )

            signup_button = st.form_submit_button(
                "회원가입",
                use_container_width=True
            )

        if signup_button:
            email_value = new_email.strip().lower()

            if not email_value or "@" not in email_value:
                st.error("올바른 이메일을 입력해 주세요.")

            elif len(new_password) < 8:
                st.error("비밀번호는 8자 이상이어야 합니다.")

            elif new_password != confirm_password:
                st.error("비밀번호가 일치하지 않습니다.")

            else:
                salt = secrets.token_hex(16)
                password_hash = hash_password(
                    new_password,
                    salt
                )

                try:
                    cursor.execute("""
                        INSERT INTO users
                        (email, salt, password_hash)
                        VALUES (?, ?, ?)
                    """, (
                        email_value,
                        salt,
                        password_hash
                    ))

                    conn.commit()
                    st.success(
                        "회원가입이 완료됐습니다. 로그인해 주세요."
                    )

                except sqlite3.IntegrityError:
                    st.error("이미 가입된 이메일입니다.")

    conn.close()
    st.stop()

# =========================
# 로그인 후 화면
# =========================

st.sidebar.success(
    f"로그인: {st.session_state.user_email}"
)

if st.sidebar.button("로그아웃"):
    st.session_state.logged_in = False
    st.session_state.user_email = ""
    st.session_state.pop("user_id", None)
    st.rerun()

st.title("📚 GradeMate")
st.caption("학원 시험 채점 및 성적 관리")

# =========================
# 샘플 문제집
# =========================

cursor.execute("SELECT COUNT(*) FROM books")

if cursor.fetchone()[0] == 0:
    cursor.executemany("""
        INSERT INTO books (name, subject)
        VALUES (?, ?)
    """, [
        ("GradeMate 수학 중1 샘플", "수학"),
        ("GradeMate 수학 중2 샘플", "수학"),
        ("GradeMate 영어 단어 샘플", "영어")
    ])

    conn.commit()

# =========================
# 1. 문제집 선택
# =========================

st.header("1. 📖 문제집 선택")

books = cursor.execute("""
    SELECT id, name, subject
    FROM books
    ORDER BY id
""").fetchall()

keyword = st.text_input("문제집 검색")
subject = st.selectbox(
    "과목",
    ["전체", "수학", "영어"]
)

filtered = [
    b for b in books
    if (subject == "전체" or b[2] == subject)
    and keyword.lower() in b[1].lower()
]

selected_id = None
selected_name = None

if filtered:
    options = {
        b[1]: b[0] for b in filtered
    }

    selected_name = st.selectbox(
        "문제집 선택",
        list(options.keys())
    )

    selected_id = options[selected_name]
    st.success(f"선택한 문제집: {selected_name}")

else:
    st.warning("검색 결과가 없습니다.")

st.divider()

# =========================
# 2. 정답 데이터 등록
# =========================

st.header("2. 📝 정답 데이터 등록")

if selected_id is not None:

    with st.form("answer_form"):
        page = st.number_input(
            "페이지",
            min_value=1,
            value=1
        )

        question = st.number_input(
            "문제 번호",
            min_value=1,
            value=1
        )

        answer = st.text_input("정답")

        save = st.form_submit_button("정답 저장")

        if save:
            if answer.strip():
                cursor.execute("""
                    INSERT INTO answers
                    (book_id, page, question, answer)
                    VALUES (?, ?, ?, ?)
                """, (
                    selected_id,
                    int(page),
                    int(question),
                    answer.strip()
                ))

                conn.commit()
                st.success("정답 저장 완료!")
            else:
                st.warning("정답을 입력해 주세요.")

st.divider()

# =========================
# 3. 저장된 정답
# =========================

st.header("3. 📚 저장된 정답")

if selected_id is not None:

    saved_answers = cursor.execute("""
        SELECT page, question, answer
        FROM answers
        WHERE book_id = ?
        ORDER BY page, question
    """, (selected_id,)).fetchall()

    if saved_answers:
        for p, q, a in saved_answers:
            st.write(
                f"페이지 {p} / 문제 {q} / 정답 {a}"
            )
    else:
        st.info("저장된 정답이 없습니다.")

st.divider()

# =========================
# 4. 시험지 촬영 및 OCR
# =========================

st.header("4. 📸 시험지 촬영 및 글자 인식")

photo = st.camera_input("시험지 촬영")

if photo is not None:

    image = Image.open(photo).convert("RGB")

    st.image(
        image,
        caption="촬영한 시험지",
        use_container_width=True
    )

    if st.button("사진에서 글자 읽기"):

        try:
            with st.spinner("글자를 읽는 중입니다..."):

                extracted_text = pytesseract.image_to_string(
                    image,
                    lang="kor+eng"
                )

            st.subheader("인식된 글자")

            if extracted_text.strip():
                st.text_area(
                    "OCR 결과",
                    extracted_text,
                    height=250
                )
            else:
                st.warning(
                    "글자를 인식하지 못했습니다. "
                    "사진을 밝고 선명하게 다시 촬영해 주세요."
                )

        except Exception as e:
            st.error(f"OCR 오류: {e}")

st.divider()

# =========================
# 5. 학생 답안 및 채점
# =========================

st.header("5. ✏️ 학생 답안 입력 및 채점")

if selected_id is not None:

    correct_answers = cursor.execute("""
        SELECT question, answer
        FROM answers
        WHERE book_id = ?
        ORDER BY question
    """, (selected_id,)).fetchall()

    if correct_answers:

        with st.form("grading_form"):

            student_name = st.text_input("학생 이름")

            student_answers = {}

            for q_num, correct in correct_answers:
                student_answers[q_num] = st.text_input(
                    f"{q_num}번 학생 답안",
                    key=f"student_{selected_id}_{q_num}"
                )

            grade = st.form_submit_button(
                "채점 및 결과 저장"
            )

        if grade:

            total = len(correct_answers)
            score = 0
            wrong = []

            for q_num, correct in correct_answers:

                student = student_answers[q_num].strip()

                if student == correct.strip():
                    score += 1
                else:
                    wrong.append(
                        f"{q_num}번: 학생 답 {student or '미입력'} / 정답 {correct}"
                    )

            percentage = round(
                score / total * 100,
                1
            )

            cursor.execute("""
                INSERT INTO results
                (student, book_name, score,
                 correct_count, total_count,
                 wrong_answers, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                student_name or "이름 없음",
                selected_name,
                percentage,
                score,
                total,
                "\n".join(wrong),
                datetime.now().strftime("%Y-%m-%d %H:%M")
            ))

            conn.commit()

            st.success("채점 결과가 저장됐습니다.")
            st.metric("점수", f"{percentage}점")
            st.write(f"맞힌 문제: {score}/{total}")

            if wrong:
                st.subheader("오답 목록")

                for item in wrong:
                    st.error(item)
            else:
                st.success("모든 문제를 맞혔습니다!")

    else:
        st.info("먼저 정답 데이터를 등록해 주세요.")

st.divider()

# =========================
# 6. 학생 성적 기록
# =========================

st.header("6. 📊 학생 성적 기록")

history = cursor.execute("""
    SELECT student, book_name, score,
           correct_count, total_count,
           wrong_answers, created_at
    FROM results
    ORDER BY id DESC
""").fetchall()

if history:

    for record in history:

        student, book, score, correct, total, wrong, date = record

        with st.expander(
            f"{student} | {score}점 | {date}"
        ):

            st.write(f"문제집: {book}")
            st.write(f"정답: {correct}/{total}")
            st.write(f"점수: {score}점")

            if wrong:
                st.write("오답 기록:")
                st.text(wrong)
            else:
                st.write("오답이 없습니다.")

else:
    st.info("아직 저장된 성적 기록이 없습니다.")

conn.close()
