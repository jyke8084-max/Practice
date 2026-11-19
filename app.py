import os
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from flask import Flask, render_template, redirect, url_for, flash, request, abort, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message as MailMessage
from database import db
from models import User, PasswordResetToken, Application, Vacancy, Resume, Message
from forms import RegisterForm, LoginForm, ForgotPasswordForm, ResetPasswordForm, VacancyForm, MessageForm
from functools import wraps

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['SQLALCHEMY_DATABASE_URI'] = f"postgresql+psycopg://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['WTF_CSRF_ENABLED'] = True
db.init_app(app)

# Почта
app.config['MAIL_SERVER'] = 'smtp.mail.ru'
app.config['MAIL_PORT'] = 465
app.config['MAIL_USE_SSL'] = True
app.config['MAIL_USE_TLS'] = False
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME', 'your_email@mail.ru')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD', 'password')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_SUPPRESS_SEND'] = True
app.config['TESTING'] = False
mail = Mail(app)

# Авторизация
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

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

# Токены
TOKEN_TTL_MINUTES = 30
def create_reset_token(email):
    user = User.query.filter_by(email=email).first()
    if not user: return None
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
    reset_token = PasswordResetToken(user_id=user.id, token_hash=token_hash, expires_at=datetime.now(timezone.utc) + timedelta(minutes=TOKEN_TTL_MINUTES))
    db.session.add(reset_token)
    db.session.commit()
    return raw_token

def verify_reset_token(raw_token):
    token_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
    token_record = PasswordResetToken.query.filter_by(token_hash=token_hash).first()
    if not token_record or token_record.expires_at < datetime.now(timezone.utc) or token_record.used_at is not None:
        return None
    return token_record.user

# --- МАРШРУТЫ ---

@app.route('/')
def index():
    all_vacancies = Vacancy.query.filter_by(status='open').order_by(Vacancy.created_at.desc()).all()
    return render_template('index.html', vacancies=all_vacancies)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated: return redirect(url_for('profile'))
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(email=form.email.data, full_name=form.full_name.data, role=form.role.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Регистрация успешна. Войдите.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated: return redirect(url_for('profile'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash('Вы вошли.', 'success')
            return redirect(url_for('profile'))
        flash('Неверный email или пароль.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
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
    if current_user.is_authenticated: return redirect(url_for('profile'))
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user:
            token = create_reset_token(form.email.data)
            reset_url = url_for('reset_password', token=token, _external=True)
            msg = MailMessage('Восстановление пароля', recipients=[user.email])
            msg.body = f'Ссылка: {reset_url}'
            mail.send(msg)
            print(f"\n--- ПИСЬМО ОТПРАВЛЕНО ---\nСсылка: {reset_url}\n--------------------------\n")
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
        token_record = PasswordResetToken.query.filter_by(token_hash=token_hash).first()
        if token_record: token_record.used_at = datetime.now(timezone.utc)
        db.session.commit()
        flash('Пароль изменён.', 'success')
        return redirect(url_for('login'))
    return render_template('reset_password.html', form=form)

# --- БИРЖА ТРУДА ---

@app.route('/vacancies')
@login_required
def vacancies_list():
    all_vacancies = Vacancy.query.filter_by(status='open').order_by(Vacancy.created_at.desc()).all()
    return render_template('vacancies_list.html', vacancies=all_vacancies)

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

@app.route('/vacancies/apply/<int:vacancy_id>')
@login_required
def apply_vacancy(vacancy_id):
    if current_user.role != 'user':
        flash('Только соискатели могут откликаться.', 'danger')
        return redirect(url_for('vacancies_list'))
    vacancy = Vacancy.query.get_or_404(vacancy_id)
    existing = Application.query.filter_by(user_id=current_user.id, vacancy_id=vacancy.id).first()
    if existing:
        flash('Вы уже откликнулись.', 'warning')
        return redirect(url_for('vacancies_list'))
    app_record = Application(user_id=current_user.id, vacancy_id=vacancy.id, status='sent')
    db.session.add(app_record)
    db.session.commit()
    flash('Отклик отправлен!', 'success')
    return redirect(url_for('my_applications'))

@app.route('/employer/dashboard')
@login_required
@employer_required
def employer_dashboard():
    my_vacancies = Vacancy.query.filter_by(employer_id=current_user.id).all()
    return render_template('employer_dashboard.html', vacancies=my_vacancies)

@app.route('/employer/application/<int:app_id>/<action>')
@login_required
@employer_required
def update_application_status(app_id, action):
    app_record = Application.query.get_or_404(app_id)
    if app_record.vacancy.employer_id != current_user.id: abort(403)
    if action == 'accept': app_record.employer_status = 'accepted'
    elif action == 'reject': app_record.employer_status = 'rejected'
    db.session.commit()
    flash('Статус обновлен.', 'success')
    return redirect(url_for('employer_dashboard'))

# --- ЛИЧНЫЙ КАБИНЕТ СОИСКАТЕЛЯ ---
@app.route('/my-applications')
@login_required
def my_applications():
    if current_user.role != 'user': return redirect(url_for('profile'))
    apps = Application.query.filter_by(user_id=current_user.id).order_by(Application.created_at.desc()).all()
    return render_template('my_applications.html', applications=apps)

# --- ЧАТ ---
@app.route('/chat/<int:app_id>', methods=['GET', 'POST'])
@login_required
def chat(app_id):
    app_record = Application.query.get_or_404(app_id)
    
    # Проверка доступа: либо соискатель, либо работодатель этой вакансии
    if current_user.id != app_record.user_id and current_user.id != app_record.vacancy.employer_id:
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
        
    messages = Message.query.filter_by(application_id=app_id).order_by(Message.created_at.asc()).all()
    return render_template('chat.html', form=form, messages=messages, app=app_record)

# --- СТАРЫЕ МАРШРУТЫ ---
@app.errorhandler(403)
def forbidden(e): return render_template('403.html'), 403

@app.route('/health/')
def health(): return {"status": "ok", "service": "JobTracker"}

if __name__ == '__main__':
    app.run(debug=True)