# app_simple.py
import os
import streamlit as st
import pandas as pd
from dotenv import load_dotenv
import re

from engines import ChatGPTEngine, OllamaEngine
from self_consistency import run_self_consistency, run_greedy_decoding
from prompts import DEFAULT_COT_EXEMPLARS, INFER_INSTRUCTION, EXAMPLE_QUESTIONS

load_dotenv()

def normalize_answer(answer):
    """Normalize answer for flexible comparison"""
    if not answer:
        return ""
    
    # Convert to lowercase and strip
    normalized = str(answer).lower().strip()
    
    # Remove common prefixes/suffixes
    normalized = re.sub(r'^(the answer is|answer:|the|a)\s*', '', normalized)
    normalized = re.sub(r'\s*(place|position|st|nd|rd|th)\s*$', '', normalized)
    
    # Handle currency
    normalized = re.sub(r'^\$?(\d+\.?\d*)', r'\1', normalized)
    
    # Handle percentages and fractions
    normalized = re.sub(r'(\d+)\s*%', r'\1', normalized)
    normalized = re.sub(r'(\d+)/(\d+)', r'\1/\2', normalized)
    
    # Handle ordinal numbers
    ordinal_map = {
        'first': '1', 'second': '2', 'third': '3', 'fourth': '4', 'fifth': '5',
        '1st': '1', '2nd': '2', '3rd': '3', '4th': '4', '5th': '5'
    }
    for word, num in ordinal_map.items():
        normalized = normalized.replace(word, num)
    
    # Remove extra whitespace and punctuation
    normalized = re.sub(r'[^\w\s\./]', '', normalized)
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    
    return normalized

def answers_match(answer1, answer2):
    """Check if two answers are equivalent"""
    norm1 = normalize_answer(answer1)
    norm2 = normalize_answer(answer2)
    
    # Direct match
    if norm1 == norm2:
        return True
    
    # Check if one is contained in the other (for partial matches)
    if norm1 and norm2:
        if norm1 in norm2 or norm2 in norm1:
            return True
    
    # Handle decimal equivalents
    try:
        if '.' in norm1 or '.' in norm2:
            if float(norm1) == float(norm2):
                return True
    except:
        pass
    
    return False

st.set_page_config(page_title="Self-Consistency vs Greedy Decoding", page_icon="🧠", layout="wide")
st.title("🧠 Self-Consistency vs Greedy Decoding Comparison")
st.markdown("---")

with st.sidebar:
    st.header("⚙️ Configuration")
    
    st.subheader("🤖 Provider & Model")
    provider = st.radio("Provider", ["OpenAI ChatGPT", "Ollama"], index=0)
    if provider == "OpenAI ChatGPT":
        openai_model = st.selectbox("OpenAI model", 
                                   ["gpt-3.5-turbo", "gpt-4o-mini", "gpt-4"], 
                                   index=0,
                                   help="Weaker models show self-consistency benefits better")
    else:
        ollama_model = st.selectbox("Ollama model", 
                                   ["llama3.2:latest", "mistral:latest", "llama2:latest", "deepseek-r1:1.5b"],
                                   index=0,
                                   help="Different models show varying self-consistency benefits")
        ollama_url = st.text_input("Ollama base URL", value="http://localhost:11434")

    st.subheader("🎛️ Decoding Parameters")
    n_paths = st.number_input("# Reasoning Paths", min_value=3, max_value=20, value=10, step=1)
    temperature = st.slider("Temperature", min_value=0.1, max_value=1.5, value=0.8, step=0.1)
    max_tokens = st.number_input("Max tokens", min_value=64, max_value=512, value=200, step=32)

# Example question selection
st.subheader("📚 Select a Reasoning Challenge")
col1, col2 = st.columns([1, 2])

with col1:
    selected_example = st.selectbox(
        "Choose a predefined example",
        ["Custom"] + list(EXAMPLE_QUESTIONS.keys()),
        help="These examples are designed to show self-consistency benefits"
    )

with col2:
    if selected_example != "Custom":
        example_data = EXAMPLE_QUESTIONS[selected_example]
        st.success(f"✅ **Correct Answer:** {example_data['correct_answer']}")
        question = example_data["question"]
    else:
        question = ""

st.subheader("❓ Question")
if selected_example != "Custom":
    question = st.text_area("Question", value=question, height=100, 
                           help="You can edit the selected example or use it as-is")
else:
    question = st.text_area("Enter your own question", height=100, 
                           placeholder="Type a reasoning problem...")

st.markdown("---")
run_comparison = st.button("🚀 Run Comparison", type="primary")

