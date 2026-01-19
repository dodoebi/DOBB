import pandas as pd
import pyodbc
# from ..bot import settings

# 讀取 CSV
df = pd.read_csv("player.csv")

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
        INSERT INTO tournament_player
        (tournament_role_id, osu_name, seed)
        VALUES (?, ?, ?)
    """, row["tournament_role_id"], row["osu_name"], row["seed"])

conn.commit()
conn.close()

print("✅ 匯入完成")