import random
import asyncio
import json
import os
from collections import Counter
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
VOWELS=set('АЕЁИОУЫЭЮЯ')
DATA_FILE = "game_data.json"
super_words_cache = {}
all_valid_words_cache = {}
banned_words = set()
# Хранит последнюю сгенерированную строку букв (для проверки слов)
current_letters = ""
# Хранит раунды каждого игрока: {user_id: [очки_раунд1, очки_раунд2, очки_раунд3]}
player_rounds = {}
# Хранит последние слова от /super для каждого игрока: {user_id: [слово1, слово2, ...]}
super_words_cache = {}
# Хранит ВСЕ найденные слова (чтобы не искать заново): {user_id: [все_подходящие_слова]}
all_valid_words_cache = {}
# Загружаем словарь существительных
def load_data():
    global super_words_cache, all_valid_words_cache, banned_words
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                super_words_cache = {int(k): v for k, v in data.get("super_words", {}).items()}
                all_valid_words_cache = {int(k): v for k, v in data.get("all_words", {}).items()}
                banned_words = set(data.get("banned", []))
            print("Данные загружены из файла.")
        except Exception as e:
            print(f"Ошибка при загрузке: {e}")

def save_data():
    try:
        data = {
            "super_words": super_words_cache,
            "all_words": all_valid_words_cache,
            "banned": list(banned_words)
        }
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("Данные сохранены.")
    except Exception as e:
        print(f"Ошибка сохранения: {e}")
try:
    with open("russian_nouns.txt", "r", encoding="utf-8") as f:
        RUSSIAN_NOUNS = set(word.strip().upper() for word in f if word.strip())
    print(f"✅ Загружено {len(RUSSIAN_NOUNS)} существительных.")
except FileNotFoundError:
    RUSSIAN_NOUNS = set()
    print("⚠️ Файл russian_nouns.txt не найден. Проверка по словарю отключена.")
# Твой список букв
d1 = ['Р','Щ','Р','Г','К','Й']
d2 = ['Ф','М','Л','П','Л','Д',]
d3 = ['С','Д','Г','С','Н','Ч',]
d4 = ['Н','Н','П','З','С','П',]
d5 = ['Б','В','Л','В','М','Р']
d6 = ['Ж','К','Т','К','В','Ц']
d7 = ['Ш','Т','Т','Б','З','Х']

def generate_word():
    word = [
        random.choice(d1),
        random.choice(d2),
        random.choice(d3),
        random.choice(d4),
        random.choice(d5),
        random.choice(d6),
        random.choice(d7)
    ]
    result = ', '.join(word)
    global current_letters
    current_letters = ''.join(word)  # без запятых, только буквы — для проверки
    return result
# Обработчик команды /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Добро пожаловать в цифровую версию игры 'Пробуквы'!\n\nКоманды бота:\n\n/letters - бросить кубики\n\n/timer <кол-во секунд> - поставить таймер\n\n/count <слова в столбик> - посчитать очки за раунд.\n\n/super - режим 'Супер-игрок'.\n\n/change <номер слова> - забанить слово 'Супер-игрока'\n\n/banned - посмотреть список забаненных слов\n\n/restore <номер слова> - разбанить слово")

# Обработчик команды /word
async def letters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = generate_word()
    await update.message.reply_text(f"Буквы: {result}")


# ... (твой существующий код с d1-d7 и generate_word)

# Обработчик команды /timer
async def timer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Введите /timer [число секунд]")
        return

    try:
        seconds = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Введите целое число секунд")
        return

    if seconds < 1:
        await update.message.reply_text("Минимальное время — 1 секунда")
        return
    if seconds > 3600:  # 1 час
        await update.message.reply_text("Максимальное время - 3600 секунд")
        return

    await update.message.reply_text(f"Запущен таймер на {seconds}с")

    # Ждём указанное количество секунд
    await asyncio.sleep(seconds)

    # Отправляем уведомление
    await update.message.reply_text("Время вышло! Считайте ваши буквы")
