import mysql.connector 
from mysql.connector import Error
from db_config import DB_CONFIG
from datetime import datetime
def unsub_worker_district(chat_id, unsubDistrict):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM workers WHERE chat_id = %s", (chat_id,))
        worker = cursor.fetchone()
        if not worker:
            return False

        worker_id = worker[0]
        delete_query = """
            DELETE FROM workers_districts 
            WHERE worker_id = %s AND district_id = %s
        """
        cursor.execute(delete_query, (worker_id, unsubDistrict))
        conn.commit()
        if cursor.rowcount > 0:
            return True
        else:
            return False

    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
        return False
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()
#Функция для получения цехов из БД
def getDepartmentsFromDB():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor(dictionary=True)
        c.execute("SELECT id, name FROM department")
        rows = c.fetchall()
        return rows  
    except Error as e:
        print(f"Ошибка MySQL: {e}")
        return []
    finally:
        if 'c' in locals(): c.close()
        if 'conn' in locals(): conn.close()


    #Получает список участков, на которые пользователь не подписан
def get_not_subscribed_districts(chat_id):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor(dictionary=True)
        
        # Получаем ID пользователя
        cursor.execute("SELECT id FROM workers WHERE chat_id = %s", (chat_id,))
        worker = cursor.fetchone()
        if not worker:
            return []
        
        worker_id = worker['id']
        
        #Получаем все участки, на которые пользователь НЕ подписан
        query = """
        SELECT d.id, d.name 
        FROM district d
        WHERE d.id NOT IN (
            SELECT district_id 
            FROM workers_districts 
            WHERE worker_id = %s
        )
        ORDER BY d.name
        """
        cursor.execute(query, (worker_id,))
        return cursor.fetchall()
        
    except Error as e:
        print(f"Ошибка при получении неподписанных участков: {e}")
        return []
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()

#Функция для получения участков в зависимости от выбранного цеха из БД
def getDistrictsFromDB(departmentID=None, chat_id=None):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor(dictionary=True)
        
        if chat_id is not None:
            query = """
                SELECT d.id, d.name 
                FROM district d
                JOIN workers_districts wd ON d.id = wd.district_id
                JOIN workers w ON wd.worker_id = w.id
                WHERE w.chat_id = %s
            """
            c.execute(query, (chat_id,))
            rows = c.fetchall()
            return rows
            
        elif departmentID is not None:
            c.execute("SELECT id, name FROM district WHERE departmentID = %s", (departmentID,))
            rows = c.fetchall()
            return rows
        else:
            return []
            
    except Error as e:
        print(f"Ошибка MySQL: {e}")
        return "Произошла ошибка при получении данных"
    finally:
        if 'c' in locals():
            c.close()
        if 'conn' in locals():
            conn.close()

#Получаем данные о пользователе по айди чата с ним

#Для проверки есть ли уже пользователь в БД
def isUserExist(chat_id):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor()
        c.execute ("SELECT * FROM workers WHERE chat_id = %s", (chat_id,))
        data = c.fetchall()
        return data
    except Error as e:
        print (f' Ошибка Mysql: {e}')
    finally: 
        c.close()
        conn.close()

#Получить всю информацию о пользователе 
def getUserInfo(chat_id):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor(dictionary=True)  
        
        # Получаем информацию о работнике
        c.execute("""
            SELECT w.*, GROUP_CONCAT(d.name SEPARATOR ', ') as district_names
            FROM workers w
            LEFT JOIN workers_districts wd ON w.id = wd.worker_id
            LEFT JOIN district d ON wd.district_id = d.id
            WHERE w.chat_id = %s
            GROUP BY w.id
        """, (chat_id,))
        
        data = c.fetchone()
        
        # Если нужно получить районы отдельным списком
        if data and data.get('id'):
            c.execute("""
                SELECT d.name 
                FROM district d
                JOIN workers_districts wd ON d.id = wd.district_id
                WHERE wd.worker_id = %s
            """, (data['id'],))
            
            districts = [row['name'] for row in c.fetchall()]
            data['districts_list'] = districts 
        return data
        
    except Error as e:
        print(f'Ошибка Mysql: {e}')
        return None
    finally: 
        if 'c' in locals(): c.close()
        if 'conn' in locals(): conn.close()
