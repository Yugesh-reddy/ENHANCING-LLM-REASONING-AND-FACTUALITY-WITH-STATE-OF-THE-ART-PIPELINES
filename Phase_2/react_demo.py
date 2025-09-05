import streamlit as st
import requests
import json
import re
import time
from datetime import datetime
from typing import Dict, Optional
import os

# Load environment variables
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Page configuration
st.set_page_config(
    page_title="ReAct: Reasoning and Acting with LLMs",
    page_icon="🤖",
    layout="wide"
)

st.title("ReAct: Reasoning and Acting with LLMs")
st.markdown("""
This application demonstrates the **ReAct** paradigm with **real-time search capabilities**.
ReAct enables language models to generate both verbal reasoning traces and text actions
in an interleaved manner, allowing for genuine problem-solving on any topic.
""")

# Real search tools class
class RealSearchTools:
    @staticmethod
    def serper_search(query: str, api_key: str = None, max_results: int = 5) -> str:
        """Search using Serper (Google Search API) with improved relevance"""
        try:
            if not api_key:
                api_key = os.getenv('SERPER_API_KEY')
            
            if not api_key:
                return "❌ Serper API key not found. Please set SERPER_API_KEY in your .env file."
            
            url = "https://google.serper.dev/search"
            
            # Enhanced payload for better relevance
            payload = {
                "q": query,
                "num": max_results,
                "gl": "us",
                "hl": "en",
                "type": "search"
            }
            
            headers = {
                'X-API-KEY': api_key,
                'Content-Type': 'application/json'
            }
            
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                results = []
                
                # Extract answer box if available and relevant
                if data.get('answerBox'):
                    answer = data['answerBox'].get('answer') or data['answerBox'].get('snippet')
                    if answer and len(answer) > 10:
                        results.append(f"Direct answer: {answer}")
                
                # Extract knowledge graph if relevant
                if data.get('knowledgeGraph'):
                    kg = data['knowledgeGraph']
                    title = kg.get('title', '')
                    description = kg.get('description', '')
                    if title and description and any(word in query.lower() for word in title.lower().split()):
                        results.append(f"{title}: {description}")
                
                # Extract organic results with relevance filtering
                organic_results = data.get('organic', [])
                relevant_results = []
                
                # Keywords from the query for relevance checking
                query_keywords = set(query.lower().split())
                
                for result in organic_results[:max_results]:
                    title = result.get('title', '')
                    snippet = result.get('snippet', '')
                    
                    if title and snippet:
                        # Check relevance by looking for query keywords in title/snippet
                        content = f"{title} {snippet}".lower()
                        relevance_score = sum(1 for keyword in query_keywords if keyword in content)
                        
                        if relevance_score > 0:  # At least one keyword match
                            relevant_results.append({
                                'text': f"{title}. {snippet}",
                                'score': relevance_score
                            })
                
                # Sort by relevance and add to results
                relevant_results.sort(key=lambda x: x['score'], reverse=True)
                for item in relevant_results[:3]:  # Top 3 most relevant
                    results.append(item['text'])
                
                if results:
                    return f"Search results for '{query}': " + " | ".join(results)
                else:
                    return f"No relevant results found for '{query}'. Try rephrasing your search."
                    
            else:
                return f"Search API error (status: {response.status_code})"
                
        except Exception as e:
            return f"Search error: {str(e)}"
    
    @staticmethod
    def wikipedia_search(query: str) -> str:
        """Search Wikipedia API with improved relevance"""
        try:
            # Try direct page lookup first
            search_url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + requests.utils.quote(query.replace(" ", "_"))
            
            response = requests.get(search_url, timeout=10, headers={'User-Agent': 'ReAct-Demo/1.0'})
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('extract') and not data.get('type') == 'disambiguation':
                    title = data.get('title', query)
                    extract = data['extract']
                    
                    if len(extract) > 500:
                        extract = extract[:500] + "..."
                    
                    return f"Wikipedia: {title}. {extract}"
            
            # Fallback to search API
            return RealSearchTools._wikipedia_search_fallback(query)
                
        except Exception as e:
            return RealSearchTools._wikipedia_search_fallback(query)
    
    @staticmethod
    def _wikipedia_search_fallback(query: str) -> str:
        """Fallback Wikipedia search with better relevance"""
        try:
            search_url = "https://en.wikipedia.org/w/api.php"
            params = {
                'action': 'query',
                'format': 'json',
                'list': 'search',
                'srsearch': query,
                'srlimit': 3
            }
            
            response = requests.get(search_url, params=params, timeout=10, 
                                  headers={'User-Agent': 'ReAct-Demo/1.0'})
            
            if response.status_code == 200:
                data = response.json()
                pages = data.get('query', {}).get('search', [])
                
                if pages:
                    # Find most relevant page
                    query_words = query.lower().split()
                    best_match = None
                    best_score = 0
                    
                    for page in pages:
                        title = page.get('title', '').lower()
                        snippet = page.get('snippet', '').lower()
                        
                        score = sum(1 for word in query_words if word in title or word in snippet)
                        if score > best_score:
                            best_score = score
                            best_match = page
                    
                    if best_match:
                        title = best_match.get('title')
                        snippet = best_match.get('snippet', '').replace('<span class="searchmatch">', '').replace('</span>', '')
                        
                        return f"Wikipedia: {title}. {snippet}"
                
                return f"No relevant Wikipedia articles found for '{query}'"
            else:
                return f"Wikipedia search failed"
                
        except Exception as e:
            return f"Wikipedia search unavailable"
    
    @staticmethod
    def calculator(expression: str) -> str:
        """Enhanced calculator with more operations"""
        try:
            expression = expression.strip()
            import math
            
            # Replace common math expressions
            expression = re.sub(r'\bsqrt\(', 'math.sqrt(', expression)
            expression = re.sub(r'\bsin\(', 'math.sin(', expression)
            expression = re.sub(r'\bcos\(', 'math.cos(', expression)
            expression = re.sub(r'\btan\(', 'math.tan(', expression)
            expression = re.sub(r'\blog\(', 'math.log(', expression)
            expression = re.sub(r'\bpi\b', 'math.pi', expression)
            expression = re.sub(r'\be\b', 'math.e', expression)
            
            # Basic validation
            allowed_chars = set('0123456789+-*/.()emath, ')
            if not all(c in allowed_chars or c.isspace() for c in expression):
                return "Invalid characters in expression"
            
            result = eval(expression, {"__builtins__": {}, "math": math})
            return f"Calculation result: {expression} = {result}"
            
        except Exception as e:
            return f"Calculation error for '{expression}': {str(e)}"
    
    @staticmethod
    def get_current_info() -> str:
        """Get current date and time information"""
        now = datetime.now()
        return f"Today is {now.strftime('%A, %B %d, %Y at %I:%M %p')}"

