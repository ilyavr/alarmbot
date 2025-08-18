import telebot
import mysql.connector 
from mysql.connector import Error
from bot_token import API_TOKEN
from db_config import DB_CONFIG
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
# from db_poller import DBPoller
from MailPoller import MailPoller
from database_operations import *
import threading
from bot_token import SECRET_PASSWORD
bot = telebot.TeleBot(API_TOKEN)
poller = MailPoller(bot)
mail_thread = threading.Thread(target=poller.run, daemon=True)
mail_thread.start()
user_data = {}


@bot.message_handler(commands=['help', 'start'])
def send_welcome(message):
    inline_markup = InlineKeyboardMarkup()
    inline_markup.add(InlineKeyboardButton("Подписаться", callback_data="subscribe"))

    bot.send_message(
        message.chat.id, 
        'Для подписки на уведомления нажмите "Подписаться"', 
        reply_markup=inline_markup
    )

@bot.callback_query_handler(func=lambda call: call.data == "subscribe")
def ask_password(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    msg = bot.send_message(call.message.chat.id, "Введите пароль для подписки:")
    bot.register_next_step_handler(msg, process_password)

def process_password(message):
    chat_id = message.chat.id
    getUser = isUserExist(chat_id)
    if getUser != [] and len(getUser) > 0:
        bot.send_message(chat_id, 'Вы уже зарегестрированы')


    if message.text == SECRET_PASSWORD:
        user_data[chat_id] = {"chat_id": chat_id}
        msg = bot.send_message(chat_id, "Пароль верный. Теперь введите ваше ФИО:")
        bot.register_next_step_handler(msg, process_job)
    else:
        bot.send_message(chat_id, "Неверный пароль. Попробуйте снова.")
        send_welcome(message)

def process_job(message):
    chat_id = message.chat.id
    fio = message.text
    
    # Сохраняем ФИО
    if chat_id not in user_data:
        user_data[chat_id] = {}
    user_data[chat_id]['fio'] = fio
    
    # Создаем кнопки с разными callback_data для каждой должности
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("Начальник цеха", callback_data="job_title_chief"),
        InlineKeyboardButton("Начальник участка", callback_data="job_title_supervisor"),
        InlineKeyboardButton("Мастер цеха", callback_data="job_title_master"),
        InlineKeyboardButton("Наладчик", callback_data="job_title_technician"), 
        InlineKeyboardButton("Энергетик", callback_data="job_title_energy"),
    )
    bot.send_message(chat_id, f"Здравствуйте, {fio}. Выберите вашу должность:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("job_title_"))
def handle_job_title(call):
    try:
        chat_id = call.message.chat.id
        bot.delete_message(chat_id, call.message.message_id)
        job_code = call.data.split('_')[2]
        
        job_titles = {
            'chief': 'Начальник цеха',
            'supervisor': 'Начальник участка',
            'master': 'Мастер цеха',
            'technician': 'Наладчик',
            'energy': 'Энергетик'
        }
        
        # Сохраняем должность
        user_data[chat_id]['job_title'] = job_titles.get(job_code, job_code)
        
        # Получаем отделы из БД
        departments = getDepartmentsFromDB()
        
        if not departments:
            bot.send_message(chat_id, "Нет доступных цехов")
            return
            
        markup = InlineKeyboardMarkup(row_width=1)
        for department in departments:
            markup.add(
                InlineKeyboardButton(
                    department['name'], 
                    callback_data=f"department_{department['id']}"
                )
            )
        
        bot.send_message(
            chat_id,
            f"{user_data[chat_id]['fio']}, ваша должность: {user_data[chat_id]['job_title']}\nВыберите цех:",
            reply_markup=markup
        )
        
    except Exception as e:
        print(f"Ошибка в handle_job_title: {e}")
        bot.send_message(chat_id, "Произошла ошибка, попробуйте ещё раз")


@bot.callback_query_handler(func=lambda call: call.data.startswith("department_"))
def handle_departments(call):
    chat_id = call.message.chat.id
    bot.delete_message(chat_id, call.message.message_id)
    department_id = int(call.data.split('_')[1]) 
    user_data[chat_id]['department_id'] = department_id
    districts = getDistrictsFromDB(department_id)
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton("Подписаться на все участки",callback_data=f'district_all'))
    for district in districts:
        markup.add(
            InlineKeyboardButton(
                district['name'],
                callback_data=f"district_{district['id']}"
            )
        )
    
    bot.send_message(
        chat_id,
        "Выберите участок:",
        reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("district_"))
