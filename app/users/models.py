from datetime import datetime, timezone
from typing import Optional

import sqlalchemy as sa
from flask_login import UserMixin
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app import bcrypt, db, login_manager


@login_manager.user_loader
def user_loader(user_id):
    return db.session.get(User, int(user_id))


follows = db.Table(
    'follows',
    db.Column('follower_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
    db.Column('followed_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
)


class User(db.Model, UserMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(sa.String(50), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(sa.String(120), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    posts: Mapped[list["Post"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    role: Mapped[str] = mapped_column(
        sa.String(20), default='user', server_default='user'
    )
    about_me: Mapped[Optional[str]] = mapped_column(sa.String(300))
    avatar: Mapped[str] = mapped_column(
        sa.String(120), default='default.png', server_default='default.png'
    )
    last_seen: Mapped[Optional[datetime]] = mapped_column(
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )

    followed: Mapped[list["User"]] = relationship(
        secondary=follows,
        primaryjoin=lambda: User.id == follows.c.follower_id,
        secondaryjoin=lambda: User.id == follows.c.followed_id,
        back_populates="followers",
    )
    followers: Mapped[list["User"]] = relationship(
        secondary=follows,
        primaryjoin=lambda: User.id == follows.c.followed_id,
        secondaryjoin=lambda: User.id == follows.c.follower_id,
        back_populates="followed",
    )

    def __repr__(self):
        return f"User('{self.email}')"

    @staticmethod
    def hash_password(password):
        return bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        try:
            return bcrypt.check_password_hash(self.password, password)
        except ValueError:
            return False

    @property
    def is_admin(self):
        return self.role == 'admin'

    def is_following(self, user):
        return user in self.followed

    def follow(self, user):
        if user.id != self.id and not self.is_following(user):
            self.followed.append(user)

    def unfollow(self, user):
        if self.is_following(user):
            self.followed.remove(user)

    def followed_posts(self):
        """Запит стрічки: пости підписок і власні."""
        from app.posts.models import Post

        followed_ids = sa.select(follows.c.followed_id).where(
            follows.c.follower_id == self.id
        )
        return (
            sa.select(Post)
            .where(
                sa.or_(
                    Post.user_id.in_(followed_ids),
                    Post.user_id == self.id,
                )
            )
            .order_by(Post.posted.desc())
        )


class Notification(db.Model):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    post_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("posts.id", ondelete="CASCADE"), nullable=True
    )
    kind: Mapped[str] = mapped_column(sa.String(20), nullable=False)  # "follow", "like", "comment"
    is_read: Mapped[bool] = mapped_column(
        default=False, server_default=sa.false(), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        index=True,
    )

    recipient: Mapped["User"] = relationship(
        foreign_keys=[recipient_id],
        backref=db.backref("notifications", lazy="dynamic", cascade="all, delete-orphan"),
    )
    actor: Mapped[Optional["User"]] = relationship(foreign_keys=[actor_id])
    post: Mapped[Optional["Post"]] = relationship()


def create_notification(
    recipient_id: int,
    actor_id: int | None,
    kind: str,
    post_id: int | None = None,
):
    if actor_id is not None and recipient_id == actor_id:
        return None
    notif = Notification(
        recipient_id=recipient_id,
        actor_id=actor_id,
        kind=kind,
        post_id=post_id,
    )
    db.session.add(notif)
    return notif