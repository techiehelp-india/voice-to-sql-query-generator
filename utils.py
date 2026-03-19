import pandas as pd
import re
import os

try:
    import speech_recognition as sr
    SPEECH_AVAILABLE = True
except ImportError:
    SPEECH_AVAILABLE = False

try:
    import google.generativeai as genai
    genai.configure(api_key="AIzaSyAtAKJ3yY7M1NZ219U0Q-fmXecNQG73sGM")
    model = genai.GenerativeModel('gemini-pro')
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
# Word to number mapping
WORD_TO_NUMBER = {
    'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
    'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15,
    'sixteen': 16, 'seventeen': 17, 'eighteen': 18, 'nineteen': 19, 'twenty': 20,
    'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70,
    'eighty': 80, 'ninety': 90, 'hundred': 100
}

def convert_word_to_number(text):
    """
    Converts word numbers to digits.
    Example: "eighty" -> "80", "twenty five" -> "25"
    """
    text_lower = text.lower()
    
    # Check for direct word-to-number mapping
    if text_lower in WORD_TO_NUMBER:
        return str(WORD_TO_NUMBER[text_lower])
    
    # Check for compound numbers like "twenty five"
    words = text_lower.split()
    total = 0
    tens = 0
    
    for word in words:
        if word in WORD_TO_NUMBER:
            num = WORD_TO_NUMBER[word]
            if num == 100:
                total = (total + tens) * 100
                tens = 0
            elif num >= 20:
                tens = num
            else:
                tens += num
        else:
            if total + tens > 0:
                return str(total + tens)
    
    if total + tens > 0:
        return str(total + tens)
    
    return text  # Return original if no conversion possible

def clean_input_query(text):
    """
    Cleans and preprocesses input query.
    Converts word numbers to digits and normalizes text.
    """
    text_lower = text.lower().strip()
    
    # Convert word numbers to digits
    # Pattern: find word numbers in the text
    words = text_lower.split()
    processed_words = []
    
    for word in words:
        # Check if it's a number word
        if word in WORD_TO_NUMBER:
            processed_words.append(str(WORD_TO_NUMBER[word]))
        else:
            processed_words.append(word)
    
    result = ' '.join(processed_words)
    
    print(f"Cleaned input: {result}")
    return result

def fix_sql_query(sql_query, user_input):
    """
    Post-processes and fixes SQL queries from Gemini.
    Replaces incorrect placeholders with actual values.
    """
    # Check if it's an invalid query marker
    if "INVALID QUERY" in sql_query.upper():
        return "INVALID QUERY"
    
    user_input_lower = user_input.lower()
    
    # Fix incorrect department placeholders
    if "department = 'DEPARTMENT'" in sql_query or "department='DEPARTMENT'" in sql_query:
        # Extract department from user input
        dept_match = re.search(r'\b(cse|ece|me|mechanical|electronics|computer)\b', user_input_lower)
        if dept_match:
            dept = dept_match.group(1).upper()
            # Map common abbreviations
            if dept == 'COMPUTER':
                dept = 'CSE'
            elif dept == 'ELECTRONICS':
                dept = 'ECE'
            elif dept == 'MECHANICAL':
                dept = 'ME'
            sql_query = sql_query.replace("department = 'DEPARTMENT'", f"department = '{dept}'")
            sql_query = sql_query.replace("department='DEPARTMENT'", f"department='{dept}'")
    
    # Clean up and ensure semicolon
    sql_query = sql_query.strip()
    if not sql_query.endswith(';'):
        sql_query = sql_query + ';'
    
    print(f"Fixed SQL: {sql_query}")
    return sql_query

def speech_to_text():
    """
    Records audio from microphone and converts it to text using SpeechRecognition.
    Returns the recognized text or None if failed.
    """
    if not SPEECH_AVAILABLE:
        print("Speech recognition not available. Please install speech_recognition.")
        return None
    
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        print("Adjusting for ambient noise... Please wait.")
        recognizer.adjust_for_ambient_noise(source, duration=1)
        print("Listening... Speak your query now.")
        try:
            audio = recognizer.listen(source, timeout=10, phrase_time_limit=5)
            text = recognizer.recognize_google(audio, language='en-US')
            # Convert word numbers to digits
            text = clean_input_query(text)
            return text.lower()
        except sr.WaitTimeoutError:
            print("Listening timed out: No speech detected within 10 seconds.")
            return None
        except sr.UnknownValueError:
            print("Could not understand the audio.")
            return None
        except sr.RequestError as e:
            print(f"Could not request results from Google Speech Recognition service; {e}")
            return None
        except Exception as e:
            print(f"Error in speech recognition: {e}")
            return None

