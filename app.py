import base64
import os
import re
import secrets
import sqlite3
import string
import time
from datetime import date, datetime, timedelta
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_file, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFError, CSRFProtect, generate_csrf
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db, init_app
from services import (
    make_ticket_pdf,
    make_ticket_qr_png,
    publish_booking_notification,
    razorpay_client,
    verify_razorpay_signature,
)

load_dotenv()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY", "local-development-key-change-me"),
        DATABASE_PATH=os.getenv("DATABASE_PATH", os.path.join(app.instance_path, "movie_magic.sqlite")),
        PAYMENT_MODE=os.getenv("PAYMENT_MODE", "demo").lower(),
        RAZORPAY_KEY_ID=os.getenv("RAZORPAY_KEY_ID", ""),
        RAZORPAY_KEY_SECRET=os.getenv("RAZORPAY_KEY_SECRET", ""),
        AWS_REGION=os.getenv("AWS_REGION", "ap-south-1"),
        S3_BUCKET=os.getenv("S3_BUCKET", ""),
        SNS_TOPIC_ARN=os.getenv("SNS_TOPIC_ARN", ""),
        DYNAMODB_TABLE_PREFIX=os.getenv("DYNAMODB_TABLE_PREFIX", "movie-magic"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        WTF_CSRF_TIME_LIMIT=3600,
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)
    csrf = CSRFProtect(app)
    Limiter(get_remote_address, app=app, default_limits=["200 per hour"])
    init_app(app)

    @app.context_processor
    def inject_user():
        user = session.get("user")
        if user:
            user = get_db().execute(
                "SELECT id,name,email,role,phone,avatar_url FROM users WHERE id=?",
                (user["id"],),
            ).fetchone()
            user = dict(user) if user else None
        return {"current_user": user, "csrf_token": generate_csrf}

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        if request.path.startswith("/api/"):
            return jsonify(error="Your session token expired. Refresh and try again."), 400
        return error.description, 400

    def login_required(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user"):
                return jsonify(error="Please log in to continue."), 401
            return fn(*args, **kwargs)
        return wrapped

    def admin_required(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user"):
                return jsonify(error="Please log in to continue."), 401
            if session["user"]["role"] != "admin":
                return jsonify(error="Administrator access required."), 403
            return fn(*args, **kwargs)
        return wrapped

    def seed_data():
        db = get_db()
        if db.execute("SELECT COUNT(*) FROM movies").fetchone()[0]:
            first_movie = db.execute("SELECT title FROM movies WHERE id=1").fetchone()
            if first_movie and first_movie["title"] in ("The Last Light", "Vrushakarma"):
                catalog_updates = [
                    ("Vrushakarma", "https://upload.wikimedia.org/wikipedia/en/e/ef/Vrushakarma_%28film%29_poster.jpg", "https://www.youtube.com/watch?v=R3AzRsIqxb0", 1),
                    ("Idupu Kayitham", "https://m.media-amazon.com/images/M/MV5BNTliNmUwM2MtMjIzYi00NzYzLThjM2MtNDQ1OGI1MmZlYjkzXkEyXkFqcGc@._V1_.jpg", "https://www.youtube.com/watch?v=0antxe2uIOc", 2),
                    ("Alias Rukmini", "https://upload.wikimedia.org/wikipedia/en/6/67/Alias_Rukmini_poster.jpg", "https://www.youtube.com/watch?v=8urHCf_FasA", 3),
                    ("Avengers: Doomsday", "https://upload.wikimedia.org/wikipedia/en/e/ee/Avengers_Doomsday_poster.jpg", "https://www.youtube.com/watch?v=irVNGjRFZGk", 4),
                    ("Dada", "https://upload.wikimedia.org/wikipedia/en/3/3d/Dada_%282023_film%29.jpg", "https://www.youtube.com/watch?v=23mMdgo0prk", 5),
                ]
                db.executemany(
                    "UPDATE movies SET title=?,poster_url=?,trailer_url=? WHERE id=?",
                    catalog_updates,
                )
            return
        movies = [
            ("Vrushakarma", "https://upload.wikimedia.org/wikipedia/en/e/ef/Vrushakarma_%28film%29_poster.jpg", "https://www.youtube.com/watch?v=R3AzRsIqxb0", "A determined crew races against time to save their city in this spectacular adventure.", "Adventure, Sci-Fi", "English", 142, "2026-10-12", "Maya Rao, Arjun Dev", "K. Sharma", 8.4, "U/A", "now_showing"),
            ("Idupu Kayitham", "https://m.media-amazon.com/images/M/MV5BNTliNmUwM2MtMjIzYi00NzYzLThjM2MtNDQ1OGI1MmZlYjkzXkEyXkFqcGc@._V1_.jpg", "https://www.youtube.com/watch?v=0antxe2uIOc", "One unforgettable night brings two strangers together in a heartwarming story.", "Drama, Romance", "Hindi", 128, "2026-11-02", "Anaya Sen, Kabir Malhotra", "R. Mehta", 7.9, "U/A", "now_showing"),
            ("Alias Rukmini", "https://upload.wikimedia.org/wikipedia/en/6/67/Alias_Rukmini_poster.jpg", "https://www.youtube.com/watch?v=8urHCf_FasA", "A daring heist unfolds across the neon-lit streets of a future metropolis.", "Action, Thriller", "English", 136, "2026-09-28", "Dev Patel, Tara Iyer", "S. Kapoor", 8.1, "A", "now_showing"),
            ("Avengers: Doomsday", "https://upload.wikimedia.org/wikipedia/en/e/ee/Avengers_Doomsday_poster.jpg", "https://www.youtube.com/watch?v=irVNGjRFZGk", "A young dreamer discovers a hidden world inside an abandoned library.", "Fantasy, Family", "Hindi", 119, "2027-01-15", "Ira Khanna, Neil Bose", "P. Nair", 0, "U", "upcoming"),
            ("Dada", "https://upload.wikimedia.org/wikipedia/en/3/3d/Dada_%282023_film%29.jpg", "https://www.youtube.com/watch?v=23mMdgo0prk", "Humanity's first signal from deep space changes everything.", "Sci-Fi, Drama", "English", 151, "2027-02-20", "Riya Das, Ethan Cole", "A. Roy", 0, "U/A", "upcoming"),
            ("A Little More Time", "https://images.unsplash.com/photo-1478720568477-152d9b164e26?auto=format&fit=crop&w=700&q=85", "https://www.youtube.com/results?search_query=movie+trailer", "A touching family story about second chances and being there for each other.", "Family, Comedy", "Tamil", 124, "2026-08-19", "Meera Nair, Vijay Rao", "D. Kumar", 8.6, "U", "now_showing"),
        ]
        db.executemany(
            """INSERT INTO movies(title,poster_url,trailer_url,description,genre,language,duration_minutes,
               release_date,cast,director,rating,certification,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            movies,
        )
        theatres = [
            ("PVR Orion", "Bengaluru", "Rajajinagar, Bengaluru", "Dolby Atmos, Parking, Food court"),
            ("Cinepolis Nexus", "Bengaluru", "Koramangala, Bengaluru", "Recliners, 4K, Parking"),
            ("INOX Megaplex", "Mumbai", "Malad West, Mumbai", "IMAX, Dolby Atmos, Food court"),
            ("PVR Phoenix", "Mumbai", "Lower Parel, Mumbai", "Luxury seats, Parking, 4K"),
            ("Sathyam Cinemas", "Chennai", "Royapettah, Chennai", "Dolby Atmos, Parking"),
        ]
        db.executemany("INSERT INTO theatres(name,city,address,facilities) VALUES(?,?,?,?)", theatres)
        screens = []
        for theatre_id in range(1, len(theatres) + 1):
            screens.extend([(theatre_id, "Screen 1"), (theatre_id, "Screen 2")])
        db.executemany("INSERT INTO screens(theatre_id,name) VALUES(?,?)", screens)
        today = date.today()
        show_records = []
        seeded_movies = (1, 2, 3, 6)
        for screen_id in range(1, len(screens) + 1):
            if (screen_id - 1) // 2 not in (0, 1, 2):
                continue
            for day_offset in range(7):
                show_date = (today + timedelta(days=day_offset)).isoformat()
                for slot_index, show_time in enumerate(("10:30", "14:00", "18:15", "21:30")):
                    movie_id = seeded_movies[(screen_id + day_offset + slot_index) % len(seeded_movies)]
                    show_records.append(
                        (movie_id, screen_id, show_date, show_time, 18000, 26000, 38000)
                    )
        db.executemany(
            """INSERT INTO shows(movie_id,screen_id,show_date,show_time,regular_price,premium_price,recliner_price)
               VALUES(?,?,?,?,?,?,?)""",
            show_records,
        )
        seat_records = []
        show_rows = db.execute("SELECT id FROM shows").fetchall()
        for show in show_rows:
            for row_index, row in enumerate(string.ascii_uppercase[:8]):
                category = "regular" if row_index < 4 else "premium" if row_index < 7 else "recliner"
                for seat_num in range(1, 11):
                    seat_records.append((show["id"], f"{row}{seat_num}", category))
        db.executemany("INSERT INTO seats(show_id,label,category) VALUES(?,?,?)", seat_records)
        admin_email = os.getenv("ADMIN_EMAIL", "admin@moviemagic.local").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")
        db.execute(
            """INSERT OR IGNORE INTO users(name,email,password_hash,role)
               VALUES(?,?,?,'admin')""",
            ("Movie Magic Admin", admin_email, generate_password_hash(admin_password)),
        )

    with app.app_context():
        seed_data()

    @app.get("/")
    def index():
        seed_data()
        return render_template("index.html")

    @app.get("/health")
    def health():
        get_db().execute("SELECT 1")
        return jsonify(status="ok", database="connected")

    @app.get("/api/movies")
    def movies_list():
        db = get_db()
        query = request.args.get("q", "").strip()
        city = request.args.get("city", "").strip()
        genre = request.args.get("genre", "").strip()
        language = request.args.get("language", "").strip()
        status = request.args.get("status", "").strip()
        sql = "SELECT DISTINCT m.* FROM movies m"
        params = []
        conditions = []
        if city:
            sql += " JOIN shows sh ON sh.movie_id=m.id JOIN screens sc ON sc.id=sh.screen_id JOIN theatres th ON th.id=sc.theatre_id"
            conditions.append("th.city=?")
            params.append(city)
        if query:
            conditions.append("(m.title LIKE ? OR m.genre LIKE ? OR m.cast LIKE ?)")
            params.extend([f"%{query}%"] * 3)
        if genre:
            conditions.append("m.genre LIKE ?")
            params.append(f"%{genre}%")
        if language:
            conditions.append("m.language=?")
            params.append(language)
        if status in ("now_showing", "upcoming"):
            conditions.append("m.status=?")
            params.append(status)
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY CASE WHEN m.id BETWEEN 1 AND 5 THEN m.id ELSE 6 END, CASE m.status WHEN 'now_showing' THEN 0 ELSE 1 END, m.rating DESC, m.title"
        return jsonify(movies=[dict(row) for row in db.execute(sql, params).fetchall()])

    @app.get("/api/cities")
    def cities_list():
        rows = get_db().execute("SELECT DISTINCT city FROM theatres ORDER BY city").fetchall()
        return jsonify(cities=[row["city"] for row in rows])

    @app.get("/api/theatres")
    def theatres_list():
        city = request.args.get("city", "").strip()
        rows = get_db().execute(
            """SELECT th.id AS theatre_id,th.name AS theatre_name,th.city,th.address,th.facilities,
                      sh.id AS show_id,sh.show_date,sh.show_time,m.title AS movie_title,
                      sh.regular_price,
                      COUNT(CASE WHEN se.status='available' THEN 1 END) AS available_seats
               FROM theatres th
               LEFT JOIN screens sc ON sc.theatre_id=th.id
               LEFT JOIN shows sh ON sh.screen_id=sc.id AND sh.show_date BETWEEN ? AND ?
               LEFT JOIN movies m ON m.id=sh.movie_id
               LEFT JOIN seats se ON se.show_id=sh.id
               WHERE (?='' OR th.city=?)
               GROUP BY th.id,sc.id,sh.id
               ORDER BY th.city,th.name,sh.show_date,sh.show_time""",
            (date.today().isoformat(), (date.today() + timedelta(days=2)).isoformat(), city, city),
        ).fetchall()
        theatres = {}
        for row in rows:
            theatre = theatres.setdefault(row["theatre_id"], {
                "id": row["theatre_id"],
                "name": row["theatre_name"],
                "city": row["city"],
                "address": row["address"],
                "facilities": row["facilities"],
                "shows": [],
            })
            if row["show_id"]:
                theatre["shows"].append({
                    "id": row["show_id"],
                    "date": row["show_date"],
                    "time": row["show_time"],
                    "movie": row["movie_title"],
                    "price": row["regular_price"],
                    "available_seats": row["available_seats"],
                })
        return jsonify(theatres=list(theatres.values()))

    @app.get("/api/movies/<int:movie_id>/shows")
    def movie_shows(movie_id):
        db = get_db()
        city = request.args.get("city", "").strip()
        show_date = request.args.get("date", "").strip()
        sql = """SELECT sh.*, sc.name AS screen_name, th.id AS theatre_id, th.name AS theatre_name,
                 th.city, th.address, th.facilities, COUNT(CASE WHEN se.status='available' THEN 1 END) AS available_seats
                 FROM shows sh JOIN screens sc ON sc.id=sh.screen_id JOIN theatres th ON th.id=sc.theatre_id
                 LEFT JOIN seats se ON se.show_id=sh.id WHERE sh.movie_id=?"""
        params = [movie_id]
        if city:
            sql += " AND th.city=?"
            params.append(city)
        if show_date:
            sql += " AND sh.show_date=?"
            params.append(show_date)
        else:
            sql += " AND sh.show_date>=?"
            params.append(date.today().isoformat())
        sql += " GROUP BY sh.id ORDER BY sh.show_date, sh.show_time, th.name"
        return jsonify(shows=[dict(row) for row in db.execute(sql, params).fetchall()])

    @app.get("/api/shows/<int:show_id>/seats")
    def show_seats(show_id):
        db = get_db()
        show = db.execute("SELECT id FROM shows WHERE id=?", (show_id,)).fetchone()
        if not show:
            abort(404)
        db.execute("UPDATE seats SET status='available',lock_token=NULL,lock_user_id=NULL,lock_expires_at=NULL WHERE show_id=? AND status='locked' AND lock_expires_at<=?", (show_id, time.time()))
        rows = db.execute("SELECT label,category,status FROM seats WHERE show_id=? ORDER BY label", (show_id,)).fetchall()
        prices = db.execute("SELECT regular_price,premium_price,recliner_price FROM shows WHERE id=?", (show_id,)).fetchone()
        return jsonify(seats=[dict(row) for row in rows], prices=dict(prices), lock_duration_seconds=300)

    @app.post("/api/register")
    def register():
        data = request.get_json(silent=True) or {}
        name, email, password = str(data.get("name", "")).strip(), str(data.get("email", "")).strip().lower(), str(data.get("password", ""))
        if len(name) < 2 or len(name) > 80:
            return jsonify(error="Name must be between 2 and 80 characters."), 400
        if "@" not in email or len(email) > 254:
            return jsonify(error="Enter a valid email address."), 400
        if len(password) < 10:
            return jsonify(error="Password must be at least 10 characters."), 400
        try:
            db = get_db()
            db.execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)", (name, email, generate_password_hash(password)))
            user = db.execute("SELECT id,name,email,role,phone,avatar_url FROM users WHERE email=?", (email,)).fetchone()
        except sqlite3.IntegrityError:
            return jsonify(error="An account with that email already exists."), 409
        session.clear()
        session["user"] = dict(user)
        session.permanent = True
        return jsonify(user=dict(user)), 201

    @app.post("/api/login")
    def login():
        data = request.get_json(silent=True) or {}
        email = str(data.get("email", "")).strip().lower()
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not user or not check_password_hash(user["password_hash"], str(data.get("password", ""))):
            return jsonify(error="Email or password is incorrect."), 401
        session.clear()
        session["user"] = {key: user[key] for key in ("id", "name", "email", "role", "phone")}
        session.permanent = True
        return jsonify(user={**session["user"], "avatar_url": user["avatar_url"]})

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get("/api/profile")
    @login_required
    def profile():
        user = get_db().execute(
            "SELECT id,name,email,role,phone,avatar_url FROM users WHERE id=?",
            (session["user"]["id"],),
        ).fetchone()
        return jsonify(user=dict(user))

    @app.patch("/api/profile")
    @login_required
    def update_profile():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        phone = str(data.get("phone", "")).strip()
        avatar_url = data.get("avatar_url")
        if len(name) < 2 or len(name) > 80 or len(phone) > 24:
            return jsonify(error="Check your name and phone number."), 400
        if avatar_url is not None:
            if not isinstance(avatar_url, str) or len(avatar_url) > 180_000:
                return jsonify(error="Profile photo is too large. Choose a smaller image."), 400
            match = re.fullmatch(r"data:image/jpeg;base64,([A-Za-z0-9+/]*={0,2})", avatar_url)
            if avatar_url:
                try:
                    valid_image_data = match and bool(base64.b64decode(match.group(1), validate=True))
                except ValueError:
                    valid_image_data = False
                if not valid_image_data:
                    return jsonify(error="Choose a valid JPEG profile photo."), 400
        db = get_db()
        if avatar_url is None:
            db.execute("UPDATE users SET name=?,phone=? WHERE id=?", (name, phone, session["user"]["id"]))
        else:
            db.execute(
                "UPDATE users SET name=?,phone=?,avatar_url=? WHERE id=?",
                (name, phone, avatar_url, session["user"]["id"]),
            )
        session["user"].update(name=name, phone=phone)
        user = db.execute(
            "SELECT id,name,email,role,phone,avatar_url FROM users WHERE id=?",
            (session["user"]["id"],),
        ).fetchone()
        return jsonify(user=dict(user))

    @app.post("/api/password-reset")
    def password_reset():
        data = request.get_json(silent=True) or {}
        email = str(data.get("email", "")).strip().lower()
        user = get_db().execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        response = {"message": "If that account exists, password reset instructions will be sent."}
        if user and app.config.get("TESTING"):
            token = secrets.token_urlsafe(32)
            get_db().execute("INSERT INTO password_resets(user_id,token_hash,expires_at) VALUES(?,?,?)",
                             (user["id"], generate_password_hash(token), time.time() + 1800))
            response["development_token"] = token
        return jsonify(response)

    @app.post("/api/password-reset/complete")
    def password_reset_complete():
        data = request.get_json(silent=True) or {}
        token, password = str(data.get("token", "")), str(data.get("password", ""))
        if len(password) < 10:
            return jsonify(error="Password must be at least 10 characters."), 400
        db = get_db()
        rows = db.execute("SELECT * FROM password_resets WHERE used=0 AND expires_at>?", (time.time(),)).fetchall()
        reset = next((row for row in rows if check_password_hash(row["token_hash"], token)), None)
        if not reset:
            return jsonify(error="Reset link is invalid or expired."), 400
        db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(password), reset["user_id"]))
        db.execute("UPDATE password_resets SET used=1 WHERE id=?", (reset["id"],))
        return jsonify(message="Password updated. You can now sign in.")

    @app.post("/api/shows/<int:show_id>/lock")
    @login_required
    def lock_seats(show_id):
        data = request.get_json(silent=True) or {}
        labels = data.get("seats")
        if not isinstance(labels, list) or not 1 <= len(labels) <= 8 or any(not isinstance(label, str) or len(label) > 4 for label in labels) or len(set(labels)) != len(labels):
            return jsonify(error="Select between 1 and 8 unique seats."), 400
        db = get_db()
        token = secrets.token_urlsafe(24)
        now = time.time()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE seats SET status='available',lock_token=NULL,lock_user_id=NULL,lock_expires_at=NULL WHERE show_id=? AND status='locked' AND lock_expires_at<=?", (show_id, now))
            placeholders = ",".join("?" for _ in labels)
            rows = db.execute(f"SELECT * FROM seats WHERE show_id=? AND label IN ({placeholders})", [show_id, *labels]).fetchall()
            if len(rows) != len(labels) or any(row["status"] != "available" for row in rows):
                db.rollback()
                return jsonify(error="One or more seats are no longer available. Please choose again."), 409
            prices = db.execute("SELECT regular_price,premium_price,recliner_price FROM shows WHERE id=?", (show_id,)).fetchone()
            if not prices:
                db.rollback()
                abort(404)
            total = sum(prices[f"{row['category']}_price"] for row in rows)
            db.execute(
                f"UPDATE seats SET status='locked',lock_token=?,lock_user_id=?,lock_expires_at=? WHERE show_id=? AND label IN ({placeholders}) AND status='available'",
                [token, session["user"]["id"], now + 300, show_id, *labels],
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        return jsonify(lock_token=token, seats=labels, amount=total, currency="INR", expires_in=300)

    @app.post("/api/bookings")
    @login_required
    def create_booking():
        data = request.get_json(silent=True) or {}
        token = str(data.get("lock_token", ""))
        db = get_db()
        now = time.time()
        try:
            db.execute("BEGIN IMMEDIATE")
            seats = db.execute("SELECT * FROM seats WHERE lock_token=? AND lock_user_id=? AND status='locked' AND lock_expires_at>?",
                               (token, session["user"]["id"], now)).fetchall()
            if not seats:
                db.rollback()
                return jsonify(error="Your seat hold expired. Select your seats again."), 409
            show_id = seats[0]["show_id"]
            if any(row["show_id"] != show_id for row in seats):
                db.rollback()
                return jsonify(error="Invalid seat selection."), 400
            labels = sorted(row["label"] for row in seats)
            prices = db.execute("SELECT regular_price,premium_price,recliner_price FROM shows WHERE id=?", (show_id,)).fetchone()
            total = sum(prices[f"{row['category']}_price"] for row in seats)
            reference = "MM" + datetime.now().strftime("%y%m%d") + secrets.token_hex(4).upper()
            cursor = db.execute(
                """INSERT INTO bookings(reference,user_id,show_id,seat_labels,total_amount,status,payment_status)
                   VALUES(?,?,?,?,?,'pending','pending')""",
                (reference, session["user"]["id"], show_id, ", ".join(labels), total),
            )
            booking_id = cursor.lastrowid
            db.commit()
        except Exception:
            db.rollback()
            raise
        if app.config["PAYMENT_MODE"] == "razorpay":
            try:
                order = razorpay_client().order.create({"amount": total, "currency": "INR", "receipt": reference,
                                                        "notes": {"booking_id": str(booking_id)}})
            except Exception:
                db.execute("UPDATE bookings SET status='cancelled',payment_status='failed' WHERE id=?", (booking_id,))
                return jsonify(error="Payment provider could not create an order. Please try again."), 502
            db.execute("INSERT INTO payments(booking_id,provider,provider_payment_id,amount,status) VALUES(?,?,?,?,?)",
                       (booking_id, "razorpay", order["id"], total, "created"))
            return jsonify(booking_id=booking_id, reference=reference, amount=total, payment_mode="razorpay",
                           key_id=app.config["RAZORPAY_KEY_ID"], order_id=order["id"])
        return jsonify(booking_id=booking_id, reference=reference, amount=total, payment_mode="demo")

    def finalize_payment(booking_id, provider, payment_id, expected_amount):
        db = get_db()
        try:
            db.execute("BEGIN IMMEDIATE")
            booking = db.execute("SELECT * FROM bookings WHERE id=? AND user_id=?", (booking_id, session["user"]["id"])).fetchone()
            if not booking or booking["status"] != "pending" or booking["total_amount"] != expected_amount:
                db.rollback()
                return None, (jsonify(error="Booking is invalid or already processed."), 409)
            labels = [label.strip() for label in booking["seat_labels"].split(",") if label.strip()]
            placeholders = ",".join("?" for _ in labels)
            seats = db.execute(
                f"SELECT * FROM seats WHERE lock_user_id=? AND show_id=? AND status='locked' AND lock_expires_at>? AND label IN ({placeholders})",
                [session["user"]["id"], booking["show_id"], time.time(), *labels],
            ).fetchall()
            held_labels = ", ".join(sorted(row["label"] for row in seats))
            if not seats or held_labels != ", ".join(sorted(labels)):
                db.rollback()
                return None, (jsonify(error="Seat hold expired. Payment cannot be confirmed; contact support if charged."), 409)
            for seat in seats:
                cursor = db.execute("UPDATE seats SET status='booked',lock_token=NULL,lock_user_id=NULL,lock_expires_at=NULL WHERE id=? AND status='locked' AND lock_expires_at>?",
                                    (seat["id"], time.time()))
                if cursor.rowcount != 1:
                    db.rollback()
                    return None, (jsonify(error="Seat availability changed. Contact support if charged."), 409)
            db.execute("UPDATE bookings SET status='confirmed',payment_status='paid' WHERE id=?", (booking_id,))
            db.execute("UPDATE payments SET status='paid',provider_payment_id=COALESCE(?,provider_payment_id) WHERE booking_id=?",
                       (payment_id, booking_id))
            if not db.execute("SELECT changes()").fetchone()[0]:
                db.execute("INSERT INTO payments(booking_id,provider,provider_payment_id,amount,status) VALUES(?,?,?,?,?)",
                           (booking_id, provider, payment_id, expected_amount, "paid"))
            db.commit()
        except Exception:
            db.rollback()
            raise
        try:
            publish_booking_notification(f"Booking {booking['reference']} confirmed for {booking['seat_labels']}.")
        except Exception:
            app.logger.exception("Booking committed but SNS notification failed")
        return booking["reference"], None

    @app.post("/api/bookings/<int:booking_id>/demo-payment")
    @login_required
    def demo_payment(booking_id):
        if app.config["PAYMENT_MODE"] != "demo":
            return jsonify(error="Demo payments are disabled."), 404
        data = request.get_json(silent=True) or {}
        booking = get_db().execute("SELECT * FROM bookings WHERE id=? AND user_id=?", (booking_id, session["user"]["id"])).fetchone()
        if not booking:
            abort(404)
        if data.get("outcome") != "success":
            get_db().execute("UPDATE bookings SET status='cancelled',payment_status='failed' WHERE id=?", (booking_id,))
            get_db().execute("UPDATE seats SET status='available',lock_token=NULL,lock_user_id=NULL,lock_expires_at=NULL WHERE lock_user_id=? AND show_id=? AND status='locked'",
                             (session["user"]["id"], booking["show_id"]))
            get_db().execute("INSERT INTO payments(booking_id,provider,amount,status) VALUES(?,?,?,?)",
                             (booking_id, "local-demo", booking["total_amount"], "failed"))
            return jsonify(error="Demo payment declined. Your seats have been released."), 402
        reference, error = finalize_payment(booking_id, "local-demo", "demo_" + secrets.token_hex(8), booking["total_amount"])
        if error:
            return error
        return jsonify(reference=reference, payment_status="paid", demo=True)

    @app.post("/api/bookings/<int:booking_id>/razorpay-verify")
    @login_required
    def razorpay_verify(booking_id):
        if app.config["PAYMENT_MODE"] != "razorpay":
            return jsonify(error="Razorpay payments are not enabled."), 404
        data = request.get_json(silent=True) or {}
        booking = get_db().execute("SELECT * FROM bookings WHERE id=? AND user_id=?", (booking_id, session["user"]["id"])).fetchone()
        payment = get_db().execute("SELECT * FROM payments WHERE booking_id=? AND provider='razorpay' ORDER BY id DESC LIMIT 1", (booking_id,)).fetchone()
        if not booking or not payment or data.get("razorpay_order_id") != payment["provider_payment_id"]:
            return jsonify(error="Payment order does not match this booking."), 400
        try:
            valid = verify_razorpay_signature(data.get("razorpay_order_id", ""),
                                              data.get("razorpay_payment_id", ""),
                                              data.get("razorpay_signature", ""))
            if not valid:
                return jsonify(error="Payment signature verification failed."), 400
            provider_payment = razorpay_client().payment.fetch(data["razorpay_payment_id"])
            if provider_payment.get("status") != "captured" or int(provider_payment.get("amount", 0)) != booking["total_amount"]:
                return jsonify(error="Gateway payment is not captured for the expected amount."), 402
        except Exception:
            app.logger.exception("Razorpay verification failed")
            return jsonify(error="Could not verify payment with Razorpay. Contact support before retrying."), 502
        reference, error = finalize_payment(booking_id, "razorpay", data["razorpay_payment_id"], booking["total_amount"])
        if error:
            return error
        return jsonify(reference=reference, payment_status="paid")

    def get_booking_for_user(booking_id):
        return get_db().execute(
            """SELECT b.*,sh.show_date,sh.show_time,m.title AS movie_title,m.poster_url,
               th.name AS theatre_name,th.address,th.city,sc.name AS screen_name
               FROM bookings b JOIN shows sh ON sh.id=b.show_id JOIN movies m ON m.id=sh.movie_id
               JOIN screens sc ON sc.id=sh.screen_id JOIN theatres th ON th.id=sc.theatre_id
               WHERE b.id=? AND b.user_id=?""", (booking_id, session["user"]["id"])
        ).fetchone()

    @app.get("/api/bookings")
    @login_required
    def bookings_list():
        rows = get_db().execute(
            """SELECT b.*,sh.show_date,sh.show_time,m.title AS movie_title,m.poster_url,
               th.name AS theatre_name,th.city,sc.name AS screen_name
               FROM bookings b JOIN shows sh ON sh.id=b.show_id JOIN movies m ON m.id=sh.movie_id
               JOIN screens sc ON sc.id=sh.screen_id JOIN theatres th ON th.id=sc.theatre_id
               WHERE b.user_id=? ORDER BY b.created_at DESC""", (session["user"]["id"],)
        ).fetchall()
        return jsonify(bookings=[dict(row) for row in rows])

    @app.get("/api/payments")
    @login_required
    def payments_list():
        rows = get_db().execute(
            """SELECT p.id,p.provider,p.amount,p.status,p.created_at,b.reference,
                      m.title AS movie_title,sh.show_date,sh.show_time
               FROM payments p
               JOIN bookings b ON b.id=p.booking_id
               JOIN shows sh ON sh.id=b.show_id
               JOIN movies m ON m.id=sh.movie_id
               WHERE b.user_id=?
               ORDER BY p.created_at DESC,p.id DESC""",
            (session["user"]["id"],),
        ).fetchall()
        return jsonify(payments=[dict(row) for row in rows])

    @app.get("/api/bookings/<int:booking_id>")
    @login_required
    def booking_detail(booking_id):
        booking = get_booking_for_user(booking_id)
        if not booking:
            abort(404)
        return jsonify(booking=dict(booking))

    @app.get("/api/bookings/<int:booking_id>/ticket-qr.png")
    @login_required
    def ticket_qr(booking_id):
        booking = get_booking_for_user(booking_id)
        if not booking or booking["status"] != "confirmed":
            abort(404)
        payload = "|".join((
            booking["reference"],
            booking["seat_labels"],
            booking["show_date"],
            booking["show_time"],
            booking["movie_title"],
        ))
        qr = make_ticket_qr_png(payload)
        return send_file(qr, mimetype="image/png", download_name=f"MovieMagic-{booking['reference']}-QR.png")

    @app.get("/api/bookings/<int:booking_id>/ticket.pdf")
    @login_required
    def ticket_pdf(booking_id):
        db = get_db()
        booking = get_booking_for_user(booking_id)
        if not booking or booking["status"] != "confirmed":
            abort(404)
        show = db.execute("SELECT * FROM shows WHERE id=?", (booking["show_id"],)).fetchone()
        movie = db.execute("SELECT m.* FROM movies m JOIN shows sh ON sh.movie_id=m.id WHERE sh.id=?", (booking["show_id"],)).fetchone()
        screen = db.execute("SELECT sc.* FROM screens sc JOIN shows sh ON sh.screen_id=sc.id WHERE sh.id=?", (booking["show_id"],)).fetchone()
        theatre = db.execute("SELECT th.* FROM theatres th JOIN screens sc ON sc.theatre_id=th.id WHERE sc.id=?", (screen["id"],)).fetchone()
        pdf = make_ticket_pdf(booking, show, movie, theatre, screen)
        return send_file(pdf, mimetype="application/pdf", as_attachment=True,
                         download_name=f"MovieMagic-{booking['reference']}.pdf")

    @app.post("/api/bookings/<int:booking_id>/cancel")
    @login_required
    def request_cancellation(booking_id):
        db = get_db()
        booking = db.execute("SELECT * FROM bookings WHERE id=? AND user_id=?", (booking_id, session["user"]["id"])).fetchone()
        if not booking or booking["status"] != "confirmed":
            return jsonify(error="Only confirmed bookings can be cancelled."), 400
        db.execute("UPDATE bookings SET cancellation_status='requested' WHERE id=?", (booking_id,))
        return jsonify(message="Cancellation request sent to support. Refund eligibility will be reviewed.")

    @app.get("/api/admin/summary")
    @admin_required
    def admin_summary():
        db = get_db()
        summary = {
            "movies": db.execute("SELECT COUNT(*) FROM movies").fetchone()[0],
            "theatres": db.execute("SELECT COUNT(*) FROM theatres").fetchone()[0],
            "customers": db.execute("SELECT COUNT(*) FROM users WHERE role='customer'").fetchone()[0],
            "bookings": db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0],
            "revenue_paise": db.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE status='paid'").fetchone()[0],
        }
        recent = db.execute(
            """SELECT b.reference,b.status,b.payment_status,b.total_amount,b.created_at,u.name,m.title AS movie_title
               FROM bookings b JOIN users u ON u.id=b.user_id JOIN shows sh ON sh.id=b.show_id
               JOIN movies m ON m.id=sh.movie_id ORDER BY b.created_at DESC LIMIT 20"""
        ).fetchall()
        return jsonify(summary=summary, bookings=[dict(row) for row in recent])

    @app.get("/api/admin/screens")
    @admin_required
    def admin_screens():
        rows = get_db().execute(
            """SELECT sc.id,sc.name,th.name AS theatre_name,th.city
               FROM screens sc JOIN theatres th ON th.id=sc.theatre_id
               ORDER BY th.city,th.name,sc.name"""
        ).fetchall()
        return jsonify(screens=[dict(row) for row in rows])

    @app.post("/api/admin/movies")
    @admin_required
    def admin_add_movie():
        return save_movie()

    @app.patch("/api/admin/movies/<int:movie_id>")
    @admin_required
    def admin_update_movie(movie_id):
        return save_movie(movie_id)

    def save_movie(movie_id=None):
        data = request.get_json(silent=True) or {}
        fields = ("title", "poster_url", "trailer_url", "description", "genre", "language",
                  "duration_minutes", "release_date", "cast", "director", "rating", "certification", "status")
        values = [data.get(field) for field in fields]
        if not values[0] or len(str(values[0]).strip()) > 120 or values[11] not in ("U", "U/A", "A", "S"):
            return jsonify(error="Movie title or certification is invalid."), 400
        try:
            values[6] = int(values[6])
            values[10] = float(values[10] or 0)
        except (ValueError, TypeError):
            return jsonify(error="Duration and rating must be numbers."), 400
        if values[6] < 1 or not 0 <= values[10] <= 10 or values[12] not in ("now_showing", "upcoming"):
            return jsonify(error="Check the movie duration, rating and status."), 400
        db = get_db()
        if movie_id:
            cursor = db.execute("UPDATE movies SET " + ",".join(f"{field}=?" for field in fields) + " WHERE id=?",
                                [*values, movie_id])
            if not cursor.rowcount:
                abort(404)
        else:
            cursor = db.execute("INSERT INTO movies(" + ",".join(fields) + ") VALUES(" + ",".join("?" for _ in fields) + ")",
                                values)
            movie_id = cursor.lastrowid
        return jsonify(movie=dict(db.execute("SELECT * FROM movies WHERE id=?", (movie_id,)).fetchone())), 201

    @app.delete("/api/admin/movies/<int:movie_id>")
    @admin_required
    def admin_delete_movie(movie_id):
        db = get_db()
        try:
            cursor = db.execute("DELETE FROM movies WHERE id=? AND NOT EXISTS (SELECT 1 FROM shows WHERE movie_id=?)", (movie_id, movie_id))
        except sqlite3.IntegrityError:
            return jsonify(error="A movie with showtimes or bookings cannot be deleted."), 409
        if not cursor.rowcount:
            return jsonify(error="Movie not found or it has scheduled showtimes."), 409
        return jsonify(ok=True)

    @app.post("/api/admin/theatres")
    @admin_required
    def admin_add_theatre():
        data = request.get_json(silent=True) or {}
        name, city, address = (str(data.get(key, "")).strip() for key in ("name", "city", "address"))
        if not name or not city:
            return jsonify(error="Theatre name and city are required."), 400
        db = get_db()
        cursor = db.execute("INSERT INTO theatres(name,city,address,facilities) VALUES(?,?,?,?)",
                            (name, city, address, str(data.get("facilities", "")).strip()))
        theatre_id = cursor.lastrowid
        db.executemany("INSERT INTO screens(theatre_id,name) VALUES(?,?)",
                       [(theatre_id, f"Screen {n}") for n in range(1, max(1, min(int(data.get("screens", 1)), 12)) + 1)])
        return jsonify(theatre_id=theatre_id), 201

    @app.post("/api/admin/shows")
    @admin_required
    def admin_add_show():
        data = request.get_json(silent=True) or {}
        try:
            movie_id, screen_id = int(data["movie_id"]), int(data["screen_id"])
            show_date, show_time = str(data["show_date"]), str(data["show_time"])
            prices = [int(data[name]) for name in ("regular_price", "premium_price", "recliner_price")]
            datetime.strptime(show_date, "%Y-%m-%d")
            datetime.strptime(show_time, "%H:%M")
            if any(price <= 0 for price in prices):
                raise ValueError
        except (KeyError, ValueError, TypeError):
            return jsonify(error="Enter a valid movie, screen, date, time and positive prices in paise."), 400
        db = get_db()
        try:
            cursor = db.execute("INSERT INTO shows(movie_id,screen_id,show_date,show_time,regular_price,premium_price,recliner_price) VALUES(?,?,?,?,?,?,?)",
                                (movie_id, screen_id, show_date, show_time, *prices))
        except sqlite3.IntegrityError:
            return jsonify(error="That screen already has a show at this date and time."), 409
        show_id = cursor.lastrowid
        for row_index, row in enumerate(string.ascii_uppercase[:8]):
            category = "regular" if row_index < 4 else "premium" if row_index < 7 else "recliner"
            db.executemany("INSERT INTO seats(show_id,label,category) VALUES(?,?,?)",
                           [(show_id, f"{row}{number}", category) for number in range(1, 11)])
        return jsonify(show_id=show_id), 201

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
