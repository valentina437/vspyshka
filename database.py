import sqlite3
from datetime import datetime

db_path = "orders_crm.db"


def get_connection():
    """возвращает подключение к базе sqlite."""
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """создаёт таблицы клиентов и заказов и безопасно добавляет недостающие колонки."""
    with get_connection() as conn:
        conn.execute(
            """
            create table if not exists clients (
                id integer primary key autoincrement,
                full_name text not null,
                phone text not null,
                email text not null,
                company text,
                created_at text not null default ''
            );
            """
        )
        conn.execute(
            """
            create table if not exists orders (
                id integer primary key autoincrement,
                client_id integer not null,
                order_kind text not null default 'simple',
                item_name text not null,
                items_description text not null default '',
                quantity integer not null default 1,
                unit_price real not null default 0.0,
                extra_fee real not null default 0.0,
                total_amount real not null,
                status text not null default 'новый',
                receive_date text not null,
                guest_phone text not null default '',
                recipient_phone text not null default '',
                delivery_type text not null default 'самовывоз',
                delivery_address text default '',
                payment_status text not null default 'не оплачен',
                comment text default '',
                created_at text not null,
                foreign key (client_id) references clients (id)
            );
            """
        )

        existing_client_cols = {
            row["name"] for row in conn.execute("pragma table_info(clients);").fetchall()
        }
        client_migrations = {
            "email": "alter table clients add column email text not null default 'guest@example.ru';",
            "company": "alter table clients add column company text default 'вспышка';",
            "created_at": "alter table clients add column created_at text not null default '';",
        }
        for col, sql in client_migrations.items():
            if col not in existing_client_cols:
                conn.execute(sql)

        existing_order_cols = {
            row["name"] for row in conn.execute("pragma table_info(orders);").fetchall()
        }
        order_migrations = {
            "order_kind": "alter table orders add column order_kind text not null default 'simple';",
            "item_name": "alter table orders add column item_name text not null default '';",
            "items_description": "alter table orders add column items_description text not null default '';",
            "quantity": "alter table orders add column quantity integer not null default 1;",
            "unit_price": "alter table orders add column unit_price real not null default 0.0;",
            "extra_fee": "alter table orders add column extra_fee real not null default 0.0;",
            "receive_date": "alter table orders add column receive_date text not null default '';",
            "guest_phone": "alter table orders add column guest_phone text not null default '';",
            "recipient_phone": "alter table orders add column recipient_phone text not null default '';",
            "delivery_type": "alter table orders add column delivery_type text not null default 'самовывоз';",
            "delivery_address": "alter table orders add column delivery_address text default '';",
            "payment_status": "alter table orders add column payment_status text not null default 'не оплачен';",
            "comment": "alter table orders add column comment text default '';",
        }
        for col, sql in order_migrations.items():
            if col not in existing_order_cols:
                conn.execute(sql)

        conn.commit()


def add_client(full_name, phone, email="guest@example.ru", company="вспышка", created_at=None):
    """добавляет гостя или клиента и возвращает его id."""
    created = (created_at or datetime.now().strftime("%Y-%m-%d %H:%M")).strip().lower()
    with get_connection() as conn:
        cur = conn.execute(
            """
            insert into clients (full_name, phone, email, company, created_at)
            values (?, ?, ?, ?, ?);
            """,
            (
                full_name.strip().lower(),
                phone.strip().lower(),
                (email or "guest@example.ru").strip().lower(),
                (company or "вспышка").strip().lower(),
                created,
            ),
        )
        conn.commit()
        return cur.lastrowid


def calculate_total(unit_price, quantity, extra_fee=0.0):
    """считает итоговую сумму заказа на стороне бэкенда."""
    return round(float(unit_price) * int(quantity) + float(extra_fee or 0.0), 2)


