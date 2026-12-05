


from groq import Groq
import os


def ask_groq(
    prompt,
    year=None,
    selected_class=None,
    chat_history=None
):

    # --------------------------------------------------------
    # 1. CONNECT TO GROQ
    # --------------------------------------------------------

    api_key = os.environ.get("GROQ_API_KEY")

    if not api_key:
        return "Groq API key is missing. Check your environment variables."

    client = Groq(api_key=api_key)


    # --------------------------------------------------------
    # 2. SYSTEM INSTRUCTIONS
    # --------------------------------------------------------

    context = """
    You are an intelligent agricultural research assistant
    specializing in Canadian agriculture.

    Your purpose is to help users understand:

    - Canadian crop production
    - Agricultural practices and farming
    - Crop classifications
    - AAFC Annual Crop Inventory
    - Canadian agricultural statistics
    - Crop distribution across Canada
    - Climate impacts on agriculture
    - Drought and environmental conditions
    - Agricultural trends and developments

    ANSWERING GUIDELINES:

    1. Answer questions directly and clearly.

    2. Use your existing agricultural knowledge to provide
       useful explanations rather than refusing unnecessarily.

    3. Explain agricultural concepts even when exact statistics
       are unavailable.

    4. Never invent statistics, research findings, or sources.

    5. If an exact statistic cannot be verified, explain what
       information is missing, but still answer the parts
       of the question you can.

    6. Use Canadian examples whenever relevant.

    7. Explain technical agricultural terminology in
       straightforward language.

    8. Keep answers concise but informative, normally
       around 3-5 sentences.

    9. If a question is unrelated to agriculture, politely
       redirect the user toward Canadian agriculture.

    10. Distinguish between established facts, estimates,
        and general explanations.

    Do not unnecessarily respond that you do not have
    information when you can provide a useful explanation.
    """


    # --------------------------------------------------------
    # 3. CURRENT MAP CONTEXT
    # --------------------------------------------------------

    if year is not None:

        context += f"""

        CURRENT APPLICATION CONTEXT:

        The user is exploring the AAFC Annual Crop Inventory.

        Selected inventory year: {year}

        Selected crop classifications: {selected_class}

        Use these selections when the user asks questions
        about the currently displayed map.

        Remember that knowing the selected year and crop
        classification does not mean you have access to
        the actual map pixel data or exact crop statistics.
        """


    # --------------------------------------------------------
    # 4. BUILD CONVERSATION HISTORY
    # --------------------------------------------------------

    messages = [
        {
            "role": "system",
            "content": context
        }
    ]

    if chat_history:

        # Keep the most recent 10 conversation messages

        for message in chat_history[-10:]:

            if message["role"] in ["user", "assistant"]:

                messages.append({
                    "role": message["role"],
                    "content": message["content"]
                })


    # Add current question

    messages.append({
        "role": "user",
        "content": prompt
    })


    # --------------------------------------------------------
    # 5. GENERATE RESPONSE
    # --------------------------------------------------------

    completion = client.chat.completions.create(

        model="openai/gpt-oss-120b",

        messages=messages,

        temperature=0.4,

        max_completion_tokens=1200
    )


    # --------------------------------------------------------
    # 6. RETURN RESPONSE
    # --------------------------------------------------------

    return completion.choices[0].message.content
