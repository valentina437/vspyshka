import smtplib
from email.message import EmailMessage


def send_order_email(
    smtp_host,
    smtp_port,
    smtp_user,
    smtp_password,
    to_email,
    order_id,
    order_payload,
    use_ssl=False,
):
    """отправляет уведомление о заказе на почту без падения приложения при ошибке."""
    if not smtp_host or not smtp_user or not smtp_password or not to_email:
        return False, "не заполнены настройки smtp или почта получателя"

    kind_label = (
        "заказ под заказ (срок готовки от 3 дней)"
        if order_payload.get("order_kind") == "custom"
        else "простой заказ"
    )
    urgent_note = (
        "внимание: срок меньше 3 дней — нужно связаться с гостем и предупредить его!"
        if order_payload.get("short_lead_warning")
        else "срок соблюдён"
    )

    body = "\n".join(
        [
            f"заказ #{order_id} ({kind_label})".lower(),
            f"фио гостя: {order_payload.get('guest_fio')}".lower(),
            f"телефон гостя: {order_payload.get('guest_phone')}".lower(),
            f"телефон получателя: {order_payload.get('recipient_phone') or 'не указан'}".lower(),
            f"позиция: {order_payload.get('item_name')} (кол-во: {order_payload.get('quantity')})".lower(),
            f"итого к оплате: {order_payload.get('total_amount')} ₽".lower(),
            f"дата получения: {order_payload.get('receive_date')}".lower(),
            f"проверка срока: {urgent_note}".lower(),
            f"получение: {order_payload.get('delivery_type')}".lower(),
            f"адрес доставки: {order_payload.get('delivery_address')}".lower(),
            f"статус оплаты (доставка): {order_payload.get('payment_status')}".lower(),
            f"комментарий: {order_payload.get('comment') or 'нет комментария'}".lower(),
            f"статус заказа: {order_payload.get('status')}".lower(),
        ]
    )

    msg = EmailMessage()
    msg["Subject"] = f"вспышка | заказ #{order_id} | {order_payload.get('order_kind')}".lower()
    msg["From"] = smtp_user.strip().lower()
    msg["To"] = to_email.strip().lower()
    msg.set_content(body)

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(smtp_host.strip(), int(smtp_port), timeout=10) as server:
                server.login(smtp_user.strip(), smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host.strip(), int(smtp_port), timeout=10) as server:
                server.starttls()
                server.login(smtp_user.strip(), smtp_password)
                server.send_message(msg)
        return True, "письмо успешно отправлено"
    except Exception as exc:
        return False, f"ошибка отправки письма: {str(exc).lower()}"