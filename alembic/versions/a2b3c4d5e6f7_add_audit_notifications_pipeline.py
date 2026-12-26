"""add audit, notifications, pipeline tables

Revision ID: a2b3c4d5e6f7
Revises: ebaed4353268
Create Date: 2026-12-26 22:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a2b3c4d5e6f7'
down_revision: Union[str, Sequence[str], None] = 'ebaed4353268'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('audit_entries',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('tenant_id', sa.String(length=36), nullable=False),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('actor', sa.String(length=64), nullable=False),
        sa.Column('action', sa.String(length=64), nullable=False),
        sa.Column('resource_type', sa.String(length=64), nullable=False),
        sa.Column('resource_id', sa.String(length=128), nullable=False),
        sa.Column('detail', sa.Text(), nullable=True),
        sa.Column('content_hash', sa.String(length=64), nullable=False),
        sa.Column('prev_hash', sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_audit_resource', 'audit_entries', ['resource_id'])
    op.create_index('ix_audit_actor', 'audit_entries', ['actor'])

    op.create_table('notifications',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('tenant_id', sa.String(length=36), nullable=False),
        sa.Column('type', sa.String(length=32), nullable=False),
        sa.Column('priority', sa.String(length=16), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.Column('run_id', sa.String(length=36), nullable=True),
        sa.Column('channel_id', sa.String(length=36), nullable=True),
        sa.Column('action_url', sa.Text(), nullable=True),
        sa.Column('read', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_notif_tenant_read', 'notifications', ['tenant_id', 'read'])

    op.create_table('pipeline_runs',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('tenant_id', sa.String(length=36), nullable=False),
        sa.Column('channel_id', sa.String(length=36), nullable=True),
        sa.Column('topic', sa.Text(), nullable=True),
        sa.Column('current_stage', sa.String(length=32), nullable=True),
        sa.Column('overall_status', sa.String(length=16), nullable=False),
        sa.Column('stages_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table('channel_configs',
        sa.Column('channel_id', sa.String(length=36), nullable=False),
        sa.Column('tenant_id', sa.String(length=36), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('platform', sa.String(length=16), nullable=False, server_default='youtube'),
        sa.Column('language', sa.String(length=8), nullable=False, server_default='en'),
        sa.Column('timezone', sa.String(length=32), nullable=False, server_default='UTC'),
        sa.Column('cadence_per_week', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('voice_id', sa.String(length=64), nullable=True),
        sa.Column('style_guide', sa.Text(), nullable=True),
        sa.Column('brand_colors_json', sa.JSON(), nullable=True),
        sa.Column('enabled', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('channel_id'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
    )

    op.create_table('thumbnails',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('run_id', sa.String(length=36), nullable=False),
        sa.Column('concept_index', sa.Integer(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('style', sa.Text(), nullable=True),
        sa.Column('file_path', sa.Text(), nullable=True),
        sa.Column('file_hash', sa.String(length=64), nullable=True),
        sa.Column('selected', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['run_id'], ['production_runs.id']),
    )


def downgrade() -> None:
    op.drop_table('thumbnails')
    op.drop_table('channel_configs')
    op.drop_table('pipeline_runs')
    op.drop_table('notifications')
    op.drop_index('ix_audit_actor', 'audit_entries')
    op.drop_index('ix_audit_resource', 'audit_entries')
    op.drop_table('audit_entries')
