import random
import pandas as pd
import re
from datetime import datetime, timedelta

# ---------------------- НАСТРОЙКИ ----------------------
RANDOM_SEED = 42
random.seed(RANDOM_SEED)

# Количество документов на категорию (можно сделать дисбаланс)
SAMPLES_PER_CATEGORY = {
    'personal': 300,
    'commercial': 200,
    'official_internal': 200,
    'banking': 150,
    'ip': 150,
    'public': 400
}

# Вероятность добавления "шума" (опечатки, лишние пробелы и т.д.)
NOISE_PROB = 0.15

# ---------------------- ВСПОМОГАТЕЛЬНЫЕ ДАННЫЕ ----------------------
first_names = ['Иван', 'Пётр', 'Сидор', 'Алексей', 'Дмитрий', 'Андрей', 'Максим', 'Елена', 'Мария', 'Ольга', 'Татьяна',
               'Наталья']
last_names = ['Иванов', 'Петров', 'Сидоров', 'Кузнецов', 'Смирнов', 'Попов', 'Васильев', 'Соколова', 'Михайлова',
              'Фёдорова']
patronymics = ['Иванович', 'Петрович', 'Сидорович', 'Алексеевич', 'Дмитриевич', 'Андреевна', 'Максимовна', 'Сергеевна']
organizations = ['ООО "Ромашка"', 'АО "Технопром"', 'ЗАО "Инновация"', 'ПАО "Газпром нефть"', 'ООО "ФинТех"',
                 'ГБОУ "Лицей №1"', 'ИП Смирнов']
job_titles = ['генеральный директор', 'главный бухгалтер', 'руководитель отдела ИБ', 'ведущий инженер',
              'менеджер проекта', 'юрисконсульт']
cities = ['Москва', 'Санкт-Петербург', 'Новосибирск', 'Екатеринбург', 'Казань', 'Нижний Новгород', 'Челябинск']
streets = ['Ленина', 'Пушкина', 'Цветной бульвар', 'Мира', 'Гагарина', 'Садовая', 'Тверская']

# Маркеры для разных категорий (могут встречаться в разных регистрах и с опечатками)
markers = {
    'commercial': ['Коммерческая тайна', 'КТ', 'конфиденциально', '(с) коммерческая тайна', 'confidential'],
    'official_internal': ['ДСП', 'Для служебного пользования', 'Служебная информация', 'Внутренний документ',
                          'копия ДСП'],
    'ip': ['Ноу-хау', 'Патент', 'Объект ИС', 'интеллектуальная собственность', 'секрет производства'],
    'banking': ['Банковская тайна', 'тайна вклада', 'конфиденциальная банковская информация']
}


# ---------------------- ФУНКЦИИ ГЕНЕРАЦИИ ----------------------
def random_date(start_year=2000, end_year=2025):
    delta = timedelta(days=random.randint(0, (datetime(end_year, 12, 31) - datetime(start_year, 1, 1)).days))
    return (datetime(start_year, 1, 1) + delta).strftime('%d.%m.%Y')


def random_phone():
    return f"+7(9{random.randint(10, 99)}){random.randint(100, 999)}-{random.randint(10, 99)}-{random.randint(10, 99)}"


def random_snils():
    return f"{random.randint(100, 999)}-{random.randint(100, 999)}-{random.randint(100, 999)} {random.randint(10, 99)}"


def random_inn():
    return f"{random.randint(1000000000, 9999999999)}"


def random_passport():
    return f"{random.randint(1000, 9999)} {random.randint(100000, 999999)}"


def random_account():
    return str(random.randint(10000000000000000000, 99999999999999999999))


def random_bik():
    return f"{random.randint(100000000, 999999999)}"


def random_price():
    return f"{random.randint(10000, 5000000)} руб."


