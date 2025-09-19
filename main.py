from aiogram import Bot, Dispatcher
import secret as sec
import asyncio
from aiogram import types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
import requests
from aiogram.fsm.state import State, StatesGroup
import csv
from datetime import datetime
from os.path import exists
from functools import wraps

LOG_FILE = 'log.csv'

bot = Bot(token=sec.TOKEN)
dp = Dispatcher()

class BotStates(StatesGroup):
    entering_country = State()
    entering_ip = State()   

def log_action_decorator(api_name=""):
    def decorator(func):
        @wraps(func)
        async def wrapper(message: types.Message, *args, **kwargs):
            user_id = message.from_user.id
            username = message.from_user.username or message.from_user.first_name
            motion = message.text
            
            try:
                result = await func(message, *args, **kwargs)
                log_action(
                    user_id=user_id,
                    username=username,
                    motion=motion,
                    api=api_name,
                    api_answer="SUCCESS"
                )
                
                return result
                
            except Exception as e:
                log_action(
                    user_id=user_id,
                    username=username,
                    motion=motion,
                    api=api_name,
                    api_answer=f"ERROR: {str(e)}"
                )
                raise e
                
        return wrapper
    return decorator

def log_action(user_id, username, motion, api, api_answer):
    now = datetime.now()
    file_exists = exists(LOG_FILE)
    
    if file_exists:
        with open(LOG_FILE, mode='r', encoding='utf-8') as f:
            reader = csv.reader(f)
            log_number = sum(1 for _ in reader)
    else:
        log_number = 1

    row = [
        log_number,
        user_id,
        username or 'NONE',
        motion,
        api,
        now.strftime("%Y-%m-%d"),
        now.strftime("%H:%M:%S"),
        api_answer
    ]

    with open(LOG_FILE, mode='a', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Unic_ID", "User_ID", "TG_nick", "Motion", "API", "Date", "Time", "API_answer"])
        writer.writerow(row)

@dp.message(Command('start'))
@log_action_decorator(api_name="START_COMMAND")
async def send_welcome(message: types.Message):
    kb = [
        [types.KeyboardButton(text='Старт')]
    ]
    keyboard = types.ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)
    await message.answer(f'Приветствую, {message.from_user.first_name}', reply_markup=keyboard)

@dp.message(F.text.lower() == "старт")
@log_action_decorator(api_name="MAIN_MENU")
async def apishka(message:types.Message):
    kb = [
        [types.KeyboardButton(text='Университеты разных стран')],
        [types.KeyboardButton(text='Поиск по IP')],
        [types.KeyboardButton(text='Рандомное фото с собакой')]
    ]
    keyboard = types.ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)
    await message.answer("Выбери, что хочешь посмотреть:", reply_markup=keyboard)

@dp.message(F.text.lower() == 'университеты разных стран', StateFilter(None))
@log_action_decorator(api_name="UNIVERSITIES_MENU")
async def country_name(message:types.Message, state: FSMContext):
    await state.set_state(BotStates.entering_country)
    await message.answer('Введите название страны на английском: ')

@dp.message(StateFilter(BotStates.entering_country))
@log_action_decorator(api_name="UNIVERSITIES_API")
async def count_uni(message: types.Message, state: FSMContext):
    country = await process_message(message.text.capitalize())
    try:
        url = f'http://universities.hipolabs.com/search?country={country}'
        response = requests.get(url)
        if response.status_code == 200:
            universities = response.json()
            if universities:
                result = "\n".join([f"{i+1}. {uni['name']}" for i, uni in enumerate(universities[:10])])
                await message.answer(f"Университеты в {country}:\n{result}")
                    
                if len(universities) > 10:
                    await message.answer(f"И еще {len(universities) - 10} университетов...")
            else:
                await message.answer(f"Не найдено университетов в стране: {country}")
        else:
            await message.answer("Ошибка при получении данных об университетах")
    except Exception as e:
        await message.answer(f"Произошла ошибка: {e}")
    finally:
        await state.clear()

@dp.message(F.text.lower() == 'поиск по ip', StateFilter(None))
@log_action_decorator(api_name="IP_MENU")
async def input_ip(message:types.Message, state: FSMContext):
    await state.set_state(BotStates.entering_ip)
    await message.answer('Введите ip:')

@dp.message(StateFilter(BotStates.entering_ip))
@log_action_decorator(api_name="IP_API")
async def find_ip(message: types.Message, state: FSMContext):
    try:
        ipi = await process_message(message.text)
        url = f'https://ipinfo.io/{ipi}/geo'
        response = requests.get(url).json()
        coord = response["loc"]
        await state.set_state(None)
        await message.answer (f"Координаты данного ip: {coord}")
    except Exception as exception:
        await state.set_state(None)
        await message.answer (f"Ошибка получения координат: {exception}")

@dp.message(F.text.lower() == 'рандомное фото с собакой')
@log_action_decorator(api_name="DOG_PHOTO_API")
async def dog_photo(message: types.Message):
    try:
        response = requests.get("https://place.dog/300/200")
        if response.status_code == 200:
            await message.answer_photo(types.BufferedInputFile(response.content, filename="dog.jpg"))
        else:
            await message.answer("Не удалось загрузить фото собаки")
    except Exception as e:
        await message.answer(f"Ошибка: {e}")
async def process_message(text: str) -> str:
    return text

@dp.message()
@log_action_decorator(api_name="UNKNOWN_COMMAND")
async def echo(message: types.Message):
    await message.answer(f'Ты написал: {message.text}')

async def main():
    await dp.start_polling(bot)

if __name__ == '__main__':
    try:
        print('Bot started')
        asyncio.run(main())
    except KeyboardInterrupt:
        print('Exit')
