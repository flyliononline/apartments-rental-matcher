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
        streaming=True,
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
def extract_rental_slots(user_message: str, runtime: ToolRuntime = None) -> dict:
    """
    Extract rental-related slot information from user message.
    
    Args:
        user_message: The user's input text.
    
    Returns:
        A dictionary containing extracted slots.
    """
    try:
        ctx = runtime.context if runtime else None
        llm = get_llm(ctx)
        
        # Format prompt
        prompt = prompt_template.format_prompt(
            user_message=user_message,
            format_instructions=parser.get_format_instructions()
        )
        
        # Invoke LLM with streaming (required by integration)
        messages = prompt.to_messages()
        full_content = ""
        for chunk in llm.stream(messages):
            content = None
            if hasattr(chunk, 'content'):
                content = chunk.content
            elif isinstance(chunk, str):
                content = chunk
            else:
                # Try to get content attribute
                try:
                    content = chunk.content
                except AttributeError:
                    # Fallback to string representation
                    content = str(chunk)
            
            # Handle case where content might be a list (multimodal)
            if isinstance(content, list):
                # Extract text parts
                text_parts = []
                for item in content:
                    if isinstance(item, dict) and item.get('type') == 'text':
                        text_parts.append(item.get('text', ''))
                    elif isinstance(item, str):
                        text_parts.append(item)
                content = ''.join(text_parts)
            elif content is None:
                content = ""
            
            full_content += content
        
        # Parse JSON
        parsed = parser.parse(full_content)
        
        # Ensure we return a dictionary, not a Pydantic model or string
        if hasattr(parsed, 'model_dump'):
            # It's a Pydantic model instance
            return parsed.model_dump()
        else:
            # It's already a dictionary
            return parsed
    
    except Exception as e:
        # Return error as dictionary, not JSON string
        return {"error": str(e)}