def handle_districts(call):
    chat_id = call.message.chat.id
    bot.delete_message(chat_id, call.message.message_id)
    
    district_data = call.data.split('_')[1]
    department_id = user_data[chat_id]['department_id']
    
    if district_data == 'all':
        districts = getDistrictsFromDB(department_id)
        if not districts:
            bot.send_message(chat_id, "Нет доступных участков в этом цехе")
            return
        user_data[chat_id]['district_ids'] = [str(d['id']) for d in districts]
        user_data[chat_id]['district_id'] = None 
        saveUserDataToDB(user_data, chat_id)
        
        bot.send_message(
            chat_id,
            f"{user_data[chat_id]['fio']}, вы подписались на все участки цеха. В этот чат будут приходить информационные сообщения об ошибках на производстве, связанные с выбранными участками.",
            reply_markup=create_reply_keyboard()
        )
    else:
        district_id = int(district_data)
        user_data[chat_id]['district_id'] = district_id
        user_data[chat_id]['district_ids'] = None  
        saveUserDataToDB(user_data, chat_id)
        bot.send_message(
            chat_id,
            f"{user_data[chat_id]['fio']}, вы подписались на выбранный участок.",
            reply_markup=create_reply_keyboard()
        )
    
def create_reply_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=False)
    markup.add(KeyboardButton('Вывести последнюю аварию'),
               KeyboardButton('Показать информацию обо мне')
               )
    return markup


# REPLY KEYBOARD - КНОПКИ ПОД ТЕКСТОВЫМ ПОЛЕМ ДЛЯ СООБЩЕНИЯ
@bot.message_handler(func = lambda message : message.text == 'Вывести последнюю аварию')
def send_data(message):
    last_id = poller.get_last_insert_id()
    print(f"Последний созданный ID: {last_id}")
    data = getDataFromDB(message.chat.id)
    bot.send_message(message.chat.id, data)

@bot.message_handler(func = lambda message : message.text == 'Показать информацию обо мне')
def send_data(message):
    data = getUserInfo(message.chat.id)
    response = (
        f"ФИО: {data['name']}\n"
        f"Должность: {data['job_title']}\n"
        f"Подписки: {data['district_names']}\n"
    )
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton('Редактировать подписки',callback_data='change_1'),
               InlineKeyboardButton('Редактировать имя',callback_data='change_2'),
               InlineKeyboardButton('Редактировать должность',callback_data='change_3')
               )
    bot.send_message(message.chat.id,response,reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("change_"))
def handleChange(call):
    chat_id = call.message.chat.id
    bot.delete_message(chat_id, call.message.message_id)
    change = call.data.split('_')[1]
    if change == '1':
        change_districts(chat_id)
    elif change == '2':
        msg = bot.send_message(chat_id, 'Введите новое ФИО')
        bot.register_next_step_handler(msg, change_name)
    elif change == '3':
        change_job_title(chat_id)

def change_districts(chat_id):
    try:
        markup = InlineKeyboardMarkup(row_width=1)
        markup.add(InlineKeyboardButton('Добавить участки',callback_data='area_change_add'),
                   InlineKeyboardButton('Удалить участки',callback_data='area_change_delete'),
                   InlineKeyboardButton('Назад',callback_data='area_change_back')
                )
            
        bot.send_message(chat_id,'Что именно редактировать?',reply_markup=markup)
    except Exception as e:
        print(f"Ошибка в change_: {e}")
        bot.send_message(chat_id, "Произошла ошибка при изменении участков")
@bot.callback_query_handler(func=lambda call: call.data.startswith('area_change_'))
def handle_change_districts(call):
    chat_id = call.message.chat.id  
    bot.delete_message(chat_id, call.message.message_id)
    user_choice = call.data.split('_')[2]
    print(user_choice)
    print(chat_id)

    if user_choice == 'delete':
        print(getDistrictsFromDB(None,chat_id))
        userDistricts = getDistrictsFromDB(None,chat_id)
        markup = InlineKeyboardMarkup()
        for d in userDistricts:
            markup.add(InlineKeyboardButton(
                        d['name'], 
                        callback_data=f"del_{d['id']}"  
                    ))
        markup.add(InlineKeyboardButton(
            'Назад', 
            callback_data="del_back"  
        ))
        bot.send_message(chat_id,'Выберите участок для удаления',reply_markup=markup)
    elif user_choice == "add":
        print(get_not_subscribed_districts(chat_id))
        userNotSubscribed = get_not_subscribed_districts(chat_id)
        markup = InlineKeyboardMarkup(row_width = 1 )
        for uns in userNotSubscribed:
            markup.add(InlineKeyboardButton(
                uns['name'],
                callback_data = f"add_{uns['id']}"
            ))
        markup.add(InlineKeyboardButton('Назад',
                        callback_data="add_back"))
        bot.send_message(chat_id,"Выберите участок для добавления",reply_markup = markup)
    elif user_choice=='back':
        send_data(call.message)
