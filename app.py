import streamlit as st
import pandas as pd
from utils import speech_to_text, text_to_query, filter_dataframe, SPEECH_AVAILABLE, GEMINI_AVAILABLE, clean_input_query
import os

# Title and project info
st.title("Speech-to-SQL: Voice-Enabled Natural Language Interface for Excel Data Querying")
st.subheader("Using Gemini AI for Natural Language Processing")
st.write("**Project By:** Amit Kumar")
st.write("**Submitted to:** Rajendra Kachhwaha")
st.write("**Team:** TechieHelp")

# Status
if not SPEECH_AVAILABLE:
    st.warning("Speech recognition not available. Voice input disabled.")
if not GEMINI_AVAILABLE:
    st.warning("Gemini API not available. Using rule-based NLP.")

# Load data
if os.path.exists('data.xlsx'):
    df = pd.read_excel('data.xlsx', sheet_name='students')
else:
    st.error("data.xlsx not found. Please ensure the file exists.")
    st.stop()

st.write("### Sample Data Preview:")
st.dataframe(df.head())

# File upload option
uploaded_file = st.file_uploader("Upload your Excel file (optional)", type=['xlsx'])
if uploaded_file is not None:
    df = pd.read_excel(uploaded_file)
    st.write("Uploaded data preview:")
    st.dataframe(df.head())

# Function to process query (generate code only)
def process_query(query):
    if query:
        st.session_state['last_query'] = query
        try:
            query_code = text_to_query(query)
            
            # Handle INVALID QUERY response
            if query_code == "INVALID QUERY":
                st.session_state['error'] = "Invalid or incomplete query. Please specify required information (e.g., 'marks above 80', 'students from CSE')"
                st.session_state['query_code'] = None
                st.session_state['filtered_df'] = None
                return
            
            # Handle validation errors (None response)
            if query_code is None:
                st.session_state['error'] = "Please specify a number in your query (e.g., 'marks above 80')"
                st.session_state['query_code'] = None
                st.session_state['filtered_df'] = None
                return
            
            st.session_state['query_code'] = query_code
            st.session_state['error'] = None
            st.session_state['filtered_df'] = None  # Clear previous results
        except Exception as e:
            st.session_state['error'] = str(e)
            st.session_state['query_code'] = None
            st.session_state['filtered_df'] = None
    else:
        st.session_state['last_query'] = None
        st.session_state['query_code'] = None
        st.session_state['filtered_df'] = None
        st.session_state['error'] = None

# Function to execute query
def execute_query():
    if 'query_code' in st.session_state and st.session_state['query_code']:
        try:
            filtered_df = filter_dataframe(df, st.session_state['query_code'])
            st.session_state['filtered_df'] = filtered_df
            st.session_state['execution_error'] = None
        except Exception as e:
            st.session_state['execution_error'] = str(e)
            st.session_state['filtered_df'] = None

# Handle voice input from previous run
if 'voice_query' in st.session_state:
    st.session_state['query_text'] = st.session_state['voice_query']
    del st.session_state['voice_query']
    # Trigger processing
    process_query(st.session_state['query_text'])

# Text input with callback
def on_text_change():
    process_query(st.session_state['query_text'])

query_text = st.text_input("Enter your natural language query:", key='query_text', on_change=on_text_change)

# Voice input
if SPEECH_AVAILABLE and st.button("Use Voice Input"):
    with st.spinner("Listening..."):
        voice_query = speech_to_text()
    if voice_query:
        st.success(f"Voice recognized: {voice_query}")
        st.session_state['voice_query'] = voice_query
        st.rerun()
    else:
        st.error("Could not recognize speech. Please try again.")

# Display results if available
if 'last_query' in st.session_state and st.session_state['last_query']:
    st.write("### Recognized Query:")
    st.write(st.session_state['last_query'])
    
    # Show errors first
    if 'error' in st.session_state and st.session_state['error']:
        st.error(f"⚠️ {st.session_state['error']}")
    
    if 'query_code' in st.session_state and st.session_state['query_code']:
        st.write("### Generated SQL Query:")
        st.code(st.session_state['query_code'], language="sql")
        
        # Run Query button
        if st.button("Run Query"):
            execute_query()
            
        # Show execution results
        if 'filtered_df' in st.session_state and st.session_state['filtered_df'] is not None:
            st.write("### Query Results:")
            st.dataframe(st.session_state['filtered_df'])
            st.write(f"Number of results: {len(st.session_state['filtered_df'])}")
        elif 'execution_error' in st.session_state and st.session_state['execution_error']:
            st.error(f"Execution error: {st.session_state['execution_error']}")
    
    elif not ('error' in st.session_state and st.session_state['error']):
        st.warning("Query not understood. Please try rephrasing.")
    else:
        st.warning("Query not understood. Please try rephrasing.")

# Footer
st.write("---")
st.write("Built with Streamlit, Pandas, SpeechRecognition, and Google Gemini AI.")