import os
import json
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from coze_coding_utils.runtime_ctx.context import default_headers
from utils.helper.graph_helper import is_dev_env

from tools.rental_matching_tools import (
    publish_listing,
    search_listings,
    publish_rental_request,
    search_rental_requests,
    smart_match,
    get_listing_details
)
from tools.slot_extraction_tool import extract_rental_slots
from tools.hybrid_search_tool import hybrid_search

LLM_CONFIG = "config/agent_llm_config.json"

in_memory_checkpointer = None

# 开发环境默认使用内存记忆, 生产环境默认无记忆
if is_dev_env():
    in_memory_checkpointer = MemorySaver()

def build_agent(ctx=None):
    """
    Build and return the agent with InMemory persistence, Built-in SummarizationMiddleware,
    """
    workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    config_path = os.path.join(workspace_path, LLM_CONFIG)
    
    with open(config_path, 'r', encoding='utf-8') as f:
        cfg = json.load(f)
    
    api_key = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")
    base_url = os.getenv("COZE_INTEGRATION_MODEL_BASE_URL")
    
    llm = ChatOpenAI(
        model=cfg['config'].get("model", "doubao-seed-1-6-251015"),
        api_key=api_key,
        base_url=base_url,
        temperature=cfg['config'].get('temperature', 0.7),
        streaming=True,
        timeout=cfg['config'].get('timeout', 600),
        extra_body={
            "thinking": {
                "type": cfg['config'].get('thinking', 'disabled')
            }
        },
        default_headers=default_headers(ctx) if ctx else {}
    )
    
    tools = [
        publish_listing,
        search_listings,
        publish_rental_request,
        search_rental_requests,
        smart_match,
        get_listing_details,
        extract_rental_slots,
        hybrid_search
    ]
    
    global in_memory_checkpointer
    agent = create_agent(
        model=llm,
        system_prompt=cfg.get("sp"),
        tools=tools,
        checkpointer=in_memory_checkpointer
    )
    
    return agent