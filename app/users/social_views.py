from flask import jsonify, request, url_for
from flask_login import current_user, login_required

from app import db
from . import users_bp
from .models import Notification


def _serialize_notification(notif: Notification) -> dict:
    actor_name = f"@{notif.actor.username}" if notif.actor else "Хтось"
    if notif.kind == "follow":
        text = f"{actor_name} підписався(-лась) на вас"
        target_url = (
            url_for("users.public_profile", username=notif.actor.username)
            if notif.actor
            else "#"
        )
    elif notif.kind == "like":
        post_title = notif.post.title if notif.post else "пост"
        text = f"{actor_name} вподобав(-ла) «{post_title}»"
        target_url = (
            url_for("posts.detail_post", id=notif.post_id)
            if notif.post_id
            else "#"
        )
    elif notif.kind == "comment":
        post_title = notif.post.title if notif.post else "пост"
        text = f"{actor_name} прокоментував(-ла) «{post_title}»"
        target_url = (
            url_for("posts.detail_post", id=notif.post_id)
            if notif.post_id
            else "#"
        )
    else:
        text = "Нове сповіщення"
        target_url = "#"

    return {
        "id": notif.id,
        "text": text,
        "url": target_url,
        "is_read": notif.is_read,
        "created_at": notif.created_at.strftime("%d.%m %H:%M") if notif.created_at else "",
    }


@users_bp.route("/notifications/feed", methods=["GET"])
@login_required
def notifications_feed():
    stmt = (
        db.select(Notification)
        .where(Notification.recipient_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(15)
    )
    items = db.session.scalars(stmt).all()

    unread_count = (
        db.session.scalar(
            db.select(db.func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_id == current_user.id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    return jsonify({
        "unread_count": unread_count,
        "notifications": [_serialize_notification(n) for n in items],
    })


@users_bp.route("/notifications/read", methods=["POST"])
@login_required
def mark_notifications_read():
    notif_id = None
    if request.is_json and isinstance(request.get_json(silent=True), dict):
        notif_id = request.get_json(silent=True).get("id")
    elif request.form.get("id"):
        notif_id = request.form.get("id")

    if notif_id is not None:
        notif = db.session.get(Notification, int(notif_id))
        if notif and notif.recipient_id == current_user.id:
            notif.is_read = True
            db.session.commit()
    else:
        db.session.execute(
            db.update(Notification)
            .where(
                Notification.recipient_id == current_user.id,
                Notification.is_read.is_(False),
            )
            .values(is_read=True)
        )
        db.session.commit()

    unread_count = (
        db.session.scalar(
            db.select(db.func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_id == current_user.id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    return jsonify({"unread_count": unread_count})