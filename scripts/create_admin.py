from getpass import getpass

from sqlalchemy import text

from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.models.user import User
from app.repositories.user_repository import get_user_by_email


def main():
    db = SessionLocal()

    try:
        database_name = db.execute(
            text("SELECT current_database()")
        ).scalar_one()

        if database_name != "sala_livre_db":
            raise RuntimeError(
                f"Banco incorreto: {database_name}. "
                "O provisionamento foi interrompido."
            )

        print("Provisionamento de administrador")
        print(f"Banco conectado: {database_name}")

        name = input("Nome: ").strip()
        email = input("E-mail: ").strip().lower()
        password = getpass("Senha: ")
        password_confirmation = getpass("Confirme a senha: ")

        if not name:
            raise ValueError("O nome não pode ser vazio.")

        if not email:
            raise ValueError("O e-mail não pode ser vazio.")

        if len(password) < 8 or len(password) > 128:
            raise ValueError(
                "A senha deve ter entre 8 e 128 caracteres."
            )

        if password != password_confirmation:
            raise ValueError("As senhas não coincidem.")

        existing_user = get_user_by_email(db, email)

        if existing_user is not None:
            raise ValueError(
                "Já existe um usuário cadastrado com esse e-mail."
            )

        admin = User(
            name=name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )

        db.add(admin)
        db.commit()
        db.refresh(admin)

        print("\nAdministrador criado com sucesso!")
        print(f"ID: {admin.id}")
        print(f"Nome: {admin.name}")
        print(f"E-mail: {admin.email}")
        print(f"Perfil: {admin.role}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