# получаем последнее сообщение об аварии из бд - в зависимости от участков пользователя
def getDataFromDB(chat_id):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor(dictionary=True)
        
        c.execute("""
            SELECT m.* 
            FROM messages m
            JOIN panels p ON m.panelID = p.id
            JOIN workers_districts wd ON p.districtID = wd.district_id
            JOIN workers w ON wd.worker_id = w.id
            WHERE w.chat_id = %s
            ORDER BY m.id DESC
            LIMIT 1
        """, (chat_id,))
        
        row = c.fetchone()
        if not row:
            return "Нет данных"
        message = "Последняя авария:\n\n"
        for key, value in row.items():
            #превращаем таймстомп в человекочитаемый формат
            if key == 'timestamp' and value:
                try:
                    if isinstance(value, (int, float)):
                        value = datetime.fromtimestamp(value).strftime('%d.%m.%Y %H:%M')
                    elif isinstance(value, str):
                        value = datetime.strptime(value, '%d-%m-%Y %H:%M:%S').strftime('%d.%m.%Y %H:%M')
                except (ValueError, TypeError):
                    value = str(value)
                key = 'Время'
            
            elif key == 'text':
                key = 'Сообщение'
            elif key == 'panelID':
                key = 'Панель'
            message += f"{key}: {value}\n"
        
        return message.rstrip()
        
    except Error as e:
        print(f"Ошибка: {e}")
        return "Ошибка при получении данных"

    finally:
        if conn.is_connected():
            c.close()
            conn.close()

#сохраняем данные о пользователе в БД
def saveUserDataToDB(user_data, chat_id):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor()
        wQuery = """
            INSERT INTO workers (name, job_title, chat_id)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE name=%s, job_title=%s
        """
        c.execute(
            wQuery, (
                user_data[chat_id]['fio'],
                user_data[chat_id]['job_title'],
                chat_id,
                user_data[chat_id]['fio'],
                user_data[chat_id]['job_title']
            )
        )
        
        #реализация связи многие ко многим в таблице worker_districts.
        #много людей могут быть подписаны на один участок - и много участков могут иметь в подписчиках одного и того же человека
        worker_id = c.lastrowid
        wdQuery = "INSERT INTO workers_districts (worker_id, district_id) VALUES (%s, %s)"
        
        if 'district_ids' in user_data[chat_id] and user_data[chat_id]['district_ids']:
            for district_id in user_data[chat_id]['district_ids']:
                c.execute(wdQuery, (worker_id, district_id))
        else:
            c.execute(wdQuery, (worker_id, user_data[chat_id]['district_id']))
        
        conn.commit()
        return True
        
    except Error as e:
        print(f'Ошибка сохранения в БД: {e}')
        return False
    finally:
        if conn.is_connected():
            c.close()
            conn.close()

def subscribeNewDistricts(chat_id, districtId):
    try: 
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor()
        c.execute("SELECT id FROM workers WHERE chat_id = %s", (chat_id,))
        worker = c.fetchone()
        c.execute("INSERT INTO workers_districts (worker_id, district_id) VALUES (%s,%s)", (worker[0],districtId))
        conn.commit()
        return True
    except Error as e:
        print(f'ошибка {e}')
    finally:
        c.close()
        conn.close()

def change_name_DB(newName,chat_id):
    try: 
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor()
        c.execute("UPDATE workers SET name = %s WHERE chat_id = %s", (newName,chat_id))
        conn.commit()
        return True
    except Error as e:
        print(f'Ошибка: {e}')
        return False
    finally:
        c.close()
        conn.close()
def job_change_DB(new_job, chat_id):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("UPDATE workers SET job_title = %s WHERE chat_id = %s", (new_job, chat_id))
        conn.commit()
        return True
    except Error as e:
        print(f'Не удалось сменить имя {e}')
        return False
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()