@bot.callback_query_handler(func=lambda call :call.data.startswith('add_'))
def sub(call):
    chat_id = call.message.chat.id
    subDistrict = call.data.split('_')[1]
    print(subDistrict)
    success = subscribeNewDistricts(chat_id,subDistrict)
    if success:
        get_not_subscribed_districts(chat_id)


@bot.callback_query_handler(func=lambda call: call.data.startswith('del_'))
def unsub(call):
    chat_id = call.message.chat.id
    unsubDistrict = call.data.split('_')[1]
    
    if unsubDistrict == 'back':
        try:
            bot.delete_message(chat_id, call.message.message_id)
        except Exception as e:
            print(f"Ошибка при удалении сообщения: {e}")
        bot.send_message(chat_id, 'Обновленная информация о пользователе')
        send_data(call.message)
    else:
        success = unsub_worker_district(chat_id, int(unsubDistrict))
        if success:
            userDistricts = getDistrictsFromDB(None, chat_id)
            if userDistricts:  
                markup = InlineKeyboardMarkup()
                for d in userDistricts:
                    markup.add(InlineKeyboardButton(
                        d['name'], 
                        callback_data=f"del_{d['id']}"
                    ))
                markup.add(InlineKeyboardButton(
                    'Назад', 
                    callback_data="del_back"
                ))
                try:
                    bot.edit_message_text(
                        'Участок успешно удален. Вы можете выбрать еще участки для удаления.',
                        chat_id=chat_id,
                        message_id=call.message.message_id,
                        reply_markup=markup
                    )
                except Exception as e:
                    print(f"Ошибка при редактировании сообщения: {e}")
                    # Альтернативный вариант - отправить новое сообщение
                    bot.send_message(
                        chat_id,
                        'Участок успешно удален. Вы можете выбрать еще участки для удаления.',
                        reply_markup=markup
                    )
            else:
                try:
                    bot.delete_message(chat_id, call.message.message_id)
                except Exception as e:
                    print(f"Ошибка при удалении сообщения: {e}")
                bot.send_message(chat_id, 'Участок удален. У вас больше нет подписок на участки, сообщения приходить не будут.')
                send_data(call.message)
        else:
            bot.answer_callback_query(call.id, "Не удалось удалить участок")
def change_name(message):
    chat_id = message.chat.id
    newName = message.text
    success = change_name_DB(newName,chat_id)
    if success:
        bot.send_message(chat_id,f'Имя успешно изменено на: {newName}')
        send_data(message)
    else:
        bot.send_message(chat_id,f'Ошибка при смене имени')

def change_job_title(chat_id):
    try:
        markup = InlineKeyboardMarkup(row_width=2)
        markup.add(
            InlineKeyboardButton("Начальник цеха", callback_data="job_change_chief"),
            InlineKeyboardButton("Начальник участка", callback_data="job_change_supervisor"),
            InlineKeyboardButton("Мастер цеха", callback_data="job_change_master"),
            InlineKeyboardButton("Наладчик", callback_data="job_change_technician"), 
            InlineKeyboardButton("Энергетик", callback_data="job_change_energy"),
        )
        bot.send_message(chat_id, "Выберите новую должность:", reply_markup=markup)
    except Exception as e:
        print(f"Ошибка в change_job_title: {e}")
        bot.send_message(chat_id, "Произошла ошибка при выборе должности")
@bot.callback_query_handler(func=lambda call: call.data.startswith("job_change_"))
def handle_job_change(call):
    chat_id = call.message.chat.id
    bot.delete_message(chat_id, call.message.message_id)
    job_code = call.data.split('_')[2]
    job_titles = {
        'chief': 'Начальник цеха',
        'supervisor': 'Начальник участка',
        'master': 'Мастер цеха',
        'technician': 'Наладчик',
        'energy': 'Энергетик'
    }
    new_job = job_titles.get(job_code, job_code)
    success = job_change_DB(new_job, chat_id)
    if success:
        bot.send_message(chat_id, f"Должность успешно изменена на: {new_job}")
        send_data(call.message)
    else:
        bot.send_message(chat_id, f"Не удалось сменить должность")

if __name__ == '__main__':
    bot.infinity_polling()