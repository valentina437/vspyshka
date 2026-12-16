import random
from datetime import datetime, timedelta
import database as db

clients_data = [
    ("алексей смирнов", "+79147011234", "a.smirnov@mail.ru", "кофейня «вспышка»"),
    ("елена ковалёва", "+79025558910", "elena.kovaleva@yandex.ru", "пекарня «тёплый хлеб»"),
    ("дмитрий новиков", "+79243204418", "d.novikov@bk.ru", "студия «артлайн»"),
    ("анна морозова", "+79146809102", "morozova.ap@gmail.com", "цветочная лавка «лепесток»"),
    ("игорь волков", "+79084412377", "volkov.igor@list.ru", "сервис «авторитм»"),
    ("наталья лебедева", "+79149123045", "n.lebedeva@yandex.ru", "кофейня «утро»"),
    ("артём соколов", "+79502116789", "artem.sokolov@mail.ru", "доставка «свежий маркет»"),
    ("татьяна павлова", "+79147731954", "t.pavlova@inbox.ru", "салон «красота и стиль»"),
    ("максим зайцев", "+79248095211", "zaytsev.max@gmail.com", "магазин «книжный уголок»"),
    ("ольга романова", "+79024887630", "o.romanova@yandex.ru", "кондитерская «сладкий дом»"),
    ("сергей егоров", "+79143340892", "egorov.sergey@mail.ru", "мастерская «дело техники»"),
    ("мария кузнецова", "+79089901463", "m.kuznetsova@gmail.com", "студия «баланс»"),
    ("константин попов", "+79246152980", "k.popov@bk.ru", "барбершоп «бородач»"),
    ("дарья васильева", "+79145028317", "d.vasilieva@yandex.ru", "агентство «медиапро»"),
    ("павел фёдоров", "+79507406125", "fedorov.pavel@mail.ru", "лавка «поляна»"),
]

items_catalog = [
    ("крафтовые стаканчики 250 мл (500 шт.)", 4200.0),
    ("зерновой кофе эспрессо-бленд (3 кг)", 6900.0),
    ("сиропы для кофе (6 бут.)", 3600.0),
    ("упаковка для выпечки (300 шт.)", 3150.0),
    ("настройка таблицы и выгрузки продаж", 8500.0),
    ("оформление прайс-листа и карточек", 5400.0),
    ("чековая лента и расходники (1 коробка)", 2400.0),
    ("сопровождение клиентской базы (1 мес.)", 7000.0),
    ("визитки и сертификаты (200 шт.)", 2900.0),
    ("печать меню и тейбл-тентов", 3800.0),
]

statuses = ["новый", "в работе", "выполнен", "отменён"]


def seed_db(force=False):
    """заполняет базу 15 клиентами и 30 заказами."""
    db.init_db()
    if not force and db.get_clients_count() > 0:
        return False

    if force:
        with db.get_connection() as conn:
            conn.execute("delete from orders;")
            conn.execute("delete from clients;")
            conn.execute("delete from sqlite_sequence where name in ('clients', 'orders');")
            conn.commit()

    client_ids = [db.add_client(*c) for c in clients_data]
    rng = random.Random(2026)
    now = datetime.now()

    for _ in range(30):
        chosen = rng.sample(items_catalog, k=rng.choice([1, 2]))
        desc = "; ".join(x[0] for x in chosen)
        total = sum(x[1] for x in chosen)
        dt = (now - timedelta(days=rng.randint(0, 29), hours=rng.randint(0, 8))).strftime("%Y-%m-%d %H:%M")
        status = rng.choices(statuses, weights=[0.25, 0.25, 0.4, 0.1], k=1)[0]
        db.add_order(rng.choice(client_ids), desc, total, status, dt)

    return True


if __name__ == "__main__":
    seed_db(force=True)
    print("заполнено: 15 клиентов и 30 заказов.")