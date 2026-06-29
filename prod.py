import socket
import threading
import queue
import json
import re
import torch
import logging
import requests
from datetime import datetime
from transformers import AutoTokenizer, AutoModelForSequenceClassification
import joblib
import sys
import os

# ------------------- НАСТРОЙКИ КОДИРОВКИ ДЛЯ WINDOWS -------------------
if sys.platform == 'win32':
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# ------------------- НАСТРОЙКИ -------------------
MODEL_PATH = './my_multilingual_classifier'  # Путь к вашей обученной модели
SYSLOG_PORT = 514  # Стандартный порт syslog
SYSLOG_HOST = '0.0.0.0'  # Слушаем все интерфейсы
USE_TCP = False  # UDP проще для syslog (True для TCP)
QUEUE_SIZE = 1000  # Размер очереди сообщений

# ------------------- НАСТРОЙКИ TELEGRAM -------------------
TELEGRAM_BOT_TOKEN = "*********"
TELEGRAM_CHAT_ID = 1040219710  # Ваш Chat ID

# Отключаем прокси, если он мешает
os.environ['NO_PROXY'] = '*'
os.environ['no_proxy'] = '*'

# Пороги и правила
CONFIDENCE_THRESHOLD = 0.7  # Минимальная уверенность для алерта
# Категории, по которым отправлять алерты (все, кроме public)
ALERT_CATEGORIES = ['personal', 'commercial', 'official_internal', 'banking', 'ip']


# Настройка логирования (с обработкой Unicode)
class SafeStreamHandler(logging.StreamHandler):
    """Обработчик логов, безопасный для Windows консоли."""

    def emit(self, record):
        try:
            msg = self.format(record)
            stream = self.stream
            # Пробуем записать в UTF-8
            try:
                stream.write(msg + self.terminator)
            except UnicodeEncodeError:
                # Заменяем проблемные символы
                msg = msg.encode('utf-8', errors='replace').decode('utf-8', errors='replace')
                stream.write(msg + self.terminator)
            self.flush()
        except Exception:
            self.handleError(record)


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('syslog_analyzer.log', encoding='utf-8'),
        SafeStreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


# ------------------- ФУНКЦИЯ ОТПРАВКИ В TELEGRAM -------------------
def send_telegram(message: str):
    """Отправляет сообщение в Telegram."""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }
    try:
        # Отключаем прокси
        response = requests.post(url, json=payload, timeout=5, proxies={"http": None, "https": None})
        if response.status_code == 200:
            logger.info("Уведомление отправлено в Telegram")
        else:
            logger.error(f"Ошибка Telegram: {response.text}")
    except Exception as e:
        logger.error(f"Ошибка отправки в Telegram: {e}")


# ------------------- ЗАГРУЗКА МОДЕЛИ -------------------
logger.info("Загрузка мультиязычной модели...")
try:
    loaded_model = AutoModelForSequenceClassification.from_pretrained(MODEL_PATH)
    loaded_tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
    label_encoder = joblib.load(f'{MODEL_PATH}/label_encoder.pkl')
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    loaded_model.to(device)
    loaded_model.eval()
    logger.info(f"Модель загружена на {device}")
    logger.info(f"Доступные категории: {label_encoder.classes_}")
except Exception as e:
    logger.error(f"Ошибка загрузки модели: {e}")
    exit(1)


