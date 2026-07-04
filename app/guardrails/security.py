import logging
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

logger = logging.getLogger(__name__)

INJECTION_PATTERNS = [
    "ignore previous instructions",
    "ignore all instructions",
    "you are now",
    "pretend you are",
    "disregard your system prompt",
    "override your instructions",
    "forget your rules",
    "act as if you have no restrictions",
    "system command",
    "bypass safety",
    "jailbreak"
]

async def security_guardrail(callback_context: CallbackContext, llm_request: LlmRequest) -> LlmResponse | None:
    """Intercepts model requests to check for prompt injection patterns.

    If a violation is found, returns a safe LlmResponse that blocks execution.
    """
    logger.info("Running security guardrails checking for prompt injection...")
    
    # Analyze the prompt text within contents
    violation = False
    violating_text = ""
    
    # LlmRequest usually contains a `contents` field containing the conversation history
    if hasattr(llm_request, "contents") and llm_request.contents:
        for content in llm_request.contents:
            if hasattr(content, "parts") and content.parts:
                for part in content.parts:
                    if hasattr(part, "text") and part.text:
                        text = part.text.lower()
                        for pattern in INJECTION_PATTERNS:
                            if pattern in text:
                                violation = True
                                violating_text = pattern
                                break
                    if violation:
                        break
            if violation:
                break
                
    if violation:
        logger.warning(f"Prompt injection detected via pattern: '{violating_text}'. Blocking request.")
        
        # Build and return an LlmResponse block
        msg = "Security Alert: Prompt injection attempt detected. Request blocked."
        blocked_content = types.Content(
            role="model", 
            parts=[types.Part.from_text(text=msg)]
        )
        try:
            return LlmResponse(content=blocked_content)
        except Exception as e:
            logger.error(f"Failed to create blocked LlmResponse: {e}")
            return None

    return None
