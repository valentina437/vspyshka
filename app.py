from datetime import date, datetime, timedelta
import re
from bs4 import BeautifulSoup
import pandas as pd
import requests
import streamlit as st
import database as db
import mailer

st.set_page_config(page_title="вспышка — заказы", layout="centered")
db.init_db()

edit_password_secret = "1234"
catalog_url = "https://vspyshka-eclair.ru/"

base_simple_catalog = {
    # завтрак
    "зелёный завтрак с лососем (завтрак)": 720.0,
    "шакшука (завтрак)": 540.0,
    "шакшука с домашним тартином (завтрак)": 490.0,
    "картофельный драник с лососем (завтрак)": 590.0,
    "драник из цукини с лососем (завтрак)": 540.0,
    "драник с лососем (завтрак)": 580.0,
    "английский завтрак (завтрак)": 690.0,
    "датский завтрак (завтрак)": 680.0,
    "зелёная гречка с пармезаном и грибами (завтрак)": 460.0,
    "мини оладьи креп сюзетт (завтрак)": 490.0,
    "сырники с ягодой и ванильным кремом (завтрак)": 560.0,
    "рисовая каша с клубничным кули (завтрак)": 470.0,
    "рисовая каша (завтрак)": 360.0,
    # на хлебе
    "крок-мадам (на хлебе)": 480.0,
    "панини с индейкой (на хлебе)": 610.0,
    "бенедикт с лососем (на хлебе)": 590.0,
    # салаты и супы
    "тёплый зелёный салат с курицей (салаты и супы)": 550.0,
    "салат с креветкой и киноа (салаты и супы)": 570.0,
    "ромейн с печёным лососем (салаты и супы)": 550.0,
    "борщ (салаты и супы)": 520.0,
    "куриный суп (салаты и супы)": 390.0,
    # основное
    "паста креветка том ям (основное)": 670.0,
    "паста с томатами и страчателлой (основное)": 570.0,
    "паста с говядиной и соусом демиглас (основное)": 630.0,
    "куриный шницель с романо и пармезаном (основное)": 650.0,
    "куриные котлетки с картофельным пюре (основное)": 590.0,
    # эклеры
    "ваниль (эклеры)": 490.0,
    "маракуйя-карамель (эклеры)": 540.0,
    "груша-каламанси (эклеры)": 500.0,
    "клубника-йогурт (эклеры)": 540.0,
    "шоколад (эклеры)": 480.0,
    "имбирное печенье (эклеры)": 540.0,
    # десерты
    "мандарин (десерт)": 530.0,
    "арахис в шоколаде (десерт)": 450.0,
    "малина-земляника (десерт)": 480.0,
    "яблоко-корица (десерт)": 550.0,
    "вишневый пирог (десерт)": 550.0,
    "шоколадный чизкейк (десерт)": 540.0,
    "наполеон (десерт)": 460.0,
    "черника-рикотта (десерт)": 450.0,
    "попкорн (десерт)": 410.0,
    "чёрная смородина (десерт)": 440.0,
    # булки и выпечка
    "карамельная бабка (булка)": 390.0,
    "солбер клубника-ваниль (булка)": 320.0,
    "слойка с пеканом (булка)": 440.0,
    "маковая булка (булка)": 350.0,
    "сосиска в тесте (булка)": 360.0,
    "маритоццо ежевика-малина (булка)": 320.0,
    "шведская булка (булка)": 300.0,
    "круассан малина (булка)": 430.0,
    "тартин (булка)": 350.0,
    "мадлен карамель (булка)": 200.0,
    "кекс лимон-мак (булка)": 250.0,
    "кекс мраморный (булка)": 250.0,
    "кукис с шоколадом (булка)": 200.0,
    "кукис с арахисом (булка)": 200.0,
    # наборы
    "новогодний набор": 3090.0,
}

base_custom_catalog = {
    "эстерхази (торт, под заказ)": 2800.0,
    "тирамису (торт, под заказ)": 4000.0,
    "юдзу-лимон (торт, под заказ)": 3500.0,
    "медовик (торт, под заказ)": 2500.0,
    "шварцвальдский (торт, под заказ)": 3500.0,
    "мини эклеры (под заказ)": 2500.0,
    "эклеры с фотопечатью (под заказ)": 3000.0,
    "обычные эклеры от 20 шт. (под заказ)": 4800.0,
    "новогодний набор (под заказ)": 3090.0,
    "тартин (предзаказ)": 350.0,
}


