from datetime import datetime, timedelta, timezone

import sqlalchemy as sa
from flask import flash, redirect, url_for
from flask_admin import Admin, AdminIndexView, expose
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user

from app import db
from app.posts.models import Comment, Post, Tag
from app.users.models import Notification, User


class AdminAccessMixin:
    def is_accessible(self):
        return bool(
            current_user.is_authenticated and getattr(current_user, "is_admin", False)
        )

    def _handle_view(self, name, **kwargs):
        if not self.is_accessible():
            if not current_user.is_authenticated:
                return redirect(url_for("users.login", next=url_for("admin.index")))
            flash("Доступ дозволено лише адміністраторам.", "danger")
            return redirect(url_for("posts.all_posts"))
        return super()._handle_view(name, **kwargs)


class FilamentDashboardView(AdminAccessMixin, AdminIndexView):
    @expose("/")
    def index(self):
        total_users = db.session.scalar(sa.select(sa.func.count()).select_from(User)) or 0
        total_posts = db.session.scalar(sa.select(sa.func.count()).select_from(Post)) or 0
        active_posts = (
            db.session.scalar(
                sa.select(sa.func.count()).select_from(Post).where(Post.is_active.is_(True))
            )
            or 0
        )
        total_comments = (
            db.session.scalar(sa.select(sa.func.count()).select_from(Comment)) or 0
        )
        unread_notifications = (
            db.session.scalar(
                sa.select(sa.func.count())
                .select_from(Notification)
                .where(Notification.is_read.is_(False))
            )
            or 0
        )

        cat_rows = db.session.execute(
            sa.select(
                sa.func.coalesce(Post.category, "other"),
                sa.func.count(Post.id),
            ).group_by(sa.func.coalesce(Post.category, "other"))
        ).all()
        category_labels = [row[0] for row in cat_rows]
        category_values = [int(row[1]) for row in cat_rows]

        now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
        start_day = (now_naive - timedelta(days=6)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        recent_posts = db.session.scalars(
            sa.select(Post).where(Post.posted >= start_day)
        ).all()

        day_buckets = {}
        day_labels = []
        for i in range(6, -1, -1):
            day = (now_naive - timedelta(days=i)).date()
            key = day.isoformat()
            day_buckets[key] = 0
            day_labels.append(day.strftime("%d.%m"))

        for post in recent_posts:
            if post.posted:
                key = post.posted.date().isoformat()
                if key in day_buckets:
                    day_buckets[key] += 1

        daily_post_counts = [day_buckets[key] for key in day_buckets]

        latest_posts = db.session.scalars(
            sa.select(Post).order_by(Post.posted.desc()).limit(6)
        ).all()
        latest_users = db.session.scalars(
            sa.select(User).order_by(User.id.desc()).limit(6)
        ).all()

        return self.render(
            "admin/filament_index.html",
            total_users=total_users,
            total_posts=total_posts,
            active_posts=active_posts,
            total_comments=total_comments,
            unread_notifications=unread_notifications,
            category_labels=category_labels,
            category_values=category_values,
            day_labels=day_labels,
            daily_post_counts=daily_post_counts,
            latest_posts=latest_posts,
            latest_users=latest_users,
        )


class UserAdminView(AdminAccessMixin, ModelView):
    column_list = ["id", "username", "email", "role", "last_seen"]
    column_searchable_list = ["username", "email", "role"]
    column_filters = ["role"]
    column_editable_list = ["role"]
    form_columns = ["username", "email", "role", "about_me", "avatar"]


class PostAdminView(AdminAccessMixin, ModelView):
    column_list = ["id", "title", "category", "is_active", "posted", "user"]
    column_searchable_list = ["title", "content", "category"]
    column_filters = ["is_active", "category"]
    column_editable_list = ["is_active", "category"]
    form_columns = [
        "title",
        "content",
        "category",
        "is_active",
        "posted",
        "user",
        "tags",
    ]


class CommentAdminView(AdminAccessMixin, ModelView):
    column_list = ["id", "body", "created_at", "author", "post"]
    column_searchable_list = ["body"]
    form_columns = ["body", "author", "post"]


class TagAdminView(AdminAccessMixin, ModelView):
    column_list = ["id", "name"]
    column_searchable_list = ["name"]
    form_columns = ["name"]


class NotificationAdminView(AdminAccessMixin, ModelView):
    column_list = ["id", "kind", "recipient", "actor", "post", "is_read", "created_at"]
    column_filters = ["kind", "is_read"]
    column_editable_list = ["is_read"]
    form_columns = ["kind", "recipient", "actor", "post", "is_read"]


admin_panel = Admin(
    name="Filament Admin",
    index_view=FilamentDashboardView(name="Огляд"),
)


def init_admin(app):
    admin_panel.init_app(app)
    admin_panel.add_view(UserAdminView(User, db.session, name="Користувачі"))
    admin_panel.add_view(PostAdminView(Post, db.session, name="Пости"))
    admin_panel.add_view(CommentAdminView(Comment, db.session, name="Коментарі"))
    admin_panel.add_view(TagAdminView(Tag, db.session, name="Теги"))
    admin_panel.add_view(
        NotificationAdminView(Notification, db.session, name="Сповіщення")
    )