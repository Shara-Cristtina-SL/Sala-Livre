from sqlalchemy import text


def test_connection_uses_test_database(db_session):
    result = db_session.execute(
        text("SELECT current_database()")
    ).scalar_one()

    assert result == "sala_livre_test_db"
