# prompts.py
DEFAULT_COT_EXEMPLARS = """Q: There are 15 trees in the grove. Grove workers will plant trees in the grove today. After they are done, there will be 21 trees. How many trees did the grove workers plant today?
A: We start with 15 trees. Later we have 21 trees. The difference must be the number of trees they planted. So, they must have planted 21 - 15 = 6 trees. The answer is 6.

Q: If there are 3 cars in the parking lot and 2 more cars arrive, how many cars are in the parking lot?
A: There are 3 cars in the parking lot already. 2 more arrive. Now there are 3 + 2 = 5 cars. The answer is 5.

Q: Leah had 32 chocolates and her sister had 42. If they ate 35, how many pieces do they have left in total?
A: Leah had 32 chocolates and Leah’s sister had 42. That means there were originally 32 + 42 = 74 chocolates. 35 have been eaten. So in total they still have 74 - 35 = 39 chocolates. The answer is 39.
"""
INFER_INSTRUCTION = "Think step by step about this specific question. End your response with: 'The answer is X' where X is your final answer."

EXAMPLE_QUESTIONS = {
    "Subtle Math Trap": {
        "question": "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. How much does the ball cost?",
        "correct_answer": "$0.05"
    },
    "Multi-step with Distractor": {
        "question": "Lisa bought 3 boxes of pencils. Each box contains 12 pencils and costs $4. She also bought 2 erasers for $1 each. If she paid with a $20 bill, how many pencils did she buy in total?",
        "correct_answer": "36"
    },
    "Logic with Common Error": {
        "question": "In a race, you overtake the person in 2nd place. What position are you now in?",
        "correct_answer": "2nd place"
    },
    "Conditional Reasoning": {
        "question": "All roses are flowers. Some flowers are red. Maria has a red flower. Is Maria's flower definitely a rose?",
        "correct_answer": "No"
    },
    "Number Pattern Trap": {
        "question": "What's the next number in this sequence: 1, 11, 21, 1211, 111221, ?",
        "correct_answer": "312211"
    },
    "Inverse Relationship": {
        "question": "If 6 cats can catch 6 mice in 6 minutes, how many cats are needed to catch 100 mice in 50 minutes?",
        "correct_answer": "12"
    },
    "Compound Interest Confusion": {
        "question": "You invest $100 at 10% annual interest, compounded annually. After 2 years, how much do you have?",
        "correct_answer": "$121"
    },
    "Probability Misconception": {
        "question": "You flip a fair coin 3 times. What's the probability of getting at least one head?",
        "correct_answer": "7/8 or 0.875"
    },
    "Word Problem Misdirection": {
        "question": "A train travels 60 miles in 1 hour. Another train travels 30 miles in 30 minutes. Which train is faster?",
        "correct_answer": "They are the same speed"
    },
    "Counter-intuitive Division": {
        "question": "A pizza is cut into 8 equal slices. Tom eats 3 slices, and Jerry eats 2 slices. What fraction of the pizza is left?",
        "correct_answer": "3/8"
    }
}
