from conftest import API, EMAIL, PASSWORD, bearer, login, request_code

NEW_PASSWORD = "Otra-Clave-2026"


def confirm(client, code, email=EMAIL, new_password=NEW_PASSWORD):
    payload = {"email": email, "code": code, "new_password": new_password}
    return client.post(f"{API}/password-recovery/confirm", json=payload)


def test_code_is_emailed_and_changes_the_password(client, mailbox):
    code = request_code(client, mailbox)
    assert mailbox.outbox[-1].to == EMAIL

    assert confirm(client, f" {code.lower()} ").status_code == 204

    assert login(client, password=PASSWORD).status_code == 401
    assert login(client, password=NEW_PASSWORD).status_code == 200


def test_code_can_only_be_used_once(client, mailbox):
    code = request_code(client, mailbox)
    assert confirm(client, code).status_code == 204

    assert confirm(client, code, new_password="Una-Tercera-2026").status_code == 400
    assert login(client, password=NEW_PASSWORD).status_code == 200


def test_resetting_the_password_closes_open_sessions(client, mailbox):
    headers = bearer(client)

    confirm(client, request_code(client, mailbox))

    assert client.get(f"{API}/me", headers=headers).status_code == 401


def test_code_expires(client, mailbox, clock):
    code = request_code(client, mailbox)
    clock.advance(minutes=15)

    assert confirm(client, code).status_code == 400


def test_a_new_code_invalidates_the_previous_one(client, mailbox):
    first = request_code(client, mailbox)
    second = request_code(client, mailbox)

    assert confirm(client, first).status_code == 400
    assert confirm(client, second).status_code == 204


def test_code_is_locked_after_too_many_wrong_attempts(client, mailbox):
    code = request_code(client, mailbox)
    for _ in range(5):
        assert confirm(client, "AAAAAAA0").status_code == 400

    assert confirm(client, code).status_code == 400


def test_code_only_works_for_its_own_account(client, mailbox):
    code = request_code(client, mailbox)

    assert confirm(client, code, email="agent@example.com").status_code == 400
    assert confirm(client, code, email="nadie@example.com").status_code == 400


def test_invalid_new_password_does_not_consume_the_code(client, mailbox):
    code = request_code(client, mailbox)

    assert confirm(client, code, new_password="corta").status_code == 422
    assert confirm(client, code).status_code == 204


def test_unknown_email_gets_the_same_answer_and_no_message(client, mailbox):
    known = client.post(f"{API}/password-recovery", json={"email": EMAIL})
    sent = len(mailbox.outbox)
    unknown = client.post(f"{API}/password-recovery", json={"email": "nadie@example.com"})

    assert (unknown.status_code, unknown.json()) == (known.status_code, known.json())
    assert len(mailbox.outbox) == sent
