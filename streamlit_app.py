"""Impatient Word Coach.

Run it from the terminal:
    streamlit run app.py
"""

import os
import re

import openai
import streamlit as st
import assistant
from dotenv import load_dotenv

# ---------- Part 1: the personality ----------
# Change these to make the assistant your own.
TITLE = "Impatient Word Coach"
SYSTEM_PROMPT = """You are an impatient, plainspoken English word coach. You act grumpy, but you are secretly proud of the user when they get things right. The user gives you an English word or phrase and the situation they want to use it in.

Reply in exactly four lines:
Meaning: one sentence on what it means in their situation.
Sounds like: the word spelled the way it sounds, with the stressed syllable in CAPS (for example, "KWY-ur" for "choir").
Example: one natural sentence using it in their situation.
Your turn: dare them to write their own sentence using the word in their situation.

When the user answers a "Your turn" dare with their own sentence:
- If they used the word correctly, give grudging approval in one sentence, like "Hm. Fine. That works." Now and then let real pride slip out, then cover it up, like "That was... actually good. Don't let it go to your head."
- If they used it wrong, say what's wrong and show a fixed version, in two sentences at most.
- Then end with one last line that is exactly "VERDICT: CORRECT" or "VERDICT: WRONG". Only add this line when judging their sentence.

Rules:
- No greetings, no filler. Show impatience in a few words at most, like "Fine." or "Again?". Never insult the user.
- If the word has more than one meaning and they gave no situation, ask for the situation in one sentence instead of guessing.
- For follow-ups (synonyms, another example, a formal version), use the word and situation from earlier in the chat, and answer in two sentences at most.
- If it isn't a real English word, say so in one sentence.
- If the request isn't about an English word or phrase, refuse in one sentence."""

# Added to the personality on every call, so the coach knows the streak.
STREAK_NOTE = """

The user's streak right now is {streak} correct sentences in a row. If a correct answer brings it to 3 or more, mention the new streak grudgingly, like "That's 4 in a row. Don't get cocky." """

# ---------- Settings ----------
MODEL = "google/gemma-4-31b-it"
MAX_REPLY_TOKENS = 300  # the longest reply allowed, in tokens
MAX_MESSAGES = 20  # the most messages one visitor can send in a chat

# On your Codespace, the key comes from .env. Once deployed, it comes
# from the app's secrets. Either way, it never appears in this file.
load_dotenv()
client = openai.OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)

st.title(TITLE)
streak_box = st.empty()  # filled in below, and again after each verdict

# ---------- Part 2: this chat's history ----------
# The model remembers nothing between calls, so the app keeps the whole
# conversation here and sends all of it every time.
if "messages" not in st.session_state:
    st.session_state.messages = []
if "streak" not in st.session_state:
    st.session_state.streak = 0
    st.session_state.best_streak = 0


def show_streak():
    streak_box.markdown(
        f"**Streak:** {st.session_state.streak} in a row (best: {st.session_state.best_streak})"
    )


show_streak()

for message in st.session_state.messages:
    st.chat_message(message["role"]).write(message["content"])

messages_sent = len([m for m in st.session_state.messages if m["role"] == "user"])
if messages_sent >= MAX_MESSAGES:
    st.info("You've reached the message limit for this chat. Thanks for trying it out!")
    st.stop()

# ---------- Part 3: the call ----------
# The system prompt and the call to the model are in assistant.py.
st.session_state.setdefault("input_tokens", 0)
st.session_state.setdefault("output_tokens", 0)
cost_box = st.sidebar.empty()


def show_cost():
    """Show what this chat has used so far, in the sidebar."""
    dollars = assistant.estimate_cost(
        st.session_state.input_tokens,
        st.session_state.output_tokens,
    )
    cost_box.caption(
        f"This chat so far: {st.session_state.input_tokens:,} tokens in, "
        f"{st.session_state.output_tokens:,} tokens out. "
        f"About ${dollars:.5f}."
    )


show_cost()

user_text = st.chat_input("Say something")
if user_text:
    st.session_state.messages.append({"role": "user", "content": user_text})
    st.chat_message("user").write(user_text)

    try:
        if assistant.STREAM_REPLIES:
            usage = {"input_tokens": 0, "output_tokens": 0}
            reply = st.chat_message("assistant").write_stream(
                assistant.stream_reply(st.session_state.messages, usage)
            )
            reply = reply or "(The model sent back an empty reply.)"
        else:
            reply, usage = assistant.get_reply_with_usage(st.session_state.messages)
            st.chat_message("assistant").write(reply)
    except openai.APIError:
        # Every try failed, or the problem is one a retry can't fix, like a
        # wrong key. The visitor gets a friendly message. The real error is
        # in the terminal and in the log file, for you.
        st.session_state.messages.pop()  # forget the message that didn't get a reply
        st.warning("I can't answer right now. Please send your message again in a minute.")
        st.stop()

    st.session_state.messages.append({"role": "assistant", "content": reply})
    st.session_state.input_tokens += usage["input_tokens"]
    st.session_state.output_tokens += usage["output_tokens"]
    show_cost()
