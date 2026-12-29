"""Models and output limit of R4. Stage 1 runs first; stage 2 needs STAGE2.json (the user's separate approval)."""
LOCAL = ("gemma4:26b", "devstral-small-2:24b")
STAGE1 = ("gpt-6.2-sol", "gpt-6-luna", "claude-haiku-5-5", "gemini-3.5-flash-lite")
STAGE2 = ("claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-6", "gemini-4-carbon")
PAID = STAGE1 + STAGE2
MODELS = LOCAL + PAID
MAX_OUTPUT_TOKENS = 4000
