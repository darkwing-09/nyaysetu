import asyncio
from app.database import AsyncSessionLocal
from app.models.user import User
from app.models.lawyer import LawyerProfile
from app.core.security import get_password_hash

async def seed():
    async with AsyncSessionLocal() as db:
        # Create user
        user = User(
            email="lawyer1@nyaysetu.com",
            password_hash=get_password_hash("password123"),
            full_name="Harish Salve Jr",
            base_role="lawyer",
            approved_role="lawyer"
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        # Create lawyer profile
        profile = LawyerProfile(
            user_id=user.id,
            bar_council_id="MH/123/2010",
            specializations=["Criminal", "Constitutional"],
            experience_years=15,
            bio="Senior advocate dealing with criminal matters.",
            rating_avg=4.9,
            location_city="Mumbai",
            location_state="MH"
        )
        db.add(profile)
        await db.commit()
        print("Database seeded with sample lawyer.")

if __name__ == "__main__":
    asyncio.run(seed())
