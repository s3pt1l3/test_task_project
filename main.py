from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from database import get_db, init_db
from models import Operator, Source, SourceOperator, Lead, Inquiry
from schemas import (
    OperatorCreate, OperatorUpdate, OperatorResponse,
    SourceCreate, SourceResponse, SourceWithOperators,
    SourceOperatorCreate, SourceOperatorResponse,
    InquiryCreate, InquiryDetailResponse,
    LeadResponse, LeadWithInquiries
)
from distribution_service import find_or_create_lead, assign_operator_to_inquiry

app = FastAPI(title="Mini-CRM Lead Distribution System")


@app.on_event("startup")
async def startup_event():
    init_db()


# ========== Управление операторами ==========

@app.post("/operators/", response_model=OperatorResponse)
def create_operator(operator: OperatorCreate, db: Session = Depends(get_db)):
    """Создание нового оператора"""
    db_operator = Operator(**operator.dict())
    db.add(db_operator)
    db.commit()
    db.refresh(db_operator)
    return db_operator


@app.get("/operators/", response_model=List[OperatorResponse])
def get_operators(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Получение списка операторов"""
    operators = db.query(Operator).offset(skip).limit(limit).all()
    return operators


@app.get("/operators/{operator_id}", response_model=OperatorResponse)
def get_operator(operator_id: int, db: Session = Depends(get_db)):
    """Получение оператора по ID"""
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Operator not found")
    return operator


@app.patch("/operators/{operator_id}", response_model=OperatorResponse)
def update_operator(operator_id: int, operator_update: OperatorUpdate, db: Session = Depends(get_db)):
    """Обновление оператора (активность, лимит нагрузки)"""
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Operator not found")

    update_data = operator_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(operator, field, value)

    db.commit()
    db.refresh(operator)
    return operator


# ========== Управление источниками ==========

@app.post("/sources/", response_model=SourceResponse)
def create_source(source: SourceCreate, db: Session = Depends(get_db)):
    """Создание нового источника (бота)"""
    # Проверяем уникальность bot_id
    existing = db.query(Source).filter(Source.bot_id == source.bot_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Source with this bot_id already exists")

    db_source = Source(**source.dict())
    db.add(db_source)
    db.commit()
    db.refresh(db_source)
    return db_source


@app.get("/sources/", response_model=List[SourceResponse])
def get_sources(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Получение списка источников"""
    sources = db.query(Source).offset(skip).limit(limit).all()
    return sources


@app.get("/sources/{source_id}", response_model=SourceWithOperators)
def get_source(source_id: int, db: Session = Depends(get_db)):
    """Получение источника с операторами и их весами"""
    source = db.query(Source).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    source_operators = db.query(SourceOperator).filter(
        SourceOperator.source_id == source_id
    ).all()

    operators_data = [
        SourceOperatorResponse(
            id=so.id,
            operator_id=so.operator_id,
            weight=so.weight
        )
        for so in source_operators
    ]

    return SourceWithOperators(
        id=source.id,
        name=source.name,
        bot_id=source.bot_id,
        created_at=source.created_at,
        operators=operators_data
    )


# ========== Настройка распределения (веса операторов по источникам) ==========

@app.post("/sources/{source_id}/operators/", response_model=SourceOperatorResponse)
def add_operator_to_source(
    source_id: int,
    source_operator: SourceOperatorCreate,
    db: Session = Depends(get_db)
):
    """Добавление оператора к источнику с указанием веса"""
    # Проверяем существование источника
    source = db.query(Source).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    # Проверяем существование оператора
    operator = db.query(Operator).filter(Operator.id == source_operator.operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Operator not found")

    # Проверяем, не добавлен ли уже этот оператор к источнику
    existing = db.query(SourceOperator).filter(
        SourceOperator.source_id == source_id,
        SourceOperator.operator_id == source_operator.operator_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Operator already assigned to this source")

    db_source_operator = SourceOperator(
        source_id=source_id,
        operator_id=source_operator.operator_id,
        weight=source_operator.weight
    )
    db.add(db_source_operator)
    db.commit()
    db.refresh(db_source_operator)
    return db_source_operator


@app.patch("/sources/{source_id}/operators/{operator_id}", response_model=SourceOperatorResponse)
def update_operator_weight(
    source_id: int,
    operator_id: int,
    weight: int,
    db: Session = Depends(get_db)
):
    """Обновление веса оператора для источника"""
    source_operator = db.query(SourceOperator).filter(
        SourceOperator.source_id == source_id,
        SourceOperator.operator_id == operator_id
    ).first()
    if not source_operator:
        raise HTTPException(status_code=404, detail="Operator not assigned to this source")

    source_operator.weight = weight
    db.commit()
    db.refresh(source_operator)
    return source_operator


@app.delete("/sources/{source_id}/operators/{operator_id}")
def remove_operator_from_source(
    source_id: int,
    operator_id: int,
    db: Session = Depends(get_db)
):
    """Удаление оператора из источника"""
    source_operator = db.query(SourceOperator).filter(
        SourceOperator.source_id == source_id,
        SourceOperator.operator_id == operator_id
    ).first()
    if not source_operator:
        raise HTTPException(status_code=404, detail="Operator not assigned to this source")

    db.delete(source_operator)
    db.commit()
    return {"message": "Operator removed from source"}


# ========== Регистрация обращения ==========

@app.post("/inquiries/", response_model=InquiryDetailResponse)
def create_inquiry(inquiry: InquiryCreate, db: Session = Depends(get_db)):
    """
    Создание нового обращения от лида.
    Система автоматически находит/создает лида, определяет источник,
    выбирает оператора и создает обращение.
    """
    # Находим источник по bot_id
    source = db.query(Source).filter(Source.bot_id == inquiry.bot_id).first()
    if not source:
        raise HTTPException(status_code=404, detail=f"Source with bot_id '{inquiry.bot_id}' not found")

    # Находим или создаем лида
    lead = find_or_create_lead(
        db,
        external_id=inquiry.external_id,
        phone=inquiry.phone,
        email=inquiry.email
    )

    # Выбираем оператора
    operator = assign_operator_to_inquiry(db, source.id)

    # Создаем обращение
    db_inquiry = Inquiry(
        lead_id=lead.id,
        source_id=source.id,
        operator_id=operator.id if operator else None,
        message=inquiry.message,
        status="active"
    )
    db.add(db_inquiry)
    db.commit()
    db.refresh(db_inquiry)

    # Формируем ответ
    operator_data = None
    if operator:
        operator_data = OperatorResponse(
            id=operator.id,
            name=operator.name,
            is_active=operator.is_active,
            load_limit=operator.load_limit,
            created_at=operator.created_at
        )

    return InquiryDetailResponse(
        id=db_inquiry.id,
        lead_id=db_inquiry.lead_id,
        source_id=db_inquiry.source_id,
        operator_id=db_inquiry.operator_id,
        status=db_inquiry.status,
        message=db_inquiry.message,
        created_at=db_inquiry.created_at,
        lead=LeadResponse(
            id=lead.id,
            external_id=lead.external_id,
            phone=lead.phone,
            email=lead.email,
            created_at=lead.created_at
        ),
        source=SourceResponse(
            id=source.id,
            name=source.name,
            bot_id=source.bot_id,
            created_at=source.created_at
        ),
        operator=operator_data
    )


# ========== Просмотр состояния ==========

@app.get("/leads/", response_model=List[LeadWithInquiries])
def get_leads(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Получение списка лидов с их обращениями"""
    leads = db.query(Lead).offset(skip).limit(limit).all()
    result = []
    for lead in leads:
        inquiries = db.query(Inquiry).filter(Inquiry.lead_id == lead.id).all()
        result.append(LeadWithInquiries(
            id=lead.id,
            external_id=lead.external_id,
            phone=lead.phone,
            email=lead.email,
            created_at=lead.created_at,
            inquiries=[
                InquiryDetailResponse(
                    id=inq.id,
                    lead_id=inq.lead_id,
                    source_id=inq.source_id,
                    operator_id=inq.operator_id,
                    status=inq.status,
                    message=inq.message,
                    created_at=inq.created_at,
                    lead=LeadResponse(
                        id=lead.id,
                        external_id=lead.external_id,
                        phone=lead.phone,
                        email=lead.email,
                        created_at=lead.created_at
                    ),
                    source=SourceResponse(
                        id=inq.source.id,
                        name=inq.source.name,
                        bot_id=inq.source.bot_id,
                        created_at=inq.source.created_at
                    ),
                    operator=OperatorResponse(
                        id=inq.operator.id,
                        name=inq.operator.name,
                        is_active=inq.operator.is_active,
                        load_limit=inq.operator.load_limit,
                        created_at=inq.operator.created_at
                    ) if inq.operator else None
                )
                for inq in inquiries
            ]
        ))
    return result


@app.get("/leads/{lead_id}", response_model=LeadWithInquiries)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    """Получение лида по ID с его обращениями"""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    inquiries = db.query(Inquiry).filter(Inquiry.lead_id == lead_id).all()
    inquiries_data = []
    for inq in inquiries:
        inquiries_data.append(InquiryDetailResponse(
            id=inq.id,
            lead_id=inq.lead_id,
            source_id=inq.source_id,
            operator_id=inq.operator_id,
            status=inq.status,
            message=inq.message,
            created_at=inq.created_at,
            lead=LeadResponse(
                id=lead.id,
                external_id=lead.external_id,
                phone=lead.phone,
                email=lead.email,
                created_at=lead.created_at
            ),
            source=SourceResponse(
                id=inq.source.id,
                name=inq.source.name,
                bot_id=inq.source.bot_id,
                created_at=inq.source.created_at
            ),
            operator=OperatorResponse(
                id=inq.operator.id,
                name=inq.operator.name,
                is_active=inq.operator.is_active,
                load_limit=inq.operator.load_limit,
                created_at=inq.operator.created_at
            ) if inq.operator else None
        ))

    return LeadWithInquiries(
        id=lead.id,
        external_id=lead.external_id,
        phone=lead.phone,
        email=lead.email,
        created_at=lead.created_at,
        inquiries=inquiries_data
    )


@app.get("/inquiries/", response_model=List[InquiryDetailResponse])
def get_inquiries(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Получение списка обращений с информацией о лидах, источниках и операторах"""
    inquiries = db.query(Inquiry).offset(skip).limit(limit).all()
    result = []
    for inq in inquiries:
        result.append(InquiryDetailResponse(
            id=inq.id,
            lead_id=inq.lead_id,
            source_id=inq.source_id,
            operator_id=inq.operator_id,
            status=inq.status,
            message=inq.message,
            created_at=inq.created_at,
            lead=LeadResponse(
                id=inq.lead.id,
                external_id=inq.lead.external_id,
                phone=inq.lead.phone,
                email=inq.lead.email,
                created_at=inq.lead.created_at
            ),
            source=SourceResponse(
                id=inq.source.id,
                name=inq.source.name,
                bot_id=inq.source.bot_id,
                created_at=inq.source.created_at
            ),
            operator=OperatorResponse(
                id=inq.operator.id,
                name=inq.operator.name,
                is_active=inq.operator.is_active,
                load_limit=inq.operator.load_limit,
                created_at=inq.operator.created_at
            ) if inq.operator else None
        ))
    return result


@app.get("/stats/distribution")
def get_distribution_stats(db: Session = Depends(get_db)):
    """Статистика распределения обращений по операторам и источникам"""
    from sqlalchemy import func

    # Статистика по операторам
    operator_stats = db.query(
        Inquiry.operator_id,
        Operator.name,
        func.count(Inquiry.id).label('inquiry_count')
    ).join(
        Operator, Inquiry.operator_id == Operator.id, isouter=True
    ).group_by(Inquiry.operator_id, Operator.name).all()

    # Статистика по источникам
    source_stats = db.query(
        Inquiry.source_id,
        Source.name,
        func.count(Inquiry.id).label('inquiry_count')
    ).join(Source, Inquiry.source_id == Source.id).group_by(
        Inquiry.source_id, Source.name
    ).all()

    return {
        "by_operator": [
            {
                "operator_id": stat.operator_id,
                "operator_name": stat.name,
                "inquiry_count": stat.inquiry_count
            }
            for stat in operator_stats
        ],
        "by_source": [
            {
                "source_id": stat.source_id,
                "source_name": stat.name,
                "inquiry_count": stat.inquiry_count
            }
            for stat in source_stats
        ]
    }

