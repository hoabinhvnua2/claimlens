# File này Alembic chạy mỗi khi bạn gõ lệnh "alembic ...".
# Nhiệm vụ: cho Alembic biết (1) database ở đâu và (2) code đang khai báo những bảng nào.

from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context
from sqlmodel import SQLModel

from claimlens import models  # noqa: F401  phải import thì các bảng mới được đăng ký
from claimlens.config import get_settings

# Đối tượng chứa nội dung của file alembic.ini.
config = context.config

# Cấu hình log theo các mục [loggers], [handlers] trong alembic.ini.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# "Bản thiết kế" các bảng lấy từ models.py. Khi chạy --autogenerate, Alembic so nó
# với database thật rồi sinh ra phần khác nhau.
target_metadata = SQLModel.metadata

# Lấy địa chỉ database từ Settings (biến môi trường hoặc .env), không ghi cứng trong
# alembic.ini. Dấu % phải nhân đôi vì trình đọc file .ini coi nó là ký tự đặc biệt.
# Test đưa địa chỉ database riêng vào qua config.attributes.
database_url = config.attributes.get("database_url") or get_settings().database_url
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))


def run_migrations_offline() -> None:
    """Chế độ offline: chỉ in ra câu SQL, không kết nối database.

    Dùng khi chạy với cờ --sql, ví dụ: alembic upgrade head --sql
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,  # ghi thẳng giá trị vào câu SQL
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Chế độ online (mặc định): kết nối database và chạy migration thật."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # chạy xong là đóng kết nối, không giữ lại
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        # Gói trong transaction: trên PostgreSQL, lỗi giữa chừng thì không thay đổi gì.
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
