"""Create JobTracker schema (initial revision including AI and indexes).

Revision ID: 35890a2a64ae
Revises:
"""
from alembic import op
import sqlalchemy as sa
revision = '35890a2a64ae'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('users',
        sa.Column('id', sa.BigInteger(), primary_key=True),
        sa.Column('email', sa.String(150), nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(150), nullable=False),
        sa.Column('role', sa.String(20), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)
    op.create_table('vacancies',
        sa.Column('id', sa.BigInteger(), primary_key=True),
        sa.Column('employer_id', sa.BigInteger(), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('salary', sa.String(100)),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['employer_id'], ['users.id'], ondelete='CASCADE'))
    op.create_index('ix_vacancies_employer_id', 'vacancies', ['employer_id'])
    op.create_index('ix_vacancies_title', 'vacancies', ['title'])
    op.create_table('applications',
        sa.Column('id', sa.BigInteger(), primary_key=True),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('vacancy_id', sa.BigInteger()),
        sa.Column('status', sa.String(30), nullable=False),
        sa.Column('employer_status', sa.String(20), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['vacancy_id'], ['vacancies.id'], ondelete='CASCADE'))
    op.create_index('ix_applications_user_id', 'applications', ['user_id'])
    op.create_index('ix_applications_vacancy_id', 'applications', ['vacancy_id'])
    op.create_table('messages',
        sa.Column('id', sa.BigInteger(), primary_key=True),
        sa.Column('application_id', sa.BigInteger(), nullable=False),
        sa.Column('sender_id', sa.BigInteger(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['sender_id'], ['users.id'], ondelete='CASCADE'))
    op.create_index('ix_messages_application_id', 'messages', ['application_id'])
    op.create_table('resumes',
        sa.Column('id', sa.BigInteger(), primary_key=True),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('skills', sa.Text()),
        sa.Column('experience', sa.Text()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'))
    op.create_index('ix_resumes_user_id', 'resumes', ['user_id'])
    op.create_table('password_reset_token',
        sa.Column('id', sa.BigInteger(), primary_key=True),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('token_hash', sa.String(64), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('used_at', sa.DateTime()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'))
    op.create_index('ix_password_reset_token_user_id', 'password_reset_token', ['user_id'])
    op.create_index('ix_password_reset_token_token_hash', 'password_reset_token', ['token_hash'], unique=True)
    op.create_index('ix_password_reset_token_expires_at', 'password_reset_token', ['expires_at'])
    op.create_table('ai_messages',
        sa.Column('id', sa.BigInteger(), primary_key=True),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('role', sa.String(20), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'))
    op.create_index('ix_ai_messages_created_at', 'ai_messages', ['created_at'])
    op.create_index('ix_ai_messages_user_id', 'ai_messages', ['user_id'])

def downgrade():
    for table, indexes in [('ai_messages',['ix_ai_messages_user_id','ix_ai_messages_created_at']), ('password_reset_token',['ix_password_reset_token_expires_at','ix_password_reset_token_token_hash','ix_password_reset_token_user_id']), ('resumes',['ix_resumes_user_id']), ('messages',['ix_messages_application_id']), ('applications',['ix_applications_vacancy_id','ix_applications_user_id']), ('vacancies',['ix_vacancies_title','ix_vacancies_employer_id']), ('users',['ix_users_email'])]:
        for idx in indexes: op.drop_index(idx, table_name=table)
    for table in ['ai_messages','password_reset_token','resumes','messages','applications','vacancies','users']:
        op.drop_table(table)