def find_all_valid_words(available_consonants_str):
    """Возвращает ВСЕ слова из словаря, которые можно составить."""
    if not RUSSIAN_NOUNS:
        return []

    from collections import Counter
    available_consonants = Counter(available_consonants_str)
    valid_words = []

    for word in RUSSIAN_NOUNS:
        # Пропускаем слишком короткие слова (опционально)
        if len(word) < 3:
            continue

        needed_consonants = Counter()
        for letter in word:
            if letter not in VOWELS:
                needed_consonants[letter] += 1

        can_form = True
        for consonant, needed in needed_consonants.items():
            if available_consonants[consonant] < needed:
                can_form = False
                break

        if can_form:
            valid_words.append(word)

    # Сортируем по длине (по убыванию), затем по алфавиту для стабильности
    valid_words.sort(key=lambda w: (-len(w), w))
    return valid_words


async def super_player(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if not current_letters:
        await update.message.reply_text("Сначала нужно сгенерировать буквы командой /letters")
        return

    # Находим ВСЕ подходящие слова
    all_words = find_all_valid_words(current_letters)
    
    if not all_words:
        await update.message.reply_text("Не удалось найти подходящих слов.")
        return

    # Берём первые 5
    top5 = all_words[:5]

    # Сохраняем в кэш
    super_words_cache[user_id] = top5
    all_valid_words_cache[user_id] = all_words

    details = "\n".join(f"{i+1}. {word.lower()} ({len(word)} букв)" for i, word in enumerate(top5))
    await update.message.reply_text(
        f"🧠 Режим «Супер игрок»:\n\n{details}\n\n"
        f"Чтобы заменить слово, напиши: /change <номер>"
    )
async def count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    full_name = user.full_name or f"Игрок {user_id}"

    full_text = update.message.text
    if not full_text:
        await update.message.reply_text("Ошибка")
        return

    command = "/count"
    words_text = ""

    if update.message.entities:
        for entity in update.message.entities:
            if entity.type == "bot_command":
                end_of_command = entity.offset + entity.length
                words_text = full_text[end_of_command:].strip()
                break
    else:
        if full_text.startswith(command):
            words_text = full_text[len(command):].strip()

    if not words_text:
        await update.message.reply_text(
            "Введите /count и все найденные слова, по одному на строчку"
        )
        return

    words = [line.strip() for line in words_text.split('\n') if line.strip()]

    if not words:
        await update.message.reply_text("Введите слова, по одному на каждую строчку")
        return

    # Проверяем, что есть текущие буквы
    if not current_letters:
        await update.message.reply_text(
            "Сначала нужно сгенерировать буквы командой /letters"
        )
        return

    from collections import Counter
    available_consonants = Counter(current_letters)

    valid_words = []
    invalid_words = []

    for word in words:
        word_clean = ''.join(c.upper() for c in word if c.isalpha())  # ← строка 130

        # Считаем нужные согласные
        needed_consonants = Counter()
        for letter in word_clean:
            if letter not in VOWELS:  # ← это уже есть, строка 135
                needed_consonants[letter] += 1

        # Проверяем, хватает ли доступных согласных
        can_form = True
        for consonant, needed_count in needed_consonants.items():
            if available_consonants[consonant] < needed_count:
                can_form = False
                break

        # 🔥 Вот здесь — после проверки согласных — нужно проверить, существует ли слово в словаре!
        if can_form:
            if word_clean in RUSSIAN_NOUNS:
                valid_words.append(word_clean)
            else:
                invalid_words.append(word + " (не в словаре)")
        else:
            invalid_words.append(word + " (нет нужных букв)")
    if not valid_words:
        await update.message.reply_text(
            "Ни одно из слов нельзя составить из доступных букв.\n"
            f"Доступные буквы: {current_letters}"
        )
        return

    # Сортируем по длине и берём до 5 самых длинных
    sorted_words = sorted(valid_words, key=len, reverse=True)
    top_words = sorted_words[:5]
    round_score = sum(len(word) for word in top_words)

    # Инициализируем историю раундов игрока
    if user_id not in player_rounds:
        player_rounds[user_id] = []

    rounds = player_rounds[user_id]

    # Если уже было 3 раунда — начинаем новую партию
    if len(rounds) >= 3:
        rounds.clear()
        await update.message.reply_text("Начинаем новую партию!")

    # Добавляем текущий раунд
    rounds.append(round_score)
    current_round = len(rounds)

    # Формируем сообщение
    n = len(top_words)
    word_label = "слово" if n % 10 == 1 and n % 100 != 11 else "слова" if 2 <= n % 10 <= 4 and (n % 100 < 10 or n % 100 >= 20) else "слов"
    details = ", ".join(f"{w} ({len(w)})" for w in top_words)

    response = f"{full_name}, учтено {n} {word_label}:\n{details}\n\nОчков за раунд: {round_score}"

    # Если есть невалидные слова — укажем
    if invalid_words:
        invalid_list = "\n".join(f"• {w}" for w in invalid_words)
        response += f"\n\nЭти слова не засчитаны (нет нужных букв):\n{invalid_list}"

    # Если это 3-й раунд — показываем итог
    if current_round == 3:
        total_game_score = sum(rounds)
        response += f"\n\nИтого за партию: {total_game_score} очков!"

    await update.message.reply_text(response)
async def change_word(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if user_id not in super_words_cache:
        await update.message.reply_text("Сначала используйте /super, чтобы получить слова.")
        return

    if not context.args:
        await update.message.reply_text("Используйте: /change <номер слова>")
        return

    try:
        index = int(context.args[0]) - 1
    except ValueError:
        await update.message.reply_text("Номер должен быть целым числом.")
        return

    current_words = super_words_cache[user_id]
    if index < 0 or index >= len(current_words):
        await update.message.reply_text(f"Номер должен быть от 1 до {len(current_words)}.")
        return

    # Баним старое слово (общий бан!)
    old_word = current_words[index]
    banned_words.add(old_word)

    # Получаем все возможные слова (уже без забаненных)
    all_words = all_valid_words_cache.get(user_id, [])
    if not all_words:
        all_words = find_all_valid_words(current_letters)
        # Фильтруем по общему бану
        all_words = [w for w in all_words if w not in banned_words]
        all_valid_words_cache[user_id] = all_words

    # Исключаем текущие слова + забаненные
    used_or_banned = set(current_words) | banned_words
    new_candidates = [w for w in all_words if w not in used_or_banned]

    if not new_candidates:
        await update.message.reply_text("Больше нет подходящих слов для замены.")
        return

    # Заменяем
    new_word = new_candidates[0]
    current_words[index] = new_word
    super_words_cache[user_id] = current_words

    save_data()  # Сохраняем изменения

    details = "\n".join(f"{i+1}. {word.lower()} ({len(word)} букв)" for i, word in enumerate(current_words))
    await update.message.reply_text(
        f"Слово №{index+1} заменено и добавлено в бан!\n\n{details}\n\n"
        f"Список забаненных: /banned\nВосстановить: /restore <номер>"
    )

async def show_banned(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not banned_words:
        await update.message.reply_text("Список забаненных слов пуст.")
        return

    banned_list = "\n".join(f"{i+1}. {word.lower()}" for i, word in enumerate(sorted(banned_words)))
    await update.message.reply_text(f"Общий список забаненных слов:\n\n{banned_list}")

async def restore_word(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Используйте: /restore <номер>")
        return

    if not banned_words:
        await update.message.reply_text("Нечего восстанавливать.")
        return

    try:
        index = int(context.args[0]) - 1
        banned_list = sorted(banned_words)
        if index < 0 or index >= len(banned_list):
            raise ValueError
        word_to_restore = banned_list[index]
    except (ValueError, IndexError):
        await update.message.reply_text(f"Номер от 1 до {len(banned_list)}.")
        return

    banned_words.discard(word_to_restore)
    save_data()
    await update.message.reply_text(f"Слово «{word_to_restore.lower()}» восстановлено из бана!")

async def letters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    generated = generate_word()
    await update.message.reply_text(f"Буквы для этой партии:\n{generated}")
# Основная функция запуска бота
def main():
    # Вставь сюда токен от BotFather
    TOKEN = os.environ["TELEGRAM_TOKEN"]  # ← ЗАМЕНИ ЭТО НА СВОЙ ТОКЕН!

    application = Application.builder().token(TOKEN).build()

    # Добавляем обработчики команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("letters", letters))
    application.add_handler(CommandHandler("timer", timer))
    application.add_handler(CommandHandler("count", count))
    application.add_handler(CommandHandler("super", super_player))
    application.add_handler(CommandHandler("change", change_word))
    application.add_handler(CommandHandler("banned", show_banned))
    application.add_handler(CommandHandler("restore", restore_word))
    # Запускаем бота
    load_data()
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()