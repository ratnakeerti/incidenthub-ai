from getpass import getpass

from backend.db.session import SessionLocal
from backend.db.unit_of_work import SQLAlchemyUnitOfWork

from backend.repositories.mysql_user_repository import (
    MySQLUserRepository
)

from backend.services.user_service import UserService
from backend.db.models.user import UserModel
from backend.models.user import UserRole


def main():

    email = input("Admin email: ").strip().lower()

    full_name = input("Full name: ").strip()

    password = getpass("Password: ")

    if not email or len(full_name) < 2:
        raise ValueError("Invalid email or name")

    if not 15 <= len(password) <= 128:
        raise ValueError("Password must be 15-128 characters")

    with SessionLocal() as db:

        repository = MySQLUserRepository(db)

        uow = SQLAlchemyUnitOfWork(db)

        if not repository.is_organization_active(1):
            raise RuntimeError("Default organization is inactive")

        service = UserService(repository, uow)

        user = service.register(
            email=email,
            full_name=full_name,
            password=password
        )

        model = db.get(UserModel, user.user_id)

        model.role = UserRole.ADMIN.value

        db.commit()

        print(f"Admin created successfully: {user.email}")


if __name__ == "__main__":
    main()