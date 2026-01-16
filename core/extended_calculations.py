"""
扩展计算模块
包含数据清洗、智能统计、可视化相关功能
"""
import datetime
from typing import Optional, Tuple, Dict, List, Any, Union

class ExtendedCalculations:
    """扩展计算类，包含数据清洗、统计分析等功能"""
    
    @staticmethod
    def clean_and_standardize_data(raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        数据清洗与标准化函数
        处理缺失值、异常值，统一字段格式
        
        Args:
            raw_data: 原始数据字典
        
        Returns:
            清洗后的标准化数据
        """
        cleaned_data = raw_data.copy()
        
        # 处理财务数据
        financial_fields = ['stake', 'profit_loss', 'commission', 'odds', 'return_amount']
        for field in financial_fields:
            if field in cleaned_data and cleaned_data[field] is not None:
                try:
                    value = float(cleaned_data[field])
                    # 检测异常值（如手误多输0，超过合理范围100倍）
                    if abs(value) > 1000000:  # 合理范围：不超过100万
                        value = value / 10  # 尝试修正（可能多输了一个0）
                    cleaned_data[field] = round(value, 2)
                except:
                    cleaned_data[field] = 0.0
            else:
                cleaned_data[field] = 0.0
        
        # 处理结果状态
        if 'result' in cleaned_data:
            result = cleaned_data['result'].lower().strip()
            if result in ['win', '盈利', '赢', '胜']:
                cleaned_data['result'] = 'win'
            elif result in ['loss', '亏损', '输', '负']:
                cleaned_data['result'] = 'loss'
            elif result in ['draw', '平局', '走水']:
                cleaned_data['result'] = 'draw'
            else:
                cleaned_data['result'] = 'unknown'
        else:
            cleaned_data['result'] = 'unknown'
        
        # 处理标签
        if 'tags' in cleaned_data:
            tags = cleaned_data['tags']
            if isinstance(tags, str):
                # 分割逗号分隔的标签
                cleaned_data['tags'] = [tag.strip() for tag in tags.split(',') if tag.strip()]
            elif isinstance(tags, list):
                cleaned_data['tags'] = [tag.strip() for tag in tags if isinstance(tag, str) and tag.strip()]
            else:
                cleaned_data['tags'] = []
        else:
            cleaned_data['tags'] = []
        
        # 处理策略类型
        if 'strategy_type' in cleaned_data:
            strategy = cleaned_data['strategy_type'].lower().strip()
            if strategy in ['arbitrage', '套利']:
                cleaned_data['strategy_type'] = 'arbitrage'
            elif strategy in ['kelly', '凯利']:
                cleaned_data['strategy_type'] = 'kelly'
            elif strategy in ['hedge', '对冲']:
                cleaned_data['strategy_type'] = 'hedge'
            else:
                cleaned_data['strategy_type'] = 'manual'
        else:
            cleaned_data['strategy_type'] = 'manual'
        
        # 处理时间戳
        if 'timestamp' in cleaned_data and cleaned_data['timestamp']:
            try:
                # 尝试解析时间戳
                if isinstance(cleaned_data['timestamp'], str):
                    # 支持多种时间格式
                    for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%m/%d/%Y %H:%M:%S"]:
                        try:
                            dt = datetime.datetime.strptime(cleaned_data['timestamp'], fmt)
                            cleaned_data['timestamp'] = dt.strftime("%Y-%m-%d %H:%M:%S")
                            break
                        except:
                            continue
            except:
                cleaned_data['timestamp'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        else:
            cleaned_data['timestamp'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        return cleaned_data

    @staticmethod
    def calculate_statistics(history: List[Dict[str, Any]], filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """ 
        计算统计指标
        
        Args:
            history: 历史记录数据
            filters: 筛选条件
        
        Returns:
            统计结果字典
        """
        if filters is None:
            filters = {}
            
        filtered_history = history.copy()
        
        # 时间范围筛选
        if 'start_date' in filters and 'end_date' in filters:
            start_date = datetime.datetime.strptime(filters['start_date'], "%Y-%m-%d")
            end_date = datetime.datetime.strptime(filters['end_date'], "%Y-%m-%d") + datetime.timedelta(days=1)
            filtered_history = [record for record in filtered_history if 
                start_date <= datetime.datetime.strptime(record['timestamp'], "%Y-%m-%d %H:%M:%S") < end_date]
        
        # 标签筛选
        if 'tags' in filters and filters['tags']:
            filtered_history = [record for record in filtered_history if 
                set(filters['tags']).intersection(set(record.get('tags', [])))]
        
        # 策略类型筛选
        if 'strategy_type' in filters and filters['strategy_type']:
            filtered_history = [record for record in filtered_history if 
                record.get('strategy_type') == filters['strategy_type']]
        
        if not filtered_history:
            return {
                'total_bets': 0,
                'total_profit_loss': 0.0,
                'win_rate': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'profit_loss_ratio': 0.0,
                'commission_ratio': 0.0,
                'total_commission': 0.0,
                'tag_performance': {},
                'strategy_performance': {},
                'filtered_history': filtered_history
            }
        
        # 计算核心指标
        total_bets = len(filtered_history)
        total_profit_loss = 0.0
        total_commission = 0.0
        
        # 处理不同格式的历史记录
        winning_bets = []
        losing_bets = []
        
        for record in filtered_history:
            # 尝试从不同字段获取利润数据
            if 'profit_loss' in record:
                # 新格式手动录入记录
                profit = record.get('profit_loss', 0.0)
                commission = record.get('commission', 0.0)
                result = record.get('result', 'unknown')
            else:
                # 旧格式记录（套利、凯利等），尝试从现有字段提取数据
                # 对于多笔赌注分析记录，使用 overall_roi 和 total_stake 计算
                if 'overall_roi' in record and 'total_stake' in record:
                    roi = record['overall_roi'] / 100  # 转换为小数
                    profit = record['total_stake'] * roi
                elif 'profit' in record:
                    profit = record['profit']
                elif 'total_expected_value' in record:
                    # 使用预期值作为模拟利润
                    profit = record['total_expected_value']
                else:
                    profit = 0.0
                    
                commission = 0.0
                
                # 尝试确定结果
                if profit > 0:
                    result = 'win'
                elif profit < 0:
                    result = 'loss'
                else:
                    result = 'unknown'
            
            total_profit_loss += profit
            total_commission += commission
            
            if result == 'win':
                winning_bets.append(record)
            elif result == 'loss':
                losing_bets.append(record)
        
        win_count = len(winning_bets)
        loss_count = len(losing_bets)
        win_rate = (win_count / total_bets) * 100 if total_bets > 0 else 0
        
        # 计算平均赢/亏
        avg_win = 0.0
        if win_count > 0:
            win_profits = []
            for record in winning_bets:
                if 'profit_loss' in record:
                    win_profits.append(record['profit_loss'])
                elif 'overall_roi' in record and 'total_stake' in record:
                    roi = record['overall_roi'] / 100
                    win_profits.append(record['total_stake'] * roi)
                elif 'profit' in record:
                    win_profits.append(record['profit'])
                elif 'total_expected_value' in record:
                    win_profits.append(record['total_expected_value'])
                else:
                    win_profits.append(0.0)
            avg_win = sum(win_profits) / win_count
        
        avg_loss = 0.0
        if loss_count > 0:
            loss_profits = []
            for record in losing_bets:
                if 'profit_loss' in record:
                    loss_profits.append(abs(record['profit_loss']))
                elif 'overall_roi' in record and 'total_stake' in record:
                    roi = record['overall_roi'] / 100
                    loss_profits.append(abs(record['total_stake'] * roi))
                elif 'profit' in record:
                    loss_profits.append(abs(record['profit']))
                elif 'total_expected_value' in record:
                    loss_profits.append(abs(record['total_expected_value']))
                else:
                    loss_profits.append(0.0)
            avg_loss = sum(loss_profits) / loss_count
        
        profit_loss_ratio = avg_win / avg_loss if avg_loss > 0 else 0
        commission_ratio = (total_commission / abs(total_profit_loss)) * 100 if total_profit_loss != 0 else 0
        
        # 标签绩效
        tag_performance = {}
        for record in filtered_history:
            # 获取标签，如果没有标签则尝试基于记录类型创建
            tags = record.get('tags', [])
            if not tags:
                if 'type' in record:
                    tags = [record['type']]
                else:
                    tags = ['默认']
            
            for tag in tags:
                if tag not in tag_performance:
                    tag_performance[tag] = {"count": 0, "profit": 0.0, "wins": 0}
                
                # 计算该标签下的利润
                if 'profit_loss' in record:
                    profit = record.get('profit_loss', 0.0)
                elif 'overall_roi' in record and 'total_stake' in record:
                    roi = record['overall_roi'] / 100
                    profit = record['total_stake'] * roi
                elif 'profit' in record:
                    profit = record['profit']
                elif 'total_expected_value' in record:
                    profit = record['total_expected_value']
                else:
                    profit = 0.0
                
                tag_performance[tag]["count"] += 1
                tag_performance[tag]["profit"] += profit
                
                # 确定结果
                if profit > 0:
                    tag_performance[tag]["wins"] += 1
        
        # 计算标签胜率
        for tag in tag_performance:
            tag_performance[tag]["win_rate"] = (tag_performance[tag]["wins"] / tag_performance[tag]["count"]) * 100
        
        # 策略绩效
        strategy_performance = {}
        for record in filtered_history:
            # 获取策略类型
            strategy = record.get('strategy_type', 'unknown')
            if strategy == 'unknown' and 'type' in record:
                strategy = record['type']
            
            if strategy not in strategy_performance:
                strategy_performance[strategy] = {"count": 0, "profit": 0.0, "wins": 0}
            
            # 计算该策略的利润
            if 'profit_loss' in record:
                profit = record.get('profit_loss', 0.0)
            elif 'overall_roi' in record and 'total_stake' in record:
                roi = record['overall_roi'] / 100
                profit = record['total_stake'] * roi
            elif 'profit' in record:
                profit = record['profit']
            elif 'total_expected_value' in record:
                profit = record['total_expected_value']
            else:
                profit = 0.0
            
            strategy_performance[strategy]["count"] += 1
            strategy_performance[strategy]["profit"] += profit
            
            # 确定结果
            if profit > 0:
                strategy_performance[strategy]["wins"] += 1
        
        # 计算策略胜率
        for strategy in strategy_performance:
            strategy_performance[strategy]["win_rate"] = (strategy_performance[strategy]["wins"] / strategy_performance[strategy]["count"]) * 100
        
        return {
            'total_bets': total_bets,
            'total_profit_loss': total_profit_loss,
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'profit_loss_ratio': profit_loss_ratio,
            'commission_ratio': commission_ratio,
            'total_commission': total_commission,
            'tag_performance': tag_performance,
            'strategy_performance': strategy_performance,
            'filtered_history': filtered_history
        }