def add_noise(text):
    """Добавляет опечатки, лишние пробелы, случайные символы с вероятностью NOISE_PROB."""
    if random.random() > NOISE_PROB:
        return text
    # Опечатки: замена случайной буквы на соседнюю или удаление
    res = []
    for ch in text:
        if random.random() < 0.02 and ch.isalpha():
            # замена на соседнюю букву в русской раскладке (упрощённо)
            ch = random.choice([chr(ord(ch) - 1), chr(ord(ch) + 1)]) if ord(ch) > 1040 else ch
        res.append(ch)
    text = ''.join(res)
    # Иногда добавить лишний пробел
    text = re.sub(r' ', '  ', text) if random.random() < 0.1 else text
    return text


def build_sentence(tokens):
    """Собирает предложение из токенов с заглавной первой буквой и точкой в конце."""
    s = ' '.join(tokens)
    s = s[0].upper() + s[1:]
    if not s.endswith('.'):
        s += '.'
    return s


# ---------------------- ГЕНЕРАТОРЫ ДЛЯ КАЖДОЙ КАТЕГОРИИ ----------------------
def generate_personal():
    """Персональные данные: ФИО, СНИЛС, ИНН, паспорт, адрес, телефон, email."""
    first = random.choice(first_names)
    last = random.choice(last_names)
    patr = random.choice(patronymics)
    full_name = f"{last} {first} {patr}"
    snils = random_snils()
    inn = random_inn()
    passport = random_passport()
    phone = random_phone()
    email = f"{first.lower()}.{last.lower()}@{random.choice(['company.ru', 'example.com', 'yandex.ru'])}"
    address = f"г. {random.choice(cities)}, ул. {random.choice(streets)}, д.{random.randint(1, 150)} кв.{random.randint(1, 200)}"

    templates = [
        f"Паспортные данные: {passport}, выдан {random_date(2010, 2020)}. СНИЛС: {snils}, ИНН: {inn}.",
        f"Сотрудник {full_name}, {random.randint(20, 60)} лет, проживает по адресу: {address}. Контактный телефон {phone}, e-mail {email}.",
        f"В анкете указаны: ФИО – {full_name}, дата рождения {random_date(1970, 2005)}, место работы {random.choice(organizations)}.",
        f"Заявление от {full_name} с приложением копий паспорта {passport} и свидетельства СНИЛС {snils}.",
        f"Личный листок по учёту кадров: {full_name}, телефон {phone}, семейное положение: {random.choice(['женат/замужем', 'холост'])}."
    ]
    return add_noise(random.choice(templates))


def generate_commercial():
    marker = random.choice(markers['commercial'])
    price = random_price()
    counterparty = random.choice(['ООО "Лютик"', 'АО "Бета"', 'ИП Соколов', 'ООО "Гамма"'])
    templates = [
        f"{marker}. Договор №{random.randint(100, 999)} от {random_date()} с {counterparty}. Цена контракта составляет {price}.",
        f"Коммерческое предложение. {marker}. Стоимость лицензии: {price}. Условия оплаты: предоплата 50%.",
        f"В спецификации указана {marker} информация о себестоимости продукции: {price} за единицу.",
        f"Протокол согласования цены. {marker}. Поставщик: {random.choice(organizations)}. Цена договора {price}.",
        f"Выписка из реестра коммерческой тайны: документ «Стратегия развития» содержит {marker}."
    ]
    return add_noise(random.choice(templates))


def generate_official_internal():
    marker = random.choice(markers['official_internal'])
    order_num = random.randint(1, 500)
    templates = [
        f"{marker}. Приказ №{order_num} от {random_date()} «О проведении служебной проверки».",
        f"Служебная записка. {marker}. Прошу предоставить доступ к папке «Внутренние регламенты».",
        f"Инструкция для сотрудников. {marker}. Документ не подлежит передаче третьим лицам.",
        f"Выписка из протокола заседания. {marker}. Пункт 3 – утверждение плана мероприятий.",
        f"Справка о результатах внутреннего аудита. {marker}. Аудитор: {random.choice(last_names)}."
    ]
    return add_noise(random.choice(templates))


