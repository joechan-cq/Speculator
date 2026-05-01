"""
自定义 Agent 示例

展示如何基于 BaseAnalystAgent 创建新的分析 Agent
"""

from typing import Optional, List
from ..base_analyst_agent import BaseAnalystAgent
from ..llm_client import LLMClient

# 自定义提示词示例
CUSTOM_PROMPT = """
你是一个专业的行业分析专家。

你的任务：
1. 分析指定行业的整体状况
2. 识别行业内的龙头企业
3. 分析行业资金流向
4. 评估行业估值水平
5. 给出投资建议

请充分利用可用的工具来获取数据，确保分析准确、全面。
"""


class IndustryAnalystAgent(BaseAnalystAgent):
    """
    行业分析 Agent 示例
    
    专注于行业层面的深度分析
    """
    
    name = "industry_analyst_agent"
    description = "行业分析专家 - 专注于行业层面的深度分析"
    system_prompt = CUSTOM_PROMPT
    
    # 行业分析需要更多工具调用
    max_iterations_default = 15
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: Optional[int] = None,
        enable_cache: bool = True,
        enable_mcp: Optional[bool] = None,
        mcp_servers: Optional[List[str]] = None,
    ):
        """
        初始化行业分析 Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数
            enable_cache: 是否启用缓存
            enable_mcp: 是否启用 MCP 工具
            mcp_servers: MCP Server 配置列表
        """
        if max_iterations is None:
            max_iterations = self.max_iterations_default
        
        super().__init__(
            llm_client=llm_client,
            max_iterations=max_iterations,
            enable_cache=enable_cache,
            enable_mcp=enable_mcp,
            mcp_servers=mcp_servers,
        )
    
    def analyze_industry(self, industry_name: str) -> str:
        """
        分析指定行业
        
        Args:
            industry_name: 行业名称
        
        Returns:
            分析报告
        """
        task = f"请全面分析 {industry_name} 行业，包括行业现状、龙头企业、资金流向、估值水平和投资建议"
        return self.run(task)


# 使用示例
if __name__ == "__main__":
    # 创建行业分析 Agent
    agent = IndustryAnalystAgent()
    
    # 分析新能源行业
    report = agent.analyze_industry("新能源")
    print(report)
