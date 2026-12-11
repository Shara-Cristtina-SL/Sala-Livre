
from datetime import datetime, time, timedelta, timezone
from getpass import getpass
from zoneinfo import ZoneInfo

from app.core.config import settings

from sqlalchemy import or_, select, text

from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.models.reservation import Reservation
from app.models.room import Room
from app.models.user import User



TIMEZONE = ZoneInfo("America/Sao_Paulo")

DEMO_USERS = [
    {"name": "Ana Demo", "email": "ana.demo@example.com"},
    {"name": "Bruno Demo", "email": "bruno.demo@example.com"},
    {"name": "Carla Demo", "email": "carla.demo@example.com"},
]

DEMO_ROOMS = [
    {
        "name": "Sala Demo - Pequenas Reuniões",
        "location": "Bloco Demonstrativo - 1º andar",
        "capacity": 4,
    },
    {
        "name": "Sala Demo - Reuniões Médias",
        "location": "Bloco Demonstrativo - 2º andar",
        "capacity": 8,
    },
    {
        "name": "Sala Demo - Treinamentos",
        "location": "Bloco Demonstrativo - 3º andar",
        "capacity": 15,
    },
]

DEMO_TIMES = [
    time(9, 0),
    time(11, 0),
    time(14, 0),
]


def get_demo_password():
    password = getpass("Senha dos novos usuários demonstrativos: ")
    confirmation = getpass("Confirme a senha: ")

    if password != confirmation:
        raise ValueError("As senhas não coincidem.")

    if not 8 <= len(password) <= 128:
        raise ValueError("A senha deve ter entre 8 e 128 caracteres.")

    return hash_password(password)


def get_or_create_users(db, password_hash):
    users = []
    created = 0

    for data in DEMO_USERS:
        user = db.execute(
            select(User).where(User.email == data["email"])
        ).scalar_one_or_none()

        if user is None:
            user = User(
                name=data["name"],
                email=data["email"],
                password_hash=password_hash,
                role="user",
                is_active=True,
            )
            db.add(user)
            created += 1
            print(f"Usuário será criado: {data['email']}")
        else:
            print(f"Usuário já existe; preservado: {data['email']}")

        users.append(user)

    return users, created


def get_or_create_rooms(db):
    rooms = []
    created = 0

    for data in DEMO_ROOMS:
        matches = db.execute(
            select(Room).where(Room.name == data["name"])
        ).scalars().all()

        if len(matches) > 1:
            print(
                f"Mais de uma sala encontrada com o nome "
                f"'{data['name']}'. Reserva não será criada para ela."
            )
            rooms.append(None)
            continue

        if len(matches) == 1:
            room = matches[0]
            print(f"Sala já existe; preservada: {data['name']}")
        else:
            room = Room(
                name=data["name"],
                location=data["location"],
                capacity=data["capacity"],
                is_active=True,
            )
            db.add(room)
            created += 1
            print(f"Sala será criada: {data['name']}")

        rooms.append(room)

    return rooms, created