# Sidebar configuration
with st.sidebar:
    st.header("About ReAct")
    st.markdown("""
    **ReAct** combines:
    - **Reasoning**: Model thinks through steps
    - **Acting**: Model performs actions
    - **Observing**: Model gets real-time feedback
    
    **Real Search Integration:**
    - 🔥 **Serper API** (Google Search)
    - 📖 Wikipedia API
    - 🧮 Math calculations
    - 📅 Current date awareness
    """)
    
    st.header("API Configuration")
    
    # Check if API key is loaded from .env
    env_key = os.getenv('SERPER_API_KEY')
    if env_key:
        st.success("✅ Serper API Key loaded from .env file!")
        st.info(f"Key: {env_key[:8]}...{env_key[-4:] if len(env_key) > 12 else env_key}")
    else:
        st.warning("⚠️ No SERPER_API_KEY found in .env file")
        serper_key = st.text_input("Serper API Key", type="password", 
                                  help="Get your free API key from serper.dev")
        
        if serper_key:
            os.environ['SERPER_API_KEY'] = serper_key
            st.success("✅ Serper API Key set manually!")

# Enhanced Ollama API call
def call_ollama_enhanced(prompt: str, system_prompt: str = None, model: str = "llama3.2", temperature: float = 0.1) -> str:
    """Enhanced Ollama API call with better parameters"""
    url = "http://localhost:11434/api/generate"
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "temperature": temperature,
        "options": {
            "num_predict": 400,
            "top_p": 0.9,
            "repeat_penalty": 1.1,
            "stop": ["Human:", "User:", "\n\nUser", "\n\nHuman"]
        }
    }
    
    if system_prompt:
        payload["system"] = system_prompt
    
    try:
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        
        result = response.json()
        return result.get('response', '').strip()
        
    except Exception as e:
        return f"❌ Ollama error: {str(e)}"