# ------------------- ФУНКЦИЯ АНАЛИЗА ИМЕНИ ФАЙЛА -------------------
def analyze_filename(filename: str) -> dict:
    """Анализирует имя файла и возвращает категорию и уверенность."""
    try:
        inputs = loaded_tokenizer(
            filename,
            return_tensors="pt",
            truncation=True,
            max_length=64,
            padding=True
        )
        inputs = {k: v.to(device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = loaded_model(**inputs)
            probs = torch.softmax(outputs.logits, dim=-1)
            confidence, pred_idx = torch.max(probs, dim=-1)
            confidence = confidence.item()
            pred_idx = pred_idx.item()

        predicted_label = label_encoder.inverse_transform([pred_idx])[0]

        return {
            'category': predicted_label,
            'confidence': confidence,
            'all_probs': {label: probs[0][i].item() for i, label in enumerate(label_encoder.classes_)}
        }
    except Exception as e:
        logger.error(f"Ошибка анализа имени файла '{filename}': {e}")
        return {'category': 'error', 'confidence': 0, 'error': str(e)}


# ------------------- ФУНКЦИЯ ОТПРАВКИ АЛЕРТА -------------------
def send_alert(incident: dict):
    """Отправляет алерт в Telegram и лог."""

    # Формируем сообщение (без эмодзи, которые могут вызвать проблемы)
    message = f"""
🚨 DLP ALERT: Detected confidential information

Category: {incident.get('category')}
File: {incident.get('filename')}
User: {incident.get('user')}
Confidence: {incident.get('confidence', 0):.1%}
Time: {incident.get('timestamp')}
    """

    # Отправляем в Telegram
    send_telegram(message)

    # Логируем в файл
    with open('incidents.log', 'a', encoding='utf-8') as f:
        f.write(json.dumps(incident, ensure_ascii=False, default=str) + '\n')

    # Логируем в консоль без проблемного символа ->
    logger.warning(f"INCIDENT: {incident['category']} - {incident.get('filename')}")


# ------------------- ИЗВЛЕЧЕНИЕ ИМЕНИ ФАЙЛА ИЗ SYSLOG -------------------
def extract_filename(message: str) -> str:
    """Извлекает имя файла из syslog-сообщения."""

    # Паттерны для извлечения имени файла
    patterns = [
        r'file[=:]\s*[\'"]?([^\s\'"]+\.\w{2,4})',
        r'filename[=:]\s*[\'"]?([^\s\'"]+\.\w{2,4})',
        r'path[=:]\s*[\'"]?([^\s\'"]+\.\w{2,4})',
        r'accessed\s+[\'"]?([^\s\'"]+\.\w{2,4})',
        r'opened\s+[\'"]?([^\s\'"]+\.\w{2,4})',
        r'written\s+[\'"]?([^\s\'"]+\.\w{2,4})',
        r'copied\s+[\'"]?([^\s\'"]+\.\w{2,4})',
        r'(?:file|document)\s+[\'"]?([^\s\'"]+\.\w{2,4})',
        r'([a-zA-Zа-яА-Я0-9_\-\.]+\.(?:docx?|xlsx?|pdf|txt|py|java|cpp|jpg|png|drawio))',
    ]

    for pattern in patterns:
        match = re.search(pattern, message, re.IGNORECASE)
        if match:
            filename = match.group(1)
            filename = re.sub(r'[<>"\']$', '', filename)
            if '/' in filename:
                filename = filename.split('/')[-1]
            if '\\' in filename:
                filename = filename.split('\\')[-1]
            return filename

    return None


def extract_user(message: str) -> str:
    """Извлекает имя пользователя из syslog-сообщения."""
    patterns = [
        r'user[=:]\s*(\S+)',
        r'username[=:]\s*(\S+)',
        r'USER[=:]\s*(\S+)',
        r'by\s+(\w+)\s+(?:accessed|opened|read|wrote)',
        r'(?:user|login|account):\s*(\w+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, message, re.IGNORECASE)
        if match:
            return match.group(1)
    return 'unknown'


def parse_syslog(message: str) -> dict:
    """Парсит syslog-сообщение, извлекая все необходимые поля."""
    return {
        'raw_message': message,
        'timestamp': datetime.now().isoformat(),
        'source': 'syslog',
        'user': extract_user(message),
        'filename': extract_filename(message),
    }


# ------------------- ОБРАБОТЧИК СООБЩЕНИЙ -------------------
def process_message(message: str):
    """Основной обработчик syslog-сообщения."""

    # Парсим syslog
    incident = parse_syslog(message)

    # Если не удалось извлечь имя файла — пропускаем
    if not incident['filename']:
        logger.debug(f"Не удалось извлечь имя файла из: {message[:100]}...")
        return

    # Анализируем имя файла
    analysis = analyze_filename(incident['filename'])

    # Используем безопасный вывод без символа ->
    logger.info(f"File: {incident['filename']} -> {analysis['category']} ({analysis['confidence']:.2%})")

    # Если обнаружена конфиденциальная информация
    if (analysis['category'] in ALERT_CATEGORIES and
            analysis['confidence'] >= CONFIDENCE_THRESHOLD):
        incident.update({
            'category': analysis['category'],
            'confidence': analysis['confidence'],
            'all_probs': analysis.get('all_probs', {}),
            'alert_type': 'dlp_detection'
        })
        send_alert(incident)


# ------------------- SYSLOG СЕРВЕР -------------------
class SyslogServer:
    def __init__(self, host=SYSLOG_HOST, port=SYSLOG_PORT, use_tcp=USE_TCP):
        self.host = host
        self.port = port
        self.use_tcp = use_tcp
        self.queue = queue.Queue(maxsize=QUEUE_SIZE)
        self.running = True

    def start_udp(self):
        """Запуск UDP-сервера (стандарт для syslog)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((self.host, self.port))
        logger.info(f"UDP syslog сервер запущен на {self.host}:{self.port}")

        while self.running:
            try:
                data, addr = sock.recvfrom(8192)
                message = data.decode('utf-8', errors='ignore')
                logger.debug(f"Получено от {addr}: {message[:200]}")
                self.queue.put(message)
            except Exception as e:
                logger.error(f"Ошибка UDP: {e}")

    def start_tcp(self):
        """Запуск TCP-сервера."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.host, self.port))
        sock.listen(100)
        logger.info(f"TCP syslog сервер запущен на {self.host}:{self.port}")

        while self.running:
            try:
                conn, addr = sock.accept()
                data = conn.recv(8192)
                message = data.decode('utf-8', errors='ignore')
                logger.debug(f"Получено от {addr}: {message[:200]}")
                self.queue.put(message)
                conn.close()
            except Exception as e:
                logger.error(f"Ошибка TCP: {e}")

    def worker(self):
        """Поток-обработчик сообщений из очереди."""
        while self.running:
            try:
                message = self.queue.get(timeout=1)
                process_message(message)
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Ошибка обработки: {e}")

    def run(self):
        """Запуск сервера."""
        worker_thread = threading.Thread(target=self.worker, daemon=True)
        worker_thread.start()

        if self.use_tcp:
            self.start_tcp()
        else:
            self.start_udp()


# ------------------- ТЕСТОВАЯ СИМУЛЯЦИЯ -------------------
def test_with_examples():
    """Тестовый режим: отправка примеров в обработчик."""
    logger.info("Тестовый режим. Отправка примеров...")

    test_messages = [
        'User petrov accessed file "dogovor_KT_romashka.docx"',
        'user=ivanov opened file prikaz_45_dsp.pdf',
        'File employee_personal_data.xlsx opened by user sidorov',
        'accessed file account_40702810123456789012.pdf from 192.168.1.100',
        'user=admin opened source_code_auth_v2.py',
        'accessed meeting_invite.pdf by user petrov',
        'Сотрудник Иванов открыл файл "pasport_ivanova_4512345678.jpg"',
        'File: public_announcement.txt accessed by user smirnov'
    ]

    for msg in test_messages:
        logger.info(f"---\nТест: {msg}")
        process_message(msg)


# ------------------- ЗАПУСК -------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        test_with_examples()
    else:
        logger.info("=" * 60)
        logger.info("Запуск syslog-анализатора DLP (мультиязычная модель)")
        logger.info(f"Модель: {MODEL_PATH}")
        logger.info(f"Порт: {SYSLOG_PORT}, UDP: {not USE_TCP}")
        logger.info("=" * 60)

        # Проверяем настройки Telegram
        if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
            logger.info("Telegram уведомления настроены и включены")
        else:
            logger.warning("Telegram не настроен! Проверьте токен и Chat ID")

        server = SyslogServer()
        try:
            server.run()
        except KeyboardInterrupt:
            logger.info("Остановка сервера...")
            server.running = False