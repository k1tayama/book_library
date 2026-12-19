import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
SESSION_COOKIE = "session_id"
SESSION_DAYS = 7