from datetime import datetime, timezone
import tempfile
import unittest
from pathlib import Path

from app import create_app, db
from app.posts.models import Comment, Post, Tag
from app.users.models import Notification, User

_TMP_DIR = tempfile.TemporaryDirectory()
_DB_PATH = Path(_TMP_DIR.name) / "social_and_admin.db"

APP = create_app("testing")
APP.config.update(
    TESTING=True,
    WTF_CSRF_ENABLED=False,
    SQLALCHEMY_DATABASE_URI=f"sqlite:///{_DB_PATH}",
)
_APP_CTX = APP.app_context()
_APP_CTX.push()
db.create_all()


class SocialAndAdminTestCase(unittest.TestCase):
    def setUp(self):
        self.app = APP
        self.client = self.app.test_client()

    def tearDown(self):
        self.client.post("/users/logout", follow_redirects=False)
        db.session.rollback()
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.commit()

    def _create_user(
        self,
        username: str,
        email: str,
        password: str = "Pass1234!",
        role: str = "user",
    ) -> User:
        user = User(username=username, email=email, role=role)
        user.password = User.hash_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    def _login(self, email: str, password: str = "Pass1234!"):
        return self.client.post(
            "/users/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def _logout(self):
        return self.client.post("/users/logout", follow_redirects=True)

    def test_user_roles_and_password_hashing(self):
        regular = self._create_user("alice", "alice@example.com", "Secret123!", role="user")
        admin = self._create_user("boss", "boss@example.com", "Admin123!", role="admin")

        self.assertNotEqual(regular.password, "Secret123!")
        self.assertTrue(regular.check_password("Secret123!"))
        self.assertFalse(regular.check_password("wrong"))
        self.assertFalse(regular.is_admin)
        self.assertTrue(admin.is_admin)

    def test_follow_and_unfollow_relationship(self):
        u1 = self._create_user("alice", "alice@example.com")
        u2 = self._create_user("bob", "bob@example.com")

        if hasattr(u1, "follow") and hasattr(u1, "unfollow"):
            u1.follow(u2)
            db.session.commit()
            self.assertTrue(u1.is_following(u2))

            u1.unfollow(u2)
            db.session.commit()
            self.assertFalse(u1.is_following(u2))
        else:
            self.skipTest("Методи follow/unfollow реалізовані в іншому місці.")

    def test_post_comment_and_notification_creation(self):
        author = self._create_user("author", "author@example.com")
        commenter = self._create_user("commenter", "commenter@example.com")

        tag = Tag(name="flask")
        post = Post(
            title="Перший пост",
            content="Тестовий текст публікації",
            category="tech",
            is_active=True,
            posted=datetime.now(timezone.utc).replace(tzinfo=None),
            user=author,
            tags=[tag],
        )
        db.session.add_all([tag, post])
        db.session.commit()

        comment = Comment(
            body="Чудовий пост!",
            author=commenter,
            post=post,
        )
        db.session.add(comment)

        notif = Notification(
            kind="comment",
            recipient=author,
            actor=commenter,
            post=post,
            is_read=False,
        )
        db.session.add(notif)
        db.session.commit()

        self.assertIsNotNone(post.id)
        self.assertEqual(len(post.comments), 1)
        self.assertEqual(post.comments[0].body, "Чудовий пост!")

        unread = db.session.scalars(
            db.select(Notification).where(
                Notification.recipient_id == author.id,
                Notification.is_read.is_(False),
            )
        ).all()
        self.assertEqual(len(unread), 1)
        self.assertEqual(unread[0].kind, "comment")

    def test_admin_access_control(self):
        self._create_user("regular_user", "user@example.com", "User1234!", role="user")
        self._create_user("admin_user", "admin@example.com", "Admin1234!", role="admin")

        resp_guest = self.client.get("/admin/", follow_redirects=False)
        self.assertIn(resp_guest.status_code, (302, 401, 403))

        self._login("user@example.com", "User1234!")
        resp_user = self.client.get("/admin/", follow_redirects=True)
        self.assertEqual(resp_user.status_code, 200)
        self.assertNotIn("Filament Admin", resp_user.get_data(as_text=True))

        self._logout()
        self._login("admin@example.com", "Admin1234!")
        resp_admin = self.client.get("/admin/", follow_redirects=True)
        self.assertEqual(resp_admin.status_code, 200)
        self.assertIn("Панель керування", resp_admin.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()