if run_comparison:
    if not question.strip():
        st.error("❌ Please enter a question.")
        st.stop()

    if provider == "OpenAI ChatGPT":
        engine = ChatGPTEngine(model=openai_model)
    else:
        engine = OllamaEngine(model=ollama_model, base_url=ollama_url)

    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🎯 Greedy Decoding")
        st.caption("Single path, temperature=0")
        with st.spinner("Running greedy decoding..."):
            greedy_result = run_greedy_decoding(
                engine=engine,
                fewshot=DEFAULT_COT_EXEMPLARS,
                question=question,
                instruction=INFER_INSTRUCTION,
                max_tokens=int(max_tokens)
            )
        
        st.success(f"**Answer:** {greedy_result['answer']}")
        with st.expander("🔍 View reasoning", expanded=False):
            st.code(greedy_result["response"], language="markdown")
    
    with col2:
        st.subheader("🎲 Self-Consistency")
        st.caption(f"Majority vote from {n_paths} paths")
        with st.spinner("Sampling reasoning paths..."):
            sc_result = run_self_consistency(
                engine=engine,
                fewshot=DEFAULT_COT_EXEMPLARS,
                question=question,
                instruction=INFER_INSTRUCTION,
                n_paths=int(n_paths),
                temperature=float(temperature),
                max_tokens=int(max_tokens),
            )
        
        st.success(f"**Consensus Answer:** {sc_result['consensus']}")
        consistency_pct = sc_result['consistency']*100
        consensus_count = sc_result['counts'].get(sc_result['consensus'],0)
        
        # Add color coding for consistency
        if consistency_pct >= 70:
            st.info(f"🟢 **High Consistency:** {consistency_pct:.1f}% ({consensus_count}/{len(sc_result['parsed_answers'])})")
        elif consistency_pct >= 50:
            st.warning(f"🟡 **Medium Consistency:** {consistency_pct:.1f}% ({consensus_count}/{len(sc_result['parsed_answers'])})")
        else:
            st.error(f"🔴 **Low Consistency:** {consistency_pct:.1f}% ({consensus_count}/{len(sc_result['parsed_answers'])})")

    # Detailed Analysis Only
    st.markdown("---")
    st.subheader("📋 Detailed Analysis")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### 🆚 Method Comparison")
        # Show if answers differ with better formatting
        if not answers_match(greedy_result['answer'], sc_result['consensus']):
            st.error("⚠️ **Methods Disagree!**")
            st.write(f"🎯 **Greedy:** {greedy_result['answer']}")
            st.write(f"🎲 **Self-Consistency:** {sc_result['consensus']}")
            
            # Show which one might be correct if we have the expected answer
            if selected_example != "Custom":
                correct_answer = EXAMPLE_QUESTIONS[selected_example]['correct_answer']
                st.write(f"✅ **Expected:** {correct_answer}")
                
                if answers_match(greedy_result['answer'], correct_answer):
                    st.success("🎯 Greedy got it right!")
                elif answers_match(sc_result['consensus'], correct_answer):
                    st.success("🎲 Self-Consistency got it right!")
                else:
                    st.warning("❓ Neither method got the expected answer")
        else:
            st.success("✅ **Methods Agree!**")
            st.write(f"Both methods found: **{sc_result['consensus']}**")
            
            # Check if it matches expected answer
            if selected_example != "Custom":
                correct_answer = EXAMPLE_QUESTIONS[selected_example]['correct_answer']
                if answers_match(sc_result['consensus'], correct_answer):
                    st.success("🎉 Both methods got the correct answer!")
                else:
                    st.warning(f"❓ Expected: {correct_answer}, but both got: {sc_result['consensus']}")
    
    with col2:
        st.markdown("#### 📊 Answer Distribution")
        if sc_result['counts']:
            freq_df = pd.DataFrame([
                {
                    'Answer': ans, 
                    'Count': count, 
                    'Percentage': f"{(count/len(sc_result['parsed_answers']))*100:.1f}%",
                    'Status': '✅ Consensus' if ans == sc_result['consensus'] else '⚪ Other'
                }
                for ans, count in sorted(sc_result['counts'].items(), key=lambda x: x[1], reverse=True)
            ])
            st.dataframe(freq_df, hide_index=True)
    
    # Method Summary
    st.markdown("#### 🎯 Method Summary")
    summary_df = pd.DataFrame([
        {
            'Method': '🎯 Greedy Decoding', 
            'Answer': greedy_result['answer'], 
            'Confidence': '100%',
            'Description': 'Single deterministic path'
        },
        {
            'Method': '🎲 Self-Consistency', 
            'Answer': sc_result['consensus'], 
            'Confidence': f"{consistency_pct:.1f}%",
            'Description': f'Majority from {len(sc_result["paths"])} paths'
        }
    ])
    st.dataframe(summary_df, hide_index=True)

    # Show individual reasoning paths
    with st.expander(f"🔍 View All {len(sc_result['paths'])} Reasoning Paths", expanded=False):
        st.caption("Green ✅ indicates paths that agree with the consensus answer")
        
        # Group by answer for better organization
        paths_by_answer = {}
        for i, (path, ans) in enumerate(zip(sc_result["paths"], sc_result["parsed_answers"])):
            if ans not in paths_by_answer:
                paths_by_answer[ans] = []
            paths_by_answer[ans].append((i+1, path))
        
        for answer in sorted(paths_by_answer.keys(), key=lambda x: len(paths_by_answer[x]), reverse=True):
            is_consensus = answer == sc_result['consensus']
            icon = "✅" if is_consensus else "❌"
            count = len(paths_by_answer[answer])
            
            st.markdown(f"**{icon} Answer: {answer}** ({count} paths)")
            
            for path_num, path in paths_by_answer[answer]:
                with st.expander(f"Path {path_num}", expanded=False):
                    st.code(path, language="markdown")
            
            if answer != list(paths_by_answer.keys())[-1]:  # Don't add separator after last item
                st.markdown("---")
