from datetime import datetime

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    BooleanField,
    DateTimeLocalField,
    SelectField,
    SelectMultipleField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length

CATEGORIES = [
    ('news', 'News'),
    ('publication', 'Publication'),
    ('tech', 'Tech'),
    ('other', 'Other'),
]


class PostForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired(), Length(min=2, max=150)])
    content = TextAreaField(
        'Content',
        render_kw={"rows": 5},
        validators=[DataRequired()],
    )
    image = FileField(
        'Photo',
        validators=[
            FileAllowed(
                ['jpg', 'jpeg', 'png', 'webp'],
                'Дозволені лише зображення (JPG, PNG, WEBP)',
            )
        ],
    )
    is_active = BooleanField('Active Post', default=True)
    publish_date = DateTimeLocalField(
        'Publish Date',
        format='%Y-%m-%dT%H:%M',
        default=datetime.now,
    )
    category = SelectField('Category', choices=CATEGORIES, validators=[DataRequired()])
    author_id = SelectField("Author", coerce=int)
    tags = SelectMultipleField("Tags", coerce=int)
    submit = SubmitField('Submit')


class CommentForm(FlaskForm):
    body = TextAreaField(
        'Коментар',
        render_kw={"rows": 3, "placeholder": "Напишіть коментар..."},
        validators=[
            DataRequired(message="Коментар не може бути порожнім."),
            Length(min=1, max=500, message="Максимум 500 символів."),
        ],
    )
    submit = SubmitField('Коментувати')