import streamlit as st
import openai
import requests
import json
from typing import List, Dict, Tuple
import re
from dataclasses import dataclass
import time
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configure page
st.set_page_config(
    page_title="RAC - Retrieval Augmented Correction",
    page_icon="🔍",
    layout="wide"
)

@dataclass
class RACConfig:
    openai_model: str = "gpt-3.5-turbo"
    ollama_model: str = "llama3.2"
    max_retrieval_docs: int = 5
    temperature: float = 0.3

class SerperSearchSystem:
    """Handle document retrieval using Serper API"""
    
    def __init__(self):
        # Try to get API key from Streamlit secrets first, then from environment variables
        try:
            self.api_key = st.secrets.get("SERPER_API_KEY", "") or os.getenv("SERPER_API_KEY", "")
        except:
            self.api_key = os.getenv("SERPER_API_KEY", "")
        
        if not self.api_key:
            st.warning("⚠️ Serper API key not found. Please add it to your secrets or .env file.")
    
    def search_web(self, query: str, num_results: int = 5) -> List[Dict]:
        """Search web using Serper API"""
        if not self.api_key:
            return []
        
        try:
            url = "https://google.serper.dev/search"
            
            payload = json.dumps({
                "q": query,
                "num": num_results,
                "hl": "en",
                "gl": "us"
            })
            
            headers = {
                'X-API-KEY': self.api_key,
                'Content-Type': 'application/json'
            }
            
            response = requests.request("POST", url, headers=headers, data=payload, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                results = []
                
                # Process organic results
                for item in data.get('organic', [])[:num_results]:
                    results.append({
                        'title': item.get('title', ''),
                        'content': item.get('snippet', ''),
                        'url': item.get('link', ''),
                        'position': item.get('position', 0)
                    })
                
                return results
            else:
                st.error(f"Serper API error: {response.status_code}")
                return []
                
        except Exception as e:
            st.error(f"Search error: {e}")
            return []
    
    def retrieve_documents(self, query: str) -> str:
        """Retrieve and process documents for a query"""
        results = self.search_web(query)
        
        if not results:
            return "No relevant documents found."
        
        combined_content = ""
        for i, result in enumerate(results, 1):
            combined_content += f"Document {i} - {result['title']}:\n{result['content']}\n\n"
        
        # Truncate if too long (keep within reasonable token limits)
        if len(combined_content) > 4000:
            combined_content = combined_content[:4000] + "..."
        
        return combined_content

class LLMInterface:
    """Interface for both OpenAI and Ollama models"""
    
    def __init__(self, config: RACConfig):
        self.config = config
        
    def call_openai(self, prompt: str, system_prompt: str = "") -> str:
        """Call OpenAI API"""
        try:
            # Try to get API key from Streamlit secrets first, then from environment variables
            try:
                api_key = st.secrets.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
            except:
                api_key = os.getenv("OPENAI_API_KEY")
            
            client = openai.OpenAI(api_key=api_key)
            
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            
            response = client.chat.completions.create(
                model=self.config.openai_model,
                messages=messages,
                temperature=self.config.temperature,
                max_tokens=1500
            )
            
            return response.choices[0].message.content.strip()
        except Exception as e:
            st.error(f"OpenAI API error: {e}")
            return ""
    
    def call_ollama(self, prompt: str, system_prompt: str = "") -> str:
        """Call Ollama API"""
        try:
            url = "http://localhost:11434/api/generate"
            
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"
            
            payload = {
                "model": self.config.ollama_model,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "temperature": self.config.temperature,
                    "num_ctx": 4096,
                    "num_predict": 1024
                }
            }
            
            response = requests.post(url, json=payload, timeout=120)
            
            if response.status_code == 200:
                return response.json()["response"].strip()
            else:
                st.error(f"Ollama API error: {response.status_code}")
                return ""
        except Exception as e:
            st.error(f"Ollama connection error: {e}")
            return ""
    
    def generate(self, prompt: str, system_prompt: str = "", use_openai: bool = True) -> str:
        """Generate text using selected LLM"""
        if use_openai:
            return self.call_openai(prompt, system_prompt)
        else:
            return self.call_ollama(prompt, system_prompt)