# Enhanced response parsing
def parse_react_response_enhanced(response: str) -> Dict[str, str]:
    """Enhanced parsing with multiple patterns"""
    if not response or len(response.strip()) < 5:
        return {"reasoning": "", "action": "", "action_input": ""}
    
    # Multiple parsing patterns
    patterns = [
        {
            "reasoning": r"(?:Thought|Think|Reasoning):\s*(.*?)(?=(?:Action|Act):|$)",
            "action": r"(?:Action|Act):\s*(.*?)(?=(?:Input|Arguments|\n):|$)",
            "action_input": r"(?:Input|Arguments):\s*(.*?)(?=\n|$)"
        },
        {
            "reasoning": r"(?:Thought|Think):\s*(.*?)(?=(?:Action|Act)|$)",
            "action": r"(?:Action|Act):\s*(\w+)",
            "action_input": r"(?:Input):\s*(.*?)(?=\n|$)"
        },
        {
            "reasoning": r"(?:Thought|Think|Reasoning):\s*(.*?)(?=(?:Action|Act))",
            "action": r"(?:Action|Act):\s*(\w+)\[(.*?)\]",
            "action_input": "inline"
        }
    ]
    
    for pattern_set in patterns:
        try:
            reasoning_match = re.search(pattern_set["reasoning"], response, re.DOTALL | re.IGNORECASE)
            reasoning = reasoning_match.group(1).strip() if reasoning_match else ""
            
            if pattern_set.get("action_input") == "inline":
                action_match = re.search(pattern_set["action"], response, re.DOTALL | re.IGNORECASE)
                if action_match:
                    action = action_match.group(1).strip().lower()
                    action_input = action_match.group(2).strip() if len(action_match.groups()) > 1 else ""
                else:
                    action = ""
                    action_input = ""
            else:
                action_match = re.search(pattern_set["action"], response, re.DOTALL | re.IGNORECASE)
                action_input_match = re.search(pattern_set["action_input"], response, re.DOTALL | re.IGNORECASE)
                
                action = action_match.group(1).strip().lower() if action_match else ""
                action_input = action_input_match.group(1).strip() if action_input_match else ""
            
            valid_actions = ["search", "wikipedia", "calculator", "current_info", "finish"]
            
            if action in valid_actions and (action_input or action == "current_info"):
                return {
                    "reasoning": reasoning,
                    "action": action,
                    "action_input": action_input
                }
                
        except Exception as e:
            continue
    
    # Final fallback
    for action_word in ["search", "wikipedia", "calculator", "current_info", "finish"]:
        if action_word in response.lower():
            pattern = rf"{action_word}[\s:\[]*([^\n\]]+)"
            match = re.search(pattern, response, re.IGNORECASE)
            if match:
                return {
                    "reasoning": response[:100] + "...",
                    "action": action_word,
                    "action_input": match.group(1).strip('[]"\'')
                }
    
    return {
        "reasoning": response,
        "action": "search",
        "action_input": response[:50]
    }