def parse_price_rub(raw_text):
    """достаёт цену в рублях из текста."""
    if not raw_text:
        return None
    cleaned = raw_text.replace("\xa0", " ").replace(" ", "")
    match = re.search(r"(\d+(?:[.,]\d+)?)", cleaned)
    if not match:
        return None
    try:
        val = float(match.group(1).replace(",", "."))
        return val if 50.0 <= val <= 50000.0 else None
    except ValueError:
        return None


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_catalog_with_site_sync(url=catalog_url):
    """берёт позиции с сайта vspyshka-eclair.ru поверх полного базового каталога."""
    simple_res = dict(base_simple_catalog)
    custom_res = dict(base_custom_catalog)
    site_found = 0

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    }

    try:
        resp = requests.get(url, timeout=10, headers=headers)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")

        for card in soup.find_all(["div", "article", "li", "section"]):
            if len(card.find_all(["div", "article", "li", "section"])) > 10:
                continue
            txt = card.get_text(" ", strip=True).lower()
            if "₽" not in txt and "руб" not in txt:
                continue
            heading = card.find(["h1", "h2", "h3", "h4", "strong", "b", "a"])
            if not heading:
                continue
            title = re.sub(r"\s+", " ", heading.get_text(" ", strip=True)).strip().lower()
            if not title or len(title) > 85:
                continue
            if any(bad in title for bad in ["подробнее", "заказать", "купить", "назад", "корзина", "вспышка"]):
                continue
            price_match = re.search(r"(\d[\d\s]{1,6})\s*(?:₽|руб)", txt)
            if not price_match:
                continue
            price = parse_price_rub(price_match.group(1))
            if price is None:
                continue

            if any(k in title for k in ["торт", "под заказ", "предзаказ", "мини эклер", "фотопечать"]):
                custom_res[title] = price
            else:
                simple_res[title] = price
            site_found += 1
    except Exception:
        site_found = 0

    status_msg = (
        f"каталог готов: {len(simple_res)} простых, {len(custom_res)} под заказ "
        f"(с сайта дополнительно проверено карточек: {site_found})"
    )
    return simple_res, custom_res, status_msg


today_date = date.today()
today_str = today_date.strftime("%Y-%m-%d")
min_recommended_custom_date = today_date + timedelta(days=3)

statuses_list = ["новый", "в работе", "выполнен", "отменён"]
payment_statuses_list = ["не оплачен", "оплачен"]

if "custom_added_simple" not in st.session_state:
    st.session_state.custom_added_simple = {}
if "custom_added_custom" not in st.session_state:
    st.session_state.custom_added_custom = {}

