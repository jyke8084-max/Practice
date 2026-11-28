from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from database import db

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.BigInteger, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True) # Добавлен index для Т13
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='user')
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    applications = db.relationship('Application', back_populates='user', cascade='all, delete-orphan')
    vacancies = db.relationship('Vacancy', back_populates='employer', cascade='all, delete-orphan')
    resumes = db.relationship('Resume', back_populates='user', cascade='all, delete-orphan')
    ai_messages = db.relationship('AIMessage', back_populates='user', cascade='all, delete-orphan') # Для ИИ

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Vacancy(db.Model):
    __tablename__ = 'vacancies'
    id = db.Column(db.BigInteger, primary_key=True)
    employer_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False, index=True) # Индекс для поиска
    description = db.Column(db.Text, nullable=False)
    salary = db.Column(db.String(100))
    status = db.Column(db.String(20), nullable=False, default='open')
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    employer = db.relationship('User', back_populates='vacancies')
    applications = db.relationship('Application', back_populates='vacancy', cascade='all, delete-orphan')

class Application(db.Model):
    __tablename__ = 'applications'
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    vacancy_id = db.Column(db.BigInteger, db.ForeignKey('vacancies.id', ondelete='CASCADE'), nullable=True, index=True)
    status = db.Column(db.String(30), nullable=False, default='sent')
    employer_status = db.Column(db.String(20), nullable=False, default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    user = db.relationship('User', back_populates='applications')
    vacancy = db.relationship('Vacancy', back_populates='applications')
    messages = db.relationship('Message', back_populates='application', cascade='all, delete-orphan')

class Message(db.Model):
    __tablename__ = 'messages'
    id = db.Column(db.BigInteger, primary_key=True)
    application_id = db.Column(db.BigInteger, db.ForeignKey('applications.id', ondelete='CASCADE'), nullable=False, index=True)
    sender_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    application = db.relationship('Application', back_populates='messages')
    sender = db.relationship('User')

class Resume(db.Model):
    __tablename__ = 'resumes'
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    skills = db.Column(db.Text)
    experience = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    user = db.relationship('User', back_populates='resumes')

class PasswordResetToken(db.Model):
    __tablename__ = 'password_reset_token'
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    user = db.relationship('User')

# НОВАЯ МОДЕЛЬ ДЛЯ ИИ-АГЕНТА (Тема 13)
class AIMessage(db.Model):
    __tablename__ = 'ai_messages'
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)  # 'user' или 'assistant'
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    
    user = db.relationship('User', back_populates='ai_messages')