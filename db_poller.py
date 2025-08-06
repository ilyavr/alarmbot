# import mysql.connector
# from mysql.connector import Error
# from datetime import datetime
# import time
# from db_config import DB_CONFIG
# import threading

# class DBPoller:
#     def __init__(self, bot_instance):
#         self.bot = bot_instance
#         self.last_checked_message_id = 0
#         self.poll_interval = 10  # секунд
#         self.is_running = False
#         self.thread = None
#         self.init_last_message_id()
    
#     def init_last_message_id(self):
#         try:
#             conn = mysql.connector.connect(**DB_CONFIG)
#             c = conn.cursor()
#             c.execute("SELECT MAX(id) FROM messages")
#             max_id = c.fetchone()[0]
#             self.last_checked_message_id = max_id if max_id else 0
#         except Error as e:
#             print(f"Ошибка при инициализации last_message_id: {e}")
#         finally:
#             if 'c' in locals(): c.close()
#             if 'conn' in locals(): conn.close()
    
#     def format_message(self, message):
#         formatted = ""
#         for key, value in message.items():
#             if key == 'timestamp' and value:
#                 try:
#                     if isinstance(value, (int, float)):
#                         value = datetime.fromtimestamp(value).strftime('%d.%m.%Y %H:%M')
#                     elif isinstance(value, str):
#                         value = datetime.strptime(value, '%d-%m-%Y %H:%M:%S').strftime('%d.%m.%Y %H:%M')
#                 except (ValueError, TypeError):
#                     value = str(value)
#                 key = 'Время'
            
#             elif key == 'text':
#                 key = 'Сообщение'
#             elif key == 'panelID':
#                 key = 'Панель'
            
#             formatted += f"{key}: {value}\n"
        
#         return formatted.rstrip()
    
#     def check_for_new_messages(self):
#         try:
#             conn = mysql.connector.connect(**DB_CONFIG)
#             c = conn.cursor(dictionary=True)
            
#             c.execute("SELECT * FROM messages WHERE id > %s ORDER BY id ASC", (self.last_checked_message_id,))
#             new_messages = c.fetchall()
            
#             if new_messages:
#                 self.last_checked_message_id = new_messages[-1]['id']
                
#                 for message in new_messages:
#                     formatted_message = self.format_message(message)
                    
#                     c.execute("""
#                         SELECT w.chat_id 
#                         FROM workers w
#                         JOIN workers_districts wd ON w.id = wd.worker_id
#                         JOIN panels p ON p.districtID = wd.district_id
#                         WHERE p.id = %s
#                     """, (message['panelID'],))
                    
#                     subscribers = c.fetchall()
                    
#                     for sub in subscribers:
#                         try:
#                             self.bot.send_message(sub['chat_id'], f"Новая авария:\n\n{formatted_message}")
#                         except Exception as e:
#                             print(f"Ошибка при отправке сообщения пользователю {sub['chat_id']}: {e}")
        
#         except Error as e:
#             print(f"Ошибка при проверке новых сообщений: {e}")
#         finally:
#             if 'c' in locals(): c.close()
#             if 'conn' in locals(): conn.close()
    
#     def poll_database(self):
#         while self.is_running:
#             self.check_for_new_messages()
#             time.sleep(self.poll_interval)
    
#     def start(self):
#         if not self.is_running:
#             self.is_running = True
#             self.thread = threading.Thread(target=self.poll_database)
#             self.thread.daemon = True
#             self.thread.start()
#             print("DBPoller: Мониторинг БД запущен")
    
#     def stop(self):
#         self.is_running = False
#         if self.thread:
#             self.thread.join()
#         print("DBPoller: Мониторинг БД остановлен")