import socket

messages = [
    ("personal", "user=testuser accessed file personal_data_ivanov.xlsx"),
    ("commercial", "user=testuser opened file dogovor_KT_romashka.docx"),
    ("official_internal", "user=testuser accessed file prikaz_45_DSP.pdf"),
    ("banking", "user=testuser accessed file account_statement_40702810123456789012.pdf"),
    ("ip", "user=testuser opened file source_code_auth_v2.py"),
    ("public", "user=testuser accessed file meeting_invite_15_may.pdf")
]

print("=== Отправка тестовых syslog-сообщений (Enter для отправки) ===\n")
for i, (category, msg) in enumerate(messages, 1):
    input(f"{i}. Категория: {category} -> Нажмите Enter для отправки")
    full_msg = f"<14>{msg}"
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.sendto(full_msg.encode('utf-8'), ("192.168.0.102", 514))
    sock.close()
    print(f"   Отправлено: {full_msg}\n")

print("Все 6 сообщений отправлены. Завершение.")