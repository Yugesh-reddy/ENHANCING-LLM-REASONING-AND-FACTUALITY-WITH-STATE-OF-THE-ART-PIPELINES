# self_consistency.py
import re
from collections import Counter
from typing import List, Dict, Tuple

def build_prompt(fewshot: str, question: str, extra_instruction: str) -> str:
    # Appends the instruction so the model ends with a parseable final answer line
    prompt = f"{fewshot.strip()}\n\nQ: {question.strip()}\nA: {extra_instruction}".strip()
    return prompt

ANSWER_PATTERNS = [
    re.compile(r"The answer is\s*[:\-]?\s*([^\n\.]+)", re.IGNORECASE),
    re.compile(r"Answer\s*[:\-]?\s*([^\n\.]+)", re.IGNORECASE),
]

def parse_final_answer(text: str) -> str:
    # Priority: explicit “The answer is X” then fallback to first standalone number or choice letter
    for pat in ANSWER_PATTERNS:
        m = pat.search(text)
        if m:
            ans = m.group(1).strip()
            return ans
    # Fallbacks: first integer/float or capital choice letter like (a)/(b)
    m_num = re.search(r"[-+]?\d+(\.\d+)?", text)
    if m_num:
        return m_num.group(0)
    m_choice = re.search(r"\(([a-eA-E])\)", text)
    if m_choice:
        return m_choice.group(1).lower()
    return text.strip().splitlines()[-1] if text.strip() else ""

def sample_paths(engine, prompt: str, n_paths: int, temperature: float, max_tokens: int) -> List[str]:
    paths = []
    for _ in range(n_paths):
        out = engine.generate(prompt, temperature=temperature, max_tokens=max_tokens)
        paths.append(out)
    return paths

def aggregate_answers(paths: List[str]) -> Tuple[str, Dict[str, int], List[str]]:
    parsed = [parse_final_answer(p) for p in paths]
    counts = Counter(parsed)
    most_common = counts.most_common(1)
    best = most_common[0][0] if most_common else ""
    return best, dict(counts), parsed

def run_self_consistency(engine, fewshot: str, question: str, instruction: str,
                         n_paths: int = 10, temperature: float = 0.7, max_tokens: int = 256):
    prompt = build_prompt(fewshot, question, instruction)
    paths = sample_paths(engine, prompt, n_paths, temperature, max_tokens)
    consensus, counts, parsed = aggregate_answers(paths)
    consistency = (counts.get(consensus, 0) / max(1, len(paths))) if paths else 0.0
    return {
        "prompt": prompt,
        "paths": paths,
        "parsed_answers": parsed,
        "consensus": consensus,
        "consistency": consistency,
        "counts": counts,
    }

def run_greedy_decoding(engine, fewshot: str, question: str, instruction: str, max_tokens: int = 256):
    """Run greedy decoding (temperature=0) for comparison with self-consistency"""
    prompt = build_prompt(fewshot, question, instruction)
    response = engine.generate(prompt, temperature=0.0, max_tokens=max_tokens)
    answer = parse_final_answer(response)
    return {
        "prompt": prompt,
        "response": response,
        "answer": answer
    }
