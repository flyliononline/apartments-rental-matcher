"""
Slot extraction tool for rental domain.
Uses LLM to extract structured slot information from user messages.
"""
import os
import json
from typing import Optional, Dict, Any
from langchain.tools import tool, ToolRuntime
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from coze_coding_utils.runtime_ctx.context import default_headers

# Define the slot model
class RentalSlots(BaseModel):
    """Extracted rental-related slot information."""
    # Location
    location: Optional[str] = Field(None, description="Desired location (e.g., city, district)")
    # Budget
    budget_min: Optional[float] = Field(None, description="Minimum budget per month")
    budget_max: Optional[float] = Field(None, description="Maximum budget per month")
    # Property type
    property_type: Optional[str] = Field(None, description="Type of property (apartment, house, condo, etc.)")
    # Room count
    room_count: Optional[int] = Field(None, description="Number of rooms desired")
    # Bathroom count
    bathroom_count: Optional[int] = Field(None, description="Number of bathrooms desired")
    # Area
    area_sqm: Optional[float] = Field(None, description="Desired area in square meters")
    # Amenities
    amenities: Optional[Dict[str, Any]] = Field(None, description="Required amenities (e.g., wifi, parking)")
    # Dates
    move_in_date: Optional[str] = Field(None, description="Desired move-in date (YYYY-MM-DD)")
    move_out_date: Optional[str] = Field(None, description="Desired move-out date (YYYY-MM-DD)")
    # Intent
    intent: Optional[str] = Field(None, description="User intent: publish_listing, search_listings, publish_request, search_requests, smart_match, general_question")

# Load LLM config from agent config
def get_llm(ctx=None):
    """Create LLM instance using agent configuration."""
    workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    config_path = os.path.join(workspace_path, "config/agent_llm_config.json")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        cfg = json.load(f)
    
    api_key = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")
    base_url = os.getenv("COZE_INTEGRATION_MODEL_BASE_URL")
    
    llm = ChatOpenAI(
        model=cfg['config'].get("model", "doubao-seed-1-6-251015"),
        api_key=api_key,
        base_url=base_url,
        temperature=cfg['config'].get('temperature', 0.7),
        streaming=False,
        timeout=cfg['config'].get('timeout', 600),
        extra_body={
            "thinking": {
                "type": cfg['config'].get('thinking', 'disabled')
            }
        },
        default_headers=default_headers(ctx) if ctx else {}
    )
    return llm

# Create output parser
parser = JsonOutputParser(pydantic_object=RentalSlots)

# Create prompt template
prompt_template = ChatPromptTemplate.from_messages([
    ("system", """You are a rental information extraction assistant. Extract structured slot information from the user's message.
Focus on rental-related entities: location, budget, property type, room count, bathroom count, area, amenities, dates, and intent.
If a slot is not mentioned, leave it as null.
Return a valid JSON object matching the schema.

{format_instructions}"""),
    ("human", "{user_message}")
])

@tool
def extract_rental_slots(user_message: str, runtime: ToolRuntime = None) -> str:
    """
    Extract rental-related slot information from user message.
    
    Args:
        user_message: The user's input text.
    
    Returns:
        A JSON string containing extracted slots.
    """
    try:
        ctx = runtime.context if runtime else None
        llm = get_llm(ctx)
        
        # Format prompt
        prompt = prompt_template.format_prompt(
            user_message=user_message,
            format_instructions=parser.get_format_instructions()
        )
        
        # Invoke LLM
        response = llm.invoke(prompt.to_messages())
        
        # Parse JSON
        parsed = parser.parse(response.content)
        
        # Convert to string
        return json.dumps(parsed, ensure_ascii=False, indent=2)
    
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)