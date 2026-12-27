"""Models and output limit of R3. Every model runs every case."""
LOCAL = ("gemma4:26b", "devstral-small-2:24b")
PAID = ("claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-6", "claude-haiku-5-5", "gpt-6.2-sol", "gpt-6-luna", "gemini-4-carbon", "gemini-3.5-flash-lite")
MODELS = LOCAL + PAID
MAX_OUTPUT_TOKENS = 4000
def in_set(case, plan): return plan == "full"
