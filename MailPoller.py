import imaplib
import email
import mysql.connector
import time
from datetime import datetime
from db_config import DB_CONFIG  
from mail_config import host,port,mail,password

class MailPoller:
    def __init__(self, bot_instance):
        # Настройки IMAP
        self.ZIMBRA_IMAP_HOST = host
        self.ZIMBRA_IMAP_PORT = port
        self.EMAIL = mail
        self.PASSWORD = password
        
        # Подключение к боту
        self.bot = bot_instance
        
        # Подключение к БД
        self.DB_CONFIG = DB_CONFIG 
        self.conn = None
        self.last_insert_id = None

    def get_db_connection(self):
        return mysql.connector.connect(**self.DB_CONFIG)
    
#        Форматирование сообщения для отправки
    def format_message(self, message):
        formatted = ""
        for key, value in message.items():
            if key == 'timestamp' and value:
                try:
                    value = datetime.fromtimestamp(value).strftime('%d.%m.%Y %H:%M')
                    key = 'Время'
                except (ValueError, TypeError):
                    value = str(value)
            elif key == 'message':
                key = 'Сообщение'
            elif key == 'panelID':
                key = 'Панель'
            elif key == 'messageType':
                continue 
            
            formatted += f"{key}: {value}\n"
        
        return formatted.rstrip()
    
#       Отправка уведомления подписчикам
    def send_notification(self, message_id):
        try:
            cursor = self.conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM messages WHERE id = %s", (message_id,))
            message = cursor.fetchone()
            
            if not message:
                print(f"Сообщение с ID {message_id} не найдено")
                return
            
            formatted_message = self.format_message(message)
            
            cursor.execute("""
                SELECT w.chat_id 
                FROM workers w
                JOIN workers_districts wd ON w.id = wd.worker_id
                JOIN panels p ON p.districtID = wd.district_id
                WHERE p.id = %s
            """, (message['panelID'],))
            
            subscribers = cursor.fetchall()
            
            for sub in subscribers:
                try:
                    self.bot.send_message(sub['chat_id'], f"Новая авария:\n\n{formatted_message}")
                    print(f"Уведомление отправлено пользователю {sub['chat_id']}")
                except Exception as e:
                    print(f"Ошибка при отправке сообщения пользователю {sub['chat_id']}: {e}")
        except Exception as e:
            print(f"Ошибка при отправке уведомлений: {e}")
        finally:
            if 'cursor' in locals():
                cursor.close()

#       Парсинг email
    def parse_email(self, raw_email):
        msg = email.message_from_bytes(raw_email)
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    body = part.get_payload(decode=True).decode('utf-8')
                    break
        else:
            body = msg.get_payload(decode=True).decode('utf-8')
        data = {
            "message": None,
            "messageType": 0,
            "panelID": 1
        }
        
        for line in body.split('\n'):
            line = line.strip()
            if "Message :" in line:
                data["message"] = line.split("Message :")[1].strip()
            elif "Priority :" in line:
                priority = line.split("Priority :")[1].strip()
                if priority == "Low": data["messageType"] = 1
                elif priority == "Medium": data["messageType"] = 2
                elif priority == "High": data["messageType"] = 3
                elif priority == "Emergency": data["messageType"] = 4
            elif ("From:" in line or "От:" in line) and "panel" in line:
                try:
                    data["panelID"] = int(line.split("@")[0].split("panel")[1])
                except:
                    pass
        
        return {
            "message": data["message"],
            "timestamp": int(datetime.now().timestamp()),
            "messageType": data["messageType"],
            "panelID": data["panelID"]
        }

#       Сохранение в БД с возвратом ID
    def save_to_db(self, email_data):
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO messages (message, timestamp, messageType, isSent, panelID) "
                "VALUES (%s, %s, %s, 0, %s)",
                (email_data["message"], email_data["timestamp"], 
                 email_data["messageType"], email_data["panelID"])
            )
            self.conn.commit()
            self.last_insert_id = cursor.lastrowid
            print(f"Создана запись в БД с ID: {self.last_insert_id}")
            return self.last_insert_id
        finally:
            cursor.close()

#       Обработка одного письма с отправкой уведомлений
    def process_email(self, raw_email):
        email_data = self.parse_email(raw_email)
        if email_data["message"]:
            inserted_id = self.save_to_db(email_data)
            if inserted_id:
                self.send_notification(inserted_id) 
            return inserted_id
        return None
#           Основной цикл обработки писем
    def run(self):
        self.conn = self.get_db_connection()
        try:
            while True:
                try:
                    with imaplib.IMAP4_SSL(self.ZIMBRA_IMAP_HOST, self.ZIMBRA_IMAP_PORT) as mail:
                        mail.login(self.EMAIL, self.PASSWORD)
                        mail.select('INBOX')
                        
                        _, messages = mail.search(None, 'UNSEEN')
                        if messages[0]:
                            for num in messages[0].split():
                                try:
                                    _, data = mail.fetch(num, '(RFC822)')
                                    self.process_email(data[0][1])
                                    mail.store(num, '+FLAGS', '\\Seen')
                                except Exception as e:
                                    print(f"Ошибка обработки письма: {e}")
                    time.sleep(5)
                except Exception as e:
                    print(f"Ошибка: {e}")
                    time.sleep(5)
        except KeyboardInterrupt:
            print("Скрипт остановлен")
        finally:
            if self.conn and self.conn.is_connected():
                self.conn.close()

    def get_last_insert_id(self):
        return self.last_insert_id