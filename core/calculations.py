"""
核心计算模块
包含所有数学计算功能：套利计算、凯利公式、反推下注、信心比重计算等
"""
import math
import os
import datetime
import logging
import random
from typing import Optional, Tuple, Dict, List, Any, Union
from decimal import Decimal, getcontext

# 导入加密历史记录管理器
from utils.encryption import get_history_manager, HistoryManager

# 导入错误处理类
from utils.error_handler import CalculationError, ValidationError

# 可视化相关导入
import matplotlib.pyplot as plt
import numpy as np

# 解决matplotlib中文显示问题
plt.rcParams['font.sans-serif'] = ['SimHei']  # 使用黑体
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

# 设置Decimal精度
getcontext().prec = 10


class BetCalculator:
    """核心计算类，包含所有数学计算功能"""
    
    @staticmethod
    def load_history() -> List[Dict[str, Any]]:
        """加载历史记录（加密版本）"""
        try:
            history_manager = get_history_manager()
            return history_manager.load_history()
        except Exception as e:
            logging.error(f"加载历史记录失败: {str(e)}")
            return []

    @staticmethod
    def save_history(record: Dict[str, Any]) -> bool:
        """保存历史记录（加密版本）"""
        try:
            history_manager = get_history_manager()
            return history_manager.save_history(record)
        except Exception as e:
            logging.error(f"保存历史记录失败: {str(e)}")
            return False

    # 1. 双边套利计算
    @staticmethod
    def calculate_arbitrage(
        stake_total: float, 
        odds_a: float, 
        odds_b: float, 
        fee_rate: float = 0
    ) -> Tuple[Optional[float], Optional[float], float, float, float, str]:
        """
        计算双边套利分配
        
        Args:
            stake_total: 总资金
            odds_a: A方赔率
            odds_b: B方赔率
            fee_rate: 抽成比例（百分比）
            
        Returns:
            (bet_a, bet_b, profit_percent, total_inv, fee_rate, message)
            如果无套利空间，返回(None, None, 0, total_inv, fee_rate, message)
        """
        try:
            # 参数验证
            if stake_total <= 0:
                raise ValidationError("总资金必须大于0")
            if odds_a <= 0 or odds_b <= 0:
                raise ValidationError("赔率必须大于0")
            if fee_rate < 0 or fee_rate >= 100:
                raise ValidationError("抽成比例必须在0-100之间")
            
            # 转换为Decimal类型以提高精度
            stake_total_dec = Decimal(str(stake_total))
            odds_a_dec = Decimal(str(odds_a))
            odds_b_dec = Decimal(str(odds_b))
            fee_rate_dec = Decimal(str(fee_rate))
            
            # 计算净赔率
            net_odd_a = odds_a_dec * (Decimal(1) - fee_rate_dec / Decimal(100))
            net_odd_b = odds_b_dec * (Decimal(1) - fee_rate_dec / Decimal(100))
            
            # 检查净赔率是否有效
            if net_odd_a <= 0 or net_odd_b <= 0:
                return None, None, 0, 0, fee_rate, "净赔率无效（抽成比例可能过高）"
            
            inv_a = Decimal(1) / net_odd_a
            inv_b = Decimal(1) / net_odd_b
            total_inv_dec = inv_a + inv_b
            total_inv = float(total_inv_dec)
            
            # 生成消息
            if total_inv_dec < 1:
                # 有套利空间
                amount_a_dec = stake_total_dec * (inv_a / total_inv_dec)
                amount_b_dec = stake_total_dec * (inv_b / total_inv_dec)
                profit_percent_dec = (Decimal(1) / total_inv_dec - Decimal(1)) * Decimal(100)
                profit_percent = float(profit_percent_dec)
                message = f"存在套利机会，净利润率: {profit_percent:.2f}%"
                return float(amount_a_dec.quantize(Decimal('0.00'))), float(amount_b_dec.quantize(Decimal('0.00'))), round(profit_percent, 2), total_inv, fee_rate, message
            elif total_inv_dec == 1:
                # 盈亏平衡
                amount_a_dec = stake_total_dec * (inv_a / total_inv_dec)
                amount_b_dec = stake_total_dec * (inv_b / total_inv_dec)
                message = "盈亏平衡点，无利润无亏损"
                return float(amount_a_dec.quantize(Decimal('0.00'))), float(amount_b_dec.quantize(Decimal('0.00'))), 0, total_inv, fee_rate, message
            else:
                # 无套利空间
                if odds_a < 1 or odds_b < 1:
                    # 有赔率小于1的情况
                    if odds_a < 1 and odds_b < 1:
                        message = "双方赔率均小于1，庄家优势过大"
                    elif odds_a < 1:
                        message = f"A方赔率{odds_a:.2f}小于1，表示A方获胜概率较高"
                    else:
                        message = f"B方赔率{odds_b:.2f}小于1，表示B方获胜概率较高"
                    message += f"，总投资比例{total_inv:.2%} > 100%，无套利空间"
                else:
                    message = f"总投资比例{total_inv:.2%} ≥ 100%，无套利空间"
                return None, None, 0, total_inv, fee_rate, message
        except ValidationError as e:
            logging.warning(f"套利计算验证失败: {str(e)}")
            return None, None, 0, 0, fee_rate, str(e)
        except ZeroDivisionError as e:
            logging.error(f"套利计算除零错误: {str(e)}")
            return None, None, 0, 0, fee_rate, "赔率不能为0"
        except Exception as e:
            logging.error(f"套利计算失败: {str(e)}", exc_info=True)
            raise CalculationError(f"套利计算失败: {str(e)}", calculation_type="arbitrage")

    # 2. 凯利公式
    @staticmethod
    def kelly_criterion(odds: float, win_prob: float) -> float:
        """
        计算凯利比例
        
        Args:
            odds: 赔率
            win_prob: 获胜概率（百分比）
            
        Returns:
            凯利比例（小数）
        """
        try:
            # 参数验证
            if odds <= 0:
                raise ValidationError("赔率必须大于0")
            if win_prob <= 0 or win_prob >= 100:
                raise ValidationError("获胜概率必须在0-100之间")
            
            # 转换为Decimal类型以提高精度
            odds_dec = Decimal(str(odds))
            win_prob_dec = Decimal(str(win_prob))
            
            b = odds_dec - Decimal(1)
            p = win_prob_dec / Decimal(100)
            q = Decimal(1) - p
            
            if b == Decimal(0):
                return 0
            
            kelly_fraction = (b * p - q) / b
            return max(0, float(kelly_fraction))
        except ValidationError as e:
            logging.warning(f"凯利公式验证失败: {str(e)}")
            return 0
        except Exception as e:
            logging.error(f"凯利公式计算失败: {str(e)}", exc_info=True)
            raise CalculationError(f"凯利公式计算失败: {str(e)}", calculation_type="kelly")
    
    # 3. 信心比重凯利计算（新增功能）
    @staticmethod
    def confidence_kelly_calculation(
        odds_a: float,
        odds_b: float,
        confidence_a: float,
        confidence_b: float,
        total_stake: float,
        fee_rate: float = 0
    ) -> Dict[str, Any]:
        """
        根据信心比重计算凯利分数
        
        Args:
            odds_a: A方赔率
            odds_b: B方赔率
            confidence_a: 对A方的信心（百分比）
            confidence_b: 对B方的信心（百分比）
            total_stake: 总资金
            fee_rate: 抽成比例（百分比）
            
        Returns:
            包含详细计算结果的字典
        """
        try:
            # 计算净赔率
            net_odd_a = odds_a * (1 - fee_rate / 100)
            net_odd_b = odds_b * (1 - fee_rate / 100)
            
            # 计算两边的凯利分数
            kelly_a = BetCalculator.kelly_criterion(net_odd_a, confidence_a)
            kelly_b = BetCalculator.kelly_criterion(net_odd_b, confidence_b)
            
            # 计算建议下注金额
            bet_a = total_stake * kelly_a
            bet_b = total_stake * kelly_b
            
            # 计算期望值
            expected_a = (confidence_a / 100) * (net_odd_a - 1) - (1 - confidence_a / 100)
            expected_b = (confidence_b / 100) * (net_odd_b - 1) - (1 - confidence_b / 100)
            
            expected_value_a = bet_a * expected_a
            expected_value_b = bet_b * expected_b
            
            # 计算总期望值
            total_expected = expected_value_a + expected_value_b
            
            # 计算投资组合比例
            total_investment = bet_a + bet_b
            if total_investment > 0:
                portfolio_ratio_a = bet_a / total_investment * 100
                portfolio_ratio_b = bet_b / total_investment * 100
            else:
                portfolio_ratio_a = 0
                portfolio_ratio_b = 0
            
            # 计算风险调整后收益
            risk_adjusted_return_a = expected_a / max(kelly_a, 0.01) if kelly_a > 0 else 0
            risk_adjusted_return_b = expected_b / max(kelly_b, 0.01) if kelly_b > 0 else 0
            
            # 生成建议
            recommendations = []
            if kelly_a <= 0 and kelly_b <= 0:
                recommendations.append("两边都不建议下注，期望值为负")
            elif kelly_a > 0 and kelly_b <= 0:
                recommendations.append("建议只下注A方")
            elif kelly_a <= 0 and kelly_b > 0:
                recommendations.append("建议只下注B方")
            else:
                recommendations.append("两边都可以下注，但需注意风险分散")
            
            if total_investment > total_stake * 0.5:
                recommendations.append("⚠️ 总投资超过总资金的50%，风险较高")
            
            return {
                "kelly_a": round(kelly_a * 100, 2),  # 百分比
                "kelly_b": round(kelly_b * 100, 2),  # 百分比
                "bet_a": round(bet_a, 2),
                "bet_b": round(bet_b, 2),
                "expected_value_a": round(expected_value_a, 2),
                "expected_value_b": round(expected_value_b, 2),
                "total_expected": round(total_expected, 2),
                "total_investment": round(total_investment, 2),
                "portfolio_ratio_a": round(portfolio_ratio_a, 2),
                "portfolio_ratio_b": round(portfolio_ratio_b, 2),
                "risk_adjusted_return_a": round(risk_adjusted_return_a, 2),
                "risk_adjusted_return_b": round(risk_adjusted_return_b, 2),
                "recommendations": recommendations,
                "net_odd_a": round(net_odd_a, 2),
                "net_odd_b": round(net_odd_b, 2)
            }
        except ValidationError as e:
            logging.warning(f"信心比重凯利计算验证失败: {str(e)}")
            return {
                "kelly_a": 0,
                "kelly_b": 0,
                "bet_a": 0,
                "bet_b": 0,
                "expected_value_a": 0,
                "expected_value_b": 0,
                "total_expected": 0,
                "total_investment": 0,
                "portfolio_ratio_a": 0,
                "portfolio_ratio_b": 0,
                "risk_adjusted_return_a": 0,
                "risk_adjusted_return_b": 0,
                "recommendations": [],
                "net_odd_a": 0,
                "net_odd_b": 0
            }
        except Exception as e:
            logging.error(f"信心比重凯利计算失败: {str(e)}", exc_info=True)
            raise CalculationError(f"信心比重凯利计算失败: {str(e)}", calculation_type="confidence_kelly")

    # 6.6 Sharpe比率优化功能（新增）
    @staticmethod
    def optimize_sharpe_ratio(
        returns_list: List[float],
        risk_free_rate: float = 0.0,
        num_portfolios: int = 10000
    ) -> Dict[str, Any]:
        """
        Sharpe比率优化功能
        
        Args:
            returns_list: 各资产的预期收益率列表（百分比）
            risk_free_rate: 无风险利率（百分比，默认0）
            num_portfolios: 模拟的投资组合数量（默认10000）
            
        Returns:
            包含Sharpe比率优化结果的字典
        """
        try:
            if len(returns_list) < 2:
                return {
                    "error": "至少需要2个资产进行投资组合优化",
                    "optimized": False
                }
            
            import numpy as np
            
            # 转换为numpy数组
            returns = np.array(returns_list) / 100  # 转换为小数
            num_assets = len(returns)
            
            # 生成随机投资组合权重
            portfolios = []
            portfolio_weights = []
            
            for i in range(num_portfolios):
                # 生成随机权重（和为1）
                weights = np.random.random(num_assets)
                weights = weights / np.sum(weights)
                
                # 计算投资组合预期收益率
                portfolio_return = np.sum(returns * weights) * 100  # 转换为百分比
                
                # 计算投资组合方差（假设资产间相关系数为0.3）
                # 这里使用简化的方差计算，实际应用中应该使用协方差矩阵
                portfolio_variance = 0
                for j in range(num_assets):
                    for k in range(num_assets):
                        if j == k:
                            # 资产自身的方差（假设各资产标准差为预期收益率的20%）
                            asset_std = abs(returns[j]) * 0.2
                            portfolio_variance += weights[j] ** 2 * (asset_std ** 2)
                        else:
                            # 资产间的协方差（假设相关系数为0.3）
                            asset_std_j = abs(returns[j]) * 0.2
                            asset_std_k = abs(returns[k]) * 0.2
                            portfolio_variance += 2 * weights[j] * weights[k] * asset_std_j * asset_std_k * 0.3
                
                portfolio_std = np.sqrt(portfolio_variance) * 100  # 转换为百分比
                
                # 计算Sharpe比率
                if portfolio_std > 0:
                    sharpe_ratio = (portfolio_return - risk_free_rate) / portfolio_std
                else:
                    sharpe_ratio = 0
                
                portfolios.append({
                    "weights": weights,
                    "return": portfolio_return,
                    "std": portfolio_std,
                    "sharpe_ratio": sharpe_ratio
                })
                portfolio_weights.append(weights)
            
            # 找到Sharpe比率最高的投资组合
            portfolios = np.array(portfolios)
            best_portfolio_idx = np.argmax([p["sharpe_ratio"] for p in portfolios])
            best_portfolio = portfolios[best_portfolio_idx]
            
            # 找到最小风险的投资组合
            min_risk_idx = np.argmin([p["std"] for p in portfolios])
            min_risk_portfolio = portfolios[min_risk_idx]
            
            # 找到最大回报的投资组合
            max_return_idx = np.argmax([p["return"] for p in portfolios])
            max_return_portfolio = portfolios[max_return_idx]
            
            # 生成分析
            analysis: List[str] = []
            analysis.append(f"🎯 Sharpe比率优化结果")
            analysis.append(f"💰 最优组合Sharpe比率: {best_portfolio['sharpe_ratio']:.4f}")
            analysis.append(f"📊 最优组合预期收益率: {best_portfolio['return']:.4f}%")
            analysis.append(f"🎲 最优组合风险（标准差）: {best_portfolio['std']:.4f}%")
            
            if best_portfolio['sharpe_ratio'] > 1:
                analysis.append("✅ Sharpe比率大于1，投资组合表现良好")
            elif best_portfolio['sharpe_ratio'] > 0.5:
                analysis.append("✅ Sharpe比率大于0.5，投资组合表现一般")
            else:
                analysis.append("⚠️ Sharpe比率较低，投资组合表现不佳")
            
            # 准备详细结果
            asset_weights = []
            for i, weight in enumerate(best_portfolio['weights']):
                asset_weights.append({
                    "asset": f"资产{i+1}",
                    "weight": round(weight * 100, 4),
                    "expected_return": round(returns_list[i], 4),
                    "description": f"资产{i+1}: 权重{weight*100:.2f}%, 预期收益率{returns_list[i]:.2f}%"
                })
            
            return {
                "optimized": True,
                "num_assets": num_assets,
                "individual_returns": [round(r, 4) for r in returns_list],
                "risk_free_rate": risk_free_rate,
                "best_portfolio": {
                    "sharpe_ratio": round(best_portfolio['sharpe_ratio'], 4),
                    "expected_return": round(best_portfolio['return'], 4),
                    "risk": round(best_portfolio['std'], 4),
                    "weights": [round(w * 100, 4) for w in best_portfolio['weights']]
                },
                "min_risk_portfolio": {
                    "sharpe_ratio": round(min_risk_portfolio['sharpe_ratio'], 4),
                    "expected_return": round(min_risk_portfolio['return'], 4),
                    "risk": round(min_risk_portfolio['std'], 4)
                },
                "max_return_portfolio": {
                    "sharpe_ratio": round(max_return_portfolio['sharpe_ratio'], 4),
                    "expected_return": round(max_return_portfolio['return'], 4),
                    "risk": round(max_return_portfolio['std'], 4)
                },
                "asset_weights": asset_weights,
                "analysis": analysis,
                "formula": f"Sharpe比率 = (投资组合收益率 - 无风险利率) / 投资组合标准差 = ({best_portfolio['return']:.4f}% - {risk_free_rate}%) / {best_portfolio['std']:.4f}% = {best_portfolio['sharpe_ratio']:.4f}"
            }
        except ValidationError as e:
            logging.warning(f"Sharpe比率优化验证失败: {str(e)}")
            return {
                "error": str(e),
                "optimized": False
            }
        except Exception as e:
            logging.error(f"Sharpe比率优化失败: {str(e)}", exc_info=True)
            raise CalculationError(f"Sharpe比率优化失败: {str(e)}", calculation_type="sharpe_optimization")

    # 11. 赔率-概率双向转换功能
    @staticmethod
    def convert_odds(odds_value: float, from_format: str, to_format: str) -> Dict[str, Any]:
        """
        赔率格式转换
        
        Args:
            odds_value: 赔率值
            from_format: 原始赔率格式 ('american', 'decimal', 'hongkong')
            to_format: 目标赔率格式 ('american', 'decimal', 'hongkong')
            
        Returns:
            包含转换结果和隐含概率的字典
        """
        try:
            # 将输入赔率转换为欧洲赔率（中间格式）
            decimal_odds = 0
            
            if from_format == 'american':
                if odds_value > 0:
                    decimal_odds = 1 + (odds_value / 100)
                elif odds_value < 0:
                    decimal_odds = 1 + (100 / abs(odds_value))
                else:
                    return {"error": "美国赔率不能为0"}
            elif from_format == 'decimal':
                if odds_value <= 1:
                    return {"error": "欧洲赔率必须大于1"}
                decimal_odds = odds_value
            elif from_format == 'hongkong':
                if odds_value < 0:
                    return {"error": "香港赔率不能为负"}
                decimal_odds = odds_value + 1
            else:
                return {"error": "不支持的原始赔率格式"}
            
            # 将欧洲赔率转换为目标格式
            result = 0
            
            if to_format == 'american':
                if decimal_odds > 2:
                    result = round((decimal_odds - 1) * 100)
                else:
                    result = round(-100 / (decimal_odds - 1))
            elif to_format == 'decimal':
                result = decimal_odds
            elif to_format == 'hongkong':
                result = decimal_odds - 1
            else:
                return {"error": "不支持的目标赔率格式"}
            
            # 计算隐含概率
            implied_probability = (1 / decimal_odds) * 100
            
            # 计算所有格式的赔率
            all_odds = {
                "american": round((decimal_odds - 1) * 100) if decimal_odds > 2 else round(-100 / (decimal_odds - 1)),
                "decimal": round(decimal_odds, 4),
                "hongkong": round(decimal_odds - 1, 4)
            }
            
            return {
                "original_odds": odds_value,
                "original_format": from_format,
                "converted_odds": round(result, 4),
                "converted_format": to_format,
                "implied_probability": round(implied_probability, 4),
                "decimal_odds": round(decimal_odds, 4),
                "all_odds": all_odds,
                "formula": f"{from_format}到{to_format}的转换: {odds_value} → {round(result, 4)}"
            }
        except Exception as e:
            logging.error(f"赔率转换失败: {str(e)}")
            return {"error": str(e)}
    
    @staticmethod
    def calculate_aggressive_hedge(total_capital: float, odds_list: List[float], target_profit: float = 0) -> Dict[str, Any]:
        """
        计算激进对冲策略的注码分配（同时投注模式）
        
        Args:
            total_capital: 总本金
            odds_list: 各单的赔率列表（最多10单）
            target_profit: 目标利润
            
        Returns:
            包含注码分配、累计亏损等信息的字典
        """
        try:
            # 验证输入
            if total_capital <= 0:
                raise ValidationError("总本金必须大于0")
            
            if len(odds_list) == 0 or len(odds_list) > 10:
                raise ValidationError("赔率列表长度必须在1-10之间")
            
            # 检查每个赔率是否有效
            for odd in odds_list:
                if odd <= 0:
                    raise ValidationError("赔率必须大于0")
            
            # 转换为Decimal类型以提高精度
            total_capital_dec = Decimal(str(total_capital))
            target_profit_dec = Decimal(str(target_profit))
            
            # 过滤有效赔率（大于1）并转换为Decimal
            valid_odds_dec_list = []
            valid_odds_list = []
            for odd in odds_list:
                if odd > 1:
                    valid_odds_dec_list.append(Decimal(str(odd)))
                    valid_odds_list.append(odd)
            
            if len(valid_odds_dec_list) == 0:
                raise ValidationError("所有赔率必须大于1")
            
            # 计算赔率倒数之和
            sum_inv_odds_dec = sum(Decimal('1') / odd for odd in valid_odds_dec_list)
            sum_inv_odds = float(sum_inv_odds_dec)
            is_feasible = sum_inv_odds < 1  # 新增：可行性标志
            
            # 计算需要的总回报
            if is_feasible:
                required_return_dec = target_profit_dec / (Decimal('1') - sum_inv_odds_dec)
            else:
                # 不可行时，至少保证本金不亏损的目标回报
                required_return_dec = target_profit_dec + total_capital_dec
            
            # 计算初始注码
            stakes_dec = [required_return_dec / odd for odd in valid_odds_dec_list]
            total_investment_dec = sum(stakes_dec)
            
            # 如果总注码超过总本金，则按比例缩减
            scaling_factor_dec = Decimal('1')
            if total_investment_dec > total_capital_dec:
                scaling_factor_dec = total_capital_dec / total_investment_dec
                stakes_dec = [stake * scaling_factor_dec for stake in stakes_dec]
                total_investment_dec = sum(stakes_dec)
                required_return_dec = max(stake * odd for stake, odd in zip(stakes_dec, valid_odds_dec_list))
            
            # 转换为float并保留两位小数
            stakes = [float(stake.quantize(Decimal('0.00'))) for stake in stakes_dec]
            total_investment = float(total_investment_dec.quantize(Decimal('0.00')))
            required_return = float(required_return_dec.quantize(Decimal('0.00')))
            
            # 计算其他指标
            success_amount = [float((stake * odd).quantize(Decimal('0.00'))) for stake, odd in zip(stakes_dec, valid_odds_dec_list)]
            implied_prob = [float(((Decimal('1') / odd) * Decimal('100')).quantize(Decimal('0.00'))) for odd in valid_odds_dec_list]
            total_implied_prob = sum(implied_prob)
            max_drawdown = total_investment  # 同时投注的最大亏损是总投资金额
            
            # 新增：计算预计利润/亏损
            expected_profit = 0
            if is_feasible:
                expected_profit = float((Decimal(str(success_amount[0])) - total_investment_dec).quantize(Decimal('0.00')))  # 可行时利润一致
            else:
                max_success = max(success_amount)
                expected_profit = float((Decimal(str(max_success)) - total_investment_dec).quantize(Decimal('0.00')))  # 不可行时取最大盈利计算
            
            # 生成结果（始终返回valid=True，通过is_feasible标识可行性）
            result = {
                "valid": True,
                "feasible": is_feasible,  # 新增：标识赔率组合是否可行
                "total_capital": total_capital,
                "target_profit": target_profit,
                "odds_list": valid_odds_list,
                "stakes": stakes,
                "total_invested": [total_investment] * len(valid_odds_list),  # 所有单的总投资相同
                "total_loss": [total_investment] * len(valid_odds_list),  # 所有单的总亏损相同
                "success_amount": success_amount,
                "implied_prob": implied_prob,
                "max_drawdown": max_drawdown,
                "total_implied_prob": round(total_implied_prob, 2),
                "expected_profit": expected_profit,  # 新增：预计利润/亏损
                "sum_inv_odds": round(sum_inv_odds, 4),  # 新增：赔率倒数之和
                "message": "激进对冲策略计算完成" if is_feasible else "赔率组合不可行，即使赢一单也无法完美覆盖所有亏损"
            }
            
            return result
        except ValidationError as e:
            logging.warning(f"激进对冲计算验证失败: {str(e)}")
            return {"error": str(e), "valid": False}
        except Exception as e:
            logging.error(f"激进对冲计算失败: {str(e)}", exc_info=True)
            raise CalculationError(f"激进对冲计算失败: {str(e)}", calculation_type="aggressive_hedge")

    @staticmethod
    def probability_to_odds(probability: float, odds_format: str = 'decimal') -> Dict[str, Any]:
        """
        将概率转换为赔率
        
        Args:
            probability: 概率值（百分比）
            odds_format: 目标赔率格式 ('american', 'decimal', 'hongkong')
            
        Returns:
            包含转换结果的字典
        """
        try:
            # 输入验证
            if probability <= 0 or probability >= 100:
                raise ValidationError("概率必须在0-100%之间（不包括0和100）")
            
            # 转换为小数概率
            prob_decimal = probability / 100
            
            # 计算欧洲赔率
            decimal_odds = 1 / prob_decimal
            
            # 转换为目标格式
            result = 0
            
            if odds_format == 'american':
                if decimal_odds > 2:
                    result = round((decimal_odds - 1) * 100)
                else:
                    result = round(-100 / (decimal_odds - 1))
            elif odds_format == 'decimal':
                result = decimal_odds
            elif odds_format == 'hongkong':
                result = decimal_odds - 1
            else:
                return {"error": "不支持的赔率格式"}
            
            # 计算所有格式的赔率
            all_odds = {
                "american": round((decimal_odds - 1) * 100) if decimal_odds > 2 else round(-100 / (decimal_odds - 1)),
                "decimal": round(decimal_odds, 4),
                "hongkong": round(decimal_odds - 1, 4)
            }
            
            return {
                "probability": round(probability, 4),
                "odds_format": odds_format,
                "odds": round(result, 4),
                "decimal_odds": round(decimal_odds, 4),
                "all_odds": all_odds,
                "formula": f"概率 {probability}% → 欧洲赔率: 1/{prob_decimal:.4f} = {decimal_odds:.4f}"
            }
        except ValidationError as e:
            logging.warning(f"概率转赔率验证失败: {str(e)}")
            return {"error": str(e)}
        except Exception as e:
            logging.error(f"概率转赔率失败: {str(e)}", exc_info=True)
            raise CalculationError(f"概率转赔率失败: {str(e)}", calculation_type="probability_to_odds")

    # 4. 反推下注金额（保证盈利）
    @staticmethod
    def calculate_reverse_bet(
        odd_a: float, 
        odd_b: float, 
        target_profit: float = 100, 
        fee_rate: float = 0
    ) -> Tuple[Optional[float], Optional[float], float, float]:
        """
        反推下注金额，保证盈利
        
        Args:
            odd_a: A方赔率
            odd_b: B方赔率
            target_profit: 目标盈利
            fee_rate: 抽成比例（百分比）
            
        Returns:
            (bet_a, bet_b, total_cost, actual_profit)
            如果无套利空间，返回(None, None, 0, 0)
        """
        try:
            # 参数验证
            if odd_a <= 0 or odd_b <= 0:
                raise ValidationError("赔率必须大于0")
            if target_profit <= 0:
                raise ValidationError("目标盈利必须大于0")
            if fee_rate < 0 or fee_rate >= 100:
                raise ValidationError("抽成比例必须在0-100之间")
            
            # 计算净赔率
            net_odd_a = odd_a * (1 - fee_rate / 100)
            net_odd_b = odd_b * (1 - fee_rate / 100)
            
            # 计算需要满足的条件
            denominator = (net_odd_a - 1) * (net_odd_b - 1) - 1
            if denominator <= 0:
                return None, None, 0, 0  # 无套利空间
            
            bet_a = target_profit * (net_odd_b) / denominator
            bet_b = target_profit * (net_odd_a) / denominator
            
            # 计算总成本
            total_cost = bet_a + bet_b
            
            # 计算实际收益
            actual_profit_a = bet_a * (net_odd_a - 1) - bet_b
            actual_profit_b = bet_b * (net_odd_b - 1) - bet_a
            
            return round(bet_a, 2), round(bet_b, 2), round(total_cost, 2), round(min(actual_profit_a, actual_profit_b), 2)
        except ValidationError as e:
            logging.warning(f"反推下注验证失败: {str(e)}")
            return None, None, 0, 0
        except ZeroDivisionError as e:
            logging.error(f"反推下注除零错误: {str(e)}")
            return None, None, 0, 0
        except Exception as e:
            logging.error(f"反推下注计算失败: {str(e)}", exc_info=True)
            raise CalculationError(f"反推下注计算失败: {str(e)}", calculation_type="reverse_bet")

    # 5. 盈亏平衡点计算
    @staticmethod
    def calculate_breakeven_point(odds_a: float, odds_b: float) -> Tuple[float, float]:
        """
        计算盈亏平衡点
        
        Args:
            odds_a: A方赔率
            odds_b: B方赔率
            
        Returns:
            (breakeven_a, breakeven_b) 百分比
        """
        try:
            # 参数验证
            if odds_a <= 0 or odds_b <= 0:
                raise ValidationError("赔率必须大于0")
            
            breakeven_a = (1 / odds_a) * 100
            breakeven_b = (1 / odds_b) * 100
            return round(breakeven_a, 2), round(breakeven_b, 2)
        except ValidationError as e:
            logging.warning(f"盈亏平衡点计算验证失败: {str(e)}")
            raise ValidationError(f"盈亏平衡点计算验证失败: {str(e)}")
        except ZeroDivisionError as e:
            logging.error(f"盈亏平衡点计算除零错误: {str(e)}")
            raise CalculationError(f"盈亏平衡点计算除零错误: {str(e)}", calculation_type="breakeven")
        except Exception as e:
            logging.error(f"盈亏平衡点计算失败: {str(e)}", exc_info=True)
            raise CalculationError(f"盈亏平衡点计算失败: {str(e)}", calculation_type="breakeven")

    # 6. 期望值计算（增强版）
    @staticmethod
    def calculate_expected_value(
        odds: float, 
        win_prob: float, 
        stake: float
    ) -> float:
        """
        计算期望值
        
        Args:
            odds: 赔率
            win_prob: 获胜概率（百分比）
            stake: 下注金额
            
        Returns:
            期望值
        """
        try:
            # 参数验证
            if odds <= 0:
                raise ValidationError("赔率必须大于0")
            if win_prob < 0 or win_prob > 100:
                raise ValidationError("获胜概率必须在0-100之间")
            if stake <= 0:
                raise ValidationError("下注金额必须大于0")
            
            p = win_prob / 100
            expected = p * (odds - 1) - (1 - p)
            return stake * expected
        except ValidationError as e:
            logging.warning(f"期望值计算验证失败: {str(e)}")
            raise ValidationError(f"期望值计算验证失败: {str(e)}")
        except ZeroDivisionError as e:
            logging.error(f"期望值计算除零错误: {str(e)}")
            raise CalculationError(f"期望值计算除零错误: {str(e)}", calculation_type="expected_value")
        except Exception as e:
            logging.error(f"期望值计算失败: {str(e)}", exc_info=True)
            raise CalculationError(f"期望值计算失败: {str(e)}", calculation_type="expected_value")
    
    # 6.1 期望值详细计算（新增）
    @staticmethod
    def calculate_expected_value_detailed(
        odds: float,
        win_prob: float,
        stake: float
    ) -> Dict[str, Any]:
        """
        计算期望值（详细版），返回更多信息
        
        Args:
            odds: 赔率
            win_prob: 获胜概率（百分比）
            stake: 下注金额
            
        Returns:
            包含详细信息的字典
        """
        try:
            # 参数验证
            if odds <= 0:
                raise ValidationError("赔率必须大于0")
            if win_prob < 0 or win_prob > 100:
                raise ValidationError("获胜概率必须在0-100之间")
            if stake <= 0:
                raise ValidationError("下注金额必须大于0")
                
            p = win_prob / 100
            q = 1 - p
            
            # 基础计算
            expected = p * (odds - 1) - q
            expected_value = stake * expected
            
            # 计算盈利金额和亏损金额
            profit_amount = stake * (odds - 1)
            loss_amount = stake
            
            # 计算方差和标准差
            variance = p * (profit_amount - expected_value)**2 + q * (-loss_amount - expected_value)**2
            std_dev = math.sqrt(variance) if variance >= 0 else 0
            
            # 计算夏普比率（假设无风险利率为0）
            sharpe_ratio = expected_value / std_dev if std_dev > 0 else 0
            
            # 判断是否为正期望值
            is_positive_ev = expected_value > 0
            
            # 生成建议
            recommendations: List[str] = []
            if is_positive_ev:
                if expected_value > stake * 0.5:
                    recommendations.append("🎯 强正期望值，强烈推荐")
                elif expected_value > stake * 0.1:
                    recommendations.append("👍 正期望值，推荐")
                else:
                    recommendations.append("✅ 轻微正期望值，可考虑")
            else:
                if expected_value < -stake * 0.5:
                    recommendations.append("❌ 强负期望值，强烈不建议")
                elif expected_value < -stake * 0.1:
                    recommendations.append("⚠️ 负期望值，不建议")
                else:
                    recommendations.append("⚖️ 轻微负期望值，谨慎考虑")
            
            return {
                "odds": round(odds, 4),
                "win_prob": round(win_prob, 4),
                "stake": round(stake, 4),
                "expected_value": round(expected_value, 4),
                "expected_percentage": round(expected * 100, 4),
                "profit_amount": round(profit_amount, 4),
                "loss_amount": round(loss_amount, 4),
                "variance": round(variance, 4),
                "std_dev": round(std_dev, 4),
                "sharpe_ratio": round(sharpe_ratio, 4),
                "is_positive_ev": is_positive_ev,
                "recommendations": recommendations,
                "formula": f"EV = ({win_prob}% × {odds-1}) - ({100-win_prob}% × 1) = {expected:.4f}"
            }
        except Exception as e:
            logging.error(f"详细期望值计算失败: {str(e)}")
            return {
                "error": str(e),
                "odds": odds,
                "win_prob": win_prob,
                "stake": stake,
                "expected_value": 0,
                "is_positive_ev": False,
                "recommendations": ["计算失败"]
            }
    
    # 6.2 半凯利/分数凯利计算（新增）
    @staticmethod
    def fractional_kelly_criterion(
        odds: float,
        win_prob: float,
        fraction: float = 0.5
    ) -> Dict[str, Any]:
        """
        计算分数凯利比例（半凯利、四分之一凯利等）
        
        Args:
            odds: 赔率
            win_prob: 获胜概率（百分比）
            fraction: 凯利系数（0.25=四分之一凯利，0.5=半凯利，0.75=四分之三凯利）
            
        Returns:
            包含详细结果的字典
        """
        try:
            # 计算标准凯利比例
            full_kelly = BetCalculator.kelly_criterion(odds, win_prob)
            
            # 计算分数凯利
            fractional_kelly = full_kelly * fraction
            
            # 计算不同分数下的凯利比例
            fractions = {
                "quarter": 0.25,  # 四分之一凯利
                "half": 0.5,      # 半凯利
                "three_quarters": 0.75,  # 四分之三凯利
                "full": 1.0       # 全凯利
            }
            
            kelly_results = {}
            for name, frac in fractions.items():
                kelly_value = full_kelly * frac
                kelly_results[name] = {
                    "fraction": frac,
                    "kelly_percentage": round(kelly_value * 100, 4),
                    "description": f"{frac*100:.0f}%凯利"
                }
            
            # 生成风险分析
            risk_analysis = []
            if full_kelly > 0.5:
                risk_analysis.append("⚠️ 全凯利比例超过50%，风险极高")
                risk_analysis.append("✅ 建议使用半凯利或四分之一凯利降低风险")
            elif full_kelly > 0.25:
                risk_analysis.append("⚠️ 全凯利比例超过25%，风险较高")
                risk_analysis.append("✅ 建议使用半凯利降低风险")
            elif full_kelly > 0.1:
                risk_analysis.append("✅ 全凯利比例适中，风险可控")
            else:
                risk_analysis.append("✅ 全凯利比例较低，风险很小")
            
            # 计算不同分数下的预期收益
            b = odds - 1
            p = win_prob / 100
            q = 1 - p
            
            expected_returns = {}
            for name, frac in fractions.items():
                kelly_value = full_kelly * frac
                expected_growth_rate = p * math.log(1 + b * kelly_value) + q * math.log(1 - kelly_value)
                expected_returns[name] = {
                    "expected_growth": round(expected_growth_rate * 100, 4),
                    "risk_level": "高" if kelly_value > 0.25 else ("中" if kelly_value > 0.1 else "低")
                }
            
            return {
                "full_kelly": round(full_kelly * 100, 4),
                "requested_fraction": fraction,
                "fractional_kelly": round(fractional_kelly * 100, 4),
                "kelly_results": kelly_results,
                "expected_returns": expected_returns,
                "risk_analysis": risk_analysis,
                "formula": f"分数凯利 = 全凯利 × {fraction} = {full_kelly:.4f} × {fraction} = {fractional_kelly:.4f}",
                "recommendation": f"建议使用{fraction*100:.0f}%凯利比例，即全凯利的{fraction*100:.0f}%"
            }
        except Exception as e:
            logging.error(f"分数凯利计算失败: {str(e)}")
            return {
                "error": str(e),
                "full_kelly": 0,
                "fractional_kelly": 0,
                "recommendation": "计算失败"
            }
    
    # 6.3 抽水率（Vigorish）计算（新增）
    @staticmethod
    def calculate_vigorish(odds1: float, odds2: float) -> Dict[str, Any]:
        """
        计算平台抽水率（Vigorish）
        
        Args:
            odds1: 第一个赔率
            odds2: 第二个赔率
            
        Returns:
            包含抽水率详细信息的字典
        """
        try:
            # 检查赔率有效性
            if odds1 <= 0 or odds2 <= 0:
                return {
                    "error": "赔率必须大于0",
                    "vigorish": 0,
                    "market_percent": 0,
                    "true_probabilities": {}
                }
            
            # 计算隐含概率
            implied_prob1 = 1 / odds1
            implied_prob2 = 1 / odds2
            
            # 计算总隐含概率
            total_implied_prob = implied_prob1 + implied_prob2
            
            # 计算抽水率
            vigorish = (total_implied_prob - 1) * 100
            
            # 计算市场百分比
            market_percent = total_implied_prob * 100
            
            # 计算真实概率（扣除抽水后）
            if total_implied_prob > 0:
                true_prob1 = (implied_prob1 / total_implied_prob) * 100
                true_prob2 = (implied_prob2 / total_implied_prob) * 100
            else:
                true_prob1 = 0
                true_prob2 = 0
            
            # 计算公平赔率（无抽水）
            fair_odds1 = 1 / (implied_prob1 / total_implied_prob) if implied_prob1 > 0 else 0
            fair_odds2 = 1 / (implied_prob2 / total_implied_prob) if implied_prob2 > 0 else 0
            
            # 生成分析
            analysis: List[str] = []
            if vigorish > 10:
                analysis.append("⚠️ 抽水率超过10%，平台收费较高")
                analysis.append("🔍 建议比较其他平台")
            elif vigorish > 5:
                analysis.append("⚠️ 抽水率5-10%，平台收费适中")
            elif vigorish > 0:
                analysis.append("✅ 抽水率低于5%，平台收费较低")
            elif vigorish == 0:
                analysis.append("🎯 零抽水，公平市场")
            else:
                analysis.append("❌ 负抽水率，数据异常")
            
            # 计算平台收益
            platform_profit_per_100 = vigorish
            
            return {
                "odds1": round(odds1, 4),
                "odds2": round(odds2, 4),
                "implied_prob1": round(implied_prob1 * 100, 4),
                "implied_prob2": round(implied_prob2 * 100, 4),
                "total_implied_prob": round(total_implied_prob * 100, 4),
                "vigorish": round(vigorish, 4),
                "market_percent": round(market_percent, 4),
                "true_prob1": round(true_prob1, 4),
                "true_prob2": round(true_prob2, 4),
                "fair_odds1": round(fair_odds1, 4),
                "fair_odds2": round(fair_odds2, 4),
                "platform_profit_per_100": round(platform_profit_per_100, 4),
                "analysis": analysis,
                "formula": f"抽水率 = (1/{odds1} + 1/{odds2} - 1) × 100 = {vigorish:.4f}%"
            }
        except Exception as e:
            logging.error(f"抽水率计算失败: {str(e)}")
            return {
                "error": str(e),
                "vigorish": 0,
                "market_percent": 0,
                "true_probabilities": {}
            }
    
    # 6.4 三方/多方套利计算（新增）
    @staticmethod
    def calculate_multiway_arbitrage(
        odds_list: List[float],
        stake_total: float,
        fee_rate: float = 0
    ) -> Dict[str, Any]:
        """
        计算三方或多方套利
        
        Args:
            odds_list: 赔率列表（至少3个赔率）
            stake_total: 总资金
            fee_rate: 抽成比例（百分比）
            
        Returns:
            包含多方套利详细结果的字典
        """
        try:
            if len(odds_list) < 3:
                return {
                    "error": "至少需要3个赔率进行多方套利计算",
                    "is_arbitrage": False
                }
            
            # 计算净赔率
            net_odds = [odd * (1 - fee_rate / 100) for odd in odds_list]
            
            # 检查赔率有效性
            for i, odd in enumerate(net_odds):
                if odd <= 0:
                    return {
                        "error": f"第{i+1}个赔率无效（净赔率≤0）",
                        "is_arbitrage": False
                    }
            
            # 计算总隐含概率
            total_implied_prob = sum(1 / odd for odd in net_odds)
            
            # 判断是否有套利机会
            is_arbitrage = total_implied_prob < 1
            
            if is_arbitrage:
                # 计算各方向最优投注比例
                bet_ratios = [(1 / odd) / total_implied_prob for odd in net_odds]
                
                # 计算各方向投注金额
                bet_amounts = [stake_total * ratio for ratio in bet_ratios]
                
                # 计算净利润率
                profit_percent = (1 / total_implied_prob - 1) * 100
                
                # 计算各方向回报
                returns = [amount * odd for amount, odd in zip(bet_amounts, net_odds)]
                
                # 计算总回报
                total_return = sum(returns)
                
                # 计算净利润
                net_profit = total_return - stake_total
                
                # 生成分析
                analysis: List[str] = []
                analysis.append(f"🎯 发现{len(odds_list)}方套利机会")
                analysis.append(f"💰 净利润率: {profit_percent:.4f}%")
                analysis.append(f"📊 总投资比例: {total_implied_prob*100:.4f}%")
                
                if profit_percent > 5:
                    analysis.append("💎 高利润套利机会")
                elif profit_percent > 2:
                    analysis.append("👍 中等利润套利机会")
                else:
                    analysis.append("✅ 低利润套利机会")
                
                # 准备详细结果
                bet_details = []
                for i, (odd, net_odd, ratio, amount, return_amt) in enumerate(zip(
                    odds_list, net_odds, bet_ratios, bet_amounts, returns
                )):
                    bet_details.append({
                        "position": i + 1,
                        "original_odds": round(odd, 4),
                        "net_odds": round(net_odd, 4),
                        "bet_ratio": round(ratio * 100, 4),
                        "bet_amount": round(amount, 4),
                        "potential_return": round(return_amt, 4)
                    })
                
                return {
                    "is_arbitrage": True,
                    "total_implied_prob": round(total_implied_prob * 100, 4),
                    "profit_percent": round(profit_percent, 4),
                    "net_profit": round(net_profit, 4),
                    "total_return": round(total_return, 4),
                    "bet_details": bet_details,
                    "analysis": analysis,
                    "formula": f"总隐含概率 = Σ(1/赔率) = {total_implied_prob:.4f}"
                }
            else:
                return {
                    "is_arbitrage": False,
                    "total_implied_prob": round(total_implied_prob * 100, 4),
                    "profit_percent": 0,
                    "message": f"总投资比例{total_implied_prob*100:.4f}% ≥ 100%，无套利空间",
                    "analysis": ["❌ 无套利机会", f"总投资比例: {total_implied_prob*100:.4f}%"]
                }
                
        except Exception as e:
            logging.error(f"多方套利计算失败: {str(e)}")
            return {
                "error": str(e),
                "is_arbitrage": False,
                "message": "计算失败"
            }

    # 6.5 多场次组合投注（parlay）计算（新增）
    @staticmethod
    def calculate_parlay(
        odds_list: List[float],
        win_prob_list: List[float],
        bet_amount: float,
        fee_rate: float = 0
    ) -> Dict[str, Any]:
        """
        计算多场次组合投注（parlay）
        
        Args:
            odds_list: 赔率列表（至少2个赔率）
            win_prob_list: 每场比赛的获胜概率列表（百分比）
            bet_amount: 投注金额
            fee_rate: 抽成比例（百分比）
            
        Returns:
            包含组合投注详细结果的字典
        """
        try:
            if len(odds_list) < 2:
                return {
                    "error": "组合投注至少需要2个场次",
                    "is_parlay": False
                }
            
            if len(odds_list) != len(win_prob_list):
                return {
                    "error": "赔率列表和胜率列表长度必须一致",
                    "is_parlay": False
                }
            
            # 验证输入
            if bet_amount <= 0:
                return {
                    "error": "投注金额必须大于0",
                    "is_parlay": False
                }
            
            # 计算净赔率
            net_odds = [odd * (1 - fee_rate / 100) for odd in odds_list]
            
            # 检查赔率有效性
            for i, odd in enumerate(net_odds):
                if odd <= 1:  # 组合投注中，赔率必须大于1
                    return {
                        "error": f"第{i+1}个赔率必须大于1",
                        "is_parlay": False
                    }
            
            # 计算组合赔率（赔率相乘）
            combined_odds = 1
            for odd in net_odds:
                combined_odds *= odd
            
            # 计算组合胜率（胜率相乘）
            combined_win_prob = 1
            for prob in win_prob_list:
                combined_win_prob *= (prob / 100)
            combined_win_prob *= 100  # 转换为百分比
            
            # 计算潜在收益
            potential_win = bet_amount * (combined_odds - 1)
            total_return = bet_amount * combined_odds
            
            # 计算期望值
            expected_value = (combined_win_prob / 100) * potential_win - ((100 - combined_win_prob) / 100) * bet_amount
            
            # 计算凯利比例
            kelly_ratio = BetCalculator.kelly_criterion(combined_odds, combined_win_prob)
            optimal_bet = bet_amount * kelly_ratio
            
            # 计算风险指标
            risk_level = "低" if len(odds_list) <= 2 else "中" if len(odds_list) <= 4 else "高"
            
            # 生成分析
            analysis: List[str] = []
            analysis.append(f"🎯 {len(odds_list)}场组合投注")
            analysis.append(f"💰 组合赔率: {combined_odds:.4f}")
            analysis.append(f"📊 组合胜率: {combined_win_prob:.4f}%")
            analysis.append(f"💸 潜在收益: {potential_win:.2f}元")
            analysis.append(f"🎲 风险等级: {risk_level}")
            
            if combined_win_prob < 10:
                analysis.append("⚠️ 组合胜率较低，风险较高")
            elif combined_win_prob > 50:
                analysis.append("✅ 组合胜率较高，机会较好")
            
            if combined_odds > 10:
                analysis.append("💎 高赔率组合，潜在回报丰厚")
            
            if expected_value > 0:
                analysis.append("✅ 正期望值，推荐投注")
            else:
                analysis.append("❌ 负期望值，不建议投注")
            
            # 准备详细结果
            parlay_details = []
            for i, (odd, net_odd, prob) in enumerate(zip(
                odds_list, net_odds, win_prob_list
            )):
                parlay_details.append({
                    "position": i + 1,
                    "original_odds": round(odd, 4),
                    "net_odds": round(net_odd, 4),
                    "win_probability": round(prob, 4),
                    "description": f"第{i+1}场: 赔率{odd:.4f}, 胜率{prob:.4f}%"
                })
            
            return {
                "is_parlay": True,
                "num_events": len(odds_list),
                "individual_odds": [round(o, 4) for o in odds_list],
                "individual_win_probs": [round(p, 4) for p in win_prob_list],
                "combined_odds": round(combined_odds, 4),
                "combined_win_prob": round(combined_win_prob, 4),
                "bet_amount": round(bet_amount, 4),
                "fee_rate": fee_rate,
                "potential_win": round(potential_win, 4),
                "total_return": round(total_return, 4),
                "expected_value": round(expected_value, 4),
                "kelly_ratio": round(kelly_ratio, 4),
                "optimal_bet": round(optimal_bet, 4),
                "risk_level": risk_level,
                "analysis": analysis,
                "parlay_details": parlay_details,
                "formula": f"组合赔率 = {' × '.join([f'{o:.2f}' for o in odds_list])} = {combined_odds:.4f}"
            }
        
        except Exception as e:
            logging.error(f"组合投注计算失败: {str(e)}")
            return {
                "error": str(e),
                "is_parlay": False,
                "message": "计算失败"
            }

    # 7. 数据统计和量化分析
    @staticmethod
    def analyze_history(history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        分析历史记录，生成统计报告
        
        Args:
            history: 历史记录列表
            
        Returns:
            统计报告字典
        """
        if not history:
            return {
                "total_records": 0,
                "message": "暂无历史记录"
            }
        
        try:
            # 按类型统计
            type_counts = {}
            total_profit = 0
            total_investment = 0
            successful_trades = 0
            
            for record in history:
                record_type = record.get('type', '未知')
                type_counts[record_type] = type_counts.get(record_type, 0) + 1
                
                if record_type == '套利':
                    profit_rate = record.get('profit_rate', 0)
                    total = record.get('total', 0)
                    if profit_rate > 0:
                        total_profit += total * profit_rate / 100
                        total_investment += total
                        successful_trades += 1
                elif record_type == '凯利':
                    expected_value = record.get('expected_value', 0)
                    total = record.get('total', 0)
                    if expected_value > 0:
                        total_profit += expected_value
                        total_investment += record.get('bet_amount', 0)
                        successful_trades += 1
            
            # 计算统计指标
            total_records = len(history)
            success_rate = (successful_trades / total_records * 100) if total_records > 0 else 0
            avg_profit_rate = (total_profit / total_investment * 100) if total_investment > 0 else 0
            
            # 生成报警信息
            alerts: List[str] = []
            if success_rate < 50:
                alerts.append(f"⚠️ 成功率较低: {success_rate:.1f}%")
            if avg_profit_rate < 5:
                alerts.append(f"⚠️ 平均利润率较低: {avg_profit_rate:.1f}%")
            if total_records > 50 and successful_trades < 10:
                alerts.append("⚠️ 交易次数较多但成功次数较少，建议调整策略")
            
            return {
                "total_records": total_records,
                "type_counts": type_counts,
                "successful_trades": successful_trades,
                "success_rate": round(success_rate, 2),
                "total_profit": round(total_profit, 2),
                "total_investment": round(total_investment, 2),
                "avg_profit_rate": round(avg_profit_rate, 2),
                "alerts": alerts,
                "analysis_date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        except Exception as e:
            logging.error(f"历史记录分析失败: {str(e)}")
            return {
                "total_records": len(history),
                "error": str(e)
            }

    # 8. 导出为Excel格式的数据
    @staticmethod
    def prepare_excel_data(history: List[Dict[str, Any]]) -> List[List[Union[str, int, float]]]:
        """
        准备Excel导出数据
        
        Args:
            history: 历史记录列表
            
        Returns:
            Excel数据行列表
        """
        excel_data: List[List[Union[str, int, float]]] = []
        
        # 添加标题行
        excel_data.append([
            "序号", "类型", "时间", "总资金", "赔率A", "赔率B", 
            "抽成比例", "押注A", "押注B", "净利润率", "期望值", "备注"
        ])
        
        for i, record in enumerate(history):
            row: List[Union[str, int, float]] = [
                i + 1,
                str(record.get('type', '未知')),
                str(record.get('timestamp', '未知')),
                float(record.get('total', 0)),
                float(record.get('odd_a', record.get('odds', 0))),
                float(record.get('odd_b', 0)),
                float(record.get('fee_rate', 0)),
                float(record.get('bet_a', 0)),
                float(record.get('bet_b', 0)),
                float(record.get('profit_rate', 0)),
                float(record.get('expected_value', 0)),
                str(record.get('recommendation', ''))
            ]
            excel_data.append(row)
        
        return excel_data

    # 9. 随机功能方法（新增）
    @staticmethod
    def roll_dice(sides: int = 6) -> Tuple[int, str]:
        """
        掷骰子
        
        Args:
            sides: 骰子面数（默认6面）
            
        Returns:
            (点数, 描述)
        """
        result = random.randint(1, sides)
        description = f"掷出了 {result} 点"
        if result == 1:
            description += "（运气不佳）"
        elif result == sides:
            description += f"（最大点数，运气不错！）"
        elif result > sides // 2:
            description += f"（高于平均）"
        else:
            description += f"（低于平均）"
        return result, description

    @staticmethod
    def flip_coin() -> Tuple[str, str]:
        """
        抛硬币
        
        Returns:
            (结果, 描述) - 结果: '正面' 或 '反面'
        """
        result = random.choice(['正面', '反面'])
        description = f"抛出了 {result}"
        if result == '正面':
            description += "（通常代表好运）"
        else:
            description += "（通常代表需要谨慎）"
        return result, description

    @staticmethod
    def draw_card() -> Tuple[str, str]:
        """
        抽卡牌
        
        Returns:
            (牌面, 描述)
        """
        suits = ['♠', '♥', '♦', '♣']
        ranks = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K']
        suit = random.choice(suits)
        rank = random.choice(ranks)
        card = f"{rank}{suit}"
        
        # 根据牌面给出不同描述
        if rank == 'A':
            description = f"抽到了 {card}（王牌，运气极佳！）"
        elif rank in ['J', 'Q', 'K']:
            description = f"抽到了 {card}（花牌，运气不错）"
        elif suit in ['♥', '♦']:
            description = f"抽到了 {card}（红牌，积极信号）"
        else:
            description = f"抽到了 {card}（黑牌，需要谨慎）"
        return card, description

    @staticmethod
    def random_number(min_val: float = 0, max_val: float = 100) -> Tuple[float, str]:
        """
        生成随机数
        
        Args:
            min_val: 最小值
            max_val: 最大值
            
        Returns:
            (随机数, 描述)
        """
        result = random.uniform(min_val, max_val)
        description = f"随机数: {result:.2f}（范围 {min_val:.2f} - {max_val:.2f}）"
        
        # 根据位置给出描述
        range_size = max_val - min_val
        position = (result - min_val) / range_size if range_size > 0 else 0.5
        
        if position < 0.2:
            description += "（较低范围）"
        elif position < 0.4:
            description += "（中低范围）"
        elif position < 0.6:
            description += "（中间范围）"
        elif position < 0.8:
            description += "（中高范围）"
        else:
            description += "（较高范围）"
        
        return round(result, 2), description

    @staticmethod
    def adjust_confidence_with_random(
        current_confidence: float,
        target_side: str = 'high',
        random_result: str = 'favorable'
    ) -> Tuple[float, str]:
        """
        根据随机结果调整信心值
        
        Args:
            current_confidence: 当前信心值（百分比）
            target_side: 目标方 - 'high'（高赔率方）或 'low'（低赔率方）
            random_result: 随机结果 - 'favorable'（有利）、'unfavorable'（不利）或 'neutral'（中性）
            
        Returns:
            (调整后的信心值, 调整描述)
        """
        # 基础调整幅度
        adjustments = {
            'favorable': 10.0,  # 有利结果增加10%
            'neutral': 0.0,     # 中性结果不变
            'unfavorable': -5.0  # 不利结果减少5%
        }
        
        adjustment = adjustments.get(random_result, 0.0)
        
        # 如果目标是高赔率方，调整幅度加倍（因为高赔率方风险更高）
        if target_side == 'high':
            adjustment *= 1.5
        
        new_confidence = current_confidence + adjustment
        
        # 确保信心值在合理范围内（0-100%）
        new_confidence = max(0, min(100, new_confidence))
        
        # 生成描述
        if adjustment > 0:
            description = f"随机结果有利，{target_side}赔率方信心增加 {abs(adjustment):.1f}%"
        elif adjustment < 0:
            description = f"随机结果不利，{target_side}赔率方信心减少 {abs(adjustment):.1f}%"
        else:
            description = f"随机结果中性，信心值保持不变"
        
        description += f"，新信心值: {new_confidence:.1f}%"
        
        return round(new_confidence, 1), description

    @staticmethod
    def calculate_stop_loss_take_profit(
        bet_amount: float,
        odds: float,
        stop_loss_percent: float = 5,
        take_profit_percent: float = 10,
        is_two_way: bool = False
    ) -> Dict[str, Any]:
        """
        计算止损/止盈点
        
        Args:
            bet_amount: 投注金额
            odds: 赔率
            stop_loss_percent: 止损百分比（默认5%）
            take_profit_percent: 止盈百分比（默认10%）
            is_two_way: 是否为双向投注（默认False）
            
        Returns:
            包含止损/止盈详细信息的字典
        """
        try:
            # 验证输入
            if bet_amount <= 0:
                return {"error": "投注金额必须大于0"}
            if odds <= 0:
                return {"error": "赔率必须大于0"}
            if stop_loss_percent < 0:
                return {"error": "止损百分比不能为负"}
            if take_profit_percent < 0:
                return {"error": "止盈百分比不能为负"}
            
            # 计算潜在利润和风险
            potential_profit = bet_amount * (odds - 1)
            potential_loss = bet_amount
            
            # 计算止损金额和止盈金额
            stop_loss_amount = bet_amount * (stop_loss_percent / 100)
            take_profit_amount = bet_amount * (take_profit_percent / 100)
            
            # 计算止损点和止盈点
            if is_two_way:
                # 双向投注情况
                # 对于双向投注，止损/止盈基于总投资
                total_investment = bet_amount * 2
                stop_loss_amount_total = total_investment * (stop_loss_percent / 100)
                take_profit_amount_total = total_investment * (take_profit_percent / 100)
                
                # 双向投注的止损和止盈
                stop_loss = {
                    "amount": round(stop_loss_amount_total, 4),
                    "percentage": stop_loss_percent,
                    "description": f"总投资{total_investment:.2f}元的{stop_loss_percent}%止损"
                }
                
                take_profit = {
                    "amount": round(take_profit_amount_total, 4),
                    "percentage": take_profit_percent,
                    "description": f"总投资{total_investment:.2f}元的{take_profit_percent}%止盈"
                }
            else:
                # 单向投注情况
                stop_loss = {
                    "amount": round(stop_loss_amount, 4),
                    "percentage": stop_loss_percent,
                    "description": f"投注{bet_amount:.2f}元的{stop_loss_percent}%止损"
                }
                
                take_profit = {
                    "amount": round(take_profit_amount, 4),
                    "percentage": take_profit_percent,
                    "description": f"投注{bet_amount:.2f}元的{take_profit_percent}%止盈"
                }
            
            # 计算实际盈亏平衡点
            breakeven_point = bet_amount * odds  # 需要达到这个金额才能保本
            
            # 计算止损和止盈的触发点
            stop_loss_trigger = bet_amount - stop_loss_amount
            take_profit_trigger = bet_amount + take_profit_amount
            
            # 生成建议
            recommendations: List[str] = []
            if stop_loss_percent > 50:
                recommendations.append("⚠️ 止损比例过高，可能导致过早平仓")
            elif stop_loss_percent < 2:
                recommendations.append("⚠️ 止损比例过低，风险较大")
            else:
                recommendations.append("✅ 止损比例合理")
            
            if take_profit_percent < 5:
                recommendations.append("⚠️ 止盈比例过低，可能错过盈利机会")
            elif take_profit_percent > 50:
                recommendations.append("⚠️ 止盈比例过高，可能难以达到")
            else:
                recommendations.append("✅ 止盈比例合理")
            
            return {
                "bet_amount": round(bet_amount, 4),
                "odds": round(odds, 4),
                "is_two_way": is_two_way,
                "potential_profit": round(potential_profit, 4),
                "potential_loss": round(potential_loss, 4),
                "breakeven_point": round(breakeven_point, 4),
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "stop_loss_trigger": round(stop_loss_trigger, 4),
                "take_profit_trigger": round(take_profit_trigger, 4),
                "recommendations": recommendations,
                "analysis": "止损/止盈设置有助于控制风险，保护资金安全"
            }
            
        except Exception as e:
            logging.error(f"止损/止盈计算失败: {str(e)}")
            return {"error": str(e)}
    
            # 创建图表
            fig, ax = plt.subplots(figsize=(14, 7))
            
            # 定义颜色列表
            colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
            
            # 绘制每条曲线
            for i, result in enumerate(simulation_results):
                if "error" in result:
                    logging.warning(f"跳过有错误的模拟结果: {result['error']}")
                    continue
                
                fund_curve = result.get("fund_curve", [])
                if not fund_curve:
                    logging.warning(f"跳过空资金曲线")
                    continue
                
                bet_strategy = result.get("bet_strategy", "")
                strategy_name = {
                    'fixed': '固定金额',
                    'kelly': '凯利公式',
                    'fractional_kelly': '分数凯利'
                }.get(bet_strategy, bet_strategy)
                
                if bet_strategy == 'fractional_kelly':
                    kelly_fraction = result.get("simulation_details", {}).get("kelly_fraction", 0)
                    strategy_name += f" ({kelly_fraction:.2f}x)"
                
                color = colors[i % len(colors)]
                ax.plot(fund_curve, linewidth=2, color=color, label=strategy_name)
            
            # 添加标题和标签
            ax.set_title('多种投注策略资金曲线对比', fontsize=14, fontweight='bold')
            ax.set_xlabel('投注次数', fontsize=12)
            ax.set_ylabel('资金金额', fontsize=12)
            
            # 添加网格
            ax.grid(True, alpha=0.3)
            
            # 添加图例
            ax.legend(loc='upper left', fontsize=10)
            
            # 调整布局
            plt.tight_layout()
            
            # 保存图表
            if save_path:
                plt.savefig(save_path, dpi=300, bbox_inches='tight')
                logging.info(f"策略对比图表已保存至: {save_path}")
            
            # 显示图表
            if show:
                plt.show()
                return None
            else:
                return fig
                
        except Exception as e:
            logging.error(f"绘制多策略对比失败: {str(e)}")
            return None

    @staticmethod
    def get_luck_assessment() -> Tuple[str, str, float]:
        """
        综合运气评估
        
        Returns:
            (运气等级, 描述, 运气分数)
        """
        # 进行多次随机测试
        dice_roll, _ = BetCalculator.roll_dice(6)
        coin_result, _ = BetCalculator.flip_coin()
        random_num, _ = BetCalculator.random_number(0, 100)
        
        # 计算运气分数（0-100）
        dice_score = (dice_roll - 1) / 5 * 25  # 骰子点数转换为0-25分
        coin_score = 25 if coin_result == '正面' else 15  # 正面25分，反面15分
        random_score = random_num  # 随机数直接作为分数
        
        luck_score = (dice_score + coin_score + random_score) / 3
        
        # 确定运气等级
        if luck_score >= 80:
            luck_level = "极佳"
            description = "运气非常好，适合高风险高回报的投注"
        elif luck_score >= 60:
            luck_level = "良好"
            description = "运气不错，可以考虑适度增加投注"
        elif luck_score >= 40:
            luck_level = "一般"
            description = "运气普通，建议保持当前策略"
        elif luck_score >= 20:
            luck_level = "较差"
            description = "运气不佳，建议谨慎投注或观望"
        else:
            luck_level = "极差"
            description = "运气非常差，强烈建议避免高风险投注"
        
        return luck_level, description, round(luck_score, 2)

    # 11. 止损/止盈金额计算（新增）
    @staticmethod
    def calculate_stop_loss_take_profit(
        capital: float,
        risk_tolerance_percent: float,
        odds: float,
        target_profit_percent: Optional[float] = None,
        win_prob: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        计算止损和止盈金额
        
        Args:
            capital: 本金
            risk_tolerance_percent: 风险容忍度（百分比，如5%表示单次最大亏损5%本金）
            odds: 赔率
            target_profit_percent: 目标盈利百分比（可选，如10%表示目标盈利10%本金）
            win_prob: 获胜概率（百分比，可选，用于计算期望值）
            
        Returns:
            包含止损止盈详细信息的字典
        """
        try:
            # 计算止损金额（基于风险容忍度）
            max_loss_amount = capital * (risk_tolerance_percent / 100)
            
            # 计算止损点对应的投注金额
            # 如果赔率>1，亏损金额 = 投注金额
            # 所以：投注金额 = 最大亏损金额
            stop_loss_stake = max_loss_amount
            
            # 计算止损点的潜在损失
            stop_loss_amount = stop_loss_stake
            
            # 计算止损点的潜在回报
            stop_loss_potential_return = stop_loss_stake * (odds - 1) if odds > 1 else 0
            
            # 计算止损风险收益比
            stop_loss_risk_reward = stop_loss_potential_return / stop_loss_amount if stop_loss_amount > 0 else 0
            
            # 计算止盈（如果提供了目标盈利百分比）
            take_profit_info = {}
            if target_profit_percent is not None:
                target_profit_amount = capital * (target_profit_percent / 100)
                
                # 计算达到目标盈利所需的投注金额
                # 盈利 = 投注金额 × (赔率 - 1)
                # 所以：投注金额 = 目标盈利 / (赔率 - 1)
                if odds > 1:
                    take_profit_stake = target_profit_amount / (odds - 1)
                    take_profit_amount = take_profit_stake
                    take_profit_potential_return = take_profit_stake * (odds - 1)
                    take_profit_risk_reward = take_profit_potential_return / take_profit_amount if take_profit_amount > 0 else 0
                    
                    take_profit_info = {
                        "target_profit_percent": round(target_profit_percent, 4),
                        "target_profit_amount": round(target_profit_amount, 4),
                        "take_profit_stake": round(take_profit_stake, 4),
                        "take_profit_amount": round(take_profit_amount, 4),
                        "take_profit_potential_return": round(take_profit_potential_return, 4),
                        "take_profit_risk_reward": round(take_profit_risk_reward, 4),
                        "formula": f"止盈投注金额 = 目标盈利 / (赔率 - 1) = {target_profit_amount:.4f} / ({odds:.4f} - 1)"
                    }
            
            # 计算期望值（如果提供了获胜概率）
            expected_value_info = {}
            if win_prob is not None:
                p = win_prob / 100
                expected = p * (odds - 1) - (1 - p)
                expected_value = stop_loss_stake * expected
                
                expected_value_info = {
                    "win_prob": round(win_prob, 4),
                    "expected_value": round(expected_value, 4),
                    "expected_percentage": round(expected * 100, 4),
                    "is_positive_ev": expected_value > 0
                }
            
            # 生成风险分析
            risk_analysis: List[str] = []
            if stop_loss_stake > capital * 0.5:
                risk_analysis.append("⚠️ 止损投注金额超过本金的50%，风险极高")
            elif stop_loss_stake > capital * 0.25:
                risk_analysis.append("⚠️ 止损投注金额超过本金的25%，风险较高")
            elif stop_loss_stake > capital * 0.1:
                risk_analysis.append("✅ 止损投注金额适中，风险可控")
            else:
                risk_analysis.append("✅ 止损投注金额较低，风险很小")
            
            if stop_loss_risk_reward < 1:
                risk_analysis.append("⚠️ 止损风险收益比小于1:1，不理想")
            elif stop_loss_risk_reward < 2:
                risk_analysis.append("✅ 止损风险收益比1-2:1，一般")
            else:
                risk_analysis.append("🎯 止损风险收益比大于2:1，良好")
            
            if target_profit_percent is not None and 'take_profit_risk_reward' in take_profit_info:
                if take_profit_info['take_profit_risk_reward'] > 3:
                    risk_analysis.append("🎯 止盈风险收益比大于3:1，优秀")
            
            # 生成建议
            recommendations: List[str] = []
            recommendations.append(f"基于{risk_tolerance_percent}%风险容忍度，单次最大亏损: ¥{max_loss_amount:.2f}")
            recommendations.append(f"止损投注金额: ¥{stop_loss_stake:.2f}")
            
            if target_profit_percent is not None:
                recommendations.append(f"目标盈利{target_profit_percent}%对应的投注金额: ¥{take_profit_info.get('take_profit_stake', 0):.2f}")
            
            if win_prob is not None and expected_value_info.get('is_positive_ev', False):
                recommendations.append(f"期望值为正(¥{expected_value_info.get('expected_value', 0):.2f})，建议投注")
            elif win_prob is not None and not expected_value_info.get('is_positive_ev', True):
                recommendations.append(f"期望值为负(¥{expected_value_info.get('expected_value', 0):.2f})，不建议投注")
            
            return {
                "capital": round(capital, 4),
                "risk_tolerance_percent": round(risk_tolerance_percent, 4),
                "odds": round(odds, 4),
                "max_loss_amount": round(max_loss_amount, 4),
                "stop_loss_stake": round(stop_loss_stake, 4),
                "stop_loss_amount": round(stop_loss_amount, 4),
                "stop_loss_potential_return": round(stop_loss_potential_return, 4),
                "stop_loss_risk_reward": round(stop_loss_risk_reward, 4),
                "take_profit_info": take_profit_info,
                "expected_value_info": expected_value_info,
                "risk_analysis": risk_analysis,
                "recommendations": recommendations,
                "formula": f"止损投注金额 = 本金 × 风险容忍度 = {capital:.4f} × {risk_tolerance_percent/100:.4f}"
            }
        except Exception as e:
            logging.error(f"止损止盈计算失败: {str(e)}")
            return {
                "error": str(e),
                "capital": capital,
                "risk_tolerance_percent": risk_tolerance_percent,
                "odds": odds,
                "message": "计算失败"
            }
    
    # 12. 赔率↔概率双向转换（新增）
    @staticmethod
    def odds_probability_conversion(
        odds: Optional[float] = None,
        probability: Optional[float] = None,
        odds_format: str = "european",
        vigorish: float = 0
    ) -> Dict[str, Any]:
        """
        赔率与概率双向转换
        
        Args:
            odds: 赔率（可选）
            probability: 概率百分比（可选）
            odds_format: 赔率格式 - 'european'(欧式，默认), 'american'(美式), 'hongkong'(香港)
            vigorish: 抽水率（百分比）
            
        Returns:
            包含转换结果的字典
        """
        try:
            result: Dict[str, Any] = {
                "input_odds": odds,
                "input_probability": probability,
                "odds_format": odds_format,
                "vigorish": vigorish
            }
            
            # 如果提供了赔率，转换为概率
            if odds is not None:
                # 根据赔率格式计算隐含概率
                if odds_format == "european":
                    # 欧式赔率：概率 = 1 / 赔率
                    implied_prob = 1 / odds if odds > 0 else 0
                elif odds_format == "american":
                    # 美式赔率：正数表示盈利/100，负数表示100/盈利
                    if odds > 0:
                        implied_prob = 100 / (odds + 100)
                    else:
                        implied_prob = -odds / (-odds + 100)
                elif odds_format == "hongkong":
                    # 香港赔率：概率 = 1 / (赔率 + 1)
                    implied_prob = 1 / (odds + 1) if odds >= 0 else 0
                else:
                    implied_prob = 1 / odds if odds > 0 else 0
                
                # 扣除抽水后的真实概率
                true_prob = implied_prob * (1 - vigorish / 100)
                
                result["odds_to_probability"] = {
                    "odds": round(odds, 4),
                    "implied_probability": round(implied_prob * 100, 4),
                    "true_probability": round(true_prob * 100, 4),
                    "vigorish_effect": round((implied_prob - true_prob) * 100, 4)
                }
                
                # 转换为其他赔率格式
                other_formats = {}
                for fmt in ["european", "american", "hongkong"]:
                    if fmt == odds_format:
                        other_formats[fmt] = round(odds, 4)
                    else:
                        # 从隐含概率转换
                        if fmt == "european":
                            other_formats[fmt] = round(1 / implied_prob if implied_prob > 0 else 0, 4)
                        elif fmt == "american":
                            if implied_prob < 0.5:
                                other_formats[fmt] = round((100 / implied_prob) - 100 if implied_prob > 0 else 0, 4)
                            else:
                                other_formats[fmt] = round(-100 / (1 - 1/implied_prob) if implied_prob != 1 else 0, 4)
                        elif fmt == "hongkong":
                            other_formats[fmt] = round((1 / implied_prob) - 1 if implied_prob > 0 else 0, 4)
                
                result["other_odds_formats"] = other_formats
            
            # 如果提供了概率，转换为赔率
            if probability is not None:
                prob = probability / 100
                
                # 考虑抽水影响
                adjusted_prob = prob * (1 + vigorish / 100)
                
                # 转换为不同格式的赔率
                odds_by_format = {}
                for fmt in ["european", "american", "hongkong"]:
                    if fmt == "european":
                        odds_by_format[fmt] = round(1 / adjusted_prob if adjusted_prob > 0 else 0, 4)
                    elif fmt == "american":
                        if adjusted_prob < 0.5:
                            odds_by_format[fmt] = round((100 / adjusted_prob) - 100 if adjusted_prob > 0 else 0, 4)
                        else:
                            odds_by_format[fmt] = round(-100 / (1 - 1/adjusted_prob) if adjusted_prob != 1 else 0, 4)
                    elif fmt == "hongkong":
                        odds_by_format[fmt] = round((1 / adjusted_prob) - 1 if adjusted_prob > 0 else 0, 4)
                
                result["probability_to_odds"] = {
                    "probability": round(probability, 4),
                    "adjusted_probability": round(adjusted_prob * 100, 4),
                    "odds_by_format": odds_by_format
                }
            
            # 生成分析
            analysis: List[str] = []
            if odds is not None and probability is not None:
                # 比较赔率隐含概率和输入概率
                if "odds_to_probability" in result:
                    implied_prob = result["odds_to_probability"]["implied_probability"]
                    diff = abs(implied_prob - probability)
                    
                    if diff < 5:
                        analysis.append(f"✅ 赔率隐含概率({implied_prob}%)与输入概率({probability}%)接近")
                    elif implied_prob > probability:
                        analysis.append(f"⚠️ 赔率隐含概率({implied_prob}%)高于输入概率({probability}%)，可能高估")
                    else:
                        analysis.append(f"⚠️ 赔率隐含概率({implied_prob}%)低于输入概率({probability}%)，可能低估")
            
            if vigorish > 0:
                analysis.append(f"抽水率{vigorish}%使真实概率降低")
            
            result["analysis"] = analysis
            
            return result
            
        except Exception as e:
            logging.error(f"赔率概率转换失败: {str(e)}")
            return {
                "error": str(e),
                "input_odds": odds,
                "input_probability": probability,
                "message": "转换失败"
            }
    
    # 13. 多场次组合投注计算（串关）（新增）
    @staticmethod
    def calculate_parlay_bets(
        matches: List[Dict[str, Any]],
        parlay_type: str = "2串1"
    ) -> Dict[str, Any]:
        """
        计算串关投注（多场次组合）
        
        Args:
            matches: 比赛列表，每个字典包含：
                - 'odds': 赔率
                - 'win_prob': 获胜概率（百分比）
                - 'name': 比赛名称（可选）
            parlay_type: 串关类型 - "2串1", "3串1", "4串1"等
            
        Returns:
            包含串关分析结果的字典
        """
        try:
            n_matches = len(matches)
            
            # 解析串关类型
            if "串" in parlay_type:
                try:
                    k = int(parlay_type.split("串")[0])
                except:
                    k = n_matches  # 默认全串
            else:
                k = n_matches
            
            if k > n_matches:
                return {
                    "error": f"串关类型{k}串1超过比赛数量{n_matches}",
                    "matches_count": n_matches,
                    "parlay_type": parlay_type
                }
            
            # 计算单场比赛信息
            match_details = []
            for i, match in enumerate(matches):
                odds = match.get('odds', 0)
                win_prob = match.get('win_prob', 50.0)
                name = match.get('name', f"比赛{i+1}")
                
                implied_prob = 1 / odds if odds > 0 else 0
                true_prob = win_prob / 100
                
                match_details.append({
                    "index": i + 1,
                    "name": name,
                    "odds": round(odds, 4),
                    "win_prob": round(win_prob, 4),
                    "implied_prob": round(implied_prob * 100, 4),
                    "true_prob": round(true_prob * 100, 4),
                    "value": round(true_prob - implied_prob, 4)  # 价值 = 真实概率 - 隐含概率
                })
            
            # 计算组合
            from itertools import combinations
            
            # 生成所有k场比赛的组合
            combos = list(combinations(range(n_matches), k))
            
            combo_analyses: List[Dict[str, Any]] = []
            for combo_idx, combo in enumerate(combos):
                combo_odds = 1.0
                combo_true_prob = 1.0
                combo_implied_prob = 1.0
                match_names: List[str] = []
                
                for match_idx in combo:
                    match = match_details[match_idx]
                    combo_odds *= match["odds"]
                    combo_true_prob *= (match["true_prob"] / 100)
                    combo_implied_prob *= (match["implied_prob"] / 100)
                    match_names.append(match["name"])
                
                # 计算期望值
                stake = 100  # 假设下注100元
                potential_return = stake * (combo_odds - 1)
                expected_value = stake * (combo_true_prob * (combo_odds - 1) - (1 - combo_true_prob))
                
                # 计算价值
                value = combo_true_prob - combo_implied_prob
                
                # 评估
                if expected_value > 0:
                    if expected_value > stake * 0.3:
                        evaluation = "优秀"
                        recommendation = "强烈推荐"
                    elif expected_value > stake * 0.1:
                        evaluation = "良好"
                        recommendation = "推荐"
                    else:
                        evaluation = "一般"
                        recommendation = "可考虑"
                elif expected_value == 0:
                    evaluation = "中性"
                    recommendation = "观望"
                else:
                    if expected_value < -stake * 0.5:
                        evaluation = "极差"
                        recommendation = "强烈不建议"
                    elif expected_value < -stake * 0.1:
                        evaluation = "较差"
                        recommendation = "不建议"
                    else:
                        evaluation = "略差"
                        recommendation = "谨慎考虑"
                
                combo_analyses.append({
                    "combo_index": combo_idx + 1,
                    "matches": match_names,
                    "combo_odds": round(combo_odds, 4),
                    "combo_true_prob": round(combo_true_prob * 100, 4),
                    "combo_implied_prob": round(combo_implied_prob * 100, 4),
                    "value": round(value * 100, 4),
                    "expected_value": round(expected_value, 4),
                    "potential_return": round(potential_return, 4),
                    "roi": round((expected_value / stake) * 100, 4) if stake > 0 else 0,
                    "evaluation": evaluation,
                    "recommendation": recommendation
                })
            
            # 按期望值排序
            combo_analyses.sort(key=lambda x: x["expected_value"], reverse=True)
            
            # 计算总体统计
            total_combos = len(combo_analyses)
            positive_combos = sum(1 for c in combo_analyses if c["expected_value"] > 0)
            negative_combos = sum(1 for c in combo_analyses if c["expected_value"] < 0)
            neutral_combos = sum(1 for c in combo_analyses if c["expected_value"] == 0)
            
            # 计算平均指标
            avg_odds = sum(c["combo_odds"] for c in combo_analyses) / total_combos if total_combos > 0 else 0
            avg_expected_value = sum(c["expected_value"] for c in combo_analyses) / total_combos if total_combos > 0 else 0
            avg_value = sum(c["value"] for c in combo_analyses) / total_combos if total_combos > 0 else 0
            
            # 生成总体分析
            overall_analysis: List[str] = []
            if positive_combos > 0:
                best_combo = combo_analyses[0] if combo_analyses else None
                if best_combo:
                    overall_analysis.append(f"🎯 最佳组合: {best_combo['matches']}，期望值: ¥{best_combo['expected_value']:.2f}")
                    overall_analysis.append(f"💰 组合赔率: {best_combo['combo_odds']:.4f}，价值: {best_combo['value']:.4f}%")
            
            overall_analysis.append(f"📊 总共{total_combos}种{k}串1组合")
            overall_analysis.append(f"✅ 正期望组合: {positive_combos}个，❌ 负期望组合: {negative_combos}个，⚖️ 中性: {neutral_combos}个")
            
            if positive_combos >= total_combos * 0.5:
                overall_analysis.append("👍 超过一半的组合为正期望，串关机会良好")
            elif positive_combos == 0:
                overall_analysis.append("⚠️ 没有正期望组合，不建议串关投注")
            else:
                overall_analysis.append("⚠️ 正期望组合较少，需谨慎选择")
            
            # 生成建议
            recommendations: List[str] = []
            if positive_combos > 0:
                recommendations.append(f"建议选择期望值最高的前{min(3, positive_combos)}个组合")
                recommendations.append(f"平均组合赔率: {avg_odds:.4f}，平均期望值: ¥{avg_expected_value:.2f}")
            
            if avg_value > 0:
                recommendations.append(f"平均价值: +{avg_value:.4f}%，组合具有正价值")
            else:
                recommendations.append(f"平均价值: {avg_value:.4f}%，组合价值为负")
            
            if k >= 3:
                recommendations.append("⚠️ 3串1及以上风险较高，建议控制投注金额")
            
            return {
                "parlay_type": parlay_type,
                "k": k,
                "n_matches": n_matches,
                "match_details": match_details,
                "total_combinations": total_combos,
                "positive_combinations": positive_combos,
                "negative_combinations": negative_combos,
                "neutral_combinations": neutral_combos,
                "avg_odds": round(avg_odds, 4),
                "avg_expected_value": round(avg_expected_value, 4),
                "avg_value": round(avg_value, 4),
                "overall_analysis": overall_analysis,
                "recommendations": recommendations,
                "combo_analyses": combo_analyses[:10],  # 只返回前10个组合
                "analysis_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        except Exception as e:
            logging.error(f"串关分析失败: {str(e)}")
            return {
                "error": str(e),
                "matches_count": len(matches) if 'matches' in locals() else 0,
                "parlay_type": parlay_type
            }
    
    # 13. 多笔赌注分析（新增）
    @staticmethod
    def analyze_multiple_bets(bets: List[Dict[str, Any]], total_capital: float) -> Dict[str, Any]:
        """
        分析多笔赌注的综合表现
        
        Args:
            bets: 赌注列表，每个字典包含：
                - name: 赌注名称
                - odds: 赔率
                - stake: 下注金额
                - win_prob: 获胜概率
                - confidence: 信心值
                - type: 赌注类型
            total_capital: 总资金
            
        Returns:
            包含分析结果的字典
        """
        try:
            if not bets:
                return {}
            
            # 计算各项指标
            total_stake = sum(bet.get('stake', 0) for bet in bets)
            total_expected_value = sum((bet.get('odds', 1) * bet.get('stake', 0) - bet.get('stake', 0)) * bet.get('win_prob', 0) / 100 - bet.get('stake', 0) * (1 - bet.get('win_prob', 0) / 100) for bet in bets)
            overall_roi = (total_expected_value / total_stake * 100) if total_stake > 0 else 0
            capital_utilization = (total_stake / total_capital * 100) if total_capital > 0 else 0
            
            # 计算胜率分布
            win_rates = [bet.get('win_prob', 0) for bet in bets]
            avg_win_rate = sum(win_rates) / len(win_rates) if win_rates else 0
            
            # 计算信心值分布
            confidences = [bet.get('confidence', 0) for bet in bets]
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0
            
            # 生成总体分析
            overall_analysis = []
            if total_expected_value > 0:
                overall_analysis.append(f"该组合预期总盈利为 ¥{total_expected_value:.2f}，预期收益率 {overall_roi:.2f}%")
            else:
                overall_analysis.append(f"该组合预期总亏损为 ¥{abs(total_expected_value):.2f}，预期收益率 {overall_roi:.2f}%")
            
            if capital_utilization > 50:
                overall_analysis.append(f"资金利用率 {capital_utilization:.2f}% 较高，风险较大")
            elif capital_utilization > 30:
                overall_analysis.append(f"资金利用率 {capital_utilization:.2f}% 适中")
            else:
                overall_analysis.append(f"资金利用率 {capital_utilization:.2f}% 较低，可以考虑增加投注金额")
            
            overall_analysis.append(f"平均胜率 {avg_win_rate:.2f}%，平均信心值 {avg_confidence:.2f}%")
            
            # 生成建议
            recommendations = []
            if total_expected_value > 0:
                recommendations.append("建议：该组合具有正预期收益，可以考虑投注")
            else:
                recommendations.append("建议：该组合预期收益为负，不建议投注")
            
            if capital_utilization > 70:
                recommendations.append("风险提示：资金利用率过高，建议降低投注金额")
            
            # 分析每个赌注
            individual_analyses = []
            positive_bets = 0
            negative_bets = 0
            
            for i, bet in enumerate(bets):
                name = bet.get('name', f"赌注{i+1}")
                odds = bet.get('odds', 1)
                stake = bet.get('stake', 0)
                win_prob = bet.get('win_prob', 0)
                confidence = bet.get('confidence', 0)
                bet_type = bet.get('type', '普通')
                
                # 计算单个赌注的预期值
                expected_value = (odds * stake - stake) * win_prob / 100 - stake * (1 - win_prob / 100)
                roi = (expected_value / stake * 100) if stake > 0 else 0
                
                # 统计正预期值和负预期值的赌注数量
                if expected_value > 0:
                    positive_bets += 1
                elif expected_value < 0:
                    negative_bets += 1
                
                analysis = {
                    'name': name,
                    'odds': odds,
                    'stake': stake,
                    'win_prob': win_prob,
                    'confidence': confidence,
                    'bet_type': bet_type,
                    'expected_value': expected_value,
                    'roi': roi
                }
                individual_analyses.append(analysis)
            
            return {
                'total_expected_value': total_expected_value,
                'total_stake': total_stake,
                'overall_roi': overall_roi,
                'capital_utilization': capital_utilization,
                'avg_win_rate': avg_win_rate,
                'avg_confidence': avg_confidence,
                'positive_bets': positive_bets,
                'negative_bets': negative_bets,
                'overall_analysis': '\n'.join(overall_analysis),
                'recommendations': recommendations,
                'individual_analyses': individual_analyses
            }
            
        except Exception as e:
            logging.error(f"多笔赌注分析失败: {str(e)}")
            return {
                'error': str(e),
                'total_expected_value': 0,
                'total_stake': 0,
                'overall_roi': 0,
                'capital_utilization': 0,
                'avg_win_rate': 0,
                'avg_confidence': 0,
                'positive_bets': 0,
                'negative_bets': 0,
                'overall_analysis': '分析失败',
                'recommendations': [],
                'individual_analyses': []
            }

    # 14. 投注组合优化（夏普比率）（新增）
    @staticmethod
    def calculate_sharpe_ratio_optimization(
        bet_combinations: List[Dict[str, Any]],
        risk_free_rate: float = 0.02,
        time_period: float = 1.0
    ) -> Dict[str, Any]:
        """
        计算投注组合的夏普比率优化
        
        Args:
            bet_combinations: 投注组合列表，每个字典包含：
                - 'name': 组合名称
                - 'expected_return': 预期收益率（百分比）
                - 'volatility': 波动率（标准差，百分比）
                - 'weight': 权重（百分比，可选）
            risk_free_rate: 无风险利率（年化，默认2%）
            time_period: 时间周期（年，默认1年）
            
        Returns:
            包含夏普比率优化结果的字典
        """
        try:
            if not bet_combinations:
                return {
                    "error": "投注组合列表不能为空",
                    "sharpe_ratio": 0,
                    "optimal_weights": {}
                }
            
            # 准备数据
            combinations_data = []
            for i, combo in enumerate(bet_combinations):
                name = combo.get('name', f"组合{i+1}")
                expected_return = combo.get('expected_return', 0.0) / 100  # 转换为小数
                volatility = combo.get('volatility', 0.0) / 100  # 转换为小数
                weight = combo.get('weight', 0.0) / 100  # 转换为小数
                
                combinations_data.append({
                    "index": i + 1,
                    "name": name,
                    "expected_return": round(expected_return, 6),
                    "volatility": round(volatility, 6),
                    "initial_weight": round(weight, 6),
                    "sharpe_ratio": round((expected_return - risk_free_rate) / volatility if volatility > 0 else 0, 6)
                })
            
            # 计算单个组合的夏普比率
            for combo in combinations_data:
                expected_return = combo["expected_return"]
                volatility = combo["volatility"]
                if volatility > 0:
                    combo["sharpe_ratio"] = round((expected_return - risk_free_rate) / volatility, 6)
                else:
                    combo["sharpe_ratio"] = 0
            
            # 按夏普比率排序
            combinations_data.sort(key=lambda x: x["sharpe_ratio"], reverse=True)
            
            # 计算组合优化（简单等权重和夏普比率加权）
            n_combinations = len(combinations_data)
            
            # 等权重组合
            equal_weight = 1.0 / n_combinations if n_combinations > 0 else 0
            equal_weight_return = sum(c["expected_return"] for c in combinations_data) * equal_weight
            equal_weight_volatility = math.sqrt(sum((c["volatility"] ** 2) for c in combinations_data) * (equal_weight ** 2))
            equal_weight_sharpe = (equal_weight_return - risk_free_rate) / equal_weight_volatility if equal_weight_volatility > 0 else 0
            
            # 夏普比率加权组合
            total_sharpe = sum(max(c["sharpe_ratio"], 0) for c in combinations_data)
            if total_sharpe > 0:
                sharpe_weights = [max(c["sharpe_ratio"], 0) / total_sharpe for c in combinations_data]
                sharpe_weight_return = sum(c["expected_return"] * w for c, w in zip(combinations_data, sharpe_weights))
                sharpe_weight_volatility = math.sqrt(sum((c["volatility"] * w) ** 2 for c, w in zip(combinations_data, sharpe_weights)))
                sharpe_weight_sharpe = (sharpe_weight_return - risk_free_rate) / sharpe_weight_volatility if sharpe_weight_volatility > 0 else 0
            else:
                sharpe_weights = [equal_weight] * n_combinations
                sharpe_weight_return = equal_weight_return
                sharpe_weight_volatility = equal_weight_volatility
                sharpe_weight_sharpe = equal_weight_sharpe
            
            # 计算最优权重（基于夏普比率最大化）
            optimal_weights = {}
            if total_sharpe > 0:
                for i, combo in enumerate(combinations_data):
                    optimal_weights[combo["name"]] = {
                        "weight": round(sharpe_weights[i] * 100, 4),
                        "expected_return": round(combo["expected_return"] * 100, 4),
                        "volatility": round(combo["volatility"] * 100, 4),
                        "sharpe_ratio": round(combo["sharpe_ratio"], 4)
                    }
            
            # 计算组合统计
            portfolio_stats = {
                "equal_weight": {
                    "return": round(equal_weight_return * 100, 4),
                    "volatility": round(equal_weight_volatility * 100, 4),
                    "sharpe_ratio": round(equal_weight_sharpe, 4),
                    "weights": {c["name"]: round(equal_weight * 100, 4) for c in combinations_data}
                },
                "sharpe_weighted": {
                    "return": round(sharpe_weight_return * 100, 4),
                    "volatility": round(sharpe_weight_volatility * 100, 4),
                    "sharpe_ratio": round(sharpe_weight_sharpe, 4),
                    "weights": optimal_weights
                }
            }
            
            # 确定最佳组合策略
            best_strategy = "equal_weight"
            best_sharpe = equal_weight_sharpe
            
            if sharpe_weight_sharpe > best_sharpe:
                best_strategy = "sharpe_weighted"
                best_sharpe = sharpe_weight_sharpe
            
            # 生成分析
            analysis: List[str] = []
            analysis.append(f"📊 分析{len(combinations_data)}个投注组合")
            analysis.append(f"💰 无风险利率: {risk_free_rate*100:.2f}%")
            
            if best_sharpe > 1.5:
                analysis.append(f"🎯 最佳夏普比率: {best_sharpe:.4f}（优秀）")
                analysis.append("💎 风险调整后收益表现优异")
            elif best_sharpe > 1.0:
                analysis.append(f"👍 最佳夏普比率: {best_sharpe:.4f}（良好）")
                analysis.append("✅ 风险调整后收益表现良好")
            elif best_sharpe > 0.5:
                analysis.append(f"✅ 最佳夏普比率: {best_sharpe:.4f}（一般）")
                analysis.append("⚖️ 风险调整后收益表现一般")
            elif best_sharpe > 0:
                analysis.append(f"⚠️ 最佳夏普比率: {best_sharpe:.4f}（较差）")
                analysis.append("🔍 风险调整后收益表现较差")
            else:
                analysis.append(f"❌ 最佳夏普比率: {best_sharpe:.4f}（负值）")
                analysis.append("🚫 风险调整后收益为负")
            
            # 生成建议
            recommendations: List[str] = []
            if best_strategy == "sharpe_weighted":
                recommendations.append("建议使用夏普比率加权组合")
                recommendations.append("高夏普比率组合获得更高权重")
            else:
                recommendations.append("建议使用等权重组合")
                recommendations.append("各组合夏普比率差异不大")
            
            if best_sharpe > 0:
                recommendations.append(f"最佳组合策略夏普比率: {best_sharpe:.4f}")
                recommendations.append(f"预期收益率: {portfolio_stats[best_strategy]['return']:.4f}%")
                recommendations.append(f"波动率: {portfolio_stats[best_strategy]['volatility']:.4f}%")
            else:
                recommendations.append("所有组合夏普比率均为负，建议重新评估投注策略")
            
            # 识别高风险组合
            high_risk_combos = [c for c in combinations_data if c["volatility"] > 0.15]  # 波动率超过15%
            if high_risk_combos:
                recommendations.append(f"⚠️ 发现{len(high_risk_combos)}个高风险组合（波动率>15%）")
                for combo in high_risk_combos[:3]:  # 只显示前3个
                    recommendations.append(f"  - {combo['name']}: 波动率{combo['volatility']*100:.2f}%")
            
            return {
                "combinations_count": len(combinations_data),
                "risk_free_rate": round(risk_free_rate * 100, 4),
                "time_period": round(time_period, 4),
                "combinations_data": combinations_data,
                "portfolio_stats": portfolio_stats,
                "best_strategy": best_strategy,
                "best_sharpe_ratio": round(best_sharpe, 4),
                "optimal_weights": optimal_weights,
                "analysis": analysis,
                "recommendations": recommendations,
                "formula": f"夏普比率 = (预期收益率 - 无风险利率) / 波动率",
                "calculation_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
        except Exception as e:
            logging.error(f"夏普比率优化计算失败: {str(e)}")
            return {
                "error": str(e),
                "combinations_count": len(bet_combinations) if bet_combinations else 0,
                "sharpe_ratio": 0,
                "message": "计算失败"
            }
    
    # 15. 资金曲线模拟（新增）
    @staticmethod
    def simulate_capital_curve(
        initial_capital: float,
        bet_records: List[Dict[str, Any]],
        simulation_years: int = 1,
        simulations_count: int = 1000
    ) -> Dict[str, Any]:
        """
        模拟资金增长曲线
        
        Args:
            initial_capital: 初始本金
            bet_records: 投注记录列表，每个字典包含：
                - 'odds': 赔率
                - 'win_prob': 获胜概率（百分比）
                - 'bet_amount': 投注金额（或占本金比例）
                - 'is_fractional': 是否使用分数投注（True=占本金比例，False=固定金额）
            simulation_years: 模拟年数
            simulations_count: 模拟次数
            
        Returns:
            包含资金曲线模拟结果的字典
        """
        try:
            if not bet_records:
                return {
                    "error": "投注记录列表不能为空",
                    "final_capital": initial_capital,
                    "growth_rate": 0
                }
            
            # 准备模拟数据
            simulation_results = []
            monthly_returns = []
            
            # 每月交易次数假设（简化模型）
            trades_per_month = len(bet_records)
            total_months = simulation_years * 12
            total_trades = trades_per_month * total_months
            
            for sim in range(simulations_count):
                capital = initial_capital
                monthly_capitals = [capital]
                
                for month in range(total_months):
                    monthly_return = 0
                    
                    for trade in range(trades_per_month):
                        # 随机选择一个投注记录
                        record_idx = random.randint(0, len(bet_records) - 1)
                        record = bet_records[record_idx]
                        
                        odds = record.get('odds', 1.0)
                        win_prob = record.get('win_prob', 50.0) / 100
                        bet_amount_input = record.get('bet_amount', 0.01)
                        is_fractional = record.get('is_fractional', True)
                        
                        # 计算实际投注金额
                        if is_fractional:
                            bet_amount = capital * bet_amount_input
                        else:
                            bet_amount = bet_amount_input
                        
                        # 确保投注金额不超过本金
                        bet_amount = min(bet_amount, capital * 0.5)  # 最多投注50%本金
                        
                        # 模拟投注结果
                        if random.random() < win_prob:
                            # 获胜
                            profit = bet_amount * (odds - 1)
                            capital += profit
                            monthly_return += profit
                        else:
                            # 失败
                            capital -= bet_amount
                            monthly_return -= bet_amount
                    
                    monthly_capitals.append(capital)
                    if capital <= 0:
                        break  # 破产，停止模拟
                
                # 计算年化收益率
                if capital > 0:
                    annual_return = (capital / initial_capital) ** (1 / simulation_years) - 1
                else:
                    annual_return = -1  # 表示破产
                
                simulation_results.append({
                    "simulation": sim + 1,
                    "final_capital": round(capital, 2),
                    "annual_return": round(annual_return * 100, 4) if annual_return != -1 else -100,
                    "max_capital": round(max(monthly_capitals), 2),
                    "min_capital": round(min(monthly_capitals), 2)
                })
                
                if capital > 0:
                    monthly_returns.append(annual_return)
            
            # 计算统计指标
            successful_sims = [s for s in simulation_results if s["final_capital"] > 0]
            bankrupt_sims = [s for s in simulation_results if s["final_capital"] <= 0]
            
            success_rate = len(successful_sims) / simulations_count * 100 if simulations_count > 0 else 0
            
            if successful_sims:
                avg_final_capital = sum(s["final_capital"] for s in successful_sims) / len(successful_sims)
                avg_annual_return = sum(s["annual_return"] for s in successful_sims) / len(successful_sims)
                max_drawdown = min(s["min_capital"] / s["max_capital"] * 100 - 100 for s in successful_sims) if successful_sims else 0
            else:
                avg_final_capital = 0
                avg_annual_return = -100
                max_drawdown = 0
            
            # 计算风险调整后收益
            if monthly_returns:
                avg_return = sum(monthly_returns) / len(monthly_returns)
                volatility = math.sqrt(sum((r - avg_return) ** 2 for r in monthly_returns) / len(monthly_returns))
                sharpe_ratio = avg_return / volatility if volatility > 0 else 0
            else:
                avg_return = 0
                volatility = 0
                sharpe_ratio = 0
            
            # 生成分析
            analysis: List[str] = []
            analysis.append(f"📈 资金曲线模拟结果（{simulations_count}次模拟）")
            analysis.append(f"💰 初始本金: ¥{initial_capital:,.2f}")
            analysis.append(f"📅 模拟年数: {simulation_years}年")
            
            if success_rate > 90:
                analysis.append(f"✅ 成功率: {success_rate:.2f}%（优秀）")
                analysis.append("💎 策略非常稳健")
            elif success_rate > 70:
                analysis.append(f"👍 成功率: {success_rate:.2f}%（良好）")
                analysis.append("✅ 策略较为稳健")
            elif success_rate > 50:
                analysis.append(f"⚠️ 成功率: {success_rate:.2f}%（一般）")
                analysis.append("⚖️ 策略风险适中")
            elif success_rate > 30:
                analysis.append(f"⚠️ 成功率: {success_rate:.2f}%（较差）")
                analysis.append("🔍 策略风险较高")
            else:
                analysis.append(f"❌ 成功率: {success_rate:.2f}%（很差）")
                analysis.append("🚫 策略风险极高")
            
            if avg_annual_return > 20:
                analysis.append(f"💰 平均年化收益率: {avg_annual_return:.2f}%（优秀）")
                analysis.append("💎 收益表现非常出色")
            elif avg_annual_return > 10:
                analysis.append(f"💰 平均年化收益率: {avg_annual_return:.2f}%（良好）")
                analysis.append("👍 收益表现良好")
            elif avg_annual_return > 5:
                analysis.append(f"💰 平均年化收益率: {avg_annual_return:.2f}%（一般）")
                analysis.append("✅ 收益表现一般")
            elif avg_annual_return > 0:
                analysis.append(f"💰 平均年化收益率: {avg_annual_return:.2f}%（较低）")
                analysis.append("⚠️ 收益表现较低")
            else:
                analysis.append(f"💰 平均年化收益率: {avg_annual_return:.2f}%（负值）")
                analysis.append("❌ 平均收益为负")
            
            if max_drawdown < -20:
                analysis.append(f"📉 最大回撤率: {max_drawdown:.2f}%（严重）")
                analysis.append("⚠️ 回撤风险较高")
            elif max_drawdown < -10:
                analysis.append(f"📉 最大回撤率: {max_drawdown:.2f}%（中等）")
                analysis.append("✅ 回撤风险可控")
            elif max_drawdown < -5:
                analysis.append(f"📉 最大回撤率: {max_drawdown:.2f}%（轻微）")
                analysis.append("👍 回撤风险较低")
            else:
                analysis.append(f"📉 最大回撤率: {max_drawdown:.2f}%（很小）")
                analysis.append("💎 回撤风险很小")
            
            if sharpe_ratio > 1.5:
                analysis.append(f"📊 夏普比率: {sharpe_ratio:.4f}（优秀）")
                analysis.append("💎 风险调整后收益优异")
            elif sharpe_ratio > 1.0:
                analysis.append(f"📊 夏普比率: {sharpe_ratio:.4f}（良好）")
                analysis.append("👍 风险调整后收益良好")
            elif sharpe_ratio > 0.5:
                analysis.append(f"📊 夏普比率: {sharpe_ratio:.4f}（一般）")
                analysis.append("✅ 风险调整后收益一般")
            elif sharpe_ratio > 0:
                analysis.append(f"📊 夏普比率: {sharpe_ratio:.4f}（较差）")
                analysis.append("⚠️ 风险调整后收益较差")
            else:
                analysis.append(f"📊 夏普比率: {sharpe_ratio:.4f}（负值）")
                analysis.append("❌ 风险调整后收益为负")
            
            # 生成建议
            recommendations: List[str] = []
            recommendations.append(f"📈 模拟结果基于{simulations_count}次蒙特卡洛模拟")
            recommendations.append(f"🎯 初始本金: ¥{initial_capital:,.2f}")
            recommendations.append(f"📅 模拟周期: {simulation_years}年")
            
            if success_rate > 90:
                recommendations.append("💎 策略非常稳健，破产风险极低")
            elif success_rate > 70:
                recommendations.append("👍 策略较为稳健，破产风险较低")
            elif success_rate > 50:
                recommendations.append("✅ 策略风险适中，需注意风险管理")
            elif success_rate > 30:
                recommendations.append("⚠️ 策略风险较高，建议降低投注比例")
            else:
                recommendations.append("❌ 策略风险极高，强烈建议重新评估")
            
            if avg_annual_return > 10:
                recommendations.append(f"💰 平均年化收益率{avg_annual_return:.2f}%，收益表现良好")
            elif avg_annual_return > 0:
                recommendations.append(f"💰 平均年化收益率{avg_annual_return:.2f}%，收益为正但较低")
            else:
                recommendations.append(f"💰 平均年化收益率{avg_annual_return:.2f}%，收益为负需改进")
            
            if max_drawdown < -15:
                recommendations.append(f"📉 最大回撤{abs(max_drawdown):.2f}%，需加强风险控制")
            elif max_drawdown < -5:
                recommendations.append(f"📉 最大回撤{abs(max_drawdown):.2f}%，回撤控制尚可")
            else:
                recommendations.append(f"📉 最大回撤{abs(max_drawdown):.2f}%，回撤控制良好")
            
            if sharpe_ratio > 1.0:
                recommendations.append(f"📊 夏普比率{sharpe_ratio:.4f}，风险调整后收益优秀")
            elif sharpe_ratio > 0:
                recommendations.append(f"📊 夏普比率{sharpe_ratio:.4f}，风险调整后收益为正")
            else:
                recommendations.append(f"📊 夏普比率{sharpe_ratio:.4f}，风险调整后收益为负")
            
            # 识别高风险投注记录
            high_risk_records: List[Dict[str, Any]] = []
            for i, record in enumerate(bet_records):
                odds = record.get('odds', 1.0)
                bet_amount = record.get('bet_amount', 0.01)
                is_fractional = record.get('is_fractional', True)
                
                if odds > 5 and bet_amount > 0.1:  # 高赔率且高投注比例
                    high_risk_records.append({
                        "index": i + 1,
                        "odds": odds,
                        "bet_amount": bet_amount,
                        "is_fractional": is_fractional
                    })
            
            if high_risk_records:
                recommendations.append(f"⚠️ 发现{len(high_risk_records)}个高风险投注记录（赔率>5且投注比例>10%）")
                for hr in high_risk_records[:3]:  # 只显示前3个
                    recommendations.append(f"  - 记录{hr['index']}: 赔率{hr['odds']:.2f}, 投注比例{hr['bet_amount']*100:.1f}%")
            
            # 返回完整结果
            return {
                "initial_capital": round(initial_capital, 4),
                "simulation_years": simulation_years,
                "simulations_count": simulations_count,
                "success_rate": round(success_rate, 4),
                "bankrupt_simulations": len(bankrupt_sims),
                "avg_final_capital": round(avg_final_capital, 4),
                "avg_annual_return": round(avg_annual_return, 4),
                "max_drawdown": round(max_drawdown, 4),
                "volatility": round(volatility * 100, 4) if monthly_returns else 0,
                "sharpe_ratio": round(sharpe_ratio, 4),
                "analysis": analysis,
                "recommendations": recommendations,
                "simulation_summary": {
                    "total_simulations": simulations_count,
                    "successful_simulations": len(successful_sims),
                    "bankrupt_simulations": len(bankrupt_sims),
                    "success_rate_percent": round(success_rate, 2)
                },
                "performance_metrics": {
                    "avg_final_capital": round(avg_final_capital, 2),
                    "avg_annual_return_percent": round(avg_annual_return, 2),
                    "max_drawdown_percent": round(max_drawdown, 2),
                    "volatility_percent": round(volatility * 100, 2) if monthly_returns else 0,
                    "sharpe_ratio": round(sharpe_ratio, 4)
                },
                "risk_assessment": {
                    "success_rate_category": "优秀" if success_rate > 90 else ("良好" if success_rate > 70 else ("一般" if success_rate > 50 else ("较差" if success_rate > 30 else "很差"))),
                    "return_category": "优秀" if avg_annual_return > 20 else ("良好" if avg_annual_return > 10 else ("一般" if avg_annual_return > 5 else ("较低" if avg_annual_return > 0 else "负值"))),
                    "drawdown_category": "轻微" if max_drawdown > -5 else ("中等" if max_drawdown > -10 else ("严重" if max_drawdown > -20 else "非常严重")),
                    "sharpe_category": "优秀" if sharpe_ratio > 1.5 else ("良好" if sharpe_ratio > 1.0 else ("一般" if sharpe_ratio > 0.5 else ("较差" if sharpe_ratio > 0 else "负值")))
                },
                "sample_simulation_results": simulation_results[:10] if simulation_results else [],  # 返回前10个模拟结果作为样本
                "calculation_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "formula": "资金曲线模拟使用蒙特卡洛方法，基于投注记录的赔率、胜率和投注金额进行随机模拟"
            }
            
        except Exception as e:
            logging.error(f"资金曲线模拟失败: {str(e)}")
            return {
                "error": str(e),
                "initial_capital": initial_capital,
                "simulation_years": simulation_years,
                "simulations_count": simulations_count,
                "message": "模拟失败",
                "analysis": ["❌ 模拟失败，请检查输入参数"],
                "recommendations": ["请检查投注记录格式是否正确"]
            }
