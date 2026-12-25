"""
Программная система «Сборка компьютеров» (RU.TUSUR.2442009-01)
Пользовательское приложение: Python 3.11+ / CustomTkinter / SQLAlchemy / psycopg2 / ReportLab.
Студент: Кириченко Д.Ю., гр. 424-1, каф. АОИ ТУСУР.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Dict, List, Optional

import customtkinter as ctk
from sqlalchemy import func
from sqlalchemy.orm import joinedload

from db import DatabaseManager, load_config, save_config
from models import (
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
    check_cpu_mb_compatibility,
    hash_password,
)
from pdf_service import generate_order_pdf, generate_report_pdf

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

EXPORTS_DIR = Path(__file__).resolve().parent.parent / "Примеры_PDF_документов"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Современная палитра
C_NAVY = "#0F172A"
C_PRIMARY = "#1E3A8A"
C_ACCENT = "#2563EB"
C_ACCENT_HOV = "#1D4ED8"
C_TEAL = "#0F766E"
C_TEAL_HOV = "#115E59"
C_BG = "#F1F5F9"
C_CARD = "#FFFFFF"
C_BORDER = "#CBD5E1"
C_TEXT = "#0F172A"
C_MUTED = "#475569"


def fmt_rub(val: int) -> str:
    return f"{val:,} ₽".replace(",", " ")


def style_treeview() -> None:
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure(
        "Treeview",
        background="#FFFFFF",
        foreground=C_TEXT,
        rowheight=32,
        fieldbackground="#FFFFFF",
        borderwidth=0,
        font=("Segoe UI", 10),
    )
    style.configure(
        "Treeview.Heading",
        background=C_PRIMARY,
        foreground="#FFFFFF",
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        padding=(8, 8),
    )
    style.map("Treeview.Heading", background=[("active", C_ACCENT)])
    style.map("Treeview", background=[("selected", "#DBEAFE")], foreground=[("selected", C_PRIMARY)])


def make_kpi_card(parent, title: str, value: str, accent: str = C_ACCENT) -> tuple[ctk.CTkFrame, ctk.CTkLabel]:
    card = ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=10, border_width=1, border_color=C_BORDER)
    bar = ctk.CTkFrame(card, width=5, corner_radius=3, fg_color=accent)
    bar.pack(side="left", fill="y", padx=(8, 10), pady=10)
    inner = ctk.CTkFrame(card, fg_color="transparent")
    inner.pack(side="left", fill="both", expand=True, pady=8, padx=(0, 10))
    ctk.CTkLabel(inner, text=title, font=ctk.CTkFont(size=11, weight="bold"), text_color=C_MUTED, anchor="w").pack(anchor="w")
    val_lbl = ctk.CTkLabel(inner, text=value, font=ctk.CTkFont(size=18, weight="bold"), text_color=C_TEXT, anchor="w")
    val_lbl.pack(anchor="w")
    return card, val_lbl


class DBSettingsDialog(ctk.CTkToplevel):
    """Диалог настройки подключения к PostgreSQL (psycopg2) и развёртывания схемы."""

    def __init__(self, parent: "PCBuilderApp") -> None:
        super().__init__(parent)
        self.app = parent
        self.title("Настройки подключения к БД PostgreSQL")
        self.geometry("500x440")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        cfg = load_config()
        ctk.CTkLabel(
            self, text="Параметры подключения PostgreSQL (SQLAlchemy + psycopg2)",
            font=ctk.CTkFont(size=14, weight="bold"), text_color=C_PRIMARY,
        ).pack(padx=18, pady=(16, 8))

        self.use_pg_var = ctk.BooleanVar(value=bool(cfg.get("use_postgresql", False)))
        ctk.CTkCheckBox(
            self, text="Использовать сервер PostgreSQL (иначе локальный SQLite)",
            variable=self.use_pg_var,
        ).pack(anchor="w", padx=18, pady=6)

        form = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=10, border_width=1, border_color=C_BORDER)
        form.pack(fill="x", padx=18, pady=6)
        form.grid_columnconfigure(1, weight=1)

        fields = [
            ("Хост:", "pg_host", str(cfg.get("pg_host", "localhost"))),
            ("Порт:", "pg_port", str(cfg.get("pg_port", 5432))),
            ("База данных:", "pg_database", str(cfg.get("pg_database", "pcbuilder_db"))),
            ("Пользователь:", "pg_user", str(cfg.get("pg_user", "postgres"))),
            ("Пароль:", "pg_password", str(cfg.get("pg_password", ""))),
        ]
        self.entries: Dict[str, ctk.CTkEntry] = {}
        for row_idx, (lbl, key, val) in enumerate(fields):
            ctk.CTkLabel(form, text=lbl, anchor="w").grid(row=row_idx, column=0, sticky="w", pady=6, padx=(12, 10))
            ent = ctk.CTkEntry(form, show="*" if key == "pg_password" else "")
            ent.insert(0, val)
            ent.grid(row=row_idx, column=1, sticky="ew", pady=6, padx=(0, 12))
            self.entries[key] = ent

        self.status_lbl = ctk.CTkLabel(
            self, text=f"Текущее подключение: {self.app.db.backend_label}",
            text_color=C_MUTED, wraplength=450, justify="left",
        )
        self.status_lbl.pack(padx=18, pady=(8, 6), anchor="w")

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=18, pady=10)
        ctk.CTkButton(btns, text="Проверить связь", width=135, fg_color=C_ACCENT, command=self._test).pack(side="left", padx=4)
        ctk.CTkButton(
            btns, text="Развернуть схему БД", width=165, fg_color=C_TEAL, hover_color=C_TEAL_HOV,
            command=self._deploy,
        ).pack(side="left", padx=4)
        ctk.CTkButton(btns, text="Сохранить", width=110, fg_color=C_PRIMARY, command=self._save).pack(side="right", padx=4)

    def _collect(self) -> dict:
        return {
            "use_postgresql": bool(self.use_pg_var.get()),
            "pg_host": self.entries["pg_host"].get().strip() or "localhost",
            "pg_port": int(self.entries["pg_port"].get().strip() or 5432),
            "pg_database": self.entries["pg_database"].get().strip() or "pcbuilder_db",
            "pg_user": self.entries["pg_user"].get().strip() or "postgres",
            "pg_password": self.entries["pg_password"].get(),
        }

    def _test(self) -> None:
        ok, msg = self.app.db.test_postgres_connection(self._collect())
        self.status_lbl.configure(text=msg, text_color=C_TEAL if ok else "#DC2626")

    def _deploy(self) -> None:
        ok, msg = self.app.db.deploy_to_postgresql(self._collect())
        self.status_lbl.configure(text=msg, text_color=C_TEAL if ok else "#DC2626")

    def _save(self) -> None:
        cfg = self._collect()
        save_config(cfg)
        ok, msg = self.app.db.connect()
        self.app.update_db_badge()
        messagebox.showinfo("Настройки БД", msg, parent=self)
        self.destroy()


class RegisterCustomerDialog(ctk.CTkToplevel):
    """Окно регистрации нового клиента (ТЗ п. 5.2.1.2 а.1)."""

    def __init__(self, parent: "PCBuilderApp") -> None:
        super().__init__(parent)
        self.app = parent
        self.title("Регистрация нового клиента")
        self.geometry("450x490")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        ctk.CTkLabel(
            self, text="Регистрация клиента", font=ctk.CTkFont(size=18, weight="bold"), text_color=C_PRIMARY,
        ).pack(pady=(16, 10))

        form = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=10, border_width=1, border_color=C_BORDER)
        form.pack(fill="x", padx=22, pady=4)
        form.grid_columnconfigure(1, weight=1)

        spec = [
            ("Фамилия*:", "last_name", ""),
            ("Имя*:", "first_name", ""),
            ("Отчество:", "middle_name", ""),
            ("Дата рождения (ГГГГ-ММ-ДД)*:", "birth_date", "2000-01-15"),
            ("Телефон*:", "phone", "+7-913-555-00-00"),
            ("Email*:", "email", ""),
            ("Пароль*:", "password", ""),
        ]
        self.entries: Dict[str, ctk.CTkEntry] = {}
        for idx, (lbl, key, ph) in enumerate(spec):
            ctk.CTkLabel(form, text=lbl, anchor="w").grid(row=idx, column=0, sticky="w", pady=6, padx=(12, 8))
            e = ctk.CTkEntry(form, placeholder_text=ph, show="*" if key == "password" else "")
            if ph and key in ("birth_date", "phone"):
                e.insert(0, ph)
            e.grid(row=idx, column=1, sticky="ew", pady=6, padx=(0, 12))
            self.entries[key] = e

        ctk.CTkButton(
            self, text="Зарегистрироваться", height=40, fg_color=C_TEAL, hover_color=C_TEAL_HOV,
            font=ctk.CTkFont(size=13, weight="bold"), command=self._submit,
        ).pack(fill="x", padx=22, pady=(16, 8))

    def _submit(self) -> None:
        ln = self.entries["last_name"].get().strip()
        fn = self.entries["first_name"].get().strip()
        mn = self.entries["middle_name"].get().strip()
        bd_s = self.entries["birth_date"].get().strip()
        phone = self.entries["phone"].get().strip()
        email = self.entries["email"].get().strip().lower()
        pwd = self.entries["password"].get()

        if not (ln and fn and bd_s and phone and email and pwd):
            messagebox.showwarning("Проверка полей", "Заполните все обязательные поля (*).", parent=self)
            return
        try:
            bd = date.fromisoformat(bd_s)
        except ValueError:
            messagebox.showwarning("Дата рождения", "Укажите дату в формате ГГГГ-ММ-ДД.", parent=self)
            return

        with self.app.db.get_session() as s:
            if s.query(Customer).filter(func.lower(Customer.email) == email).first():
                messagebox.showerror("Ошибка", "Клиент с таким Email уже зарегистрирован.", parent=self)
                return
            cust = Customer(
                last_name=ln, first_name=fn, middle_name=mn or None,
                birth_date=bd, phone=phone, email=email, password=hash_password(pwd),
            )
            s.add(cust)
            s.commit()

        messagebox.showinfo("Успех", f"Клиент {ln} {fn} успешно зарегистрирован! Теперь вы можете войти.", parent=self)
        self.app.prefill_login(email, pwd)
        self.destroy()


class ComponentEditDialog(ctk.CTkToplevel):
    """Диалог добавления / редактирования комплектующего для Администратора."""

    def __init__(self, parent: "PCBuilderApp", comp_id: Optional[int], on_saved) -> None:
        super().__init__(parent)
        self.app = parent
        self.comp_id = comp_id
        self.on_saved = on_saved
        self.title("Редактирование комплектующего" if comp_id else "Новое комплектующее")
        self.geometry("530x480")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        with self.app.db.get_session() as s:
            self.cats = s.query(Category).order_by(Category.id_category).all()
            self.mfrs = s.query(Manufacturer).order_by(Manufacturer.name).all()
            comp = (
                s.query(Component)
                .options(joinedload(Component.categories), joinedload(Component.manufacturer))
                .get(comp_id)
                if comp_id
                else None
            )

        form = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=10, border_width=1, border_color=C_BORDER)
        form.pack(fill="both", expand=True, padx=18, pady=16)
        form.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(form, text="Наименование*:").grid(row=0, column=0, sticky="w", pady=6, padx=(12, 8))
        self.e_name = ctk.CTkEntry(form)
        self.e_name.grid(row=0, column=1, sticky="ew", pady=6, padx=(0, 12))

        ctk.CTkLabel(form, text="Артикул*:").grid(row=1, column=0, sticky="w", pady=6, padx=(12, 8))
        self.e_art = ctk.CTkEntry(form)
        self.e_art.grid(row=1, column=1, sticky="ew", pady=6, padx=(0, 12))

        ctk.CTkLabel(form, text="Категория:").grid(row=2, column=0, sticky="w", pady=6, padx=(12, 8))
        self.cb_cat = ctk.CTkOptionMenu(form, values=[c.name for c in self.cats])
        self.cb_cat.grid(row=2, column=1, sticky="ew", pady=6, padx=(0, 12))

        ctk.CTkLabel(form, text="Производитель:").grid(row=3, column=0, sticky="w", pady=6, padx=(12, 8))
        self.cb_mfr = ctk.CTkOptionMenu(form, values=[m.name for m in self.mfrs])
        self.cb_mfr.grid(row=3, column=1, sticky="ew", pady=6, padx=(0, 12))

        ctk.CTkLabel(form, text="Цена (₽)*:").grid(row=4, column=0, sticky="w", pady=6, padx=(12, 8))
        self.e_price = ctk.CTkEntry(form)
        self.e_price.grid(row=4, column=1, sticky="ew", pady=6, padx=(0, 12))

        ctk.CTkLabel(form, text="Остаток на складе*:").grid(row=5, column=0, sticky="w", pady=6, padx=(12, 8))
        self.e_qty = ctk.CTkEntry(form)
        self.e_qty.grid(row=5, column=1, sticky="ew", pady=6, padx=(0, 12))

        ctk.CTkLabel(form, text="Характеристики:").grid(row=6, column=0, sticky="nw", pady=6, padx=(12, 8))
        self.e_char = ctk.CTkTextbox(form, height=85, border_width=1, border_color=C_BORDER)
        self.e_char.grid(row=6, column=1, sticky="ew", pady=6, padx=(0, 12))

        if comp:
            self.e_name.insert(0, comp.name)
            self.e_art.insert(0, comp.article)
            self.cb_cat.set(comp.primary_category_name)
            self.cb_mfr.set(comp.manufacturer.name)
            self.e_price.insert(0, str(comp.price))
            self.e_qty.insert(0, str(comp.stock_quantity))
            self.e_char.insert("1.0", comp.characteristics or "")
        else:
            self.e_qty.insert(0, "10")

        ctk.CTkButton(form, text="Сохранить", height=38, fg_color=C_TEAL, hover_color=C_TEAL_HOV, command=self._save).grid(
            row=7, column=0, columnspan=2, sticky="ew", pady=(12, 12), padx=12
        )

    def _save(self) -> None:
        name = self.e_name.get().strip()
        art = self.e_art.get().strip()
        char = self.e_char.get("1.0", "end").strip()
        try:
            price = int(self.e_price.get().strip())
            qty = int(self.e_qty.get().strip())
            if price < 0 or qty < 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Ошибка", "Цена и остаток должны быть неотрицательными целыми числами.", parent=self)
            return
        if not name or not art:
            messagebox.showwarning("Ошибка", "Заполните наименование и артикул.", parent=self)
            return

        cat_name = self.cb_cat.get()
        mfr_name = self.cb_mfr.get()

        with self.app.db.get_session() as s:
            cat = s.query(Category).filter(Category.name == cat_name).first()
            mfr = s.query(Manufacturer).filter(Manufacturer.name == mfr_name).first()
            if self.comp_id:
                comp = s.get(Component, self.comp_id)
                comp.name = name
                comp.article = art
                comp.price = price
                comp.stock_quantity = qty
                comp.characteristics = char
                comp.id_manufacturer = mfr.id_manufacturer
                comp.categories = [cat]
            else:
                if s.query(Component).filter(Component.article == art).first():
                    messagebox.showerror("Ошибка", "Комплектующее с таким артикулом уже существует.", parent=self)
                    return
                comp = Component(
                    name=name, article=art, price=price, stock_quantity=qty,
                    characteristics=char, id_manufacturer=mfr.id_manufacturer,
                )
                comp.categories = [cat]
                s.add(comp)
            s.commit()

        self.on_saved()
        self.destroy()


class PCBuilderApp(ctk.CTk):
    """Главное окно программной системы «Сборка компьютеров»."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Программная система «Сборка компьютеров»")
        self.geometry("1280x780")
        self.minsize(1140, 700)
        style_treeview()

        self.db = DatabaseManager()
        self.current_role: Optional[str] = None
        self.current_user_id: Optional[int] = None
        self.current_user_name: str = ""

        # Верхняя навигационная панель
        self.topbar = ctk.CTkFrame(self, height=58, corner_radius=0, fg_color=C_NAVY)
        self.topbar.pack(fill="x", side="top")
        self.topbar.pack_propagate(False)

        brand = ctk.CTkFrame(self.topbar, fg_color="transparent")
        brand.pack(side="left", padx=16)
        ctk.CTkLabel(
            brand, text="PC BUILDER", font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#60A5FA",
        ).pack(side="left")
        ctk.CTkLabel(
            brand, text="  |  Сборка компьютеров (АИС подбора и учёта заказов)",
            font=ctk.CTkFont(size=14, weight="bold"), text_color="#F8FAFC",
        ).pack(side="left")

        self.btn_logout = ctk.CTkButton(
            self.topbar, text="Выход", width=86, height=32, corner_radius=8,
            fg_color="#DC2626", hover_color="#B91C1C", command=self.logout,
        )
        self.btn_db = ctk.CTkButton(
            self.topbar, text="БД PostgreSQL", width=130, height=32, corner_radius=8,
            fg_color=C_ACCENT, hover_color=C_ACCENT_HOV, command=self.open_db_settings,
        )
        self.btn_db.pack(side="right", padx=(6, 16))

        self.role_badge = ctk.CTkFrame(self.topbar, fg_color="#1E293B", corner_radius=8)
        self.role_badge.pack(side="right", padx=8, pady=12)
        self.user_lbl = ctk.CTkLabel(
            self.role_badge, text="Гость (не авторизован)", text_color="#E2E8F0",
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.user_lbl.pack(padx=12, pady=4)

        # Основной контейнер
        self.main_container = ctk.CTkFrame(self, fg_color=C_BG, corner_radius=0)
        self.main_container.pack(fill="both", expand=True)

        # Статус-бар
        self.statusbar = ctk.CTkFrame(self, height=30, corner_radius=0, fg_color="#E2E8F0")
        self.statusbar.pack(fill="x", side="bottom")
        self.db_status_lbl = ctk.CTkLabel(
            self.statusbar, text="", font=ctk.CTkFont(size=11, weight="bold"), text_color=C_TEXT,
        )
        self.db_status_lbl.pack(side="left", padx=14)
        ctk.CTkLabel(
            self.statusbar,
            text="ТУСУР, каф. АОИ | Кириченко Д.Ю., гр. 424-1 | Python + CustomTkinter + SQLAlchemy + ReportLab",
            font=ctk.CTkFont(size=11), text_color=C_MUTED,
        ).pack(side="right", padx=14)

        self.update_db_badge()
        self.show_login_screen()

    def update_db_badge(self) -> None:
        self.db_status_lbl.configure(text=f"БД: {self.db.backend_label}")

    def open_db_settings(self) -> None:
        DBSettingsDialog(self)

    def clear_main(self) -> None:
        for w in self.main_container.winfo_children():
            w.destroy()

    def logout(self) -> None:
        self.current_role = None
        self.current_user_id = None
        self.current_user_name = ""
        self.btn_logout.pack_forget()
        self.user_lbl.configure(text="Гость (не авторизован)", text_color="#E2E8F0")
        self.show_login_screen()

    def prefill_login(self, email: str, password: str) -> None:
        if hasattr(self, "e_login_email"):
            self.e_login_email.delete(0, "end")
            self.e_login_email.insert(0, email)
            self.e_login_pwd.delete(0, "end")
            self.e_login_pwd.insert(0, password)

    # =========================================================================
    # ЭКРАН АУТЕНТИФИКАЦИИ (ДВУХКОЛОНОЧНЫЙ СОВРЕМЕННЫЙ ЭКРАН)
    # =========================================================================
    def show_login_screen(self) -> None:
        self.clear_main()
        shell = ctk.CTkFrame(
            self.main_container, width=900, height=500, corner_radius=16,
            fg_color=C_CARD, border_width=1, border_color=C_BORDER,
        )
        shell.place(relx=0.5, rely=0.5, anchor="center")
        shell.pack_propagate(False)

        # Левая брендированная панель
        left = ctk.CTkFrame(shell, width=370, corner_radius=14, fg_color=C_PRIMARY)
        left.pack(side="left", fill="y", padx=8, pady=8)
        left.pack_propagate(False)

        ctk.CTkLabel(
            left, text="ПРОГРАММНАЯ СИСТЕМА", font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#93C5FD",
        ).pack(anchor="w", padx=28, pady=(34, 4))
        ctk.CTkLabel(
            left, text="Сборка\nкомпьютеров", font=ctk.CTkFont(size=28, weight="bold"),
            text_color="#FFFFFF", justify="left",
        ).pack(anchor="w", padx=28, pady=(0, 16))
        ctk.CTkLabel(
            left,
            text="Интерактивный подбор комплектующих\n"
                 "с проверкой совместимости сокетов,\n"
                 "учёт заказов и генерация PDF-отчётов.",
            font=ctk.CTkFont(size=13), text_color="#DBEAFE", justify="left",
        ).pack(anchor="w", padx=28, pady=(0, 26))

        for feat in [
            "✓  8 категорий комплектующих (3НФ)",
            "✓  Контроль сокетов AM5 / LGA1700",
            "✓  Роли: Клиент, Мастер, Администратор",
            "✓  Заказ-наряды и отчёты (ReportLab)",
            "✓  PostgreSQL + SQLAlchemy + psycopg2",
        ]:
            ctk.CTkLabel(
                left, text=feat, font=ctk.CTkFont(size=12), text_color="#EFF6FF", anchor="w",
            ).pack(anchor="w", padx=28, pady=4)

        ctk.CTkLabel(
            left, text="АИС «Сборка компьютеров»", font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#93C5FD",
        ).pack(side="bottom", anchor="w", padx=28, pady=22)

        # Правая форма входа
        right = ctk.CTkFrame(shell, fg_color="transparent")
        right.pack(side="right", fill="both", expand=True, padx=32, pady=26)

        ctk.CTkLabel(
            right, text="Авторизация в системе",
            font=ctk.CTkFont(size=22, weight="bold"), text_color=C_TEXT,
        ).pack(anchor="w", pady=(4, 2))
        ctk.CTkLabel(
            right, text="Введите Email и пароль или выберите роль для демонстрации",
            font=ctk.CTkFont(size=12), text_color=C_MUTED,
        ).pack(anchor="w", pady=(0, 18))

        ctk.CTkLabel(right, text="Email:", anchor="w", font=ctk.CTkFont(weight="bold")).pack(fill="x")
        self.e_login_email = ctk.CTkEntry(right, height=38, corner_radius=8, placeholder_text="example@pcbuilder.ru")
        self.e_login_email.pack(fill="x", pady=(4, 12))

        ctk.CTkLabel(right, text="Пароль:", anchor="w", font=ctk.CTkFont(weight="bold")).pack(fill="x")
        self.e_login_pwd = ctk.CTkEntry(right, height=38, corner_radius=8, show="*", placeholder_text="Введите пароль")
        self.e_login_pwd.pack(fill="x", pady=(4, 18))
        self.e_login_pwd.bind("<Return>", lambda _e: self._do_login())

        ctk.CTkButton(
            right, text="Войти в систему", height=42, corner_radius=8,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=C_ACCENT, hover_color=C_ACCENT_HOV, command=self._do_login,
        ).pack(fill="x", pady=(0, 10))

        ctk.CTkButton(
            right, text="Регистрация нового клиента", height=36, corner_radius=8,
            fg_color="#E2E8F0", text_color=C_TEXT, hover_color="#CBD5E1",
            command=lambda: RegisterCustomerDialog(self),
        ).pack(fill="x", pady=(0, 18))

        ctk.CTkLabel(
            right, text="Быстрый вход по ролям:",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=C_MUTED,
        ).pack(anchor="w", pady=(0, 6))

        demo_row = ctk.CTkFrame(right, fg_color="transparent")
        demo_row.pack(fill="x")
        ctk.CTkButton(
            demo_row, text="Клиент", width=136, height=34, corner_radius=8, fg_color=C_ACCENT,
            command=lambda: self._quick_login("client@pcbuilder.ru", "client123"),
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            demo_row, text="Мастер-сборщик", width=152, height=34, corner_radius=8,
            fg_color="#D97706", hover_color="#B45309",
            command=lambda: self._quick_login("master1@pcbuilder.ru", "master123"),
        ).pack(side="left", padx=6)
        ctk.CTkButton(
            demo_row, text="Администратор", width=144, height=34, corner_radius=8,
            fg_color=C_TEAL, hover_color=C_TEAL_HOV,
            command=lambda: self._quick_login("admin@pcbuilder.ru", "admin123"),
        ).pack(side="left", padx=(6, 0))

        self.prefill_login("client@pcbuilder.ru", "client123")

    def _quick_login(self, email: str, pwd: str) -> None:
        self.prefill_login(email, pwd)
        self._do_login()

    def _do_login(self) -> None:
        email = self.e_login_email.get().strip().lower()
        pwd = self.e_login_pwd.get()
        if not email or not pwd:
            messagebox.showwarning("Авторизация", "Введите Email и пароль.")
            return
        h = hash_password(pwd)
        with self.db.get_session() as s:
            emp = (
                s.query(Employee)
                .options(joinedload(Employee.role))
                .filter(func.lower(Employee.email) == email, Employee.password == h)
                .first()
            )
            if emp:
                self.current_role = emp.role.name
                self.current_user_id = emp.id_employee
                self.current_user_name = emp.full_name
                self._enter_workspace()
                return

            cust = (
                s.query(Customer)
                .filter(func.lower(Customer.email) == email, Customer.password == h)
                .first()
            )
            if cust:
                self.current_role = "Клиент"
                self.current_user_id = cust.id_customer
                self.current_user_name = cust.full_name
                self._enter_workspace()
                return

        messagebox.showerror("Ошибка входа", "Неверный Email или пароль.")

    def _enter_workspace(self) -> None:
        self.user_lbl.configure(text=f"{self.current_role}: {self.current_user_name}", text_color="#93C5FD")
        self.btn_logout.pack(side="right", padx=(4, 8))
        if self.current_role == "Клиент":
            self.show_client_workspace()
        elif self.current_role == "Мастер-сборщик":
            self.show_master_workspace()
        else:
            self.show_admin_workspace()

    # =========================================================================
    # РАБОЧЕЕ МЕСТО КЛИЕНТА (ТЗ п. 5.2.1.2 д.1 – д.5)
    # =========================================================================
    def show_client_workspace(self) -> None:
        self.clear_main()
        self.client_tabs = ctk.CTkTabview(self.main_container, fg_color=C_CARD, corner_radius=12)
        self.client_tabs.pack(fill="both", expand=True, padx=16, pady=12)

        t_cfg = self.client_tabs.add("Конфигуратор ПК")
        t_ord = self.client_tabs.add("Мои заказы и PDF")

        self._build_client_configurator(t_cfg)
        self._build_client_orders(t_ord)

    def _build_client_configurator(self, parent) -> None:
        # Верхняя панель KPI-карточек
        kpi_row = ctk.CTkFrame(parent, fg_color="transparent")
        kpi_row.pack(fill="x", padx=10, pady=(6, 8))
        kpi_row.grid_columnconfigure((0, 1, 2), weight=1)

        c1, self.kpi_cfg_count = make_kpi_card(kpi_row, "Выбрано комплектующих", "0 / 8", C_ACCENT)
        c1.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        c2, self.kpi_cfg_compat = make_kpi_card(kpi_row, "Совместимость платформы", "Проверка...", C_TEAL)
        c2.grid(row=0, column=1, sticky="ew", padx=6)
        c3, self.kpi_cfg_sum = make_kpi_card(kpi_row, "Итоговая стоимость", "0 ₽", "#7C3AED")
        c3.grid(row=0, column=2, sticky="ew", padx=(6, 0))

        body = ctk.CTkFrame(parent, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        left = ctk.CTkScrollableFrame(body, width=510, fg_color="#F8FAFC", corner_radius=10, border_width=1, border_color=C_BORDER)
        left.pack(side="left", fill="both", expand=False, padx=(0, 8), pady=4)

        right = ctk.CTkFrame(body, fg_color=C_CARD, corner_radius=10, border_width=1, border_color=C_BORDER)
        right.pack(side="right", fill="both", expand=True, padx=(8, 0), pady=4)

        ctk.CTkLabel(
            left, text="Подбор комплектующих (8 категорий)",
            font=ctk.CTkFont(size=15, weight="bold"), text_color=C_PRIMARY,
        ).pack(anchor="w", padx=10, pady=(8, 8))

        self.cfg_menus: Dict[str, ctk.CTkOptionMenu] = {}
        self.cfg_comp_map: Dict[str, Dict[str, Optional[Component]]] = {}

        with self.db.get_session() as s:
            categories = s.query(Category).order_by(Category.id_category).all()
            for cat in categories:
                comps = (
                    s.query(Component)
                    .options(joinedload(Component.manufacturer), joinedload(Component.categories))
                    .join(Component.categories)
                    .filter(Category.id_category == cat.id_category, Component.stock_quantity > 0)
                    .order_by(Component.price.asc())
                    .all()
                )
                mapping: Dict[str, Optional[Component]] = {"— Не выбрано —": None}
                for c in comps:
                    label = f"{c.name} ({fmt_rub(c.price)} | ост. {c.stock_quantity})"
                    mapping[label] = c
                self.cfg_comp_map[cat.name] = mapping

                row = ctk.CTkFrame(left, fg_color=C_CARD, corner_radius=8, border_width=1, border_color="#E2E8F0")
                row.pack(fill="x", padx=8, pady=4)
                ctk.CTkLabel(
                    row, text=cat.name, font=ctk.CTkFont(size=12, weight="bold"), text_color=C_PRIMARY,
                ).pack(anchor="w", padx=10, pady=(6, 2))
                values = list(mapping.keys())
                menu = ctk.CTkOptionMenu(
                    row, values=values, width=460, fg_color="#EFF6FF", button_color=C_ACCENT,
                    text_color=C_TEXT, command=lambda _v: self._refresh_configurator_summary(),
                )
                if len(values) > 1:
                    menu.set(values[1])
                menu.pack(fill="x", padx=10, pady=(0, 8))
                self.cfg_menus[cat.name] = menu

        ctk.CTkLabel(
            right, text="Спецификация сборки и проверка совместимости",
            font=ctk.CTkFont(size=15, weight="bold"), text_color=C_PRIMARY,
        ).pack(anchor="w", padx=14, pady=(10, 6))

        self.compat_banner = ctk.CTkFrame(right, corner_radius=8, fg_color="#DCFCE7")
        self.compat_banner.pack(fill="x", padx=14, pady=(0, 10))
        self.compat_label = ctk.CTkLabel(
            self.compat_banner, text="", font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#166534", wraplength=560, justify="left",
        )
        self.compat_label.pack(anchor="w", padx=12, pady=10)

        cols = ("cat", "name", "char", "price")
        self.cfg_tree = ttk.Treeview(right, columns=cols, show="headings", height=10)
        self.cfg_tree.heading("cat", text="Категория")
        self.cfg_tree.heading("name", text="Комплектующее")
        self.cfg_tree.heading("char", text="Характеристики")
        self.cfg_tree.heading("price", text="Цена")
        self.cfg_tree.column("cat", width=125)
        self.cfg_tree.column("name", width=190)
        self.cfg_tree.column("char", width=230)
        self.cfg_tree.column("price", width=95, anchor="e")
        self.cfg_tree.pack(fill="both", expand=True, padx=14, pady=4)

        bottom = ctk.CTkFrame(right, fg_color="#F1F5F9", corner_radius=8)
        bottom.pack(fill="x", padx=14, pady=10)
        self.total_price_lbl = ctk.CTkLabel(
            bottom, text="Итоговая стоимость сборки: 0 ₽",
            font=ctk.CTkFont(size=16, weight="bold"), text_color=C_PRIMARY,
        )
        self.total_price_lbl.pack(side="left", padx=14, pady=12)

        self.btn_place_order = ctk.CTkButton(
            bottom, text="Оформить заказ на сборку", height=40, width=225, corner_radius=8,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=C_TEAL, hover_color=C_TEAL_HOV,
            command=self._place_order,
        )
        self.btn_place_order.pack(side="right", padx=14, pady=10)

        self._refresh_configurator_summary()

    def _get_selected_components(self) -> List[Component]:
        selected = []
        for cat_name, menu in self.cfg_menus.items():
            comp = self.cfg_comp_map[cat_name].get(menu.get())
            if comp is not None:
                selected.append(comp)
        return selected

    def _refresh_configurator_summary(self) -> None:
        for item in self.cfg_tree.get_children():
            self.cfg_tree.delete(item)

        cpu = self.cfg_comp_map.get("Процессор", {}).get(self.cfg_menus["Процессор"].get()) if "Процессор" in self.cfg_menus else None
        mb = self.cfg_comp_map.get("Материнская плата", {}).get(self.cfg_menus["Материнская плата"].get()) if "Материнская плата" in self.cfg_menus else None

        ok_compat, msg_compat = check_cpu_mb_compatibility(cpu, mb)
        if ok_compat:
            self.compat_banner.configure(fg_color="#DCFCE7")
            self.compat_label.configure(text=f"✓ {msg_compat}", text_color="#166534")
            self.kpi_cfg_compat.configure(text="Совместимо", text_color=C_TEAL)
        else:
            self.compat_banner.configure(fg_color="#FEE2E2")
            self.compat_label.configure(text=f"✕ {msg_compat}", text_color="#991B1B")
            self.kpi_cfg_compat.configure(text="Конфликт сокета", text_color="#DC2626")

        total = 0
        cnt = 0
        for cat_name, menu in self.cfg_menus.items():
            comp = self.cfg_comp_map[cat_name].get(menu.get())
            if comp:
                cnt += 1
                total += comp.price
                self.cfg_tree.insert("", "end", values=(cat_name, comp.name, comp.characteristics or "", fmt_rub(comp.price)))

        self.kpi_cfg_count.configure(text=f"{cnt} / {len(self.cfg_menus)}")
        self.kpi_cfg_sum.configure(text=fmt_rub(total))
        self.total_price_lbl.configure(text=f"Итоговая стоимость сборки: {fmt_rub(total)}")
        self.btn_place_order.configure(state="normal" if (ok_compat and total > 0) else "disabled")

    def _place_order(self) -> None:
        selected = self._get_selected_components()
        if not selected:
            messagebox.showwarning("Конфигуратор", "Выберите комплектующие для сборки.")
            return
        cpu = self.cfg_comp_map.get("Процессор", {}).get(self.cfg_menus["Процессор"].get())
        mb = self.cfg_comp_map.get("Материнская плата", {}).get(self.cfg_menus["Материнская плата"].get())
        ok_compat, msg_compat = check_cpu_mb_compatibility(cpu, mb)
        if not ok_compat:
            messagebox.showerror("Несовместимость", msg_compat)
            return

        with self.db.get_session() as s:
            st_new = s.query(OrderStatus).filter(OrderStatus.name == "Принят").first()
            count_orders = s.query(Order).count() + 1
            order_num = f"PC-{date.today().year}-{count_orders:04d}"
            while s.query(Order).filter(Order.order_number == order_num).first():
                count_orders += 1
                order_num = f"PC-{date.today().year}-{count_orders:04d}"

            total = 0
            positions_to_create = []
            for sel in selected:
                db_comp = s.get(Component, sel.id_component)
                if db_comp.stock_quantity < 1:
                    messagebox.showerror("Нет на складе", f"Комплектующее «{db_comp.name}» закончилось на складе.")
                    return
                db_comp.stock_quantity -= 1
                total += db_comp.price
                positions_to_create.append((db_comp.id_component, db_comp.price))

            new_order = Order(
                order_number=order_num,
                date=date.today(),
                amount=total,
                customer_id=self.current_user_id,
                employee_id=None,
                order_status_id=st_new.id_order_status,
                master_comment="Заказ оформлен клиентом через Конфигуратор ПК. Ожидает назначения мастера.",
            )
            s.add(new_order)
            s.flush()
            for cid, price in positions_to_create:
                s.add(OrderPosition(quantity=1, price=price, component_id=cid, order_id=new_order.id_order))
            s.commit()

        messagebox.showinfo(
            "Заказ оформлен",
            f"Заказ № {order_num} успешно создан!\nИтоговая сумма: {fmt_rub(total)}\nСтатус: Принят.",
        )
        self._load_client_orders()
        self.client_tabs.set("Мои заказы и PDF")

    def _build_client_orders(self, parent) -> None:
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(
            top, text="История заказов на сборку ПК",
            font=ctk.CTkFont(size=15, weight="bold"), text_color=C_PRIMARY,
        ).pack(side="left")
        ctk.CTkButton(
            top, text="Скачать заказ-наряд / чек (PDF)", fg_color=C_ACCENT, hover_color=C_ACCENT_HOV,
            command=self._download_client_order_pdf,
        ).pack(side="right", padx=6)
        ctk.CTkButton(top, text="Обновить", width=105, fg_color="#475569", command=self._load_client_orders).pack(side="right", padx=6)

        cols = ("id", "num", "date", "status", "master", "amount", "ready")
        self.client_ord_tree = ttk.Treeview(
            parent, columns=cols, displaycolumns=("num", "date", "status", "master", "amount", "ready"),
            show="headings", height=9,
        )
        for c, h, w in [
            ("id", "ID", 45), ("num", "Номер заказа", 130), ("date", "Дата", 100),
            ("status", "Статус", 125), ("master", "Мастер-сборщик", 220),
            ("amount", "Сумма", 120), ("ready", "Дата готовности", 120),
        ]:
            self.client_ord_tree.heading(c, text=h)
            self.client_ord_tree.column(c, width=w, anchor="e" if c == "amount" else "w")
        self.client_ord_tree.pack(fill="x", padx=12, pady=4)
        self.client_ord_tree.bind("<<TreeviewSelect>>", lambda _e: self._show_client_order_details())

        ctk.CTkLabel(
            parent, text="Состав выбранного заказа и примечание мастера:",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=C_TEXT,
        ).pack(anchor="w", padx=12, pady=(8, 2))
        self.client_ord_detail = ctk.CTkTextbox(
            parent, height=180, font=ctk.CTkFont(family="Consolas", size=12),
            border_width=1, border_color=C_BORDER,
        )
        self.client_ord_detail.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self._load_client_orders()

    def _load_client_orders(self) -> None:
        for i in self.client_ord_tree.get_children():
            self.client_ord_tree.delete(i)
        with self.db.get_session() as s:
            orders = (
                s.query(Order)
                .options(joinedload(Order.status), joinedload(Order.employee))
                .filter(Order.customer_id == self.current_user_id)
                .order_by(Order.id_order.desc())
                .all()
            )
            for o in orders:
                self.client_ord_tree.insert(
                    "", "end",
                    values=(
                        o.id_order, o.order_number, o.date.strftime("%d.%m.%Y"),
                        o.status.name, o.employee.full_name if o.employee else "Не назначен",
                        fmt_rub(o.amount), o.ready_date.strftime("%d.%m.%Y") if o.ready_date else "—",
                    ),
                )
        items = self.client_ord_tree.get_children()
        if items:
            self.client_ord_tree.selection_set(items[0])
            self._show_client_order_details()

    def _show_client_order_details(self) -> None:
        sel = self.client_ord_tree.selection()
        if not sel:
            return
        oid = int(self.client_ord_tree.item(sel[0], "values")[0])
        with self.db.get_session() as s:
            o = (
                s.query(Order)
                .options(
                    joinedload(Order.positions).joinedload(OrderPosition.component).joinedload(Component.categories),
                    joinedload(Order.status),
                    joinedload(Order.employee),
                )
                .get(oid)
            )
            lines = [
                f"Заказ № {o.order_number} | Статус: {o.status.name} | Сумма: {fmt_rub(o.amount)}",
                f"Мастер: {o.employee.full_name if o.employee else 'Не назначен'}",
                f"Примечание мастера: {o.master_comment or '—'}",
                "-" * 78,
            ]
            for pos in o.positions:
                lines.append(f"  • [{pos.component.primary_category_name}] {pos.component.name} — {pos.quantity} шт. × {fmt_rub(pos.price)}")
        self.client_ord_detail.delete("1.0", "end")
        self.client_ord_detail.insert("1.0", "\n".join(lines))

    def _download_client_order_pdf(self) -> None:
        sel = self.client_ord_tree.selection()
        if not sel:
            messagebox.showwarning("PDF", "Выберите заказ из списка.")
            return
        oid = int(self.client_ord_tree.item(sel[0], "values")[0])
        onum = self.client_ord_tree.item(sel[0], "values")[1]
        out_path = EXPORTS_DIR / f"Заказ_наряд_{onum}.pdf"
        with self.db.get_session() as s:
            generate_order_pdf(s, oid, out_path)
        messagebox.showinfo("PDF сформирован (ReportLab)", f"Заказ-наряд сохранён:\n{out_path}")

    # =========================================================================
    # РАБОЧЕЕ МЕСТО МАСТЕРА-СБОРЩИКА (ТЗ п. 5.2.1.2 г.1 – г.4)
    # =========================================================================
    def show_master_workspace(self) -> None:
        self.clear_main()
        wrap = ctk.CTkFrame(self.main_container, fg_color=C_CARD, corner_radius=12, border_width=1, border_color=C_BORDER)
        wrap.pack(fill="both", expand=True, padx=16, pady=12)

        top = ctk.CTkFrame(wrap, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12, 6))
        ctk.CTkLabel(
            top, text="Рабочее место мастера-сборщика — Назначенные заказы",
            font=ctk.CTkFont(size=16, weight="bold"), text_color=C_PRIMARY,
        ).pack(side="left")
        ctk.CTkButton(top, text="Обновить список", width=130, fg_color=C_ACCENT, command=self._load_master_orders).pack(side="right")

        cols = ("id", "num", "date", "customer", "status", "started", "finished", "amount")
        self.master_tree = ttk.Treeview(
            wrap, columns=cols,
            displaycolumns=("num", "date", "customer", "status", "started", "finished", "amount"),
            show="headings", height=8,
        )
        for c, h, w in [
            ("id", "ID", 40), ("num", "Номер", 120), ("date", "Дата", 95),
            ("customer", "Клиент", 210), ("status", "Статус", 115),
            ("started", "Начало сборки", 135), ("finished", "Окончание", 135), ("amount", "Сумма", 110),
        ]:
            self.master_tree.heading(c, text=h)
            self.master_tree.column(c, width=w, anchor="e" if c == "amount" else "w")
        self.master_tree.pack(fill="x", padx=16, pady=4)
        self.master_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_master_select())

        bottom = ctk.CTkFrame(wrap, fg_color="#F8FAFC", corner_radius=10, border_width=1, border_color="#E2E8F0")
        bottom.pack(fill="both", expand=True, padx=16, pady=10)

        left_b = ctk.CTkFrame(bottom, fg_color="transparent")
        left_b.pack(side="left", fill="both", expand=True, padx=12, pady=10)
        ctk.CTkLabel(left_b, text="Состав комплектующих заказа:", font=ctk.CTkFont(weight="bold"), text_color=C_PRIMARY).pack(anchor="w")
        self.master_spec_box = ctk.CTkTextbox(left_b, font=ctk.CTkFont(family="Consolas", size=12), border_width=1, border_color=C_BORDER)
        self.master_spec_box.pack(fill="both", expand=True, pady=(4, 0))

        right_b = ctk.CTkFrame(bottom, width=450, fg_color=C_CARD, corner_radius=10, border_width=1, border_color=C_BORDER)
        right_b.pack(side="right", fill="y", padx=12, pady=10)
        right_b.pack_propagate(False)

        ctk.CTkLabel(right_b, text="Управление сборкой заказа", font=ctk.CTkFont(size=14, weight="bold"), text_color=C_PRIMARY).pack(anchor="w", padx=14, pady=(12, 8))

        with self.db.get_session() as s:
            self.all_statuses = [st.name for st in s.query(OrderStatus).order_by(OrderStatus.id_order_status).all()]

        row_st = ctk.CTkFrame(right_b, fg_color="transparent")
        row_st.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(row_st, text="Статус заказа:").pack(side="left")
        self.cb_master_status = ctk.CTkOptionMenu(row_st, values=self.all_statuses, width=220)
        self.cb_master_status.pack(side="right")

        row_t = ctk.CTkFrame(right_b, fg_color="transparent")
        row_t.pack(fill="x", padx=14, pady=8)
        ctk.CTkButton(
            row_t, text="▶ Начать сборку", width=195, fg_color=C_ACCENT, hover_color=C_ACCENT_HOV,
            command=self._master_mark_start,
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            row_t, text="✓ Завершить сборку", width=195, fg_color=C_TEAL, hover_color=C_TEAL_HOV,
            command=self._master_mark_finish,
        ).pack(side="right")

        self.master_time_lbl = ctk.CTkLabel(right_b, text="Начало: — | Окончание: —", text_color=C_MUTED, font=ctk.CTkFont(size=12))
        self.master_time_lbl.pack(anchor="w", padx=14, pady=2)

        ctk.CTkLabel(right_b, text="Комментарий / примечание мастера:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=14, pady=(8, 2))
        self.master_comment_box = ctk.CTkTextbox(right_b, height=90, border_width=1, border_color=C_BORDER)
        self.master_comment_box.pack(fill="x", padx=14, pady=(0, 10))

        act = ctk.CTkFrame(right_b, fg_color="transparent")
        act.pack(fill="x", padx=14, pady=4)
        ctk.CTkButton(act, text="Сохранить изменения", width=205, fg_color=C_PRIMARY, command=self._master_save_changes).pack(side="left")
        ctk.CTkButton(act, text="Заказ-наряд (PDF)", width=175, fg_color="#475569", command=self._master_pdf).pack(side="right")

        self._load_master_orders()

    def _load_master_orders(self) -> None:
        for i in self.master_tree.get_children():
            self.master_tree.delete(i)
        with self.db.get_session() as s:
            orders = (
                s.query(Order)
                .options(joinedload(Order.customer), joinedload(Order.status))
                .filter(Order.employee_id == self.current_user_id)
                .order_by(Order.id_order.desc())
                .all()
            )
            for o in orders:
                self.master_tree.insert(
                    "", "end",
                    values=(
                        o.id_order, o.order_number, o.date.strftime("%d.%m.%Y"),
                        o.customer.full_name, o.status.name,
                        o.started_at.strftime("%d.%m.%Y %H:%M") if o.started_at else "—",
                        o.finished_at.strftime("%d.%m.%Y %H:%M") if o.finished_at else "—",
                        fmt_rub(o.amount),
                    ),
                )
        items = self.master_tree.get_children()
        if items:
            self.master_tree.selection_set(items[0])
            self._on_master_select()

    def _selected_master_order_id(self) -> Optional[int]:
        sel = self.master_tree.selection()
        if not sel:
            return None
        return int(self.master_tree.item(sel[0], "values")[0])

    def _on_master_select(self) -> None:
        oid = self._selected_master_order_id()
        if not oid:
            return
        with self.db.get_session() as s:
            o = (
                s.query(Order)
                .options(
                    joinedload(Order.status),
                    joinedload(Order.customer),
                    joinedload(Order.positions).joinedload(OrderPosition.component).joinedload(Component.categories),
                )
                .get(oid)
            )
            self.cb_master_status.set(o.status.name)
            st_s = o.started_at.strftime("%d.%m.%Y %H:%M") if o.started_at else "—"
            fn_s = o.finished_at.strftime("%d.%m.%Y %H:%M") if o.finished_at else "—"
            self.master_time_lbl.configure(text=f"Начало: {st_s}  |  Окончание: {fn_s}")
            self.master_comment_box.delete("1.0", "end")
            self.master_comment_box.insert("1.0", o.master_comment or "")

            lines = [f"Заказ № {o.order_number} | Клиент: {o.customer.full_name} ({o.customer.phone})", "-" * 64]
            for pos in o.positions:
                lines.append(f"• [{pos.component.primary_category_name}] {pos.component.name} ({pos.component.article}) — {pos.quantity} шт.")
            self.master_spec_box.delete("1.0", "end")
            self.master_spec_box.insert("1.0", "\n".join(lines))

    def _master_mark_start(self) -> None:
        oid = self._selected_master_order_id()
        if not oid:
            return
        with self.db.get_session() as s:
            o = s.get(Order, oid)
            o.started_at = datetime.now()
            st = s.query(OrderStatus).filter(OrderStatus.name == "В сборке").first()
            if st:
                o.order_status_id = st.id_order_status
            s.commit()
        self._load_master_orders()
        messagebox.showinfo("Время начала", "Зафиксировано фактическое время начала сборки, статус изменён на «В сборке».")

    def _master_mark_finish(self) -> None:
        oid = self._selected_master_order_id()
        if not oid:
            return
        with self.db.get_session() as s:
            o = s.get(Order, oid)
            o.finished_at = datetime.now()
            o.ready_date = date.today()
            st = s.query(OrderStatus).filter(OrderStatus.name == "Готов").first()
            if st:
                o.order_status_id = st.id_order_status
            s.commit()
        self._load_master_orders()
        messagebox.showinfo("Сборка завершена", "Зафиксировано время окончания сборки, статус изменён на «Готов».")

    def _master_save_changes(self) -> None:
        oid = self._selected_master_order_id()
        if not oid:
            return
        st_name = self.cb_master_status.get()
        comment = self.master_comment_box.get("1.0", "end").strip()
        with self.db.get_session() as s:
            o = s.get(Order, oid)
            st = s.query(OrderStatus).filter(OrderStatus.name == st_name).first()
            if st:
                o.order_status_id = st.id_order_status
            if st_name in ("Готов", "Выдан") and not o.ready_date:
                o.ready_date = date.today()
            o.master_comment = comment
            s.commit()
        self._load_master_orders()
        messagebox.showinfo("Сохранено", "Статус и комментарий к заказу обновлены.")

    def _master_pdf(self) -> None:
        oid = self._selected_master_order_id()
        if not oid:
            return
        with self.db.get_session() as s:
            o = s.get(Order, oid)
            out_path = EXPORTS_DIR / f"Заказ_наряд_{o.order_number}.pdf"
            generate_order_pdf(s, oid, out_path)
        messagebox.showinfo("PDF сформирован", f"Заказ-наряд сохранён:\n{out_path}")

    # =========================================================================
    # РАБОЧЕЕ МЕСТО АДМИНИСТРАТОРА (ТЗ п. 5.2.1.2 в.1 – в.3)
    # =========================================================================
    def show_admin_workspace(self) -> None:
        self.clear_main()
        # Панель KPI Администратора
        kpi_row = ctk.CTkFrame(self.main_container, fg_color="transparent")
        kpi_row.pack(fill="x", padx=16, pady=(10, 0))
        kpi_row.grid_columnconfigure((0, 1, 2, 3), weight=1)

        with self.db.get_session() as s:
            comp_cnt = s.query(Component).count()
            ord_cnt = s.query(Order).count()
            emp_cnt = s.query(Employee).count()
            rev_sum = sum(o.amount for o in s.query(Order).all())

        make_kpi_card(kpi_row, "Позиций в каталоге", str(comp_cnt), C_ACCENT)[0].grid(row=0, column=0, sticky="ew", padx=(0, 6))
        make_kpi_card(kpi_row, "Всего заказов", str(ord_cnt), "#D97706")[0].grid(row=0, column=1, sticky="ew", padx=6)
        make_kpi_card(kpi_row, "Сотрудников", str(emp_cnt), C_TEAL)[0].grid(row=0, column=2, sticky="ew", padx=6)
        make_kpi_card(kpi_row, "Сумма заказов", fmt_rub(rev_sum), "#7C3AED")[0].grid(row=0, column=3, sticky="ew", padx=(6, 0))

        self.admin_tabs = ctk.CTkTabview(self.main_container, fg_color=C_CARD, corner_radius=12)
        self.admin_tabs.pack(fill="both", expand=True, padx=16, pady=(8, 12))

        t_cat = self.admin_tabs.add("Каталог комплектующих")
        t_ord = self.admin_tabs.add("Заказы и назначение мастеров")
        t_emp = self.admin_tabs.add("Сотрудники и справочники")
        t_rep = self.admin_tabs.add("Аналитические отчёты (PDF)")

        self._build_admin_catalog(t_cat)
        self._build_admin_orders(t_ord)
        self._build_admin_staff(t_emp)
        self._build_admin_reports(t_rep)

    def _build_admin_catalog(self, parent) -> None:
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.pack(fill="x", padx=10, pady=8)

        self.e_cat_search = ctk.CTkEntry(bar, width=260, placeholder_text="Поиск по названию / артикулу...")
        self.e_cat_search.pack(side="left", padx=(0, 8))
        self.e_cat_search.bind("<KeyRelease>", lambda _e: self._load_admin_catalog())

        with self.db.get_session() as s:
            cat_names = ["Все категории"] + [c.name for c in s.query(Category).order_by(Category.id_category).all()]
        self.cb_cat_filter = ctk.CTkOptionMenu(bar, values=cat_names, width=185, command=lambda _v: self._load_admin_catalog())
        self.cb_cat_filter.pack(side="left", padx=4)

        ctk.CTkButton(bar, text="+ Добавить", width=110, fg_color=C_TEAL, hover_color=C_TEAL_HOV, command=self._admin_add_comp).pack(side="right", padx=4)
        ctk.CTkButton(bar, text="Редактировать", width=120, fg_color=C_PRIMARY, command=self._admin_edit_comp).pack(side="right", padx=4)
        ctk.CTkButton(bar, text="+5 на склад", width=105, fg_color=C_ACCENT, command=self._admin_restock_comp).pack(side="right", padx=4)
        ctk.CTkButton(bar, text="Удалить", width=90, fg_color="#DC2626", hover_color="#B91C1C", command=self._admin_del_comp).pack(side="right", padx=4)

        cols = ("id", "art", "cat", "mfr", "name", "price", "qty", "char")
        self.adm_cat_tree = ttk.Treeview(
            parent, columns=cols,
            displaycolumns=("art", "cat", "mfr", "name", "price", "qty", "char"),
            show="headings",
        )
        for c, h, w in [
            ("id", "ID", 40), ("art", "Артикул", 115), ("cat", "Категория", 125),
            ("mfr", "Производитель", 105), ("name", "Наименование", 230),
            ("price", "Цена", 95), ("qty", "Остаток", 70), ("char", "Характеристики", 310),
        ]:
            self.adm_cat_tree.heading(c, text=h)
            self.adm_cat_tree.column(c, width=w, anchor="e" if c in ("price", "qty") else "w")
        self.adm_cat_tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._load_admin_catalog()

    def _load_admin_catalog(self) -> None:
        for i in self.adm_cat_tree.get_children():
            self.adm_cat_tree.delete(i)
        q = self.e_cat_search.get().strip().lower()
        cf = self.cb_cat_filter.get()
        with self.db.get_session() as s:
            comps = (
                s.query(Component)
                .options(joinedload(Component.manufacturer), joinedload(Component.categories))
                .order_by(Component.id_component)
                .all()
            )
            for c in comps:
                if cf != "Все категории" and c.primary_category_name != cf:
                    continue
                if q and q not in c.name.lower() and q not in c.article.lower():
                    continue
                self.adm_cat_tree.insert(
                    "", "end",
                    values=(c.id_component, c.article, c.primary_category_name, c.manufacturer.name,
                            c.name, fmt_rub(c.price), c.stock_quantity, c.characteristics or ""),
                )

    def _admin_add_comp(self) -> None:
        ComponentEditDialog(self, None, self._load_admin_catalog)

    def _admin_edit_comp(self) -> None:
        sel = self.adm_cat_tree.selection()
        if not sel:
            messagebox.showwarning("Каталог", "Выберите комплектующее для редактирования.")
            return
        cid = int(self.adm_cat_tree.item(sel[0], "values")[0])
        ComponentEditDialog(self, cid, self._load_admin_catalog)

    def _admin_restock_comp(self) -> None:
        sel = self.adm_cat_tree.selection()
        if not sel:
            return
        cid = int(self.adm_cat_tree.item(sel[0], "values")[0])
        with self.db.get_session() as s:
            c = s.get(Component, cid)
            c.stock_quantity += 5
            s.commit()
        self._load_admin_catalog()

    def _admin_del_comp(self) -> None:
        sel = self.adm_cat_tree.selection()
        if not sel:
            return
        cid = int(self.adm_cat_tree.item(sel[0], "values")[0])
        with self.db.get_session() as s:
            if s.query(OrderPosition).filter(OrderPosition.component_id == cid).count() > 0:
                messagebox.showerror("Удаление невозможно", "Комплектующее используется в существующих заказах (FK RESTRICT).")
                return
            c = s.get(Component, cid)
            s.delete(c)
            s.commit()
        self._load_admin_catalog()

    def _build_admin_orders(self, parent) -> None:
        bar = ctk.CTkFrame(parent, fg_color="#F8FAFC", corner_radius=8, border_width=1, border_color="#E2E8F0")
        bar.pack(fill="x", padx=10, pady=8)

        with self.db.get_session() as s:
            masters = (
                s.query(Employee)
                .join(RoleEmployee)
                .filter(RoleEmployee.name == "Мастер-сборщик")
                .all()
            )
            self.adm_master_map = {"Не назначен": None}
            for m in masters:
                self.adm_master_map[f"{m.full_name} ({m.specialization})"] = m.id_employee
            statuses = [st.name for st in s.query(OrderStatus).order_by(OrderStatus.id_order_status).all()]

        ctk.CTkLabel(bar, text="Назначить мастера:").pack(side="left", padx=(10, 4), pady=8)
        self.cb_adm_master = ctk.CTkOptionMenu(bar, values=list(self.adm_master_map.keys()), width=310)
        self.cb_adm_master.pack(side="left", padx=4)

        ctk.CTkLabel(bar, text="Статус:").pack(side="left", padx=(12, 4))
        self.cb_adm_status = ctk.CTkOptionMenu(bar, values=statuses, width=140)
        self.cb_adm_status.pack(side="left", padx=4)

        ctk.CTkButton(
            bar, text="Применить к заказу", fg_color=C_TEAL, hover_color=C_TEAL_HOV,
            command=self._admin_assign_master,
        ).pack(side="left", padx=10)
        ctk.CTkButton(bar, text="Заказ-наряд (PDF)", width=145, fg_color=C_ACCENT, command=self._admin_order_pdf).pack(side="right", padx=10)

        cols = ("id", "num", "date", "customer", "master", "status", "amount", "comment")
        self.adm_ord_tree = ttk.Treeview(
            parent, columns=cols,
            displaycolumns=("num", "date", "customer", "master", "status", "amount", "comment"),
            show="headings",
        )
        for c, h, w in [
            ("id", "ID", 40), ("num", "Номер", 115), ("date", "Дата", 90),
            ("customer", "Клиент", 185), ("master", "Мастер-сборщик", 190),
            ("status", "Статус", 110), ("amount", "Сумма", 105), ("comment", "Примечание", 270),
        ]:
            self.adm_ord_tree.heading(c, text=h)
            self.adm_ord_tree.column(c, width=w, anchor="e" if c == "amount" else "w")
        self.adm_ord_tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._load_admin_orders()

    def _load_admin_orders(self) -> None:
        for i in self.adm_ord_tree.get_children():
            self.adm_ord_tree.delete(i)
        with self.db.get_session() as s:
            orders = (
                s.query(Order)
                .options(joinedload(Order.customer), joinedload(Order.employee), joinedload(Order.status))
                .order_by(Order.id_order.desc())
                .all()
            )
            for o in orders:
                self.adm_ord_tree.insert(
                    "", "end",
                    values=(
                        o.id_order, o.order_number, o.date.strftime("%d.%m.%Y"),
                        o.customer.full_name, o.employee.full_name if o.employee else "Не назначен",
                        o.status.name, fmt_rub(o.amount), o.master_comment or "",
                    ),
                )

    def _admin_assign_master(self) -> None:
        sel = self.adm_ord_tree.selection()
        if not sel:
            messagebox.showwarning("Заказы", "Выберите заказ из таблицы.")
            return
        oid = int(self.adm_ord_tree.item(sel[0], "values")[0])
        emp_id = self.adm_master_map.get(self.cb_adm_master.get())
        st_name = self.cb_adm_status.get()
        with self.db.get_session() as s:
            o = s.get(Order, oid)
            o.employee_id = emp_id
            st = s.query(OrderStatus).filter(OrderStatus.name == st_name).first()
            if st:
                o.order_status_id = st.id_order_status
            s.commit()
        self._load_admin_orders()
        messagebox.showinfo("Назначение сохранено", "Мастер-сборщик и статус заказа успешно обновлены.")

    def _admin_order_pdf(self) -> None:
        sel = self.adm_ord_tree.selection()
        if not sel:
            return
        oid = int(self.adm_ord_tree.item(sel[0], "values")[0])
        onum = self.adm_ord_tree.item(sel[0], "values")[1]
        out_path = EXPORTS_DIR / f"Заказ_наряд_{onum}.pdf"
        with self.db.get_session() as s:
            generate_order_pdf(s, oid, out_path)
        messagebox.showinfo("PDF сформирован", f"Заказ-наряд сохранён:\n{out_path}")

    def _build_admin_staff(self, parent) -> None:
        left = ctk.CTkFrame(parent, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=10, pady=8)

        ctk.CTkLabel(left, text="Сотрудники (Администраторы и Мастера-сборщики)", font=ctk.CTkFont(size=14, weight="bold"), text_color=C_PRIMARY).pack(anchor="w", pady=(0, 6))
        cols = ("id", "fio", "role", "spec", "phone", "email")
        self.adm_emp_tree = ttk.Treeview(
            left, columns=cols,
            displaycolumns=("fio", "role", "spec", "phone", "email"),
            show="headings", height=10,
        )
        for c, h, w in [
            ("id", "ID", 35), ("fio", "ФИО", 200), ("role", "Роль", 125),
            ("spec", "Специализация", 200), ("phone", "Телефон", 120), ("email", "Email", 150),
        ]:
            self.adm_emp_tree.heading(c, text=h)
            self.adm_emp_tree.column(c, width=w)
        self.adm_emp_tree.pack(fill="both", expand=True)

        right = ctk.CTkFrame(parent, width=335, fg_color="#F8FAFC", corner_radius=10, border_width=1, border_color="#E2E8F0")
        right.pack(side="right", fill="y", padx=10, pady=8)
        right.pack_propagate(False)

        ctk.CTkLabel(right, text="Регистрация мастера-сборщика", font=ctk.CTkFont(size=14, weight="bold"), text_color=C_PRIMARY).pack(anchor="w", padx=14, pady=(12, 8))
        self.emp_fields: Dict[str, ctk.CTkEntry] = {}
        for lbl, key, ph in [
            ("Фамилия*:", "ln", "Смирнов"), ("Имя*:", "fn", "Олег"), ("Отчество:", "mn", "Игоревич"),
            ("Специализация:", "spec", "Игровые сборки"), ("Телефон*:", "phone", "+7-913-805-50-05"),
            ("Email*:", "email", "master4@pcbuilder.ru"), ("Пароль*:", "pwd", "master123"),
        ]:
            ctk.CTkLabel(right, text=lbl, anchor="w").pack(fill="x", padx=14)
            e = ctk.CTkEntry(right, placeholder_text=ph, show="*" if key == "pwd" else "")
            e.pack(fill="x", padx=14, pady=(0, 5))
            self.emp_fields[key] = e

        ctk.CTkButton(right, text="Зарегистрировать мастера", fg_color=C_TEAL, hover_color=C_TEAL_HOV, command=self._admin_add_master).pack(fill="x", padx=14, pady=10)
        self._load_admin_staff()

    def _load_admin_staff(self) -> None:
        for i in self.adm_emp_tree.get_children():
            self.adm_emp_tree.delete(i)
        with self.db.get_session() as s:
            emps = s.query(Employee).options(joinedload(Employee.role)).order_by(Employee.id_employee).all()
            for e in emps:
                self.adm_emp_tree.insert("", "end", values=(e.id_employee, e.full_name, e.role.name, e.specialization or "", e.phone, e.email))

    def _admin_add_master(self) -> None:
        ln = self.emp_fields["ln"].get().strip()
        fn = self.emp_fields["fn"].get().strip()
        mn = self.emp_fields["mn"].get().strip()
        spec = self.emp_fields["spec"].get().strip()
        phone = self.emp_fields["phone"].get().strip()
        email = self.emp_fields["email"].get().strip().lower()
        pwd = self.emp_fields["pwd"].get()
        if not (ln and fn and phone and email and pwd):
            messagebox.showwarning("Регистрация", "Заполните обязательные поля (*).")
            return
        with self.db.get_session() as s:
            if s.query(Employee).filter(func.lower(Employee.email) == email).first():
                messagebox.showerror("Ошибка", "Сотрудник с таким Email уже существует.")
                return
            role_m = s.query(RoleEmployee).filter(RoleEmployee.name == "Мастер-сборщик").first()
            emp = Employee(
                last_name=ln, first_name=fn, middle_name=mn or None,
                specialization=spec or "Сборка ПК", phone=phone, email=email,
                password=hash_password(pwd), role_id=role_m.id_role,
            )
            s.add(emp)
            s.commit()
        for e in self.emp_fields.values():
            e.delete(0, "end")
        self._load_admin_staff()
        messagebox.showinfo("Успех", f"Мастер-сборщик {ln} {fn} добавлен в систему.")

    def _build_admin_reports(self, parent) -> None:
        top = ctk.CTkFrame(parent, fg_color="#F8FAFC", corner_radius=8, border_width=1, border_color="#E2E8F0")
        top.pack(fill="x", padx=10, pady=8)

        with self.db.get_session() as s:
            rtypes = s.query(ReportType).order_by(ReportType.id_report_type).all()
            self.rep_type_map = {r.name: r.id_report_type for r in rtypes}

        ctk.CTkLabel(top, text="Тип отчёта:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(12, 6), pady=10)
        self.cb_rep_type = ctk.CTkOptionMenu(top, values=list(self.rep_type_map.keys()), width=320, command=lambda _v: self._refresh_report_preview())
        self.cb_rep_type.pack(side="left", padx=6)
        ctk.CTkButton(
            top, text="Сформировать PDF-отчёт (ReportLab)", fg_color=C_PRIMARY, hover_color=C_ACCENT_HOV,
            command=self._generate_admin_report_pdf,
        ).pack(side="right", padx=12)

        self.rep_preview_box = ctk.CTkTextbox(parent, height=195, font=ctk.CTkFont(family="Consolas", size=12), border_width=1, border_color=C_BORDER)
        self.rep_preview_box.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(parent, text="Журнал сформированных отчётов (таблица report):", font=ctk.CTkFont(size=13, weight="bold"), text_color=C_PRIMARY).pack(anchor="w", padx=10, pady=(6, 2))
        cols = ("id", "type", "date", "emp")
        self.adm_rep_tree = ttk.Treeview(
            parent, columns=cols,
            displaycolumns=("type", "date", "emp"),
            show="headings", height=7,
        )
        for c, h, w in [("id", "ID", 50), ("type", "Тип отчёта", 320), ("date", "Дата создания", 130), ("emp", "Сформировал", 280)]:
            self.adm_rep_tree.heading(c, text=h)
            self.adm_rep_tree.column(c, width=w)
        self.adm_rep_tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self._refresh_report_preview()
        self._load_report_log()

    def _refresh_report_preview(self) -> None:
        rname = self.cb_rep_type.get()
        lines = [f"=== {rname.upper()} (предпросмотр данных БД) ===", ""]
        with self.db.get_session() as s:
            if "продаж" in rname.lower():
                orders = s.query(Order).all()
                total = sum(o.amount for o in orders)
                lines.append(f"Всего заказов: {len(orders)} | Общая сумма: {fmt_rub(total)} | Средний чек: {fmt_rub(int(total/len(orders)) if orders else 0)}")
                lines.append("-" * 76)
                for st in s.query(OrderStatus).order_by(OrderStatus.id_order_status).all():
                    so = [o for o in orders if o.order_status_id == st.id_order_status]
                    lines.append(f"  {st.name:<18} | Заказов: {len(so):<4} | Сумма: {fmt_rub(sum(o.amount for o in so))}")
            elif "конфигурац" in rname.lower():
                agg = (
                    s.query(Component.article, Component.name, func.sum(OrderPosition.quantity), func.sum(OrderPosition.quantity * OrderPosition.price))
                    .join(OrderPosition, OrderPosition.component_id == Component.id_component)
                    .group_by(Component.id_component, Component.article, Component.name)
                    .order_by(func.sum(OrderPosition.quantity).desc())
                    .limit(10)
                    .all()
                )
                for art, name, qty, sales in agg:
                    lines.append(f"  {art:<16} | {name:<34} | {int(qty):>2} шт. | {fmt_rub(int(sales))}")
            else:
                masters = s.query(Employee).join(RoleEmployee).filter(RoleEmployee.name == "Мастер-сборщик").all()
                for m in masters:
                    mo = s.query(Order).filter(Order.employee_id == m.id_employee).all()
                    lines.append(f"  {m.full_name:<30} | Заказов: {len(mo):<3} | Сумма: {fmt_rub(sum(o.amount for o in mo))}")

        self.rep_preview_box.delete("1.0", "end")
        self.rep_preview_box.insert("1.0", "\n".join(lines))

    def _load_report_log(self) -> None:
        for i in self.adm_rep_tree.get_children():
            self.adm_rep_tree.delete(i)
        with self.db.get_session() as s:
            reps = (
                s.query(Report)
                .options(joinedload(Report.report_type), joinedload(Report.employee))
                .order_by(Report.id_report.desc())
                .all()
            )
            for r in reps:
                self.adm_rep_tree.insert("", "end", values=(r.id_report, r.report_type.name, r.creation_date.strftime("%d.%m.%Y"), r.employee.full_name))

    def _generate_admin_report_pdf(self) -> None:
        rname = self.cb_rep_type.get()
        rt_id = self.rep_type_map[rname]
        safe_name = rname.replace(" ", "_")
        out_path = EXPORTS_DIR / f"{safe_name}_{date.today().strftime('%Y%m%d')}.pdf"
        with self.db.get_session() as s:
            emp = s.query(Employee).options(joinedload(Employee.role)).get(self.current_user_id)
            generate_report_pdf(s, rt_id, emp, out_path)
        self._load_report_log()
        messagebox.showinfo("Отчёт сформирован (ReportLab)", f"PDF-отчёт сохранён и зарегистрирован в БД:\n{out_path}")


if __name__ == "__main__":
    app = PCBuilderApp()
    app.mainloop()
