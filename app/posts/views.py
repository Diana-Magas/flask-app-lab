import os
import uuid

from flask import (
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from . import post_bp
from app import db
from app.posts.forms import CommentForm, PostForm
from app.posts.models import Comment, Post, Tag, bookmarks, likes
from app.users.models import User, create_notification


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
        "posts",
    )
    os.makedirs(folder, exist_ok=True)

    filename = f"{uuid.uuid4().hex}{ext}"
    file_storage.save(os.path.join(folder, filename))
    return filename


def _populate_post_form_choices(form):
    users = db.session.scalars(
        db.select(User).order_by(User.username)
    ).all()
    form.author_id.choices = [(user.id, user.username) for user in users]

    tags = db.session.scalars(
        db.select(Tag).order_by(Tag.name)
    ).all()
    form.tags.choices = [(tag.id, tag.name) for tag in tags]


def _get_liked_post_ids() -> set[int]:
    if not current_user.is_authenticated:
        return set()
    stmt = db.select(likes.c.post_id).where(likes.c.user_id == current_user.id)
    return set(db.session.scalars(stmt).all())


def _get_bookmarked_post_ids() -> set[int]:
    if not current_user.is_authenticated:
        return set()
    stmt = db.select(bookmarks.c.post_id).where(bookmarks.c.user_id == current_user.id)
    return set(db.session.scalars(stmt).all())


def _serialize_comment(comment: Comment) -> dict:
    author_username = comment.author.username if comment.author else "Користувач"
    can_delete = bool(
        current_user.is_authenticated
        and (
            comment.user_id == current_user.id
            or (comment.post and comment.post.user_id == current_user.id)
        )
    )
    return {
        "id": comment.id,
        "body": comment.body,
        "created_at": comment.created_at.strftime("%d.%m.%Y %H:%M") if comment.created_at else "",
        "author_username": author_username,
        "author_url": url_for("users.public_profile", username=author_username)
        if comment.author
        else None,
        "delete_url": url_for("posts.delete_comment", comment_id=comment.id)
        if can_delete
        else None,
    }


@post_bp.route("/")
def all_posts():
    q = (request.args.get("q") or "").strip()

    stmt = (
        db.select(Post)
        .outerjoin(Post.tags)
        .where(Post.is_active.is_(True))
    )

    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(
            db.or_(
                Post.title.ilike(pattern),
                Post.content.ilike(pattern),
                Tag.name.ilike(pattern),
            )
        )

    stmt = stmt.distinct().order_by(Post.posted.desc())
    posts = db.session.scalars(stmt).all()

    return render_template(
        "posts.html",
        posts=posts,
        q=q,
        liked_post_ids=_get_liked_post_ids(),
        bookmarked_post_ids=_get_bookmarked_post_ids(),
        title="Пости",
    )


@post_bp.route("/<int:id>")
def detail_post(id):
    post = db.get_or_404(Post, id)
    comment_form = CommentForm()

    return render_template(
        "detail_post.html",
        post=post,
        comment_form=comment_form,
        liked_post_ids=_get_liked_post_ids(),
        bookmarked_post_ids=_get_bookmarked_post_ids(),
        title=post.title,
    )


@post_bp.route("/<int:id>/comments", methods=["POST"])
def add_comment(id):
    if not current_user.is_authenticated:
        return jsonify({
            "error": "login_required",
            "login_url": url_for(
                "users.login",
                next=request.referrer or url_for("posts.detail_post", id=id),
            ),
        }), 401

    post = db.get_or_404(Post, id)
    form = CommentForm()

    if not form.validate_on_submit():
        first_error = next(iter(form.errors.values()), ["Некоректний коментар."])[0]
        return jsonify({"error": first_error}), 400

    comment = Comment(
        body=form.body.data.strip(),
        user_id=current_user.id,
        post_id=post.id,
    )
    db.session.add(comment)

    if post.user_id:
        create_notification(
            recipient_id=post.user_id,
            actor_id=current_user.id,
            kind="comment",
            post_id=post.id,
        )

    db.session.commit()

    comments_count = (
        db.session.scalar(
            db.select(db.func.count())
            .select_from(Comment)
            .where(Comment.post_id == post.id)
        )
        or 0
    )

    return jsonify({
        "comment": _serialize_comment(comment),
        "comments_count": comments_count,
    }), 201


