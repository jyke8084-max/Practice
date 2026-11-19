from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, TextAreaField, SelectField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError
from models import User

class RegisterForm(FlaskForm):
    full_name = StringField('Имя', validators=[DataRequired(), Length(min=2, max=150)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired(), Length(min=6)])
    confirm = PasswordField('Подтвердите пароль', validators=[DataRequired(), EqualTo('password')])
    role = SelectField('Кто вы?', choices=[('user', 'Соискатель'), ('employer', 'Работодатель')], validators=[DataRequired()])
    submit = SubmitField('Зарегистрироваться')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Этот email уже занят.')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    submit = SubmitField('Войти')

class ForgotPasswordForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    submit = SubmitField('Сбросить пароль')

class ResetPasswordForm(FlaskForm):
    password = PasswordField('Новый пароль', validators=[DataRequired(), Length(min=6)])
    confirm = PasswordField('Подтвердите пароль', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Сменить пароль')

class VacancyForm(FlaskForm):
    title = StringField('Название вакансии', validators=[DataRequired(), Length(min=2, max=200)])
    description = TextAreaField('Описание', validators=[DataRequired()])
    salary = StringField('Зарплата (например, 50 000 руб.)')
    submit = SubmitField('Создать вакансию')

class MessageForm(FlaskForm):
    text = TextAreaField('Сообщение', validators=[DataRequired()])
    submit = SubmitField('Отправить')