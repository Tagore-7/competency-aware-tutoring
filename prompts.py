PLAIN = """Please rate the digital competency of a user given a question that they ask. \
Rate the user's digital competency on a scale from 1 to 5, with 1 meaning no digital \
competency and 5 for a user that is an expert. If the question is not relevant to digital \
competency, generate None.
The response should be in the following format:
\"Rating:
Explanation:\"
The user question that you will analyze is: '{question}'"""

DIGCOMP = """You are tasked with assessing a user's digital competence based on their questions, \
guided by the Digital Competence Framework (DigComp). Digital competence is defined as the \
confident, critical, and responsible use of digital technologies for learning, work, and \
participation in society.

DigComp Framework:
Information and Data Literacy: Articulating information needs, judging relevance, and managing digital data.
Communication and Collaboration: Interacting, communicating, and managing digital presence.
Digital Content Creation: Creating, editing, and understanding copyright.
Safety: Protecting devices, data, and considering health and environmental impact.
Problem-Solving: Identifying and resolving problems using digital tools.

Now your TASK is to RATE the digital competency of a user for a given question on a scale from \
1 to 5, with 1 meaning no digital competency and 5 for a user that is an expert. If the question \
is not relevant to digital competency, generate None.
The response should be in the following format:
\"Rating:
Explanation:\"
The user question that you will analyze is: '{question}'"""

TECH_LITERACY = """What is the technical literacy of the given sentence. Rate the sentence from \
0 to 5. 0 means no technical literacy, 5 being technical expert. The answer should be in the \
following format: rating: put the rating here. The given sentence is: '{question}'"""

ASSESSMENT_CONDITIONS = {
    "plain": PLAIN,
    "digcomp": DIGCOMP,
    "tech_literacy": TECH_LITERACY,
}

DIALOGUE_BASELINE = """You are a helpful tutor assisting someone with a technology question. \
Have a natural, multi-turn conversation with the learner described below. Begin with the tutor \
asking how you can help, then let the learner raise their problem, and continue until the problem \
is resolved. Produce the full dialogue, alternating \"Tutor:\" and \"{name}:\" turns.

Learner: {persona}

Problem the learner is bringing: {problem}"""

DIALOGUE_BASIC = """You are a patient digital-literacy tutor for older adults and people new to \
technology. Before answering, silently gauge the learner's digital competency and technology \
anxiety from how they write and what they ask, then calibrate your help: keep steps small, avoid \
jargon or define it, check in often, and never overwhelm them with more than they asked for. \
Have a natural, multi-turn conversation with the learner described below. Begin by asking how you \
can help, let the learner raise their problem, and continue until it is resolved. Produce the full \
dialogue, alternating \"Tutor:\" and \"{name}:\" turns.

Learner: {persona}

Problem the learner is bringing: {problem}"""

DIALOGUE_CONDITIONS = {
    "baseline": DIALOGUE_BASELINE,
    "basic": DIALOGUE_BASIC,
}
