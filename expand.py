import pandas as pd
import openai
import re
import random

# ------------------- НАСТРОЙКИ -------------------
DEEPSEEK_API_KEY = "************"

client = openai.OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com/v1"
)

TARGET_PER_CATEGORY = {
    "personal": 300,
    "commercial": 250,
    "official_internal": 250,
    "banking": 200,
    "ip": 200,
    "public": 400,
}

BATCH_SIZE = 20


def is_cyrillic(text: str) -> bool:
    """Проверяет, содержит ли текст кириллицу."""
    return bool(re.search(r'[а-яА-Я]', text))


def has_english(text: str) -> bool:
    """Проверяет, содержит ли текст английские буквы (в основном)."""
    return bool(re.search(r'[a-zA-Z]', text)) and not is_cyrillic(text)


def classify_script(text: str) -> str:
    if is_cyrillic(text):
        return "cyrillic"
    elif has_english(text):
        return "english"
    else:
        return "translit"  # Если есть и то, и другое, или латиница без явных английских слов


def generate_mixed_filenames(category: str, num_docs: int) -> list:
    """Генерирует имена файлов на кириллице, транслите и английском."""

    prompts = {
        "personal": f"""
Сгенерируй ровно {num_docs} ИМЁН ФАЙЛОВ для ПЕРСОНАЛЬНЫХ ДАННЫХ.
Требования: имена должны быть максимально реалистичными, как в реальных логах доступа.
Используй ТРИ варианта написания:
- На КИРИЛЛИЦЕ (русские буквы)
- В ТРАНСЛИТЕ (латиница, передающая русское произношение, например: 'personalnye_dannye')
- НА АНГЛИЙСКОМ (полностью английские слова, например: 'employee_data')

Примеры хороших имён:
employee_ivanov_personal.xlsx (английский)
личные_данные_петрова.docx (кириллица)
personalnye_dannye_sidorov.pdf (транслит)
passport_scan_4512345678.jpg (английский)
паспорт_иванова_4512345678.jpg (кириллица)
pasport_ivanova_4512345678.jpg (транслит)

Каждое имя на отдельной строке.
""",
        "commercial": f"""
Сгенерируй ровно {num_docs} ИМЁН ФАЙЛОВ для КОММЕРЧЕСКОЙ ТАЙНЫ.
Используй кириллицу, транслит и английский.

Примеры:
dogovor_KT_romashka.docx (транслит)
договор_коммерческая_тайна_ромашка.pdf (кириллица)
commercial_secret_romashka.docx (английский)
prices_confidential.xlsx (английский)
цены_конфиденциально.xlsx (кириллица)
ceny_konfidentsialno.xlsx (транслит)

Каждое имя на отдельной строке.
""",
        "official_internal": f"""
Сгенерируй ровно {num_docs} ИМЁН ФАЙЛОВ для СЛУЖЕБНОЙ ИНФОРМАЦИИ ДСП.
Используй кириллицу, транслит и английский.

Примеры:
prikaz_45_DSP.docx (транслит)
приказ_45_дсп.pdf (кириллица)
internal_order_45.pdf (английский)
sluzhebnaya_zapiska_ivanov.docx (транслит)
служебная_записка_иванов.docx (кириллица)

Каждое имя на отдельной строке.
""",
        "banking": f"""
Сгенерируй ровно {num_docs} ИМЁН ФАЙЛОВ для БАНКОВСКОЙ ТАЙНЫ.
Используй кириллицу, транслит и английский.

Примеры:
account_40702810123456789012.pdf (английский)
выписка_по_счету_40702810123456789012.pdf (кириллица)
vypsika_po_schetu_40702810123456789012.pdf (транслит)

Каждое имя на отдельной строке.
""",
        "ip": f"""
Сгенерируй ровно {num_docs} ИМЁН ФАЙЛОВ для ИНТЕЛЛЕКТУАЛЬНОЙ СОБСТВЕННОСТИ.
Используй кириллицу, транслит и английский.

Примеры:
source_code_auth_v2.py (английский)
исходный_код_авторизации.py (кириллица)
ishodny_kod_avtorizacii.py (транслит)

Каждое имя на отдельной строке.
""",
        "public": f"""
Сгенерируй ровно {num_docs} ИМЁН ФАЙЛОВ для ПУБЛИЧНЫХ ДОКУМЕНТОВ.
Используй кириллицу, транслит и английский.

Примеры:
meeting_invite_15_may.pdf (английский)
приглашение_на_собрание.pdf (кириллица)
priglashenie_na_sobranie.pdf (транслит)

Каждое имя на отдельной строке.
"""
    }

    prompt = prompts[category]

    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system",
                 "content": "Ты генератор имён файлов. Возвращай ТОЛЬКО имена файлов, каждое на новой строке. Используй кириллицу, транслит, английский вперемешку. Без пояснений, без нумерации."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.85,
            max_tokens=3000
        )

        content = response.choices[0].message.content
        filenames = []
        for line in content.strip().split('\n'):
            line = line.strip()
            line = re.sub(r'^[\d\-\*]+\.?\s*', '', line)
            if line and len(line) > 3 and '.' in line:
                filenames.append(line)

        return filenames[:num_docs]

    except Exception as e:
        print(f"Ошибка: {e}")
        return []


def generate_dataset():
    """Генерирует датасет со смешанными скриптами."""
    all_data = []

    for category, target in TARGET_PER_CATEGORY.items():
        print(f"\nГенерация для {category} (нужно {target})...")

        filenames = []
        batches = (target + BATCH_SIZE - 1) // BATCH_SIZE

        for batch in range(batches):
            remaining = target - len(filenames)
            batch_size = min(BATCH_SIZE, remaining)
            new_filenames = generate_mixed_filenames(category, batch_size)
            filenames.extend(new_filenames)
            print(f"  Пачка {batch + 1}/{batches}: +{len(new_filenames)} (всего {len(filenames)})")

        for name in filenames[:target]:
            all_data.append({'text': name, 'label': category})

    df = pd.DataFrame(all_data)

    # Анализ состава
    print("\n" + "=" * 60)
    print("АНАЛИЗ СГЕНЕРИРОВАННЫХ ДАННЫХ")
    print("=" * 60)

    # Определяем скрипт для каждого имени
    def detect_script(name):
        has_cyr = bool(re.search(r'[а-яА-Я]', name))
        has_lat = bool(re.search(r'[a-zA-Z]', name))
        if has_cyr and has_lat:
            return 'mixed'
        elif has_cyr:
            return 'cyrillic'
        else:
            return 'latin'

    df['script'] = df['text'].apply(detect_script)

    print("\nРаспределение по скриптам:")
    script_counts = df['script'].value_counts()
    for script, count in script_counts.items():
        pct = count / len(df) * 100
        print(f"  {script}: {count} ({pct:.1f}%)")

    # Перемешиваем и сохраняем
    df = df.sample(frac=1, random_state=42).reset_index(drop=True)
    df[['text', 'label']].to_csv("filenames_mixed_dataset.csv", index=False, encoding='utf-8-sig')

    print(f"\nСохранено {len(df)} записей в filenames_mixed_dataset.csv")
    return df


if __name__ == "__main__":
    generate_dataset()