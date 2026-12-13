# Movie Magic API

All JSON write endpoints require a CSRF token in `X-CSRFToken`; the customer page provides it in the `csrf-token` meta tag. Session authentication uses the Flask session cookie. Amounts in API responses and showtime creation are integer paise (INR × 100).

## Public/customer endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/movies?q=&city=&genre=&language=&status=` | Browse/search/filter movies |
| GET | `/api/cities` | List theatre cities |
| GET | `/api/movies/<movie_id>/shows?city=&date=` | Showtime/theatre availability |
| GET | `/api/shows/<show_id>/seats` | Live seat status and category prices |
| POST | `/api/register` | Register and sign in |
| POST | `/api/login` / `/api/logout` | Authentication |
| GET/PATCH | `/api/profile` | View/update current user's profile |
| POST | `/api/password-reset` | Request reset; delivery is not configured in this build |
| POST | `/api/password-reset/complete` | Complete reset with a valid token |
| POST | `/api/shows/<show_id>/lock` | Temporarily hold 1–8 seats (5 minutes) |
| POST | `/api/bookings` | Create pending booking/payment order from a user's hold |
| POST | `/api/bookings/<booking_id>/demo-payment` | Local-only payment simulator |
| POST | `/api/bookings/<booking_id>/razorpay-verify` | Verify signature, captured status, and amount |
| GET | `/api/bookings` | Customer booking history |
| GET | `/api/bookings/<booking_id>/ticket.pdf` | Download confirmed digital ticket with QR code |
| POST | `/api/bookings/<booking_id>/cancel` | Submit cancellation request for admin review |

## Admin endpoints

Admin access is granted by the `admin` role. The default local admin is configurable through `.env`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/admin/summary` | Counts, paid revenue, latest bookings |
| GET | `/api/admin/screens` | Screen IDs for showtime scheduling |
| POST/PATCH | `/api/admin/movies[/:movie_id]` | Create/update movie metadata |
| DELETE | `/api/admin/movies/<movie_id>` | Delete only movies with no scheduled shows |
| POST | `/api/admin/theatres` | Create a theatre and screens |
| POST | `/api/admin/shows` | Create a showtime and standard 80-seat layout |

## Example seat hold

```json
POST /api/shows/123/lock
{"seats":["A1","E4"]}
```

Returns an opaque `lock_token`, expiry, currency, and server-calculated total. The client must send the returned token to `POST /api/bookings`; clients cannot choose the booking amount.

## Error behavior

Validation errors return 400, unauthenticated requests 401, unauthorized admin requests 403, unavailable seats 409, missing records 404, and failed payment simulation 402. Gateway communication/verification failures return 502 and must not be interpreted as a paid booking.
