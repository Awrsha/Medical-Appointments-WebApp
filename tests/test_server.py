from datetime import date, timedelta
from unittest.mock import Mock

import server


def valid_appointment(**overrides):
    appointment = {
        "specialty": "cardiology",
        "doctor_id": 1,
        "appointment_date": (date.today() + timedelta(days=1)).isoformat(),
        "appointment_time": "09:00",
        "patient_name": "Test Patient",
        "phone_number": "09120000000",
        "email": "patient@example.com",
        "national_id": "1234567890",
        "gender": "female",
        "insurance_type": "social",
    }
    appointment.update(overrides)
    return appointment


def test_home_and_health_endpoints():
    client = server.app.test_client()

    assert client.get("/").status_code == 200
    assert client.get("/health").json == {"status": "ok"}


def test_supabase_client_uses_env_and_short_timeout(monkeypatch):
    create_client = Mock(return_value=object())
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "test-key")
    monkeypatch.setattr(server, "create_client", create_client)

    server.get_supabase_client()

    options = create_client.call_args.kwargs["options"]
    assert create_client.call_args.args == ("https://example.supabase.co", "test-key")
    assert options.postgrest_client_timeout == 5
    assert options.postgrest_client_retry is False


def test_availability_rejects_invalid_doctor_and_date():
    client = server.app.test_client()

    assert client.get("/check-availability?doctor_id=999&date=2030-01-01").status_code == 400
    assert client.get("/check-availability?doctor_id=1&date=not-a-date").status_code == 400


def test_availability_returns_database_slots(monkeypatch):
    response = Mock(data=[{"appointment_time": "09:00"}, {"appointment_time": "invalid"}])
    query = Mock()
    query.select.return_value = query
    query.eq.return_value = query
    query.execute.return_value = response
    client = Mock()
    client.table.return_value = query
    monkeypatch.setattr(server, "get_supabase_client", lambda: client)

    result = server.app.test_client().get(
        f"/check-availability?doctor_id=1&date={(date.today() + timedelta(days=1)).isoformat()}"
    )

    assert result.status_code == 200
    assert result.json == {"bookedTimes": ["09:00"]}


def test_availability_backend_failure_returns_unavailable(monkeypatch):
    monkeypatch.setattr(
        server,
        "get_supabase_client",
        Mock(side_effect=RuntimeError("not configured")),
    )
    appointment_date = (date.today() + timedelta(days=1)).isoformat()

    response = server.app.test_client().get(
        f"/check-availability?doctor_id=1&date={appointment_date}"
    )

    assert response.status_code == 503
    assert response.json == {"error": "Appointment availability is temporarily unavailable"}


def test_booking_validates_before_database_access(monkeypatch):
    get_client = Mock(side_effect=AssertionError("database must not be called"))
    monkeypatch.setattr(server, "get_supabase_client", get_client)
    client = server.app.test_client()

    response = client.post(
        "/submit-appointment",
        json=valid_appointment(appointment_time="25:00"),
    )

    assert response.status_code == 400
    get_client.assert_not_called()


def test_booking_persists_valid_appointment(monkeypatch):
    response = Mock(data=[{"id": 42}])
    query = Mock()
    query.insert.return_value = query
    query.execute.return_value = response
    client = Mock()
    client.table.return_value = query
    monkeypatch.setattr(server, "get_supabase_client", lambda: client)

    result = server.app.test_client().post("/submit-appointment", json=valid_appointment())

    assert result.status_code == 201
    assert result.json["id"] == 42
    assert query.insert.call_args.args[0]["patient_name"] == "Test Patient"


def test_booking_conflict_returns_conflict_without_retry(monkeypatch):
    error = Exception("duplicate")
    error.code = "23505"
    query = Mock()
    query.insert.return_value = query
    query.execute.side_effect = error
    client = Mock()
    client.table.return_value = query
    monkeypatch.setattr(server, "get_supabase_client", lambda: client)

    result = server.app.test_client().post("/submit-appointment", json=valid_appointment())

    assert result.status_code == 409
    assert "already been booked" in result.json["error"]


def test_backend_failure_does_not_store_patient_data_locally(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        server,
        "get_supabase_client",
        Mock(side_effect=RuntimeError("not configured")),
    )

    result = server.app.test_client().post("/submit-appointment", json=valid_appointment())

    assert result.status_code == 503
    assert not (tmp_path / "offline_data").exists()