class RACPipeline:
    """Main RAC pipeline implementation"""
    
    def __init__(self, config: RACConfig):
        self.config = config
        self.llm = LLMInterface(config)
        self.retrieval = SerperSearchSystem()
    
    def extract_atomic_facts(self, text: str, use_openai: bool = True) -> List[str]:
        """Extract atomic facts from text"""
        system_prompt = "You are an expert at breaking down complex text into atomic facts. Each fact should be a complete, standalone sentence without pronouns."
        
        prompt = f"""Please break down the following content into independent facts without pronouns (Do not use He, She, It...). Each fact should be a full sentence, one fact per line:

"{text}"

Facts:"""
        
        response = self.llm.generate(prompt, system_prompt, use_openai)
        
        # Parse the response to extract individual facts
        facts = []
        for line in response.split('\n'):
            line = line.strip()
            if line and not line.startswith('Facts:'):
                # Remove numbering if present
                fact = re.sub(r'^\d+\.\s*', '', line)
                fact = re.sub(r'^-\s*', '', fact)
                if fact and len(fact) > 10:  # Filter out very short responses
                    facts.append(fact)
        
        return facts
    
    def verify_facts(self, facts: List[str], retrieved_docs: str, question: str, use_openai: bool = True) -> List[str]:
        """Verify facts against retrieved documents"""
        facts_text = '\n'.join([f"Statement {i+1}: {fact}" for i, fact in enumerate(facts)])
        
        system_prompt = "You are a fact-checking expert. Carefully compare statements against the provided documents."
        
        prompt = f"""Question: {question}

Passage: "{retrieved_docs}"

Please verify the below statements based on the above passages. Label each as true, false, or not mentioned.

- True: The statement can be found in the passage with the same meaning
- False: The statement can be found in the passage but with different meaning
- Not Mentioned: The statement cannot be found in the passage

Statements:
{facts_text}

Output Format:
Statement 1: True
Statement 2: False
...

Answer:"""
        
        response = self.llm.generate(prompt, system_prompt, use_openai)
        
        # Parse verification results
        verification_results = []
        for line in response.split('\n'):
            line = line.strip()
            if ':' in line and 'statement' in line.lower():
                parts = line.split(':')
                if len(parts) >= 2:
                    result = parts[-1].strip().lower()
                    if result in ['true', 'false', 'not mentioned']:
                        verification_results.append(result)
        
        # Ensure we have results for all facts
        while len(verification_results) < len(facts):
            verification_results.append('not mentioned')
        
        return verification_results[:len(facts)]
    
    def correct_facts(self, facts: List[str], verification_results: List[str], 
                      retrieved_docs: str, question: str, use_openai: bool = True) -> List[str]:
        """Correct false facts using retrieved documents"""
        corrected_facts = []
        
        system_prompt = "You are a fact correction expert. Use the provided documents to correct false statements while keeping true statements unchanged."
        
        for i, (fact, verification) in enumerate(zip(facts, verification_results)):
            if verification == "false":
                # Correct the false fact
                prompt = f"""Question: {question}

Passage: "{retrieved_docs}"

The following statement is incorrect. Please correct it based on the passage. Provide only the corrected statement, nothing else.

Incorrect Statement: "{fact}"

Corrected Statement:"""
                
                corrected_fact = self.llm.generate(prompt, system_prompt, use_openai)
                corrected_facts.append(corrected_fact.strip())
            else:
                # Keep true or not mentioned facts
                corrected_facts.append(fact)
        
        return corrected_facts
    
    def revise_output(self, original_answer: str, corrected_facts: List[str], 
                      question: str, use_openai: bool = True) -> str:
        """Revise original output using corrected facts"""
        facts_text = '\n'.join([f"- {fact}" for fact in corrected_facts])
        
        system_prompt = "You are an expert editor. Revise the original answer to align with the verified facts while maintaining natural flow and readability."
        
        prompt = f"""Question: {question}

Original Answer: {original_answer}

Please revise the above answer to align with the following verified facts. Maintain natural flow and readability.

Verified Facts:
{facts_text}

Revised Answer:"""
        
        return self.llm.generate(prompt, system_prompt, use_openai)
    
    def process_with_rag(self, question: str, use_openai: bool = True) -> Dict:
        """Process question with RAG"""
        # Retrieve documents
        retrieved_docs = self.retrieval.retrieve_documents(question)
        
        # Generate initial answer with RAG
        system_prompt = "You are a helpful assistant. Answer questions based on the provided documents, keeping your response authentic to the source material."
        
        rag_prompt = f"""Answer the following question based on the provided documents. Keep your answer authentic to the source material.

Documents:
"{retrieved_docs}"

Question: {question}

Answer:"""
        
        initial_answer = self.llm.generate(rag_prompt, system_prompt, use_openai)
        
        # Extract atomic facts
        atomic_facts = self.extract_atomic_facts(initial_answer, use_openai)
        
        # Verify facts
        verification_results = self.verify_facts(atomic_facts, retrieved_docs, question, use_openai)
        
        # Correct false facts
        corrected_facts = self.correct_facts(atomic_facts, verification_results, retrieved_docs, question, use_openai)
        
        # Revise output
        final_answer = self.revise_output(initial_answer, corrected_facts, question, use_openai)
        
        return {
            'original_answer': initial_answer,
            'final_answer': final_answer,
            'atomic_facts': atomic_facts,
            'verification_results': verification_results,
            'corrected_facts': corrected_facts,
            'retrieved_docs': retrieved_docs
        }
    
    def process_without_rag(self, question: str, use_openai: bool = True) -> Dict:
        """Process question without RAG"""
        # Generate initial answer
        system_prompt = "You are a helpful assistant. Answer questions to the best of your knowledge."
        
        initial_answer = self.llm.generate(question, system_prompt, use_openai)
        
        # Retrieve documents for correction
        retrieved_docs = self.retrieval.retrieve_documents(question)
        
        # Extract atomic facts
        atomic_facts = self.extract_atomic_facts(initial_answer, use_openai)
        
        # Correct all facts (no verification step for non-RAG)
        system_prompt_correct = "You are a fact correction expert. Correct statements based on the provided documents. If a statement is already correct, keep it unchanged."
        
        corrected_facts = []
        for fact in atomic_facts:
            prompt = f"""Question: {question}

Documents: "{retrieved_docs}"

Correct the following statement based on the documents. If it's already correct, keep it as is.

Statement: "{fact}"

Corrected Statement:"""
            
            corrected_fact = self.llm.generate(prompt, system_prompt_correct, use_openai)
            corrected_facts.append(corrected_fact.strip())
        
        # Revise output
        final_answer = self.revise_output(initial_answer, corrected_facts, question, use_openai)
        
        return {
            'original_answer': initial_answer,
            'final_answer': final_answer,
            'atomic_facts': atomic_facts,
            'corrected_facts': corrected_facts,
            'retrieved_docs': retrieved_docs
        }

