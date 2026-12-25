"""
SQLAlchemy ORM-модели программной системы «Сборка компьютеров» (RU.TUSUR.2442009-01).
Строго соответствует физической модели БД (12 таблиц, 3НФ).
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Table,
    Column,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# Таблица 4: component_category (M:N связь комплектующих и категорий)
component_category_table = Table(
    "component_category",
    Base.metadata,
    Column(
        "component_id",
        Integer,
        ForeignKey("component.id_component", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
    ),
    Column(
        "category_id",
        Integer,
        ForeignKey("category.id_category", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
    ),
)


# Таблица 1: category
class Category(Base):
    __tablename__ = "category"

    id_category: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    components: Mapped[List["Component"]] = relationship(
        secondary=component_category_table, back_populates="categories"
    )


# Таблица 2: manufacturer
class Manufacturer(Base):
    __tablename__ = "manufacturer"

    id_manufacturer: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    components: Mapped[List["Component"]] = relationship(back_populates="manufacturer")


# Таблица 3: component
class Component(Base):
    __tablename__ = "component"

    id_component: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    article: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    price: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stock_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    characteristics: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    id_manufacturer: Mapped[int] = mapped_column(
        Integer, ForeignKey("manufacturer.id_manufacturer", ondelete="RESTRICT"), nullable=False
    )

    manufacturer: Mapped["Manufacturer"] = relationship(back_populates="components")
    categories: Mapped[List["Category"]] = relationship(
        secondary=component_category_table, back_populates="components"
    )
    order_positions: Mapped[List["OrderPosition"]] = relationship(back_populates="component")

    @property
    def primary_category_name(self) -> str:
        return self.categories[0].name if self.categories else "Без категории"


# Таблица 5: customer
class Customer(Base):
    __tablename__ = "customer"

    id_customer: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    last_name: Mapped[str] = mapped_column(Text, nullable=False)
    first_name: Mapped[str] = mapped_column(Text, nullable=False)
    middle_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    birth_date: Mapped[date] = mapped_column(Date, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    password: Mapped[str] = mapped_column(Text, nullable=False)

    orders: Mapped[List["Order"]] = relationship(back_populates="customer")

    @property
    def full_name(self) -> str:
        parts = [self.last_name, self.first_name, self.middle_name or ""]
        return " ".join(p for p in parts if p).strip()


# Таблица 6: role_employee
class RoleEmployee(Base):
    __tablename__ = "role_employee"

    id_role: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)

    employees: Mapped[List["Employee"]] = relationship(back_populates="role")


# Таблица 7: employee
class Employee(Base):
    __tablename__ = "employee"

    id_employee: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    last_name: Mapped[str] = mapped_column(Text, nullable=False)
    first_name: Mapped[str] = mapped_column(Text, nullable=False)
    middle_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    specialization: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    password: Mapped[str] = mapped_column(Text, nullable=False)
    role_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("role_employee.id_role", ondelete="RESTRICT"), nullable=False
    )

    role: Mapped["RoleEmployee"] = relationship(back_populates="employees")
    orders: Mapped[List["Order"]] = relationship(back_populates="employee")
    reports: Mapped[List["Report"]] = relationship(back_populates="employee")

    @property
    def full_name(self) -> str:
        parts = [self.last_name, self.first_name, self.middle_name or ""]
        return " ".join(p for p in parts if p).strip()


# Таблица 8: order_status
class OrderStatus(Base):
    __tablename__ = "order_status"

    id_order_status: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)

    orders: Mapped[List["Order"]] = relationship(back_populates="status")


# Таблица 9: order (Заказ на сборку)
class Order(Base):
    __tablename__ = "order"

    id_order: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    ready_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customer.id_customer", ondelete="RESTRICT"), nullable=False
    )
    employee_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("employee.id_employee", ondelete="SET NULL"), nullable=True
    )
    order_status_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("order_status.id_order_status", ondelete="RESTRICT"), nullable=False
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    master_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    customer: Mapped["Customer"] = relationship(back_populates="orders")
    employee: Mapped[Optional["Employee"]] = relationship(back_populates="orders")
    status: Mapped["OrderStatus"] = relationship(back_populates="orders")
    positions: Mapped[List["OrderPosition"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


# Таблица 10: order_position (Состав заказа)
class OrderPosition(Base):
    __tablename__ = "order_position"

    id_position: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    price: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    component_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("component.id_component", ondelete="RESTRICT"), nullable=False
    )
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("order.id_order", ondelete="CASCADE"), nullable=False
    )

    component: Mapped["Component"] = relationship(back_populates="order_positions")
    order: Mapped["Order"] = relationship(back_populates="positions")


# Таблица 11: report_type
class ReportType(Base):
    __tablename__ = "report_type"

    id_report_type: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)

    reports: Mapped[List["Report"]] = relationship(back_populates="report_type")


# Таблица 12: report
class Report(Base):
    __tablename__ = "report"

    id_report: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("report_type.id_report_type", ondelete="RESTRICT"), nullable=False
    )
    creation_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employee.id_employee", ondelete="RESTRICT"), nullable=False
    )

    report_type: Mapped["ReportType"] = relationship(back_populates="reports")
    employee: Mapped["Employee"] = relationship(back_populates="reports")


def hash_password(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def extract_socket(characteristics: Optional[str]) -> Optional[str]:
    """Извлекает сокет (например, AM5, AM4, LGA1700, LGA1200) из строки характеристик."""
    if not characteristics:
        return None
    m = re.search(r"Socket\s+([A-Za-z0-9]+)", characteristics, flags=re.IGNORECASE)
    return m.group(1).upper() if m else None


def check_cpu_mb_compatibility(
    cpu: Optional[Component], mb: Optional[Component]
) -> tuple[bool, str]:
    """
    Проверка базовой совместимости процессора и материнской платы по сокету (ТЗ п. 5.2.1.2 д.1).
    Возвращает (is_compatible, message).
    """
    if cpu is None or mb is None:
        return False, "Выберите процессор и материнскую плату для проверки совместимости."
    cpu_sock = extract_socket(cpu.characteristics)
    mb_sock = extract_socket(mb.characteristics)
    if not cpu_sock or not mb_sock:
        return True, "Сокет не указан явно — требуется ручная проверка мастером."
    if cpu_sock == mb_sock:
        return True, f"Совместимо: процессор и материнская плата используют Socket {cpu_sock}."
    return (
        False,
        f"НЕСОВМЕСТИМО: процессор ({cpu_sock}) не подходит к материнской плате ({mb_sock})!",
    )
