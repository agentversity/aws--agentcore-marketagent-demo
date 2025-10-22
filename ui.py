# ui.py
import gradio as gr
import boto3
import json
import os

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
        
        # Return in messages format for Gradio
        return history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": agent_response}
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
    
    return response['response'].read().decode('utf-8')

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
                avatar_images=("👤", "🤖")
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
