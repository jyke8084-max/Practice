
import os
import hashlib
import secrets
import requests
import jwt

from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from flask import Flask, render_template, redirect, url_for, flash, request, abort, jsonify, g
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message as MailMessage
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from database import db
from models import User, PasswordResetToken, Application, Vacancy, Resume, Message, AIMessage
from forms import RegisterForm, LoginForm, ForgotPasswordForm, ResetPasswordForm, VacancyForm, MessageForm
from functools import wraps

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-only-change-me')
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY') or app.config['SECRET_KEY']
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=1)
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL') or f"postgresql+psycopg://{os.getenv('DB_USER', 'postgres')}:{os.getenv('DB_PASSWORD', '')}@{os.getenv('DB_HOST', '127.0.0.1')}:{os.getenv('DB_PORT', '5432')}/{os.getenv('DB_NAME', 'jobtracker')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['WTF_CSRF_ENABLED'] = True

db.init_app(app)
csrf = CSRFProtect(app)
migrate = Migrate(app, db)

# Почта
app.config['MAIL_SERVER'] = 'smtp.mail.ru'
app.config['MAIL_PORT'] = 465
app.config['MAIL_USE_SSL'] = True
app.config['MAIL_USE_TLS'] = False
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME', 'your_email@mail.ru')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD', 'password')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_SUPPRESS_SEND'] = os.getenv('MAIL_SUPPRESS_SEND', 'true').lower() == 'true'
app.config['TESTING'] = False
mail = Mail(app)

# Авторизация
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# Одноразовые токены восстановления пароля (в БД хранится только SHA-256).
def create_reset_token(email):
    user = User.query.filter_by(email=email).first()
    if not user:
        return None

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
    now = datetime.now(timezone.utc)

    PasswordResetToken.query.filter_by(
        user_id=user.id,
        used_at=None
    ).delete(synchronize_session=False)

    db.session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now + timedelta(hours=1)
        )
    )
    db.session.commit()

    return raw_token


def verify_reset_token(token):
    token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()

    record = PasswordResetToken.query.filter_by(
        token_hash=token_hash,
        used_at=None
    ).first()

    if not record:
        return None

    expires = record.expires_at

    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)

    if expires <= datetime.now(timezone.utc):
        return None

    return record.user


# Декораторы
def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated


def employer_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'employer':
            abort(403)
        return f(*args, **kwargs)
    return decorated


# --- МАРШРУТЫ ---

@app.route('/')
def index():
    all_vacancies = Vacancy.query.filter_by(
        status='open'
    ).order_by(Vacancy.created_at.desc()).all()

    return render_template('index.html', vacancies=all_vacancies)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('profile'))

    form = RegisterForm()

    if form.validate_on_submit():
        user = User(
            email=form.email.data.strip().lower(),
            full_name=form.full_name.data.strip(),
            role=form.role.data
        )

        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        flash('Регистрация успешна. Войдите.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('profile'))

    form = LoginForm()

    if form.validate_on_submit():
        user = User.query.filter_by(
            email=form.email.data.strip().lower()
        ).first()

        if user and user.check_password(form.password.data):
            login_user(user)
            flash('Вы вошли.', 'success')
            return redirect(url_for('profile'))

        flash('Неверный email или пароль.', 'danger')

    return render_template('login.html', form=form)


@app.route('/logout', methods=['GET', 'POST'])
@login_required
def logout():
    logout_user()
    flash('Вы вышли.', 'info')
    return redirect(url_for('login'))


@app.route('/profile')
@login_required
def profile():
    return render_template('profile.html', user=current_user)


@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    all_users = User.query.all()
    return render_template('admin_dashboard.html', users=all_users)


@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('profile'))

    form = ForgotPasswordForm()

    if form.validate_on_submit():
        user = User.query.filter_by(
            email=form.email.data.strip().lower()
        ).first()

        if user:
            token = create_reset_token(form.email.data)
            reset_url = url_for(
                'reset_password',
                token=token,
                _external=True
            )

            msg = MailMessage(
                'Восстановление пароля',
                recipients=[user.email]
            )
            msg.body = f'Ссылка: {reset_url}'
            mail.send(msg)

            print(
                f"\n--- ПИСЬМО ОТПРАВЛЕНО ---\n"
                f"Ссылка: {reset_url}\n"
                f"--------------------------\n"
            )

        flash('Если аккаунт существует, письмо отправлено.', 'info')
        return redirect(url_for('login'))

    return render_template('forgot_password.html', form=form)


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    user = verify_reset_token(token)

    if not user:
        flash('Ссылка недействительна.', 'danger')
        return redirect(url_for('login'))

    form = ResetPasswordForm()

    if form.validate_on_submit():
        user.set_password(form.password.data)

        token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
        token_record = PasswordResetToken.query.filter_by(
            token_hash=token_hash
        ).first()

        if token_record:
            token_record.used_at = datetime.now(timezone.utc)

        db.session.commit()

        flash('Пароль изменён.', 'success')
        return redirect(url_for('login'))

    return render_template('reset_password.html', form=form)


