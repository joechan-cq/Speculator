"""
MCP 配置

MCP Server 配置统一由 config/config.yaml 的 mcp.servers 节点管理。
系统启动时 SystemInitializer.init_mcp_clients() 读取配置并连接所有
enabled 的 Server，工具自动注入 global_tool_loader。

config.yaml 示例：
    mcp:
      enabled: true
      servers:
        duckduckgo:
          enabled: true
          command: duckduckgo-mcp-server
          args: [--transport, sse]
          port: 8555        # 有 port 时走 SSE，否则走 stdio

新增 MCP Server 只需在 config.yaml 添加一节，无需修改任何 Python 代码。
"""
