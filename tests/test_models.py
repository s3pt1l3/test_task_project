import pytest
from datetime import datetime
from sqlalchemy.orm import Session

from models import Operator, Lead, Source, SourceOperator, Inquiry
from tests.conftest import db_session


def test_create_operator(db_session: Session):
    """Тест создания оператора"""
    operator = Operator(
        name="Тестовый Оператор",
        is_active=True,
        load_limit=5
    )
    db_session.add(operator)
    db_session.commit()
    db_session.refresh(operator)

    assert operator.id is not None
    assert operator.name == "Тестовый Оператор"
    assert operator.is_active is True
    assert operator.load_limit == 5
    assert isinstance(operator.created_at, datetime)


def test_create_lead(db_session: Session):
    """Тест создания лида"""
    lead = Lead(
        external_id="test_user_1",
        phone="+79001234567",
        email="test@example.com"
    )
    db_session.add(lead)
    db_session.commit()
    db_session.refresh(lead)

    assert lead.id is not None
    assert lead.external_id == "test_user_1"
    assert lead.phone == "+79001234567"
    assert lead.email == "test@example.com"


def test_create_source(db_session: Session):
    """Тест создания источника"""
    source = Source(
        name="Test Bot",
        bot_id="test_bot_1"
    )
    db_session.add(source)
    db_session.commit()
    db_session.refresh(source)

    assert source.id is not None
    assert source.name == "Test Bot"
    assert source.bot_id == "test_bot_1"


def test_create_source_operator_relationship(db_session: Session):
    """Тест связи источника и оператора"""
    operator = Operator(name="Оператор 1", is_active=True, load_limit=10)
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator, source])
    db_session.commit()

    source_operator = SourceOperator(
        source_id=source.id,
        operator_id=operator.id,
        weight=30
    )
    db_session.add(source_operator)
    db_session.commit()
    db_session.refresh(source_operator)

    assert source_operator.id is not None
    assert source_operator.weight == 30
    assert source_operator.source_id == source.id
    assert source_operator.operator_id == operator.id


def test_create_inquiry(db_session: Session):
    """Тест создания обращения"""
    operator = Operator(name="Оператор 1", is_active=True, load_limit=10)
    lead = Lead(external_id="user_1")
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator, lead, source])
    db_session.commit()

    inquiry = Inquiry(
        lead_id=lead.id,
        source_id=source.id,
        operator_id=operator.id,
        message="Тестовое сообщение",
        status="active"
    )
    db_session.add(inquiry)
    db_session.commit()
    db_session.refresh(inquiry)

    assert inquiry.id is not None
    assert inquiry.lead_id == lead.id
    assert inquiry.source_id == source.id
    assert inquiry.operator_id == operator.id
    assert inquiry.status == "active"
    assert inquiry.message == "Тестовое сообщение"


def test_operator_inquiries_relationship(db_session: Session):
    """Тест связи оператора с обращениями"""
    operator = Operator(name="Оператор 1", is_active=True, load_limit=10)
    lead = Lead(external_id="user_1")
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator, lead, source])
    db_session.commit()

    inquiry1 = Inquiry(lead_id=lead.id, source_id=source.id, operator_id=operator.id, status="active")
    inquiry2 = Inquiry(lead_id=lead.id, source_id=source.id, operator_id=operator.id, status="active")
    db_session.add_all([inquiry1, inquiry2])
    db_session.commit()

    assert len(operator.inquiries) == 2


def test_lead_inquiries_relationship(db_session: Session):
    """Тест связи лида с обращениями"""
    operator = Operator(name="Оператор 1", is_active=True, load_limit=10)
    lead = Lead(external_id="user_1")
    source1 = Source(name="Bot 1", bot_id="bot_1")
    source2 = Source(name="Bot 2", bot_id="bot_2")
    db_session.add_all([operator, lead, source1, source2])
    db_session.commit()

    inquiry1 = Inquiry(lead_id=lead.id, source_id=source1.id, operator_id=operator.id)
    inquiry2 = Inquiry(lead_id=lead.id, source_id=source2.id, operator_id=operator.id)
    db_session.add_all([inquiry1, inquiry2])
    db_session.commit()

    assert len(lead.inquiries) == 2

