import tiktoken
from typing import List, Dict, Union

class TokenCounter:
    """
    Service to count tokens for differents models using tiktoken.
    """
    
    def __init__(self, model: str = "gpt-4o"):
        self.model = model
        try:
            self.encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            # Fallback to cl100k_base (used by gpt-4, gpt-3.5-turbo, embeddings)
            self.encoding = tiktoken.get_encoding("cl100k_base")

    def count_string(self, text: str) -> int:
        """Counts tokens in a simple text string."""
        if not text:
            return 0
        return len(self.encoding.encode(text))

    def count_messages(self, messages: List[Dict[str, str]]) -> int:
        """
        Counts tokens for a list of messages (chat format).
        Adjusted for OpenAI's message format overhead.
        """
        tokens_per_message = 3
        tokens_per_name = 1
        
        num_tokens = 0
        for message in messages:
            num_tokens += tokens_per_message
            for key, value in message.items():
                num_tokens += self.count_string(value)
                if key == "name":
                    num_tokens += tokens_per_name
        
        num_tokens += 3  # every reply is primed with <|start|>assistant<|message|>
        return num_tokens
