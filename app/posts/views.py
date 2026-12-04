
import os
import uuid

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from . import post_bp
from app import db
from app.posts.forms import PostForm
from app.posts.models import Post, Tag
from app.users.models import User


ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def save_post_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None

    ext = os.path.splitext(secure_filename(file_storage.filename))[1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        return None

    folder = os.path.join(
        current_app.root_path,
        "static",
        "uploads",
        "posts"
    )

    os.makedirs(folder, exist_ok=True)

    filename = f"{uuid.uuid4().hex}{ext}"
    file_storage.save(os.path.join(folder, filename))

    return filename


def _populate_post_form_choices(form):
    users = db.session.scalars(
        db.select(User).order_by(User.username)
    ).all()

    form.author_id.choices = [
        (user.id, user.username) for user in users
    ]

    tags = db.session.scalars(
        db.select(Tag).order_by(Tag.name)
    ).all()

    form.tags.choices = [
        (tag.id, tag.name) for tag in tags
    ]


@post_bp.route("/")
def all_posts():
    posts = db.session.scalars(
        db.select(Post)
        .where(Post.is_active.is_(True))
        .order_by(Post.posted.desc())
    ).all()

    return render_template(
        "posts.html",
        posts=posts,
        title="Пости"
    )


@post_bp.route("/<int:id>")
def detail_post(id):
    post = db.get_or_404(Post, id)

    return render_template(
        "detail_post.html",
        post=post,
        title=post.title
    )


@post_bp.route("/add", methods=["GET", "POST"])
@login_required
def add_post():
    form = PostForm()
    _populate_post_form_choices(form)

    if request.method == "GET":
        form.author_id.data = current_user.id

    if form.validate_on_submit():
        selected_tags = db.session.scalars(
            db.select(Tag).where(
                Tag.id.in_(form.tags.data or [])
            )
        ).all()

        uploaded_image = save_post_image(form.image.data)

        post = Post(
            title=form.title.data,
            content=form.content.data,
            is_active=form.is_active.data,
            posted=form.publish_date.data or db.func.now(),
            category=form.category.data,
            user_id=form.author_id.data or current_user.id,
            image=uploaded_image,
            tags=list(selected_tags)
        )

        db.session.add(post)
        db.session.commit()

        flash("Пост успішно створено.", "success")

        return redirect(
            url_for("posts.detail_post", id=post.id)
        )

    return render_template(
        "add_post.html",
        form=form,
        heading="Новий пост",
        title="Новий пост"
    )


@post_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
def update_post(id):
    post = db.get_or_404(Post, id)
    form = PostForm(obj=post)

    _populate_post_form_choices(form)

    if request.method == "GET":
        form.author_id.data = post.user_id

        if post.posted:
            form.publish_date.data = post.posted

        form.tags.data = [
            tag.id for tag in post.tags
        ]

    if form.validate_on_submit():
        post.title = form.title.data
        post.content = form.content.data
        post.is_active = form.is_active.data

        if form.publish_date.data:
            post.posted = form.publish_date.data

        post.category = form.category.data

        if form.author_id.data:
            post.user_id = form.author_id.data

        uploaded_image = save_post_image(form.image.data)

        if uploaded_image:
            post.image = uploaded_image

        selected_tags = db.session.scalars(
            db.select(Tag).where(
                Tag.id.in_(form.tags.data or [])
            )
        ).all()

        post.tags = list(selected_tags)

        db.session.commit()

        flash("Пост оновлено.", "success")

        return redirect(
            url_for("posts.detail_post", id=post.id)
        )

    return render_template(
        "add_post.html",
        form=form,
        post=post,
        heading="Редагувати пост",
        title="Редагувати пост"
    )


@post_bp.route("/<int:id>/delete", methods=["POST"])
@login_required
def delete_post(id):
    post = db.get_or_404(Post, id)

    db.session.delete(post)
    db.session.commit()

    flash("Пост видалено.", "info")

    return redirect(
        url_for("posts.all_posts")
    )
