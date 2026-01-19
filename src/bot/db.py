import pyodbc
from .settings import db_config

# ================================
# 建立連線
# ================================
def create_connection():
    return pyodbc.connect(
        db_config.CONN_STR,
        timeout=5,
        autocommit=False
    )

# ================================
# 查詢
# ================================
def select_query(table, columns=None, conditions=None, sort=None):
    columns_str = ", ".join(columns) if columns else "*"
    sql = f"SELECT {columns_str} FROM {table}"
    params = []

    # WHERE 條件
    if conditions:
        where_clauses = []
        for k, v in conditions.items():
            if isinstance(v, str) and v.upper() == "IS NOT NULL":
                where_clauses.append(f"{k} IS NOT NULL")
            else:
                where_clauses.append(f"{k} = ?")
                params.append(v)

        sql += " WHERE " + " AND ".join(where_clauses)

    # ORDER BY
    if sort:
        if isinstance(sort, dict):
            sort = list(sort.items())
        sort_str = ", ".join([f"{col} {order}" for col, order in sort])
        sql += f" ORDER BY {sort_str}"

    try:
        with create_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)

            columns_name = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()

            return [dict(zip(columns_name, row)) for row in rows]

    except Exception as e:
        print("❌ SQL SELECT 失敗:", e)
        return []

# ================================
# 新增
# ================================
def insert_query(table, data: dict):
    columns = ", ".join(data.keys())
    placeholders = ", ".join(["?"] * len(data))
    sql = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
    params = tuple(data.values())

    try:
        with create_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            conn.commit()
            return cursor.rowcount

    except Exception as e:
        print("❌ SQL INSERT 失敗:", e)
        return 0

# ================================
# 更新
# ================================
def update_query(table, data: dict, conditions=None):
    
    set_clause = ", ".join([f"{k} = ?" for k in data.keys()])
    sql = f"UPDATE {table} SET {set_clause}"
    params = list(data.values())

    if conditions:
        where_clauses = []
        for k, v in conditions.items():
            if isinstance(v, str) and v.upper() == "IS NOT NULL":
                where_clauses.append(f"{k} IS NOT NULL")
            else:
                where_clauses.append(f"{k} = ?")
                params.append(v)

        sql += " WHERE " + " AND ".join(where_clauses)

    try:
        with create_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, tuple(params))
            conn.commit()
            return cursor.rowcount

    except Exception as e:
        print("❌ SQL UPDATE 失敗:", e)
        return 0
    
# tournament_players 資訊
def load_tournament_players(tournament_role_id):
    conditions = {"tournament_role_id": tournament_role_id}
    result = select_query('tournament_player', conditions=conditions)
    return result

# tournament_bidder 資訊
def load_tournament_bidder(tournament_role_id):
    conditions = {"tournament_role_id": tournament_role_id}
    result = select_query('tournament_bidder', conditions=conditions)
    return result

# tournament_biddingHistory 資訊
def load_tournament_biddingHistory(tournament_role_id):
    conditions = {"tournament_role_id": tournament_role_id}
    result = select_query('tournament_biddingHistory', conditions=conditions)
    return result