def create_demo_reservations(db, users, rooms):
    local_today = datetime.now(TIMEZONE).date()
    reservation_date = local_today + timedelta(days=1)
    now_utc = datetime.now(timezone.utc)

    # Garante que usuários e salas recém-criados tenham seus IDs.
    db.flush()

    user_ids = [user.id for user in users]
    room_ids = [room.id for room in rooms if room is not None]

    if not room_ids:
        print("Nenhuma sala disponível para reservas demonstrativas.")
        return 0, 0

    existing_reservations = db.execute(
        select(Reservation).where(
            or_(
                Reservation.room_id.in_(room_ids),
                Reservation.user_id.in_(user_ids),
            )
        )
    ).scalars().all()

    pending_reservations = []
    created = 0
    skipped = 0

    active_future_counts = {user_id: 0 for user_id in user_ids}

    for reservation in existing_reservations:
        if (
            reservation.status == "active"
            and reservation.start_time > now_utc
            and reservation.user_id in active_future_counts
        ):
            active_future_counts[reservation.user_id] += 1

    for index, user in enumerate(users):
        room = rooms[index]

        if room is None:
            skipped += 1
            continue

        if not user.is_active:
            print(
                f"Usuário inativo; reserva ignorada: {user.email}"
            )
            skipped += 1
            continue

        if not room.is_active:
            print(
                f"Sala inativa; reserva ignorada: {room.name}"
            )
            skipped += 1
            continue

        if active_future_counts[user.id] >= 3:
            print(
                f"Limite de reservas futuras atingido: {user.email}"
            )
            skipped += 1
            continue

        local_start = datetime.combine(
            reservation_date,
            DEMO_TIMES[index],
            tzinfo=TIMEZONE,
        )
        local_end = local_start + timedelta(hours=1)
        start_utc = local_start.astimezone(timezone.utc)
        end_utc = local_end.astimezone(timezone.utc)

        exact_exists = any(
            reservation.user_id == user.id
            and reservation.room_id == room.id
            and reservation.start_time == start_utc
            and reservation.end_time == end_utc
            and reservation.status == "active"
            for reservation in existing_reservations + pending_reservations
        )

        if exact_exists:
            print(
                f"Reserva já existe; preservada: "
                f"{user.email} - {reservation_date}"
            )
            skipped += 1
            continue

        overlapping = any(
            reservation.room_id == room.id
            and reservation.status == "active"
            and reservation.start_time < end_utc
            and reservation.end_time > start_utc
            for reservation in existing_reservations + pending_reservations
        )

        if overlapping:
            print(
                f"Conflito de horário; reserva ignorada: {room.name}"
            )
            skipped += 1
            continue

        reservation = Reservation(
            user_id=user.id,
            room_id=room.id,
            start_time=start_utc,
            end_time=end_utc,
            status="active",
        )

        db.add(reservation)
        pending_reservations.append(reservation)
        active_future_counts[user.id] += 1
        created += 1

        print(
            f"Reserva será criada: {user.email} - "
            f"{room.name} - {local_start.strftime('%d/%m/%Y %H:%M')}"
        )

    return created, skipped


def main():
    if settings.app_env != "development":
        raise RuntimeError(
            "O seed só pode ser executado em ambiente de desenvolvimento."
        )

    db = SessionLocal()

    try:
        database_name = db.execute(
            text("SELECT current_database()")
        ).scalar_one()

        print(f"Banco conectado: {database_name}")

        if database_name != "sala_livre_db":
            raise RuntimeError(
                "Banco incorreto. O seed só pode ser executado "
                "em sala_livre_db. Nenhuma gravação foi realizada."
            )

        # Identifica usuários que realmente precisam ser criados.
        missing_users = []

        for data in DEMO_USERS:
            existing = db.execute(
                select(User).where(User.email == data["email"])
            ).scalar_one_or_none()

            if existing is None:
                missing_users.append(data)

        password_hash = None

        if missing_users:
            print(
                f"{len(missing_users)} usuário(s) demonstrativo(s) "
                "precisam ser criados."
            )
            password_hash = get_demo_password()
        else:
            print("Todos os usuários demonstrativos já existem.")

        users, users_created = get_or_create_users(
            db,
            password_hash,
        )

        rooms, rooms_created = get_or_create_rooms(db)

        reservations_created, reservations_skipped = (
            create_demo_reservations(db, users, rooms)
        )

        # Uma única confirmação para todas as alterações.
        db.commit()

        print("\nSeed concluído com sucesso.")
        print(f"Usuários criados: {users_created}")
        print(f"Salas criadas: {rooms_created}")
        print(f"Reservas criadas: {reservations_created}")
        print(f"Reservas ignoradas: {reservations_skipped}")

    except Exception:
        db.rollback()
        print(
            "\nErro durante o seed. A transação foi revertida."
        )
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
