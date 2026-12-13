"""铁路货运多跳中转寻径。按命令和资源名称注册业务入口。"""
from domain import operate_handler
from domain import timetable_handler
from domain import tender_handler
from domain import route_handler
from domain import hold_handler

ACTIONS = {
    'operate': operate_handler,
    'timetable': timetable_handler,
    'tender': tender_handler,
    'route': route_handler,
    'hold': hold_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '铁路货运多跳中转寻径'
