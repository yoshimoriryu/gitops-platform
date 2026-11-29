import asyncio
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.db.session import CONNECT_ARGS
from app.models.rate_catalog import Multiplier, RateCatalog
from app.models.user import User

DEFAULT_RATES = [
    ("Backend Engineer",  "junior", 150_000),
    ("Backend Engineer",  "mid",    250_000),
    ("Backend Engineer",  "senior", 400_000),
    ("Backend Engineer",  "lead",   550_000),
    ("Frontend Engineer", "junior", 140_000),
    ("Frontend Engineer", "mid",    240_000),
    ("Frontend Engineer", "senior", 380_000),
    ("Frontend Engineer", "lead",   530_000),
    ("iOS Engineer",      "junior", 160_000),
    ("iOS Engineer",      "mid",    260_000),
    ("iOS Engineer",      "senior", 420_000),
    ("iOS Engineer",      "lead",   570_000),
    ("Android Engineer",  "junior", 155_000),
    ("Android Engineer",  "mid",    255_000),
    ("Android Engineer",  "senior", 410_000),
    ("Android Engineer",  "lead",   560_000),
    ("QA Engineer",       "junior", 120_000),
    ("QA Engineer",       "mid",    200_000),
    ("QA Engineer",       "senior", 320_000),
    ("QA Engineer",       "lead",   450_000),
    ("Project Manager",   "junior", 130_000),
    ("Project Manager",   "mid",    220_000),
    ("Project Manager",   "senior", 360_000),
    ("Project Manager",   "lead",   500_000),
    ("UI/UX Designer",    "junior", 125_000),
    ("UI/UX Designer",    "mid",    210_000),
    ("UI/UX Designer",    "senior", 340_000),
    ("UI/UX Designer",    "lead",   480_000),
    ("DevOps Engineer",   "junior", 160_000),
    ("DevOps Engineer",   "mid",    270_000),
    ("DevOps Engineer",   "senior", 430_000),
    ("DevOps Engineer",   "lead",   580_000),
]

DEFAULT_MULTIPLIERS = [
    ("Rush Delivery",             0.20,  "Additional 20% for rush timelines"),
    ("Government Client",         0.15,  "Additional 15% compliance overhead"),
    ("Warranty Support (3mo)",    0.10,  "Post-delivery support for 3 months"),
    ("Discount (Early Partner)", -0.10,  "10% discount for early partners"),
]


def _upsert_user(user: User | None, email: str, name: str, role: str, db: AsyncSession) -> None:
    if not user:
        db.add(User(email=email, name=name, role=role))
        print(f"Created {role}: {email}")
    else:
        changed = []
        if user.role != role:
            user.role = role
            changed.append("role")
        if user.name != name:
            user.name = name
            changed.append("name")
        if changed:
            print(f"Updated {email}: {', '.join(changed)}")
        else:
            print(f"Already up to date: {email}")


async def seed():
    engine = create_async_engine(settings.DATABASE_URL, connect_args=CONNECT_ARGS)

    # Schema is owned by Alembic (`alembic upgrade head` runs before seeding in
    # the deploy pipeline). Do NOT create_all here — it would drift from the
    # migration-managed schema.

    Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with Session() as db:
        # Warn if the same email is bootstrapped under multiple roles —
        # the data model only allows one role per user, so admin wins (admin
        # block runs last so it overwrites any earlier role assignment).
        bootstraps = [
            ("pm", settings.BOOTSTRAP_PM_EMAIL),
            ("approver", settings.BOOTSTRAP_APPROVER_EMAIL),
            ("admin", settings.BOOTSTRAP_ADMIN_EMAIL),
        ]
        seen: dict[str, str] = {}
        for role, email in bootstraps:
            if not email:
                continue
            if email in seen:
                print(
                    f"WARNING: {email} is bootstrapped as both {seen[email]} and {role}; "
                    f"admin wins on collision (a user has exactly one role)"
                )
            seen[email] = role

        # Seed order: pm → approver → admin. Admin runs last so it wins on
        # email collision (matches _ensure_bootstrap_admin in app/main.py).
        if settings.BOOTSTRAP_PM_EMAIL:
            r = await db.execute(select(User).where(User.email == settings.BOOTSTRAP_PM_EMAIL))
            _upsert_user(r.scalar_one_or_none(), settings.BOOTSTRAP_PM_EMAIL, settings.BOOTSTRAP_PM_NAME, "pm", db)

        if settings.BOOTSTRAP_APPROVER_EMAIL:
            r = await db.execute(select(User).where(User.email == settings.BOOTSTRAP_APPROVER_EMAIL))
            _upsert_user(r.scalar_one_or_none(), settings.BOOTSTRAP_APPROVER_EMAIL, settings.BOOTSTRAP_APPROVER_NAME, "approver", db)

        if settings.BOOTSTRAP_ADMIN_EMAIL:
            r = await db.execute(select(User).where(User.email == settings.BOOTSTRAP_ADMIN_EMAIL))
            _upsert_user(r.scalar_one_or_none(), settings.BOOTSTRAP_ADMIN_EMAIL, settings.BOOTSTRAP_ADMIN_NAME, "admin", db)

        existing_rates = (await db.execute(select(RateCatalog))).scalars().all()
        if not existing_rates:
            for role_name, seniority, rate in DEFAULT_RATES:
                db.add(RateCatalog(role_name=role_name, seniority=seniority, rate_idr=rate))
            print(f"Seeded {len(DEFAULT_RATES)} rate catalog entries")
        else:
            print(f"Rate catalog already seeded ({len(existing_rates)} entries), skipping")

        existing_mults = (await db.execute(select(Multiplier))).scalars().all()
        if not existing_mults:
            for name, factor, description in DEFAULT_MULTIPLIERS:
                db.add(Multiplier(name=name, factor=factor, description=description))
            print(f"Seeded {len(DEFAULT_MULTIPLIERS)} multipliers")
        else:
            print(f"Multipliers already seeded ({len(existing_mults)} entries), skipping")

        await db.commit()

    await engine.dispose()
    print("Seeding complete.")


if __name__ == "__main__":
    asyncio.run(seed())
