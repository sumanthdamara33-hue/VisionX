PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer' CHECK(role IN ('customer', 'admin')),
    phone TEXT,
    avatar_url TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS movies (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    poster_url TEXT NOT NULL DEFAULT '',
    trailer_url TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    genre TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT '',
    duration_minutes INTEGER NOT NULL DEFAULT 120,
    release_date TEXT NOT NULL DEFAULT '',
    cast TEXT NOT NULL DEFAULT '',
    director TEXT NOT NULL DEFAULT '',
    rating REAL NOT NULL DEFAULT 0,
    certification TEXT NOT NULL DEFAULT 'U/A',
    status TEXT NOT NULL DEFAULT 'now_showing' CHECK(status IN ('now_showing', 'upcoming'))
);
CREATE TABLE IF NOT EXISTS theatres (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    address TEXT NOT NULL DEFAULT '',
    facilities TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS screens (
    id INTEGER PRIMARY KEY,
    theatre_id INTEGER NOT NULL REFERENCES theatres(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    UNIQUE(theatre_id, name)
);
CREATE TABLE IF NOT EXISTS shows (
    id INTEGER PRIMARY KEY,
    movie_id INTEGER NOT NULL REFERENCES movies(id),
    screen_id INTEGER NOT NULL REFERENCES screens(id),
    show_date TEXT NOT NULL,
    show_time TEXT NOT NULL,
    regular_price INTEGER NOT NULL,
    premium_price INTEGER NOT NULL,
    recliner_price INTEGER NOT NULL,
    UNIQUE(screen_id, show_date, show_time)
);
CREATE TABLE IF NOT EXISTS seats (
    id INTEGER PRIMARY KEY,
    show_id INTEGER NOT NULL REFERENCES shows(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    category TEXT NOT NULL CHECK(category IN ('regular', 'premium', 'recliner')),
    status TEXT NOT NULL DEFAULT 'available' CHECK(status IN ('available', 'locked', 'booked')),
    lock_token TEXT,
    lock_user_id INTEGER REFERENCES users(id),
    lock_expires_at REAL,
    UNIQUE(show_id, label)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY,
    reference TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES users(id),
    show_id INTEGER NOT NULL REFERENCES shows(id),
    seat_labels TEXT NOT NULL,
    total_amount INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending', 'confirmed', 'cancelled')),
    payment_status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancellation_status TEXT NOT NULL DEFAULT 'none'
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(id),
    provider TEXT NOT NULL,
    provider_payment_id TEXT,
    amount INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS password_resets (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at REAL NOT NULL,
    used INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_shows_movie_date ON shows(movie_id, show_date);
CREATE INDEX IF NOT EXISTS idx_screens_theatre ON screens(theatre_id);
CREATE INDEX IF NOT EXISTS idx_seats_show_status ON seats(show_id, status);
CREATE INDEX IF NOT EXISTS idx_bookings_user_created ON bookings(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_bookings_reference ON bookings(reference);
