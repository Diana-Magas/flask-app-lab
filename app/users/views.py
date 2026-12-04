from datetime import datetime, timedelta, timezone

import sqlalchemy as sa
from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf import FlaskForm
from wtforms import SubmitField

from app import db
from . import users_bp
from .forms import EditProfileForm, LoginForm, RegistrationForm
from .models import User, create_notification
from .utils import save_avatar

PER_PAGE = 5
ONLINE_MINUTES = 5


class EmptyForm(FlaskForm):
    """Порожня форма лише для CSRF-токена в POST-кнопках."""
    submit = SubmitField("Submit")


@users_bp.app_context_processor
def inject_empty_form():
    return {"empty_form": EmptyForm()}


@users_bp.before_app_request
def update_last_seen():
    if request.endpoint == "static":
        return
    if current_user.is_authenticated:
        now = datetime.now(timezone.utc)
        last_seen = current_user.last_seen
        if last_seen is not None and last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        if not last_seen or (now - last_seen) > timedelta(minutes=1):
            current_user.last_seen = now.replace(tzinfo=None)
            db.session.commit()


def get_user_or_404(username):
    user = db.session.scalar(db.select(User).where(User.username == username))
    if user is None:
        abort(404)
    return user


@users_bp.route("/hi/<string:name>")   # /users/hi/diana?age=20
def greetings(name):
    name = name.upper()
    age = request.args.get("age", None, int)

    return render_template("users/hi.html", name=name, age=age)


@users_bp.route("/admin")
def admin():
    to_url = url_for("users.greetings", name="Diana", age=20, _external=True)
    print(to_url)
    return redirect(to_url)


@users_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("users.public_profile", username=current_user.username))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            password=User.hash_password(form.password.data),
        )
        db.session.add(user)
        db.session.commit()
        flash(f"Account created for {form.username.data}!", "success")
        return redirect(url_for("users.login"))
    return render_template("users/register.html", form=form, title="Register")


@users_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("users.public_profile", username=current_user.username))

    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(
            db.select(User).where(User.email == form.email.data)
        )
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            flash("You logged in successfully!", "success")
            return redirect(url_for("users.public_profile", username=user.username))
        flash("Error: Invalid email or password.", "danger")
    return render_template("users/login.html", form=form, title="Вхід")


@users_bp.route("/list")
@login_required
def users_list():
    users = db.session.scalars(db.select(User).order_by(User.id)).all()
    return render_template("users/users_list.html", users=users, title="Users")


@users_bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("You have successfully logged out.", "info")
    return redirect(url_for("users.login"))


@users_bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    form = EditProfileForm(obj=current_user)
    if form.validate_on_submit():
        current_user.username = form.username.data
        current_user.about_me = form.about_me.data
        if form.avatar.data:
            current_user.avatar = save_avatar(form.avatar.data)
        db.session.commit()
        flash("Профіль оновлено!", "success")
        return redirect(
            url_for("users.public_profile", username=current_user.username)
        )
    return render_template(
        "users/edit_profile.html", form=form, title="Редагувати профіль"
    )


@users_bp.route("/user/<string:username>")
def public_profile(username):
    from app.posts.models import Post

    user = get_user_or_404(username)
    is_own = current_user.is_authenticated and current_user.id == user.id

    tab = request.args.get("tab", "posts")
    if tab not in ("posts", "feed", "followers", "following"):
        tab = "posts"
    if tab == "feed" and not is_own:
        tab = "posts"

    page = request.args.get("page", 1, type=int)
    posts, users_tab, pagination = None, None, None

    if tab == "posts":
        query = (
            sa.select(Post)
            .where(Post.user_id == user.id)
            .order_by(Post.posted.desc())
        )
        pagination = db.paginate(query, page=page, per_page=PER_PAGE, error_out=False)
        posts = pagination.items
    elif tab == "feed" and hasattr(current_user, "followed_posts"):
        pagination = db.paginate(
            current_user.followed_posts(),
            page=page,
            per_page=PER_PAGE,
            error_out=False,
        )
        posts = pagination.items
    elif tab == "followers":
        users_tab = list(user.followers)
    else:
        users_tab = list(user.followed)

    posts_count = db.session.scalar(
        sa.select(sa.func.count()).select_from(Post).where(Post.user_id == user.id)
    )

    now = datetime.now(timezone.utc)
    last_seen = user.last_seen
    if last_seen is not None and last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=timezone.utc)
    is_online = bool(
        last_seen and (now - last_seen) < timedelta(minutes=ONLINE_MINUTES)
    )

    is_following = (
        current_user.is_authenticated
        and hasattr(current_user, "is_following")
        and current_user.is_following(user)
    )

    return render_template(
        "users/public_profile.html",
        user=user,
        title=user.username,
        tab=tab,
        posts=posts,
        users_tab=users_tab,
        pagination=pagination,
        posts_count=posts_count,
        followers_count=len(user.followers),
        following_count=len(user.followed),
        is_online=is_online,
        is_following=is_following,
    )


@users_bp.route("/follow/<string:username>", methods=["POST"])
@login_required
def follow_user(username):
    form = EmptyForm()
    user = get_user_or_404(username)
    if form.validate_on_submit():
        if user.id == current_user.id:
            flash("Не можна підписатися на себе.", "warning")
        else:
            current_user.follow(user)
            create_notification(
                recipient_id=user.id,
                actor_id=current_user.id,
                kind="follow",
            )
            db.session.commit()
            flash(f"Ви підписались на {user.username}.", "success")
    else:
        flash("Не вдалося підтвердити запит. Спробуйте ще раз.", "danger")
    return redirect(url_for("users.public_profile", username=username))


@users_bp.route("/unfollow/<string:username>", methods=["POST"])
@login_required
def unfollow_user(username):
    form = EmptyForm()
    user = get_user_or_404(username)
    if form.validate_on_submit():
        current_user.unfollow(user)
        db.session.commit()
        flash(f"Ви відписались від {user.username}.", "info")
    else:
        flash("Не вдалося підтвердити запит. Спробуйте ще раз.", "danger")
    return redirect(url_for("users.public_profile", username=username))