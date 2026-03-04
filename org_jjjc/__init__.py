# 项目名/__init__.py
import pymysql

# 将 pymysql 伪装成 MySQLdb
pymysql.install_as_MySQLdb()

# 可选：添加版本信息提示
print("PyMySQL 已成功配置为 MySQL 驱动")