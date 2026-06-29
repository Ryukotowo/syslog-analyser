import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader
from transformers import AutoTokenizer, AutoModelForSequenceClassification, TrainingArguments, Trainer
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
import numpy as np
import random
import joblib

# --- 1. Установка seed для воспроизводимости результатов ---
def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
set_seed()

# --- 2. Загрузка и подготовка данных ---
# ИСПРАВЛЕНО: загружаем новый датасет с именами файлов
df = pd.read_csv("filenames_mixed_dataset.csv")  # ← новый файл!
print(f"Загружено {len(df)} примеров.")
print("Распределение классов:\n", df['label'].value_counts())

# Преобразуем текстовые метки в числовые
label_encoder = LabelEncoder()
df['label_num'] = label_encoder.fit_transform(df['label'])
num_labels = len(label_encoder.classes_)
print(f"Найдено классов: {num_labels}")
print(f"Соответствие классов числам: {dict(zip(label_encoder.classes_, label_encoder.transform(label_encoder.classes_)))}")

# Разделяем данные (80% - обучение, 20% - валидация)
train_texts, val_texts, train_labels, val_labels = train_test_split(
    df['text'].values,
    df['label_num'].values,
    test_size=0.2,
    random_state=42,
    stratify=df['label_num'].values
)

# --- 3. Токенизация ---
# ИСПРАВЛЕНО: используем мультиязычную модель вместо rubert-tiny2
model_name = "bert-base-multilingual-cased"  # ← новая модель!
tokenizer = AutoTokenizer.from_pretrained(model_name)

# ИСПРАВЛЕНО: уменьшаем max_length, так как имена файлов короткие
def tokenize_function(texts):
    return tokenizer(
        list(texts),
        padding="max_length",
        truncation=True,
        max_length=64,  # ← 64 токенов достаточно для имени файла (было 512)
        return_tensors="pt"
    )

print("Токенизация обучающих данных...")
train_encodings = tokenize_function(train_texts)
print("Токенизация валидационных данных...")
val_encodings = tokenize_function(val_texts)

# --- 4. Создание Dataset для PyTorch ---
class TextDataset(Dataset):
    def __init__(self, encodings, labels):
        self.encodings = encodings
        self.labels = labels

    def __getitem__(self, idx):
        item = {key: val[idx].clone().detach() for key, val in self.encodings.items()}
        item['labels'] = torch.tensor(self.labels[idx], dtype=torch.long)
        return item

    def __len__(self):
        return len(self.labels)

train_dataset = TextDataset(train_encodings, train_labels)
val_dataset = TextDataset(val_encodings, val_labels)

# --- 5. Загрузка предобученной модели для классификации ---
# ИСПРАВЛЕНО: загружаем мультиязычную модель
model = AutoModelForSequenceClassification.from_pretrained(
    model_name,
    num_labels=num_labels
)

# --- 6. Настройка параметров обучения ---
# ИСПРАВЛЕНО: оптимизированные параметры для мультиязычной модели и коротких текстов
training_args = TrainingArguments(
    output_dir='./mbert_results',        # ← новая директория
    num_train_epochs=5,
    per_device_train_batch_size=16,
    per_device_eval_batch_size=16,
    warmup_steps=500,
    weight_decay=0.01,
    logging_dir='./logs',
    logging_steps=100,
    eval_strategy="epoch",
    save_strategy="epoch",
    load_best_model_at_end=True,
    metric_for_best_model="accuracy",
    report_to="none",
    learning_rate=2e-5,                  # ← ниже стандартного для мультиязычной
)

# Функция для расчета метрик
def compute_metrics(pred):
    labels = pred.label_ids
    preds = pred.predictions.argmax(-1)
    precision, recall, f1, _ = precision_recall_fscore_support(labels, preds, average='weighted')
    acc = accuracy_score(labels, preds)
    return {
        'accuracy': acc,
        'f1': f1,
        'precision': precision,
        'recall': recall,
    }

# Создаем объект Trainer
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    eval_dataset=val_dataset,
    compute_metrics=compute_metrics,
)

# --- 7. Запуск обучения ---
print("Начинаем обучение мультиязычной модели...")
print(f"Модель: {model_name}")
print(f"Размер батча: 16, Эпох: 5, max_length: 64")
trainer.train()

# --- 8. Оценка и сохранение модели ---
print("Оценка на валидационной выборке...")
eval_results = trainer.evaluate()
print(eval_results)

# Сохраняем модель и токенизатор
model_save_path = "./my_multilingual_classifier"  # ← новое имя
model.save_pretrained(model_save_path)
tokenizer.save_pretrained(model_save_path)
print(f"Модель сохранена в {model_save_path}")

# Сохраняем LabelEncoder
joblib.dump(label_encoder, f'{model_save_path}/label_encoder.pkl')
print("LabelEncoder сохранён.")