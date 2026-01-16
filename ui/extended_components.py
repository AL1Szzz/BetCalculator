"""扩展UI组件模块
新增手动录入和数据看板标签页
删除资金曲线模拟代码
"""
import tkinter as tk
from tkinter import ttk, messagebox
import json
import datetime
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from core.extended_calculations import ExtendedCalculations
from core.calculations import BetCalculator  # 添加 BetCalculator 导入

class ManualEntryTab:
    """手动录入标签页类，用于用户补录无法自动导入的单子"""
    
    def __init__(self, parent, app_context=None):
        self.frame = ttk.Frame(parent)
        self.app_context = app_context
        self.setup_content()
    
    def setup_content(self):
        """设置标签页内容"""
        # 标题
        title_label = ttk.Label(self.frame, text="📝 手动录入表单", 
            font=('Microsoft YaHei', 14, 'bold'))
        title_label.pack(pady=10)
        
        # 主内容区
        main_frame = ttk.Frame(self.frame)
        main_frame.pack(pady=20, padx=20, fill=tk.BOTH, expand=True)
        
        # 基础信息区域
        basic_info_frame = ttk.LabelFrame(main_frame, text="基础信息")
        basic_info_frame.grid(row=0, column=0, padx=10, pady=10, sticky=tk.W+tk.E)
        main_frame.columnconfigure(0, weight=1)
        
        # 时间戳
        ttk.Label(basic_info_frame, text="日期时间:").grid(row=0, column=0, padx=10, pady=5, sticky=tk.W)
        self.timestamp_entry = ttk.Entry(basic_info_frame)
        self.timestamp_entry.grid(row=0, column=1, padx=10, pady=5, sticky=tk.W)
        self.timestamp_entry.insert(0, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        
        # 策略类型
        ttk.Label(basic_info_frame, text="策略类型:").grid(row=1, column=0, padx=10, pady=5, sticky=tk.W)
        self.strategy_var = tk.StringVar(value="manual")
        strategy_combo = ttk.Combobox(basic_info_frame, textvariable=self.strategy_var, values=["arbitrage", "kelly", "hedge", "manual"])
        strategy_combo.grid(row=1, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 标签输入
        ttk.Label(basic_info_frame, text="标签 (用逗号分隔):").grid(row=2, column=0, padx=10, pady=5, sticky=tk.W)
        self.tags_entry = ttk.Entry(basic_info_frame)
        self.tags_entry.grid(row=2, column=1, padx=10, pady=5, sticky=tk.W)
        self.tags_entry.insert(0, "手动录入")
        
        # 财务信息区域
        finance_frame = ttk.LabelFrame(main_frame, text="财务信息")
        finance_frame.grid(row=1, column=0, padx=10, pady=10, sticky=tk.W+tk.E)
        
        # 投入本金
        ttk.Label(finance_frame, text="投入本金 (¥):").grid(row=0, column=0, padx=10, pady=5, sticky=tk.W)
        self.stake_entry = ttk.Entry(finance_frame)
        self.stake_entry.grid(row=0, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 实际盈亏
        ttk.Label(finance_frame, text="实际盈亏 (¥):").grid(row=0, column=2, padx=10, pady=5, sticky=tk.W)
        self.profit_loss_entry = ttk.Entry(finance_frame)
        self.profit_loss_entry.grid(row=0, column=3, padx=10, pady=5, sticky=tk.W)
        
        # 手续费
        ttk.Label(finance_frame, text="手续费 (¥):").grid(row=1, column=0, padx=10, pady=5, sticky=tk.W)
        self.commission_entry = ttk.Entry(finance_frame)
        self.commission_entry.grid(row=1, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 赔率
        ttk.Label(finance_frame, text="赔率:").grid(row=1, column=2, padx=10, pady=5, sticky=tk.W)
        self.odds_entry = ttk.Entry(finance_frame)
        self.odds_entry.grid(row=1, column=3, padx=10, pady=5, sticky=tk.W)
        
        # 最终收益
        ttk.Label(finance_frame, text="最终收益 (¥):").grid(row=2, column=0, padx=10, pady=5, sticky=tk.W)
        self.return_entry = ttk.Entry(finance_frame)
        self.return_entry.grid(row=2, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 结果状态
        ttk.Label(finance_frame, text="结果:").grid(row=2, column=2, padx=10, pady=5, sticky=tk.W)
        self.result_var = tk.StringVar(value="unknown")
        result_combo = ttk.Combobox(finance_frame, textvariable=self.result_var, values=["win", "loss", "draw", "unknown"])
        result_combo.grid(row=2, column=3, padx=10, pady=5, sticky=tk.W)
        
        # 按钮区域
        btn_frame = ttk.Frame(self.frame)
        btn_frame.pack(pady=20)
        
        ttk.Button(btn_frame, text="保存记录", command=self.save_entry, style="success.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="清除表单", command=self.clear_form).pack(side=tk.LEFT, padx=10)
        
        # 状态提示
        self.status_label = ttk.Label(self.frame, text="准备就绪，请填写表单信息")
        self.status_label.pack(pady=10)
    
    def save_entry(self):
        """保存手动录入记录"""
        try:
            # 收集表单数据
            raw_data = {
                "timestamp": self.timestamp_entry.get(),
                "strategy_type": self.strategy_var.get(),
                "tags": self.tags_entry.get(),
                "stake": self.stake_entry.get() or "0",
                "profit_loss": self.profit_loss_entry.get() or "0",
                "commission": self.commission_entry.get() or "0",
                "odds": self.odds_entry.get() or "0",
                "return_amount": self.return_entry.get() or "0",
                "result": self.result_var.get()
            }
            
            # 数据清洗与标准化
            cleaned_data = ExtendedCalculations.clean_and_standardize_data(raw_data)
            
            # 保存到历史记录（使用正确的 BetCalculator 方法）
            if BetCalculator.save_history(cleaned_data):
                messagebox.showinfo("保存成功", "手动录入记录已成功保存到历史记录中")
                self.clear_form()
                self.status_label.config(text="记录已保存", foreground="green")
            else:
                messagebox.showerror("保存失败", "保存记录到历史时出错")
                self.status_label.config(text="保存失败", foreground="red")
        except Exception as e:
            messagebox.showerror("保存失败", f"保存记录时出错: {str(e)}")
            self.status_label.config(text="保存失败", foreground="red")
    
    def clear_form(self):
        """清空表单"""
        self.timestamp_entry.delete(0, tk.END)
        self.timestamp_entry.insert(0, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        self.strategy_var.set("manual")
        self.tags_entry.delete(0, tk.END)
        self.tags_entry.insert(0, "手动录入")
        self.stake_entry.delete(0, tk.END)
        self.profit_loss_entry.delete(0, tk.END)
        self.commission_entry.delete(0, tk.END)
        self.odds_entry.delete(0, tk.END)
        self.return_entry.delete(0, tk.END)
        self.result_var.set("unknown")
        self.status_label.config(text="表单已清空，准备就绪", foreground="gray")

class AnalyticsTab:
    """数据看板标签页类，用于智能统计与可视化"""
    
    def __init__(self, parent, app_context=None):
        self.frame = ttk.Frame(parent)
        self.app_context = app_context
        self.setup_content()
    
    def setup_content(self):
        """设置数据看板内容"""
        # 标题
        title_label = ttk.Label(self.frame, text="📊 数据看板 - 智能统计与分析", 
            font=('Microsoft YaHei', 14, 'bold'))
        title_label.pack(pady=10)
        
        # 顶部控制栏
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill=tk.X, padx=20, pady=10)
        
        # 时间筛选器
        ttk.Label(control_frame, text="时间范围:").grid(row=0, column=0, padx=5, pady=5)
        time_frame = ttk.Frame(control_frame)
        time_frame.grid(row=0, column=1, padx=10, pady=5)
        
        time_filters = ["今日", "本周", "本月", "本年", "自定义"]
        self.time_var = tk.StringVar(value="本月")
        
        for i, filter_name in enumerate(time_filters):
            ttk.Radiobutton(time_frame, text=filter_name, variable=self.time_var, 
                value=filter_name, command=self.update_analysis).pack(side=tk.LEFT, padx=5)
        
        # 标签筛选器
        ttk.Label(control_frame, text="标签:").grid(row=0, column=2, padx=5, pady=5)
        self.tags_var = tk.StringVar()
        self.tags_combo = ttk.Combobox(control_frame, textvariable=self.tags_var)
        self.tags_combo.grid(row=0, column=3, padx=10, pady=5)
        self.tags_combo['state'] = 'readonly'
        
        # 刷新按钮
        ttk.Button(control_frame, text="刷新数据", command=self.update_analysis, 
            style="primary.TButton").grid(row=0, column=4, padx=10, pady=5)
        
        # 核心指标卡片区域
        kpi_frame = ttk.Frame(self.frame)
        kpi_frame.pack(fill=tk.X, padx=20, pady=10)
        
        # 总盈亏卡片
        self.profit_card = ttk.LabelFrame(kpi_frame, text="总盈亏")
        self.profit_card.grid(row=0, column=0, padx=10, pady=5, sticky=tk.W+tk.E+tk.N+tk.S)
        kpi_frame.columnconfigure(0, weight=1)
        self.profit_label = ttk.Label(self.profit_card, text="¥0.00", font=('Microsoft YaHei', 20, 'bold'))
        self.profit_label.pack(pady=20)
        
        # 胜率卡片
        self.win_rate_card = ttk.LabelFrame(kpi_frame, text="胜率")
        self.win_rate_card.grid(row=0, column=1, padx=10, pady=5, sticky=tk.W+tk.E+tk.N+tk.S)
        kpi_frame.columnconfigure(1, weight=1)
        self.win_rate_label = ttk.Label(self.win_rate_card, text="0.00%", font=('Microsoft YaHei', 20, 'bold'))
        self.win_rate_label.pack(pady=20)
        
        # 盈亏比卡片
        self.pl_ratio_card = ttk.LabelFrame(kpi_frame, text="盈亏比")
        self.pl_ratio_card.grid(row=0, column=2, padx=10, pady=5, sticky=tk.W+tk.E+tk.N+tk.S)
        kpi_frame.columnconfigure(2, weight=1)
        self.pl_ratio_label = ttk.Label(self.pl_ratio_card, text="0.00", font=('Microsoft YaHei', 20, 'bold'))
        self.pl_ratio_label.pack(pady=20)
        
        # 手续费占比卡片
        self.commission_card = ttk.LabelFrame(kpi_frame, text="手续费占比")
        self.commission_card.grid(row=0, column=3, padx=10, pady=5, sticky=tk.W+tk.E+tk.N+tk.S)
        kpi_frame.columnconfigure(3, weight=1)
        self.commission_label = ttk.Label(self.commission_card, text="0.00%", font=('Microsoft YaHei', 20, 'bold'))
        self.commission_label.pack(pady=20)
        
        # 图表和详细数据区域
        content_frame = ttk.Frame(self.frame)
        content_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # 左侧趋势图
        chart_frame = ttk.LabelFrame(content_frame, text="资金曲线")
        chart_frame.grid(row=0, column=0, padx=10, pady=5, sticky=tk.N+tk.W+tk.S+tk.E)
        content_frame.columnconfigure(0, weight=2)
        content_frame.rowconfigure(0, weight=1)
        
        self.fig, self.ax = plt.subplots(figsize=(5, 3), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=chart_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        
        # 右侧详细数据
        data_frame = ttk.LabelFrame(content_frame, text="详细分析")
        data_frame.grid(row=0, column=1, padx=10, pady=5, sticky=tk.N+tk.W+tk.S+tk.E)
        content_frame.columnconfigure(1, weight=1)
        
        # 标签绩效表格
        ttk.Label(data_frame, text="标签绩效", font=('Microsoft YaHei', 12, 'bold')).pack(pady=5)
        self.tag_tree = ttk.Treeview(data_frame, columns=("tag", "profit", "win_rate"), show='headings')
        self.tag_tree.heading("tag", text="标签")
        self.tag_tree.heading("profit", text="总收益 (¥)")
        self.tag_tree.heading("win_rate", text="胜率")
        self.tag_tree.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # 策略绩效表格
        ttk.Label(data_frame, text="策略绩效", font=('Microsoft YaHei', 12, 'bold')).pack(pady=5)
        self.strategy_tree = ttk.Treeview(data_frame, columns=("strategy", "profit", "win_rate"), show='headings')
        self.strategy_tree.heading("strategy", text="策略类型")
        self.strategy_tree.heading("profit", text="总收益 (¥)")
        self.strategy_tree.heading("win_rate", text="胜率")
        self.strategy_tree.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # 初始化数据
        self.update_analysis()
    
    def update_analysis(self):
        """更新分析数据和图表"""
        try:
            # 获取历史数据（使用正确的 BetCalculator.load_history()）
            history = BetCalculator.load_history()
            
            # 根据当前筛选条件计算统计数据
            stats = ExtendedCalculations.calculate_statistics(history)
            
            # 更新 KPI 卡片
            profit = stats['total_profit_loss']
            self.profit_label.config(text=f"¥{profit:.2f}", foreground="green" if profit > 0 else "red")
            self.win_rate_label.config(text=f"{stats['win_rate']:.2f}%")
            self.pl_ratio_label.config(text=f"{stats['profit_loss_ratio']:.2f}")
            self.commission_label.config(text=f"{stats['commission_ratio']:.2f}%")
            
            # 更新标签绩效表格
            for item in self.tag_tree.get_children():
                self.tag_tree.delete(item)
            
            for tag, data in stats['tag_performance'].items():
                self.tag_tree.insert('', tk.END, values=(tag, f"{data['profit']:.2f}", f"{data['win_rate']:.2f}%"))
            
            # 更新策略绩效表格
            for item in self.strategy_tree.get_children():
                self.strategy_tree.delete(item)
            
            for strategy, data in stats['strategy_performance'].items():
                self.strategy_tree.insert('', tk.END, values=(strategy, f"{data['profit']:.2f}", f"{data['win_rate']:.2f}%"))
            
            # 更新图表
            self.update_chart(stats['filtered_history'])
            
        except Exception as e:
            messagebox.showerror("更新失败", f"无法更新统计数据: {str(e)}")
    
    def update_chart(self, filtered_history):
        """更新趋势图表"""
        self.ax.clear()
        
        if not filtered_history:
            self.ax.text(0.5, 0.5, "暂无数据", transform=self.ax.transAxes, ha='center', va='center')
            self.canvas.draw()
            return
        
        # 按时间排序
        sorted_history = sorted(filtered_history, key=lambda x: x['timestamp'])
        
        # 计算累计盈亏
        cumulative_profit = []
        current_total = 0
        
        for record in sorted_history:
            current_total += record.get('profit_loss', 0)
            cumulative_profit.append(current_total)
        
        # 绘制资金曲线
        self.ax.plot(range(len(cumulative_profit)), cumulative_profit, marker='o', linestyle='-')
        self.ax.set_title("资金曲线")
        self.ax.set_xlabel("交易次数")
        self.ax.set_ylabel("累计盈亏 (¥)")
        self.ax.grid(True)
        
        self.canvas.draw()