def generate_banking():
    marker = random.choice(markers['banking'])
    account = random_account()
    bik = random_bik()
    amount = f"{random.randint(1000, 5000000)} руб."
    templates = [
        f"{marker}. Расчётный счёт {account} в банке с БИК {bik}. Остаток на {random_date()}: {amount}.",
        f"Платёжное поручение №{random.randint(1, 999)} от {random_date()}. Сумма {amount}. Счёт получателя {account}.",
        f"Выписка по счету {account}. За период {random_date()} – {random_date()}. Входящий остаток: {amount}.",
        f"Кредитный договор. {marker}. Сумма кредита {amount}, процентная ставка {random.randint(5, 20)}% годовых.",
        f"Информация о счетах клиента {random.choice(last_names)}: {account}, БИК {bik}. {marker}."
    ]
    return add_noise(random.choice(templates))


def generate_ip():
    marker = random.choice(markers['ip'])
    ip_terms = ['алгоритм сжатия данных', 'нейросетевая модель', 'архитектура процессора', 'химическая формула',
                'топология интегральной схемы']
    term = random.choice(ip_terms)
    templates = [
        f"{marker}. Описание изобретения: {term}. Патент №{random.randint(100000, 999999)} от {random_date()}.",
        f"Техническое задание на разработку {term}. {marker}. Заказчик: {random.choice(organizations)}.",
        f"Исходный код модуля «{term.replace(' ', '_')}» содержит {marker}. Версия {random.randint(1, 5)}.{random.randint(0, 9)}.",
        f"Ноу-хау: способ {term}. {marker}. Автор: {random.choice(last_names)}.",
        f"Лицензионный договор на {term}. {marker}. Срок действия: {random.randint(1, 10)} лет."
    ]
    return add_noise(random.choice(templates))


def generate_public():
    """Публичные (неконфиденциальные) документы: новости, поздравления, графики работы."""
    templates = [
        f"Поздравляем коллектив с Днём рождения компании! Желаем успехов и процветания.",
        f"График работы в праздничные дни: с {random_date(2025, 2025)} по {random_date(2025, 2025)} выходные.",
        f"Объявление: в столовой на {random_date()} будет горячее питание с 12:00 до 14:00.",
        f"Приглашаем сотрудников на субботник {random_date()}. Встреча у главного входа в 10:00.",
        f"Согласно плану мероприятий, {random_date()} состоится тренинг по командообразованию."
    ]
    # Добавляем иногда элементы переписки
    if random.random() < 0.3:
        templates.append(
            f"Уважаемые коллеги! Напоминаю, что {random_date()} сдаём отчёты. С уважением, {random.choice(first_names)}.")
    return add_noise(random.choice(templates))


# ---------------------- ГЕНЕРАЦИЯ ДАТАСЕТА ----------------------
def generate_seed_dataset(samples_per_cat):
    data = []
    for cat, count in samples_per_cat.items():
        for _ in range(count):
            if cat == 'personal':
                text = generate_personal()
            elif cat == 'commercial':
                text = generate_commercial()
            elif cat == 'official_internal':
                text = generate_official_internal()
            elif cat == 'banking':
                text = generate_banking()
            elif cat == 'ip':
                text = generate_ip()
            else:  # public
                text = generate_public()
            data.append({'text': text, 'label': cat})
    random.shuffle(data)
    return pd.DataFrame(data)


if __name__ == '__main__':
    df = generate_seed_dataset(SAMPLES_PER_CATEGORY)
    print(f"Сгенерировано {len(df)} документов.")
    print("Распределение по классам:")
    print(df['label'].value_counts())

    # Сохраняем
    df.to_csv('seed_dataset.csv', index=False, encoding='utf-8-sig')
    print("Файл seed_dataset.csv сохранён.")

    # Покажем несколько примеров
    print("\nПримеры документов:")
    for cat in df['label'].unique():
        sample = df[df['label'] == cat].iloc[0]['text']
        print(f"\n[{cat.upper()}]:\n{sample[:300]}{'...' if len(sample) > 300 else ''}")