import sqlite3
import json
import pandas as pd
import numpy as np
from typing import Dict, List, Any
from datetime import datetime
import sqlalchemy
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import ProgrammingError


class MLDataManager:
    def __init__(self, db_path: str = "compstore.db"):
        self.engine = create_engine(f"sqlite:///{db_path}",
                                    connect_args={"check_same_thread": False})
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.create_denorm_table()

    def create_denorm_table(self):
        """Создание денормализованной таблицы для ML-экспериментов"""
        # Разделяем команды на отдельные execute()
        statements = [
            """
            CREATE TABLE IF NOT EXISTS ml_experimental_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username VARCHAR,
                item_id INTEGER,
                item_type VARCHAR,
                item_name VARCHAR,
                item_brand VARCHAR,
                item_price FLOAT,
                action_type VARCHAR,
                interest_score FLOAT,
                recommendation_score FLOAT,
                similarity_score FLOAT,
                features_vector TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_ml_user_item 
            ON ml_experimental_data(user_id, item_id, item_type)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_ml_action 
            ON ml_experimental_data(action_type)
            """
        ]

        with self.engine.connect() as conn:
            for stmt in statements:
                try:
                    conn.execute(text(stmt))
                except ProgrammingError:
                    pass  # Таблица/индекс уже существует
            conn.commit()

    def populate_denorm_table(self):
        """Денормализация: слияние всех таблиц в ml_experimental_data"""
        # Используем sqlite3 напрямую для сложного INSERT
        conn = sqlite3.connect(self.engine.url.database)

        # Очистка старых данных
        conn.execute("DELETE FROM ml_experimental_data")

        # Сложный INSERT с JOIN'ами через executescript
        populate_sql = """
        INSERT INTO ml_experimental_data 
        (user_id, username, item_id, item_type, item_name, item_brand, item_price, 
         action_type, interest_score, recommendation_score, similarity_score, features_vector)

        SELECT 
            ua.user_id,
            u.username,
            ua.item_id,
            ua.item_type,
            CASE ua.item_type
                WHEN 'processor' THEN p.name
                WHEN 'motherboard' THEN m.name
                WHEN 'graphicscard' THEN gc.name
                ELSE 'unknown'
            END as item_name,
            CASE ua.item_type
                WHEN 'processor' THEN p.brand
                WHEN 'motherboard' THEN m.brand
                WHEN 'graphicscard' THEN gc.brand
                ELSE 'unknown'
            END as item_brand,
            CASE ua.item_type
                WHEN 'processor' THEN p.price
                WHEN 'motherboard' THEN m.price
                WHEN 'graphicscard' THEN gc.price
                ELSE 0.0
            END as item_price,
            ua.action_type,
            CAST(json_extract(ui.interests, '$."' || ua.item_type || '"') AS REAL) as interest_score,
            r.score as recommendation_score,
            isim.similarity_score,
            CASE ua.item_type
                WHEN 'processor' THEN p.featuresvector
                WHEN 'motherboard' THEN m.featuresvector
                WHEN 'graphicscard' THEN gc.featuresvector
                ELSE NULL
            END as features_vector
        FROM useractions ua
        LEFT JOIN user u ON ua.user_id = u.id
        LEFT JOIN processor p ON ua.item_type = 'processor' AND ua.item_id = p.id
        LEFT JOIN motherboard m ON ua.item_type = 'motherboard' AND ua.item_id = m.id
        LEFT JOIN graphicscard gc ON ua.item_type = 'graphicscard' AND ua.item_id = gc.id
        LEFT JOIN userinterests ui ON ua.user_id = ui.user_id
        LEFT JOIN recommendations r ON ua.user_id = r.user_id 
            AND ua.item_type = r.item_type AND ua.item_id = r.item_id
        LEFT JOIN itemsimilarities isim ON ua.item_type = isim.item_type1 
            AND ua.item_id = isim.item_id1;
        """

        conn.executescript(populate_sql)
        conn.commit()
        conn.close()

        print("✅ Денормализованная таблица ml_experimental_data заполнена!")
        return self.get_data_stats()

    def get_data_stats(self) -> Dict[str, Any]:
        """Статистика данных для админ-панели"""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT 
                        COUNT(*) as total_rows,
                        COUNT(DISTINCT user_id) as unique_users,
                        COUNT(DISTINCT item_id) as unique_items,
                        ROUND(AVG(item_price), 2) as avg_price,
                        COUNT(*) FILTER (WHERE action_type = 'purchase') as purchases
                    FROM ml_experimental_data
                """)).fetchone()

                if result:
                    return {
                        'total_rows': int(result.total_rows),
                        'unique_users': int(result.unique_users),
                        'unique_items': int(result.unique_items),
                        'avg_price': float(result.avg_price) if result.avg_price else 0.0,
                        'purchases': int(result.purchases)
                    }
                return {
                    'total_rows': 0, 'unique_users': 0, 'unique_items': 0,
                    'avg_price': 0.0, 'purchases': 0
                }
        except Exception as e:
            print(f"⚠️ Stats error: {e}")
            return {'error': str(e), 'total_rows': 0}

    def get_ml_dataframe(self) -> pd.DataFrame:
        """Получить данные как pandas DataFrame для ML"""
        query = """
        SELECT * FROM ml_experimental_data 
        ORDER BY timestamp DESC LIMIT 10000
        """
        return pd.read_sql_query(query, self.engine)
