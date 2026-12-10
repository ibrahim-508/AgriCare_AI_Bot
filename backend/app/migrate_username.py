
from sqlalchemy import inspect, text
from .database import engine


def migrate():
    inspector = inspect(engine)
    columns = [column["name"] for column in inspector.get_columns("users")]

    # Add username only if it does not already exist.
    if "username" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE users ADD COLUMN username VARCHAR(30)")
            )
        print("Username column added.")

    # Give every existing account a unique username.
    with engine.begin() as connection:
        users = connection.execute(
            text("SELECT id, username FROM users ORDER BY id")
        ).mappings().all()

        for user in users:
            if not user["username"]:
                connection.execute(
                    text("UPDATE users SET username = :username WHERE id = :id"),
                    {
                        "username": f"farmer_{user['id']}",
                        "id": user["id"],
                    },
                )

        # Ensure usernames are unique.
        connection.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS "
                "ix_users_username ON users (username)"
            )
        )

    print("Username migration completed successfully.")


if __name__ == "__main__":
    migrate()
