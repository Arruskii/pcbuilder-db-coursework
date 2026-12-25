"""
Модуль подключения к БД PostgreSQL (SQLAlchemy + psycopg2) с автоматическим
резервным переключением на локальную БД SQLite (идентичная схема из 12 таблиц),
если сервер PostgreSQL не настроен или недоступен.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path
from typing import Tuple

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from models import (
    Base,
    Category,
    Component,
    Customer,
    Employee,
    Manufacturer,
    Order,
    OrderPosition,
    OrderStatus,
    Report,
    ReportType,
    RoleEmployee,
    hash_password,
)

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "config.json"
LOCAL_SQLITE_PATH = APP_DIR / "pcbuilder_local.db"
SQL_SCHEMA_PATH = APP_DIR.parent / "Database" / "01_schema_and_seed_postgresql.sql"


def load_config() -> dict:
    default = {
        "use_postgresql": False,
        "pg_host": "localhost",
        "pg_port": 5432,
        "pg_database": "pcbuilder_db",
        "pg_user": "postgres",
        "pg_password": "",
    }
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            default.update(data)
        except Exception:
            pass
    return default


def save_config(cfg: dict) -> None:
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


class DatabaseManager:
    def __init__(self) -> None:
        self.engine = None
        self.SessionLocal = None
        self.backend_label: str = "Не подключено"
        self.is_postgresql: bool = False
        self.connect()

    def _build_pg_url(self, cfg: dict) -> str:
        user = cfg.get("pg_user", "postgres")
        pwd = cfg.get("pg_password", "")
        host = cfg.get("pg_host", "localhost")
        port = cfg.get("pg_port", 5432)
        db = cfg.get("pg_database", "pcbuilder_db")
        return f"postgresql+psycopg2://{user}:{pwd}@{host}:{port}/{db}"

    def connect(self) -> Tuple[bool, str]:
        cfg = load_config()
        if cfg.get("use_postgresql"):
            try:
                url = self._build_pg_url(cfg)
                eng = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
                with eng.connect() as conn:
                    conn.execute(text("SELECT 1"))
                self.engine = eng
                self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False)
                Base.metadata.create_all(self.engine)
                self.seed_if_empty()
                self.is_postgresql = True
                self.backend_label = (
                    f"PostgreSQL ({cfg['pg_host']}:{cfg['pg_port']}/{cfg['pg_database']})"
                )
                return True, f"Подключено к {self.backend_label}"
            except Exception as exc:
                # Переключение на локальную SQLite-БД для бесперебойной работы
                self._connect_sqlite()
                return False, f"PostgreSQL недоступен ({exc}). Включён автономный режим SQLite."
        else:
            self._connect_sqlite()
            return True, f"Активен режим: {self.backend_label}"

    def _connect_sqlite(self) -> None:
        url = f"sqlite:///{LOCAL_SQLITE_PATH.as_posix()}"
        self.engine = create_engine(url, connect_args={"check_same_thread": False})
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False)
        Base.metadata.create_all(self.engine)
        self.seed_if_empty()
        self.is_postgresql = False
        self.backend_label = "SQLAlchemy / SQLite (локальный режим, схема PostgreSQL 12 таблиц)"

    def get_session(self) -> Session:
        return self.SessionLocal()

    def test_postgres_connection(self, cfg: dict) -> Tuple[bool, str]:
        try:
            url = self._build_pg_url(cfg)
            eng = create_engine(url, connect_args={"connect_timeout": 3})
            with eng.connect() as conn:
                ver = conn.execute(text("SELECT version()")).scalar()
            eng.dispose()
            return True, f"Соединение успешно!\n{str(ver)[:90]}"
        except Exception as exc:
            return False, f"Ошибка подключения к PostgreSQL:\n{exc}"

    def deploy_to_postgresql(self, cfg: dict) -> Tuple[bool, str]:
        """Развёртывает схему из 12 таблиц и тестовые данные в PostgreSQL."""
        try:
            import psycopg2
        except ImportError:
            return False, "Пакет psycopg2 не установлен."
        if not SQL_SCHEMA_PATH.exists():
            return False, f"SQL-скрипт не найден: {SQL_SCHEMA_PATH}"
        try:
            sql_text = SQL_SCHEMA_PATH.read_text(encoding="utf-8")
            conn = psycopg2.connect(
                host=cfg.get("pg_host", "localhost"),
                port=int(cfg.get("pg_port", 5432)),
                dbname=cfg.get("pg_database", "pcbuilder_db"),
                user=cfg.get("pg_user", "postgres"),
                password=cfg.get("pg_password", ""),
                connect_timeout=5,
            )
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute(sql_text)
            conn.close()
            return True, "Схема БД (12 таблиц) и начальные данные успешно развёрнуты в PostgreSQL!"
        except Exception as exc:
            return False, f"Ошибка развёртывания в PostgreSQL:\n{exc}"

    def seed_if_empty(self) -> None:
        with self.SessionLocal() as s:
            if s.query(Category).count() > 0:
                return

            # 1. Категории (8 шт. по ТЗ)
            cats_data = [
                ("Процессор", "Центральные процессоры для настольных ПК (Socket AM5, LGA1700)"),
                ("Материнская плата", "Системные платы различных форм-факторов и сокетов"),
                ("Видеокарта", "Дискретные графические ускорители для игр и рабочих станций"),
                ("ОЗУ", "Модули оперативной памяти DDR4 / DDR5"),
                ("Накопитель", "Твердотельные накопители NVMe M.2 и SATA SSD"),
                ("Блок питания", "Источники питания стандарта ATX с сертификацией 80 PLUS"),
                ("Корпус", "Системные корпуса Mid-Tower / Full-Tower с вентиляцией"),
                ("Охлаждение", "Башенные воздушные кулеры и системы жидкостного охлаждения"),
            ]
            cats = {}
            for name, desc in cats_data:
                c = Category(name=name, description=desc)
                s.add(c)
                cats[name] = c

            # 2. Производители
            mfrs_data = [
                ("AMD", "Производитель процессоров Ryzen и видеокарт Radeon"),
                ("Intel", "Производитель процессоров Core и чипсетов"),
                ("ASUS", "Производитель материнских плат, видеокарт и систем охлаждения"),
                ("MSI", "Производитель материнских плат, видеокарт и блоков питания"),
                ("Gigabyte", "Производитель материнских плат и графических карт"),
                ("Kingston", "Производитель модулей оперативной памяти FURY и SSD"),
                ("Samsung", "Производитель высокоскоростных NVMe SSD накопителей"),
                ("be quiet!", "Производитель тихих блоков питания, корпусов и кулеров"),
                ("DeepCool", "Производитель систем охлаждения, корпусов и БП"),
            ]
            mfrs = {}
            for name, desc in mfrs_data:
                m = Manufacturer(name=name, description=desc)
                s.add(m)
                mfrs[name] = m
            s.flush()

            # 3. Комплектующие (18 позиций)
            comps_data = [
                ("AMD Ryzen 5 7500F", "CPU-AM5-7500F", 16990, 12, "Socket AM5 | 6 ядер / 12 потоков | 3.7-5.0 ГГц | TDP 65 Вт", "AMD", "Процессор"),
                ("AMD Ryzen 7 7700X", "CPU-AM5-7700X", 28990, 8, "Socket AM5 | 8 ядер / 16 потоков | 4.5-5.4 ГГц | TDP 105 Вт", "AMD", "Процессор"),
                ("Intel Core i5-14400F", "CPU-1700-14400", 18490, 10, "Socket LGA1700 | 10 ядер / 16 потоков | 2.5-4.7 ГГц | TDP 65 Вт", "Intel", "Процессор"),
                ("Intel Core i7-14700K", "CPU-1700-14700", 38990, 6, "Socket LGA1700 | 20 ядер / 28 потоков | 3.4-5.6 ГГц | TDP 125 Вт", "Intel", "Процессор"),
                ("ASUS TUF GAMING B650-PLUS WIFI", "MB-AM5-B650", 21490, 9, "Socket AM5 | ATX | Чипсет B650 | DDR5 | 3x M.2", "ASUS", "Материнская плата"),
                ("MSI PRO B650M-P", "MB-AM5-B650M", 13990, 11, "Socket AM5 | Micro-ATX | Чипсет B650 | DDR5 | 2x M.2", "MSI", "Материнская плата"),
                ("MSI PRO B760M-A WIFI DDR5", "MB-1700-B760", 16990, 9, "Socket LGA1700 | Micro-ATX | Чипсет B760 | DDR5 | 2x M.2", "MSI", "Материнская плата"),
                ("Gigabyte Z790 AORUS ELITE AX", "MB-1700-Z790", 25990, 5, "Socket LGA1700 | ATX | Чипсет Z790 | DDR5 | 4x M.2", "Gigabyte", "Материнская плата"),
                ("ASUS Dual GeForce RTX 4060 8GB", "GPU-RTX4060", 35990, 14, "8 ГБ GDDR6 | 128 бит | PCI-E 4.0 | Рекомендуемый БП 550 Вт", "ASUS", "Видеокарта"),
                ("Gigabyte GeForce RTX 4070 SUPER", "GPU-RTX4070S", 69990, 7, "12 ГБ GDDR6X | 192 бит | PCI-E 4.0 | Рекомендуемый БП 700 Вт", "Gigabyte", "Видеокарта"),
                ("Kingston FURY Beast 32GB DDR5", "RAM-DDR5-32G", 11990, 20, "2x16 ГБ DDR5 | 6000 МГц | CL36 | XMP / EXPO", "Kingston", "ОЗУ"),
                ("Kingston FURY Renegade 64GB DDR5", "RAM-DDR5-64G", 23490, 8, "2x32 ГБ DDR5 | 6400 МГц | CL32 | XMP / EXPO", "Kingston", "ОЗУ"),
                ("Samsung 980 PRO 1TB NVMe M.2", "SSD-980PRO-1T", 10490, 18, "1 ТБ | M.2 2280 | PCI-E 4.0 x4 | Чтение 7000 МБ/с", "Samsung", "Накопитель"),
                ("Samsung 990 PRO 2TB NVMe M.2", "SSD-990PRO-2T", 18990, 10, "2 ТБ | M.2 2280 | PCI-E 4.0 x4 | Чтение 7450 МБ/с", "Samsung", "Накопитель"),
                ("be quiet! System Power 10 750W", "PSU-BQ-750W", 8990, 15, "750 Вт | 80 PLUS Bronze | ATX | Активный PFC", "be quiet!", "Блок питания"),
                ("MSI MAG A850GL PCIE5 850W", "PSU-MSI-850W", 13490, 10, "850 Вт | 80 PLUS Gold | Модульный | ATX 3.0 / PCIe 5.0", "MSI", "Блок питания"),
                ("DeepCool CC560 Mesh Black", "CASE-DC-CC560", 6490, 14, "Mid-Tower | ATX / mATX | 4 вентилятора 120 мм | Закалённое стекло", "DeepCool", "Корпус"),
                ("DeepCool AK620 Dual Tower", "COOL-DC-AK620", 5990, 16, "Socket AM5 / LGA1700 | TDP до 260 Вт | 2x120 мм | 6 тепловых трубок", "DeepCool", "Охлаждение"),
            ]
            comps = []
            for name, art, price, qty, char, mfr_name, cat_name in comps_data:
                comp = Component(
                    name=name,
                    article=art,
                    price=price,
                    stock_quantity=qty,
                    characteristics=char,
                    manufacturer=mfrs[mfr_name],
                )
                comp.categories.append(cats[cat_name])
                s.add(comp)
                comps.append(comp)
            s.flush()

            # 4. Роли и сотрудники
            role_admin = RoleEmployee(name="Администратор")
            role_master = RoleEmployee(name="Мастер-сборщик")
            s.add_all([role_admin, role_master])
            s.flush()

            emp_admin = Employee(
                last_name="Кириченко", first_name="Дмитрий", middle_name="Юрьевич",
                specialization="Администрирование и контроль заказов",
                phone="+7-913-801-10-01", email="admin@pcbuilder.ru",
                password=hash_password("admin123"), role=role_admin,
            )
            emp_m1 = Employee(
                last_name="Соколов", first_name="Артём", middle_name="Викторович",
                specialization="Игровые сборки и СЖО",
                phone="+7-913-802-20-02", email="master1@pcbuilder.ru",
                password=hash_password("master123"), role=role_master,
            )
            emp_m2 = Employee(
                last_name="Волков", first_name="Максим", middle_name="Сергеевич",
                specialization="Рабочие станции и стресс-тестирование",
                phone="+7-913-803-30-03", email="master2@pcbuilder.ru",
                password=hash_password("master123"), role=role_master,
            )
            emp_m3 = Employee(
                last_name="Морозов", first_name="Илья", middle_name="Андреевич",
                specialization="Офисные и компактные сборки mATX",
                phone="+7-913-804-40-04", email="master3@pcbuilder.ru",
                password=hash_password("master123"), role=role_master,
            )
            s.add_all([emp_admin, emp_m1, emp_m2, emp_m3])

            # 5. Клиенты
            cust1 = Customer(
                last_name="Громов", first_name="Егор", middle_name="Андреевич",
                birth_date=date(1998, 5, 14), phone="+7-923-410-11-22",
                email="client@pcbuilder.ru", password=hash_password("client123"),
            )
            cust2 = Customer(
                last_name="Белова", first_name="Дарья", middle_name="Сергеевна",
                birth_date=date(2001, 9, 23), phone="+7-923-420-33-44",
                email="belova@mail.ru", password=hash_password("client123"),
            )
            cust3 = Customer(
                last_name="Орлов", first_name="Денис", middle_name="Максимович",
                birth_date=date(1995, 11, 2), phone="+7-923-430-55-66",
                email="orlov.d@yandex.ru", password=hash_password("client123"),
            )
            cust4 = Customer(
                last_name="Зайцев", first_name="Владислав", middle_name="Игоревич",
                birth_date=date(2003, 2, 19), phone="+7-923-440-77-88",
                email="zaytsev@gmail.com", password=hash_password("client123"),
            )
            s.add_all([cust1, cust2, cust3, cust4])

            # 6. Статусы заказов (5 статусов по ТЗ)
            st_names = ["Принят", "В сборке", "Тестирование", "Готов", "Выдан"]
            statuses = {}
            for stn in st_names:
                st = OrderStatus(name=stn)
                s.add(st)
                statuses[stn] = st
            s.flush()

            # 7. Заказы и позиции
            def make_order(num, dt, rdt, cust, emp, st_name, comp_indices, start_dt=None, end_dt=None, comment=""):
                total = sum(comps[i].price for i in comp_indices)
                o = Order(
                    order_number=num, date=dt, ready_date=rdt, amount=total,
                    customer=cust, employee=emp, status=statuses[st_name],
                    started_at=start_dt, finished_at=end_dt, master_comment=comment,
                )
                s.add(o)
                s.flush()
                for idx in comp_indices:
                    s.add(OrderPosition(quantity=1, price=comps[idx].price, component=comps[idx], order=o))

            make_order(
                "PC-2026-0001", date(2026, 12, 1), date(2026, 12, 3), cust1, emp_m1, "Выдан",
                [0, 5, 8, 10, 12, 14, 16, 17],
                datetime(2026, 12, 1, 11, 0), datetime(2026, 12, 2, 16, 30),
                "Сборка и стресс-тест OCCT (2 часа) пройдены успешно. Кабель-менеджмент выполнен.",
            )
            make_order(
                "PC-2026-0002", date(2026, 12, 5), date(2026, 12, 7), cust2, emp_m2, "Готов",
                [1, 4, 9, 10, 13, 15, 16, 17],
                datetime(2026, 12, 5, 14, 0), datetime(2026, 12, 7, 12, 15),
                "Установлен профиль XMP 6000 МГц, температуры CPU под нагрузкой до 74 C.",
            )
            make_order(
                "PC-2026-0003", date(2026, 12, 10), None, cust3, emp_m1, "Тестирование",
                [2, 6, 8, 10, 12, 14, 16, 17],
                datetime(2026, 12, 11, 9, 30), None,
                "Идёт тестирование видеокарты в FurMark и проверка памяти MemTest86.",
            )
            make_order(
                "PC-2026-0004", date(2026, 12, 13), None, cust4, emp_m2, "В сборке",
                [3, 7, 9, 11, 13, 15, 16, 17],
                datetime(2026, 12, 14, 10, 0), None,
                "Выполняется установка материнской платы Z790 и системы охлаждения AK620.",
            )
            make_order(
                "PC-2026-0005", date(2026, 12, 15), None, cust1, None, "Принят",
                [0, 4, 8, 10, 13, 14, 16, 17],
                None, None,
                "Ожидает назначения мастера-сборщика.",
            )

            # 8. Типы отчётов и журнал отчётов
            rt1 = ReportType(name="Отчёт по продажам")
            rt2 = ReportType(name="Отчёт по популярным конфигурациям")
            rt3 = ReportType(name="Отчёт по загрузке мастеров")
            s.add_all([rt1, rt2, rt3])
            s.flush()

            s.add_all([
                Report(report_type=rt1, creation_date=date(2026, 12, 8), employee=emp_admin),
                Report(report_type=rt2, creation_date=date(2026, 12, 10), employee=emp_admin),
                Report(report_type=rt3, creation_date=date(2026, 12, 14), employee=emp_admin),
            ])
            s.commit()
