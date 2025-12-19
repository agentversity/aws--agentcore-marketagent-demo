# ui.py
import gradio as gr
import boto3
import json
import os
import re

# Load agent ARN (your agent is already deployed)
def load_agent_arn():
    """Load the deployed agent ARN"""
    if os.path.exists('.agent_arn'):
        with open('.agent_arn', 'r') as f:
            return f.read().strip()
    else:
        # Fallback for development - you can set your agent ARN here
        return "arn:aws:bedrock:us-east-1:YOUR_ACCOUNT:agent-runtime/marketstockagent"

# Initialize boto3 client
client = boto3.client('bedrock-agentcore', region_name='us-east-1')

def clean_response(response_text):
    """
    Clean and format agent response for better UI display
    - Convert literal \n strings to actual newlines
    - Remove excessive newlines and whitespace
    - Preserve markdown formatting
    - Make text more readable
    """
    if not response_text:
        return ""
    
    # Handle various escape scenarios for newlines
    # Convert literal \n strings (escaped newlines) to actual newlines
    cleaned = response_text
    
    # Try to decode if it's a JSON-encoded string
    try:
        if cleaned.startswith('"') and cleaned.endswith('"'):
            cleaned = json.loads(cleaned)
    except:
        pass
    
    # Replace escaped newlines with actual newlines (handle multiple escape levels)
    cleaned = cleaned.replace('\\\\n', '\n')  # Double-escaped
    cleaned = cleaned.replace('\\n', '\n')    # Single-escaped
    
    # Also handle other escape sequences that might appear
    cleaned = cleaned.replace('\\r\\n', '\n')  # Windows line endings
    cleaned = cleaned.replace('\\r', '\n')     # Old Mac line endings
    
    # Strip leading and trailing whitespace
    cleaned = cleaned.strip()
    
    # Replace multiple consecutive newlines (3+) with double newline
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    
    # Clean up spacing while preserving markdown structure
    lines = cleaned.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # Preserve markdown list items, headers, and code blocks
        is_markdown = (
            re.match(r'^\s*[-*•]\s+', line) or  # List items
            re.match(r'^#+\s+', line) or        # Headers
            re.match(r'^```', line) or          # Code blocks
            re.match(r'^\s*\*\*', line)         # Bold text
        )
        
        if is_markdown:
            # Clean extra spaces but preserve markdown structure
            line = re.sub(r' {2,}', ' ', line)
            cleaned_lines.append(line)
        else:
            # Clean multiple spaces for regular lines
            line = re.sub(r'[ \t]{2,}', ' ', line)
            cleaned_lines.append(line.rstrip())
    
    cleaned = '\n'.join(cleaned_lines)
    
    # Remove any remaining excessive newlines at start/end
    cleaned = cleaned.strip('\n')
    
    return cleaned

def chat_with_agent(message, history):
    """
    Send message to deployed agent and return response
    No changes to agent code needed!
    """
    try:
        AGENT_ARN = load_agent_arn()
        
        # Call your existing deployed agent
        response = client.invoke_agent_runtime(
            agentRuntimeArn=AGENT_ARN,
            payload=json.dumps({"prompt": message})
        )
        
        # Extract response
        agent_response = response['response'].read().decode('utf-8')
        
        # Clean and format the response for better display
        cleaned_response = clean_response(agent_response)
        
        # Return in messages format for Gradio
        return history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": cleaned_response}
        ]
        
    except Exception as e:
        return history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": f"Error: {str(e)}"}
        ]

# Create broker profile form (optional but useful)
def submit_profile(name, company, role, news_feed, interests, strategy, risk):
    """Submit broker profile to agent"""
    broker_card = f"""Name: {name}
Company: {company}
Role: {role}
Preferred News Feed: {news_feed}
Industry Interests: {interests}
Investment Strategy: {strategy}
Risk Tolerance: {risk}"""
    
    AGENT_ARN = load_agent_arn()
    response = client.invoke_agent_runtime(
        agentRuntimeArn=AGENT_ARN,
        payload=json.dumps({"prompt": broker_card})
    )
    
    agent_response = response['response'].read().decode('utf-8')
    return clean_response(agent_response)

def get_stock_price(symbol):
    """Quick stock lookup"""
    return chat_with_agent(f"Get me {symbol} stock price and recent performance", [])

def export_chat(history):
    """Export chat to text file"""
    if not history:
        return "No conversation to export"
    
    export_content = "Market Trends Agent Conversation Export\n"
    export_content += "=" * 50 + "\n\n"
    
    for msg in history:
        role = "You" if msg[0] == "user" else "Agent"
        content = msg[1]
        export_content += f"{role}: {content}\n\n"
    
    with open('market_trends_conversation.txt', 'w') as f:
        f.write(export_content)
    
    return "Conversation exported to market_trends_conversation.txt"

