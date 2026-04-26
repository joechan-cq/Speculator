from src.storage.database import Database
from config import get_config

config = get_config()
db = Database(config.database.path)

print("=== 采集任务配置表 (collector_task_config) ===")
cursor = db.execute('SELECT id, name, enabled FROM collector_task_config WHERE is_deleted = 0 OR is_deleted IS NULL', {})
rows = cursor.fetchall()
for row in rows:
    print(f'  ID={row[0]}, name={row[1]}, enabled={row[2]}')

print("\n=== 情绪分析任务配置表 (sentiment_task_config) ===")
cursor = db.execute('SELECT id, name, enabled FROM sentiment_task_config WHERE is_deleted = 0 OR is_deleted IS NULL', {})
rows = cursor.fetchall()
for row in rows:
    print(f'  ID={row[0]}, name={row[1]}, enabled={row[2]}')
