import pytest
import os
import tempfile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from database import Base, get_db
from main import app


# Создаем временный файл для тестовой БД
_test_db_file = None


def get_test_db_url():
    """Создает временный файл БД для тестов"""
    global _test_db_file
    if _test_db_file is None:
        fd, _test_db_file = tempfile.mkstemp(suffix='.db')
        os.close(fd)
    return f"sqlite:///{_test_db_file}"


# Создаем движок для тестов
db_url = get_test_db_url()
engine = create_engine(db_url, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Создает тестовую БД один раз для всех тестов"""
    Base.metadata.create_all(bind=engine)
    yield
    # Очищаем после всех тестов
    # Закрываем все соединения перед удалением файла
    engine.dispose()
    Base.metadata.drop_all(bind=engine)
    # Небольшая задержка для Windows, чтобы файл освободился
    import time
    time.sleep(0.1)
    if _test_db_file and os.path.exists(_test_db_file):
        try:
            os.unlink(_test_db_file)
        except PermissionError:
            # Игнорируем ошибку, если файл все еще занят (Windows)
            pass


@pytest.fixture(scope="function", autouse=True)
def reset_db():
    """Очищает данные БД перед каждым тестом"""
    # Удаляем все данные из таблиц
    from sqlalchemy import delete
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(delete(table))
    yield


@pytest.fixture(scope="function")
def db_session():
    """Создает новую сессию БД для каждого теста"""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture(scope="function")
def client(db_session):
    """Создает тестового клиента FastAPI"""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_operator_data():
    """Тестовые данные для оператора"""
    return {
        "name": "Иван Иванов",
        "is_active": True,
        "load_limit": 10
    }


@pytest.fixture
def sample_source_data():
    """Тестовые данные для источника"""
    return {
        "name": "Telegram Bot",
        "bot_id": "telegram_bot_1"
    }


@pytest.fixture
def sample_inquiry_data():
    """Тестовые данные для обращения"""
    return {
        "external_id": "user_123",
        "bot_id": "telegram_bot_1",
        "message": "Здравствуйте, хочу узнать о ваших услугах",
        "phone": "+79001234567"
    }

