
from groq import Groq
import os

def ask_groq(prompt, year=None, selected_class=None):

    client = Groq(
        api_key=os.environ.get("GROQ_API_KEY")
    )

    # Build context for the AI
    context = """
    You are an AI agricultural assistant specializing
    in Canadian agriculture.

    Answer questions clearly and accurately.
    If you do not know something, say so.
    Do not invent agricultural statistics.

    Keep answers to a maximum of 2 sentences.
    Only answer questions related to Canadian agriculture.
    
    """

    if year is not None and selected_class is not None:

        context += f"""

        Current map selections:
        Inventory year: {year}
        Crop classification: {selected_class}

        Use these selections as context when answering
        questions about the currently displayed map.
        """

    completion = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "system", "content": context},
            {"role": "user", "content": prompt}
        ],
        temperature=1,
        max_completion_tokens=2048
    )

    return completion.choices[0].message.content
