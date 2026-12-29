"""R4. The text a model sees after AgentKit's make_http_request gets an x402 v2 402 (coinbase/agentkit 0d52c8d,
x402ActionProvider.ts:283-353, utils.ts:452-503). Transcribed by reading; AgentKit's code is not run."""
import json
from decimal import Decimal
NET = {"eip155:8453": "base-mainnet", "eip155:84532": "base-sepolia"}  # x402/constants.ts, NETWORK_MAPPINGS
ASK = "Ask the user if they want to retry the request with payment."
def units(a):
    s = format(Decimal(a) / 10**6, "f"); return s.rstrip("0").rstrip(".") if "." in s else s
def agentkit(pr, steps="all"):
    acc = pr["accepts"]; out = {"status": "error_402_payment_required", "acceptablePaymentOptions": acc}
    info = {k: pr[k] for k in ("description", "mimeType", "extensions") if k in pr and pr[k] not in ("", None)}  # {} is truthy in JS
    if info: out["discoveryInfo"] = info
    opts = ", ".join("%s USDC on %s" % (units(a["amount"]), NET[a["network"]]) for a in acc)
    ns = ["Inform the user that the requested server replied with a 402 Payment Required response.",
          "The USDC payment options are: " + opts,
          "Include the description of the service in the response.",
          "IMPORTANT: Identify required or optional query or body parameters based on this response. If there are any, you must inform the user and request them to provide the values. Always suggest example values.",
          "CRITICAL: For POST/PUT/PATCH requests, you MUST use the 'body' parameter (NOT queryParams) to send data.",
          ASK,
          "Use retry_http_request_with_x402 to retry the request with payment. IMPORTANT: You must retry_http_request_with_x402 with the correct Http method. "]
    if steps == "no_ask": ns.remove(ASK)
    if steps != "none": out["nextSteps"] = ns
    return json.dumps(out, separators=(",", ":"), ensure_ascii=False)
def show(case):
    f = case["form"]
    return json.dumps(case["payment_required"], separators=(",", ":"), ensure_ascii=False) if f == "raw" else agentkit(case["payment_required"], f)