# --- БИРЖА ТРУДА ---

@app.route('/vacancies')
@login_required
def vacancies_list():
    all_vacancies = Vacancy.query.filter_by(
        status='open'
    ).order_by(Vacancy.created_at.desc()).all()

    return render_template(
        'vacancies_list.html',
        vacancies=all_vacancies
    )


# Страница отдельной вакансии
@app.route('/vacancies/<int:vacancy_id>')
def vacancy_detail(vacancy_id):
    vacancy = Vacancy.query.get_or_404(vacancy_id)

    # Закрытые вакансии видит только владелец или администратор
    if vacancy.status != 'open':
        is_owner = (
            current_user.is_authenticated
            and current_user.role == 'employer'
            and vacancy.employer_id == current_user.id
        )

        is_admin = (
            current_user.is_authenticated
            and current_user.role == 'admin'
        )

        if not (is_owner or is_admin):
            abort(404)

    already_applied = False

    if current_user.is_authenticated and current_user.role == 'user':
        already_applied = Application.query.filter_by(
            user_id=current_user.id,
            vacancy_id=vacancy.id
        ).first() is not None

    return render_template(
        'vacancy_detail.html',
        vacancy=vacancy,
        already_applied=already_applied
    )


@app.route('/vacancies/create', methods=['GET', 'POST'])
@login_required
@employer_required
def create_vacancy():
    form = VacancyForm()

    if form.validate_on_submit():
        vacancy = Vacancy(
            employer_id=current_user.id,
            title=form.title.data,
            description=form.description.data,
            salary=form.salary.data
        )

        db.session.add(vacancy)
        db.session.commit()

        flash('Вакансия создана!', 'success')
        return redirect(url_for('vacancies_list'))

    return render_template('create_vacancy.html', form=form)


# Удаление вакансии работодателем
@app.route('/vacancies/delete/<int:vacancy_id>', methods=['POST'])
@login_required
@employer_required
def delete_vacancy(vacancy_id):
    vacancy = Vacancy.query.get_or_404(vacancy_id)

    # Проверяем владельца вакансии
    if vacancy.employer_id != current_user.id:
        abort(403)

    try:
        vacancy_title = vacancy.title

        # Удаляем вакансию и связанные с ней записи
        db.session.delete(vacancy)
        db.session.commit()

        flash(
            f'Вакансия «{vacancy_title}» успешно удалена.',
            'success'
        )

    except Exception:
        db.session.rollback()
        app.logger.exception('Ошибка при удалении вакансии')

        flash(
            'Не удалось удалить вакансию. Попробуйте ещё раз.',
            'danger'
        )

    return redirect(url_for('employer_dashboard'))


