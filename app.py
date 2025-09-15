import streamlit as st
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage
from WorkFlow.graph import create_rcm_graph

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="RCM Healthcare Chatbot",
    page_icon="🏥",
    layout="centered"
)

# Custom CSS for better chat styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .chat-scroll {
        max-height: 60vh;
        overflow-y: auto;
        padding-right: 10px;
        margin-bottom: 1rem;
    }
    .user-message {
        background-color: #007bff;
        color: white;
        padding: 12px 16px;
        border-radius: 18px 18px 4px 18px;
        margin: 8px 0 8px auto;
        max-width: 70%;
        text-align: right;
        word-break: break-word;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        line-height: 1.4;
    }
    .bot-message {
        background-color: #f8f9fa;
        color: #212529;
        padding: 12px 16px;
        border-radius: 18px 18px 18px 4px;
        margin: 8px auto 8px 0;
        max-width: 70%;
        text-align: left;
        word-break: break-word;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        line-height: 1.5;
        white-space: pre-wrap;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }
    .bot-message strong {
        font-weight: bold;
    }
    .bot-message em {
        font-style: italic;
    }
    .input-row {
        display: flex;
        gap: 10px;
        align-items: flex-end;
        margin-top: 1rem;
    }
    .stTextArea textarea {
        min-height: 48px;
        font-size: 1.1rem;
    }
    .stButton button {
        font-size: 1.1rem;
        padding: 0.5rem 1.5rem;
    }
    .dataframe {
        border-collapse: collapse;
        margin: 10px 0;
        font-size: 0.9rem;
        width: 100%;
        max-width: 100%;
        overflow-x: auto;
    }
    .dataframe th {
        background-color: #f8f9fa;
        border: 1px solid #dee2e6;
        padding: 8px 12px;
        text-align: left;
        font-weight: bold;
    }
    .dataframe td {
        border: 1px solid #dee2e6;
        padding: 6px 12px;
        text-align: left;
    }
    .dataframe tr:nth-child(even) {
        background-color: #f8f9fa;
    }
    .dataframe tr:hover {
        background-color: #e9ecef;
    }
