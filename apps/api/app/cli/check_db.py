from sqlalchemy.exc import SQLAlchemyError

from app.database import test_database_connection


def main() -> int:
    try:
        test_database_connection()
    except SQLAlchemyError:
        print("database_unavailable")
        return 1
    print("database_connected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