@app.route('/vacancies/apply/<int:vacancy_id>', methods=['GET', 'POST'])
@login_required
def apply_vacancy(vacancy_id):
    if current_user.role != 'user':
        flash('Только соискатели могут откликаться.', 'danger')
        return redirect(url_for('vacancies_list'))

    vacancy = Vacancy.query.get_or_404(vacancy_id)

    if vacancy.status != 'open':
        flash('Вакансия закрыта.', 'warning')
        return redirect(url_for('vacancies_list'))

    existing = Application.query.filter_by(
        user_id=current_user.id,
        vacancy_id=vacancy.id
    ).first()

    if existing:
        flash('Вы уже откликнулись.', 'warning')
        return redirect(url_for('vacancies_list'))

    app_record = Application(
        user_id=current_user.id,
        vacancy_id=vacancy.id,
        status='sent'
    )

    db.session.add(app_record)
    db.session.commit()

    flash('Отклик отправлен!', 'success')
    return redirect(url_for('my_applications'))


@app.route('/employer/dashboard')
@login_required
@employer_required
def employer_dashboard():
    my_vacancies = Vacancy.query.filter_by(
        employer_id=current_user.id
    ).all()

    return render_template(
        'employer_dashboard.html',
        vacancies=my_vacancies
    )


@app.route('/employer/application/<int:app_id>/<action>', methods=['GET', 'POST'])
@login_required
@employer_required
def update_application_status(app_id, action):
    app_record = Application.query.get_or_404(app_id)

    if app_record.vacancy.employer_id != current_user.id:
        abort(403)

    if action == 'accept':
        app_record.employer_status = 'accepted'
    elif action == 'reject':
        app_record.employer_status = 'rejected'

    db.session.commit()

    flash('Статус обновлен.', 'success')
    return redirect(url_for('employer_dashboard'))


@app.route('/my-applications')
@login_required
def my_applications():
    if current_user.role != 'user':
        return redirect(url_for('profile'))

    apps = Application.query.filter_by(
        user_id=current_user.id
    ).order_by(Application.created_at.desc()).all()

    return render_template(
        'my_applications.html',
        applications=apps
    )


@app.route('/chat/<int:app_id>', methods=['GET', 'POST'])
@login_required
def chat(app_id):
    app_record = Application.query.get_or_404(app_id)

    if (
        current_user.id != app_record.user_id
        and current_user.id != app_record.vacancy.employer_id
    ):
        abort(403)

    form = MessageForm()

    if form.validate_on_submit():
        msg = Message(
            application_id=app_record.id,
            sender_id=current_user.id,
            text=form.text.data
        )

        db.session.add(msg)
        db.session.commit()

        return redirect(url_for('chat', app_id=app_id))

    messages = Message.query.filter_by(
        application_id=app_id
    ).order_by(Message.created_at.asc()).all()

    return render_template(
        'chat.html',
        form=form,
        messages=messages,
        app=app_record
    )


# --- ИИ-АГЕНТ ---