# Streamlit UI
def main():
    st.title("🔍 RAC: Retrieval Augmented Correction")
    st.markdown("*Enhanced with Serper Search API and Local Ollama Models*")
    
    # Sidebar configuration
    st.sidebar.header("⚙️ Configuration")
    
    # LLM Selection
    llm_choice = st.sidebar.selectbox(
        "Select LLM Provider:",
        ["OpenAI", "Ollama (Local)"],
        index=0
    )
    use_openai = llm_choice == "OpenAI"
    
    # Model selection based on provider
    if use_openai:
        openai_model = st.sidebar.selectbox(
            "OpenAI Model:",
            ["gpt-3.5-turbo", "gpt-4", "gpt-4-turbo-preview"],
            index=0
        )
    else:
        ollama_model = st.sidebar.selectbox(
            "Ollama Model:",
            ["llama3.2", "llama2", "deepseek-r1:1.5b", "mistral"],
            index=0
        )
    
    # RAG toggle
    use_rag = st.sidebar.checkbox("Use RAG (Retrieval Augmented Generation)", value=True)
    
    # Advanced settings
    with st.sidebar.expander("🔧 Advanced Settings"):
        temperature = st.slider("Temperature:", 0.0, 1.0, 0.3, 0.1)
        max_docs = st.slider("Max Retrieved Documents:", 1, 10, 5)
    
    # Create config
    config = RACConfig(
        openai_model=openai_model if use_openai else "gpt-3.5-turbo",
        ollama_model=ollama_model if not use_openai else "llama3.2",
        temperature=temperature,
        max_retrieval_docs=max_docs
    )
    
    # Check API keys - try secrets first, then environment variables
    def get_api_key(key_name):
        try:
            return st.secrets.get(key_name) or os.getenv(key_name)
        except:
            return os.getenv(key_name)
    
    if use_openai and not get_api_key("OPENAI_API_KEY"):
        st.error("❌ OpenAI API key not found. Please add it to your secrets or .env file.")
        return
    
    if not get_api_key("SERPER_API_KEY"):
        st.error("❌ Serper API key not found. Please add it to your secrets or .env file.")
        return
    
    # Initialize RAC pipeline
    try:
        rac = RACPipeline(config)
    except Exception as e:
        st.error(f"Failed to initialize RAC pipeline: {e}")
        return
    
    # Main interface
    st.header("📝 Input")
    
    # Example questions
    example_questions = [
        "Tell me about the biography of Albert Einstein",
        "What are the main causes of climate change?",
        "Explain the history of artificial intelligence",
        "What is the capital of Australia and its population?",
        "Describe the process of photosynthesis"
    ]
    
    selected_example = st.selectbox("Or choose an example question:", [""] + example_questions)
    
    question = st.text_area(
        "Enter your question or topic:",
        value=selected_example,
        placeholder="Tell me about the life of Albert Einstein...",
        height=100
    )
    
    col1, col2, col3 = st.columns([1, 1, 3])
    
    with col1:
        process_button = st.button("🚀 Process", type="primary")
    
    with col2:
        if st.button("🗑️ Clear"):
            st.rerun()
    
    if process_button and question:
        start_time = time.time()
        
        with st.spinner(f"Processing with {llm_choice} ({config.ollama_model if not use_openai else config.openai_model})..."):
            try:
                if use_rag:
                    results = rac.process_with_rag(question, use_openai)
                else:
                    results = rac.process_without_rag(question, use_openai)
                
                processing_time = time.time() - start_time
                
                # Display results
                st.header("📊 Results")
                
                # Performance metrics
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Processing Time", f"{processing_time:.2f}s")
                with col2:
                    st.metric("Atomic Facts", len(results['atomic_facts']))
                with col3:
                    if 'verification_results' in results:
                        false_facts = results['verification_results'].count('false')
                        st.metric("Facts Corrected", false_facts)
                    else:
                        st.metric("Mode", "Non-RAG")
                
                # Original vs Final Answer
                col1, col2 = st.columns(2)
                
                with col1:
                    st.subheader("🔴 Original Answer")
                    st.write(results['original_answer'])
                
                with col2:
                    st.subheader("✅ Corrected Answer")
                    st.write(results['final_answer'])
                
                # Detailed Analysis
                with st.expander("🔍 Detailed Analysis"):
                    
                    # Atomic Facts Analysis
                    st.subheader("📝 Atomic Facts")
                    for i, fact in enumerate(results['atomic_facts'], 1):
                        verification = results.get('verification_results', ['not verified'] * len(results['atomic_facts']))[i-1]
                        
                        if verification == 'true':
                            st.success(f"✅ **Fact {i}**: {fact}")
                        elif verification == 'false':
                            st.error(f"❌ **Fact {i}**: {fact}")
                        else:
                            st.info(f"❓ **Fact {i}**: {fact}")
                    
                    # Verification Results (RAG mode only)
                    if 'verification_results' in results:
                        st.subheader("🔍 Verification Results")
                        verification_summary = {
                            'true': results['verification_results'].count('true'),
                            'false': results['verification_results'].count('false'),
                            'not mentioned': results['verification_results'].count('not mentioned')
                        }
                        
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("✅ True", verification_summary['true'])
                        with col2:
                            st.metric("❌ False", verification_summary['false'])
                        with col3:
                            st.metric("❓ Not Mentioned", verification_summary['not mentioned'])
                    
                    # Corrected Facts
                    st.subheader("🛠️ Corrected Facts")
                    for i, (original, corrected) in enumerate(zip(results['atomic_facts'], results['corrected_facts']), 1):
                        if original != corrected:
                            st.warning(f"**Fact {i} - CORRECTED**")
                            st.text(f"Original:  {original}")
                            st.text(f"Corrected: {corrected}")
                        else:
                            st.text(f"Fact {i}: {corrected}")
                
                # Retrieved Documents
                with st.expander("📚 Retrieved Documents"):
                    st.subheader("Source Documents")
                    st.text_area("Retrieved Content:", results['retrieved_docs'], height=300)
                
            except Exception as e:
                st.error(f"Error processing request: {e}")
                st.exception(e)
    
    elif process_button and not question:
        st.warning("⚠️ Please enter a question or topic to process.")
    
    # Information section
    with st.expander("ℹ️ How RAC Works"):
        st.markdown("""
        **RAC (Retrieval Augmented Correction)** improves factual accuracy through:
        
        1. **🎯 Initial Generation**: Generate answer with or without RAG
        2. **⚛️ Atomic Fact Extraction**: Break down output into individual facts
        3. **🔍 Retrieval**: Find relevant documents using Serper API
        4. **✅ Verification**: Check facts against retrieved content (RAG mode only)
        5. **🛠️ Correction**: Fix incorrect facts using retrieved information
        6. **📝 Revision**: Generate final corrected output
        
        **Modes:**
        - **With RAG**: Uses verification to only correct false facts
        - **Without RAG**: Corrects all facts as many may be incorrect
        
        **Available Models:**
        - **OpenAI**: GPT-3.5-turbo, GPT-4
        - **Ollama**: llama3.2, llama2, deepseek-r1:1.5b, mistral
        """)
    
    

if __name__ == "__main__":
    main()