def text_to_query(nl_query):
    """
    Converts natural language query to SQL query.
    Falls back to rule-based if API fails.
    Returns a SQL query string OR "INVALID QUERY" if input is incomplete.
    """
    # Clean input first
    nl_query_clean = clean_input_query(nl_query)
    
    if not GEMINI_AVAILABLE:
        return fallback_text_to_query(nl_query_clean)
    
    try:
        prompt = f"""Convert this natural language query STRICTLY to a SQL SELECT query for a table 'students' with columns: id, name, marks, department.

CRITICAL RULES:
1. Return ONLY the SQL query, NO explanation
2. If query is INCOMPLETE (e.g., "marks above" without number), return: INVALID QUERY
3. If query has "more than", "above", "less than", "below" WITHOUT a number → INVALID QUERY
4. If department query without department value → INVALID QUERY
5. For complete queries, return SQL like: SELECT * FROM students WHERE marks > 80;
6. Use actual values from input, NOT placeholders

Query: {nl_query_clean}

Return ONLY:
- SQL query ending with semicolon, OR
- INVALID QUERY (if incomplete)"""
        response = model.generate_content(prompt)
        sql_query = response.text.strip()
        print(f"Gemini response: {sql_query}")
        
        # Check if Gemini correctly identified invalid query
        if "INVALID QUERY" in sql_query.upper():
            return "INVALID QUERY"
        
        # Fix any incorrect SQL
        if 'SELECT' in sql_query.upper():
            sql_query = fix_sql_query(sql_query, nl_query_clean)
            return sql_query
        else:
            # If Gemini didn't produce valid SQL, use fallback
            print("Gemini output not valid SQL, using fallback")
            return fallback_text_to_query(nl_query_clean)
    except Exception as e:
        print(f"Gemini API error: {e}")
        return fallback_text_to_query(nl_query_clean)

def validate_query(nl_query):
    """
    Validates if the query is complete and can be converted to SQL.
    
    Rules:
    - If query has "more than", "above", "less than", "below" → MUST have a number
    - If query has department keywords → must have department name
    - Otherwise return True for valid queries
    
    Returns: True if valid, False if invalid
    """
    nl_query_lower = nl_query.lower().strip()
    
    # Check for incomplete comparative queries
    if any(word in nl_query_lower for word in ['more than', 'above', 'greater than', 'less than', 'below', 'under', 'lower than']):
        # Must have a number
        if not re.search(r'\d+', nl_query_lower):
            print(f"Validation failed: Comparative query without number: {nl_query_lower}")
            return False
    
    # Check for incomplete department queries
    if any(word in nl_query_lower for word in ['from', 'department']):
        # Must have a department value
        dept_found = any(word in nl_query_lower for word in ['cse', 'ece', 'me', 'mechanical', 'electronics', 'computer', 'civil'])
        if not dept_found:
            print(f"Validation failed: Department query without value: {nl_query_lower}")
            return False
    
    return True

