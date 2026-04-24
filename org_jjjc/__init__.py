

# 伪装 mysqlclient 版本号，兼容 Django 5.x
import MySQLdb
MySQLdb.version_info = (2, 2, 1, 'final', 0)

# 可选：添加版本信息提示
print("PyMySQL 已成功配置为 MySQL 驱动")