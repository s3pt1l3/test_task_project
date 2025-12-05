from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, Float
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base


class Operator(Base):
    __tablename__ = "operators"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    load_limit = Column(Integer, default=10)  # максимальное количество активных обращений
    created_at = Column(DateTime, default=datetime.utcnow)

    source_operators = relationship("SourceOperator", back_populates="operator", cascade="all, delete-orphan")
    inquiries = relationship("Inquiry", back_populates="operator")


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String, unique=True, index=True, nullable=False)  # уникальный идентификатор лида
    phone = Column(String, index=True)
    email = Column(String, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    inquiries = relationship("Inquiry", back_populates="lead", cascade="all, delete-orphan")


class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    bot_id = Column(String, unique=True, index=True, nullable=False)  # идентификатор бота
    created_at = Column(DateTime, default=datetime.utcnow)

    source_operators = relationship("SourceOperator", back_populates="source", cascade="all, delete-orphan")
    inquiries = relationship("Inquiry", back_populates="source")


class SourceOperator(Base):
    __tablename__ = "source_operators"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=False)
    weight = Column(Integer, nullable=False, default=1)  # вес оператора для данного источника

    source = relationship("Source", back_populates="source_operators")
    operator = relationship("Operator", back_populates="source_operators")

    __table_args__ = ({"sqlite_autoincrement": True},)


class Inquiry(Base):
    __tablename__ = "inquiries"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True)  # может быть None если оператор не найден
    status = Column(String, default="active")  # active, closed
    message = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    lead = relationship("Lead", back_populates="inquiries")
    source = relationship("Source", back_populates="inquiries")
    operator = relationship("Operator", back_populates="inquiries")