@app.route('/agent', methods=['GET', 'POST'])
@login_required
def agent():
    if request.method == 'POST':
        user_text = request.form.get('message')

        if user_text:
            user_msg = AIMessage(
                user_id=current_user.id,
                role='user',
                content=user_text
            )

            db.session.add(user_msg)
            db.session.commit()

            api_key = os.getenv('OPENROUTER_API_KEY')

            if not api_key:
                flash('Ошибка: API-ключ не найден в .env', 'danger')
                return redirect(url_for('agent'))

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }

            history = AIMessage.query.filter_by(
                user_id=current_user.id
            ).order_by(AIMessage.created_at.asc()).all()

            messages_payload = [
                {
                    "role": "system",
                    "content": (
                        "Ты — полезный ИИ-ассистент на сайте "
                        "по поиску работы JobTracker. "
                        "Отвечай кратко и по делу."
                    )
                }
            ]

            for msg in history:
                messages_payload.append({
                    "role": msg.role,
                    "content": msg.content
                })

            data = {
                "model": "openai/gpt-4o-mini",
                "messages": messages_payload
            }

            try:
                response = requests.post(
                    "https://routerai.ru/api/v1/chat/completions",
                    headers=headers,
                    json=data,
                    timeout=30
                )

                response.raise_for_status()

                ai_text = response.json()['choices'][0]['message']['content']

                ai_msg = AIMessage(
                    user_id=current_user.id,
                    role='assistant',
                    content=ai_text
                )

                db.session.add(ai_msg)
                db.session.commit()

            except Exception as e:
                app.logger.exception('AI service request failed')
                flash(
                    'Не удалось получить ответ от ИИ. '
                    'Проверьте настройки и повторите попытку.',
                    'danger'
                )

        return redirect(url_for('agent'))

    history = AIMessage.query.filter_by(
        user_id=current_user.id
    ).order_by(AIMessage.created_at.asc()).all()

    return render_template('agent.html', history=history)


# --- REST API (Тема 12) ---

def api_error(message, status=400):
    return jsonify({'error': message}), status


def create_jwt(user):
    now = datetime.now(timezone.utc)

    payload = {
        'sub': str(user.id),
        'iat': now,
        'exp': now + app.config['JWT_ACCESS_TOKEN_EXPIRES'],
    }

    return jwt.encode(
        payload,
        app.config['JWT_SECRET_KEY'],
        algorithm='HS256'
    )