@post_bp.route("/comments/<int:comment_id>/delete", methods=["POST"])
def delete_comment(comment_id):
    if not current_user.is_authenticated:
        return jsonify({
            "error": "login_required",
            "login_url": url_for("users.login"),
        }), 401

    comment = db.get_or_404(Comment, comment_id)
    post = comment.post

    is_comment_author = comment.user_id == current_user.id
    is_post_author = post is not None and post.user_id == current_user.id

    if not (is_comment_author or is_post_author):
        return jsonify({"error": "forbidden"}), 403

    post_id = comment.post_id
    db.session.delete(comment)
    db.session.commit()

    comments_count = (
        db.session.scalar(
            db.select(db.func.count())
            .select_from(Comment)
            .where(Comment.post_id == post_id)
        )
        or 0
    )

    return jsonify({
        "deleted_id": comment_id,
        "comments_count": comments_count,
    })


@post_bp.route("/<int:id>/like", methods=["POST"])
def toggle_like(id):
    if not current_user.is_authenticated:
        return jsonify({
            "error": "login_required",
            "login_url": url_for(
                "users.login",
                next=request.referrer or url_for("posts.all_posts"),
            ),
        }), 401

    post = db.session.get(Post, id)
    if post is None:
        return jsonify({"error": "not_found"}), 404

    if current_user in post.liked_by:
        post.liked_by.remove(current_user)
        liked = False
    else:
        post.liked_by.append(current_user)
        liked = True
        if post.user_id:
            create_notification(
                recipient_id=post.user_id,
                actor_id=current_user.id,
                kind="like",
                post_id=post.id,
            )

    db.session.commit()

    likes_count = (
        db.session.scalar(
            db.select(db.func.count())
            .select_from(likes)
            .where(likes.c.post_id == post.id)
        )
        or 0
    )

    return jsonify({
        "liked": liked,
        "likes_count": likes_count,
    })


@post_bp.route("/<int:id>/bookmark", methods=["POST"])
def toggle_bookmark(id):
    if not current_user.is_authenticated:
        return jsonify({
            "error": "login_required",
            "login_url": url_for(
                "users.login",
                next=request.referrer or url_for("posts.all_posts"),
            ),
        }), 401

    post = db.session.get(Post, id)
    if post is None:
        return jsonify({"error": "not_found"}), 404

    if current_user in post.bookmarked_by:
        post.bookmarked_by.remove(current_user)
        bookmarked = False
    else:
        post.bookmarked_by.append(current_user)
        bookmarked = True

    db.session.commit()

    return jsonify({
        "bookmarked": bookmarked,
    })


@post_bp.route("/add", methods=["GET", "POST"])
@login_required
def add_post():
    form = PostForm()
    _populate_post_form_choices(form)

    if request.method == "GET":
        form.author_id.data = current_user.id

    if form.validate_on_submit():
        selected_tags = db.session.scalars(
            db.select(Tag).where(Tag.id.in_(form.tags.data or []))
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
            tags=list(selected_tags),
        )

        db.session.add(post)
        db.session.commit()

        flash("Пост успішно створено.", "success")
        return redirect(url_for("posts.detail_post", id=post.id))

    return render_template(
        "add_post.html",
        form=form,
        heading="Новий пост",
        title="Новий пост",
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
        form.tags.data = [tag.id for tag in post.tags]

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
            db.select(Tag).where(Tag.id.in_(form.tags.data or []))
        ).all()
        post.tags = list(selected_tags)

        db.session.commit()

        flash("Пост оновлено.", "success")
        return redirect(url_for("posts.detail_post", id=post.id))

    return render_template(
        "add_post.html",
        form=form,
        post=post,
        heading="Редагувати пост",
        title="Редагувати пост",
    )


@post_bp.route("/<int:id>/delete", methods=["GET", "POST"])
@login_required
def delete_post(id):
    post = db.get_or_404(Post, id)

    if request.method == "POST":
        db.session.delete(post)
        db.session.commit()
        flash("Пост видалено.", "info")
        return redirect(url_for("posts.all_posts"))

    return render_template(
        "delete_confirm.html",
        post=post,
        title=f"Видалити: {post.title}",
    )