"""Idempotent seed: two users (one per role) plus a little demo data.

Run inside the container:  python -m app.seed
Credentials come from env with dev-only fallbacks; never use these in prod.
"""

import asyncio
import os
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models import Material, Supplier, User, UserRole

_SEED_USERS = [
    {
        "email": os.getenv("SEED_REQUESTER_EMAIL", "requester@example.com"),
        "password": os.getenv("SEED_REQUESTER_PASSWORD", "password123"),
        "full_name": "Иван Заказчиков",
        "role": UserRole.requester,
    },
    {
        "email": os.getenv("SEED_APPROVER_EMAIL", "approver@example.com"),
        "password": os.getenv("SEED_APPROVER_PASSWORD", "password123"),
        "full_name": "Пётр Снабженцев",
        "role": UserRole.approver,
    },
]

_SEED_MATERIALS = [
    ("Цемент М500", "мешок", "Вяжущие", Decimal("450.00")),
    ("Арматура А500С 12мм", "т", "Металлопрокат", Decimal("62000.00")),
    ("Кирпич керамический", "шт", "Кладочные", Decimal("18.50")),
    ("Песок строительный", "м³", "Инертные", Decimal("900.00")),
]

_SEED_SUPPLIERS = [
    ("ООО СтройБаза", "7701234567", "Сидоров С.С.", "+7 495 111-22-33", "sales@stroybaza.ru"),
    ("ООО МеталлТорг", "7809876543", "Кузнецов К.К.", "+7 812 444-55-66", "info@metalltorg.ru"),
]


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        for data in _SEED_USERS:
            exists = await db.scalar(select(User).where(User.email == data["email"]))
            if exists is None:
                db.add(
                    User(
                        email=data["email"],
                        full_name=data["full_name"],
                        role=data["role"],
                        hashed_password=hash_password(data["password"]),
                    )
                )

        for name, unit, category, price in _SEED_MATERIALS:
            exists = await db.scalar(select(Material).where(Material.name == name))
            if exists is None:
                db.add(Material(name=name, unit=unit, category=category, base_price=price))

        for name, inn, contact, phone, email in _SEED_SUPPLIERS:
            exists = await db.scalar(select(Supplier).where(Supplier.inn == inn))
            if exists is None:
                db.add(
                    Supplier(
                        name=name, inn=inn, contact_person=contact, phone=phone, email=email
                    )
                )

        await db.commit()
    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(seed())
