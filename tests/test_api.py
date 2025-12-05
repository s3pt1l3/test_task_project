import pytest
from fastapi.testclient import TestClient

from models import Operator, Lead, Source, SourceOperator, Inquiry
from tests.conftest import client, db_session, sample_operator_data, sample_source_data, sample_inquiry_data


def test_create_operator(client: TestClient, sample_operator_data):
    """Тест создания оператора через API"""
    response = client.post("/operators/", json=sample_operator_data)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == sample_operator_data["name"]
    assert data["is_active"] == sample_operator_data["is_active"]
    assert data["load_limit"] == sample_operator_data["load_limit"]
    assert "id" in data
    assert "created_at" in data


def test_get_operators(client: TestClient, db_session, sample_operator_data):
    """Тест получения списка операторов"""
    # Создаем оператора напрямую в БД
    operator = Operator(**sample_operator_data)
    db_session.add(operator)
    db_session.commit()

    response = client.get("/operators/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == sample_operator_data["name"]


def test_get_operator_by_id(client: TestClient, db_session, sample_operator_data):
    """Тест получения оператора по ID"""
    operator = Operator(**sample_operator_data)
    db_session.add(operator)
    db_session.commit()

    response = client.get(f"/operators/{operator.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == operator.id
    assert data["name"] == sample_operator_data["name"]


def test_get_operator_not_found(client: TestClient):
    """Тест получения несуществующего оператора"""
    response = client.get("/operators/999")
    assert response.status_code == 404


def test_update_operator(client: TestClient, db_session, sample_operator_data):
    """Тест обновления оператора"""
    operator = Operator(**sample_operator_data)
    db_session.add(operator)
    db_session.commit()

    update_data = {"is_active": False, "load_limit": 20}
    response = client.patch(f"/operators/{operator.id}", json=update_data)
    assert response.status_code == 200
    data = response.json()
    assert data["is_active"] is False
    assert data["load_limit"] == 20


def test_create_source(client: TestClient, sample_source_data):
    """Тест создания источника"""
    response = client.post("/sources/", json=sample_source_data)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == sample_source_data["name"]
    assert data["bot_id"] == sample_source_data["bot_id"]
    assert "id" in data


def test_create_source_duplicate_bot_id(client: TestClient, db_session, sample_source_data):
    """Тест создания источника с дублирующимся bot_id"""
    source = Source(**sample_source_data)
    db_session.add(source)
    db_session.commit()

    response = client.post("/sources/", json=sample_source_data)
    assert response.status_code == 400


def test_get_sources(client: TestClient, db_session, sample_source_data):
    """Тест получения списка источников"""
    source = Source(**sample_source_data)
    db_session.add(source)
    db_session.commit()

    response = client.get("/sources/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["bot_id"] == sample_source_data["bot_id"]


def test_add_operator_to_source(client: TestClient, db_session):
    """Тест добавления оператора к источнику"""
    operator = Operator(name="Оператор", is_active=True, load_limit=10)
    source = Source(name="Bot", bot_id="bot_1")
    db_session.add_all([operator, source])
    db_session.commit()

    response = client.post(
        f"/sources/{source.id}/operators/",
        json={"operator_id": operator.id, "weight": 25}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["operator_id"] == operator.id
    assert data["weight"] == 25


def test_update_operator_weight(client: TestClient, db_session):
    """Тест обновления веса оператора"""
    operator = Operator(name="Оператор", is_active=True, load_limit=10)
    source = Source(name="Bot", bot_id="bot_1")
    db_session.add_all([operator, source])
    db_session.commit()

    so = SourceOperator(source_id=source.id, operator_id=operator.id, weight=10)
    db_session.add(so)
    db_session.commit()

    response = client.patch(
        f"/sources/{source.id}/operators/{operator.id}",
        params={"weight": 50}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["weight"] == 50


def test_create_inquiry(client: TestClient, db_session):
    """Тест создания обращения"""
    operator = Operator(name="Оператор", is_active=True, load_limit=10)
    source = Source(name="Bot", bot_id="telegram_bot_1")
    db_session.add_all([operator, source])
    db_session.commit()

    so = SourceOperator(source_id=source.id, operator_id=operator.id, weight=10)
    db_session.add(so)
    db_session.commit()

    inquiry_data = {
        "external_id": "user_123",
        "bot_id": "telegram_bot_1",
        "message": "Тестовое сообщение",
        "phone": "+79001234567"
    }

    response = client.post("/inquiries/", json=inquiry_data)
    assert response.status_code == 200
    data = response.json()
    assert data["lead"]["external_id"] == "user_123"
    assert data["source"]["bot_id"] == "telegram_bot_1"
    assert data["operator"] is not None
    assert data["operator"]["id"] == operator.id


def test_create_inquiry_no_operator_available(client: TestClient, db_session):
    """Тест создания обращения, когда нет доступных операторов"""
    source = Source(name="Bot", bot_id="telegram_bot_1")
    db_session.add(source)
    db_session.commit()

    inquiry_data = {
        "external_id": "user_123",
        "bot_id": "telegram_bot_1",
        "message": "Тестовое сообщение"
    }

    response = client.post("/inquiries/", json=inquiry_data)
    assert response.status_code == 200
    data = response.json()
    assert data["operator"] is None  # Оператор не назначен


def test_create_inquiry_creates_lead(client: TestClient, db_session):
    """Тест, что при создании обращения создается лид"""
    source = Source(name="Bot", bot_id="telegram_bot_1")
    db_session.add(source)
    db_session.commit()

    inquiry_data = {
        "external_id": "new_user_999",
        "bot_id": "telegram_bot_1",
        "message": "Тестовое сообщение"
    }

    response = client.post("/inquiries/", json=inquiry_data)
    assert response.status_code == 200
    data = response.json()
    assert data["lead"]["external_id"] == "new_user_999"


def test_create_inquiry_finds_existing_lead(client: TestClient, db_session):
    """Тест, что система находит существующего лида"""
    lead = Lead(external_id="existing_user", phone="+79001234567")
    source = Source(name="Bot", bot_id="telegram_bot_1")
    db_session.add_all([lead, source])
    db_session.commit()

    inquiry_data = {
        "external_id": "existing_user",
        "bot_id": "telegram_bot_1",
        "message": "Новое сообщение"
    }

    response = client.post("/inquiries/", json=inquiry_data)
    assert response.status_code == 200
    data = response.json()
    assert data["lead"]["id"] == lead.id


def test_get_leads(client: TestClient, db_session):
    """Тест получения списка лидов"""
    lead = Lead(external_id="user_1")
    operator = Operator(name="Оператор", is_active=True, load_limit=10)
    source = Source(name="Bot", bot_id="bot_1")
    db_session.add_all([lead, operator, source])
    db_session.commit()

    inquiry = Inquiry(lead_id=lead.id, source_id=source.id, operator_id=operator.id)
    db_session.add(inquiry)
    db_session.commit()

    response = client.get("/leads/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert len(data[0]["inquiries"]) == 1


def test_get_lead_by_id(client: TestClient, db_session):
    """Тест получения лида по ID"""
    lead = Lead(external_id="user_1")
    operator = Operator(name="Оператор", is_active=True, load_limit=10)
    source = Source(name="Bot", bot_id="bot_1")
    db_session.add_all([lead, operator, source])
    db_session.commit()

    inquiry = Inquiry(lead_id=lead.id, source_id=source.id, operator_id=operator.id)
    db_session.add(inquiry)
    db_session.commit()

    response = client.get(f"/leads/{lead.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == lead.id
    assert len(data["inquiries"]) == 1


def test_get_inquiries(client: TestClient, db_session):
    """Тест получения списка обращений"""
    lead = Lead(external_id="user_1")
    operator = Operator(name="Оператор", is_active=True, load_limit=10)
    source = Source(name="Bot", bot_id="bot_1")
    db_session.add_all([lead, operator, source])
    db_session.commit()

    inquiry = Inquiry(lead_id=lead.id, source_id=source.id, operator_id=operator.id, message="Тест")
    db_session.add(inquiry)
    db_session.commit()

    response = client.get("/inquiries/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["message"] == "Тест"


def test_get_distribution_stats(client: TestClient, db_session):
    """Тест получения статистики распределения"""
    operator1 = Operator(name="Оператор 1", is_active=True, load_limit=10)
    operator2 = Operator(name="Оператор 2", is_active=True, load_limit=10)
    lead = Lead(external_id="user_1")
    source1 = Source(name="Bot 1", bot_id="bot_1")
    source2 = Source(name="Bot 2", bot_id="bot_2")
    db_session.add_all([operator1, operator2, lead, source1, source2])
    db_session.commit()

    inquiry1 = Inquiry(lead_id=lead.id, source_id=source1.id, operator_id=operator1.id)
    inquiry2 = Inquiry(lead_id=lead.id, source_id=source1.id, operator_id=operator2.id)
    inquiry3 = Inquiry(lead_id=lead.id, source_id=source2.id, operator_id=operator1.id)
    db_session.add_all([inquiry1, inquiry2, inquiry3])
    db_session.commit()

    response = client.get("/stats/distribution")
    assert response.status_code == 200
    data = response.json()
    assert "by_operator" in data
    assert "by_source" in data
    assert len(data["by_source"]) == 2

