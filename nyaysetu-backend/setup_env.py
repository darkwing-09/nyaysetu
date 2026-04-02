import os

# Create an .env file
with open(".env", "w") as f:
    f.write("""
DATABASE_URL=postgresql+asyncpg://nyaysetu:password@localhost:5432/nyaysetu
JWT_SECRET=super-secret-key-for-development
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
""")
