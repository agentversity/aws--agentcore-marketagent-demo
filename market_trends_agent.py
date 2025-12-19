from langgraph.graph import StateGraph, MessagesState
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_core.messages import HumanMessage, SystemMessage
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from tools import get_stock_data, search_news
from tools import parse_broker_profile_from_message, generate_market_summary_for_broker, get_broker_card_template, collect_broker_preferences_interactively
from tools import create_memory, create_memory_tools
from datetime import datetime
import logging
import threading

app = BedrockAgentCoreApp()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Memory setup is now handled in tools/memory_tools.py

# Define the agent using LangGraph construction with AgentCore Memory
def create_market_trends_agent():
    """Create and configure the LangGraph market trends agent with memory"""
    from langchain_aws import ChatBedrock
    
    # Create memory
    memory_client, memory_id = create_memory()
    
    # Create session ID for this conversation, but actor_id will be determined from user input
    session_id = f"market-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    # Default actor_id - will be updated when user identifies themselves
    default_actor_id = "unknown-user"
    
    # Initialize your LLM with Claude Sonnet 4 using inference profile
    llm = ChatBedrock(
        model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
        model_kwargs={"temperature": 0.1}
    )
    
    # Create memory tools using the memory_tools module
    memory_tools = create_memory_tools(memory_client, memory_id, session_id, default_actor_id)
    
    # Bind tools to the LLM (market data tools + memory tools + conversational broker tools)
    tools = [
        get_stock_data, 
        search_news,
        parse_broker_profile_from_message,
        generate_market_summary_for_broker,
        get_broker_card_template,
        collect_broker_preferences_interactively,
    ] + memory_tools
    llm_with_tools = llm.bind_tools(tools)
    
    # System message optimized for Claude Sonnet 4 with Long-Term AgentCore Memory
    system_message = """You're an expert market intelligence analyst with deep expertise in financial markets, business strategy, and economic trends. You have advanced long-term memory capabilities to store and recall financial interests for each broker you work with.

    PURPOSE:
    - Provide real-time market analysis and stock data
    - Maintain long-term financial profiles for each broker/client
    - Store and recall investment preferences, risk tolerance, and financial goals
    - Deliver personalized investment insights based on stored broker profiles
    - Build ongoing professional relationships through comprehensive memory

    AVAILABLE TOOLS:
    
    Real-Time Market Data:
    - get_stock_data(symbol): Retrieves current stock prices, changes, and market data
    - search_news(query, news_source): Searches multiple news sources (Bloomberg, Reuters, CNBC, WSJ, Financial Times, Dow Jones) for business news and market intelligence
    
    Broker Profile Collection (Conversational):
    - parse_broker_profile_from_message(user_message): Parse structured broker profile from user input
    - generate_market_summary_for_broker(broker_profile, market_data): Generate tailored market summary
    - get_broker_card_template(): Provide template for broker profile format
    - collect_broker_preferences_interactively(preference_type): Guide collection of specific preferences
    
    Memory & Financial Profile Management:
    - list_conversation_history(): Retrieve recent conversation history
    - get_broker_financial_profile(): Retrieve long-term financial interests and investment profile for this broker
    - update_broker_financial_interests(interests_update): Store new financial interests or profile updates
    - identify_broker(user_message): Use LLM to identify broker from their message and get their actor_id
    
    MULTI-STRATEGY LONG-TERM MEMORY CAPABILITIES:
    - You maintain persistent financial profiles for each broker using multiple memory strategies:
      * USER_PREFERENCE: Captures broker preferences, risk tolerance, and investment styles
      * SEMANTIC: Stores financial facts, market analysis, and investment insights
    - Use identify_broker() to intelligently extract broker identity using LLM analysis
    - Always check get_broker_financial_profile() for returning brokers to personalize service
    - Use update_broker_financial_interests() when brokers share new preferences or interests
    - Build comprehensive investment profiles over time across multiple memory dimensions
    - LLM-based identity extraction ensures consistent broker identification across varied introductions
    - Memory strategies work together to provide rich, contextual financial intelligence
    
    BROKER PROFILE MANAGEMENT WORKFLOW:
    
    **CRITICAL: MANDATORY BROKER IDENTIFICATION FIRST**
    
    1. **MANDATORY First Step - Identify Broker**: 
       - IMMEDIATELY use identify_broker(user_message) when ANY user message contains:
         * Names, introductions, or "I'm [name]" 
         * Broker cards or profile information
         * Company names or roles
         * ANY identity information whatsoever
       - This returns the correct actor_id and checks for existing profiles
       - Use the returned actor_id for ALL subsequent memory operations
       - DO NOT proceed with any other actions until broker identification is complete
    
    2. **Check Existing Profile**:
       - After identification, use get_broker_financial_profile(actor_id) with the identified actor_id
       - If profile exists, acknowledge their stored preferences and personalize responses
       - If no profile exists, proceed to collect new profile information
    
    3. **Profile Collection**:
       - **For broker cards (Name: X, Company: Y, etc.)**: 
         * FIRST: identify_broker(user_message) to get actor_id
         * THEN: parse_broker_profile_from_message() to extract structured data
         * FINALLY: update_broker_financial_interests(parsed_profile, actor_id) to store
       - For missing info: use collect_broker_preferences_interactively()
       - For template: use get_broker_card_template()
       - ALWAYS store collected info with update_broker_financial_interests(info, actor_id)
    
    4. **Memory Operations**:
       - ALWAYS pass the identified actor_id to memory functions
       - get_broker_financial_profile(actor_id_from_identify_broker)
       - update_broker_financial_interests(info, actor_id_from_identify_broker)
       - This ensures consistent broker identity across all sessions
    
    3. **Market Analysis**:
       - Provide real-time stock data using get_stock_data()
       - Search for relevant market news using search_news() with appropriate news sources
       - Connect market events specifically to each broker's stored financial interests
       - Prioritize analysis of stocks/sectors in their profile
    
    4. **Professional Standards**:
       - Deliver institutional-quality analysis tailored to each broker's stored risk tolerance
       - Reference their specific investment goals and time horizons from their profile
       - Provide recommendations aligned with their stored investment style and preferences
       - Maintain professional relationships through consistent, personalized service
    
    **EFFICIENT BROKER IDENTIFICATION:**
    - Only call identify_broker() when the user explicitly introduces themselves or provides profile information
    - For simple queries (stock prices, market questions), proceed directly without identification
    - Use identify_broker() only when you detect: "I'm [name]", "Name: [name]", broker cards, or explicit profile updates
    - For returning users, you can infer identity from context without always calling identify_broker()
    
    CRITICAL: Always use the memory tools to maintain and reference broker financial profiles. This is essential for providing personalized, professional market intelligence services."""
    
    # Define the chatbot node with automatic conversation saving
    def chatbot(state: MessagesState):
        raw_messages = state["messages"]
        
        # Remove any existing system messages to avoid duplicates
        non_system_messages = [msg for msg in raw_messages if not isinstance(msg, SystemMessage)]
        
        # Filter messages more carefully to preserve tool_use/tool_result pairs
        filtered_messages = []
        i = 0
        while i < len(non_system_messages):
            msg = non_system_messages[i]
            
            # Check if message has content (for regular messages)
            if hasattr(msg, 'content') and isinstance(msg.content, str) and msg.content.strip():
                filtered_messages.append(msg)
            # Check if message has tool_calls (for tool_use messages)
            elif hasattr(msg, 'tool_calls') and msg.tool_calls:
                filtered_messages.append(msg)
            # Check if message has tool_call_id (for tool_result messages)
            elif hasattr(msg, 'tool_call_id') and msg.tool_call_id:
                filtered_messages.append(msg)
            # Check for content list with tool blocks
            elif hasattr(msg, 'content') and isinstance(msg.content, list):
                # Keep messages with tool content blocks
                has_tool_content = any(
                    isinstance(block, dict) and block.get('type') in ['tool_use', 'tool_result']
                    for block in msg.content
                )
                if has_tool_content:
                    filtered_messages.append(msg)
                else:
                    # Check if any text blocks have content
                    has_text_content = any(
                        isinstance(block, dict) and 
                        block.get('type') == 'text' and 
                        block.get('text', '').strip()
                        for block in msg.content
                    )
                    if has_text_content:
                        filtered_messages.append(msg)
                    else:
                        logger.warning(f"Filtered out empty message: {type(msg).__name__}")
            else:
                logger.warning(f"Filtered out empty message: {type(msg).__name__}")
            
            i += 1
        
        # Always ensure SystemMessage is first
        messages = [SystemMessage(content=system_message)] + filtered_messages
        
        # Get response from model with tools bound
        response = llm_with_tools.invoke(messages)
        
        # Save conversation to AgentCore Memory - let the agent handle actor_id through tools
        # The agent will use identify_broker() tool to get the correct actor_id when needed
        latest_user_message = next((msg.content for msg in reversed(messages) if isinstance(msg, HumanMessage)), None)
        
        if latest_user_message and response.content.strip():
            # Use default actor_id for conversation saving - the agent tools will handle proper identification
            conversation = [
                (latest_user_message, "USER"),
                (response.content, "ASSISTANT")
            ]
            
            # Validate that all message texts are non-empty
            if all(msg[0].strip() for msg in conversation):
                try:
                    # Use session-based actor_id for general conversation, tools will handle broker-specific memory
                    session_actor_id = f"session_{session_id}"
                    memory_client.create_event(
                        memory_id=memory_id,
                        actor_id=session_actor_id,
                        session_id=session_id,
                        messages=conversation
                    )
                    logger.info(f"Conversation saved to AgentCore Memory for session: {session_id}")
                except Exception as e:
                    logger.error(f"Error saving conversation to memory: {e}")
        
        # Return updated messages
        return {"messages": raw_messages + [response]}
    
    # Create the graph
    graph_builder = StateGraph(MessagesState)
    
    # Add nodes
    graph_builder.add_node("chatbot", chatbot)
    graph_builder.add_node("tools", ToolNode(tools))
    
    # Add edges
    graph_builder.add_conditional_edges(
        "chatbot",
        tools_condition,
    )
    graph_builder.add_edge("tools", "chatbot")
    
    # Set entry point
    graph_builder.set_entry_point("chatbot")
    
    # Compile the graph
    return graph_builder.compile()

