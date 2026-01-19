import pandas as pd
import pyodbc
# from ..bot import settings

# 讀取 CSV
df = pd.read_csv("bidder.csv")

# SQL 連線
conn = pyodbc.connect(
    "DRIVER={SQL Server};"
    "SERVER=;"
    "DATABASE=;"
    "UID=;"
    "PWD=;"
)

cursor = conn.cursor()

for _, row in df.iterrows():
    cursor.execute("""
        INSERT INTO tournament_bidder
        (tournament_role_id, discord_id, discord_name, points)
        VALUES (?, ?, ?, ?)
    """, row["tournament_role_id"], row["discord_id"], row["discord_name"], row["points"])

conn.commit()
conn.close()

print("✅ 匯入完成")