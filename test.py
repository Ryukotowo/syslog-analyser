# Финальный блок для теста
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
import joblib

# Загружаем модель, токенизатор и label_encoder
model_save_path = './my_multilingual_classifier'
loaded_model = AutoModelForSequenceClassification.from_pretrained(model_save_path)
loaded_tokenizer = AutoTokenizer.from_pretrained(model_save_path)
label_encoder = joblib.load(f'{model_save_path}/label_encoder.pkl')

# Пример текста для проверки
sample_text = "график работы на праздниках"

# Токенизируем и получаем предсказание
inputs = loaded_tokenizer(sample_text, return_tensors="pt", padding=True, truncation=True, max_length=512)
with torch.no_grad():
    outputs = loaded_model(**inputs)

predicted_class_idx = outputs.logits.argmax(-1).item()
predicted_label = label_encoder.inverse_transform([predicted_class_idx])[0]
print(f"Текст: '{sample_text}'\nПредсказанная категория: {predicted_label}")