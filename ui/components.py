"""
UI组件模块
包含所有GUI组件：套利对冲标签页、凯利策略标签页、历史记录标签页
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import datetime
import os
import logging
import pickle
import pandas as pd
from typing import Optional, Dict, Any, List, Union, Callable

from core.calculations import BetCalculator
from utils.error_handler import error_handler, ValidationError
from utils.logger import StructuredLogger


class AggressiveHedgeTab:
    """激进对冲模式标签页"""
    
    @error_handler(logger=None)
    def __init__(self, parent: ttk.Widget) -> None:
        self.frame = ttk.Frame(parent, padding=15)
        self.logger = StructuredLogger("AggressiveHedgeTab")
        self.setup_content()
        
    def setup_content(self) -> None:
        """设置界面内容 - 改为左右并排布局"""
        ttk.Label(self.frame, text="⚡ 激进对冲模式 - 赢一单覆盖全部亏损", 
                 font=('Helvetica', 12, 'bold')).pack(pady=20)
        
        # --- 主内容区域：左右并排布局 ---
        main_content = ttk.Frame(self.frame)
        main_content.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # --- 左侧输入参数区域 ---
        left_frame = ttk.Frame(main_content)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        # 左侧滚动区域
        left_canvas = tk.Canvas(left_frame)
        left_scrollbar = ttk.Scrollbar(left_frame, orient="vertical", command=left_canvas.yview)
        left_inner_frame = ttk.Frame(left_canvas)
        
        left_inner_frame.bind(
            "<Configure>",
            lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all"))
        )
        
        left_canvas.create_window((0, 0), window=left_inner_frame, anchor="nw")
        left_canvas.configure(yscrollcommand=left_scrollbar.set)
        
        left_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        left_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # --- 输入区域 ---
        input_frame = ttk.LabelFrame(left_inner_frame, text="输入参数")
        input_frame.pack(fill=tk.X, pady=10, padx=10)
        
        # 总本金
        principal_frame = ttk.Frame(input_frame)
        principal_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(principal_frame, text="总本金 (¥):", width=15).pack(side=tk.LEFT, padx=10)
        self.total_entry = ttk.Entry(principal_frame, width=20)
        self.total_entry.pack(side=tk.LEFT, padx=10)
        self.total_entry.insert(0, "10000")
        
        # 每单赔率
        odds_frame = ttk.LabelFrame(input_frame, text="赔率设置 (最多10单)")
        odds_frame.pack(fill=tk.X, padx=20, pady=10)
        
        self.odds_entries = []
        self.current_odds_count = 1
        
        # 创建赔率输入框容器
        self.odds_entries_frame = ttk.Frame(odds_frame)
        self.odds_entries_frame.pack(fill=tk.X, padx=20, pady=10)
        
        # 创建第一个赔率输入框
        self.add_odds_entry()
        
        # 添加增加按钮
        add_btn_frame = ttk.Frame(odds_frame)
        add_btn_frame.pack(pady=5)
        
        ttk.Button(add_btn_frame, text="➕ 增加一单", command=self.add_odds_entry, 
                  style="primary.TButton").pack(side=tk.LEFT, padx=10)
        
        # 期望利润
        profit_frame = ttk.Frame(input_frame)
        profit_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(profit_frame, text="期望利润 (¥):", width=15).pack(side=tk.LEFT, padx=10)
        self.profit_entry = ttk.Entry(profit_frame, width=20)
        self.profit_entry.pack(side=tk.LEFT, padx=10)
        self.profit_entry.insert(0, "200")
        
        # --- 按钮区域 ---
        btn_frame = ttk.Frame(left_inner_frame)
        btn_frame.pack(pady=20)
        
        ttk.Button(btn_frame, text="🚀 计算资金分配", command=self.calculate_hedge, 
                  style="success.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="清空重置", command=self.clear_fields, 
                  style="warning.TButton").pack(side=tk.LEFT, padx=10)
        
        # 风险提示
        warning_frame = ttk.LabelFrame(left_inner_frame, text="⚠️ 风险提示")
        warning_frame.pack(fill=tk.X, pady=10, padx=10)
        
        warning_text = "此策略属于高风险马丁格尔变种，请勿超过总资金的20%用于此类操作！\n" \
                      "连续亏损时，所需资金会呈指数级增长，可能迅速耗尽本金。\n" \
                      "仅适用于高赔率（冷门）事件，且需具备极强风险承受能力。"
        
        warning_label = ttk.Label(warning_frame, text=warning_text, 
                                 foreground='red', font=('Helvetica', 10), 
                                 justify=tk.LEFT, wraplength=400)
        warning_label.pack(pady=10, padx=20)
        
        # --- 右侧计算结果区域 ---
        right_frame = ttk.Frame(main_content)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        # 右侧滚动区域
        right_canvas = tk.Canvas(right_frame)
        right_scrollbar = ttk.Scrollbar(right_frame, orient="vertical", command=right_canvas.yview)
        right_inner_frame = ttk.Frame(right_canvas)
        
        right_inner_frame.bind(
            "<Configure>",
            lambda e: right_canvas.configure(scrollregion=right_canvas.bbox("all"))
        )
        
        right_canvas.create_window((0, 0), window=right_inner_frame, anchor="nw")
        right_canvas.configure(yscrollcommand=right_scrollbar.set)
        
        right_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # --- 结果区域 ---
        result_frame = ttk.LabelFrame(right_inner_frame, text="计算结果")
        result_frame.pack(fill=tk.BOTH, expand=True, pady=10, padx=10)
        
        # 创建结果表格
        columns = ("单号", "赔率", "注码 (¥)", "累计投资 (¥)", "隐含概率 (%)")
        self.result_tree = ttk.Treeview(result_frame, columns=columns, show="headings")
        
        # 设置列宽和标题
        for col in columns:
            if col == "单号":
                self.result_tree.column(col, width=50, anchor=tk.CENTER)
            elif col == "赔率":
                self.result_tree.column(col, width=80, anchor=tk.CENTER)
            elif col == "注码 (¥)":
                self.result_tree.column(col, width=100, anchor=tk.E)
            elif col == "累计投资 (¥)":
                self.result_tree.column(col, width=120, anchor=tk.E)
            elif col == "隐含概率 (%)":
                self.result_tree.column(col, width=100, anchor=tk.CENTER)
            self.result_tree.heading(col, text=col)
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(result_frame, orient=tk.VERTICAL, command=self.result_tree.yview)
        self.result_tree.configure(yscroll=scrollbar.set)
        
        # 布局表格和滚动条
        self.result_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 关键指标显示
        metrics_frame = ttk.Frame(result_frame)
        metrics_frame.pack(fill=tk.X, pady=10, padx=10)
        
        ttk.Label(metrics_frame, text="累计最大回撤 (¥):", font=('Helvetica', 10)).grid(row=0, column=0, padx=10, pady=5, sticky=tk.E)
        self.max_drawdown_label = ttk.Label(metrics_frame, text="¥0.00", font=('Helvetica', 10, 'bold'), foreground='red')
        self.max_drawdown_label.grid(row=0, column=1, padx=10, pady=5, sticky=tk.W)
        
        ttk.Label(metrics_frame, text="总隐含成功率 (%):", font=('Helvetica', 10)).grid(row=1, column=0, padx=10, pady=5, sticky=tk.E)
        self.success_rate_label = ttk.Label(metrics_frame, text="0.00%", font=('Helvetica', 10, 'bold'), foreground='green')
        self.success_rate_label.grid(row=1, column=1, padx=10, pady=5, sticky=tk.W)
        
        ttk.Label(metrics_frame, text="预计利润/亏损 (¥):", font=('Helvetica', 10)).grid(row=2, column=0, padx=10, pady=5, sticky=tk.E)
        self.expected_profit_label = ttk.Label(metrics_frame, text="¥0.00", font=('Helvetica', 10, 'bold'), foreground='green')
        self.expected_profit_label.grid(row=2, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 状态提示
        self.status_label = ttk.Label(self.frame, text="准备就绪，请输入参数并点击计算", 
                                     foreground='gray')
        self.status_label.pack(pady=10)
    
    def calculate_hedge(self) -> None:
        """计算激进对冲策略"""
        try:
            # 获取输入值
            total_capital = float(self.total_entry.get())
            target_profit = float(self.profit_entry.get())
            
            # 获取赔率列表（根据实际创建的输入框数量）
            odds_list = []
            for i, entry in enumerate(self.odds_entries):
                odds_str = entry.get().strip()
                if not odds_str:
                    raise ValidationError(f"第{i+1}单赔率不能为空")
                odds = float(odds_str)
                if odds <= 1:
                    raise ValidationError(f"第{i+1}单赔率必须大于1")
                odds_list.append(odds)
            
            # 验证输入
            if total_capital <= 0:
                raise ValidationError("总本金必须大于0")
            if target_profit < 0:
                raise ValidationError("期望利润不能为负")
            
            # 计算激进对冲
            result = BetCalculator.calculate_aggressive_hedge(total_capital, odds_list, target_profit)
            
            if not result["valid"]:
                self.status_label.config(text=f"❌ {result['error']}", foreground='red')
                return
            
            # 清空表格
            for item in self.result_tree.get_children():
                self.result_tree.delete(item)
            
            # 填充表格数据
            for i in range(len(result["stakes"])):
                self.result_tree.insert("", "end", values=(
                    i+1,
                    result["odds_list"][i],
                    f"¥{result['stakes'][i]:.2f}",
                    f"¥{result['total_invested'][i]:.2f}",
                    f"{result['implied_prob'][i]:.2f}%"
                ))
            
            # 更新关键指标
            self.max_drawdown_label.config(text=f"¥{result['max_drawdown']:.2f}")
            self.success_rate_label.config(text=f"{result['total_implied_prob']:.2f}%")
            
            # 显示预计利润/亏损，并根据正负值设置颜色
            expected_profit = result['expected_profit']
            profit_text = f"¥{expected_profit:.2f}"
            if expected_profit >= 0:
                self.expected_profit_label.config(text=profit_text, foreground='green')
            else:
                self.expected_profit_label.config(text=profit_text, foreground='red')
            
            # 资金充足性与可行性检查（合并提示）
            if not result["feasible"]:
                self.status_label.config(
                    text=f"⚠️ 赔率组合不可行（倒数之和={result['sum_inv_odds']}≥1），预计{'盈利' if expected_profit>=0 else '亏损'}¥{abs(expected_profit):.2f}",
                    foreground='orange'
                )
            elif result["max_drawdown"] > total_capital:
                self.status_label.config(text="⚠️ 资金不足，无法完美覆盖！", foreground='red')
            else:
                # 保存历史记录
                record = {
                    "type": "激进对冲",
                    "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "total_capital": total_capital,
                    "target_count": len(odds_list),
                    "odds_list": odds_list,
                    "target_profit": target_profit,
                    "stakes": result["stakes"],
                    "max_drawdown": result["max_drawdown"],
                    "success_rate": result["total_implied_prob"],
                    "expected_profit": expected_profit
                }
                BetCalculator.save_history(record)
                
                self.status_label.config(text="✅ 计算完成，结果已保存到历史记录", foreground='green')
            
            self.logger.info("激进对冲计算成功", 
                total_capital=total_capital,
                target_count=len(odds_list),
                odds_list=odds_list,
                target_profit=target_profit,
                max_drawdown=result["max_drawdown"],
                success_rate=result["total_implied_prob"]
            )
            
        except ValueError as e:
            self.status_label.config(text=f"❌ 输入错误: {str(e)}", foreground='red')
            self.logger.error("激进对冲输入验证失败", error=str(e))
        except ValidationError as e:
            self.status_label.config(text=f"❌ 验证失败: {str(e)}", foreground='red')
            self.logger.error("激进对冲验证失败", error=str(e))
    
    def add_odds_entry(self) -> None:
        """增加一个赔率输入框"""
        if self.current_odds_count > 10:
            self.status_label.config(text="⚠️ 最多支持10单", foreground='orange')
            return
        
        # 创建赔率输入框行
        row_frame = ttk.Frame(self.odds_entries_frame)
        row_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(row_frame, text=f"第{self.current_odds_count}单:", width=10).pack(side=tk.LEFT, padx=10)
        entry = ttk.Entry(row_frame, width=20)
        entry.pack(side=tk.LEFT, padx=10)
        entry.insert(0, "3.0")
        
        # 添加删除按钮（如果不是第一单）
        if self.current_odds_count > 1:
            delete_btn = ttk.Button(row_frame, text="❌", command=lambda rf=row_frame, e=entry: self.remove_odds_entry(rf, e), 
                                  style="danger.TButton", width=3)
            delete_btn.pack(side=tk.LEFT, padx=5)
        
        self.odds_entries.append(entry)
        self.current_odds_count += 1
        
    def remove_odds_entry(self, row_frame, entry) -> None:
        """删除一个赔率输入框"""
        if self.current_odds_count <= 1:
            self.status_label.config(text="⚠️ 至少需要1单", foreground='orange')
            return
        
        row_frame.destroy()
        self.odds_entries.remove(entry)
        self.current_odds_count -= 1
        
        # 更新所有输入框的标签
        for i, entry in enumerate(self.odds_entries):
            entry.master.winfo_children()[0].config(text=f"第{i+1}单:")
    
    def clear_fields(self) -> None:
        """清空输入字段"""
        self.total_entry.delete(0, tk.END)
        self.total_entry.insert(0, "10000")
        
        # 清空所有赔率输入框
        for entry in self.odds_entries:
            entry.delete(0, tk.END)
            entry.insert(0, "3.0")
        
        self.profit_entry.delete(0, tk.END)
        self.profit_entry.insert(0, "200")
        
        # 清空表格
        for item in self.result_tree.get_children():
            self.result_tree.delete(item)
        
        # 重置结果显示
        self.max_drawdown_label.config(text="¥0.00")
        self.success_rate_label.config(text="0.00%")
        self.status_label.config(text="准备就绪，请输入参数并点击计算", foreground='gray')

    @error_handler(logger=None)
    def compare_strategies(self) -> None:
        """对比多策略"""
        try:
            # 获取输入参数
            win_prob = float(self.sim_win_prob_entry.get())
            bet_count = int(self.sim_bet_count_entry.get())
            bet_amount = float(self.sim_bet_amount_entry.get())
            
            # 验证输入
            if win_prob <= 0 or win_prob > 100:
                raise ValidationError("胜率必须在0-100之间")
            if bet_count <= 0:
                raise ValidationError("投注次数必须大于0")
            if bet_amount <= 0:
                raise ValidationError("固定金额必须大于0")
            
            # 获取总资金
            total_capital = float(self.total_entry.get())
            if total_capital <= 0:
                raise ValidationError("总资金必须大于0")
            
            # 模拟三种策略
            results = [
                BetCalculator.simulate_fund_curve(
                    initial_capital=total_capital,
                    win_probability=win_prob,
                    odds=2.0,  # 默认赔率
                    bet_count=bet_count,
                    bet_strategy='fixed',
                    bet_amount=bet_amount
                ),
                BetCalculator.simulate_fund_curve(
                    initial_capital=total_capital,
                    win_probability=win_prob,
                    odds=2.0,  # 默认赔率
                    bet_count=bet_count,
                    bet_strategy='kelly'
                ),
                BetCalculator.simulate_fund_curve(
                    initial_capital=total_capital,
                    win_probability=win_prob,
                    odds=2.0,  # 默认赔率
                    bet_count=bet_count,
                    bet_strategy='fractional_kelly',
                    kelly_fraction=0.5  # 默认0.5倍凯利
                )
            ]
            
            # 绘制多策略对比图
            BetCalculator.plot_multiple_strategies(results, show=True)
            
            # 更新状态和结果
            self.sim_result_label.config(
                text=f"✅ 多策略对比完成！\n共模拟 {bet_count} 次投注，胜率 {win_prob}%\n初始资金: ¥{total_capital:.2f}",
                foreground='green'
            )
            
            self.logger.info("多策略对比成功", 
                win_prob=win_prob,
                bet_count=bet_count,
                initial_capital=total_capital
            )
            
        except ValueError as e:
            self.sim_result_label.config(text=f"❌ 输入错误: {str(e)}", foreground='red')
            self.logger.error("多策略对比输入验证失败", error=str(e))
        except Exception as e:
            self.sim_result_label.config(text=f"❌ 对比失败: {str(e)}", foreground='red')
            self.logger.error("多策略对比失败", error=str(e))


class KellyTab:
    """凯利策略标签页（包含信心比重功能）"""
    
    def __init__(self, parent: ttk.Widget) -> None:
        self.frame = ttk.Frame(parent, padding=15)
        self.logger = StructuredLogger("KellyTab")
        self.setup_content()
        
    def setup_content(self) -> None:
        """设置界面内容"""
        ttk.Label(self.frame, text="【凯利策略】输入赔率与信心比重，计算最优下注比例", 
                 font=('Helvetica', 12)).pack(pady=20)
        
        # --- 主内容框架（左右并排）--- 
        main_content_frame = ttk.Frame(self.frame)
        main_content_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # --- 左侧：输入参数框 --- 
        left_frame = ttk.LabelFrame(main_content_frame, text="输入参数")
        left_frame.grid(row=0, column=0, padx=10, pady=5, sticky=tk.N+tk.W+tk.S+tk.E)
        main_content_frame.columnconfigure(0, weight=1)
        main_content_frame.rowconfigure(0, weight=1)
        
        # 创建左侧滚动区域
        left_canvas = tk.Canvas(left_frame)
        left_scrollbar = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=left_canvas.yview)
        left_inner_frame = ttk.Frame(left_canvas)
        
        left_inner_frame.bind(
            "<Configure>",
            lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all"))
        )
        
        left_canvas.create_window((0, 0), window=left_inner_frame, anchor="nw")
        left_canvas.configure(yscrollcommand=left_scrollbar.set)
        
        left_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        left_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 总资金
        ttk.Label(left_inner_frame, text="总资金 (¥):").grid(row=0, column=0, padx=10, pady=5, sticky=tk.E)
        self.total_entry = ttk.Entry(left_inner_frame, width=15)
        self.total_entry.grid(row=0, column=1, padx=10, pady=5)
        self.total_entry.insert(0, "1000")
        
        # 赔率A
        ttk.Label(left_inner_frame, text="赔率 A:").grid(row=1, column=0, padx=10, pady=5, sticky=tk.E)
        self.odd_a_entry = ttk.Entry(left_inner_frame, width=15)
        self.odd_a_entry.grid(row=1, column=1, padx=10, pady=5)
        self.odd_a_entry.insert(0, "2.0")
        
        # 赔率B
        ttk.Label(left_inner_frame, text="赔率 B:").grid(row=2, column=0, padx=10, pady=5, sticky=tk.E)
        self.odd_b_entry = ttk.Entry(left_inner_frame, width=15)
        self.odd_b_entry.grid(row=2, column=1, padx=10, pady=5)
        self.odd_b_entry.insert(0, "2.0")
        
        # 抽成比例
        ttk.Label(left_inner_frame, text="抽成比例 (%):").grid(row=3, column=0, padx=10, pady=5, sticky=tk.E)
        self.fee_entry = ttk.Entry(left_inner_frame, width=15)
        self.fee_entry.grid(row=3, column=1, padx=10, pady=5)
        self.fee_entry.insert(0, "0")
        
        # 信心比重A
        ttk.Label(left_inner_frame, text="我对A方的信心 (%):").grid(row=4, column=0, padx=10, pady=5, sticky=tk.E)
        self.confidence_a_entry = ttk.Entry(left_inner_frame, width=15)
        self.confidence_a_entry.grid(row=4, column=1, padx=10, pady=5)
        self.confidence_a_entry.insert(0, "50")
        
        # 信心比重B
        ttk.Label(left_inner_frame, text="我对B方的信心 (%):").grid(row=5, column=0, padx=10, pady=5, sticky=tk.E)
        self.confidence_b_entry = ttk.Entry(left_inner_frame, width=15)
        self.confidence_b_entry.grid(row=5, column=1, padx=10, pady=5)
        self.confidence_b_entry.insert(0, "50")
        
        # --- 随机功能区域 ---
        random_frame = ttk.LabelFrame(left_inner_frame, text="🎲 随机运气测试")
        random_frame.grid(row=6, column=0, columnspan=2, pady=10, padx=10, sticky=tk.W+tk.E)
        
        random_btn_frame = ttk.Frame(random_frame)
        random_btn_frame.pack(pady=10)
        
        # 随机功能按钮
        ttk.Button(random_btn_frame, text="掷骰子", command=self.roll_dice,
                  style="info.TButton").pack(side=tk.LEFT, padx=5)
        ttk.Button(random_btn_frame, text="抛硬币", command=self.flip_coin,
                  style="info.TButton").pack(side=tk.LEFT, padx=5)
        ttk.Button(random_btn_frame, text="抽卡牌", command=self.draw_card,
                  style="info.TButton").pack(side=tk.LEFT, padx=5)
        ttk.Button(random_btn_frame, text="随机数", command=self.generate_random,
                  style="info.TButton").pack(side=tk.LEFT, padx=5)
        ttk.Button(random_btn_frame, text="运气评估", command=self.assess_luck,
                  style="success.TButton").pack(side=tk.LEFT, padx=5)
        
        # 随机结果显示
        random_result_frame = ttk.Frame(random_frame)
        random_result_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.random_result_label = ttk.Label(random_result_frame, text="点击按钮进行随机测试...", 
                                            foreground='gray', wraplength=500)
        self.random_result_label.pack(fill=tk.X, pady=5)
        
        # 信心调整选项
        adjust_frame = ttk.Frame(random_frame)
        adjust_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Label(adjust_frame, text="如果结果有利，增加哪方信心:").pack(side=tk.LEFT, padx=5)
        
        self.adjust_target_var = tk.StringVar(value="high")
        ttk.Radiobutton(adjust_frame, text="高赔率方", variable=self.adjust_target_var, 
                       value="high").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(adjust_frame, text="低赔率方", variable=self.adjust_target_var, 
                       value="low").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(adjust_frame, text="双方", variable=self.adjust_target_var, 
                       value="both").pack(side=tk.LEFT, padx=5)
        
        # 应用调整按钮
        ttk.Button(random_frame, text="应用随机结果调整信心", command=self.apply_random_adjustment,
                  style="primary.TButton").pack(pady=5)
        
        # --- 按钮区域 --- 
        btn_frame = ttk.Frame(left_inner_frame)
        btn_frame.grid(row=7, column=0, columnspan=2, pady=20)
        
        ttk.Button(btn_frame, text="计算凯利策略", command=self.calculate_kelly, 
                  style="success.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="清空重置", command=self.clear_fields, 
                  style="warning.TButton").pack(side=tk.LEFT, padx=10)
        
        # --- 右侧：结果显示和详细信息 --- 
        right_frame = ttk.LabelFrame(main_content_frame, text="计算结果 & 详细信息")
        right_frame.grid(row=0, column=1, padx=10, pady=5, sticky=tk.N+tk.W+tk.S+tk.E)
        main_content_frame.columnconfigure(1, weight=1)
        
        # 创建右侧滚动区域
        right_canvas = tk.Canvas(right_frame)
        right_scrollbar = ttk.Scrollbar(right_frame, orient=tk.VERTICAL, command=right_canvas.yview)
        right_inner_frame = ttk.Frame(right_canvas)
        
        right_inner_frame.bind(
            "<Configure>",
            lambda e: right_canvas.configure(scrollregion=right_canvas.bbox("all"))
        )
        
        right_canvas.create_window((0, 0), window=right_inner_frame, anchor="nw")
        right_canvas.configure(yscrollcommand=right_scrollbar.set)
        
        right_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # --- 结果区域 --- 
        result_frame = ttk.LabelFrame(right_inner_frame, text="凯利计算结果")
        result_frame.pack(fill=tk.X, pady=10, padx=10)
        
        # 凯利分数
        ttk.Label(result_frame, text="凯利分数:").pack(anchor=tk.W, padx=20, pady=5)
        kelly_grid = ttk.Frame(result_frame)
        kelly_grid.pack(fill=tk.X, padx=20)
        
        ttk.Label(kelly_grid, text="A方凯利分数:").grid(row=0, column=0, padx=10, pady=5, sticky=tk.E)
        self.kelly_a_label = ttk.Label(kelly_grid, text="0.00%", font=('Helvetica', 12, 'bold'))
        self.kelly_a_label.grid(row=0, column=1, padx=10, pady=5, sticky=tk.W)
        
        ttk.Label(kelly_grid, text="B方凯利分数:").grid(row=1, column=0, padx=10, pady=5, sticky=tk.E)
        self.kelly_b_label = ttk.Label(kelly_grid, text="0.00%", font=('Helvetica', 12, 'bold'))
        self.kelly_b_label.grid(row=1, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 资金分配
        ttk.Label(result_frame, text="资金分配:").pack(anchor=tk.W, padx=20, pady=5)
        allocation_grid = ttk.Frame(result_frame)
        allocation_grid.pack(fill=tk.X, padx=20)
        
        ttk.Label(allocation_grid, text="押注A:").grid(row=0, column=0, padx=10, pady=5, sticky=tk.E)
        self.bet_a_label = ttk.Label(allocation_grid, text="¥0.00", font=('Helvetica', 12, 'bold'))
        self.bet_a_label.grid(row=0, column=1, padx=10, pady=5, sticky=tk.W)
        
        ttk.Label(allocation_grid, text="押注B:").grid(row=1, column=0, padx=10, pady=5, sticky=tk.E)
        self.bet_b_label = ttk.Label(allocation_grid, text="¥0.00", font=('Helvetica', 12, 'bold'))
        self.bet_b_label.grid(row=1, column=1, padx=10, pady=5, sticky=tk.W)
        
        ttk.Label(allocation_grid, text="剩余资金:").grid(row=2, column=0, padx=10, pady=5, sticky=tk.E)
        self.remaining_label = ttk.Label(allocation_grid, text="¥0.00", font=('Helvetica', 12, 'bold'), 
                                        foreground='green')
        self.remaining_label.grid(row=2, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 期望值分析
        ttk.Label(result_frame, text="期望值分析:").pack(anchor=tk.W, padx=20, pady=5)
        ev_grid = ttk.Frame(result_frame)
        ev_grid.pack(fill=tk.X, padx=20)
        
        ttk.Label(ev_grid, text="期望收益率:").grid(row=0, column=0, padx=10, pady=5, sticky=tk.E)
        self.expected_return_label = ttk.Label(ev_grid, text="0.00%", font=('Helvetica', 12, 'bold'))
        self.expected_return_label.grid(row=0, column=1, padx=10, pady=5, sticky=tk.W)
        
        ttk.Label(ev_grid, text="风险系数:").grid(row=1, column=0, padx=10, pady=5, sticky=tk.E)
        self.risk_factor_label = ttk.Label(ev_grid, text="0.00", font=('Helvetica', 12, 'bold'))
        self.risk_factor_label.grid(row=1, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 报警区域
        alert_frame = ttk.LabelFrame(right_inner_frame, text="⚠️ 风险提示")
        alert_frame.pack(fill=tk.X, pady=10, padx=10)
        
        self.alert_text = scrolledtext.ScrolledText(alert_frame, height=6, wrap=tk.WORD)
        self.alert_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.alert_text.insert(tk.END, "风险提示将在此显示...")
        self.alert_text.config(state=tk.DISABLED)
        
        # 状态提示
        self.status_label = ttk.Label(right_inner_frame, text="准备就绪，请输入参数并点击计算", 
                                     foreground='gray')
        self.status_label.pack(pady=10)
    
    @error_handler(logger=None)
    def calculate_kelly(self) -> None:
        """计算凯利策略"""
        try:
            # 获取输入值
            total = float(self.total_entry.get())
            odd_a = float(self.odd_a_entry.get())
            odd_b = float(self.odd_b_entry.get())
            fee_rate = float(self.fee_entry.get())
            confidence_a = float(self.confidence_a_entry.get())
            confidence_b = float(self.confidence_b_entry.get())
            
            # 验证输入
            if total <= 0:
                raise ValidationError("总资金必须大于0")
            if odd_a <= 0 or odd_b <= 0:
                raise ValidationError("赔率必须大于0")
            if fee_rate < 0 or fee_rate >= 100:
                raise ValidationError("抽成比例必须在0-100之间")
            if confidence_a < 0 or confidence_a > 100:
                raise ValidationError("A方信心必须在0-100之间")
            if confidence_b < 0 or confidence_b > 100:
                raise ValidationError("B方信心必须在0-100之间")
            
            # 使用信心比重凯利计算方法
            result = BetCalculator.confidence_kelly_calculation(
                odd_a, odd_b, confidence_a, confidence_b, total, fee_rate
            )
            
            # 从结果中提取数据
            kelly_a = result.get("kelly_a", 0)
            kelly_b = result.get("kelly_b", 0)
            bet_a = result.get("bet_a", 0)
            bet_b = result.get("bet_b", 0)
            total_expected = result.get("total_expected", 0)
            total_investment = result.get("total_investment", 0)
            remaining = total - total_investment
            
            # 计算风险系数（基于总投资比例）
            risk_factor = total_investment / total if total > 0 else 0
            
            # 计算期望收益率（百分比）
            expected_return_rate = (total_expected / total * 100) if total > 0 else 0
            
            # 更新结果
            self.kelly_a_label.config(text=f"{kelly_a:.2f}%", 
                                     foreground='green' if kelly_a > 0 else 'red')
            self.kelly_b_label.config(text=f"{kelly_b:.2f}%", 
                                     foreground='green' if kelly_b > 0 else 'red')
            
            self.bet_a_label.config(text=f"¥{bet_a:.2f}", 
                                   foreground='blue' if bet_a > 0 else 'gray')
            self.bet_b_label.config(text=f"¥{bet_b:.2f}", 
                                   foreground='blue' if bet_b > 0 else 'gray')
            self.remaining_label.config(text=f"¥{remaining:.2f}")
            
            self.expected_return_label.config(text=f"{expected_return_rate:.2f}%", 
                                            foreground='green' if expected_return_rate > 0 else 'red')
            self.risk_factor_label.config(text=f"{risk_factor:.2f}", 
                                        foreground='orange' if risk_factor > 0.5 else 'green')
            
            # 生成风险提示
            alerts = self.generate_alerts(kelly_a, kelly_b, expected_return_rate, risk_factor)
            self.alert_text.config(state=tk.NORMAL)
            self.alert_text.delete(1.0, tk.END)
            self.alert_text.insert(tk.END, alerts)
            self.alert_text.config(state=tk.DISABLED)
            
            self.status_label.config(text="✅ 凯利策略计算完成", foreground='green')
            
            # 保存历史记录
            record = {
                "type": "凯利策略",
                "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total": total,
                "odd_a": odd_a,
                "odd_b": odd_b,
                "fee_rate": fee_rate,
                "confidence_a": confidence_a,
                "confidence_b": confidence_b,
                "kelly_a": kelly_a,
                "kelly_b": kelly_b,
                "bet_a": bet_a,
                "bet_b": bet_b,
                "remaining": remaining,
                "expected_return": expected_return_rate,
                "risk_factor": risk_factor,
                "total_expected": total_expected,
                "total_investment": total_investment
            }
            BetCalculator.save_history(record)
            
            self.logger.info("凯利策略计算成功", 
                total=total,
                odd_a=odd_a,
                odd_b=odd_b,
                fee_rate=fee_rate,
                confidence_a=confidence_a,
                confidence_b=confidence_b,
                kelly_a=kelly_a,
                kelly_b=kelly_b,
                bet_a=bet_a,
                bet_b=bet_b,
                remaining=remaining,
                expected_return=expected_return_rate,
                risk_factor=risk_factor,
                total_expected=total_expected,
                total_investment=total_investment
            )
            
        except ValueError as e:
            self.status_label.config(text=f"❌ 输入错误: {str(e)}", foreground='red')
            self.logger.error("凯利策略验证失败", error=str(e))
    
    # 随机功能方法
    def roll_dice(self) -> None:
        """掷骰子"""
        try:
            result, description = BetCalculator.roll_dice()
            self.random_result_label.config(text=f"🎲 {description}", foreground='blue')
            self.status_label.config(text="✅ 掷骰子完成", foreground='green')
            self.logger.info("掷骰子", result=result, description=description)
        except Exception as e:
            self.random_result_label.config(text=f"❌ 掷骰子失败: {str(e)}", foreground='red')
            self.logger.error("掷骰子失败", error=str(e))
    
    def flip_coin(self) -> None:
        """抛硬币"""
        try:
            result, description = BetCalculator.flip_coin()
            self.random_result_label.config(text=f"🪙 {description}", foreground='blue')
            self.status_label.config(text="✅ 抛硬币完成", foreground='green')
            self.logger.info("抛硬币", result=result, description=description)
        except Exception as e:
            self.random_result_label.config(text=f"❌ 抛硬币失败: {str(e)}", foreground='red')
            self.logger.error("抛硬币失败", error=str(e))
    
    def draw_card(self) -> None:
        """抽卡牌"""
        try:
            result, description = BetCalculator.draw_card()
            self.random_result_label.config(text=f"🃏 {description}", foreground='blue')
            self.status_label.config(text="✅ 抽卡牌完成", foreground='green')
            self.logger.info("抽卡牌", result=result, description=description)
        except Exception as e:
            self.random_result_label.config(text=f"❌ 抽卡牌失败: {str(e)}", foreground='red')
            self.logger.error("抽卡牌失败", error=str(e))
    
    def generate_random(self) -> None:
        """生成随机数"""
        try:
            result, description = BetCalculator.random_number(0, 100)
            self.random_result_label.config(text=f"🎯 {description}", foreground='blue')
            self.status_label.config(text="✅ 随机数生成完成", foreground='green')
            self.logger.info("生成随机数", result=result, description=description)
        except Exception as e:
            self.random_result_label.config(text=f"❌ 随机数生成失败: {str(e)}", foreground='red')
            self.logger.error("随机数生成失败", error=str(e))
    
    def assess_luck(self) -> None:
        """评估运气"""
        try:
            luck_level, description, luck_score = BetCalculator.get_luck_assessment()
            self.random_result_label.config(
                text=f"✨ 运气评估: {luck_level} ({luck_score:.1f}/100)\n{description}", 
                foreground='green' if luck_score >= 60 else 'orange' if luck_score >= 40 else 'red'
            )
            self.status_label.config(text="✅ 运气评估完成", foreground='green')
            self.logger.info("运气评估", luck_level=luck_level, luck_score=luck_score, description=description)
        except Exception as e:
            self.random_result_label.config(text=f"❌ 运气评估失败: {str(e)}", foreground='red')
            self.logger.error("运气评估失败", error=str(e))
    
    def apply_random_adjustment(self) -> None:
        """应用随机结果调整信心值"""
        try:
            # 获取当前赔率
            odd_a = float(self.odd_a_entry.get()) if self.odd_a_entry.get() else 0
            odd_b = float(self.odd_b_entry.get()) if self.odd_b_entry.get() else 0
            
            # 确定哪方是高赔率方
            if odd_a > 0 and odd_b > 0:
                if odd_a > odd_b:
                    high_odds_side = "A"
                    low_odds_side = "B"
                else:
                    high_odds_side = "B"
                    low_odds_side = "A"
            else:
                self.random_result_label.config(text="⚠️ 请先输入赔率", foreground='orange')
                return
            
            # 获取当前信心值
            confidence_a = float(self.confidence_a_entry.get()) if self.confidence_a_entry.get() else 50
            confidence_b = float(self.confidence_b_entry.get()) if self.confidence_b_entry.get() else 50
            
            # 获取调整目标
            target = self.adjust_target_var.get()
            
            # 根据随机结果确定是否有利（这里简化：假设随机结果有利）
            # 在实际应用中，可以根据之前的随机测试结果来判断
            random_result = "favorable"  # 假设有利
            
            # 应用调整
            if target == "high":
                # 增加高赔率方信心
                if high_odds_side == "A":
                    new_confidence, description = BetCalculator.adjust_confidence_with_random(
                        confidence_a, "high", random_result
                    )
                    self.confidence_a_entry.delete(0, tk.END)
                    self.confidence_a_entry.insert(0, f"{new_confidence:.1f}")
                else:
                    new_confidence, description = BetCalculator.adjust_confidence_with_random(
                        confidence_b, "high", random_result
                    )
                    self.confidence_b_entry.delete(0, tk.END)
                    self.confidence_b_entry.insert(0, f"{new_confidence:.1f}")
                    
            elif target == "low":
                # 增加低赔率方信心
                if low_odds_side == "A":
                    new_confidence, description = BetCalculator.adjust_confidence_with_random(
                        confidence_a, "low", random_result
                    )
                    self.confidence_a_entry.delete(0, tk.END)
                    self.confidence_a_entry.insert(0, f"{new_confidence:.1f}")
                else:
                    new_confidence, description = BetCalculator.adjust_confidence_with_random(
                        confidence_b, "low", random_result
                    )
                    self.confidence_b_entry.delete(0, tk.END)
                    self.confidence_b_entry.insert(0, f"{new_confidence:.1f}")
                    
            else:  # both
                # 增加双方信心
                new_confidence_a, desc_a = BetCalculator.adjust_confidence_with_random(
                    confidence_a, "high" if high_odds_side == "A" else "low", random_result
                )
                new_confidence_b, desc_b = BetCalculator.adjust_confidence_with_random(
                    confidence_b, "high" if high_odds_side == "B" else "low", random_result
                )
                
                self.confidence_a_entry.delete(0, tk.END)
                self.confidence_a_entry.insert(0, f"{new_confidence_a:.1f}")
                self.confidence_b_entry.delete(0, tk.END)
                self.confidence_b_entry.insert(0, f"{new_confidence_b:.1f}")
                
                description = f"A方: {desc_a}, B方: {desc_b}"
            
            self.random_result_label.config(text=f"✅ 信心值已调整\n{description}", foreground='green')
            self.status_label.config(text="✅ 信心值调整完成", foreground='green')
            self.logger.info("信心值调整", 
                target=target, 
                high_odds_side=high_odds_side,
                low_odds_side=low_odds_side,
                description=description
            )
            
        except ValueError as e:
            self.random_result_label.config(text=f"❌ 输入错误: {str(e)}", foreground='red')
            self.logger.error("信心值调整失败", error=str(e))
        except Exception as e:
            self.random_result_label.config(text=f"❌ 调整失败: {str(e)}", foreground='red')
            self.logger.error("信心值调整失败", error=str(e))
    
    def generate_alerts(self, kelly_a: float, kelly_b: float, expected_return: float, risk_factor: float) -> str:
        """生成风险提示"""
        alerts = []
        
        if kelly_a <= 0 and kelly_b <= 0:
            alerts.append("⚠️ 警告：两边凯利分数均为负值，建议不下注")
        elif kelly_a <= 0:
            alerts.append("⚠️ 提示：A方凯利分数为负，建议不下注A方")
        elif kelly_b <= 0:
            alerts.append("⚠️ 提示：B方凯利分数为负，建议不下注B方")
        
        if expected_return <= 0:
            alerts.append("⚠️ 警告：期望收益率为负，长期来看会亏损")
        elif expected_return < 5:
            alerts.append("⚠️ 提示：期望收益率较低，风险较大")
        elif expected_return > 20:
            alerts.append("✅ 提示：期望收益率较高，机会较好")
        
        if risk_factor > 0.8:
            alerts.append("⚠️ 警告：风险系数过高，建议减少下注比例")
        elif risk_factor > 0.5:
            alerts.append("⚠️ 提示：风险系数较高，请谨慎下注")
        elif risk_factor < 0.2:
            alerts.append("✅ 提示：风险系数较低，相对安全")
        
        if kelly_a > 50 or kelly_b > 50:
            alerts.append("⚠️ 警告：凯利分数过高，建议使用半凯利或更保守的策略")
        
        if not alerts:
            alerts.append("✅ 风险提示：当前策略风险可控，可以按建议下注")
        
        return "\n\n".join(alerts)
    
    def clear_fields(self) -> None:
        """清空输入字段"""
        self.total_entry.delete(0, tk.END)
        self.total_entry.insert(0, "1000")
        self.odd_a_entry.delete(0, tk.END)
        self.odd_a_entry.insert(0, "2.0")
        self.odd_b_entry.delete(0, tk.END)
        self.odd_b_entry.insert(0, "2.0")
        self.fee_entry.delete(0, tk.END)
        self.fee_entry.insert(0, "0")
        self.confidence_a_entry.delete(0, tk.END)
        self.confidence_a_entry.insert(0, "50")
        self.confidence_b_entry.delete(0, tk.END)
        self.confidence_b_entry.insert(0, "50")
        
        self.kelly_a_label.config(text="0.00%", foreground='black')
        self.kelly_b_label.config(text="0.00%", foreground='black')
        self.bet_a_label.config(text="¥0.00", foreground='black')
        self.bet_b_label.config(text="¥0.00", foreground='black')
        self.remaining_label.config(text="¥0.00", foreground='black')
        self.expected_return_label.config(text="0.00%", foreground='black')
        self.risk_factor_label.config(text="0.00", foreground='black')
        
        self.alert_text.config(state=tk.NORMAL)
        self.alert_text.delete(1.0, tk.END)
        self.alert_text.insert(tk.END, "风险提示将在此显示...")
        self.alert_text.config(state=tk.DISABLED)
        
        self.status_label.config(text="准备就绪，请输入参数并点击计算", foreground='gray')


class HistoryTab:
    """历史记录标签页（包含Excel导出功能）"""
    
    def __init__(self, parent: ttk.Widget) -> None:
        self.frame = ttk.Frame(parent, padding=15)
        self.logger = StructuredLogger("HistoryTab")
        self.setup_content()
        
    def setup_content(self) -> None:
        """设置界面内容"""
        ttk.Label(self.frame, text="【历史记录】查看和导出历史计算记录", 
                 font=('Helvetica', 12)).pack(pady=20)
        
        # --- 控制区域 --- 
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill=tk.X, pady=10)
        
        ttk.Button(control_frame, text="刷新历史记录", command=self.refresh_history,
                  style="primary.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(control_frame, text="导出为Excel", command=self.export_to_excel,
                  style="success.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(control_frame, text="清空历史记录", command=self.clear_history,
                  style="warning.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(control_frame, text="统计分析", command=self.show_statistics,
                  style="info.TButton").pack(side=tk.LEFT, padx=10)
        
        # --- 历史记录和详细信息区域（左右布局） ---
        main_display_frame = ttk.Frame(self.frame)
        main_display_frame.pack(fill=tk.BOTH, expand=True, pady=10, padx=10)
        
        # --- 左侧：历史记录列表 ---
        history_frame = ttk.LabelFrame(main_display_frame, text="历史记录列表")
        history_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        # 创建Treeview显示历史记录
        columns = ("序号", "类型", "时间", "总资金", "赔率A", "赔率B", "抽成比例", "押注A", "押注B", "净利润率")
        self.tree = ttk.Treeview(history_frame, columns=columns, show="headings", height=25)
        
        # 设置列标题
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=80, minwidth=50)
        
        # 设置滚动条
        scrollbar = ttk.Scrollbar(history_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # --- 右侧：详细信息区域 ---
        detail_frame = ttk.LabelFrame(main_display_frame, text="记录详细信息")
        detail_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        self.detail_text = scrolledtext.ScrolledText(detail_frame, height=25, wrap=tk.WORD, font=('Helvetica', 10))
        self.detail_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.detail_text.insert(tk.END, "选择一条记录查看详细信息...")
        self.detail_text.config(state=tk.DISABLED)
        
        # 绑定选择事件
        self.tree.bind('<<TreeviewSelect>>', self.on_record_select)
        
        # --- 状态提示 ---
        self.status_label = ttk.Label(self.frame, text="准备就绪，点击刷新加载历史记录", 
                                     foreground='gray')
        self.status_label.pack(pady=10)
        
        # 初始加载历史记录
        self.refresh_history()
    
    @error_handler(logger=None)
    def refresh_history(self) -> None:
        """刷新历史记录"""
        try:
            # 清空现有数据
            for item in self.tree.get_children():
                self.tree.delete(item)
            
            # 加载历史记录
            history = BetCalculator.load_history()
            
            if not history:
                self.status_label.config(text="暂无历史记录", foreground='orange')
                return
            
            # 按时间倒序排序
            history.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
            
            # 添加到Treeview
            for i, record in enumerate(history):
                values = [
                    i + 1,
                    record.get('type', '未知'),
                    record.get('timestamp', '未知'),
                    f"¥{record.get('total', 0):.2f}",
                    record.get('odd_a', record.get('odds', 0)),
                    record.get('odd_b', 0),
                    f"{record.get('fee_rate', 0):.1f}%",
                    f"¥{record.get('bet_a', 0):.2f}",
                    f"¥{record.get('bet_b', 0):.2f}",
                    f"{record.get('profit_rate', record.get('expected_return', 0)):.2f}%"
                ]
                self.tree.insert('', tk.END, values=values, tags=(record.get('type', ''),))
            
            # 设置标签颜色
            self.tree.tag_configure('套利', foreground='blue')
            self.tree.tag_configure('凯利策略', foreground='green')
            self.tree.tag_configure('反推下注', foreground='orange')
            
            self.status_label.config(text=f"✅ 已加载 {len(history)} 条历史记录", foreground='green')
            self.logger.info("历史记录刷新成功", count=len(history))
            
        except Exception as e:
            self.status_label.config(text=f"❌ 加载历史记录失败: {str(e)}", foreground='red')
            self.logger.error("历史记录刷新失败", error=str(e))
    
    def on_record_select(self, event: tk.Event) -> None:
        """处理记录选择事件"""
        selection = self.tree.selection()
        if not selection:
            return
        
        item = self.tree.item(selection[0])
        values = item['values']
        
        # 获取原始记录
        history = BetCalculator.load_history()
        if not history:
            return
        
        # 按时间倒序排序
        history.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        
        index = values[0] - 1  # 序号从1开始
        if 0 <= index < len(history):
            record = history[index]
            
            # 构建详细信息
            detail = f"【记录详情】\n"
            detail += f"类型: {record.get('type', '未知')}\n"
            detail += f"时间: {record.get('timestamp', '未知')}\n"
            detail += f"总资金: ¥{record.get('total', 0):.2f}\n"
            detail += f"赔率A: {record.get('odd_a', record.get('odds', 0))}\n"
            detail += f"赔率B: {record.get('odd_b', 0)}\n"
            detail += f"抽成比例: {record.get('fee_rate', 0):.1f}%\n"
            
            if record.get('type') == '套利':
                detail += f"押注A: ¥{record.get('bet_a', 0):.2f}\n"
                detail += f"押注B: ¥{record.get('bet_b', 0):.2f}\n"
                detail += f"净利润率: {record.get('profit_rate', 0):.2f}%\n"
                detail += f"总投资比例: {record.get('total_inv', 0):.2%}\n"
            elif record.get('type') == '凯利策略':
                detail += f"信心A: {record.get('confidence_a', 0):.1f}%\n"
                detail += f"信心B: {record.get('confidence_b', 0):.1f}%\n"
                detail += f"凯利分数A: {record.get('kelly_a', 0):.2f}%\n"
                detail += f"凯利分数B: {record.get('kelly_b', 0):.2f}%\n"
                detail += f"押注A: ¥{record.get('bet_a', 0):.2f}\n"
                detail += f"押注B: ¥{record.get('bet_b', 0):.2f}\n"
                detail += f"剩余资金: ¥{record.get('remaining', 0):.2f}\n"
                detail += f"期望收益率: {record.get('expected_return', 0):.2f}%\n"
                detail += f"风险系数: {record.get('risk_factor', 0):.2f}\n"
            elif record.get('type') == '反推下注':
                detail += f"目标盈利: ¥{record.get('target_profit', 0):.2f}\n"
                detail += f"押注A: ¥{record.get('bet_a', 0):.2f}\n"
                detail += f"押注B: ¥{record.get('bet_b', 0):.2f}\n"
                detail += f"总成本: ¥{record.get('total_cost', 0):.2f}\n"
                detail += f"实际盈利: ¥{record.get('actual_profit', 0):.2f}\n"
            
            # 更新详细信息文本框
            self.detail_text.config(state=tk.NORMAL)
            self.detail_text.delete(1.0, tk.END)
            self.detail_text.insert(tk.END, detail)
            self.detail_text.config(state=tk.DISABLED)
    
    @error_handler(logger=None)
    def export_to_excel(self) -> None:
        """导出历史记录为Excel文件"""
        try:
            # 加载历史记录
            history = BetCalculator.load_history()
            
            if not history:
                messagebox.showwarning("导出失败", "暂无历史记录可导出")
                return
            
            # 弹出保存文件对话框
            file_path = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel文件", "*.xlsx"), ("所有文件", "*.*")],
                initialfile=f"bet_history_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            )
            
            if not file_path:
                return  # 用户取消了
            
            # 准备Excel数据
            excel_data = BetCalculator.prepare_excel_data(history)
            
            # 创建DataFrame
            df = pd.DataFrame(excel_data[1:], columns=excel_data[0])
            
            # 保存为Excel
            df.to_excel(file_path, index=False)
            
            # 添加格式化和统计信息
            with pd.ExcelWriter(file_path, engine='openpyxl', mode='a') as writer:
                # 添加统计工作表
                stats = BetCalculator.analyze_history(history)
                stats_df = pd.DataFrame([stats])
                stats_df.to_excel(writer, sheet_name='统计信息', index=False)
            
            self.status_label.config(text=f"✅ 已导出到: {file_path}", foreground='green')
            messagebox.showinfo("导出成功", f"历史记录已成功导出到:\n{file_path}")
            
            self.logger.info("Excel导出成功", 
                file_path=file_path,
                record_count=len(history)
            )
            
        except Exception as e:
            error_msg = f"导出失败: {str(e)}"
            self.status_label.config(text=f"❌ {error_msg}", foreground='red')
            messagebox.showerror("导出失败", error_msg)
            self.logger.error("Excel导出失败", error=str(e))
    
    @error_handler(logger=None)
    def clear_history(self) -> None:
        """清空历史记录"""
        if not messagebox.askyesno("确认清空", "确定要清空所有历史记录吗？此操作不可恢复！"):
            return
        
        try:
            # 清空历史记录文件
            with open("bet_history.dat", "wb") as f:
                pickle.dump([], f)
            
            # 刷新显示
            self.refresh_history()
            
            self.status_label.config(text="✅ 历史记录已清空", foreground='green')
            messagebox.showinfo("清空成功", "所有历史记录已成功清空")
            
            self.logger.info("历史记录清空成功")
            
        except Exception as e:
            error_msg = f"清空失败: {str(e)}"
            self.status_label.config(text=f"❌ {error_msg}", foreground='red')
            messagebox.showerror("清空失败", error_msg)
            self.logger.error("历史记录清空失败", error=str(e))
    
    @error_handler(logger=None)
    def show_statistics(self) -> None:
        """显示统计分析"""
        try:
            history = BetCalculator.load_history()
            
            if not history:
                messagebox.showinfo("统计分析", "暂无历史记录可分析")
                return
            
            # 生成统计分析
            stats = BetCalculator.analyze_history(history)
            
            # 构建统计信息文本
            stats_text = f"【统计分析报告】\n"
            stats_text += f"生成时间: {stats.get('analysis_date', '未知')}\n"
            stats_text += f"总记录数: {stats.get('total_records', 0)}\n"
            stats_text += f"成功交易数: {stats.get('successful_trades', 0)}\n"
            stats_text += f"成功率: {stats.get('success_rate', 0):.2f}%\n"
            stats_text += f"总利润: ¥{stats.get('total_profit', 0):.2f}\n"
            stats_text += f"总投资: ¥{stats.get('total_investment', 0):.2f}\n"
            stats_text += f"平均利润率: {stats.get('avg_profit_rate', 0):.2f}%\n"
            
            # 类型统计
            stats_text += f"\n【类型分布】\n"
            type_counts = stats.get('type_counts', {})
            for type_name, count in type_counts.items():
                stats_text += f"  {type_name}: {count} 条\n"
            
            # 报警信息
            alerts = stats.get('alerts', [])
            if alerts:
                stats_text += f"\n【风险提示】\n"
                for alert in alerts:
                    stats_text += f"  ⚠️ {alert}\n"
            else:
                stats_text += f"\n【风险提示】\n"
                stats_text += f"  ✅ 暂无风险提示\n"
            
            # 显示统计信息
            self.detail_text.config(state=tk.NORMAL)
            self.detail_text.delete(1.0, tk.END)
            self.detail_text.insert(tk.END, stats_text)
            self.detail_text.config(state=tk.DISABLED)
            
            self.status_label.config(text="✅ 统计分析完成", foreground='green')
            self.logger.info("统计分析完成", record_count=len(history))
            
        except Exception as e:
            error_msg = f"统计分析失败: {str(e)}"
            self.status_label.config(text=f"❌ {error_msg}", foreground='red')
            self.logger.error("统计分析失败", error=str(e))


class MultiBetTab:
    """多笔赌注分析标签页"""
    
    def __init__(self, parent: ttk.Widget) -> None:
        self.frame = ttk.Frame(parent, padding=15)
        self.logger = StructuredLogger("MultiBetTab")
        self.bet_entries = []  # 存储所有赌注输入行
        self.setup_content()
        
    def setup_content(self) -> None:
        """设置界面内容 - 改为左右并排布局"""
        ttk.Label(self.frame, text="【多笔赌注分析】一次分析多笔赌注，计算总体指标", 
                 font=('Helvetica', 12)).pack(pady=20)
        
        # --- 主内容区域：左右并排布局 ---
        main_content = ttk.Frame(self.frame)
        main_content.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # --- 左侧输入参数区域 ---
        left_frame = ttk.Frame(main_content)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        # 左侧滚动区域
        left_canvas = tk.Canvas(left_frame)
        left_scrollbar = ttk.Scrollbar(left_frame, orient="vertical", command=left_canvas.yview)
        left_inner_frame = ttk.Frame(left_canvas)
        
        left_inner_frame.bind(
            "<Configure>",
            lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all"))
        )
        
        left_canvas.create_window((0, 0), window=left_inner_frame, anchor="nw")
        left_canvas.configure(yscrollcommand=left_scrollbar.set)
        
        left_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        left_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 控制区域
        control_frame = ttk.Frame(left_inner_frame)
        control_frame.pack(fill=tk.X, pady=10)
        
        # 总资金输入
        ttk.Label(control_frame, text="总资金 (¥):").pack(side=tk.LEFT, padx=10)
        self.total_entry = ttk.Entry(control_frame, width=15)
        self.total_entry.pack(side=tk.LEFT, padx=5)
        self.total_entry.insert(0, "10000")
        
        # 添加/删除按钮
        ttk.Button(control_frame, text="+ 添加一笔赌注", command=self.add_bet_row,
                  style="success.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(control_frame, text="- 删除最后一笔", command=self.remove_last_bet_row,
                  style="warning.TButton").pack(side=tk.LEFT, padx=5)
        
        # 赌注输入表格区域
        table_frame = ttk.LabelFrame(left_inner_frame, text="赌注列表（最多10笔）")
        table_frame.pack(fill=tk.BOTH, expand=True, pady=10, padx=10)
        
        # 创建表格标题
        header_frame = ttk.Frame(table_frame)
        header_frame.pack(fill=tk.X, padx=10, pady=5)
        
        headers = ["名称", "赔率", "下注金额 (¥)", "获胜概率 (%)", "信心值 (%)", "类型", "操作"]
        for i, header in enumerate(headers):
            ttk.Label(header_frame, text=header, font=('Helvetica', 10, 'bold')).grid(
                row=0, column=i, padx=5, pady=5, sticky=tk.W
            )
        
        # 赌注输入行容器
        self.bet_rows_frame = ttk.Frame(table_frame)
        self.bet_rows_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # 套利功能区域
        arbitrage_frame = ttk.LabelFrame(left_inner_frame, text="套利对冲功能")
        arbitrage_frame.pack(fill=tk.X, pady=10, padx=10)
        
        # 套利参数输入
        arbitrage_params_frame = ttk.Frame(arbitrage_frame)
        arbitrage_params_frame.pack(fill=tk.X, padx=20, pady=10)
        
        # 抽成比例
        ttk.Label(arbitrage_params_frame, text="抽成比例 (%):", width=15).grid(row=0, column=0, padx=5, pady=5, sticky=tk.E)
        self.fee_entry = ttk.Entry(arbitrage_params_frame, width=10)
        self.fee_entry.grid(row=0, column=1, padx=5, pady=5)
        self.fee_entry.insert(0, "0")
        
        # 反推目标盈利
        ttk.Label(arbitrage_params_frame, text="反推目标盈利 (¥):", width=15).grid(row=0, column=2, padx=5, pady=5, sticky=tk.E)
        self.target_profit_entry = ttk.Entry(arbitrage_params_frame, width=10)
        self.target_profit_entry.grid(row=0, column=3, padx=5, pady=5)
        self.target_profit_entry.insert(0, "100")
        
        # 套利功能按钮
        arbitrage_btn_frame = ttk.Frame(arbitrage_frame)
        arbitrage_btn_frame.pack(pady=10)
        
        ttk.Button(arbitrage_btn_frame, text="计算套利方案", command=self.calculate_arbitrage,
                  style="success.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(arbitrage_btn_frame, text="计算反推下注", command=self.calculate_reverse_bet,
                  style="primary.TButton").pack(side=tk.LEFT, padx=10)
        
        # 按钮区域
        btn_frame = ttk.Frame(left_inner_frame)
        btn_frame.pack(pady=20)
        
        ttk.Button(btn_frame, text="计算多笔赌注分析", command=self.analyze_multiple_bets,
                  style="primary.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="清空所有赌注", command=self.clear_all_bets,
                  style="warning.TButton").pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="导入示例数据", command=self.load_example_data,
                  style="info.TButton").pack(side=tk.LEFT, padx=10)
        
        # --- 右侧计算结果区域 ---
        right_frame = ttk.Frame(main_content)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        # 右侧滚动区域
        right_canvas = tk.Canvas(right_frame)
        right_scrollbar = ttk.Scrollbar(right_frame, orient="vertical", command=right_canvas.yview)
        right_inner_frame = ttk.Frame(right_canvas)
        
        right_inner_frame.bind(
            "<Configure>",
            lambda e: right_canvas.configure(scrollregion=right_canvas.bbox("all"))
        )
        
        right_canvas.create_window((0, 0), window=right_inner_frame, anchor="nw")
        right_canvas.configure(yscrollcommand=right_scrollbar.set)
        
        right_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 结果区域
        result_frame = ttk.LabelFrame(right_inner_frame, text="分析结果")
        result_frame.pack(fill=tk.BOTH, expand=True, pady=10, padx=10)
        
        # 总体分析结果
        overall_frame = ttk.Frame(result_frame)
        overall_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(overall_frame, text="总体分析:", font=('Helvetica', 11, 'bold')).pack(anchor=tk.W, pady=5)
        
        # 创建总体分析网格
        overall_grid = ttk.Frame(overall_frame)
        overall_grid.pack(fill=tk.X, pady=5)
        
        # 总期望值
        ttk.Label(overall_grid, text="总期望值:").grid(row=0, column=0, padx=10, pady=5, sticky=tk.E)
        self.total_expected_label = ttk.Label(overall_grid, text="¥0.00", font=('Helvetica', 12, 'bold'))
        self.total_expected_label.grid(row=0, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 总收益
        ttk.Label(overall_grid, text="总收益:").grid(row=0, column=2, padx=10, pady=5, sticky=tk.E)
        self.total_profit_label = ttk.Label(overall_grid, text="¥0.00", font=('Helvetica', 12, 'bold'))
        self.total_profit_label.grid(row=0, column=3, padx=10, pady=5, sticky=tk.W)
        
        # 总收益率
        ttk.Label(overall_grid, text="总收益率:").grid(row=1, column=0, padx=10, pady=5, sticky=tk.E)
        self.total_return_rate_label = ttk.Label(overall_grid, text="0.00%", font=('Helvetica', 12, 'bold'))
        self.total_return_rate_label.grid(row=1, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 总投资
        ttk.Label(overall_grid, text="总投资:").grid(row=1, column=2, padx=10, pady=5, sticky=tk.E)
        self.total_investment_label = ttk.Label(overall_grid, text="¥0.00", font=('Helvetica', 12, 'bold'))
        self.total_investment_label.grid(row=1, column=3, padx=10, pady=5, sticky=tk.W)
        
        # 风险系数
        ttk.Label(overall_grid, text="风险系数:").grid(row=2, column=0, padx=10, pady=5, sticky=tk.E)
        self.risk_factor_label = ttk.Label(overall_grid, text="0.00", font=('Helvetica', 12, 'bold'))
        self.risk_factor_label.grid(row=2, column=1, padx=10, pady=5, sticky=tk.W)
        
        # 建议
        ttk.Label(overall_grid, text="建议:").grid(row=2, column=2, padx=10, pady=5, sticky=tk.E)
        self.recommendation_label = ttk.Label(overall_grid, text="等待计算...", font=('Helvetica', 12, 'bold'))
        self.recommendation_label.grid(row=2, column=3, padx=10, pady=5, sticky=tk.W)
        
        # 单子评价区域
        individual_frame = ttk.LabelFrame(result_frame, text="单子评价")
        individual_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # 创建滚动文本框显示单子评价
        self.individual_text = scrolledtext.ScrolledText(individual_frame, height=10, wrap=tk.WORD)
        self.individual_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.individual_text.insert(tk.END, "单子评价将在此显示...")
        self.individual_text.config(state=tk.DISABLED)
        
        # 状态提示
        self.status_label = ttk.Label(self.frame, text="准备就绪，最多可添加10笔赌注", 
                                     foreground='gray')
        self.status_label.pack(pady=10)
        
        # 现在status_label已创建，可以安全地调用add_bet_row
        # 初始添加3个赌注行
        for _ in range(3):
            self.add_bet_row()
    
    def add_bet_row(self) -> None:
        """添加一笔赌注输入行"""
        if len(self.bet_entries) >= 10:
            self.status_label.config(text="⚠️ 最多只能添加10笔赌注", foreground='orange')
            return
        
        row_index = len(self.bet_entries)
        row_frame = ttk.Frame(self.bet_rows_frame)
        row_frame.pack(fill=tk.X, pady=5, padx=2)
        
        # 名称输入
        name_entry = ttk.Entry(row_frame, width=12)
        name_entry.grid(row=0, column=0, padx=8, pady=2)
        name_entry.insert(0, f"赌注{row_index + 1}")
        
        # 赔率输入
        odds_entry = ttk.Entry(row_frame, width=10)
        odds_entry.grid(row=0, column=1, padx=8, pady=2)
        odds_entry.insert(0, "2.0")
        
        # 下注金额输入
        stake_entry = ttk.Entry(row_frame, width=12)
        stake_entry.grid(row=0, column=2, padx=8, pady=2)
        stake_entry.insert(0, "1000")
        
        # 获胜概率输入
        win_prob_entry = ttk.Entry(row_frame, width=10)
        win_prob_entry.grid(row=0, column=3, padx=8, pady=2)
        win_prob_entry.insert(0, "50")
        
        # 信心值输入
        confidence_entry = ttk.Entry(row_frame, width=10)
        confidence_entry.grid(row=0, column=4, padx=8, pady=2)
        confidence_entry.insert(0, "50")
        
        # 类型选择 - 增加宽度和间距
        type_var = tk.StringVar(value="普通")
        type_combo = ttk.Combobox(row_frame, textvariable=type_var, width=10, 
                                 values=["普通", "套利", "凯利", "高风险", "保守"])
        type_combo.grid(row=0, column=5, padx=12, pady=2)
        
        # 删除按钮 - 增加间距
        delete_btn = ttk.Button(row_frame, text="×", width=5, 
                               command=lambda idx=row_index: self.delete_bet_row(idx),
                               style="danger.TButton")
        delete_btn.grid(row=0, column=6, padx=12, pady=2)
        
        # 保存这一行的所有输入控件
        self.bet_entries.append({
            'row_frame': row_frame,
            'name_entry': name_entry,
            'odds_entry': odds_entry,
            'stake_entry': stake_entry,
            'win_prob_entry': win_prob_entry,
            'confidence_entry': confidence_entry,
            'type_combo': type_combo,
            'delete_btn': delete_btn
        })
        
        self.status_label.config(text=f"✅ 已添加第{row_index + 1}笔赌注，当前共{len(self.bet_entries)}笔", 
                               foreground='green')
    
    def delete_bet_row(self, index: int) -> None:
        """删除指定索引的赌注行"""
        if 0 <= index < len(self.bet_entries):
            # 销毁该行的所有控件
            self.bet_entries[index]['row_frame'].destroy()
            # 从列表中移除
            self.bet_entries.pop(index)
            
            # 重新索引后续行的删除按钮
            for i in range(index, len(self.bet_entries)):
                self.bet_entries[i]['delete_btn'].config(
                    command=lambda idx=i: self.delete_bet_row(idx)
                )
            
            self.status_label.config(text=f"✅ 已删除赌注，当前共{len(self.bet_entries)}笔", 
                                   foreground='green')
    
    def remove_last_bet_row(self) -> None:
        """删除最后一笔赌注"""
        if self.bet_entries:
            self.delete_bet_row(len(self.bet_entries) - 1)
        else:
            self.status_label.config(text="⚠️ 没有可删除的赌注", foreground='orange')
    
    def clear_all_bets(self) -> None:
        """清空所有赌注"""
        if not self.bet_entries:
            return
        
        # 销毁所有赌注行
        for bet_entry in self.bet_entries:
            bet_entry['row_frame'].destroy()
        
        # 清空列表
        self.bet_entries.clear()
        
        # 重新添加3个初始行
        for _ in range(3):
            self.add_bet_row()
        
        self.status_label.config(text="✅ 已清空所有赌注，重置为3笔初始赌注", foreground='green')
    
    def calculate_arbitrage(self) -> None:
        """计算套利方案"""
        try:
            # 确保至少有两笔赌注
            if len(self.bet_entries) < 2:
                messagebox.showwarning("警告", "套利计算需要至少两笔赌注")
                return
            
            # 获取总资金
            total = float(self.total_entry.get())
            if total <= 0:
                raise ValidationError("总资金必须大于0")
            
            # 获取前两笔赌注的赔率
            odd_a = float(self.bet_entries[0]['odds_entry'].get())
            odd_b = float(self.bet_entries[1]['odds_entry'].get())
            if odd_a <= 0 or odd_b <= 0:
                raise ValidationError("赔率必须大于0")
            
            # 获取抽成比例
            fee_rate = float(self.fee_entry.get())
            if fee_rate < 0 or fee_rate >= 100:
                raise ValidationError("抽成比例必须在0-100之间")
            
            # 计算套利
            bet_a, bet_b, profit_rate, total_inv, fee_rate, message = BetCalculator.calculate_arbitrage(
                total, odd_a, odd_b, fee_rate
            )
            
            if bet_a is None:
                # 无套利空间
                messagebox.showwarning("无套利空间", message)
                self.status_label.config(text=f"⚠️ {message}", foreground='orange')
            else:
                # 更新结果
                self.bet_entries[0]['stake_entry'].delete(0, tk.END)
                self.bet_entries[0]['stake_entry'].insert(0, f"{bet_a:.2f}")
                
                self.bet_entries[1]['stake_entry'].delete(0, tk.END)
                self.bet_entries[1]['stake_entry'].insert(0, f"{bet_b:.2f}")
                
                # 保存历史记录
                record = {
                    "type": "套利",
                    "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "total": total,
                    "odd_a": odd_a,
                    "odd_b": odd_b,
                    "fee_rate": fee_rate,
                    "bet_a": bet_a,
                    "bet_b": bet_b,
                    "profit_rate": profit_rate,
                    "total_inv": total_inv
                }
                BetCalculator.save_history(record)
                
                self.status_label.config(text=f"✅ 套利计算完成: 利润率 {profit_rate:.2f}%", foreground='green')
                messagebox.showinfo("计算成功", f"套利计算完成\n利润率: {profit_rate:.2f}%\n押注A: ¥{bet_a:.2f}\n押注B: ¥{bet_b:.2f}")
                
                self.logger.info("套利计算成功", 
                    total=total,
                    odd_a=odd_a,
                    odd_b=odd_b,
                    fee_rate=fee_rate,
                    bet_a=bet_a,
                    bet_b=bet_b,
                    profit_rate=profit_rate,
                    total_inv=total_inv
                )
                
        except ValueError as e:
            error_msg = f"输入错误: {str(e)}"
            self.status_label.config(text=f"❌ {error_msg}", foreground='red')
            messagebox.showerror("错误", error_msg)
            self.logger.error("套利计算失败", error=str(e))
    
    def calculate_reverse_bet(self) -> None:
        """计算反推下注"""
        try:
            # 确保至少有两笔赌注
            if len(self.bet_entries) < 2:
                messagebox.showwarning("警告", "反推下注计算需要至少两笔赌注")
                return
            
            # 获取前两笔赌注的赔率
            odd_a = float(self.bet_entries[0]['odds_entry'].get())
            odd_b = float(self.bet_entries[1]['odds_entry'].get())
            if odd_a <= 0 or odd_b <= 0:
                raise ValidationError("赔率必须大于0")
            
            # 获取抽成比例和目标盈利
            fee_rate = float(self.fee_entry.get())
            if fee_rate < 0 or fee_rate >= 100:
                raise ValidationError("抽成比例必须在0-100之间")
            
            target_profit = float(self.target_profit_entry.get())
            if target_profit <= 0:
                raise ValidationError("目标盈利必须大于0")
            
            # 计算反推下注
            bet_a, bet_b, total_cost, actual_profit = BetCalculator.calculate_reverse_bet(
                odd_a, odd_b, target_profit, fee_rate
            )
            
            if bet_a is None:
                # 无套利空间
                messagebox.showwarning("无套利空间", "无法保证盈利")
                self.status_label.config(text="⚠️ 无套利空间，无法保证盈利", foreground='orange')
            else:
                # 更新结果
                self.bet_entries[0]['stake_entry'].delete(0, tk.END)
                self.bet_entries[0]['stake_entry'].insert(0, f"{bet_a:.2f}")
                
                self.bet_entries[1]['stake_entry'].delete(0, tk.END)
                self.bet_entries[1]['stake_entry'].insert(0, f"{bet_b:.2f}")
                
                # 保存历史记录
                record = {
                    "type": "反推下注",
                    "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "odd_a": odd_a,
                    "odd_b": odd_b,
                    "fee_rate": fee_rate,
                    "target_profit": target_profit,
                    "bet_a": bet_a,
                    "bet_b": bet_b,
                    "total_cost": total_cost,
                    "actual_profit": actual_profit
                }
                BetCalculator.save_history(record)
                
                self.status_label.config(text=f"✅ 反推下注计算完成: 实际盈利 ¥{actual_profit:.2f}", foreground='green')
                messagebox.showinfo("计算成功", f"反推下注计算完成\n押注A: ¥{bet_a:.2f}\n押注B: ¥{bet_b:.2f}\n总成本: ¥{total_cost:.2f}\n实际盈利: ¥{actual_profit:.2f}")
                
                self.logger.info("反推下注计算成功", 
                    odd_a=odd_a,
                    odd_b=odd_b,
                    fee_rate=fee_rate,
                    target_profit=target_profit,
                    bet_a=bet_a,
                    bet_b=bet_b,
                    total_cost=total_cost,
                    actual_profit=actual_profit
                )
                
        except ValueError as e:
            error_msg = f"输入错误: {str(e)}"
            self.status_label.config(text=f"❌ {error_msg}", foreground='red')
            messagebox.showerror("错误", error_msg)
            self.logger.error("反推下注计算失败", error=str(e))
    
    def load_example_data(self) -> None:
        """加载示例数据"""
        # 清空现有赌注
        for bet_entry in self.bet_entries:
            bet_entry['row_frame'].destroy()
        self.bet_entries.clear()
        
        # 示例数据
        example_bets = [
            {"name": "足球比赛A", "odds": 2.5, "stake": 2000, "win_prob": 40, "confidence": 60, "type": "高风险"},
            {"name": "篮球比赛B", "odds": 1.8, "stake": 1500, "win_prob": 55, "confidence": 70, "type": "普通"},
            {"name": "网球比赛C", "odds": 3.0, "stake": 1000, "win_prob": 33, "confidence": 50, "type": "高风险"},
            {"name": "电竞比赛D", "odds": 1.5, "stake": 2500, "win_prob": 65, "confidence": 80, "type": "保守"},
        ]
        
        # 添加示例赌注
        for bet in example_bets:
            self.add_bet_row()
            idx = len(self.bet_entries) - 1
            
            # 填充数据
            self.bet_entries[idx]['name_entry'].delete(0, tk.END)
            self.bet_entries[idx]['name_entry'].insert(0, bet['name'])
            
            self.bet_entries[idx]['odds_entry'].delete(0, tk.END)
            self.bet_entries[idx]['odds_entry'].insert(0, str(bet['odds']))
            
            self.bet_entries[idx]['stake_entry'].delete(0, tk.END)
            self.bet_entries[idx]['stake_entry'].insert(0, str(bet['stake']))
            
            self.bet_entries[idx]['win_prob_entry'].delete(0, tk.END)
            self.bet_entries[idx]['win_prob_entry'].insert(0, str(bet['win_prob']))
            
            self.bet_entries[idx]['confidence_entry'].delete(0, tk.END)
            self.bet_entries[idx]['confidence_entry'].insert(0, str(bet['confidence']))
            
            self.bet_entries[idx]['type_combo'].set(bet['type'])
        
        self.status_label.config(text="✅ 已加载示例数据（4笔赌注）", foreground='green')
    
    @error_handler(logger=None)
    def analyze_multiple_bets(self) -> None:
        """分析多笔赌注"""
        try:
            # 获取总资金
            total_capital = float(self.total_entry.get())
            if total_capital <= 0:
                raise ValidationError("总资金必须大于0")
            
            # 收集所有赌注数据
            bets = []
            for i, bet_entry in enumerate(self.bet_entries):
                try:
                    # 获取输入值
                    name = bet_entry['name_entry'].get() or f"赌注{i+1}"
                    odds = float(bet_entry['odds_entry'].get())
                    stake = float(bet_entry['stake_entry'].get())
                    win_prob = float(bet_entry['win_prob_entry'].get())
                    confidence = float(bet_entry['confidence_entry'].get())
                    bet_type = bet_entry['type_combo'].get()
                    
                    # 验证输入
                    if odds <= 0:
                        raise ValidationError(f"第{i+1}笔赌注的赔率必须大于0")
                    if stake <= 0:
                        raise ValidationError(f"第{i+1}笔赌注的下注金额必须大于0")
                    if win_prob < 0 or win_prob > 100:
                        raise ValidationError(f"第{i+1}笔赌注的获胜概率必须在0-100之间")
                    if confidence < 0 or confidence > 100:
                        raise ValidationError(f"第{i+1}笔赌注的信心值必须在0-100之间")
                    
                    # 添加到赌注列表
                    bets.append({
                        'name': name,
                        'odds': odds,
                        'stake': stake,
                        'win_prob': win_prob,
                        'confidence': confidence,
                        'type': bet_type
                    })
                    
                except ValueError as e:
                    raise ValidationError(f"第{i+1}笔赌注输入格式错误: {str(e)}")
            
            if not bets:
                raise ValidationError("请至少添加一笔赌注")
            
            # 调用核心计算方法
            result = BetCalculator.analyze_multiple_bets(bets, total_capital)
            
            # 更新总体分析结果
            self.total_expected_label.config(
                text=f"¥{result.get('total_expected_value', 0):.2f}",
                foreground='green' if result.get('total_expected_value', 0) > 0 else 'red'
            )
            
            self.total_profit_label.config(
                text=f"¥{result.get('total_expected_value', 0):.2f}",
                foreground='green' if result.get('total_expected_value', 0) > 0 else 'red'
            )
            
            self.total_return_rate_label.config(
                text=f"{result.get('overall_roi', 0):.2f}%",
                foreground='green' if result.get('overall_roi', 0) > 0 else 'red'
            )
            
            self.total_investment_label.config(
                text=f"¥{result.get('total_stake', 0):.2f}",
                foreground='blue'
            )
            
            self.risk_factor_label.config(
                text=f"{result.get('capital_utilization', 0):.2f}%",
                foreground='orange' if result.get('capital_utilization', 0) > 50 else 
                       'yellow' if result.get('capital_utilization', 0) > 30 else 'green'
            )
            
            self.recommendation_label.config(
                text=result.get('overall_analysis', '等待计算...')[:20] + "...",
                foreground='green' if result.get('total_expected_value', 0) > 0 else 'red'
            )
            
            # 更新单子评价文本框
            self.individual_text.config(state=tk.NORMAL)
            self.individual_text.delete(1.0, tk.END)
            
            # 添加总体分析
            self.individual_text.insert(tk.END, "【总体分析】\n")
            self.individual_text.insert(tk.END, f"{result.get('overall_analysis', '')}\n\n")
            
            # 添加总体指标
            self.individual_text.insert(tk.END, "【总体指标】\n")
            for rec in result.get('recommendations', []):
                self.individual_text.insert(tk.END, f"• {rec}\n")
            
            self.individual_text.insert(tk.END, "\n")
            
            # 添加单子详细评价
            self.individual_text.insert(tk.END, "【单子详细评价】\n")
            individual_analyses = result.get('individual_analyses', [])
            for analysis in individual_analyses:
                self.individual_text.insert(tk.END, f"\n{analysis.get('index', 0)}. {analysis.get('name', '未知')}\n")
                self.individual_text.insert(tk.END, f"   类型: {analysis.get('type', '未知')}\n")
                self.individual_text.insert(tk.END, f"   赔率: {analysis.get('odds', 0):.2f}\n")
                self.individual_text.insert(tk.END, f"   下注: ¥{analysis.get('stake', 0):.2f}\n")
                self.individual_text.insert(tk.END, f"   期望值: ¥{analysis.get('expected_value', 0):.2f}\n")
                self.individual_text.insert(tk.END, f"   评价: {analysis.get('evaluation', '未知')}\n")
                self.individual_text.insert(tk.END, f"   建议: {analysis.get('recommendation', '')}\n")
            
            self.individual_text.config(state=tk.DISABLED)
            
            # 更新状态标签
            self.status_label.config(
                text=f"✅ 已分析 {len(bets)} 笔赌注，总体期望值: ¥{result.get('total_expected_value', 0):.2f}",
                foreground='green'
            )
            
            # 保存历史记录
            record = {
                "type": "多笔赌注分析",
                "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total_capital": total_capital,
                "total_bets": len(bets),
                "total_stake": result.get('total_stake', 0),
                "total_expected_value": result.get('total_expected_value', 0),
                "overall_roi": result.get('overall_roi', 0),
                "capital_utilization": result.get('capital_utilization', 0),
                "positive_bets": result.get('positive_bets', 0),
                "negative_bets": result.get('negative_bets', 0),
                "overall_analysis": result.get('overall_analysis', ''),
                "individual_analyses": individual_analyses
            }
            BetCalculator.save_history(record)
            
            self.logger.info("多笔赌注分析成功",
                total_capital=total_capital,
                total_bets=len(bets),
                total_stake=result.get('total_stake', 0),
                total_expected_value=result.get('total_expected_value', 0),
                overall_roi=result.get('overall_roi', 0),
                capital_utilization=result.get('capital_utilization', 0)
            )
            
        except ValueError as e:
            self.status_label.config(text=f"❌ 输入错误: {str(e)}", foreground='red')
            self.logger.error("多笔赌注分析验证失败", error=str(e))
        except Exception as e:
            self.status_label.config(text=f"❌ 分析失败: {str(e)}", foreground='red')
            self.logger.error("多笔赌注分析失败", error=str(e))

