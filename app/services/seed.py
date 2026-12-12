"""Idempotent demo account seeding for local testing.

NOTE: These credentials are strictly for local development and demo testing.
Never use demo credentials in production.
"""

from app.extensions import db
from app.models import User, utcnow

DEMO_ACCOUNTS = (
    {
        "email": "tech.coordinator@clubflow.demo",
        "username": "tech_coordinator",
        "password": "TechCoord@123",
        "name": "Tech Club Coordinator",
        "role": "Coordinator",
        "club": "Tech Innovators Club",
    },
    {
        "email": "tech.subcoordinator@clubflow.demo",
        "username": "tech_subcoordinator",
        "password": "TechSub@123",
        "name": "Tech Club Sub-Coordinator",
        "role": "Sub-Coordinator",
        "club": "Tech Innovators Club",
    },
    {
        "email": "tech.faculty@clubflow.demo",
        "username": "tech_faculty",
        "password": "TechFaculty@123",
        "name": "Tech Club Faculty",
        "role": "Faculty",
        "club": "Tech Innovators Club",
    },
    {
        "email": "arts.coordinator@clubflow.demo",
        "username": "arts_coordinator",
        "password": "ArtsCoord@123",
        "name": "Arts Club Coordinator",
        "role": "Coordinator",
        "club": "Cultural Arts Club",
    },
    {
        "email": "arts.subcoordinator@clubflow.demo",
        "username": "arts_subcoordinator",
        "password": "ArtsSub@123",
        "name": "Arts Club Sub-Coordinator",
        "role": "Sub-Coordinator",
        "club": "Cultural Arts Club",
    },
    {
        "email": "arts.faculty@clubflow.demo",
        "username": "arts_faculty",
        "password": "ArtsFaculty@123",
        "name": "Arts Club Faculty",
        "role": "Faculty",
        "club": "Cultural Arts Club",
    },
)


def seed_demo_accounts() -> None:
    """Create missing demo accounts without overwriting existing user passwords."""
    changed = False
    for account in DEMO_ACCOUNTS:
        user = User.query.filter_by(email=account["email"]).first()
        if user is None:
            user = User(
                email=account["email"],
                username=account["username"],
                name=account["name"],
                role=account["role"],
                club=account["club"],
                enabled=True,
                signed_up=utcnow(),
            )
            user.set_password(account["password"])
            db.session.add(user)
            changed = True
        else:
            if (
                user.name != account["name"]
                or user.username != account["username"]
                or user.role != account["role"]
                or user.club != account["club"]
            ):
                user.name = account["name"]
                user.username = account["username"]
                user.role = account["role"]
                user.club = account["club"]
                changed = True
    if changed:
        db.session.commit()
