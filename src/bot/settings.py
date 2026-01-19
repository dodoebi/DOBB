from dotenv import load_dotenv
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


# ======================
# Database 設定
# ======================
class DatabaseConfig:
    DRIVER = os.getenv("DB_DRIVER")
    SERVER = os.getenv("DB_SERVER")
    DATABASE = os.getenv("DB_DATABASE")
    USER = os.getenv("DB_USER")
    PASSWORD = os.getenv("DB_PASSWORD")

    @property
    def CONN_STR(self):
        return (
            f"DRIVER={{{self.DRIVER}}};"
            f"SERVER={self.SERVER};"
            f"DATABASE={self.DATABASE};"
            f"UID={self.USER};"
            f"PWD={self.PASSWORD};"
        )


# ======================
# Discord 設定
# ======================
class DiscordConfig:
    DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")


# ======================
# Tournament 設定
# ======================
class TournamentConfig:
    BIDDING_PERIOD = int(os.getenv("BIDDING_PERIOD"))
    PEOPLE_BID_MAX = int(os.getenv("PEOPLE_BID_MAX"))
    INITIAL_POINTS = int(os.getenv("INITIAL_POINTS"))
    BID_INCREMENT = int(os.getenv("BID_INCREMENT"))
    BID_MAX_POINTS = int(os.getenv("BID_MAX_POINTS"))
    BID_MIN_POINTS = int(os.getenv("BID_MIN_POINTS"))
    CHANNE_USER_COMMAND = int(os.getenv("CHANNE_USER_COMMAND"))
    CHANNE_PLAYER_MEUN = int(os.getenv("CHANNE_PLAYER_MEUN"))
    CHANNE_TEAM_INFO = int(os.getenv("CHANNE_TEAM_INFO"))
    ROLE_HOST_NAME = os.getenv("ROLE_HOST_NAME")
    ROLE_BIDDER_NAME = os.getenv("ROLE_BIDDER_NAME")

# ======================
# 實體化（單例）
# ======================
db_config = DatabaseConfig()
discord_config = DiscordConfig()
tournament_config = TournamentConfig()