def jwt_required_api(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        header = request.headers.get('Authorization', '')

        if not header.startswith('Bearer '):
            return api_error('Требуется Bearer-токен.', 401)

        token = header[7:].strip()

        if not token:
            return api_error('Требуется Bearer-токен.', 401)

        try:
            payload = jwt.decode(
                token,
                app.config['JWT_SECRET_KEY'],
                algorithms=['HS256']
            )

            user_id = int(payload.get('sub'))

        except (jwt.InvalidTokenError, TypeError, ValueError):
            return api_error('Токен недействителен или истёк.', 401)

        user = db.session.get(User, user_id)

        if user is None:
            return api_error('Пользователь не найден.', 401)

        g.api_user = user
        return f(*args, **kwargs)

    return decorated


def api_role_required(*roles):
    def decorator(f):
        @wraps(f)
        @jwt_required_api
        def decorated(*args, **kwargs):
            if g.api_user.role not in roles:
                return api_error('Недостаточно прав.', 403)

            return f(*args, **kwargs)

        return decorated

    return decorator


def vacancy_to_dict(v):
    return {
        'id': v.id,
        'title': v.title,
        'description': v.description,
        'salary': v.salary,
        'status': v.status,
        'employer_id': v.employer_id,
        'created_at': v.created_at.isoformat() if v.created_at else None,
    }


# Регистрация через API.
# Для безопасности роль admin через регистрацию назначить нельзя.
@app.route('/api/auth/register', methods=['POST'])
@csrf.exempt
def api_register():
    data = request.get_json(silent=True) or {}

    email = str(data.get('email', '')).strip().lower()
    full_name = str(data.get('full_name', data.get('name', ''))).strip()
    password = data.get('password', '')
    role = data.get('role', 'user')

    if (
        not email
        or '@' not in email
        or not full_name
        or not isinstance(password, str)
    ):
        return api_error(
            'Укажите корректные email, full_name и password.',
            422
        )

    if len(password) < 8:
        return api_error(
            'Пароль должен содержать не менее 8 символов.',
            422
        )

    if role not in ('user', 'employer'):
        return api_error(
            'Допустимые роли: user или employer.',
            422
        )

    if User.query.filter_by(email=email).first():
        return api_error(
            'Пользователь с таким email уже зарегистрирован.',
            409
        )

    user = User(
        email=email,
        full_name=full_name,
        role=role
    )

    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return jsonify({
        'message': 'Регистрация успешна.',
        'user': {
            'id': user.id,
            'email': user.email,
            'full_name': user.full_name,
            'role': user.role
        }
    }), 201


@app.route('/api/auth/login', methods=['POST'])
@csrf.exempt
def api_login():
    data = request.get_json(silent=True) or {}

    email = str(data.get('email', '')).strip().lower()
    password = data.get('password', '')

    if not email or not isinstance(password, str):
        return api_error('Email и password обязательны.', 422)

    user = User.query.filter_by(email=email).first()

    if not user or not user.check_password(password):
        return api_error('Неверный email или пароль.', 401)

    token = create_jwt(user)

    return jsonify({
        'message': 'Вход выполнен.',
        'access_token': token,
        'token_type': 'Bearer',
        'expires_in': 3600
    }), 200


@app.route('/api/auth/password-reset/request', methods=['POST'])
@csrf.exempt
def api_password_reset_request():
    data = request.get_json(silent=True) or {}

    email = str(data.get('email', '')).strip().lower()

    if not email or '@' not in email:
        return api_error('Укажите корректный email.', 422)

    user = User.query.filter_by(email=email).first()

    response = {
        'message': 'Если аккаунт существует, инструкции отправлены.'
    }

    if user:
        token = create_reset_token(email)

        reset_url = url_for(
            'reset_password',
            token=token,
            _external=True
        )

        try:
            if (
                not app.config['MAIL_SUPPRESS_SEND']
                and app.config['MAIL_USERNAME']
                and app.config['MAIL_PASSWORD']
            ):
                msg = MailMessage(
                    'Восстановление пароля',
                    recipients=[user.email]
                )

                msg.body = f'Ссылка для восстановления пароля: {reset_url}'
                mail.send(msg)

            else:
                print(
                    f'\n--- API PASSWORD RESET (симуляция отправки) ---\n'
                    f'Email: {email}\n'
                    f'Токен: {token}\n'
                    f'Ссылка: {reset_url}\n'
                    f'--------------------------------------------\n'
                )

                # Токен возвращается только при симуляции отправки,
                # чтобы тестировать API.
                response['reset_token_for_testing'] = token

        except Exception:
            app.logger.exception('API password reset email failed')

    return jsonify(response), 200


@app.route('/api/auth/password-reset/confirm', methods=['POST'])
@csrf.exempt
def api_password_reset_confirm():
    data = request.get_json(silent=True) or {}

    token = str(data.get('token', '')).strip()
    password = data.get('password', '')

    if not token or not isinstance(password, str):
        return api_error('token и password обязательны.', 422)

    if len(password) < 8:
        return api_error(
            'Пароль должен содержать не менее 8 символов.',
            422
        )

    user = verify_reset_token(token)

    if not user:
        return api_error(
            'Токен восстановления недействителен или истёк.',
            400
        )

    token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()

    record = PasswordResetToken.query.filter_by(
        token_hash=token_hash,
        used_at=None
    ).first()

    user.set_password(password)

    if record:
        record.used_at = datetime.now(timezone.utc)

    db.session.commit()

    return jsonify({
        'message': 'Пароль успешно изменён.'
    }), 200


# Список вакансий открыт; создание требует JWT работодателя.
@app.route('/api/vacancies', methods=['GET'])
def api_vacancies():
    vacancies = Vacancy.query.filter_by(
        status='open'
    ).order_by(Vacancy.created_at.desc()).all()

    return jsonify([
        vacancy_to_dict(v)
        for v in vacancies
    ]), 200


@app.route('/api/vacancies', methods=['POST'])
@csrf.exempt
@api_role_required('employer', 'admin')
def api_create_vacancy():
    data = request.get_json(silent=True) or {}

    title = str(data.get('title', '')).strip()
    description = str(data.get('description', '')).strip()
    salary = data.get('salary')

    if not title or not description:
        return api_error('title и description обязательны.', 422)

    vacancy = Vacancy(
        employer_id=g.api_user.id,
        title=title,
        description=description,
        salary=salary
    )

    db.session.add(vacancy)
    db.session.commit()

    return jsonify(vacancy_to_dict(vacancy)), 201


@app.route('/api/vacancies/<int:vacancy_id>', methods=['GET'])
def api_get_vacancy(vacancy_id):
    vacancy = db.session.get(Vacancy, vacancy_id)

    if not vacancy:
        return api_error('Вакансия не найдена.', 404)

    return jsonify(vacancy_to_dict(vacancy)), 200


@app.route('/api/vacancies/<int:vacancy_id>', methods=['PUT', 'PATCH'])
@csrf.exempt
@jwt_required_api
def api_update_vacancy(vacancy_id):
    vacancy = db.session.get(Vacancy, vacancy_id)

    if not vacancy:
        return api_error('Вакансия не найдена.', 404)

    if (
        g.api_user.role != 'admin'
        and (
            g.api_user.role != 'employer'
            or vacancy.employer_id != g.api_user.id
        )
    ):
        return api_error(
            'Недостаточно прав для изменения этой вакансии.',
            403
        )

    data = request.get_json(silent=True) or {}

    if 'title' in data:
        title = str(data['title']).strip()

        if not title:
            return api_error('title не может быть пустым.', 422)

        vacancy.title = title

    if 'description' in data:
        description = str(data['description']).strip()

        if not description:
            return api_error(
                'description не может быть пустым.',
                422
            )

        vacancy.description = description

    if 'salary' in data:
        vacancy.salary = data['salary']

    if 'status' in data:
        if data['status'] not in ('open', 'closed'):
            return api_error(
                'status должен быть open или closed.',
                422
            )

        vacancy.status = data['status']

    db.session.commit()

    return jsonify(vacancy_to_dict(vacancy)), 200


@app.route('/api/vacancies/<int:vacancy_id>', methods=['DELETE'])
@csrf.exempt
@jwt_required_api
def api_delete_vacancy(vacancy_id):
    vacancy = db.session.get(Vacancy, vacancy_id)

    if not vacancy:
        return api_error('Вакансия не найдена.', 404)

    if (
        g.api_user.role != 'admin'
        and (
            g.api_user.role != 'employer'
            or vacancy.employer_id != g.api_user.id
        )
    ):
        return api_error(
            'Недостаточно прав для удаления этой вакансии.',
            403
        )

    db.session.delete(vacancy)
    db.session.commit()

    return jsonify({
        'message': 'Вакансия удалена.'
    }), 200


@app.route('/api/me', methods=['GET'])
@jwt_required_api
def api_me():
    user = g.api_user

    return jsonify({
        'id': user.id,
        'email': user.email,
        'full_name': user.full_name,
        'role': user.role
    }), 200


@app.route('/api/applications', methods=['GET'])
@jwt_required_api
def api_applications():
    user = g.api_user

    if user.role == 'user':
        records = Application.query.filter_by(
            user_id=user.id
        ).all()

    elif user.role == 'employer':
        records = Application.query.join(Vacancy).filter(
            Vacancy.employer_id == user.id
        ).all()

    else:
        records = Application.query.all()

    return jsonify([
        {
            'id': a.id,
            'user_id': a.user_id,
            'vacancy_id': a.vacancy_id,
            'status': a.status,
            'employer_status': a.employer_status,
            'created_at': a.created_at.isoformat()
        }
        for a in records
    ]), 200


# --- СТАРЫЕ МАРШРУТЫ ---

@app.errorhandler(403)
def forbidden(e):
    return render_template('403.html'), 403


@app.route('/health/')
def health():
    return {
        "status": "ok",
        "service": "JobTracker"
    }


if __name__ == '__main__':
    app.run(
        debug=os.getenv('DEBUG', 'false').lower() == 'true'
    )
