"""cases catalog：案例、案例版本与材料

Revision ID: 0003_cases_catalog
Revises: 0002_platform_files
Create Date: 2026-11-30

字段依据 docs/database.md「案例、材料、算法」。
先建 cases 与 case_versions，再用 ALTER 补 (case_id, current_version)
的可延迟外键，避免两表互相引用导致建表顺序无解。

建表归属：02 号票的工单写「Blocked by: None — can start immediately」，
12 号票写「Blocked by: 02」，故本票自带三张表；12 号票只加发布逻辑、
不重复建表。case_algorithms 待 13 号票建出 algorithms 表后由 14 号票补入。
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_cases_catalog"
down_revision = "0002_platform_files"
branch_labels = None
depends_on = None

KINDS = "'lecture','code','dataset','exercise','answer','reference','image','annotation','curve'"


def upgrade() -> None:
    op.create_table(
        "cases",
        sa.Column("case_id", sa.Text(), nullable=False),
        sa.Column("current_version", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("case_id"),
        sa.CheckConstraint("current_version >= 1", name="ck_cases_current_version"),
    )

    op.create_table(
        "case_versions",
        sa.Column("case_id", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("level", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.case_id"], name="fk_case_versions_case"),
        sa.PrimaryKeyConstraint("case_id", "version"),
        sa.CheckConstraint("version >= 1", name="ck_case_versions_version"),
    )
    op.create_index("ix_case_versions_category_level", "case_versions", ["category", "level"])

    # 循环外键必须在两张表都建好之后补。
    op.create_foreign_key(
        "fk_cases_current_version",
        "cases",
        "case_versions",
        ["case_id", "current_version"],
        ["case_id", "version"],
        deferrable=True,
        initially="DEFERRED",
    )

    op.create_table(
        "materials",
        sa.Column("material_id", sa.Text(), nullable=False),
        sa.Column("case_id", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("file_id", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("visibility", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["case_id", "version"],
            ["case_versions.case_id", "case_versions.version"],
            name="fk_materials_case_version",
        ),
        sa.ForeignKeyConstraint(["file_id"], ["files.file_id"], name="fk_materials_file"),
        sa.PrimaryKeyConstraint("material_id"),
        sa.CheckConstraint(f"kind IN ({KINDS})", name="ck_materials_kind"),
        sa.CheckConstraint("visibility IN ('course', 'staff')", name="ck_materials_visibility"),
    )
    op.create_index("ix_materials_case_version", "materials", ["case_id", "version"])


def downgrade() -> None:
    op.drop_index("ix_materials_case_version", table_name="materials")
    op.drop_table("materials")
    op.drop_constraint("fk_cases_current_version", "cases", type_="foreignkey")
    op.drop_index("ix_case_versions_category_level", table_name="case_versions")
    op.drop_table("case_versions")
    op.drop_table("cases")