# **ENHANCED ACTION EXECUTION - RETURNS CLEAN, RELEVANT DATA**
def execute_action_enhanced(action: str, action_input: str, step_number: int) -> str:
    """Execute actions and return CLEAN, RELEVANT data"""
    if not action:
        return "No action specified"
    
    tools = RealSearchTools()
    action_lower = action.lower().strip()
    
    try:
        if action_lower == "search":
            if not action_input.strip():
                return "Search query cannot be empty"
            
            # Get search results
            result = tools.serper_search(action_input.strip())
            
            # Clean up the result for better processing
            clean_result = result.replace("Search results for", "Information about")
            clean_result = re.sub(r'https?://[^\s]+', '', clean_result)  # Remove URLs
            clean_result = re.sub(r'🔗\s*', '', clean_result)  # Remove link emojis
            clean_result = re.sub(r'\s+', ' ', clean_result)  # Clean up whitespace
            clean_result = clean_result.strip()
            
            return clean_result
                
        elif action_lower == "wikipedia":
            if not action_input.strip():
                return "Wikipedia query cannot be empty"
            
            result = tools.wikipedia_search(action_input.strip())
            clean_result = re.sub(r'https?://[^\s]+', '', result)
            clean_result = clean_result.strip()
            
            return clean_result
            
        elif action_lower == "calculator":
            if not action_input.strip():
                return "Calculation expression cannot be empty"
            
            result = tools.calculator(action_input.strip())
            return result
            
        elif action_lower == "current_info":
            result = tools.get_current_info()
            return result
            
        elif action_lower == "finish":
            return f"FINAL_ANSWER: {action_input}"
            
        else:
            return f"Unknown action '{action}'. Available: search, wikipedia, calculator, current_info, finish"
    
    except Exception as e:
        return f"Error executing {action}: {str(e)}"

# **INTELLIGENT ANSWER SYNTHESIZER - FOCUSES ON RELEVANCE**
def synthesize_intelligent_answer(react_history, user_input):
    """Create intelligent, natural answers with relevance checking"""
    
    # Extract all information gathered
    search_data = []
    calculations = []
    wikipedia_data = []
    
    for item in react_history:
        if item["type"] == "observation":
            content = item["content"]
            
            # Skip technical messages
            if any(skip in content.lower() for skip in ["error", "api", "cannot be empty", "unknown action"]):
                continue
                
            # Check if this is a final answer
            if "FINAL_ANSWER:" in content:
                return content.replace("FINAL_ANSWER:", "").strip()
            
            # Categorize information by type
            if "information about" in content.lower():
                # Extract search information and check relevance
                clean_info = re.sub(r'Information about[^:]*:', '', content, flags=re.IGNORECASE)
                clean_info = clean_info.strip()
                
                # Check if the information is relevant to the user query
                user_keywords = set(user_input.lower().split())
                info_words = set(clean_info.lower().split())
                relevance = len(user_keywords.intersection(info_words))
                
                if relevance > 0 and len(clean_info) > 20:
                    search_data.append(clean_info)
                    
            elif "wikipedia:" in content.lower():
                clean_wiki = re.sub(r'Wikipedia[^:]*:', '', content, flags=re.IGNORECASE)
                clean_wiki = clean_wiki.strip()
                
                # Check Wikipedia relevance
                user_keywords = set(user_input.lower().split())
                wiki_words = set(clean_wiki.lower().split())
                relevance = len(user_keywords.intersection(wiki_words))
                
                if relevance > 0 and len(clean_wiki) > 20:
                    wikipedia_data.append(clean_wiki)
                    
            elif "calculation result:" in content.lower():
                calculations.append(content.replace("Calculation result:", "").strip())
    
    # Now synthesize a natural, relevant answer
    if search_data or wikipedia_data:
        answer_parts = []
        
        # Choose appropriate opening based on query type
        if "what" in user_input.lower():
            answer_parts.append("Based on current information,")
        elif "who" in user_input.lower():
            answer_parts.append("According to available sources,")
        elif "when" in user_input.lower():
            answer_parts.append("From what I found,")
        elif "where" in user_input.lower():
            answer_parts.append("Location-wise,")
        elif "how" in user_input.lower():
            answer_parts.append("Here's what I discovered:")
        elif "latest" in user_input.lower() or "recent" in user_input.lower():
            answer_parts.append("Based on recent information,")
        else:
            answer_parts.append("Here's what I found:")
        
        # Combine search and Wikipedia data
        all_info = search_data + wikipedia_data
        
        if all_info:
            # Process and combine the information intelligently
            combined_info = ". ".join(all_info[:3])  # Use top 3 pieces of info
            
            # Split into sentences and clean up
            sentences = [s.strip() for s in combined_info.split('.') if len(s.strip()) > 15]
            
            # Filter for most relevant sentences
            relevant_sentences = []
            user_keywords = set(user_input.lower().split())
            
            for sentence in sentences:
                sentence_words = set(sentence.lower().split())
                relevance = len(user_keywords.intersection(sentence_words))
                if relevance > 0:
                    relevant_sentences.append(sentence)
            
            # Take top relevant sentences
            final_sentences = relevant_sentences[:3] if relevant_sentences else sentences[:3]
            
            if final_sentences:
                main_content = '. '.join(final_sentences)
                
                # Ensure proper ending
                if not main_content.endswith('.'):
                    main_content += '.'
                    
                answer_parts.append(main_content)
                
                # Add calculations if any
                if calculations:
                    calc_summary = ' '.join(calculations[:2])
                    answer_parts.append(f"Additionally, {calc_summary}")
                
                return ' '.join(answer_parts)
    
    # If no relevant information found
    return f"I searched for information about '{user_input}' but couldn't find relevant current information. The search may have returned unrelated results, or you might want to try rephrasing your question with different keywords."