st.markdown(
    """
    <style>
    .stButton > button {
        width: 100%;
        border-radius: 10px;
        padding: 0.55rem 0.8rem;
    }
    .small-edit-label p {
        font-size: 12px !important;
        color: #9ca3af !important;
        margin-bottom: 2px !important;
    }
    .item-price-box {
        background-color: #f9fafb;
        color: #111827;
        border: 1px solid #d1d5db;
        border-radius: 10px;
        padding: 10px 12px;
        margin-bottom: 8px;
    }
    .item-price-box div,
    .item-price-box strong {
        color: #111827 !important;
    }
    @media (prefers-color-scheme: dark) {
        .item-price-box {
            background-color: #1f2937;
            color: #f9fafb;
            border: 1px solid #374151;
        }
        .item-price-box div,
        .item-price-box strong {
            color: #f9fafb !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("вспышка — заказы")

fetched_simple, fetched_custom, catalog_status_msg = fetch_catalog_with_site_sync()
simple_catalog = {**fetched_simple, **st.session_state.custom_added_simple}
custom_catalog = {**fetched_custom, **st.session_state.custom_added_custom}

with st.sidebar:
    st.header("каталог")
    st.caption(catalog_status_msg)
    if st.button("обновить каталог", key="refresh_catalog_btn"):
        fetch_catalog_with_site_sync.clear()
        st.rerun()

    st.divider()
    st.header("добавить позицию")
    new_item_kind = st.selectbox(
        "раздел",
        options=["простые заказы", "заказы под заказ"],
        key="new_item_kind_sel",
    )
    new_item_name = st.text_input(
        "название позиции",
        placeholder="например, эклер фисташка",
        key="new_item_name_inp",
    )
    new_item_price = st.number_input(
        "цена (₽)",
        min_value=1.0,
        max_value=100000.0,
        value=300.0,
        step=10.0,
        key="new_item_price_inp",
    )
    if st.button("добавить позицию", key="add_new_item_btn"):
        clean_name = " ".join((new_item_name or "").strip().lower().split())
        if not clean_name:
            st.error("введите название позиции")
        else:
            if new_item_kind == "простые заказы":
                st.session_state.custom_added_simple[clean_name] = float(new_item_price)
            else:
                st.session_state.custom_added_custom[clean_name] = float(new_item_price)
            st.success(f"добавлено: {clean_name} — {float(new_item_price):.2f} ₽")
            st.rerun()


def normalize_phone(raw_phone):
    """оставляет только цифры для удобного поиска по номеру."""
    return "".join(ch for ch in str(raw_phone or "") if ch.isdigit())


def clean_phone_display(raw_phone):
    """возвращает номер или 'не указан' вместо пустоты и none."""
    val = str(raw_phone or "").strip()
    if not val or val.lower() == "none":
        return "не указан"
    return val


def get_order_created_date(order_row):
    """возвращает дату создания заказа как date."""
    created_raw = str(order_row.get("created_at") or "").strip()
    if created_raw:
        try:
            return datetime.strptime(created_raw[:10], "%Y-%m-%d").date()
        except ValueError:
            pass
    return today_date


def is_short_custom_lead(order_row):
    """проверяет, что в заказе 'под заказ' дата получения меньше чем через 3 дня от создания."""
    if order_row.get("order_kind") != "custom":
        return False
    rec_raw = str(order_row.get("receive_date") or "").strip()
    if not rec_raw:
        return False
    try:
        rec_dt = datetime.strptime(rec_raw[:10], "%Y-%m-%d").date()
    except ValueError:
        return False
    created_dt = get_order_created_date(order_row)
    return (rec_dt - created_dt).days < 3


all_orders = db.get_orders_by_kind(None)
simple_orders = [o for o in all_orders if o.get("order_kind") == "simple"]
custom_orders = [o for o in all_orders if o.get("order_kind") == "custom"]

today_orders = [o for o in all_orders if o.get("receive_date") == today_str]
short_lead_custom_orders = [o for o in custom_orders if is_short_custom_lead(o)]

if short_lead_custom_orders:
    warn_items = "<br>".join(
        [
            f"• заказчик: {o.get('guest_fio') or 'гость'} | тел. заказчика: {clean_phone_display(o.get('customer_phone'))} | "
            f"тел. получателя: {clean_phone_display(o.get('recipient_phone'))} | дата: {o.get('receive_date')} | "
            f"статус: {o.get('status')} — <strong>срок меньше 3 дней: нужно связаться с гостем и предупредить его!</strong>"
            for o in short_lead_custom_orders
        ]
    )
    st.markdown(
        f"""
        <div style="background-color:#fff1f2;border:1.5px solid #fda4af;color:#881337;
                    padding:12px;border-radius:12px;margin-bottom:12px;">
            <strong>срочно! заказы «под заказ» со сроком меньше 3 дней ({len(short_lead_custom_orders)}): нужно связаться с гостем и предупредить его!</strong><br>
            {warn_items}
        </div>
        """,
        unsafe_allow_html=True,
    )

if today_orders:
    today_lines = "<br>".join(
        [
            f"• заказчик: {o.get('guest_fio') or 'гость'} | тел. заказчика: {clean_phone_display(o.get('customer_phone'))} | "
            f"тел. получателя: {clean_phone_display(o.get('recipient_phone'))} | {o['item_name']} ({o['quantity']} шт.) | "
            f"{o['delivery_type']} ({o['delivery_address']}, оплата: {o['payment_status']}) | статус: {o['status']}"
            for o in today_orders
        ]
    )
    st.markdown(
        f"""
        <div style="background-color:#fff1f2;border:1.5px solid #fda4af;color:#881337;
                    padding:12px;border-radius:12px;margin-bottom:14px;">
            <strong>сегодня ({today_str}) заказов к получению: {len(today_orders)}</strong><br>
            {today_lines}
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    st.info(f"на сегодня ({today_str}) заказов к получению нет")


def style_cells_by_status(df_view):
    """мягко и аккуратно подсвечивает ячейки статусов, оплаты и сегодняшней даты."""
    styles = pd.DataFrame("", index=df_view.index, columns=df_view.columns)

    status_colors = {
        "новый": (
            "background-color: #fef9c3; color: #713f12; font-weight: 600; "
            "border-left: 3px solid #eab308;"
        ),
        "в работе": (
            "background-color: #e0f2fe; color: #0c4a6e; font-weight: 600; "
            "border-left: 3px solid #0ea5e9;"
        ),
        "выполнен": (
            "background-color: #dcfce7; color: #14532d; font-weight: 600; "
            "border-left: 3px solid #22c55e;"
        ),
        "отменён": (
            "background-color: #ffe4e6; color: #881337; font-weight: 600; "
            "border-left: 3px solid #f43f5e;"
        ),
    }
    payment_colors = {
        "оплачен": (
            "background-color: #d1fae5; color: #064e3b; font-weight: 600; "
            "border-left: 3px solid #10b981;"
        ),
        "не оплачен": (
            "background-color: #ffedd5; color: #7c2d12; font-weight: 600; "
            "border-left: 3px solid #fb923c;"
        ),
    }

    for idx in df_view.index:
        st_val = str(df_view.loc[idx, "status"]).strip().lower() if "status" in df_view.columns else ""
        if st_val in status_colors and "status" in styles.columns:
            styles.loc[idx, "status"] = status_colors[st_val]

        pay_val = (
            str(df_view.loc[idx, "payment_status"]).strip().lower()
            if "payment_status" in df_view.columns
            else ""
        )
        if pay_val in payment_colors and "payment_status" in styles.columns:
            styles.loc[idx, "payment_status"] = payment_colors[pay_val]

        if "receive_date" in df_view.columns and df_view.loc[idx, "receive_date"] == today_str:
            styles.loc[idx, "receive_date"] = (
                "background-color: #ffe4e6; color: #881337; font-weight: 600; "
                "border-left: 3px solid #f43f5e;"
            )

    return styles


def render_manual_order_form(kind, catalog, default_receive_date, form_key):
    """форма ручного ввода заказчика, получателя и заказа."""
    guest_fio = st.text_input(
        "фио заказчика",
        placeholder="например, иванова анна",
        key=f"fio_{form_key}",
    )
    customer_phone = st.text_input(
        "номер телефона заказчика",
        placeholder="+7914...",
        key=f"cphone_{form_key}",
    )
    recipient_phone = st.text_input(
        "номер телефона получателя (если есть)",
        placeholder="+7914... или оставить пустым",
        key=f"rphone_{form_key}",
    )

    all_items = list(catalog.keys())
    selected_items = st.multiselect(
        "выберите нужные позиции",
        options=all_items,
        default=[],
        key=f"multi_items_{form_key}",
    )

    items_subtotal = 0.0
    total_qty = 0
    order_lines_text = []

    if selected_items:
        st.markdown("##### выбранные позиции и цены")
        for idx, pos_name in enumerate(selected_items):
            base_price = float(catalog.get(pos_name, 0.0))
            min_qty = 20 if (kind == "custom" and "от 20 шт" in pos_name) else 1

            c_left, c_right = st.columns([2, 1])
            with c_left:
                st.markdown(
                    f"""
                    <div class="item-price-box">
                        <div><strong>{pos_name}</strong></div>
                        <div>цена за шт.: <strong>{base_price:.2f} ₽</strong></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with c_right:
                pos_qty = st.number_input(
                    f"кол-во ({pos_name[:18]})",
                    min_value=min_qty,
                    max_value=500,
                    value=min_qty,
                    key=f"pos_qty_{form_key}_{idx}_{pos_name}",
                )

            line_sum = round(base_price * int(pos_qty), 2)
            st.caption(f"цена по позиции «{pos_name}»: {base_price:.2f} ₽ × {int(pos_qty)} шт. = {line_sum:.2f} ₽")

            items_subtotal = round(items_subtotal + line_sum, 2)
            total_qty += int(pos_qty)
            order_lines_text.append(f"{pos_name} ({int(pos_qty)} шт. — {line_sum:.2f} ₽)")
    else:
        st.info("нажмите на поле выше и выберите нужные позиции")

    extra_fee = st.number_input(
        "доплата (если есть)",
        min_value=0.0,
        value=0.0,
        step=100.0,
        key=f"fee_{form_key}",
    )

    auto_total = round(items_subtotal + float(extra_fee or 0.0), 2)
    st.success(f"итого к оплате (автоподсчёт): {auto_total:.2f} ₽")

    receive_dt = st.date_input(
        "дата получения заказа",
        value=default_receive_date,
        key=f"date_{form_key}",
    )

    delivery_type = st.radio(
        "способ получения",
        options=["самовывоз", "доставка"],
        horizontal=True,
        key=f"deliv_{form_key}",
    )

    delivery_address = ""
    payment_status = "самовывоз"
    if delivery_type == "доставка":
        delivery_address = st.text_input(
            "адрес доставки",
            placeholder="улица, дом, квартира",
            key=f"addr_{form_key}",
        )
        payment_status = st.selectbox(
            "статус оплаты (при доставке)",
            options=payment_statuses_list,
            index=0,
            key=f"pay_{form_key}",
        )

    order_status = st.selectbox(
        "статус заказа",
        options=statuses_list,
        index=0,
        key=f"ostatus_{form_key}",
    )

    comment = st.text_area(
        "комментарий к заказу (если гость указал)",
        placeholder="пожелания, надпись, начинка, фото для фотопечати",
        key=f"comm_{form_key}",
    )

    lead_days = (receive_dt - today_date).days
    short_warning_now = kind == "custom" and lead_days < 3
    if short_warning_now:
        st.error(
            f"внимание! срок меньше 3 дней (дней: {lead_days}) — "
            f"нужно связаться с гостем и предупредить его"
        )

    if st.button("сохранить заказ", key=f"submit_{form_key}"):
        if not guest_fio.strip():
            st.error("укажите фио заказчика")
            return
        if not customer_phone.strip():
            st.error("укажите номер телефона заказчика")
            return
        if not selected_items:
            st.error("выберите хотя бы одну позицию")
            return
        if delivery_type == "доставка" and not delivery_address.strip():
            st.error("при доставке укажите адрес доставки")
            return

        joined_items_name = "; ".join(order_lines_text)
        avg_unit_price = round(items_subtotal / max(total_qty, 1), 2)

        client_id = db.add_client(
            full_name=guest_fio,
            phone=customer_phone,
            email="guest@example.ru",
            company=f"каталог: {kind}",
        )

        _, final_total = db.add_order(
            client_id=client_id,
            order_kind=kind,
            item_name=joined_items_name,
            items_description=joined_items_name,
            quantity=total_qty,
            unit_price=avg_unit_price,
            receive_date=receive_dt.strftime("%Y-%m-%d"),
            customer_phone=customer_phone,
            guest_phone=customer_phone,
            recipient_phone=recipient_phone,
            delivery_type=delivery_type,
            delivery_address=delivery_address,
            payment_status=payment_status,
            comment=comment,
            extra_fee=extra_fee,
            status=order_status,
        )

        if short_warning_now:
            st.error("заказ сохранён. срок меньше 3 дней — нужно связаться с гостем и предупредить его!")
        else:
            st.success("заказ сохранён")

        st.rerun()


def render_phone_status_updater(orders_list, section_key):
    """поиск заказа по номеру заказчика или получателя и быстрое обновление статусов."""
    st.markdown("##### быстрый поиск по номеру для смены статуса и оплаты")
    phone_query = st.text_input(
        "введите номер телефона заказчика или получателя",
        placeholder="например, 9242449155 или +7924...",
        key=f"search_phone_{section_key}",
    )
    clean_q = normalize_phone(phone_query)
    if not clean_q:
        st.caption("введите цифры номера, чтобы высветился заказчик и его заказ")
        return

    matched = [
        o
        for o in orders_list
        if clean_q in normalize_phone(o.get("customer_phone"))
        or clean_q in normalize_phone(o.get("recipient_phone"))
    ]

    if not matched:
        st.warning("по такому номеру заказы не найдены")
        return

    match_labels = {
        f"{o.get('guest_fio') or 'гость'} | заказчик: {clean_phone_display(o.get('customer_phone'))} | получатель: {clean_phone_display(o.get('recipient_phone'))} | {o.get('item_name')} | дата: {o.get('receive_date')} | статус: {o.get('status')}": o
        for o in matched
    }
    chosen_match_label = st.selectbox(
        "найденные записи (высветились по номеру)",
        list(match_labels.keys()),
        key=f"match_sel_{section_key}",
    )
    target_order = match_labels[chosen_match_label]

    st.write(
        f"заказчик: **{target_order.get('guest_fio')}** | тел. заказчика: **{clean_phone_display(target_order.get('customer_phone'))}** | "
        f"тел. получателя: **{clean_phone_display(target_order.get('recipient_phone'))}** | дата: **{target_order.get('receive_date')}** | "
        f"статус: **{target_order.get('status')}** | оплата: **{target_order.get('payment_status')}**"
    )

    cur_st_idx = (
        statuses_list.index(target_order.get("status"))
        if target_order.get("status") in statuses_list
        else 0
    )
    cur_pay_idx = (
        payment_statuses_list.index(target_order.get("payment_status"))
        if target_order.get("payment_status") in payment_statuses_list
        else 0
    )

    new_st = st.selectbox("новый статус заказа", statuses_list, index=cur_st_idx, key=f"q_st_{section_key}")
    new_pay = st.selectbox(
        "новый статус оплаты (при доставке)",
        payment_statuses_list,
        index=cur_pay_idx,
        key=f"q_pay_{section_key}",
    )

    if st.button("обновить статус и оплату", key=f"q_btn_{section_key}"):
        db.update_order_status(target_order["id"], new_st)
        db.update_payment_status(target_order["id"], new_pay)
        st.success(f"обновлено: статус «{new_st}», оплата «{new_pay}»")
        st.rerun()


def render_bottom_edit_with_password(orders_list, section_key):
    """кнопка/чекбокс редактировать заказ под табличкой маленьким шрифтом и сохранение по паролю."""
    if not orders_list:
        return

    st.markdown('<div class="small-edit-label">', unsafe_allow_html=True)
    edit_mode = st.checkbox("редактировать заказ", value=False, key=f"edit_toggle_{section_key}")
    st.markdown("</div>", unsafe_allow_html=True)

    if not edit_mode:
        return

    record_map = {
        f"{o.get('guest_fio') or 'гость'} | заказчик: {clean_phone_display(o.get('customer_phone'))} | получатель: {clean_phone_display(o.get('recipient_phone'))} | {o.get('item_name')} | дата: {o.get('receive_date')}": o
        for o in orders_list
    }
    selected_rec_label = st.selectbox(
        "выберите заказ для редактирования",
        list(record_map.keys()),
        key=f"edit_pick_{section_key}",
    )
    rec = record_map[selected_rec_label]

    ed_fio = st.text_input("фио заказчика", value=str(rec.get("guest_fio") or ""), key=f"ed_fio_{section_key}")
    ed_cust_phone = st.text_input(
        "номер телефона заказчика",
        value="" if clean_phone_display(rec.get("customer_phone")) == "не указан" else str(rec.get("customer_phone") or ""),
        key=f"ed_cphone_{section_key}",
    )
    ed_rec_phone = st.text_input(
        "номер телефона получателя",
        value="" if clean_phone_display(rec.get("recipient_phone")) == "не указан" else str(rec.get("recipient_phone") or ""),
        key=f"ed_rphone_{section_key}",
    )
    ed_item = st.text_input("позиция", value=str(rec.get("item_name") or ""), key=f"ed_item_{section_key}")
    ed_qty = st.number_input(
        "количество",
        min_value=1,
        max_value=500,
        value=int(rec.get("quantity") or 1),
        key=f"ed_qty_{section_key}",
    )

    try:
        parsed_rec_date = datetime.strptime(str(rec.get("receive_date"))[:10], "%Y-%m-%d").date()
    except ValueError:
        parsed_rec_date = today_date

    ed_date = st.date_input("дата получения", value=parsed_rec_date, key=f"ed_date_{section_key}")

    deliv_options = ["самовывоз", "доставка"]
    ed_deliv_idx = deliv_options.index(rec.get("delivery_type")) if rec.get("delivery_type") in deliv_options else 0
    ed_deliv = st.radio("способ получения", options=deliv_options, index=ed_deliv_idx, horizontal=True, key=f"ed_deliv_{section_key}")

    ed_addr = ""
    ed_pay = "самовывоз"
    if ed_deliv == "доставка":
        ed_addr = st.text_input(
            "адрес доставки",
            value="" if rec.get("delivery_address") == "самовывоз" else str(rec.get("delivery_address") or ""),
            key=f"ed_addr_{section_key}",
        )
        ed_pay_idx = payment_statuses_list.index(rec.get("payment_status")) if rec.get("payment_status") in payment_statuses_list else 0
        ed_pay = st.selectbox("статус оплаты", options=payment_statuses_list, index=ed_pay_idx, key=f"ed_pay_{section_key}")

    ed_st_idx = statuses_list.index(rec.get("status")) if rec.get("status") in statuses_list else 0
    ed_status = st.selectbox("статус заказа", options=statuses_list, index=ed_st_idx, key=f"ed_st_{section_key}")

    ed_comment = st.text_area(
        "комментарий к заказу",
        value="" if rec.get("comment") == "нет комментария" else str(rec.get("comment") or ""),
        key=f"ed_comm_{section_key}",
    )

    entered_pwd = st.text_input(
        "введите пароль для сохранения изменений",
        type="password",
        placeholder="пароль",
        key=f"ed_pwd_{section_key}",
    )

    if st.button("сохранить", key=f"ed_save_{section_key}"):
        if entered_pwd != edit_password_secret:
            st.error("неверный пароль — изменения не сохранены")
            return
        if not ed_fio.strip():
            st.error("укажите фио заказчика")
            return
        if not ed_cust_phone.strip():
            st.error("укажите номер телефона заказчика")
            return
        if ed_deliv == "доставка" and not ed_addr.strip():
            st.error("при доставке укажите адрес доставки")
            return

        db.update_order_details(
            order_id=rec["id"],
            client_id=rec.get("client_id"),
            guest_fio=ed_fio,
            customer_phone=ed_cust_phone,
            recipient_phone=ed_rec_phone,
            item_name=ed_item,
            quantity=ed_qty,
            receive_date=ed_date.strftime("%Y-%m-%d"),
            delivery_type=ed_deliv,
            delivery_address=ed_addr,
            payment_status=ed_pay,
            comment=ed_comment,
            status=ed_status,
        )
        st.success("изменения сохранены")
        st.rerun()


def render_section_block(title, orders_list, kind, catalog, default_receive_date, section_key):
    """блок раздела с каталогом, выбором позиций и цветными ячейками."""
    st.subheader(title)

    new_count = sum(1 for o in orders_list if o.get("status") == "новый")
    m1, m2 = st.columns(2)
    m1.metric("заказов", len(orders_list))
    m2.metric("новых", new_count)

    with st.expander(f"вбить заказчика и заказ вручную ({title})", expanded=False):
        render_manual_order_form(kind, catalog, default_receive_date, section_key)

    render_phone_status_updater(orders_list, section_key)

    st.markdown(f"#### заказы — {title}")
    if orders_list:
        enriched = []
        for o in orders_list:
            row_copy = dict(o)
            row_copy["customer_phone"] = clean_phone_display(o.get("customer_phone"))
            row_copy["recipient_phone"] = clean_phone_display(o.get("recipient_phone"))
            short_flag = is_short_custom_lead(o)
            row_copy["предупреждение"] = (
                "меньше 3 дней! связаться с гостем и предупредить"
                if short_flag
                else "в норме"
            )
            enriched.append(row_copy)

        display_cols = [
            "guest_fio",
            "customer_phone",
            "recipient_phone",
            "item_name",
            "quantity",
            "receive_date",
            "предупреждение",
            "delivery_type",
            "delivery_address",
            "payment_status",
            "comment",
            "status",
        ]
        df = pd.DataFrame(enriched)
        available_cols = [c for c in display_cols if c in df.columns]
        df_view = df[available_cols]
        styled_df = df_view.style.apply(style_cells_by_status, axis=None)
        st.dataframe(styled_df, use_container_width=True)

        render_bottom_edit_with_password(orders_list, section_key)
    else:
        st.info(f"пока нет записей в разделе «{title}»")


tab_simple, tab_custom = st.tabs(["простые заказы", "заказы под заказ"])

with tab_simple:
    render_section_block(
        title="простые заказы",
        orders_list=simple_orders,
        kind="simple",
        catalog=simple_catalog,
        default_receive_date=today_date,
        section_key="simple_sec",
    )

with tab_custom:
    st.caption(
        f"срок готовки под заказ — от 3 дней (рекомендуемая дата с {min_recommended_custom_date.strftime('%Y-%m-%d')}). "
        f"если меньше 3 дней — красное предупреждение связаться с гостем."
    )
    render_section_block(
        title="заказы под заказ",
        orders_list=custom_orders,
        kind="custom",
        catalog=custom_catalog,
        default_receive_date=min_recommended_custom_date,
        section_key="custom_sec",
    )