def add_order(
    client_id,
    order_kind,
    item_name,
    quantity,
    unit_price,
    receive_date,
    guest_phone,
    recipient_phone="",
    delivery_type="самовывоз",
    delivery_address="",
    payment_status="не оплачен",
    comment="",
    extra_fee=0.0,
    status="новый",
    created_at=None,
    items_description=None,
):
    """сохраняет заказ и возвращает id заказа и итоговую сумму."""
    total_amount = calculate_total(unit_price, quantity, extra_fee)
    created = created_at or datetime.now().strftime("%Y-%m-%d %H:%M")
    clean_item = item_name.strip().lower()
    clean_qty = int(quantity)
    clean_desc = (items_description or f"{clean_item} x {clean_qty}").strip().lower()
    clean_delivery = delivery_type.strip().lower()
    clean_address = (
        (delivery_address or "").strip().lower() if clean_delivery == "доставка" else "самовывоз"
    )
    clean_payment = (
        payment_status.strip().lower() if clean_delivery == "доставка" else "самовывоз"
    )

    with get_connection() as conn:
        cur = conn.execute(
            """
            insert into orders (
                client_id, order_kind, item_name, items_description, quantity, unit_price, extra_fee,
                total_amount, status, receive_date, guest_phone, recipient_phone,
                delivery_type, delivery_address, payment_status, comment, created_at
            )
            values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                int(client_id),
                order_kind.strip().lower(),
                clean_item,
                clean_desc,
                clean_qty,
                float(unit_price),
                float(extra_fee or 0.0),
                total_amount,
                status.strip().lower(),
                receive_date.strip().lower(),
                guest_phone.strip().lower(),
                (recipient_phone or "").strip().lower(),
                clean_delivery,
                clean_address,
                clean_payment,
                (comment or "").strip().lower(),
                created.lower(),
            ),
        )
        conn.commit()
        return cur.lastrowid, total_amount


def get_orders_by_kind(order_kind=None):
    """возвращает заказы с фио гостя; можно отфильтровать по типу ('simple' или 'custom')."""
    base_sql = """
        select
            o.id,
            o.client_id,
            o.order_kind,
            c.full_name as guest_fio,
            case
                when o.guest_phone is not null and trim(o.guest_phone) != '' then o.guest_phone
                else c.phone
            end as guest_phone,
            case
                when o.recipient_phone is not null and trim(o.recipient_phone) != '' then o.recipient_phone
                else 'не указан'
            end as recipient_phone,
            case
                when o.item_name is not null and trim(o.item_name) != '' then o.item_name
                else o.items_description
            end as item_name,
            o.quantity,
            o.unit_price,
            o.extra_fee,
            o.total_amount,
            o.receive_date,
            o.delivery_type,
            o.delivery_address,
            o.payment_status,
            case
                when o.comment is not null and trim(o.comment) != '' then o.comment
                else 'нет комментария'
            end as comment,
            o.status,
            o.created_at
        from orders o
        left join clients c on o.client_id = c.id
    """
    with get_connection() as conn:
        if order_kind:
            rows = conn.execute(
                base_sql + " where o.order_kind = ? order by o.id desc;",
                (order_kind.strip().lower(),),
            ).fetchall()
        else:
            rows = conn.execute(base_sql + " order by o.id desc;").fetchall()
        return [dict(r) for r in rows]


def update_order_status(order_id, new_status):
    """обновляет статус заказа."""
    with get_connection() as conn:
        conn.execute(
            "update orders set status = ? where id = ?;",
            (new_status.strip().lower(), int(order_id)),
        )
        conn.commit()


def update_payment_status(order_id, new_payment_status):
    """обновляет статус оплаты заказа."""
    with get_connection() as conn:
        conn.execute(
            "update orders set payment_status = ? where id = ?;",
            (new_payment_status.strip().lower(), int(order_id)),
        )
        conn.commit()


def update_order_details(
    order_id,
    client_id,
    guest_fio,
    recipient_phone,
    item_name,
    quantity,
    receive_date,
    delivery_type,
    delivery_address,
    payment_status,
    comment,
    status,
):
    """обновляет данные заказа и фио гостя после подтверждения паролем."""
    clean_item = item_name.strip().lower()
    clean_qty = int(quantity)
    clean_desc = f"{clean_item} x {clean_qty}"
    clean_delivery = delivery_type.strip().lower()
    clean_address = (
        (delivery_address or "").strip().lower() if clean_delivery == "доставка" else "самовывоз"
    )
    clean_payment = (
        payment_status.strip().lower() if clean_delivery == "доставка" else "самовывоз"
    )
    clean_recipient = (recipient_phone or "").strip().lower()
    if clean_recipient == "не указан":
        clean_recipient = ""
    clean_comment = (comment or "").strip().lower()
    if clean_comment == "нет комментария":
        clean_comment = ""

    with get_connection() as conn:
        conn.execute(
            """
            update orders
            set
                item_name = ?,
                items_description = ?,
                quantity = ?,
                receive_date = ?,
                recipient_phone = ?,
                delivery_type = ?,
                delivery_address = ?,
                payment_status = ?,
                comment = ?,
                status = ?
            where id = ?;
            """,
            (
                clean_item,
                clean_desc,
                clean_qty,
                receive_date.strip().lower(),
                clean_recipient,
                clean_delivery,
                clean_address,
                clean_payment,
                clean_comment,
                status.strip().lower(),
                int(order_id),
            ),
        )
        if client_id and guest_fio and guest_fio.strip():
            conn.execute(
                "update clients set full_name = ? where id = ?;",
                (guest_fio.strip().lower(), int(client_id)),
            )
        conn.commit()