# Create Gradio interface
with gr.Blocks(theme=gr.themes.Soft(), title="Market Trends Agent") as demo:
    gr.Markdown("# 📈 Market Trends Agent")
    gr.Markdown("AI-Powered Financial Intelligence using Amazon Bedrock AgentCore")
    
    with gr.Tabs():
        # Tab 1: Chat Interface
        with gr.Tab("💬 Chat"):
            chatbot = gr.Chatbot(
                label="Market Intelligence Assistant",
                height=500,
                type="messages",
                # Stock market themed avatars
                # User: Investor/Trader, Bot: Stock Analyst AI
                avatar_images=(
                    "https://api.dicebear.com/7.x/avataaars/svg?seed=Investor&backgroundColor=3b82f6&clothingColor=1e40af",
                    "https://api.dicebear.com/7.x/bottts/svg?seed=StockAnalyst&backgroundColor=10b981&style=circle"
                ),
                show_copy_button=True,
                bubble_full_width=False,
                render_markdown=True  # Enable markdown rendering for better formatting
            )
            
            with gr.Row():
                msg = gr.Textbox(
                    label="Your Question",
                    placeholder="Ask about stocks, market news, or financial analysis...",
                    scale=4
                )
                submit = gr.Button("Send", scale=1, variant="primary")
            
            # Quick action buttons
            gr.Markdown("### Quick Actions")
            with gr.Row():
                market_btn = gr.Button("📊 Market Overview")
                news_btn = gr.Button("📰 Latest News")
                tech_btn = gr.Button("💻 Tech Stocks")
                clear = gr.Button("🗑️ Clear Chat")
            
            # Chat functionality
            submit.click(chat_with_agent, [msg, chatbot], chatbot)
            msg.submit(chat_with_agent, [msg, chatbot], chatbot)
            
            # Quick actions - simplified approach
            def get_market_overview(history):
                return chat_with_agent("Give me today's market overview", history)
            
            def get_latest_news(history):
                return chat_with_agent("What are the top financial news today?", history)
            
            def analyze_tech_sector(history):
                return chat_with_agent("Analyze technology sector performance", history)
            
            market_btn.click(get_market_overview, chatbot, chatbot)
            news_btn.click(get_latest_news, chatbot, chatbot)
            tech_btn.click(analyze_tech_sector, chatbot, chatbot)
            clear.click(lambda: None, None, chatbot, queue=False)
        
        # Tab 2: Broker Profile
        with gr.Tab("👤 Broker Profile"):
            gr.Markdown("### Set Up Your Broker Profile")
            gr.Markdown("Fill in your information to receive personalized market analysis")
            
            with gr.Row():
                with gr.Column():
                    profile_name = gr.Textbox(label="Name", placeholder="John Doe")
                    profile_company = gr.Textbox(label="Company", placeholder="Morgan Stanley")
                    profile_role = gr.Textbox(label="Role", placeholder="Investment Advisor")
                    profile_news = gr.Dropdown(
                        label="Preferred News Feed",
                        choices=["Bloomberg", "Reuters", "WSJ", "CNBC", "Yahoo Finance", "Financial Times"],
                        value="Bloomberg"
                    )
                
                with gr.Column():
                    profile_interests = gr.Textbox(
                        label="Industry Interests",
                        placeholder="technology, healthcare, energy"
                    )
                    profile_strategy = gr.Dropdown(
                        label="Investment Strategy",
                        choices=["Growth", "Value", "Dividend", "Momentum", "ESG"],
                        value="Growth"
                    )
                    profile_risk = gr.Dropdown(
                        label="Risk Tolerance",
                        choices=["Conservative", "Moderate", "Aggressive"],
                        value="Moderate"
                    )
            
            submit_profile_btn = gr.Button("💾 Save Profile", variant="primary")
            profile_output = gr.Textbox(label="Agent Response", lines=5)
            
            submit_profile_btn.click(
                submit_profile,
                [profile_name, profile_company, profile_role, profile_news, 
                 profile_interests, profile_strategy, profile_risk],
                profile_output
            )
        
        # Tab 3: Stock Lookup
        with gr.Tab("📈 Stock Lookup"):
            gr.Markdown("### Quick Stock Price Lookup")
            
            with gr.Row():
                stock_symbol = gr.Textbox(label="Stock Symbol", placeholder="AAPL, GOOGL, MSFT", value="AAPL")
                stock_btn = gr.Button("Get Price", variant="primary")
            
            stock_output = gr.Textbox(label="Stock Information", lines=10)
            stock_btn.click(get_stock_price, stock_symbol, stock_output)
            
            gr.Markdown("### Examples:")
            gr.Markdown("- **AAPL**: Apple Inc.")
            gr.Markdown("- **MSFT**: Microsoft Corporation") 
            gr.Markdown("- **GOOGL**: Alphabet Inc.")
            gr.Markdown("- **TSLA**: Tesla Inc.")
        
        # Tab 4: Export
        with gr.Tab("📤 Export"):
            gr.Markdown("### Export Conversation")
            export_btn = gr.Button("📥 Export Chat History", variant="secondary")
            export_output = gr.Textbox(label="Export Status", lines=3)
            export_btn.click(export_chat, chatbot, export_output)
            
            gr.Markdown("### Export Format:")
            gr.Markdown("The conversation will be exported as a text file with all messages formatted for easy reading.")

# Launch the interface
if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",  # Makes it accessible on your network
        server_port=7860,
        share=True  # Creates a public URL for sharing!
    )