# Model configuration
st.header("Model Configuration")

col1, col2, col3 = st.columns(3)

with col1:
    model_name = st.selectbox(
        "Select Model",
        ["llama3.2", "llama3.1", "mistral", "qwen2.5"],
        index=0
    )

with col2:
    temperature = st.slider(
        "Temperature",
        min_value=0.0,
        max_value=1.0,
        value=0.1,
        step=0.1
    )

with col3:
    max_iterations = st.slider(
        "Max ReAct Iterations",
        min_value=1,
        max_value=8,
        value=5,
        step=1
    )

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "react_history" not in st.session_state:
    st.session_state.react_history = []

# **ENHANCED SYSTEM PROMPT FOR RELEVANCE AND NATURAL RESPONSES**
current_date = datetime.now().strftime("%B %d, %Y")
dynamic_system_prompt = f"""You are an intelligent AI assistant that provides natural, human-like answers based on real-time search.

Today's date: {current_date}

AVAILABLE ACTIONS:
- search: Find current information on the web (use for ANY topic you don't know)
- wikipedia: Get encyclopedic knowledge
- calculator: Perform mathematical calculations  
- current_info: Get current date/time
- finish: Provide your final answer

FORMAT (follow exactly):
Thought: [your reasoning about what to do next]
Action: [exactly one of: search, wikipedia, calculator, current_info, finish]
Input: [the specific input for your chosen action]

CRITICAL INSTRUCTIONS FOR RELEVANCE:
1. ALWAYS search for information you don't immediately know
2. Use SPECIFIC search terms from the user's question
3. For questions about "latest" or "recent" events, search with current terms
4. NEVER mention tools, APIs, or technical processes in your final answer
5. When you finish, provide a natural, conversational answer
6. Synthesize information from multiple sources into coherent responses
7. Focus ONLY on information relevant to the user's specific question
8. If search results seem irrelevant, try rephrasing your search query

EXAMPLE:
User: "What are the latest tariffs on India?"
Thought: I need to search for recent tariff information specifically about India
Action: search  
Input: latest tariffs India trade 2024 2025

Your goal is to provide intelligent, well-researched answers that directly address the user's question."""

# Main interaction area
st.header("Ask Any Question")

example_questions = [
    "What are the latest tariffs on India?",
    "Who is the current CEO of Microsoft?", 
    "What is quantum computing and how does it work?",
    "What are the most recent developments in renewable energy?",
    "Explain the recent advances in cancer research",
    "What is the current population of Tokyo?"
]

col1, col2 = st.columns([3, 1])

with col1:
    user_input = st.text_input(
        "Enter any question:",
        placeholder="Ask about anything - current events, science, math, history..."
    )

with col2:
    selected_example = st.selectbox("Or try example:", [""] + example_questions)

if selected_example and selected_example != user_input:
    user_input = selected_example

