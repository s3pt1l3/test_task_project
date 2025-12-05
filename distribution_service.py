import random
from sqlalchemy.orm import Session
from sqlalchemy import func
from models import Operator, Source, SourceOperator, Lead, Inquiry


def get_active_inquiries_count(db: Session, operator_id: int) -> int:
    """Подсчитывает количество активных обращений у оператора"""
    return db.query(Inquiry).filter(
        Inquiry.operator_id == operator_id,
        Inquiry.status == "active"
    ).count()


def get_available_operators(db: Session, source_id: int) -> list[tuple[Operator, int]]:
    """
    Возвращает список доступных операторов для источника с их весами.
    Фильтрует по активности и лимиту нагрузки.
    """
    source_operators = db.query(SourceOperator).filter(
        SourceOperator.source_id == source_id
    ).all()

    available = []
    for so in source_operators:
        operator = db.query(Operator).filter(Operator.id == so.operator_id).first()
        if not operator:
            continue

        # Проверяем активность
        if not operator.is_active:
            continue

        # Проверяем лимит нагрузки
        active_count = get_active_inquiries_count(db, operator.id)
        if active_count >= operator.load_limit:
            continue

        available.append((operator, so.weight))

    return available


def select_operator_by_weights(operators_with_weights: list[tuple[Operator, int]]) -> Operator:
    """
    Выбирает оператора на основе весов (вероятностный алгоритм).
    Вероятность выбора = weight / sum_of_weights
    """
    if not operators_with_weights:
        return None

    if len(operators_with_weights) == 1:
        return operators_with_weights[0][0]

    total_weight = sum(weight for _, weight in operators_with_weights)
    if total_weight == 0:
        # Если все веса нулевые, выбираем случайно
        return random.choice(operators_with_weights)[0]

    # Генерируем случайное число от 0 до total_weight
    random_value = random.uniform(0, total_weight)

    current_sum = 0
    for operator, weight in operators_with_weights:
        current_sum += weight
        if random_value <= current_sum:
            return operator

    # На всякий случай возвращаем последнего
    return operators_with_weights[-1][0]


def find_or_create_lead(db: Session, external_id: str, phone: str = None, email: str = None) -> Lead:
    """Находит существующего лида или создает нового"""
    # Сначала ищем по external_id
    lead = db.query(Lead).filter(Lead.external_id == external_id).first()
    if lead:
        # Обновляем контактные данные если они есть
        if phone and not lead.phone:
            lead.phone = phone
        if email and not lead.email:
            lead.email = email
        return lead

    # Если не нашли по external_id, пробуем найти по телефону или email
    if phone:
        lead = db.query(Lead).filter(Lead.phone == phone).first()
        if lead:
            if not lead.external_id:
                lead.external_id = external_id
            if email and not lead.email:
                lead.email = email
            return lead

    if email:
        lead = db.query(Lead).filter(Lead.email == email).first()
        if lead:
            if not lead.external_id:
                lead.external_id = external_id
            if phone and not lead.phone:
                lead.phone = phone
            return lead

    # Создаем нового лида
    new_lead = Lead(
        external_id=external_id,
        phone=phone,
        email=email
    )
    db.add(new_lead)
    db.commit()
    db.refresh(new_lead)
    return new_lead


def assign_operator_to_inquiry(db: Session, source_id: int) -> Operator:
    """
    Основная функция распределения: выбирает оператора для нового обращения.
    Возвращает None если подходящих операторов нет.
    """
    available_operators = get_available_operators(db, source_id)
    if not available_operators:
        return None

    selected_operator = select_operator_by_weights(available_operators)
    return selected_operator