def fallback_text_to_query(nl_query):
    """
    Rule-based fallback for text_to_query. Converts to SQL.
    Returns SQL query or "INVALID QUERY" if input is incomplete.
    """
    nl_query_lower = nl_query.lower().strip()
    
    print(f"Fallback processing: {nl_query_lower}")
    
    # IMPORTANT: Validate query first
    if not validate_query(nl_query):
        print("Query validation failed")
        return "INVALID QUERY"

    # Show all students (only if no filter keywords)
    if re.search(r'\b(show|list|display|get)\b.*\b(all|students)\b', nl_query_lower):
        if not any(word in nl_query_lower for word in ['above', 'below', 'more', 'less', 'greater', 'score', 'marks', 'department', 'from', 'who']):
            print("Matched: Show all pattern")
            return "SELECT * FROM students;"

    # Pattern 1: "who score more than X" or "who scored more than X"
    match = re.search(r'(who\s+)?scor(ed?)?\s+(more than|greater than|above|over)\s+(\d+)', nl_query_lower)
    if match:
        value = int(match.group(4))
        print(f"Matched: Who scored more than {value}")
        return f"SELECT * FROM students WHERE marks > {value};"

    # Pattern 2: "who score less than X" or "who scored less than X"
    match = re.search(r'(who\s+)?scor(ed?)?\s+(less than|below|under|lower than)\s+(\d+)', nl_query_lower)
    if match:
        value = int(match.group(4))
        print(f"Matched: Who scored less than {value}")
        return f"SELECT * FROM students WHERE marks < {value};"

    # Pattern 3: "with marks above X" or "with marks more than X"
    match = re.search(r'(with\s+)?marks\s+(above|greater than|more than|over|>)\s+(\d+)', nl_query_lower)
    if match:
        value = int(match.group(3))
        print(f"Matched: Marks above {value}")
        return f"SELECT * FROM students WHERE marks > {value};"

    # Pattern 4: "with marks below X" or "with marks less than X"
    match = re.search(r'(with\s+)?marks\s+(below|less than|under|lower than|<)\s+(\d+)', nl_query_lower)
    if match:
        value = int(match.group(3))
        print(f"Matched: Marks below {value}")
        return f"SELECT * FROM students WHERE marks < {value};"

    # Pattern 5: Simple "above X" or "more than X" with context
    match = re.search(r'(above|more than|greater than|over)\s+(\d+)', nl_query_lower)
    if match and any(word in nl_query_lower for word in ['score', 'marks', 'student']):
        value = int(match.group(2))
        print(f"Matched: Above {value}")
        return f"SELECT * FROM students WHERE marks > {value};"

    # Pattern 6: Simple "below X" or "less than X" with context
    match = re.search(r'(below|less than|under|lower than)\s+(\d+)', nl_query_lower)
    if match and any(word in nl_query_lower for word in ['score', 'marks', 'student']):
        value = int(match.group(2))
        print(f"Matched: Below {value}")
        return f"SELECT * FROM students WHERE marks < {value};"

    # Pattern 7: Department patterns - MUST have a department value
    # Use word boundary regex to avoid matching 'me' in 'more' or 'the'
    if re.search(r'\bcse\b', nl_query_lower):
        print("Matched: Department CSE")
        return "SELECT * FROM students WHERE department = 'CSE';"
    elif re.search(r'\bece\b', nl_query_lower):
        print("Matched: Department ECE")
        return "SELECT * FROM students WHERE department = 'ECE';"
    elif re.search(r'\bme\b', nl_query_lower) and any(word in nl_query_lower for word in ['department', 'from', 'students']):
        # Only match 'ME' if it's clearly a department context
        print("Matched: Department ME")
        return "SELECT * FROM students WHERE department = 'ME';"
    elif re.search(r'\b(mechanical|electronics|computer|civil)\b', nl_query_lower):
        match = re.search(r'\b(mechanical|electronics|computer|civil)\b', nl_query_lower)
        dept = match.group(1).upper()
        # Map full names to abbreviations
        if dept == 'COMPUTER':
            dept = 'CSE'
        elif dept == 'ELECTRONICS':
            dept = 'ECE'
        elif dept == 'MECHANICAL':
            dept = 'ME'
        print(f"Matched: Department {dept}")
        return f"SELECT * FROM students WHERE department = '{dept}';"

    # Pattern 8: "department is X"
    match = re.search(r'department\s+(is|=|equals?)\s+([a-zA-Z]+)', nl_query_lower)
    if match:
        dept = match.group(2).upper()
        if dept in ['CSE', 'ECE', 'ME']:
            print(f"Matched: Department equals {dept}")
            return f"SELECT * FROM students WHERE department = '{dept}';"

    # If we get here with a query that has incomplete patterns, return INVALID
    if any(word in nl_query_lower for word in ['more', 'above', 'greater', 'less', 'below', 'under', 'from']):
        print("Incomplete query with comparison/department keywords but no values")
        return "INVALID QUERY"

    # Only default to all students if query is clearly looking for all students
    if re.search(r'\b(all|list|show|display|get)\b', nl_query_lower) and not any(word in nl_query_lower for word in ['where', 'above', 'below', 'more', 'less', 'marks', 'score', 'department']):
        print("Matched: Get all students")
        return "SELECT * FROM students;"

    # Default: return INVALID if no pattern matched
    print(f"No pattern matched for query: {nl_query_lower}")
    return "INVALID QUERY"

def execute_sql_query(df, sql_query):
    """
    Executes SQL query on pandas dataframe using SQLite.
    Supports SELECT WHERE queries.
    """
    try:
        import sqlite3
        
        # Create in-memory SQLite database
        conn = sqlite3.connect(':memory:')
        
        # Write dataframe to SQL
        df.to_sql('students', conn, index=False, if_exists='replace')
        
        # Execute query
        result_df = pd.read_sql_query(sql_query, conn)
        conn.close()
        
        return result_df
    except Exception as e:
        print(f"Error executing SQL query: {e}")
        return df  # Return original df on error

def filter_dataframe(df, query_code):
    """
    Executes SQL query on the dataframe.
    query_code is a SQL query string.
    """
    return execute_sql_query(df, query_code)