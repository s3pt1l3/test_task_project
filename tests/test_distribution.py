import pytest
from sqlalchemy.orm import Session

from models import Operator, Lead, Source, SourceOperator, Inquiry
from distribution_service import (
    find_or_create_lead,
    get_available_operators,
    select_operator_by_weights,
    assign_operator_to_inquiry,
    get_active_inquiries_count
)
from tests.conftest import db_session


def test_find_existing_lead_by_external_id(db_session: Session):
    """Тест поиска существующего лида по external_id"""
    lead = Lead(external_id="user_123", phone="+79001234567")
    db_session.add(lead)
    db_session.commit()

    found_lead = find_or_create_lead(db_session, "user_123")
    assert found_lead.id == lead.id
    assert found_lead.external_id == "user_123"


def test_find_existing_lead_by_phone(db_session: Session):
    """Тест поиска существующего лида по телефону"""
    lead = Lead(external_id="user_1", phone="+79001234567")
    db_session.add(lead)
    db_session.commit()

    found_lead = find_or_create_lead(db_session, "user_999", phone="+79001234567")
    assert found_lead.id == lead.id
    assert found_lead.phone == "+79001234567"


def test_create_new_lead(db_session: Session):
    """Тест создания нового лида"""
    lead = find_or_create_lead(db_session, "new_user_1", phone="+79001111111")
    
    assert lead.id is not None
    assert lead.external_id == "new_user_1"
    assert lead.phone == "+79001111111"


def test_get_active_inquiries_count(db_session: Session):
    """Тест подсчета активных обращений оператора"""
    operator = Operator(name="Оператор 1", is_active=True, load_limit=10)
    lead = Lead(external_id="user_1")
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator, lead, source])
    db_session.commit()

    # Создаем 3 активных обращения
    for i in range(3):
        inquiry = Inquiry(
            lead_id=lead.id,
            source_id=source.id,
            operator_id=operator.id,
            status="active"
        )
        db_session.add(inquiry)
    
    # Создаем 2 закрытых обращения (не должны учитываться)
    for i in range(2):
        inquiry = Inquiry(
            lead_id=lead.id,
            source_id=source.id,
            operator_id=operator.id,
            status="closed"
        )
        db_session.add(inquiry)
    
    db_session.commit()

    count = get_active_inquiries_count(db_session, operator.id)
    assert count == 3


def test_get_available_operators_filters_inactive(db_session: Session):
    """Тест фильтрации неактивных операторов"""
    operator1 = Operator(name="Активный", is_active=True, load_limit=10)
    operator2 = Operator(name="Неактивный", is_active=False, load_limit=10)
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator1, operator2, source])
    db_session.commit()

    so1 = SourceOperator(source_id=source.id, operator_id=operator1.id, weight=10)
    so2 = SourceOperator(source_id=source.id, operator_id=operator2.id, weight=10)
    db_session.add_all([so1, so2])
    db_session.commit()

    available = get_available_operators(db_session, source.id)
    assert len(available) == 1
    assert available[0][0].id == operator1.id


def test_get_available_operators_filters_overloaded(db_session: Session):
    """Тест фильтрации перегруженных операторов"""
    operator = Operator(name="Оператор", is_active=True, load_limit=2)
    lead = Lead(external_id="user_1")
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator, lead, source])
    db_session.commit()

    so = SourceOperator(source_id=source.id, operator_id=operator.id, weight=10)
    db_session.add(so)
    
    # Создаем 2 активных обращения (лимит = 2, значит оператор перегружен)
    for i in range(2):
        inquiry = Inquiry(
            lead_id=lead.id,
            source_id=source.id,
            operator_id=operator.id,
            status="active"
        )
        db_session.add(inquiry)
    db_session.commit()

    available = get_available_operators(db_session, source.id)
    assert len(available) == 0


def test_get_available_operators_returns_weights(db_session: Session):
    """Тест получения операторов с весами"""
    operator1 = Operator(name="Оператор 1", is_active=True, load_limit=10)
    operator2 = Operator(name="Оператор 2", is_active=True, load_limit=10)
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator1, operator2, source])
    db_session.commit()

    so1 = SourceOperator(source_id=source.id, operator_id=operator1.id, weight=10)
    so2 = SourceOperator(source_id=source.id, operator_id=operator2.id, weight=30)
    db_session.add_all([so1, so2])
    db_session.commit()

    available = get_available_operators(db_session, source.id)
    assert len(available) == 2
    
    weights = {op.id: weight for op, weight in available}
    assert weights[operator1.id] == 10
    assert weights[operator2.id] == 30


def test_select_operator_by_weights_single_operator():
    """Тест выбора единственного оператора"""
    operator = Operator(id=1, name="Оператор 1", is_active=True, load_limit=10)
    operators = [(operator, 10)]
    
    selected = select_operator_by_weights(operators)
    assert selected.id == operator.id


def test_select_operator_by_weights_probability():
    """Тест вероятностного выбора оператора"""
    operator1 = Operator(id=1, name="Оператор 1", is_active=True, load_limit=10)
    operator2 = Operator(id=2, name="Оператор 2", is_active=True, load_limit=10)
    operators = [(operator1, 10), (operator2, 30)]
    
    # Делаем много выборов и проверяем, что распределение примерно соответствует весам
    selections = {1: 0, 2: 0}
    for _ in range(1000):
        selected = select_operator_by_weights(operators)
        selections[selected.id] += 1
    
    # Оператор 2 должен получать примерно в 3 раза больше выборов
    ratio = selections[2] / selections[1] if selections[1] > 0 else 0
    assert 2.5 < ratio < 3.5  # Допускаем некоторую погрешность


def test_assign_operator_to_inquiry_success(db_session: Session):
    """Тест успешного назначения оператора"""
    operator1 = Operator(name="Оператор 1", is_active=True, load_limit=10)
    operator2 = Operator(name="Оператор 2", is_active=True, load_limit=10)
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator1, operator2, source])
    db_session.commit()

    so1 = SourceOperator(source_id=source.id, operator_id=operator1.id, weight=10)
    so2 = SourceOperator(source_id=source.id, operator_id=operator2.id, weight=30)
    db_session.add_all([so1, so2])
    db_session.commit()

    assigned = assign_operator_to_inquiry(db_session, source.id)
    assert assigned is not None
    assert assigned.id in [operator1.id, operator2.id]


def test_assign_operator_to_inquiry_no_available(db_session: Session):
    """Тест случая, когда нет доступных операторов"""
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add(source)
    db_session.commit()

    assigned = assign_operator_to_inquiry(db_session, source.id)
    assert assigned is None


def test_assign_operator_to_inquiry_all_overloaded(db_session: Session):
    """Тест случая, когда все операторы перегружены"""
    operator = Operator(name="Оператор", is_active=True, load_limit=1)
    lead = Lead(external_id="user_1")
    source = Source(name="Bot 1", bot_id="bot_1")
    db_session.add_all([operator, lead, source])
    db_session.commit()

    so = SourceOperator(source_id=source.id, operator_id=operator.id, weight=10)
    db_session.add(so)
    
    # Перегружаем оператора
    inquiry = Inquiry(
        lead_id=lead.id,
        source_id=source.id,
        operator_id=operator.id,
        status="active"
    )
    db_session.add(inquiry)
    db_session.commit()

    assigned = assign_operator_to_inquiry(db_session, source.id)
    assert assigned is None