</style>
""", unsafe_allow_html=True)

def initialize_session_state():
    if 'messages' not in st.session_state:
        st.session_state.messages = []



def main():
    initialize_session_state()
    st.markdown('<h1 class="main-header">🏥 RCM Healthcare Chatbot</h1>', unsafe_allow_html=True)

    # Chat container
    chat_container = st.container()
    with chat_container:
        st.markdown('<div class="chat-scroll">', unsafe_allow_html=True)
        # Display chat messages
        for msg_idx, message in enumerate(st.session_state.messages):
            if message["role"] == "user":
                st.markdown(f'<div class="user-message">{message["content"]}</div>', unsafe_allow_html=True)
            else:
                # Render bot message with markdown formatting
                with st.container():
                    st.markdown(f'<div class="bot-message">', unsafe_allow_html=True)
                    
                    # Preprocess content to add styling for insight generation
                    content = message["content"]
                    if "**ANSWER:**" in content:
                        # This is insight generation content - add styling to the main answer
                        lines = content.split('\n')
                        styled_lines = []
                        answer_found = False
                        
                        for line in lines:
                            if line.strip().startswith('**ANSWER:**'):
                                styled_lines.append(line)
                                answer_found = True
                            elif answer_found and line.strip().startswith('**'):
                                # End of answer section, reset flag
                                answer_found = False
                                styled_lines.append(line)
                            elif answer_found and line.strip():
                                # This is the answer content - wrap it in styled span
                                styled_lines.append(f'<span style="color: #1f77b4; font-size: 1.1em; font-weight: bold;">{line}</span>')
                            else:
                                styled_lines.append(line)
                        
                        # Render the styled content
                        st.markdown('\n'.join(styled_lines), unsafe_allow_html=True)
                    else:
                        # Regular content - render normally
                        st.markdown(content)
                    
                    # Display data table if available
                    if isinstance(message, dict) and message.get("has_data") and message.get("data") is not None:
                        st.markdown("**Data Table:**")
                        # Show all rows with all columns in an interactive table
                        st.dataframe(message["data"], use_container_width=True, height=400)
                        
                        # Show row count and download option
                        row_count = len(message['data'])
                        row_count_str = "{:,}".format(row_count) if row_count else "0"
                        st.markdown("*Total rows: " + row_count_str + "*")
                        csv = message["data"].to_csv(index=False)
                        st.download_button(
                            label="📥 Download dataset (" + row_count_str + " rows)",
                            data=csv,
                            file_name="rcm_data_export.csv",
                            mime="text/csv",
                            key=f"download_btn_{msg_idx}"
                        )
                    
                    st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        # Input row at the bottom
        with st.form(key="chat_form", clear_on_submit=True):
            input_col, button_col = st.columns([5,1])
            user_input = input_col.text_area(
                "Type your message...",
                height=48,
                placeholder="Ask about RCM processes, claims, eligibility, or billing..."
            )
            send_button = button_col.form_submit_button("Send")

            if send_button and user_input.strip():
                st.session_state.messages.append({"role": "user", "content": user_input})
                with st.spinner("Processing your request..."):
                    try:
                        # Use default model and temperature
                        graph = create_rcm_graph()
                        # Use consistent thread ID but clear old task data
                        config = {"configurable": {"thread_id": "user_session"}}
                        inputs = {"messages": [HumanMessage(content=user_input)]}
                        result = graph.invoke(inputs, config)
                        
                        # Debug: Print what's in the result
                        print(f"[APP] Result keys: {list(result.keys())}")
                        print(f"[APP] Redshift results: {result.get('redshift_results', 'NOT_FOUND')}")
                        print(f"[APP] Final response: {result.get('final_response', 'NOT_FOUND')}")
                        
                        # Check for final response from insight generation first
                        final_response = result.get("final_response")
                        if final_response:
                            # Check for data from various sources
                            aggregated_data = result.get("aggregated_data", [])
                            snowflake_results = result.get("snowflake_results", {})
                            redshift_results = result.get("redshift_results", {})
                            message_content = final_response
                            
                            # Check if this is actually a multi-task scenario
                            main_task_queue = result.get("main_task_queue", [])
                            total_tasks = len(main_task_queue)
                            
                            # Handle multi-task data display (only if more than 1 task)
                            if total_tasks > 1 and aggregated_data and len(aggregated_data) > 0:
                                message_content += "\n\n---\n\n**📊 Retrieved Data (Multiple Sources):**\n\n"
                                
                                for i, task_data in enumerate(aggregated_data):
                                    data = task_data.get("data")
                                    task_description = task_data.get("task_description", "Task " + str(i+1))
                                    
                                    if data is not None and hasattr(data, 'empty') and not data.empty:
                                        data_rows = len(data)
                                        data_cols = len(data.columns)
                                        message_content += "**" + task_description + ":**\n"
                                        data_rows_str = "{:,}".format(data_rows) if data_rows else "0"
                                        message_content += "Rows: " + data_rows_str + " | Columns: " + str(data_cols) + "\n\n"
                                
                                # Store message with multi-task data
                                st.session_state.messages.append({
                                    "role": "assistant", 
                                    "content": message_content,
                                    "has_data": True,
                                    "data": aggregated_data[0].get("data") if aggregated_data else None,  # Show first dataset
                                    "aggregated_data": aggregated_data
                                })
                            
                            # Handle Redshift results (primary data source)
                            elif redshift_results and redshift_results.get("status") == "success":
                                data = redshift_results.get("data")
                                if data is not None and hasattr(data, 'empty') and not data.empty:
                                    # Add data summary to message content
                                    data_rows = len(data)
                                    data_cols = len(data.columns)
                                    message_content += "\n\n---\n\n**📊 Retrieved Data:**\n"
                                    data_rows_str = "{:,}".format(data_rows) if data_rows else "0"
                                    message_content += "Rows: " + data_rows_str + " | Columns: " + str(data_cols) + "\n\n"
                                
                                # Store message with Redshift data
                                st.session_state.messages.append({
                                    "role": "assistant", 
                                    "content": message_content,
                                    "has_data": redshift_results.get("status") == "success",
                                    "data": data if 'data' in locals() and not data.empty else None
                                })
                            
                            # Handle single task data display (backward compatibility for Snowflake)
                            elif snowflake_results and snowflake_results.get("status") == "success":
                                data = snowflake_results.get("data")
                                if data is not None and hasattr(data, 'empty') and not data.empty:
                                    # Just mark that we have data, don't add summary to message content
                                    pass
                                
                                # Store message with enhanced content
                                st.session_state.messages.append({
                                    "role": "assistant", 
                                    "content": message_content,
                                    "has_data": snowflake_results.get("status") == "success",
                                    "data": data if 'data' in locals() and not data.empty else None
                                })
                            
                            # Handle aggregated data for single task (new logic)
                            elif aggregated_data and len(aggregated_data) == 1:
                                task_data = aggregated_data[0]
                                data = task_data.get("data")
                                task_description = task_data.get("task_description", "Data Analysis")
                                
                                if data is not None and hasattr(data, 'empty') and not data.empty:
                                    # Add task description to message content
                                    data_rows = len(data)
                                    data_cols = len(data.columns)
                                    message_content += "\n\n---\n\n**📊 " + task_description + ":**\n"
                                    data_rows_str = "{:,}".format(data_rows) if data_rows else "0"
                                    message_content += "Rows: " + data_rows_str + " | Columns: " + str(data_cols) + "\n\n"
                                
                                # Store message with single task data
                                st.session_state.messages.append({
                                    "role": "assistant", 
                                    "content": message_content,
                                    "has_data": True,
                                    "data": data if data is not None and not data.empty else None
                                })
                            
                            # No data case
                            else:
                                st.session_state.messages.append({
                                    "role": "assistant", 
                                    "content": message_content,
                                    "has_data": False
                                })
                        elif result and "messages" in result:
                            # Use the last AI message from the workflow
                            ai_response = result["messages"][-1].content
                            st.session_state.messages.append({"role": "assistant", "content": ai_response, "has_data": False})
                        else:
                            ai_response = "I apologize, but I encountered an issue processing your request. Please try again."
                            st.session_state.messages.append({"role": "assistant", "content": ai_response, "has_data": False})
                    except Exception as e:
                        # Check if it's a Snowflake-specific error
                        error_str = str(e)
                        if "snowflake" in error_str.lower() or "connection" in error_str.lower():
                            error_message = "I encountered a database connection error: " + error_str + ". Please check your Snowflake configuration."
                        elif "sql" in error_str.lower() or "query" in error_str.lower():
                            error_message = "I encountered a query error: " + error_str + ". Please try rephrasing your request."
                        else:
                            error_message = "I apologize, but I encountered an error: " + error_str
                        st.session_state.messages.append({"role": "assistant", "content": error_message, "has_data": False})
                st.rerun()

if __name__ == "__main__":
    main() 