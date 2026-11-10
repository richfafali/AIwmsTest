"""数据库连接测试工具（使用原生驱动直连，供环境配置与数据库配置共用）"""

# Oracle thick 模式初始化标志（进程级，仅初始化一次）
# 使用本机自带的 Instant Client（Navicat 附带的 11.2 版本，兼容旧版 Oracle 服务器）
_ORACLE_CLIENT_LIB_DIR = r"D:\soft\Navicat Premium 17\instantclient_11_2"
_oracle_thick_ready = False


def _ensure_oracle_thick():
    """启用 oracledb thick 模式以支持旧版 Oracle 服务器（11g 及更早）"""
    global _oracle_thick_ready
    if _oracle_thick_ready:
        return
    import oracledb
    try:
        oracledb.init_oracle_client(lib_dir=_ORACLE_CLIENT_LIB_DIR)
    except Exception:
        # 已初始化或路径异常时忽略，后续连接会暴露真实错误
        pass
    _oracle_thick_ready = True


def test_db_connection(db_type: str, db_host: str, db_port: int, db_name: str,
                       db_user: str, db_password: str):
    """测试数据库连接，返回 (success: bool, message: str)"""
    db_type = db_type or "mysql"

    # SQLite 走文件路径
    if db_type == "sqlite":
        if not db_name:
            return False, "请填写数据库文件路径"
        import sqlite3
        try:
            conn = sqlite3.connect(db_name)
            conn.execute("SELECT 1")
            conn.close()
            return True, "数据库连接成功"
        except Exception as e:
            return False, f"数据库连接失败：{e}"

    # 其他类型需要主机/库名/用户
    if not all([db_host, db_name, db_user]):
        return False, "主机地址、数据库名、用户名不能为空"

    try:
        if db_type == "mysql":
            import pymysql
            conn = pymysql.connect(
                host=db_host, port=db_port,
                user=db_user, password=db_password,
                database=db_name, connect_timeout=5,
            )
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.close()
            conn.close()
        elif db_type == "oracle":
            import oracledb
            _ensure_oracle_thick()
            conn = oracledb.connect(
                user=db_user, password=db_password,
                host=db_host, port=db_port,
                service_name=db_name,
            )
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM dual")
            cur.close()
            conn.close()
        elif db_type == "postgresql":
            import psycopg2
            conn = psycopg2.connect(
                host=db_host, port=db_port,
                user=db_user, password=db_password,
                dbname=db_name, connect_timeout=5,
            )
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.close()
            conn.close()
        elif db_type == "sqlserver":
            import pyodbc
            conn_str = (
                f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                f"SERVER={db_host},{db_port};"
                f"DATABASE={db_name};"
                f"UID={db_user};PWD={db_password};"
                f"TrustServerCertificate=yes;"
            )
            conn = pyodbc.connect(conn_str, timeout=5)
            conn.execute("SELECT 1")
            conn.close()
        else:
            return False, f"不支持的数据库类型：{db_type}"

        return True, "数据库连接成功"
    except ImportError as e:
        return False, f"数据库驱动未安装：{e.name}（请在后端环境安装对应驱动）"
    except Exception as e:
        msg = str(e)
        if len(msg) > 200:
            msg = msg[:200] + "..."
        return False, f"数据库连接失败：{msg}"
