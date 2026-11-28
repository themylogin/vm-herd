#!/bin/sh
set -e
claude=/opt/claude-agent-acp/lib/node_modules/@agentclientprotocol/claude-agent-acp/node_modules/@anthropic-ai/claude-agent-sdk-linux-x64/claude
"$claude" mcp remove --scope user vm-herd >/dev/null 2>&1 || true
"$claude" mcp add --scope user --transport http vm-herd http://backend:8000/mcp --header "Authorization: Bearer $MCP_BEARER"
exec /opt/codeg/codeg-server