if st.button("Submit", type="primary") or (user_input and user_input != st.session_state.get("last_input", "")):
    if user_input:
        st.session_state["last_input"] = user_input
        
        # Add user message
        st.session_state.messages.append({"role": "user", "content": user_input})
        
        # Reset ReAct history
        st.session_state.react_history = []
        
        with st.spinner("🔍 Researching your question..."):
            try:
                initial_prompt = f"""User Question: {user_input}

Today's date: {current_date}

This is an important question that requires accurate, relevant information. Search carefully and provide a natural answer.

Start with your first thought and action."""

                step_count = 0
                max_attempts = max_iterations
                final_answer = ""
                
                while step_count < max_attempts:
                    step_count += 1
                    
                    # Build context
                    if st.session_state.react_history:
                        context = f"User Question: {user_input}\n\nToday's date: {current_date}\n\n"
                        for item in st.session_state.react_history:
                            if item["type"] == "reasoning":
                                context += f"Thought: {item['content']}\n"
                            elif item["type"] == "action":
                                context += f"Action: {item['content']}\n"
                            elif item["type"] == "observation":
                                context += f"Observation: {item['content']}\n"
                        
                        if step_count >= max_attempts - 1:
                            context += f"\nNow synthesize all your research into a natural, intelligent final answer for: {user_input}"
                        else:
                            context += "\nNext step (continue researching if needed, or finish with your answer):"
                        prompt = context
                    else:
                        prompt = initial_prompt
                    
                    # Get response
                    response = call_ollama_enhanced(prompt, dynamic_system_prompt, model_name, temperature)
                    
                    if "error" in response.lower():
                        st.error(f"Model error: {response}")
                        break
                    
                    # Parse response
                    parsed = parse_react_response_enhanced(response)
                    
                    # Add reasoning
                    if parsed["reasoning"]:
                        st.session_state.react_history.append({
                            "type": "reasoning",
                            "content": parsed["reasoning"]
                        })
                    
                    # Execute action
                    if parsed["action"]:
                        action_content = f"{parsed['action']}: {parsed['action_input']}"
                        st.session_state.react_history.append({
                            "type": "action",
                            "content": action_content
                        })
                        
                        observation = execute_action_enhanced(parsed["action"], parsed["action_input"], step_count)
                        st.session_state.react_history.append({
                            "type": "observation",
                            "content": observation
                        })
                        
                        if parsed["action"] == "finish":
                            final_answer = parsed["action_input"]
                            break
                    else:
                        # Fallback search with user's exact query
                        observation = execute_action_enhanced("search", user_input, step_count)
                        st.session_state.react_history.append({
                            "type": "observation",
                            "content": observation
                        })
                
                # **SYNTHESIZE INTELLIGENT, RELEVANT ANSWER**
                if not final_answer:
                    final_answer = synthesize_intelligent_answer(st.session_state.react_history, user_input)
                
                # Final cleanup
                final_answer = re.sub(r'https?://[^\s]+', '', final_answer)
                final_answer = re.sub(r'🔗\s*', '', final_answer)
                final_answer = re.sub(r'\s+', ' ', final_answer).strip()
                
                st.session_state.messages.append({"role": "assistant", "content": final_answer})
                
            except Exception as e:
                error_msg = f"An error occurred while processing your question: {str(e)}"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})

# Display conversation
st.header("💬 Conversation")
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])

# Display ReAct process (optional)
if st.session_state.get("react_history") and st.checkbox("Show reasoning process"):
    st.header("🔍 Behind the Scenes")
    
    steps = []
    current_step = []
    for item in st.session_state.react_history:
        current_step.append(item)
        if item["type"] == "observation":
            steps.append(current_step)
            current_step = []
    
    if current_step:
        steps.append(current_step)
    
    for i, step in enumerate(steps):
        with st.expander(f"🔄 Step {i+1}", expanded=False):
            reasoning = next((item["content"] for item in step if item["type"] == "reasoning"), "")
            action = next((item["content"] for item in step if item["type"] == "action"), "")
            observation = next((item["content"] for item in step if item["type"] == "observation"), "")
            
            col1, col2, col3 = st.columns([1, 1, 2])
            
            with col1:
                st.markdown("**🤔 Thought**")
                st.markdown(reasoning if reasoning else "_No reasoning_")
            
            with col2:
                st.markdown("**⚡ Action**")
                st.code(action if action else "_No action_")
            
            with col3:
                st.markdown("**Observation**")
                st.markdown(observation if observation else "_No result_")


