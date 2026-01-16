#!/usr/bin/env python3
"""
Bet Calculator - 智能投注计算助手
"""

import sys
import os
from datetime import datetime
from tkinter import ttk
from tkinter import messagebox
import tkinter as tk
from ttkbootstrap.widgets.scrolled import ScrolledFrame
import ttkbootstrap as ttk
import logging
import csv

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

# 导入自定义模块
from config import settings
from core.calculations import BetCalculator
from utils.logger import get_logger
from utils.error_handler import ErrorHandler

# 导入基础组件标签页
from ui.components import KellyTab, HistoryTab, MultiBetTab

# 导入扩展标签页
from ui.extended_components import ManualEntryTab, AnalyticsTab

# 配置日志 - 使用项目统一的结构化日志系统
from utils.logger import get_logger
logger = get_logger('main')

logger.info('应用程序启动', version='1.5', startup_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'))


# ==========================================
# 🔒 核心认证配置
# ==========================================
FIXED_UID = "9799848950"          # 10位 UID
FIXED_PASSWORD_RAW = "QHcAZeFo"   # 密码
FIXED_PASSWORD_STORED = FIXED_PASSWORD_RAW[::-1]  # 反转存储的密码


class BetApp:
    """博彩计算器主应用"""

    def __init__(self, root):
        """初始化应用程序"""
        self.root = root
        self.setup_window()
        self.setup_auth()  # 先显示登录界面

    def setup_window(self):
        """配置窗口属性"""
        self.root.title("🏆 博弈大师 - 专业套利 & 凯利策略计算器")
        self.root.geometry("1366x768")  # 更标准的现代分辨率
        self.root.minsize(1200, 700)
        
        # 设置程序图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
        if os.path.exists(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except:
                pass  # 忽略图标加载错误

    def setup_auth(self):
        """设置现代化登录界面"""
        logger.info("正在创建登录窗口...")
        self.auth_window = ttk.Toplevel(self.root)
        self.auth_window.title("🔐 系统登录 - 博弈大师")
        self.auth_window.geometry("500x380")
        self.auth_window.transient(self.root)
        self.auth_window.grab_set()
        self.auth_window.resizable(False, False)
        
        # 确保窗口显示在屏幕中央且是最顶层窗口
        self.auth_window.lift()  # 提升到顶层
        self.auth_window.attributes('-topmost', True)  # 始终在最顶层
        self.auth_window.after_idle(self.auth_window.attributes, '-topmost', False)  # 允许其他窗口成为顶层
        
        # 居中显示
        self.auth_window.update_idletasks()
        width = self.auth_window.winfo_width()
        height = self.auth_window.winfo_height()
        x = (self.auth_window.winfo_screenwidth() // 2) - (width // 2)
        y = (self.auth_window.winfo_screenheight() // 2) - (height // 2)
        self.auth_window.geometry(f"{width}x{height}+{x}+{y}")
        
        logger.info("登录窗口创建完成")

        # --- 标题区域 ---
        header_frame = ttk.Frame(self.auth_window, padding=(0, 30, 0, 20))
        header_frame.pack(fill=tk.X)
        
        title_label = ttk.Label(
            header_frame,
            text="🏆 博弈大师",
            font=('Microsoft YaHei', 20, 'bold'),
            foreground='#1890ff'
        )
        title_label.pack(pady=(0, 5))
        
        subtitle_label = ttk.Label(
            header_frame,
            text="专业套利 & 凯利策略计算工具",
            font=('Microsoft YaHei', 10),
            foreground='#666666'
        )
        subtitle_label.pack()

        # --- 登录表单区域 ---
        form_frame = ttk.Labelframe(
            self.auth_window,
            text="请登录您的账户",
            padding=20
        )
        form_frame.pack(fill=tk.X, padx=30, pady=10)

        # UID 信息
        uid_label = ttk.Label(form_frame, text="用户ID:", font=('Microsoft YaHei', 11), background='#f8f9fa')
        uid_label.grid(row=0, column=0, sticky=tk.W, pady=10)
        
        uid_entry = ttk.Entry(form_frame, width=30, font=('Microsoft YaHei', 10))
        uid_entry.insert(0, FIXED_UID)
        uid_entry.config(state='readonly', foreground='#8c8c8c')
        uid_entry.grid(row=0, column=1, pady=10, padx=(10, 0))

        # 密码输入
        pass_label = ttk.Label(form_frame, text="密 码:", font=('Microsoft YaHei', 11), background='#f8f9fa')
        pass_label.grid(row=1, column=0, sticky=tk.W, pady=10)
        
        self.pass_entry = ttk.Entry(form_frame, show="●", width=30, font=('Microsoft YaHei', 10))
        self.pass_entry.grid(row=1, column=1, pady=10, padx=(10, 0))
        self.pass_entry.bind('<Return>', lambda e: self.check_auth())
        self.pass_entry.bind('<FocusIn>', lambda e: self.show_input_hint("请输入密码"))
        self.pass_entry.bind('<FocusOut>', lambda e: self.hide_input_hint())

        # --- 功能按钮区域 ---
        btn_frame = ttk.Frame(self.auth_window, padding=20)
        btn_frame.pack(fill=tk.X, padx=30)
        
        # 验证按钮
        login_btn = ttk.Button(
            btn_frame,
            text="验证登录",
            command=self.check_auth,
            bootstyle='primary',
            width=15,
            style="LoginButton.TButton"
        )
        login_btn.pack(side=tk.LEFT, padx=(0, 10))
        login_btn.bind('<Enter>', lambda e: self.on_button_hover(e, "确认密码并登录"))
        login_btn.bind('<Leave>', lambda e: self.on_button_leave(e))
        
        # 退出按钮
        exit_btn = ttk.Button(
            btn_frame,
            text="退出系统",
            command=self.root.destroy,
            bootstyle='outline-danger',
            width=15
        )
        exit_btn.pack(side=tk.LEFT)
        exit_btn.bind('<Enter>', lambda e: self.on_button_hover(e, "关闭应用程序"))
        exit_btn.bind('<Leave>', lambda e: self.on_button_leave(e))

        # --- 信息提示区域 ---
        info_frame = ttk.Frame(self.auth_window)
        info_frame.pack(fill=tk.X, padx=30, pady=(0, 20))

        # 使用提示
        self.hint_label = ttk.Label(
            info_frame,
            text="💡 提示：输入密码后按回车键或点击验证登录",
            font=('Microsoft YaHei', 9),
            foreground='#999999'
        )
        self.hint_label.pack(anchor=tk.CENTER)

        # 风险提示
        risk_label = ttk.Label(
            info_frame,
            text="⚠️ 警告：赌博有风险，下注需谨慎！",
            font=('Microsoft YaHei', 10, 'bold'),
            foreground='#f5222d'
        )
        risk_label.pack(anchor=tk.CENTER, pady=10)

    def check_auth(self):
        """验证登录密码"""
        user_input = self.pass_entry.get()
        if user_input[::-1] == FIXED_PASSWORD_STORED:
            self.auth_window.destroy()
            self.setup_ui()  # 登录成功后显示主界面
            self.show_welcome_message()
        else:
            messagebox.showerror(
                "访问拒绝",
                "密码错误，请重新输入！",
                parent=self.auth_window
            )
            self.pass_entry.delete(0, tk.END)
            self.pass_entry.focus()
    
    def show_input_hint(self, hint_text):
        """显示输入提示"""
        # 更新提示标签
        self.hint_label.config(text=f"💡 {hint_text}")
    
    def hide_input_hint(self):
        """隐藏输入提示，恢复为默认文本"""
        self.hint_label.config(text="💡 提示：输入密码后按回车键或点击验证登录")
    
    def on_button_hover(self, event, tooltip_text):
        """按钮悬停效果"""
        widget = event.widget
        widget.configure(style="Hover.TButton")
        # 临时修改样式配置用于悬停效果
        style = ttk.Style()
        style.configure("Hover.TButton",
                       font=('Microsoft YaHei', 11, 'bold'),
                       padding=12,
                       width=15,
                       background='#40a9ff',
                       foreground='white')
    
    def on_button_leave(self, event):
        """按钮离开悬停时的效果"""
        widget = event.widget
        if widget['text'] == "验证登录":
            widget.configure(style="LoginButton.TButton")
        else:
            widget.configure(bootstyle='outline-danger')

    def show_welcome_message(self):
        """显示欢迎信息（非阻塞方式）"""
        # 创建一个自定义的欢迎窗口，而不是使用阻塞的messagebox
        welcome_window = ttk.Toplevel(self.root)
        welcome_window.title("欢迎使用")
        welcome_window.geometry("500x300")
        welcome_window.resizable(False, False)
        welcome_window.transient(self.root)  # 设置为子窗口
        welcome_window.grab_set()  # 模态窗口
        
        # 设置窗口居中
        welcome_window.update_idletasks()
        x = (welcome_window.winfo_screenwidth() // 2) - (500 // 2)
        y = (welcome_window.winfo_screenheight() // 2) - (300 // 2)
        welcome_window.geometry(f"500x300+{x}+{y}")
        
        # 创建内容框架
        content_frame = ttk.Frame(welcome_window, padding=20)
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题
        title_label = ttk.Label(
            content_frame,
            text="🏆 博弈大师 - 专业套利 & 凯利策略计算器",
            font=('Microsoft YaHei', 14, 'bold'),
            foreground='#1890ff'
        )
        title_label.pack(pady=(0, 15))
        
        # 使用提示
        tips_text = ("💡 使用提示：\n" 
                    "- 选择相应的标签页进行计算\n" 
                    "- 输入数据后点击计算按钮\n" 
                    "- 查看实时结果分析\n" 
                    "- 历史记录可追踪您的操作")
        tips_label = ttk.Label(
            content_frame,
            text=tips_text,
            font=('Microsoft YaHei', 11),
            foreground='#cccccc',
            justify=tk.LEFT
        )
        tips_label.pack(anchor=tk.W, pady=(0, 15))
        
        # 温馨提示
        warning_label = ttk.Label(
            content_frame,
            text="⚠️ 温馨提示：赌博有风险，下注需谨慎！",
            font=('Microsoft YaHei', 11, 'bold'),
            foreground='#ff4d4f'
        )
        warning_label.pack(anchor=tk.W, pady=(0, 20))
        
        # 关闭按钮
        close_btn = ttk.Button(
            content_frame,
            text="开始使用",
            style='Primary.TButton',
            command=welcome_window.destroy,
            width=15
        )
        close_btn.pack(anchor=tk.CENTER)

    def setup_ui(self):
        """设置现代化用户界面"""
        # 全局样式配置 - 科技感暗色主题
        style = ttk.Style(theme='darkly')
        
        # 标签样式
        style.configure('Title.TLabel', 
                       font=('Microsoft YaHei', 16, 'bold'),
                       foreground='#1890ff',
                       background='#1e1e1e')
        style.configure('Subtitle.TLabel', 
                       font=('Microsoft YaHei', 11),
                       foreground='#722ed1',
                       background='#1e1e1e')
        style.configure('StatusBar.TLabel',
                       font=('Microsoft YaHei', 9),
                       foreground='#52c41a',
                       background='#2c2c2c')
        
        # 标签页样式
        style.configure('Tab.TNotebook', 
                       padding=12,
                       background='#1e1e1e',
                       borderwidth=0)
        style.configure('Tab.TNotebook.Tab',
                       font=('Microsoft YaHei', 10, 'bold'),
                       padding=15,
                       background='#2d2d30',
                       foreground='#cccccc')
        style.map('Tab.TNotebook.Tab',
                  background=[('selected', '#1890ff'), ('active', '#3e3e42')],
                  foreground=[('selected', 'white'), ('active', 'white')])
        
        # 按钮样式
        style.configure('Primary.TButton',
                       font=('Microsoft YaHei', 10, 'bold'),
                       padding=10,
                       width=15,
                       background='#1890ff',
                       foreground='white')
        style.configure('Success.TButton',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#52c41a',
                       foreground='white')
        style.configure('Danger.TButton',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#f5222d',
                       foreground='white')
        style.configure('Info.TButton',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#1890ff',
                       foreground='white')
        style.configure('LoginButton.TButton',
                       font=('Microsoft YaHei', 11, 'bold'),
                       padding=12,
                       width=15,
                       background='#1890ff',
                       foreground='white')
        
        # 按钮交互效果
        style.map('Primary.TButton',
                  background=[('pressed', '#096dd9'), ('active', '#40a9ff')],
                  foreground=[('pressed', 'white'), ('active', 'white')])
        style.map('LoginButton.TButton',
                  background=[('pressed', '#096dd9'), ('active', '#40a9ff')],
                  foreground=[('pressed', 'white'), ('active', 'white')])
        
        # 输入框样式
        style.configure('TEntry',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#2d2d30',
                       foreground='white',
                       fieldbackground='#2d2d30')
        style.map('TEntry',
                  fieldbackground=[('focus', '#3d3d40')],
                  bordercolor=[('focus', '#1890ff')])
        
        # 框架和标签框架样式
        style.configure('Header.TFrame',
                       background='#1e1e1e')
        style.configure('Content.TFrame',
                       background='#252526')
        style.configure('TLabelframe',
                       background='#252526',
                       foreground='#cccccc',
                       font=('Microsoft YaHei', 11))
        style.configure('TLabelframe.Label',
                       background='#252526',
                       foreground='#cccccc',
                       font=('Microsoft YaHei', 11, 'bold'))
        
        # 主容器框架
        main_container = ttk.Frame(self.root)
        main_container.pack(fill=tk.BOTH, expand=True)

        # 顶部标题栏
        header_frame = ttk.Frame(main_container, padding=20, style="Header.TFrame")
        header_frame.pack(fill=tk.X)
        
        # 标题和主题切换区域
        title_row = ttk.Frame(header_frame, style="Header.TFrame")
        title_row.pack(fill=tk.X)
        
        main_title = ttk.Label(
            title_row,
            text="🏆 博弈大师 - 专业套利 & 凯利策略计算器",
            style='Title.TLabel'
        )
        main_title.pack(side=tk.LEFT, anchor=tk.W)
        
        # 主题切换按钮
        self.theme_var = tk.StringVar(value='dark')
        theme_button = ttk.Button(
            title_row,
            text="🌙 夜间模式",
            command=self.toggle_theme,
            style='Primary.TButton',
            width=12
        )
        theme_button.pack(side=tk.RIGHT, anchor=tk.E)
        
        sub_title = ttk.Label(
            header_frame,
            text="🎯 专业的博弈计算工具 - 打造您的专业交易系统",
            style='Subtitle.TLabel'
        )
        sub_title.pack(anchor=tk.W, pady=(5, 0))

        # 主要内容区域
        content_frame = ttk.Frame(main_container)
        content_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))

        # 创建Notebook
        self.notebook = ttk.Notebook(content_frame, style="Tab.TNotebook")
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # 实例化各个 Tab
        self.kelly_tab = KellyTab(self.notebook)
        self.history_tab = HistoryTab(self.notebook)
        self.multibet_tab = MultiBetTab(self.notebook)
        self.manual_entry_tab = ManualEntryTab(self.notebook)
        self.analytics_tab = AnalyticsTab(self.notebook)

        # 标签页排序（按使用频率排序）
        self.notebook.add(self.kelly_tab.frame, text="📈 凯利策略")
        self.notebook.add(self.multibet_tab.frame, text="🎯 多笔分析")
        self.notebook.add(self.manual_entry_tab.frame, text="✏️ 手动录入")
        self.notebook.add(self.analytics_tab.frame, text="📊 数据看板")
        self.notebook.add(self.history_tab.frame, text="📜 历史记录")

        # 底部状态栏
        self.status_bar = ttk.Label(
            self.root,
            text=f"✨ 就绪 | UID: {FIXED_UID} | 模式: 专业版 | 今日: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            style='StatusBar.TLabel',
            relief=tk.SUNKEN
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
    
    def toggle_theme(self):
        """切换白天/夜间模式"""
        current_theme = self.theme_var.get()
        if current_theme == 'dark':
            # 切换到白天模式
            self.theme_var.set('light')
            self.apply_light_theme()
        else:
            # 切换到夜间模式
            self.theme_var.set('dark')
            self.apply_dark_theme()
    
    def apply_dark_theme(self):
        """应用夜间模式（黑底白字）"""
        # 更新按钮文本
        for widget in self.root.winfo_children():
            if isinstance(widget, ttk.Button) and widget['text'].endswith('白天模式'):
                widget.config(text="🌙 夜间模式")
                break
        
        # 应用暗色主题
        style = ttk.Style(theme='darkly')
        
        # 标签样式
        style.configure('Title.TLabel', 
                       font=('Microsoft YaHei', 16, 'bold'),
                       foreground='#1890ff',
                       background='#1e1e1e')
        style.configure('Subtitle.TLabel', 
                       font=('Microsoft YaHei', 11),
                       foreground='#722ed1',
                       background='#1e1e1e')
        style.configure('StatusBar.TLabel',
                       font=('Microsoft YaHei', 9),
                       foreground='#52c41a',
                       background='#2c2c2c')
        
        # 标签页样式
        style.configure('Tab.TNotebook', 
                       padding=12,
                       background='#1e1e1e',
                       borderwidth=0)
        style.configure('Tab.TNotebook.Tab',
                       font=('Microsoft YaHei', 10, 'bold'),
                       padding=15,
                       background='#2d2d30',
                       foreground='#cccccc')
        style.map('Tab.TNotebook.Tab',
                  background=[('selected', '#1890ff'), ('active', '#3e3e42')],
                  foreground=[('selected', 'white'), ('active', 'white')])
        
        # 按钮样式
        style.configure('Primary.TButton',
                       font=('Microsoft YaHei', 10, 'bold'),
                       padding=10,
                       width=15,
                       background='#1890ff',
                       foreground='white')
        style.configure('Success.TButton',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#52c41a',
                       foreground='white')
        style.configure('Danger.TButton',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#f5222d',
                       foreground='white')
        
        # 输入框样式
        style.configure('TEntry',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#2d2d30',
                       foreground='white',
                       fieldbackground='#2d2d30')
        style.map('TEntry',
                  fieldbackground=[('focus', '#3d3d40')],
                  bordercolor=[('focus', '#1890ff')])
        
        # 框架和标签框架样式
        style.configure('Header.TFrame',
                       background='#1e1e1e')
        style.configure('Content.TFrame',
                       background='#252526')
        style.configure('TLabelframe',
                       background='#252526',
                       foreground='#cccccc',
                       font=('Microsoft YaHei', 11))
        style.configure('TLabelframe.Label',
                       background='#252526',
                       foreground='#cccccc',
                       font=('Microsoft YaHei', 11, 'bold'))
    
    def apply_light_theme(self):
        """应用白天模式（白底黑字）"""
        # 更新按钮文本
        for widget in self.root.winfo_children():
            if isinstance(widget, ttk.Button) and widget['text'].endswith('夜间模式'):
                widget.config(text="☀️ 白天模式")
                break
        
        # 应用亮色主题
        style = ttk.Style(theme='cosmo')
        
        # 标签样式
        style.configure('Title.TLabel', 
                       font=('Microsoft YaHei', 16, 'bold'),
                       foreground='#1890ff',
                       background='#ffffff')
        style.configure('Subtitle.TLabel', 
                       font=('Microsoft YaHei', 11),
                       foreground='#722ed1',
                       background='#ffffff')
        style.configure('StatusBar.TLabel',
                       font=('Microsoft YaHei', 9),
                       foreground='#52c41a',
                       background='#f0f0f0')
        
        # 标签页样式
        style.configure('Tab.TNotebook', 
                       padding=12,
                       background='#ffffff',
                       borderwidth=0)
        style.configure('Tab.TNotebook.Tab',
                       font=('Microsoft YaHei', 10, 'bold'),
                       padding=15,
                       background='#f8f9fa',
                       foreground='#333333')
        style.map('Tab.TNotebook.Tab',
                  background=[('selected', '#1890ff'), ('active', '#e9ecef')],
                  foreground=[('selected', 'white'), ('active', '#333333')])
        
        # 按钮样式
        style.configure('Primary.TButton',
                       font=('Microsoft YaHei', 10, 'bold'),
                       padding=10,
                       width=15,
                       background='#1890ff',
                       foreground='white')
        style.configure('Success.TButton',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#52c41a',
                       foreground='white')
        style.configure('Danger.TButton',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#f5222d',
                       foreground='white')
        
        # 输入框样式
        style.configure('TEntry',
                       font=('Microsoft YaHei', 10),
                       padding=8,
                       background='#ffffff',
                       foreground='#333333',
                       fieldbackground='#ffffff')
        style.map('TEntry',
                  fieldbackground=[('focus', '#ffffff')],
                  bordercolor=[('focus', '#1890ff')])
        
        # 框架和标签框架样式
        style.configure('Header.TFrame',
                       background='#ffffff')
        style.configure('Content.TFrame',
                       background='#ffffff')
        style.configure('TLabelframe',
                       background='#ffffff',
                       foreground='#333333',
                       font=('Microsoft YaHei', 11))
        style.configure('TLabelframe.Label',
                       background='#ffffff',
                       foreground='#333333',
                       font=('Microsoft YaHei', 11, 'bold'))

# ==========================================
# 🚀 主程序入口
# ========================================== 
if __name__ == "__main__":
    root = ttk.Window()
    app = BetApp(root)
    root.mainloop()