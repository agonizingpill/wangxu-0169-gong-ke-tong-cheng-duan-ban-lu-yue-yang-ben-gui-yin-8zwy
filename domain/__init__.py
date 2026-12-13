"""工刻 · 同城短班履约样本归因。按命令和资源名称注册业务入口。"""
from domain import post_handler
from domain import display_handler
from domain import apply_handler
from domain import clock_handler
from domain import mature_handler

ACTIONS = {
    'post': post_handler,
    'display': display_handler,
    'apply': apply_handler,
    'clock': clock_handler,
    'mature': mature_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '工刻 · 同城短班履约样本归因'
