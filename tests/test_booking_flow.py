def test_customer_can_book_and_download_ticket(client, register_user):
    assert register_user(client).status_code == 201
    movies = client.get("/api/movies").get_json()["movies"]
    assert movies
    shows = client.get(f"/api/movies/{movies[0]['id']}/shows").get_json()["shows"]
    assert shows
    show_id = shows[0]["id"]

    seats = client.get(f"/api/shows/{show_id}/seats").get_json()["seats"]
    assert len(seats) == 80
    held = client.post(f"/api/shows/{show_id}/lock", json={"seats": ["A1", "E1"]}).get_json()
    assert held["amount"] == 44000

    booking = client.post("/api/bookings", json={"lock_token": held["lock_token"]})
    assert booking.status_code == 200
    booking_data = booking.get_json()
    assert booking_data["amount"] == 44000

    paid = client.post(f"/api/bookings/{booking_data['booking_id']}/demo-payment", json={"outcome": "success"})
    assert paid.status_code == 200
    assert paid.get_json()["payment_status"] == "paid"

    history = client.get("/api/bookings").get_json()["bookings"]
    assert history[0]["status"] == "confirmed"
    assert history[0]["payment_status"] == "paid"
    assert history[0]["seat_labels"] == "A1, E1"
    ticket = client.get(f"/api/bookings/{booking_data['booking_id']}/ticket.pdf")
    assert ticket.status_code == 200
    assert ticket.mimetype == "application/pdf"
    assert ticket.data.startswith(b"%PDF")


def test_seat_lock_prevents_two_customers_from_selecting_same_seat(client, register_user):
    register_user(client)
    show_id = client.get("/api/movies/1/shows").get_json()["shows"][0]["id"]
    first = client.post(f"/api/shows/{show_id}/lock", json={"seats": ["A1"]})
    assert first.status_code == 200

    client.post("/api/logout", json={})
    assert register_user(client, "second@example.com").status_code == 201
    second = client.post(f"/api/shows/{show_id}/lock", json={"seats": ["A1"]})
    assert second.status_code == 409


def test_failed_demo_payment_releases_seats(client, register_user):
    register_user(client)
    show_id = client.get("/api/movies/1/shows").get_json()["shows"][0]["id"]
    held = client.post(f"/api/shows/{show_id}/lock", json={"seats": ["A1"]}).get_json()
    booking = client.post("/api/bookings", json={"lock_token": held["lock_token"]}).get_json()
    failed = client.post(f"/api/bookings/{booking['booking_id']}/demo-payment", json={"outcome": "failure"})
    assert failed.status_code == 402
    seat = next(item for item in client.get(f"/api/shows/{show_id}/seats").get_json()["seats"] if item["label"] == "A1")
    assert seat["status"] == "available"


def test_admin_routes_require_admin_role(client, register_user):
    register_user(client)
    assert client.get("/api/admin/summary").status_code == 403


def test_login_movie_search_and_filters(client, register_user):
    assert register_user(client).status_code == 201
    assert client.post("/api/logout", json={}).status_code == 200
    assert client.post("/api/login", json={"email": "customer@example.com", "password": "test-password-123"}).status_code == 200
    result = client.get("/api/movies?q=Vrush&status=now_showing").get_json()["movies"]
    assert len(result) == 1
    assert result[0]["title"] == "Vrushakarma"


def test_profile_photo_and_theatre_showtimes(client, register_user):
    registered = register_user(client)
    assert registered.status_code == 201
    avatar_url = "data:image/jpeg;base64,dGVzdA=="
    updated = client.patch("/api/profile", json={
        "name": "Test Customer",
        "phone": "555-0100",
        "avatar_url": avatar_url,
    })
    assert updated.status_code == 200
    assert updated.get_json()["user"]["avatar_url"] == avatar_url

    theatres = client.get("/api/theatres?city=Bengaluru")
    assert theatres.status_code == 200
    data = theatres.get_json()["theatres"]
    assert data
    assert all(item["city"] == "Bengaluru" for item in data)
    assert all("shows" in item for item in data)


def test_payments_list_is_scoped_to_logged_in_customer(client, register_user):
    register_user(client)
    show_id = client.get("/api/movies/1/shows").get_json()["shows"][0]["id"]
    held = client.post(f"/api/shows/{show_id}/lock", json={"seats": ["A1"]}).get_json()
    booking = client.post("/api/bookings", json={"lock_token": held["lock_token"]}).get_json()
    paid = client.post(
        f"/api/bookings/{booking['booking_id']}/demo-payment",
        json={"outcome": "success"},
    )
    assert paid.status_code == 200
    payments = client.get("/api/payments")
    assert payments.status_code == 200
    assert payments.get_json()["payments"][0]["status"] == "paid"
