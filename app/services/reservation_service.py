from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.reservation import Reservation
from app.models.user import User

from app.schemas.reservation import (
    ReservationCreate,
    ReservationAvailabilityResponse,
    AvailableInterval,
)

from app.repositories.room_repository import get_room_by_id
from app.repositories.reservation_repository import (
    create_reservation as create_reservation_repository,
    get_active_reservations_by_room,
    count_active_future_reservations,
    get_reservation_by_id,
    get_reservations_by_user,
    get_reservations,
)


class RoomNotFoundError(Exception):
    """Indica que a sala solicitada não existe."""


class InactiveRoomError(Exception):
    """Indica que a sala está inativa."""


class ReservationConflictError(Exception):
    """Indica conflito com outra reserva ativa."""


class ReservationValidationError(Exception):
    """Indica que os horários da reserva são inválidos."""


class ReservationLimitExceededError(Exception):
    """Indica que o usuário atingiu o limite de reservas futuras."""

class ReservationNotFoundError(Exception):
    """Indica que a reserva solicitada não existe."""


class ReservationPermissionError(Exception):
    """Indica que o usuário não tem permissão para acessar a reserva."""


class ReservationCancellationError(Exception):
    """Indica que a reserva não pode ser cancelada."""

def create_reservation(
    db: Session,
    current_user: User,
    reservation_data: ReservationCreate,
) -> Reservation:
    room = get_room_by_id(db, reservation_data.room_id)

    if room is None:
        raise RoomNotFoundError("Sala não encontrada.")

    if not room.is_active:
        raise InactiveRoomError("Não é possível reservar uma sala inativa.")

    now = datetime.now(timezone.utc)

    start_time = reservation_data.start_time.astimezone(timezone.utc)
    end_time = reservation_data.end_time.astimezone(timezone.utc)

    # R2: não permitir reservas no passado.
    if start_time < now:
        raise ReservationValidationError(
            "Não é possível criar reservas com horário no passado."
        )

    # R3: duração mínima de 30 minutos e máxima de 4 horas.
    duration = end_time - start_time

    if duration < timedelta(minutes=30) or duration > timedelta(hours=4):
        raise ReservationValidationError(
            "A duração da reserva deve ser entre 30 minutos e 4 horas."
        )

    # R4: respeitar o horário comercial de Brasília.
    sao_paulo_timezone = ZoneInfo("America/Sao_Paulo")

    start_local = start_time.astimezone(sao_paulo_timezone)
    end_local = end_time.astimezone(sao_paulo_timezone)

    if start_local.date() != end_local.date():
        raise ReservationValidationError(
            "A reserva deve começar e terminar no mesmo dia."
        )

    if start_local.time() < time(7, 0) or end_local.time() > time(20, 0):
        raise ReservationValidationError(
            "As reservas devem ocorrer entre 07:00 e 20:00."
        )

    # R5: limitar a três reservas futuras ativas por usuário.
    future_reservations = count_active_future_reservations(
        db,
        current_user.id,
        now,
    )

    if future_reservations >= 3:
        raise ReservationLimitExceededError(
            "O usuário já possui três reservas futuras ativas."
        )

    # R1: verificar conflitos com reservas ativas da mesma sala.
    conflicting_reservations = get_active_reservations_by_room(
        db,
        room.id,
        start_time,
        end_time,
    )

    if conflicting_reservations:
        raise ReservationConflictError(
            "A sala já possui uma reserva ativa nesse horário."
        )

    reservation = Reservation(
        user_id=current_user.id,
        room_id=room.id,
        start_time=start_time,
        end_time=end_time,
        status="active",
    )

    try:
        create_reservation_repository(db, reservation)
        db.commit()
        db.refresh(reservation)

        return reservation

    except IntegrityError as exc:
        db.rollback()

        constraint_name = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None,
        )

        if constraint_name == "no_overlapping_active_reservations":
            raise ReservationConflictError(
                "A sala já possui uma reserva ativa nesse horário."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


def get_my_reservations(
    db: Session,
    current_user: User,
    skip: int = 0,
    limit: int = 50,
) -> list[Reservation]:
    """
    Retorna somente as reservas do usuário autenticado.
    """

    return get_reservations_by_user(
        db,
        current_user.id,
        skip=skip,
        limit=limit,
    )


def get_all_reservations(
    db: Session,
    current_user: User,
    room_id: int | None = None,
    user_id: int | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[Reservation]:
    """
    Retorna reservas com filtros.
    Somente administradores podem consultar todas as reservas.
    """

    if current_user.role != "admin":
        raise ReservationPermissionError(
            "Somente administradores podem consultar todas as reservas."
        )

    return get_reservations(
        db,
        room_id=room_id,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit,
    )


def cancel_reservation(
    db: Session,
    current_user: User,
    reservation_id: int,
) -> Reservation:
    """
    Cancela uma reserva sem excluir seu registro do banco.
    """

    reservation = get_reservation_by_id(db, reservation_id)

    if reservation is None:
        raise ReservationNotFoundError("Reserva não encontrada.")

    # O proprietário ou um administrador pode cancelar.
    if (
        reservation.user_id != current_user.id
        and current_user.role != "admin"
    ):
        raise ReservationPermissionError(
            "Você não tem permissão para cancelar esta reserva."
        )

    # Não permite cancelar uma reserva que já foi cancelada.
    if reservation.status != "active":
        raise ReservationCancellationError(
            "Somente reservas ativas podem ser canceladas."
        )

    now = datetime.now(timezone.utc)

    # R6: o cancelamento precisa ocorrer com pelo menos uma hora
    # de antecedência em relação ao início da reserva.
    if reservation.start_time - now < timedelta(hours=1):
        raise ReservationCancellationError(
            "O cancelamento deve ser realizado com pelo menos "
            "uma hora de antecedência."
        )

    reservation.status = "cancelled"

    try:
        db.commit()
        db.refresh(reservation)

        return reservation

    except Exception:
        db.rollback()
        raise



def get_room_availability(
    db: Session,
    room_id: int,
    target_date: date,
) -> ReservationAvailabilityResponse:
    """
    Retorna os intervalos disponíveis de uma sala em determinada data.
    Considera o expediente das 07:00 às 20:00 no fuso de São Paulo.
    """

    room = get_room_by_id(db, room_id)

    if room is None:
        raise RoomNotFoundError("Sala não encontrada.")

    sao_paulo_timezone = ZoneInfo("America/Sao_Paulo")

    # Define o início e o fim do expediente na data consultada.
    business_start = datetime.combine(
        target_date,
        time(7, 0),
        tzinfo=sao_paulo_timezone,
    )

    business_end = datetime.combine(
        target_date,
        time(20, 0),
        tzinfo=sao_paulo_timezone,
    )

    # Converte os limites para UTC antes de consultar o banco.
    reservations = get_active_reservations_by_room(
        db,
        room_id,
        business_start.astimezone(timezone.utc),
        business_end.astimezone(timezone.utc),
    )

    available_intervals = []
    cursor = business_start

    for reservation in reservations:
        reservation_start = reservation.start_time.astimezone(
            sao_paulo_timezone
        )
        reservation_end = reservation.end_time.astimezone(
            sao_paulo_timezone
        )

        # Limita a reserva ao horário comercial consultado.
        occupied_start = max(reservation_start, business_start)
        occupied_end = min(reservation_end, business_end)

        # Ignora intervalos que não ocupam o expediente.
        if occupied_end <= cursor:
            continue

        # Se existe espaço antes da próxima reserva, ele está livre.
        if occupied_start > cursor:
            available_intervals.append(
                AvailableInterval(
                    start_time=cursor.time().replace(tzinfo=None),
                    end_time=occupied_start.time().replace(tzinfo=None),
                )
            )

        # Avança o cursor até o final do horário ocupado.
        cursor = max(cursor, occupied_end)

        if cursor >= business_end:
            break

    # Verifica se existe horário livre após a última reserva.
    if cursor < business_end:
        available_intervals.append(
            AvailableInterval(
                start_time=cursor.time().replace(tzinfo=None),
                end_time=business_end.time().replace(tzinfo=None),
            )
        )

    return ReservationAvailabilityResponse(
        room_id=room_id,
        date=target_date,
        available_intervals=available_intervals,
    )