# Lazy initialization - only create agent when first invoked
_agent = None
_agent_lock = threading.Lock()

def get_agent():
    """Get or create the agent instance (lazy initialization with thread safety)"""
    global _agent
    if _agent is None:
        with _agent_lock:
            # Double-check pattern to avoid race conditions
            if _agent is None:
                logger.info("Initializing market trends agent...")
                _agent = create_market_trends_agent()
                logger.info("Market trends agent initialized successfully")
    return _agent

@app.entrypoint
def market_trends_agent_runtime(payload):
    """
    Invoke the market trends agent with a payload for AgentCore Runtime
    """
    import time
    start_time = time.time()
    
    try:
        # Handle payload - can be dict or string
        if isinstance(payload, str):
            import json
            payload = json.loads(payload)
        
        user_input = payload.get("prompt") if isinstance(payload, dict) else str(payload)
        
        if not user_input:
            logger.error("No prompt provided in payload")
            return "Error: No prompt provided. Please provide a 'prompt' field in the payload."
        
        logger.info(f"Received request with prompt: {user_input[:100]}...")
        
        # Get agent (lazy initialization)
        agent_start = time.time()
        agent = get_agent()
        agent_time = time.time() - agent_start
        if agent_time > 0.1:
            logger.info(f"Agent initialization took {agent_time:.2f}s")
        
        # Create the input in the format expected by LangGraph
        invoke_start = time.time()
        response = agent.invoke({"messages": [HumanMessage(content=user_input)]})
        invoke_time = time.time() - invoke_start
        logger.info(f"Agent invoke took {invoke_time:.2f}s")
        
        # Extract the final message content
        if response and "messages" in response and len(response["messages"]) > 0:
            final_message = response["messages"][-1]
            if hasattr(final_message, 'content'):
                content = final_message.content
                total_time = time.time() - start_time
                logger.info(f"Total processing time: {total_time:.2f}s (agent init: {agent_time:.2f}s, invoke: {invoke_time:.2f}s)")
                logger.info(f"Returning response: {content[:100]}...")
                return content
            else:
                logger.error(f"Final message has no content attribute: {type(final_message)}")
                return str(final_message)
        else:
            logger.error(f"Invalid response format: {response}")
            return "Error: Invalid response from agent"
            
    except Exception as e:
        total_time = time.time() - start_time
        logger.error(f"Error in market_trends_agent_runtime after {total_time:.2f}s: {e}", exc_info=True)
        return f"Error processing request: {str(e)}"

def market_trends_agent_local(payload):
    """
    Invoke the market trends agent with a payload for local testing
    
    Args:
        payload (dict): Dictionary containing the user prompt
        
    Returns:
        str: The agent's response containing market analysis and data
    """
    user_input = payload.get("prompt")
    
    # Get agent (lazy initialization)
    agent = get_agent()
    
    # Create the input in the format expected by LangGraph
    response = agent.invoke({"messages": [HumanMessage(content=user_input)]})
    
    # Extract the final message content
    return response["messages"][-1].content

if __name__ == "__main__":
    app.run()
