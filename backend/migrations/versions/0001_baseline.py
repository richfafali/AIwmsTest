"""Frozen schema before security column extensions. No application imports."""
from alembic import op
import sqlalchemy as sa
revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def populate(operations):
    operations.create_table('api_case_datasets',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('case_id', sa.BigInteger(), nullable=False),
    sa.Column('name', sa.String(length=128), nullable=True),
    sa.Column('rows', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_api_case_datasets_case_id'), 'api_case_datasets', ['case_id'], unique=False)
    operations.create_table('api_case_versions',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('case_id', sa.BigInteger(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('snapshot', sa.JSON(), nullable=True),
    sa.Column('changed_by', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_api_case_versions_case_id'), 'api_case_versions', ['case_id'], unique=False)
    operations.create_table('api_cases',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('case_no', sa.String(length=32), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('system_name', sa.String(length=32), nullable=False),
    sa.Column('module', sa.String(length=64), nullable=True),
    sa.Column('priority', sa.String(length=4), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('method', sa.String(length=10), nullable=False),
    sa.Column('url', sa.String(length=1024), nullable=False),
    sa.Column('headers', sa.JSON(), nullable=True),
    sa.Column('params', sa.JSON(), nullable=True),
    sa.Column('body_type', sa.String(length=16), nullable=True),
    sa.Column('body', sa.Text(), nullable=True),
    sa.Column('form_data', sa.JSON(), nullable=True),
    sa.Column('file_field', sa.String(length=64), nullable=True),
    sa.Column('assert_rules', sa.JSON(), nullable=True),
    sa.Column('pre_condition', sa.Text(), nullable=True),
    sa.Column('post_action', sa.Text(), nullable=True),
    sa.Column('pre_script', sa.Text(), nullable=True),
    sa.Column('post_script', sa.Text(), nullable=True),
    sa.Column('extract_rules', sa.JSON(), nullable=True),
    sa.Column('env_config_id', sa.BigInteger(), nullable=True),
    sa.Column('tags', sa.JSON(), nullable=True),
    sa.Column('creator', sa.String(length=64), nullable=True),
    sa.Column('updater', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('case_no')
    )
    operations.create_index(operations.f('ix_api_cases_module'), 'api_cases', ['module'], unique=False)
    operations.create_index(operations.f('ix_api_cases_priority'), 'api_cases', ['priority'], unique=False)
    operations.create_index(operations.f('ix_api_cases_status'), 'api_cases', ['status'], unique=False)
    operations.create_index(operations.f('ix_api_cases_system_name'), 'api_cases', ['system_name'], unique=False)
    operations.create_table('api_debug_folders',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('system_name', sa.String(length=32), nullable=False),
    sa.Column('name', sa.String(length=128), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=True),
    sa.Column('creator', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_api_debug_folders_system_name'), 'api_debug_folders', ['system_name'], unique=False)
    operations.create_table('api_debug_history',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('method', sa.String(length=10), nullable=True),
    sa.Column('url', sa.String(length=1024), nullable=True),
    sa.Column('headers', sa.Text(), nullable=True),
    sa.Column('params', sa.Text(), nullable=True),
    sa.Column('body', sa.Text(), nullable=True),
    sa.Column('body_type', sa.String(length=16), nullable=True),
    sa.Column('env_config_id', sa.BigInteger(), nullable=True),
    sa.Column('resp_status', sa.Integer(), nullable=True),
    sa.Column('resp_time_ms', sa.Integer(), nullable=True),
    sa.Column('variables_snapshot', sa.JSON(), nullable=True),
    sa.Column('operator', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_table('api_debug_requests',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('folder_id', sa.BigInteger(), nullable=True),
    sa.Column('system_name', sa.String(length=32), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('method', sa.String(length=10), nullable=False),
    sa.Column('url', sa.String(length=1024), nullable=True),
    sa.Column('headers', sa.JSON(), nullable=True),
    sa.Column('params', sa.JSON(), nullable=True),
    sa.Column('body_type', sa.String(length=16), nullable=True),
    sa.Column('body', sa.Text(), nullable=True),
    sa.Column('form_data', sa.JSON(), nullable=True),
    sa.Column('file_field', sa.String(length=64), nullable=True),
    sa.Column('env_config_id', sa.BigInteger(), nullable=True),
    sa.Column('assert_rules', sa.JSON(), nullable=True),
    sa.Column('extract_rules', sa.JSON(), nullable=True),
    sa.Column('temp_variables', sa.JSON(), nullable=True),
    sa.Column('csv_enabled', sa.Integer(), nullable=True),
    sa.Column('sort_order', sa.Integer(), nullable=True),
    sa.Column('creator', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_api_debug_requests_folder_id'), 'api_debug_requests', ['folder_id'], unique=False)
    operations.create_index(operations.f('ix_api_debug_requests_system_name'), 'api_debug_requests', ['system_name'], unique=False)
    operations.create_table('api_flow_steps',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('flow_id', sa.BigInteger(), nullable=False),
    sa.Column('step_no', sa.Integer(), nullable=False),
    sa.Column('api_case_id', sa.BigInteger(), nullable=True),
    sa.Column('name', sa.String(length=255), nullable=True),
    sa.Column('enabled', sa.Integer(), nullable=True),
    sa.Column('condition', sa.String(length=512), nullable=True),
    sa.Column('loop_count', sa.Integer(), nullable=True),
    sa.Column('skip_on_fail', sa.Integer(), nullable=True),
    sa.Column('force_pass', sa.Integer(), nullable=True),
    sa.Column('extract_rules', sa.JSON(), nullable=True),
    sa.Column('assert_override', sa.JSON(), nullable=True),
    sa.Column('retry_count', sa.Integer(), nullable=True),
    sa.Column('retry_interval', sa.Integer(), nullable=True),
    sa.Column('on_fail', sa.String(length=16), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_api_flow_steps_flow_id'), 'api_flow_steps', ['flow_id'], unique=False)
    operations.create_table('api_flows',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('flow_no', sa.String(length=32), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('system_name', sa.String(length=32), nullable=False),
    sa.Column('module', sa.String(length=64), nullable=True),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('env_config_id', sa.BigInteger(), nullable=True),
    sa.Column('scenario_id', sa.BigInteger(), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('fail_strategy', sa.String(length=16), nullable=True),
    sa.Column('creator', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('flow_no')
    )
    operations.create_index(operations.f('ix_api_flows_status'), 'api_flows', ['status'], unique=False)
    operations.create_index(operations.f('ix_api_flows_system_name'), 'api_flows', ['system_name'], unique=False)
    operations.create_table('api_run_steps',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('run_id', sa.BigInteger(), nullable=False),
    sa.Column('step_no', sa.Integer(), nullable=False),
    sa.Column('api_case_id', sa.BigInteger(), nullable=True),
    sa.Column('name', sa.String(length=255), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=True),
    sa.Column('req_method', sa.String(length=10), nullable=True),
    sa.Column('req_url', sa.String(length=1024), nullable=True),
    sa.Column('req_headers', sa.Text(), nullable=True),
    sa.Column('req_body', sa.Text(), nullable=True),
    sa.Column('resp_status', sa.Integer(), nullable=True),
    sa.Column('resp_headers', sa.Text(), nullable=True),
    sa.Column('resp_body', sa.Text(), nullable=True),
    sa.Column('resp_time_ms', sa.Integer(), nullable=True),
    sa.Column('resp_size', sa.Integer(), nullable=True),
    sa.Column('assert_results', sa.JSON(), nullable=True),
    sa.Column('failure_reason', sa.Text(), nullable=True),
    sa.Column('extracted_vars', sa.JSON(), nullable=True),
    sa.Column('retry_times', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_api_run_steps_run_id'), 'api_run_steps', ['run_id'], unique=False)
    operations.create_table('api_runs',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('run_no', sa.String(length=32), nullable=False),
    sa.Column('run_type', sa.String(length=16), nullable=False),
    sa.Column('ref_id', sa.BigInteger(), nullable=True),
    sa.Column('flow_id', sa.BigInteger(), nullable=True),
    sa.Column('name', sa.String(length=255), nullable=True),
    sa.Column('env_config_id', sa.BigInteger(), nullable=True),
    sa.Column('trigger', sa.String(length=16), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('total', sa.Integer(), nullable=True),
    sa.Column('passed', sa.Integer(), nullable=True),
    sa.Column('failed', sa.Integer(), nullable=True),
    sa.Column('blocked', sa.Integer(), nullable=True),
    sa.Column('skipped', sa.Integer(), nullable=True),
    sa.Column('pass_rate', sa.Integer(), nullable=True),
    sa.Column('started_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('finished_at', sa.DateTime(), nullable=True),
    sa.Column('duration', sa.Integer(), nullable=True),
    sa.Column('operator', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('run_no')
    )
    operations.create_index(operations.f('ix_api_runs_run_type'), 'api_runs', ['run_type'], unique=False)
    operations.create_index(operations.f('ix_api_runs_status'), 'api_runs', ['status'], unique=False)
    operations.create_table('api_tasks',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('task_no', sa.String(length=32), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('target_type', sa.String(length=16), nullable=False),
    sa.Column('target_ids', sa.JSON(), nullable=True),
    sa.Column('env_config_id', sa.BigInteger(), nullable=True),
    sa.Column('trigger_type', sa.String(length=16), nullable=True),
    sa.Column('cron_expr', sa.String(length=64), nullable=True),
    sa.Column('enabled', sa.Integer(), nullable=True),
    sa.Column('notify', sa.JSON(), nullable=True),
    sa.Column('last_run_at', sa.DateTime(), nullable=True),
    sa.Column('last_status', sa.String(length=16), nullable=True),
    sa.Column('last_run_id', sa.BigInteger(), nullable=True),
    sa.Column('owner', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('task_no')
    )
    operations.create_table('defects',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('defect_no', sa.String(length=32), nullable=False),
    sa.Column('execution_id', sa.BigInteger(), nullable=True),
    sa.Column('case_id', sa.BigInteger(), nullable=True),
    sa.Column('source_type', sa.String(length=16), nullable=True),
    sa.Column('api_case_id', sa.BigInteger(), nullable=True),
    sa.Column('api_flow_id', sa.BigInteger(), nullable=True),
    sa.Column('api_run_step_id', sa.BigInteger(), nullable=True),
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('severity', sa.String(length=16), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('reporter', sa.String(length=64), nullable=True),
    sa.Column('assignee', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('defect_no')
    )
    operations.create_index(operations.f('ix_defects_severity'), 'defects', ['severity'], unique=False)
    operations.create_index(operations.f('ix_defects_status'), 'defects', ['status'], unique=False)
    operations.create_table('env_configs',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('name', sa.String(length=64), nullable=False),
    sa.Column('category', sa.String(length=16), nullable=False),
    sa.Column('site', sa.String(length=16), nullable=True),
    sa.Column('system_type', sa.String(length=16), nullable=True),
    sa.Column('env_type', sa.String(length=16), nullable=False),
    sa.Column('base_url', sa.String(length=255), nullable=True),
    sa.Column('db_type', sa.String(length=32), nullable=False),
    sa.Column('db_host', sa.String(length=128), nullable=False),
    sa.Column('db_port', sa.Integer(), nullable=False),
    sa.Column('db_name', sa.String(length=64), nullable=False),
    sa.Column('db_user', sa.String(length=64), nullable=False),
    sa.Column('db_password', sa.String(length=128), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('remark', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_env_configs_category'), 'env_configs', ['category'], unique=False)
    operations.create_index(operations.f('ix_env_configs_env_type'), 'env_configs', ['env_type'], unique=False)
    operations.create_index(operations.f('ix_env_configs_name'), 'env_configs', ['name'], unique=False)
    operations.create_index(operations.f('ix_env_configs_status'), 'env_configs', ['status'], unique=False)
    operations.create_table('env_db_configs',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('env_config_id', sa.BigInteger(), nullable=False),
    sa.Column('name', sa.String(length=64), nullable=False),
    sa.Column('db_type', sa.String(length=32), nullable=False),
    sa.Column('db_host', sa.String(length=128), nullable=True),
    sa.Column('db_port', sa.Integer(), nullable=True),
    sa.Column('db_name', sa.String(length=64), nullable=True),
    sa.Column('db_user', sa.String(length=64), nullable=True),
    sa.Column('db_password', sa.String(length=128), nullable=True),
    sa.Column('remark', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_env_db_configs_env_config_id'), 'env_db_configs', ['env_config_id'], unique=False)
    operations.create_table('env_variables',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('env_config_id', sa.BigInteger(), nullable=True),
    sa.Column('var_key', sa.String(length=64), nullable=False),
    sa.Column('var_value', sa.Text(), nullable=False),
    sa.Column('var_type', sa.String(length=16), nullable=False),
    sa.Column('category', sa.String(length=32), nullable=False),
    sa.Column('description', sa.String(length=255), nullable=True),
    sa.Column('is_encrypted', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_env_variables_env_config_id'), 'env_variables', ['env_config_id'], unique=False)
    operations.create_table('operation_logs',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('env_key', sa.String(length=32), nullable=True),
    sa.Column('env_name', sa.String(length=64), nullable=True),
    sa.Column('message', sa.Text(), nullable=False),
    sa.Column('level', sa.String(length=16), nullable=False),
    sa.Column('task_id', sa.String(length=32), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_operation_logs_created_at'), 'operation_logs', ['created_at'], unique=False)
    operations.create_index(operations.f('ix_operation_logs_env_key'), 'operation_logs', ['env_key'], unique=False)
    operations.create_index(operations.f('ix_operation_logs_level'), 'operation_logs', ['level'], unique=False)
    operations.create_table('scenario_steps',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('scenario_id', sa.BigInteger(), nullable=False),
    sa.Column('step_no', sa.Integer(), nullable=False),
    sa.Column('case_id', sa.BigInteger(), nullable=True),
    sa.Column('action', sa.Text(), nullable=True),
    sa.Column('expected', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_scenario_steps_scenario_id'), 'scenario_steps', ['scenario_id'], unique=False)
    operations.create_table('scenarios',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('scenario_no', sa.String(length=32), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('system', sa.String(length=32), nullable=False),
    sa.Column('wms_module', sa.String(length=32), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('scenario_type', sa.String(length=16), nullable=True),
    sa.Column('difficulty', sa.String(length=16), nullable=True),
    sa.Column('estimated_duration', sa.Integer(), nullable=True),
    sa.Column('creator', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('scenario_no')
    )
    operations.create_index(operations.f('ix_scenarios_system'), 'scenarios', ['system'], unique=False)
    operations.create_index(operations.f('ix_scenarios_wms_module'), 'scenarios', ['wms_module'], unique=False)
    operations.create_table('stock_watches',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('market', sa.String(length=8), nullable=False),
    sa.Column('code', sa.String(length=16), nullable=False),
    sa.Column('name', sa.String(length=64), nullable=True),
    sa.Column('sort_order', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('market', 'code', name='uk_stock_market_code')
    )
    operations.create_table('test_cases',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('case_no', sa.String(length=32), nullable=False),
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('wms_module', sa.String(length=32), nullable=False),
    sa.Column('sub_module', sa.String(length=64), nullable=True),
    sa.Column('case_type', sa.String(length=16), nullable=True),
    sa.Column('priority', sa.String(length=4), nullable=False),
    sa.Column('pre_condition', sa.Text(), nullable=True),
    sa.Column('expected_result', sa.Text(), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('tags', sa.JSON(), nullable=True),
    sa.Column('creator', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('case_no')
    )
    operations.create_index(operations.f('ix_test_cases_priority'), 'test_cases', ['priority'], unique=False)
    operations.create_index(operations.f('ix_test_cases_status'), 'test_cases', ['status'], unique=False)
    operations.create_index(operations.f('ix_test_cases_wms_module'), 'test_cases', ['wms_module'], unique=False)
    operations.create_table('test_executions',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('plan_id', sa.BigInteger(), nullable=False),
    sa.Column('case_id', sa.BigInteger(), nullable=False),
    sa.Column('executor', sa.String(length=64), nullable=True),
    sa.Column('execution_status', sa.String(length=16), nullable=False),
    sa.Column('actual_result', sa.Text(), nullable=True),
    sa.Column('executed_at', sa.DateTime(), nullable=True),
    sa.Column('duration', sa.Integer(), nullable=True),
    sa.Column('remark', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_test_executions_case_id'), 'test_executions', ['case_id'], unique=False)
    operations.create_index(operations.f('ix_test_executions_execution_status'), 'test_executions', ['execution_status'], unique=False)
    operations.create_index(operations.f('ix_test_executions_plan_id'), 'test_executions', ['plan_id'], unique=False)
    operations.create_table('test_plan_cases',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('plan_id', sa.BigInteger(), nullable=False),
    sa.Column('case_id', sa.BigInteger(), nullable=False),
    sa.Column('assigned_to', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('plan_id', 'case_id', name='uk_plan_case')
    )
    operations.create_table('test_plans',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('plan_no', sa.String(length=32), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('wms_module', sa.String(length=32), nullable=True),
    sa.Column('version', sa.String(length=32), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=True),
    sa.Column('end_date', sa.Date(), nullable=True),
    sa.Column('owner', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('plan_no')
    )
    operations.create_index(operations.f('ix_test_plans_status'), 'test_plans', ['status'], unique=False)
    operations.create_table('test_steps',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('case_id', sa.BigInteger(), nullable=False),
    sa.Column('step_no', sa.Integer(), nullable=False),
    sa.Column('action', sa.Text(), nullable=False),
    sa.Column('expected', sa.Text(), nullable=True),
    sa.Column('test_data', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_test_steps_case_id'), 'test_steps', ['case_id'], unique=False)
    operations.create_table('users',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('username', sa.String(length=64), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('display_name', sa.String(length=64), nullable=True),
    sa.Column('role', sa.String(length=16), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    operations.create_index(operations.f('ix_users_username'), 'users', ['username'], unique=True)



def upgrade():
    populate(op)


def downgrade():
    raise RuntimeError("baseline removal requires an approved backup restore")
