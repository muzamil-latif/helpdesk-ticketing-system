import sqlite3

import pytest

import app as app_module


@pytest.fixture()
def client(tmp_path):
    app_module.app.config["DATABASE"] = str(tmp_path / "test.db")
    app_module.app.config["TESTING"] = True
    app_module.init_db()
    with app_module.app.test_client() as client:
        with client.session_transaction() as sess:
            sess["_csrf"] = "test-token"
        yield client


def add(client, **overrides):
    data = {
        "title": "Printer is offline",
        "description": "Floor 2 printer shows offline since morning",
        "priority": "High",
        "_csrf": "test-token",
    }
    data.update(overrides)
    return client.post("/add", data=data)


def post(client, path, **extra):
    return client.post(path, data={"_csrf": "test-token", **extra})


def test_healthz_ok(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_index_starts_empty(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b"No tickets" in page.data


def test_create_ticket(client):
    assert add(client).status_code == 302
    page = client.get("/")
    assert b"Printer is offline" in page.data
    assert b"High" in page.data


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": "   "},
        {"description": ""},
        {"priority": "Urgent"},
        {"title": "x" * 121},
    ],
)
def test_invalid_input_is_rejected(client, overrides):
    assert add(client, **overrides).status_code == 400


def test_post_without_csrf_token_is_rejected(client):
    assert add(client, _csrf="wrong").status_code == 400


def test_state_changes_require_post(client):
    add(client)
    for path in ("/close/1", "/reopen/1", "/delete/1"):
        assert client.get(path).status_code == 405


def test_close_and_reopen(client):
    add(client)
    assert post(client, "/close/1").status_code == 302
    assert b"Closed" in client.get("/?status=Closed").data
    assert b"Printer is offline" not in client.get("/?status=Open").data

    assert post(client, "/reopen/1").status_code == 302
    assert b"Printer is offline" in client.get("/?status=Open").data


def test_delete(client):
    add(client)
    assert post(client, "/delete/1").status_code == 302
    assert b"Printer is offline" not in client.get("/").data


def test_unknown_ticket_returns_404(client):
    assert post(client, "/close/999").status_code == 404


def test_state_change_without_csrf_token_is_rejected(client):
    add(client)
    assert client.post("/delete/1", data={}).status_code == 400
    assert b"Printer is offline" in client.get("/").data


def test_html_is_escaped(client):
    add(client, title="<script>alert(1)</script>")
    assert b"<script>alert(1)</script>" not in client.get("/").data


def test_old_database_is_upgraded_in_place(tmp_path):
    """A database from the first version of the app (4 columns) keeps its tickets."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, "
        "description TEXT NOT NULL, status TEXT NOT NULL)"
    )
    conn.execute("INSERT INTO tickets (title, description, status) VALUES ('Old', 'kept', 'Open')")
    conn.commit()
    conn.close()

    app_module.app.config["DATABASE"] = str(path)
    app_module.init_db()
    app_module.init_db()  # running it twice must be harmless

    with app_module.get_db() as db:
        row = db.execute("SELECT * FROM tickets").fetchone()
    assert row["title"] == "Old"
    assert row["priority"] == "Medium"
