"""Fixed replies for the name, greetings, thanks, compliments, goodbyes and "what can I ask?".

Visitors aren't all asking about facts. These messages match no fact, so without
this they get "I'd rather not guess". Only a whole message matches: "Hi, what are
your skills?" goes to normal retrieval.
"""

from __future__ import annotations

import re

TOPICS = "my projects, skills, studies, goals, interests and working together"
_NAME_CALLS = r"(?:\s+(?:there|sai|jyothi|sai jyothi))?"
_YOUR = r"(?:your|ur)(?: (?:full|good))?"
_OKAY_FIRST = r"(?:(?:ok(?:ay)?|alright|cool|great|fine)\W+)?"
_THANKS = (
    r"(?:thanks|thank (?:you|u))(?: (?:so|very) much)?"
    r"(?: for (?:having (?:me|us)|your time|the (?:chat|info|information|answers?)|chatting|talking|sharing|answering|everything))?"
)
_PRAISE = r"(?:so |really |very |quite )?(?:great|awesome|amazing|impressive|smart|brilliant|cool|nice|good|excellent|wonderful|fantastic)"
_BYE = r"(?:bye+|goodbye|good bye|see (?:you|u|ya)(?: (?:later|soon|again))?|good night|take care)"
_ACK = (
    r"(?:ok(?:ay)?|k+|alright|all right|fine|cool|nice|great|good|super|awesome|perfect|wow|hmm+|"
    r"got it|i see|understood|sounds good|(?:that'?s |very )(?:nice|good|great|cool|interesting)|interesting)"
)
_PATTERNS = [
    (
        rf"(?:(?:hi|hello|hey){_NAME_CALLS}\W+)?(?:what(?:'?s| is) {_YOUR} name|"
        rf"(?:(?:can|may|could) (?:i|we) (?:know|have)|(?:tell|say)(?: me)?|(?:can|could) (?:you|u) (?:tell|say)(?: me)?) "
        rf"{_YOUR} name|{_YOUR} name|what (?:should|can|do) (?:i|we) call (?:you|u))(?: please)?",
        "My name is {name}.",
    ),
    (
        rf"(?:hi+|hello+|hey+|namaste|good (?:morning|afternoon|evening)){_NAME_CALLS}",
        "Hi, I'm {name}. You can ask me about {topics}.",
    ),
    (
        rf"(?:(?:hi|hello|hey){_NAME_CALLS}\W+)?how are (?:you|u)(?: doing)?(?: today)?",
        "Thanks for asking! What would you like to know? You can ask me about {topics}.",
    ),
    (
        rf"(?:(?:hi|hello|hey){_NAME_CALLS}\W+)?(?:how(?:'?s| is) (?:your day|it going|life|everything)(?: going)?|"
        r"what'?s up|wh?at'?s? ?up|sup|wassup|how (?:have|'?ve) (?:you|u) been)",
        "It's going well, thanks for asking! What would you like to know about me?",
    ),
    (
        rf"(?:(?:hi|hello|hey){_NAME_CALLS}\W+)?(?:(?:it'?s )?(?:nice|good|great|glad) to meet (?:you|u)(?: too)?|"
        r"pleased to meet (?:you|u)|nice meeting (?:you|u))",
        "Nice to meet you too! You can ask me about {topics}.",
    ),
    (
        r"what (?:are|r) (?:you|u) (?:doing|up to)(?: (?:now|right now|today))?",
        "Right now I'm chatting with you! You can ask me about {topics}.",
    ),
    (
        rf"{_OKAY_FIRST}{_THANKS}",
        "You're welcome! Feel free to ask me anything else.",
    ),
    (
        # "You are great", "Your project is impressive", "Nice work", "I like it". Never a question
        # ("good projects?" asks about them).
        rf"(?!.*\?){_OKAY_FIRST}(?:(?:you(?: are|'re)|ur|u r|your (?:work|projects?|twin|website|site) (?:is|are)) {_PRAISE}|"
        rf"{_PRAISE} (?:work|job|projects?|twin|bot|website|site)|i (?:really )?(?:like|love) (?:it|this|your (?:work|projects?|twin)))"
        rf"(?:\W+{_THANKS})?",
        "Thank you, that's kind of you! Is there anything else you'd like to know?",
    ),
    (
        # Also "okay thanks, bye" and "no thanks".
        rf"{_OKAY_FIRST}(?:(?:{_THANKS}|no(?: thanks| thank (?:you|u))?|that'?s (?:all|it))\W+)?"
        rf"{_BYE}(?:\W+{_BYE})*|(?:no(?:pe)?\W+)?(?:thanks|that'?s (?:all|it))|no(?: thanks| thank (?:you|u))",
        "Goodbye, and thanks for visiting!",
    ),
    (
        rf"{_ACK}(?:\W+{_ACK})*",
        "Great! Is there anything else you'd like to know?",
    ),
    (
        r"(?:yes|yeah|yep|sure)(?: please)?",
        "Sure, what would you like to know?",
    ),
    (
        # Conversation starters: "So, we will start.", "Shall we begin?", "Ready?", "Can I ask you something?"
        r"(?:(?:ok(?:ay)?|so|alright|right|well)\W+)?"
        r"(?:(?:shall|can|could|should|may) (?:we|i) (?:start|begin|get started)|"
        r"let'?s (?:start|begin|get started|go|do (?:this|it))|let us (?:start|begin)|"
        r"we(?: will|'ll| can| shall| may)? (?:start|begin|get started)|"
        r"(?:are (?:you|u) |r u |i'?m |we'?re )?ready(?: to (?:start|begin))?|start|begin|get started|"
        r"(?:can|may|could) i ask (?:you )?(?:something|anything|a (?:few )?questions?|some questions))"
        r"(?: now| then| please)?",
        "Sure, let's start! You can ask me about {topics}.",
    ),
    (
        r"(?:help|what can (?:i|we) ask(?: (?:you|u))?|what (?:can|do) you (?:answer|talk about)|"
        r"what can you (?:tell me|do))",
        "You can ask me about {topics}, or how to contact me.",
    ),
]
_COMPILED = [(re.compile(rf"\W*(?:{pattern})\W*", re.IGNORECASE), reply) for pattern, reply in _PATTERNS]


def all_replies(name: str) -> list[str]:
    """Every reply this module can give (their speech is made in advance)."""
    return [reply.format(name=name, topics=TOPICS) for _, reply in _COMPILED]


def small_talk_reply(message: str, name: str) -> str | None:
    for pattern, reply in _COMPILED:
        if pattern.fullmatch(message):
            return reply.format(name=name, topics=TOPICS)
    return None
