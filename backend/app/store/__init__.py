"""SQLite 持久化 DAO 入口。"""
from __future__ import annotations

from ..config import DATA_DIR
from ..db import get_conn, read_snapshot, transaction
from . import knowledge, mistakes, training
from .common import mistake_lock, write_json_atomic
from .feedback import add_feedback, delete_feedback, list_feedback
from .knowledge import (
    apply_training_result,
    create_knowledge_point,
    delete_knowledge_point,
    find_matching,
    get_knowledge_point,
    list_knowledge_points,
    merge_knowledge_points,
    select_all_pending_knowledge_points,
    select_daily_knowledge_points,
    update_definition_if_empty,
    update_knowledge_point,
)
from .materials import (
    create_material,
    delete_material,
    get_material,
    list_materials,
    material_weight,
    pick_material,
    update_material,
)
from .mistakes import (
    add_or_merge_training_mistake,
    add_review_attempt,
    count_mistakes_for_student,
    count_pending_for_student,
    create_mistake,
    delete_mistake,
    get_mistake,
    list_mistakes,
    mark_mastered,
    reopen_mistake,
    review_attempt,
    update_mistake,
)
from .students import (
    create_student,
    delete_student,
    get_student,
    list_students,
    rename_student,
)
from .users import (
    consume_invite,
    count_users,
    create_invite,
    create_student_account,
    create_user,
    delete_invite,
    delete_student_account,
    get_account_for_student,
    get_user,
    get_user_by_username,
    list_invites,
    list_users,
    set_password,
)

__all__ = [name for name in globals() if not name.startswith("__")]
