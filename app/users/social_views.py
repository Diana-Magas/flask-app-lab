from datetime import datetime, timedelta, timezone

import sqlalchemy as sa
from flask import render_template, redirect, url_for, flash, abort, request
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import SubmitField

from app import db
from . import users_bp
from .models import User

PER_PAGE = 5
ONLINE_MINUTES = 5


class EmptyForm(FlaskForm):
    submit = SubmitField('Submit')


@users_bp.app_context_processor
def inject_empty_form():
    return {'empty_form': EmptyForm()}


@users_bp.before_app_request
def update_last_seen():
    if request.endpoint == 'static':
        return
    if current_user.is_authenticated:
        now = datetime.now(timezone.utc)
        last_seen = current_user.last_seen
        if last_seen is not None and last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        if not last_seen or (now - last_seen) > timedelta(minutes=1):
            current_user.last_seen = now
            db.session.commit()


def get_user_or_404(username):
    user = db.session.scalar(db.select(User).where(User.username == username))
    if user is None:
        abort(404)
    return user


@users_bp.route('/follow/<string:username>', methods=['POST'])
@login_required
def follow_user(username):
    form = EmptyForm()
    user = get_user_or_404(username)
    if form.validate_on_submit():
        if user.id == current_user.id:
            flash('Не можна підписатися на себе.', 'warning')
        else:
            current_user.follow(user)
            db.session.commit()
            flash(f'Ви підписались на {user.username}.', 'success')
    else:
        flash('Не вдалося підтвердити запит. Спробуйте ще раз.', 'danger')
    return redirect(url_for('users.public_profile', username=username))


@users_bp.route('/unfollow/<string:username>', methods=['POST'])
@login_required
def unfollow_user(username):
    form = EmptyForm()
    user = get_user_or_404(username)
    if form.validate_on_submit():
        current_user.unfollow(user)
        db.session.commit()
        flash(f'Ви відписались від {user.username}.', 'info')
    else:
        flash('Не вдалося підтвердити запит. Спробуйте ще раз.', 'danger')
    return redirect(url_for('users.public_profile', username=username))