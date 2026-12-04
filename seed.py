import os
import random
from datetime import datetime, timedelta

from PIL import Image, ImageDraw, ImageFont

from app import create_app, db
from app.users.models import User
from app.posts.models import Post, Tag, Comment

app = create_app(os.getenv('FLASK_ENV', 'development'))

USERS = [
    ('Olena_K', 'Frontend-розробниця, люблю чисті інтерфейси та каву.', '#e76f51'),
    ('Taras.dev', 'Backend на Python. Flask, SQL і трохи DevOps.', '#2a9d8f'),
    ('Marta_Lviv', 'UX/UI дизайнерка зі Львова. Малюю, тестую, ітерую.', '#8e5ea2'),
    ('Andriy_UX', 'Досліджую поведінку користувачів. Продукт понад усе.', '#3d5a80'),
    ('Sofia_Data', 'Дані, графіки й трохи магії Python.', '#e9c46a'),
    ('Max_Backend', 'API, бази даних і безпека вебзастосунків.', '#6d6875'),
]

POSTS = [
    ('Чому я обрала Flask для навчання', 'Flask мінімалістичний: видно, як працює веб під капотом. Blueprints допомагають розбити проєкт на модулі, а SQLAlchemy робить роботу з базою зручною.', 'tech', ['flask', 'python']),
    ('5 порад по роботі з Git у команді', 'Дрібні коміти, зрозумілі повідомлення, окремі гілки для кожної фічі й обовʼязковий code review. Це економить купу часу.', 'tech', ['git', 'teamwork']),
    ('Адаптивний дизайн без болю', 'Починайте з мобільної версії. Bootstrap-сітка закриває 90% потреб, а решту дороблюють кілька медіазапитів.', 'publication', ['css', 'design']),
    ('Новини: вийшла нова версія Python', 'У свіжому релізі покращили швидкодію та повідомлення про помилки. Оновлення варто протестувати у віртуальному середовищі.', 'news', ['python', 'news']),
    ('Як я вчила SQL на реальних даних', 'Найкраще працює практика: беріть власний проєкт, пишіть запити до своєї бази й перевіряйте план виконання.', 'publication', ['sql', 'learning']),
    ('UX-помилки, які дратують усіх', 'Складні форми, непомітні кнопки, відсутність повідомлень про помилки. Перевірте свій сайт на ці три пункти.', 'publication', ['design', 'ux']),
    ('Безпека вебзастосунку: мінімум', 'CSRF-токени, хешування паролів, валідація завантажень і параметризовані запити. Без цього не варто виходити в продакшн.', 'tech', ['security', 'flask']),
    ('Мій перший pet-проєкт', 'Почала з простого блогу, а закінчила соціальною мережею з підписками й стрічкою. Головне почати.', 'other', ['learning', 'pet-project']),
    ('Chart.js за 10 хвилин', 'Підключаєте скрипт, даєте масив даних і отримуєте гарний графік. Ідеально для дашбордів адмінки.', 'tech', ['javascript', 'charts']),
    ('Дайджест тижня', 'Цього тижня: нові інструменти для тестування, цікаві статті про доступність і кілька вдалих open-source релізів.', 'news', ['news', 'digest']),
    ('Pytest проти страху рефакторингу', 'Коли є тести, змінювати код не страшно. Почніть з тестів на головні маршрути вашого застосунку.', 'tech', ['python', 'testing']),
    ('Кольорові теми на сайті', 'Темна й світла тема на куках працює просто й надійно. Користувач вибирає один раз, а сайт памʼятає.', 'publication', ['css', 'ux']),
    ('Як не перегоріти на навчанні', 'Робіть перерви, святкуйте маленькі перемоги і не порівнюйте себе з іншими. Прогрес накопичується непомітно.', 'other', ['learning']),
    ('REST API: коди відповідей', '200 для успіху, 201 для створення, 400 для поганого запиту, 404 для відсутнього ресурсу. Дотримуйтесь, і клієнтам буде легше.', 'tech', ['api', 'python']),
]

COMMENTS = [
    'Дуже корисно, дякую!', 'Повністю погоджуюсь.', 'Цікава думка, а як щодо тестів?',
    'Зберегла собі в закладки.', 'Круто написано!', 'Добре, що ви про це розповіли.',
    'Було б цікаво почитати продовження.',
]


def make_avatar(username, color):
    folder = os.path.join(app.root_path, 'static', 'uploads', 'avatars')
    os.makedirs(folder, exist_ok=True)
    filename = f'seed_{username.lower().replace(".", "_")}.png'
    img = Image.new('RGB', (256, 256), color)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=120)
    except TypeError:
        font = ImageFont.load_default()
    try:
        draw.text((128, 128), username[0].upper(), fill='white', font=font, anchor='mm')
    except ValueError:
        draw.text((110, 100), username[0].upper(), fill='white', font=font)
    img.save(os.path.join(folder, filename), 'PNG')
    return filename


def get_tag(name):
    tag = db.session.scalar(db.select(Tag).where(Tag.name == name))
    if not tag:
        tag = Tag(name=name)
        db.session.add(tag)
    return tag


with app.app_context():
    if db.session.scalar(db.select(User).where(User.username == USERS[0][0])):
        print('Тестові дані вже існують. Нічого не робимо.')
        raise SystemExit

    random.seed(7)
    seeded = []
    for username, about, color in USERS:
        user = User(
            username=username,
            email=f'{username.lower().replace(".", "_")}@example.com',
            password=User.hash_password('Test1234'),
            about_me=about,
            avatar=make_avatar(username, color),
            last_seen=datetime.utcnow() - timedelta(minutes=random.choice([1, 2, 30, 300, 1500])),
        )
        db.session.add(user)
        seeded.append(user)
    db.session.commit()

    now = datetime.utcnow()
    posts = []
    for i, (title, content, category, tags) in enumerate(POSTS):
        post = Post(
            title=title, content=content, category=category, is_active=True,
            posted=now - timedelta(hours=random.randint(1, 240)),
            user_id=seeded[i % len(seeded)].id,
            tags=[get_tag(t) for t in tags],
        )
        db.session.add(post)
        posts.append(post)
    db.session.commit()

    for u in seeded:
        for other in random.sample(seeded, 3):
            u.follow(other)

    me = db.session.scalar(db.select(User).where(User.role == 'admin')) \
        or db.session.scalar(db.select(User).where(User.email.notlike('%@example.com')))
    if me:
        for u in seeded[:3]:
            me.follow(u)
        for u in seeded[:4]:
            u.follow(me)

    everyone = seeded + ([me] if me else [])
    for post in posts:
        post.liked_by = random.sample(everyone, random.randint(1, min(4, len(everyone))))
        for _ in range(random.randint(0, 3)):
            db.session.add(Comment(
                body=random.choice(COMMENTS), post_id=post.id,
                user_id=random.choice(everyone).id,
                created_at=post.posted + timedelta(hours=random.randint(1, 20))))

    db.session.commit()
    print(f'Готово: {len(seeded)} користувачів, {len(posts)} постів.')
    print('Пароль усіх тестових акаунтів: Test1234')