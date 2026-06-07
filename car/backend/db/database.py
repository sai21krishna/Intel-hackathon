import sqlite3
import os
import time

class DatabaseManager:
    def __init__(self, db_path=None):
        if db_path is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            self.db_path = os.path.join(current_dir, "neurodrive.db")
        else:
            self.db_path = db_path
            
        # Ensure parent directory exists
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir)
            
        self.init_db()

    def init_db(self):
        """
        Initializes the SQLite database schema if it doesn't exist.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Table to collect reinforcement learning and human driving logs
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS driving_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL,
                vehicle_id TEXT,
                speed REAL,
                lane INTEGER,
                weather TEXT,
                obstacle_distance REAL,
                action TEXT,
                reward REAL,
                outcome TEXT
            )
        """)
        
        # Table to log simulation metrics summary
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS simulation_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL,
                collisions_avoided INTEGER,
                safety_score REAL,
                response_time_improvement REAL,
                congestion_reduction REAL,
                active_vehicles INTEGER
            )
        """)
        
        conn.commit()
        conn.close()

    def log_driving_step(self, vehicle_id, speed, lane, weather, obstacle_dist, action, reward, outcome):
        """
        Logs a single time step of telemetry for a vehicle.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO driving_logs 
            (timestamp, vehicle_id, speed, lane, weather, obstacle_distance, action, reward, outcome)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (time.time(), vehicle_id, speed, lane, weather, obstacle_dist, str(action), reward, outcome))
        conn.commit()
        conn.close()

    def log_metrics_summary(self, collisions_avoided, safety_score, response_time, congestion, active_vehicles):
        """
        Logs periodic general simulation analytics.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO simulation_metrics
            (timestamp, collisions_avoided, safety_score, response_time_improvement, congestion_reduction, active_vehicles)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (time.time(), collisions_avoided, safety_score, response_time, congestion, active_vehicles))
        conn.commit()
        conn.close()

    def get_recent_logs(self, limit=100):
        """
        Retrieves the most recent driving logs.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM driving_logs ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
        
    def get_metrics_history(self, limit=50):
        """
        Retrieves the historical metrics records.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM simulation_metrics ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
